"""End-to-end test of the DVM-DOS-TEM adapter: parameters written, a case made, run, judged and scored.

visibility: public

The offline chain needs no model binary: a stand-in executable written by the test reads the
case's own parameter file and writes output files in the model's layout, so every step of the
backend is exercised on the files it really handles. What must fail is made to fail: a case whose
run pixel does not report the model's success code, a target with no `tape`, a variable the case
did not write, an id that names no parameter, a site config missing what a case needs. Where the
real binary is on the machine, the same chain runs through it for 30 model years.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_e2e.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402
from models.dvmdostem.backend import split_id  # noqa: E402
from tools.model_evaluate_case import evaluate_model_case  # noqa: E402

nc = pytest.importorskip("netCDF4")

PARAMS = """// CMT05 // Other //
//A  B  C  D  E  F  G  H  I  J  // names: comments
10.0 20.0 30.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   // cmax:
0.5   // kdcrawc:
// CMT20 // Shrub Tundra //
//Shrub  Sedge  Moss  P3  P4  P5  P6  P7  P8  P9  // names: comments
100.0 200.0 300.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   // cmax:
0.91   // kdcrawc:
"""
CONFIG_JS = """{
  "IO": {
    "parameter_dir": "somewhere/else/",
    "output_dir": "/an/absolute/output/",
    "output_nc_eq": 1
  },
  "calibration-IO": { "caldata_tree_loc": "/tmp/base" }
}
"""
# A stand-in for the model: GPP by plant type is that plant type's cmax times the year; SHLWC is
# 1000 * kdcrawc. It honours --force-cmt and writes the model's run-status file.
FAKE = r'''#!{python}
import sys, os
sys.path.insert(0, {repo!r})
import netCDF4 as nc, numpy as np
from models.dvmdostem.parameter_parser import read_blocks
args = sys.argv[1:]
cmt = int(args[args.index("--force-cmt") + 1]); years = int(args[args.index("-e") + 1])
if os.environ.get("FAKE_EXIT"): sys.exit(int(os.environ["FAKE_EXIT"]))
p = {{x.name: x for x in read_blocks("parameters/cmt_calparbgc.txt")[cmt]["params"]}}
os.makedirs("output", exist_ok=True)
def new(name, dims):
    d = nc.Dataset("output/" + name, "w")
    for k, n in dims: d.createDimension(k, n)
    return d
d = new("GPP_yearly_eq.nc", [("time", years), ("pft", 10), ("y", 2), ("x", 2)])
v = d.createVariable("GPP", "f8", ("time", "pft", "y", "x")); v[:] = 0
v[:, :, 0, 1] = np.outer(np.arange(1, years + 1), p["cmax"].values); d.close()
d = new("SHLWC_yearly_eq.nc", [("time", years), ("y", 2), ("x", 2)])
v = d.createVariable("SHLWC", "f8", ("time", "y", "x")); v[:] = 0; v[:, 0, 1] = 1000 * p["kdcrawc"].values[0]; d.close()
d = new("run_status.nc", [("Y", 2), ("X", 2)])
v = d.createVariable("run_status", "i4", ("Y", "X")); v[:] = 0
v[0, 1] = int(os.environ.get("FAKE_STATUS", "100")); d.close()
'''


@pytest.fixture()
def world(tmp_path, monkeypatch):
    base = tmp_path / "base"
    (base / "parameters").mkdir(parents=True)
    (base / "config").mkdir()
    (base / "parameters" / "cmt_calparbgc.txt").write_text(PARAMS)
    (base / "config" / "config.js").write_text(CONFIG_JS)
    (base / "config" / "output_spec.csv").write_text("Name,Description\n")
    with nc.Dataset(base / "run-mask.nc", "w") as d:
        d.createDimension("Y", 2); d.createDimension("X", 2)
        v = d.createVariable("run", "i4", ("Y", "X")); v[:] = 0; v[0, 1] = 1
    exe = tmp_path / "fake_dvmdostem"
    exe.write_text(FAKE.format(python=sys.executable, repo=str(REPO)))
    exe.chmod(0o755)
    monkeypatch.setenv("A2MC_DVMDOSTEM_CMT", "20")
    cfg = {"A2MC_OUTPUT_DIR": str(tmp_path / "runs"), "A2MC_MODEL_BINARY": str(exe),
           "A2MC_DVMDOSTEM_RUN_ARGS": "-p 1 -e 4 -s 0 -t 0 -n 0", "A2MC_DVMDOSTEM_CMT": "20",
           "A2MC_BASE_PARAM_FILE": str(base / "parameters"), "A2MC_EXEC_MODE": "local"}
    return {"be": registry.get_model("dvmdostem"), "base": base, "cfg": cfg, "runs": tmp_path / "runs"}


def make(world, case, mods, run=True, env=None):
    be, pdir = world["be"], world["runs"] / case / "parameters"
    be.write_parameter_file(world["base"] / "parameters", mods, pdir)
    cd = be.create_case(case, pdir, world["cfg"])
    rc = None
    if run:
        rc = subprocess.run(["bash", str(cd / "submit.sh")], env=dict(os.environ, **(env or {}))).returncode
    return cd, rc


TARGETS = [
    {"name": "gpp_shrub", "variable": "GPP", "pft": 1, "tape": "yearly_eq", "time": -1, "observed": 400.0},
    {"name": "gpp_total", "variable": "GPP", "tape": "yearly_eq", "window": [-2, -1], "reduce": "mean", "observed": 2100.0},
    {"name": "shallow_c", "variable": "SHLWC", "tape": "yearly_eq", "time": -1, "observed": 910.0},
]


def test_an_id_is_a_name_or_a_name_with_its_plant_type():
    names = {"cmax", "cfall(0)", "kdcrawc", "a_2"}
    assert split_id("cmax_3", names) == ("cmax", 2) and split_id("kdcrawc", names) == ("kdcrawc", None)
    assert split_id("cfall(0)_10", names) == ("cfall(0)", 9) and split_id("a_2", names) == ("a_2", None)
    for bad in ("cmax_11", "cmax_0", "nope", "nope_1"):
        with pytest.raises(KeyError):
            split_id(bad, names)


def test_the_chain_writes_runs_judges_and_scores(world):
    be = world["be"]
    cd, rc = make(world, "c_case1", {})
    assert rc == 0 and be.check_case_status(cd) == "COMPLETED" and be.failed_pixels(cd) == []
    assert be.run_pixels(cd) == [(0, 1)]
    total, errors, sim = evaluate_model_case(cd, TARGETS, backend=be)
    assert sim == pytest.approx({"gpp_shrub": 400.0, "gpp_total": 2100.0, "shallow_c": 910.0}) and total == pytest.approx(0.0, abs=1e-12)

    cd2, _ = make(world, "c_case2", {"cmax_1": 150.0, "kdcrawc": 0.5})
    assert be.read_list_value(cd2 / "parameters", "cmax_1") == 150.0 and be.read_list_value(cd2 / "parameters", "cmax_2") == 200.0
    _t, _e, sim2 = evaluate_model_case(cd2, TARGETS, backend=be)
    assert sim2 == pytest.approx({"gpp_shrub": 600.0, "gpp_total": 3.5 * 650.0, "shallow_c": 500.0})
    other = {p.name: p.values for p in __import__("models.dvmdostem.parameter_parser", fromlist=["read_blocks"])
             .read_blocks(cd2 / "parameters" / "cmt_calparbgc.txt")[5]["params"]}
    assert other["cmax"][0] == 10.0 and other["kdcrawc"] == [0.5]          # the other community type is as it was


def test_a_case_points_the_run_at_itself_and_keeps_the_base_untouched(world):
    cd, _ = make(world, "c_case1", {"cmax_2": 1.0}, run=False)
    js = (cd / "config" / "config.js").read_text()
    assert '"parameter_dir": "parameters/"' in js and '"output_dir": "output/"' in js
    assert f'"caldata_tree_loc": "{cd}/caldata"' in js
    assert (world["base"] / "config" / "config.js").read_text() == CONFIG_JS
    assert (world["base"] / "parameters" / "cmt_calparbgc.txt").read_text() == PARAMS
    assert world["be"].check_case_status(cd) == "PENDING"
    sh = (cd / "submit.sh").read_text()
    assert "-p 1 -e 4 -s 0 -t 0 -n 0 --force-cmt 20" in sh and world["cfg"]["A2MC_MODEL_BINARY"] in sh


def test_a_process_that_exits_zero_is_not_a_case_that_ran(world):
    be = world["be"]
    cd, rc = make(world, "c_bad", {}, env={"FAKE_STATUS": "-100"})          # the model's own failure code
    assert rc == 0 and (cd / "A2MC_COMPLETED").exists()
    assert be.check_case_status(cd) == "FAILED" and be.failed_pixels(cd) == [(0, 1)]
    cd, rc = make(world, "c_crash", {}, env={"FAKE_EXIT": "3"})
    assert rc != 0 and be.check_case_status(cd) == "FAILED" and be.failed_pixels(cd) is None


def test_what_cannot_be_scored_is_refused(world):
    be = world["be"]
    cd, _ = make(world, "c_case1", {})
    with pytest.raises(KeyError, match="tape"):
        evaluate_model_case(cd, [{"name": "x", "variable": "GPP", "time": -1, "observed": 1.0}], backend=be)
    with pytest.raises(FileNotFoundError, match="output_spec"):
        evaluate_model_case(cd, [{"name": "x", "variable": "VEGC", "tape": "yearly_eq", "time": -1, "observed": 1.0}], backend=be)
    with pytest.raises(IndexError):
        evaluate_model_case(cd, [{"name": "x", "variable": "GPP", "pft": 11, "tape": "yearly_eq", "time": -1, "observed": 1.0}], backend=be)


def test_what_cannot_be_written_or_made_is_refused(world, monkeypatch):
    be, base = world["be"], world["base"] / "parameters"
    for mods, exc in (({"nope_1": 1.0}, KeyError), ({"cmax": 1.0}, ValueError), ({"kdcrawc_1": 1.0}, KeyError)):
        with pytest.raises(exc):
            be.write_parameter_file(base, mods, world["runs"] / "x" / "parameters")
    with pytest.raises(NotImplementedError):
        be.write_parameter_file(base, {}, world["runs"] / "x" / "parameters", surface="secondary")
    for drop in ("A2MC_DVMDOSTEM_RUN_ARGS", "A2MC_MODEL_BINARY", "A2MC_OUTPUT_DIR"):
        cfg = {k: v for k, v in world["cfg"].items() if k != drop}
        with pytest.raises(KeyError):
            be.create_case("c_x", base, cfg)
    monkeypatch.delenv("A2MC_DVMDOSTEM_CMT")
    with pytest.raises(KeyError, match="A2MC_DVMDOSTEM_CMT"):
        be.create_case("c_y", base, {k: v for k, v in world["cfg"].items() if k != "A2MC_DVMDOSTEM_CMT"})


def test_a_run_template_is_rendered_whole_or_refused(world, tmp_path):
    be = world["be"]
    tmpl = REPO / "models" / "dvmdostem" / "runtemplates" / "hpc_standalone.sh.tmpl"
    cfg = dict(world["cfg"], A2MC_MODEL_RUNTEMPLATE=str(tmpl), A2MC_HPC_ACCOUNT="acct", A2MC_HPC_WALLTIME="00:30:00")
    cd = be.create_case("c_tmpl", world["base"] / "parameters", cfg)
    sh = (cd / "submit.sh").read_text()
    assert "{{" not in sh and "#SBATCH --account=acct" in sh and "#SBATCH --time=00:30:00" in sh
    assert "--force-cmt 20" in sh and "A2MC_COMPLETED" in sh and "run_status.nc" in sh
    with pytest.raises(KeyError, match="ACCOUNT"):
        be.create_case("c_tmpl2", world["base"] / "parameters", dict(cfg, A2MC_HPC_ACCOUNT=""))
    with pytest.raises(ValueError, match="placeholders"):
        be.create_case("c_tmpl3", world["base"] / "parameters", dict(cfg, A2MC_HPC_WALLTIME="<HH:MM:SS>"))


REAL_BIN = Path("/global/cfs/cdirs/m5199/jingtao/TEM/build_archive/develop_a0d37bcb/dvmdostem")
REAL_BASE = Path("/global/cfs/cdirs/m5199/jingtao/TEM_runs/orientation")


@pytest.mark.skipif(not (REAL_BIN.is_file() and (REAL_BASE / "parameters").is_dir()),
                    reason="the archived binary and the sample working directory are not on this machine")
def test_the_real_model_runs_a_case_the_backend_made(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_DVMDOSTEM_CMT", "20")
    be = registry.get_model("dvmdostem")
    cfg = {"A2MC_OUTPUT_DIR": str(tmp_path), "A2MC_MODEL_BINARY": str(REAL_BIN), "A2MC_DVMDOSTEM_CMT": "20",
           "A2MC_DVMDOSTEM_RUN_ARGS": "-p 5 -e 10 -s 0 -t 0 -n 0 -l fatal", "A2MC_BASE_PARAM_FILE": str(REAL_BASE / "parameters")}
    sims = {}
    for case, mods in (("r_case1", {}), ("r_case2", {"cmax_1": 1976.0})):
        pdir = tmp_path / case / "parameters"
        be.write_parameter_file(REAL_BASE / "parameters", mods, pdir)
        cd = be.create_case(case, pdir, cfg)
        assert subprocess.run(["bash", str(cd / "submit.sh")]).returncode == 0
        assert be.check_case_status(cd) == "COMPLETED"
        ex = be.extract_history_variables(cd, ["GPP", "VEGC"], tape="yearly_eq")
        assert ex["GPP"].shape == (10, 10) and ex["VEGC"].shape == (10, 3, 10)
        sims[case] = float(be.select_group_series(ex["GPP"], {"variable": "GPP", "pft": 1})[-1])
    assert np.isfinite(list(sims.values())).all() and sims["r_case1"] != sims["r_case2"]
