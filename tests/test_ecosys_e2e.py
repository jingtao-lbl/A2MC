"""End-to-end test of the ecosys adapter: a deck perturbed, a case made, run, judged and scored.

visibility: public

The offline chain needs no model binary: a stand-in executable written by the test reads the
case's runscript on standard input, as `ecosys.x` does, takes each plant slot's VCMX from the
plant-type file that slot reads in the case's own deck, and writes per-cell output files in the
model's layout, so every step of the backend is exercised on the files it really handles. The
deck has two grid cells, so a target must name its cell. What must fail is made to fail: a run
that stops short of the last day (exit 0 is not the verdict), a run that exits non-zero, a target
with no registry tape, no cell, an unknown year or plant slot, a column the control file did not
switch on, an id that names no field or slot, a site config missing what a case needs, and a run
template left with placeholders. The output-registry check (`scripts/extract_ecosys_outputs.py`)
is run on the stand-in's files too.

Where the archived binary is named by a sourced ecosys site config (`A2MC_ECOSYS_BINARY`) and the
checkout (`A2MC_MODEL_PATH`) holds the model's own sample run, the chain also runs the real model
for one year of that sample, base and perturbed. It is skipped otherwise: each real case takes
about 40 seconds on a login node.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosys_e2e.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.ecosys")
from models import registry  # noqa: E402
from models.ecosys.backend import split_id  # noqa: E402
from scripts import extract_ecosys_outputs as registry_check  # noqa: E402
from tools.model_evaluate_case import evaluate_model_case  # noqa: E402

FIXTURE_PLANT = REPO / "models" / "ecosys" / "tests" / "fixtures" / "ndlf62"
RUNSCRIPT = "\n".join(["1 1 2 1 0", "site", "topo", "1 1", "1 1",
                       "w1950", "o1950", "NO", "pm"] + ["NO"] * 5 + ["dc"] + ["NO"] * 4 + ["0 0", ""])
ON = (1, 51, 52)               # RESIDUE_C on the soil daily carbon tape; SHOOT_C and LEAF_C on the plant one

# A stand-in for ecosys.x: per cell, RESIDUE_C = 100 * column + day; per plant slot, from day 152
# to 243 only (a plant row is written only while the plant type is present), SHOOT_C = VCMX * column
# and LEAF_C = VCMX / 2, VCMX read from the plant-type file the slot reads.
FAKE = r'''#!{python}
import os, sys
sys.path.insert(0, {repo!r})
from pathlib import Path
from models.ecosys.deck import parse_runscript, plant_slots
from models.ecosys.output_parser import output_file_name
from models.ecosys.parameter_parser import EcosysParameterParser
if os.environ.get("FAKE_EXIT"):
    sys.exit(int(os.environ["FAKE_EXIT"]))
Path("stdin_runscript").write_text(sys.stdin.read())
rs = parse_runscript(Path("."), "stdin_runscript")
def write(path, cols, rows):
    with open(path, "w") as f:
        f.write("    DOY     DATE    " + "".join("%-16s" % c for c in cols) + "\n")
        for d, vals in rows:
            f.write("%8.3f    %-8s" % (d, "01011950") + "".join("%16.8E" % v for v in vals) + "\n")
os.makedirs("outputs", exist_ok=True)
for s in rs.scenes:
    ctl = s.outputs[5]
    n = int(os.environ.get("FAKE_DAYS") or (366 if s.year % 4 == 0 else 365))
    slots = plant_slots(Path("."), s.plant_management)
    for c, r in rs.cells:
        nan_from = int(os.environ.get("FAKE_NAN_FROM_DAY") or 0)
        write("outputs/" + output_file_name(c, r, 0, s.year, ctl), ["RESIDUE_C"],
              [(d, [float("nan") if nan_from and d >= nan_from else 100.0 * c + d]) for d in range(1, n + 1)])
        for z, ptf in enumerate(slots.get((c, r), []), start=1):
            vcmx = EcosysParameterParser().parse(Path(ptf), kind="plant_type")["VCMX"].value
            write("outputs/" + output_file_name(c, r, z, s.year, ctl), ["SHOOT_C", "LEAF_C"],
                  [(d, [vcmx * c, vcmx / 2]) for d in range(152, min(243, n) + 1)])
'''


@pytest.fixture()
def world(tmp_path, monkeypatch):
    # The backend's parameter writer takes no config (the shared contract), so it reads the
    # runscript's name from the environment the site config sets.
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    base = tmp_path / "base"
    base.mkdir()
    (base / "runscript").write_text(RUNSCRIPT)
    (base / "o1950").write_text("01011950 31121950\n")
    (base / "pm").write_text("1 1 2 1 2\nptya plnta ptyb plntb\n")
    for f in ("ptya", "ptyb"):
        shutil.copy(FIXTURE_PLANT, base / f)
    for f in ("site", "topo", "w1950", "plnta", "plntb"):
        (base / f).write_text("")
    (base / "dc").write_text("\r\n".join(["0101", "3112"] + ["YES" if k in ON else "NO" for k in range(1, 101)]) + "\r\n")
    exe = tmp_path / "fake_ecosys"
    exe.write_text(FAKE.format(python=sys.executable, repo=str(REPO)))
    exe.chmod(0o755)
    cfg = {"A2MC_OUTPUT_DIR": str(tmp_path / "runs"), "A2MC_MODEL_BINARY": str(exe), "A2MC_ECOSYS_RUNSCRIPT": "runscript",
           "A2MC_MODEL_RUNTEMPLATE": str(REPO / "models" / "ecosys" / "runtemplates" / "local_standalone.sh.tmpl"),
           "A2MC_BASE_PARAM_FILE": str(base), "A2MC_EXEC_MODE": "local"}
    return {"be": registry.get_model("ecosys"), "base": base, "cfg": cfg, "runs": tmp_path / "runs"}


def make(world, case, mods, run=True, env=None):
    be, deck = world["be"], world["runs"] / case
    be.write_parameter_file(world["base"], mods, deck)
    cd = be.create_case(case, deck, world["cfg"])
    rc = None
    if run:
        rc = subprocess.run(["bash", str(cd / "submit.sh")], env=dict(os.environ, **(env or {})),
                            capture_output=True).returncode
    return cd, rc


VCMX = 45.0                     # the fixture's value, in both plant slots
TARGETS = [
    {"name": "shoot_c_cell2_slot1", "variable": "SHOOT_C", "tape": "plant_daily_carbon", "cell": [2, 1], "pft": 1,
     "year": 1950, "window": [182, 243], "reduce": "mean", "observed": 2 * VCMX},
    {"name": "leaf_c_cell1_both", "variable": "LEAF_C", "tape": "plant_daily_carbon", "cell": [1, 1],
     "year": 1950, "window": [200, 200], "reduce": "last", "observed": VCMX},
    {"name": "residue_c_cell2", "variable": "RESIDUE_C", "tape": "soil_daily_carbon", "cell": [2, 1],
     "year": 1950, "window": [365, 365], "reduce": "last", "observed": 565.0},
]


def test_an_id_is_a_name_and_its_plant_slot():
    assert split_id("VCMX_3") == ("VCMX", 3) and split_id("CNLF_1") == ("CNLF", 1)
    for bad in ("VCMX", "VCMX_x", ""):
        with pytest.raises(KeyError):
            split_id(bad)


def test_the_chain_writes_runs_judges_and_scores(world):
    be = world["be"]
    cd, rc = make(world, "c_case1", {})
    assert rc == 0 and be.check_case_status(cd) == "COMPLETED"
    total, _errors, sim = evaluate_model_case(cd, TARGETS, backend=be)
    assert sim == pytest.approx({"shoot_c_cell2_slot1": 90.0, "leaf_c_cell1_both": 45.0, "residue_c_cell2": 565.0})
    assert total == pytest.approx(0.0, abs=1e-12)
    problems, inv, n = registry_check.check_run(cd, "runscript", registry_check.REGISTRY)
    assert problems == [] and n == 6 and inv["plant_daily_carbon"]["plant_slots"] == [1, 2]

    cd2, _ = make(world, "c_case2", {"VCMX_1": 90.0})
    assert be.read_list_value(cd2, "VCMX_1") == 90.0 and be.read_list_value(cd2, "VCMX_2") == VCMX
    _t, _e, sim2 = evaluate_model_case(cd2, TARGETS, backend=be)
    assert sim2 == pytest.approx({"shoot_c_cell2_slot1": 180.0, "leaf_c_cell1_both": 67.5, "residue_c_cell2": 565.0})


def test_a_case_is_a_copy_and_the_base_stays_as_it_was(world):
    be = world["be"]
    cd, _ = make(world, "c_case1", {"VCMX_2": 1.0}, run=False)
    assert be.check_case_status(cd) == "PENDING"
    assert (cd / "ptyb").read_bytes() != FIXTURE_PLANT.read_bytes() and (cd / "ptya").read_bytes() == FIXTURE_PLANT.read_bytes()
    assert (world["base"] / "ptyb").read_bytes() == FIXTURE_PLANT.read_bytes()
    sh = (cd / "submit.sh").read_text()
    assert "{{" not in sh and world["cfg"]["A2MC_MODEL_BINARY"] in sh and "< runscript" in sh
    assert "outputs/010101950dc.txt" in sh                     # the last scene's first-cell soil file is the verdict
    assert (cd / "ecosys_runscript.txt").read_text().strip() == "runscript"


def test_a_process_that_exits_zero_is_not_a_case_that_ran(world):
    be = world["be"]
    cd, rc = make(world, "c_short", {}, env={"FAKE_DAYS": "200"})
    assert rc == 0 and (cd / "A2MC_COMPLETED").exists()
    assert be.check_case_status(cd) == "FAILED"                # 200 daily rows, not the year's 365
    cd, rc = make(world, "c_crash", {}, env={"FAKE_EXIT": "3"})
    assert rc != 0 and be.check_case_status(cd) == "FAILED"
    cd, rc = make(world, "c_nan", {}, env={"FAKE_NAN_FROM_DAY": "13"})     # every row written, state NaN from day 13
    assert rc == 0 and (cd / "A2MC_COMPLETED").exists() and be.check_case_status(cd) == "FAILED"


def test_what_cannot_be_scored_is_refused(world):
    be = world["be"]
    cd, _ = make(world, "c_case1", {})
    one = {"name": "x", "variable": "SHOOT_C", "tape": "plant_daily_carbon", "cell": [1, 1], "year": 1950,
           "window": [200, 200], "reduce": "last", "observed": 1.0}
    cases = [
        ({k: v for k, v in one.items() if k != "tape"}, KeyError, "output registry"),
        ({k: v for k, v in one.items() if k != "cell"}, KeyError, "grid cells"),
        (dict(one, year=1951), KeyError, "year 1951"),
        (dict(one, pft=6), IndexError, "outside 1..5"),
        (dict(one, tape="plant_hourly_carbon"), NotImplementedError, "hourly"),
        (dict(one, variable="ROOT_C"), KeyError, "switch it on"),
        (dict(one, cell=[3, 1]), KeyError, "not in the deck's grid"),
    ]
    for target, exc, match in cases:
        with pytest.raises(exc, match=match):
            evaluate_model_case(cd, [target], backend=be)


def test_what_cannot_be_written_or_made_is_refused(world, monkeypatch):
    be, base = world["be"], world["base"]
    for mods, exc in (({"VCMX_3": 1.0}, KeyError), ({"NOTAFIELD_1": 1.0}, KeyError), ({"VCMX": 1.0}, KeyError)):
        with pytest.raises(exc):
            be.write_parameter_file(base, mods, world["runs"] / "x")
    with pytest.raises(NotImplementedError):              # the deck is one surface; these labels name its parts
        be.write_parameter_file(base, {}, world["runs"] / "x", surface="quaternary")
    with pytest.raises(ValueError, match="site ids only"):  # secondary is the site file's label, not a plant id's
        be.write_parameter_file(base, {"VCMX_1": 1.0}, world["runs"] / "x", surface="secondary")
    monkeypatch.delenv("A2MC_ECOSYS_RUNSCRIPT")
    with pytest.raises(KeyError, match="A2MC_ECOSYS_RUNSCRIPT"):
        be.write_parameter_file(base, {"VCMX_1": 1.0}, world["runs"] / "y")
    for drop, match in (("A2MC_OUTPUT_DIR", "A2MC_OUTPUT_DIR"), ("A2MC_MODEL_BINARY", "BINARY"),
                        ("A2MC_ECOSYS_RUNSCRIPT", "A2MC_ECOSYS_RUNSCRIPT"), ("A2MC_MODEL_RUNTEMPLATE", "RUNTEMPLATE")):
        cfg = {k: v for k, v in world["cfg"].items() if k != drop}
        with pytest.raises(KeyError, match=match):
            be.create_case("c_x", base, cfg)


def test_a_run_template_is_rendered_whole_or_refused(world):
    be = world["be"]
    cfg = dict(world["cfg"], A2MC_MODEL_RUNTEMPLATE=str(REPO / "models" / "ecosys" / "runtemplates" / "hpc_standalone.sh.tmpl"),
               A2MC_HPC_ACCOUNT="acct", A2MC_HPC_WALLTIME="00:30:00")
    sh = (be.create_case("c_tmpl", world["base"], cfg) / "submit.sh").read_text()
    assert "{{" not in sh and "#SBATCH --account=acct" in sh and "#SBATCH --time=00:30:00" in sh
    assert "ulimit -s unlimited" in sh and "A2MC_COMPLETED" in sh
    with pytest.raises(KeyError, match="ACCOUNT"):
        be.create_case("c_tmpl2", world["base"], dict(cfg, A2MC_HPC_ACCOUNT=""))
    with pytest.raises(ValueError, match="placeholders"):
        be.create_case("c_tmpl3", world["base"], dict(cfg, A2MC_HPC_WALLTIME="<HH:MM:SS>"))


REAL_BIN = os.environ.get("A2MC_ECOSYS_BINARY", "")
SAMPLE = Path(os.environ.get("A2MC_MODEL_PATH", "/nonexistent")) / "examples" / "sample_run"


def one_year_runscript(src: Path, dst: Path) -> None:
    """The sample runscript cut to its first scenario of one scene, then the closing 0 0."""
    lines = src.read_text().replace("\r", "").split("\n")
    head, block, nay = lines[:3], lines[3].split(), lines[4].split()
    assert block[0] != "0" and nay[0] != "0", f"{src}: no first scenario"
    dst.write_text("\n".join(head + ["1 1", "1 1"] + lines[5:5 + 14] + ["0 0", ""]))


@pytest.mark.skipif(not (REAL_BIN and os.access(REAL_BIN, os.X_OK) and (SAMPLE / "runscript_test").is_file()),
                    reason="no ecosys site config sourced (A2MC_ECOSYS_BINARY), or the checkout has no examples/sample_run")
def test_the_real_model_runs_a_case_the_backend_made(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript_e2e")
    base = tmp_path / "base"
    shutil.copytree(SAMPLE, base)
    one_year_runscript(SAMPLE / "runscript_test", base / "runscript_e2e")
    be = registry.get_model("ecosys")
    cfg = {"A2MC_OUTPUT_DIR": str(tmp_path / "runs"), "A2MC_MODEL_BINARY": REAL_BIN, "A2MC_ECOSYS_RUNSCRIPT": "runscript_e2e",
           "A2MC_MODEL_RUNTEMPLATE": str(REPO / "models" / "ecosys" / "runtemplates" / "local_standalone.sh.tmpl")}
    peaks = {}
    for case, mods in (("r_case1", {}), ("r_case2", {"VCMX_1": 0.5 * be.read_list_value(base, "VCMX_1")})):
        deck = tmp_path / "runs" / case
        be.write_parameter_file(base, mods, deck)
        cd = be.create_case(case, deck, cfg)
        assert subprocess.run(["bash", str(cd / "submit.sh")], capture_output=True).returncode == 0
        assert be.check_case_status(cd) == "COMPLETED"
        assert registry_check.check_run(cd, "runscript_e2e", registry_check.REGISTRY)[0] == []
        ex = be.extract_history_variables(cd, ["GPP"], tape="plant_daily_carbon")
        series = be.select_group_series(ex["GPP"], {"variable": "GPP", "pft": 1})
        peaks[case] = float(np.nanmax(series))
    assert np.isfinite(list(peaks.values())).all() and peaks["r_case1"] != peaks["r_case2"]


TEMPLATE_TARGETS = REPO / "use_cases" / "TEMPLATE" / "validation" / "ecosys_template_targets.yaml"


def template_target_problems(path: Path) -> list:
    """Each target of a targets file whose tape is not a registry tape, or whose column is not on it."""
    import yaml
    from models.ecosys.output_parser import registry as output_registry
    tapes = output_registry()["tapes"]
    bad = []
    for name, t in (yaml.safe_load(Path(path).read_text()).get("targets") or {}).items():
        if t.get("tape") not in tapes:
            bad.append(f"{name}: tape {t.get('tape')!r} is not a registry tape")
        elif t.get("variable") not in {c["name"] for c in tapes[t["tape"]]["columns"]}:
            bad.append(f"{name}: {t.get('variable')} is not a column of {t['tape']}")
        elif t.get("reduce") not in (None, "mean", "last", "max"):
            bad.append(f"{name}: reduce {t.get('reduce')!r} is not one the scorer has")
    return bad


def test_the_template_targets_name_registry_tapes_and_columns():
    # every new ecosys case starts from this file, so a tape it names wrongly reaches every case
    assert template_target_problems(TEMPLATE_TARGETS) == []


def test_the_trajectories_are_the_scorers_series_and_an_unfinished_case_is_dropped(world, tmp_path):
    import yaml
    from scripts import extract_ecosys_trajectories as trj
    for case, mods in (("c_case1", {}), ("c_case2", {"VCMX_1": 90.0})):
        make(world, case, mods)
    make(world, "c_case3", {}, run=False)                       # never run: dropped, not padded
    tf = tmp_path / "targets.yaml"
    tf.write_text(yaml.safe_dump({"model": "ecosys", "targets": {t["name"]: {k: v for k, v in t.items() if k != "name"}
                                                                   for t in TARGETS}}, sort_keys=False))
    out = tmp_path / "traj.npz"
    rc = trj.main(["--run-root", str(world["runs"]), "--case-pattern", "c_case{N}", "--first", "1", "--last", "3",
                   "--targets-file", str(tf), "--out", str(out), "--workers", "1"])
    assert rc == 0
    d = np.load(out)
    assert d["traj"].shape == (2, 3, 367) and list(d["cases"]) == [1, 2]
    assert list(d["cells"]) == ["2,1", "1,1", "2,1"] and list(d["years"]) == [1950] * 3
    shoot = d["traj"][:, list(d["targets"]).index("shoot_c_cell2_slot1"), :]
    assert shoot[0, 200] == pytest.approx(90.0) and shoot[1, 200] == pytest.approx(180.0)
    assert np.isnan(shoot[0, 100])                              # the plant file has no row before day 152
    rows = {t["name"]: d["traj"][0, i].astype(np.float64) for i, t in enumerate(TARGETS)}
    assert trj.check_against_scorer(world["runs"] / "c_case1", TARGETS, rows) == []
    rows["residue_c_cell2"] = rows["residue_c_cell2"] + 1.0     # a row that is not the scorer's
    assert any("residue_c_cell2" in p for p in trj.check_against_scorer(world["runs"] / "c_case1", TARGETS, rows))


def test_a_day_falls_in_its_month_by_the_models_own_leap_rule():
    from tools.ecosys_validate_against_observations import day_month
    assert day_month(1950, 59) == 2 and day_month(1950, 60) == 3       # a common year: day 60 is 1 March
    assert day_month(1952, 60) == 2 and day_month(1952, 61) == 3       # a leap year: day 60 is 29 February
    assert day_month(1900, 60) == 2                                     # ecosys: divisible by 4, no century rule
    assert day_month(1950, 365) == 12 and day_month(1952, 366) == 12
    with pytest.raises(ValueError):
        day_month(1950, 366)


def test_the_validation_reader_gives_monthly_means_per_cell_and_slot(world):
    from tools.ecosys_validate_against_observations import make_simulate_run
    cd, _ = make(world, "c_case1", {})
    sim = make_simulate_run()
    pts = [(1950, 7, 1.0, 0.1), (1950, 1, 1.0, 0.1), (1950, 12, 1.0, 0.1)]
    shoot = {"model": {"variable": "SHOOT_C", "tape": "plant_daily_carbon", "cell": [2, 1], "pft": 1}}
    got = sim(cd, "shoot", shoot, pts)
    assert got[0] == pytest.approx(2 * VCMX) and np.isnan(got[1]) and np.isnan(got[2])   # no plant rows in Jan, Dec
    residue = {"model": {"variable": "RESIDUE_C", "tape": "soil_daily_carbon", "cell": [1, 1], "scale": 2.0}}
    assert sim(cd, "residue", residue, [(1950, 1, 1.0, 0.1)])[0] == pytest.approx(2 * (100.0 + 16.0))  # mean of days 1-31
    for bad in ({"variable": "SHOOT_C", "cell": [2, 1]},                                   # no tape
                {"variable": "SHOOT_C", "tape": "plant_daily_carbon"},                    # no cell on a two-cell deck
                {"variable": ["SHOOT_C", "LEAF_C"], "tape": "plant_daily_carbon", "cell": [1, 1]}):
        assert sim(cd, "x", {"model": bad}, pts) is None
