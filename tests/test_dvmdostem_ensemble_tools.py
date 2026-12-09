"""Tests for the DVM-DOS-TEM ensemble validator and worklist.

visibility: public

Cases are made by the adapter's own backend from the synthetic base of `tests/test_dvmdostem_e2e.py`
and run by its stand-in executable, so both tools read what a real ensemble holds. Each check of
the validator is then broken on purpose, one at a time, and must be reported: a value that is not
the design's, a value changed where the list does not sample, a line removed, another community
type edited, a missing input file, a run script with another community type or binary, an output
the targets need that is switched off. The worklist must list a case that never ran, one that
failed, one the model reports as failed while its process exited 0, and one whose tape is short.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_ensemble_tools.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from scripts import dvmdostem_worklist as wl  # noqa: E402
from scripts import validate_dvmdostem_ensemble as val  # noqa: E402

_spec = importlib.util.spec_from_file_location("dvmdostem_e2e_helpers", REPO / "tests/test_dvmdostem_e2e.py")
e2e = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e2e)
world = e2e.world          # the fixture: a synthetic base directory, a stand-in executable, a config

LIST = "name,pft,lower_bound,upper_bound,default,bound_source\ncmax,1,50,200,100,provisional: test\nkdcrawc,,0.5,1.5,0.91,provisional: test\n"
MATRIX = np.array([[150.0, 0.6], [60.0, 1.4]])


@pytest.fixture()
def ens(world, tmp_path, monkeypatch):
    """Two sampled cases and a baseline, made by the backend; the settings a site config would export."""
    plist, matrix = tmp_path / "list.csv", tmp_path / "matrix.txt"
    plist.write_text(LIST)
    np.savetxt(matrix, MATRIX)
    world["cfg"]["A2MC_HPC_ACCOUNT"] = "x"
    for n, mods in (("0", {}), ("1", {"cmax_1": 150.0, "kdcrawc": 0.6}), ("2", {"cmax_1": 60.0, "kdcrawc": 1.4})):
        e2e.make(world, f"c_case{n}", mods, run=False)
    for k in ("A2MC_PARAM_LIST_FILE", "A2MC_ENSEMBLE_MATRIX_FILE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("A2MC_DVMDOSTEM_RUN_ARGS", world["cfg"]["A2MC_DVMDOSTEM_RUN_ARGS"])
    monkeypatch.setenv("A2MC_MODEL_BINARY", world["cfg"]["A2MC_MODEL_BINARY"])
    monkeypatch.setenv("A2MC_DVMDOSTEM_BINARY", world["cfg"]["A2MC_MODEL_BINARY"])
    world["argv"] = ["--param-list", str(plist), "--matrix", str(matrix), "--run-root", str(world["runs"]),
                     "--base-param", str(world["base"] / "parameters"), "--case-pattern", "c_case{N}", "--cmt", "20"]
    return world


def run(ens, *extra, capsys=None):
    rc = val.main(ens["argv"] + list(extra))
    return rc, (capsys.readouterr().out if capsys else "")


def test_an_ensemble_made_by_the_backend_is_clean(ens, capsys):
    rc, out = run(ens, "--expect-baseline", capsys=capsys)
    assert rc == 0 and "OK: 3 case(s) validated" in out


def _edit(path, old, new):
    t = path.read_text()
    assert t.count(old) >= 1, (path, old)
    path.write_text(t.replace(old, new, 1))


def test_a_value_that_is_not_the_designs_is_found(ens, capsys):
    f = ens["runs"] / "c_case1" / "parameters" / "cmt_calparbgc.txt"
    _edit(f, "150.0", "151.0")
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "c_case1" in out and "the design says 150.0" in out and "c_case2" not in out


def test_a_value_changed_where_the_list_does_not_sample_is_found(ens, capsys):
    f = ens["runs"] / "c_case2" / "parameters" / "cmt_calparbgc.txt"
    _edit(f, "200.0 300.0", "201.0 300.0")                       # cmax of plant type 2, community type 20
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "the list does not sample it" in out and "cmax[1]" in out


def test_an_edit_of_another_community_type_and_a_removed_line_are_found(ens, capsys):
    f = ens["runs"] / "c_case1" / "parameters" / "cmt_calparbgc.txt"
    _edit(f, "0.5   // kdcrawc:", "0.7   // kdcrawc:")           # the CMT05 block
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "CMT5 kdcrawc" in out
    f2 = ens["runs"] / "c_case2" / "parameters" / "cmt_calparbgc.txt"
    f2.write_text("\n".join(l for l in f2.read_text().split("\n") if not l.startswith("1.4")))
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "reads this block by position" in out


def test_the_run_files_are_checked(ens, capsys):
    c1 = ens["runs"] / "c_case1"
    _edit(c1 / "submit.sh", "--force-cmt 20", "--force-cmt 5")
    _edit(ens["runs"] / "c_case2" / "config" / "config.js", '"output_dir": "output/"', '"output_dir": "/elsewhere/"')
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "does not run community type 20" in out and "output_dir" in out
    (c1 / "run-mask.nc").unlink()
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "run-mask.nc is missing" in out


def test_another_binary_or_other_run_arguments_are_found(ens, capsys, monkeypatch):
    monkeypatch.setenv("A2MC_DVMDOSTEM_RUN_ARGS", "-p 100 -e 1000 -s 0 -t 0 -n 0")
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "configured run arguments" in out
    monkeypatch.setenv("A2MC_DVMDOSTEM_RUN_ARGS", ens["cfg"]["A2MC_DVMDOSTEM_RUN_ARGS"])
    other = ens["runs"].parent / "other_binary"
    other.write_text("#!/bin/bash\n")
    monkeypatch.setenv("A2MC_MODEL_BINARY", str(other))
    monkeypatch.setenv("A2MC_DVMDOSTEM_BINARY", str(other))
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "not the configured binary" in out


def test_an_input_file_the_config_names_must_exist(ens, capsys):
    js = ens["runs"] / "c_case1" / "config" / "config.js"
    _edit(js, '"output_nc_eq": 1', '"output_nc_eq": 1,\n    "co2_file": "/no/such/co2.nc"')
    rc, out = run(ens, capsys=capsys)
    assert rc == 1 and "/no/such/co2.nc" in out


def test_the_output_a_target_reads_must_be_switched_on(ens, tmp_path, capsys):
    t = tmp_path / "targets.yaml"
    t.write_text("targets:\n  g: {variable: GPP, tape: yearly_eq, time: -1, observed: 1.0}\n"
                 "  v: {variable: VEGC, tape: monthly_tr, time: -1, observed: 1.0}\n"
                 "  z: {variable: NOSUCH, tape: yearly_eq, time: -1, observed: 1.0}\n")
    for n in ("1", "2"):
        (ens["runs"] / f"c_case{n}" / "config" / "output_spec.csv").write_text(
            "Name,Description,Units,Yearly,Monthly,Daily,PFT,Compartments,Layers,Data Type,Placeholder\n"
            "GPP,x,g,y,,invalid,p,,invalid,double,\nVEGC,x,g,y,,invalid,p,c,invalid,double,\n")
    rc, out = run(ens, "--targets-file", str(t), capsys=capsys)
    assert rc == 1 and "target g" not in out
    assert "VEGC is not switched on monthly" in out and "stage 'tr'" in out and "NOSUCH is not a variable" in out


def test_inputs_that_do_not_fit_stop_before_any_case(ens, tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text(LIST.replace("kdcrawc,,", "no_such_parameter,,"))
    argv = [a if a != ens["argv"][1] else str(bad) for a in ens["argv"]]
    assert val.main(argv) == 2 and "name no parameter" in capsys.readouterr().err
    np.savetxt(tmp_path / "m3.txt", np.ones((2, 3)))
    argv = list(ens["argv"]); argv[3] = str(tmp_path / "m3.txt")
    assert val.main(argv) == 2
    np.savetxt(tmp_path / "out.txt", np.array([[500.0, 0.6]]))
    argv = list(ens["argv"]); argv[3] = str(tmp_path / "out.txt")
    assert val.main(argv) == 1 and "outside [50.0, 200.0]" in capsys.readouterr().out


# ----------------------------------------------------------------------------------- the worklist

def _run(case_dir, **env):
    return subprocess.run(["bash", str(case_dir / "submit.sh")], env=dict(os.environ, **env)).returncode


def test_the_worklist_lists_every_case_that_is_not_complete(ens, capsys):
    runs = ens["runs"]
    assert _run(runs / "c_case0") == 0                                   # complete
    assert _run(runs / "c_case1", FAKE_STATUS="-100") == 0               # exits 0, the model says failed
    e2e.make(ens, "c_case3", {}, run=False)                              # never started
    e2e.make(ens, "c_case4", {}, run=False)
    assert _run(runs / "c_case4", FAKE_EXIT="2") != 0                    # failed
    (runs / "c_case5").mkdir()
    (runs / "c_case5" / "A2MC_STARTED").write_text("")                   # interrupted
    assert wl.main(["--run-root", str(runs), "--prefix", "c_case", "--reasons"]) == 0
    cap = capsys.readouterr()
    assert [Path(p).name for p in cap.out.split()] == ["c_case1", "c_case2", "c_case3", "c_case4", "c_case5"]
    for case, why in (("c_case1", "did not run to the end"), ("c_case2", "never started"), ("c_case4", "failed"),
                      ("c_case5", "interrupted")):
        assert f"{case}: " in cap.err and why in cap.err.split(f"{case}: ")[1].split("\n")[0]
    assert "1 complete, 5 to run" in cap.err


def test_a_short_tape_and_a_wrong_prefix_are_not_a_finished_ensemble(ens, tmp_path, capsys):
    runs = ens["runs"]
    for n in ("0", "1", "2"):
        assert _run(runs / f"c_case{n}") == 0
    out = tmp_path / "todo.txt"
    assert wl.main(["--run-root", str(runs), "--prefix", "c_case", "--tape", "yearly_eq", "--years", "4", "--out", str(out)]) == 0
    assert out.read_text() == ""                                         # the stand-in wrote 4 years
    assert wl.main(["--run-root", str(runs), "--prefix", "c_case", "--tape", "yearly_eq", "--years", "5", "--out", str(out)]) == 0
    assert len(out.read_text().split()) == 3
    assert wl.main(["--run-root", str(runs), "--prefix", "c_case", "--tape", "monthly_tr", "--out", str(out)]) == 0
    assert len(out.read_text().split()) == 3                             # no file of that tape
    capsys.readouterr()
    assert wl.main(["--run-root", str(runs), "--prefix", "wrong_"]) == 2
    assert wl.main(["--run-root", str(runs / "nowhere"), "--prefix", "c_case"]) == 2
    assert wl.main(["--run-root", str(runs), "--prefix", "c_case", "--years", "3"]) == 2


# ---------------------------------------------------------------------------- the trajectories

from scripts import extract_dvmdostem_trajectories as trj  # noqa: E402

TARGETS_YAML = ("targets:\n"
                "  gpp_shrub: {variable: GPP, pft: 1, tape: yearly_eq, time: -1, observed: 400.0, units: g}\n"
                "  gpp_total: {variable: GPP, tape: yearly_eq, window: [-2, -1], reduce: mean, observed: 2100.0}\n"
                "  noted_only: {observed: 3.0}\n")


def _extract(ens, tmp_path, *extra, last=3):
    t = tmp_path / "targets.yaml"
    t.write_text(TARGETS_YAML)
    out = tmp_path / "traj.npz"
    rc = trj.main(["--run-root", str(ens["runs"]), "--case-pattern", "c_case{N}", "--first", "0", "--last", str(last),
                   "--targets-file", str(t), "--out", str(out), "--workers", "1", *extra])
    return rc, out


def test_each_row_is_the_scorers_series_and_an_unfinished_case_is_dropped(ens, tmp_path, capsys):
    runs = ens["runs"]
    assert _run(runs / "c_case0") == 0 and _run(runs / "c_case1") == 0
    assert _run(runs / "c_case2", FAKE_STATUS="-100") == 0               # the model says it failed
    rc, out = _extract(ens, tmp_path)
    assert rc == 0
    z = np.load(out)
    assert z["cases"].tolist() == [0, 1] and z["targets"].tolist() == ["gpp_shrub", "gpp_total"]
    assert z["traj"].shape == (2, 2, 4) and z["tapes"].tolist() == ["yearly_eq", "yearly_eq"]
    assert np.allclose(z["traj"][0, 0], 100.0 * np.arange(1, 5))         # the stand-in: cmax of plant type 1 times the year
    assert np.allclose(z["traj"][1, 0], 150.0 * np.arange(1, 5))
    assert np.allclose(z["traj"][0, 1], 600.0 * np.arange(1, 5))         # summed over plant types
    text = capsys.readouterr().out
    assert "dropped case 2: status FAILED" in text and "dropped case 3: no case directory" in text
    assert "kept 2  dropped 2" in text


def test_nothing_is_written_when_a_row_does_not_reproduce_the_scorer(ens, tmp_path, monkeypatch, capsys):
    assert _run(ens["runs"] / "c_case0") == 0
    monkeypatch.setattr(trj, "reduce_row", lambda row, target: 1.0 + float(row[-1]))
    rc, out = _extract(ens, tmp_path, last=0)
    assert rc == 1 and not out.exists() and "do not reproduce the scorer" in capsys.readouterr().err
    rc, out = _extract(ens, tmp_path, "--check", "0", last=0)
    assert rc == 0 and out.exists()


def test_an_unknown_target_and_no_readable_case_stop(ens, tmp_path):
    assert _extract(ens, tmp_path, "--targets", "no_such_target")[0] == 2
    rc, out = _extract(ens, tmp_path)                                     # nothing has run
    assert rc == 1 and not out.exists()


def test_a_folder_of_parameter_files_is_not_read_as_netcdf(tmp_path):
    """The base of a DVM-DOS-TEM case is a folder; the shared file-type test must say no, not raise."""
    sys.path.insert(0, str(REPO / "scripts"))
    from create_adapter_parameter_sample import is_netcdf
    (tmp_path / "parameters").mkdir()
    assert is_netcdf(tmp_path / "parameters") is False


# --------------------------------------------------------------------------- the corner smoke run

def _smoke_env(ens, monkeypatch):
    """What a sourced site config exports, for the scripts the smoke routine runs as child processes."""
    for k, v in ens["cfg"].items():
        if isinstance(v, str):
            monkeypatch.setenv(k, v)
    monkeypatch.setenv("A2MC_MODEL", "dvmdostem")
    monkeypatch.setenv("A2MC_DVMDOSTEM_CMT", "20")
    monkeypatch.delenv("A2MC_VALIDATION_TARGETS", raising=False)
    return ["--run-root", str(ens["runs"].parent / "smoke"), "--param-list", ens["argv"][1],
            "--base-param", str(ens["base"] / "parameters"), "--dry-run"]


def test_the_corner_smoke_run_stages_two_cases_and_checks_them_with_this_models_validator(ens, monkeypatch, capsys):
    from scripts import run_dvmdostem_smoke_ensemble as smoke
    from scripts import run_smoke_ensemble as shared
    argv = _smoke_env(ens, monkeypatch)
    called = []
    real = shared._script
    monkeypatch.setattr(shared, "_script", lambda name, a, env: (called.append(name), real(name, a, env))[1])
    assert smoke.main(argv) == 0
    assert called == ["materialize_adapter_ensemble.py", "validate_dvmdostem_ensemble.py"]
    root = ens["runs"].parent / "smoke"
    low = (root / "smoke_case1" / "parameters" / "cmt_calparbgc.txt").read_text()
    high = (root / "smoke_case2" / "parameters" / "cmt_calparbgc.txt").read_text()
    assert "50.0" in low and "200.0" in high                              # cmax of plant type 1 at its two bounds
    assert "2 cases staged and checked, nothing submitted" in capsys.readouterr().out


def test_the_validator_the_file_based_models_share_does_not_pass_a_folder_of_parameter_files(ens, monkeypatch, capsys):
    """Why this model gives its own: with the shared validator the routine must stop, not pass."""
    from scripts import run_smoke_ensemble as shared
    argv = _smoke_env(ens, monkeypatch)
    assert shared.run_corner_smoke("dvmdostem", None, "", argv) == 1
    assert "nothing was submitted" in capsys.readouterr().err


def test_a_failing_check_stops_the_smoke_run_before_any_submission(ens, monkeypatch, capsys):
    from scripts import run_dvmdostem_smoke_ensemble as smoke
    from scripts import run_smoke_ensemble as shared
    argv = [a for a in _smoke_env(ens, monkeypatch) if a != "--dry-run"]
    real = shared._script
    monkeypatch.setattr(shared, "_script", lambda name, a, env: 1 if name.startswith("validate_") else real(name, a, env))
    monkeypatch.setattr("models.registry.get_model", lambda name: pytest.fail("a failed check must not reach the submission"))
    assert smoke.main(argv) == 1
    assert "nothing was submitted" in capsys.readouterr().err
