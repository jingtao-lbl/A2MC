"""Tests for the ecosys ensemble validator.

visibility: public

A two-cell base deck (one scene, two plant slots each reading a copy of the committed plant-type
fixture) and a baseline and two cases materialized from a two-row matrix through the backend must
validate clean, with targets whose columns are switched on. Each way a case can differ from its
design must fail its own check: a sampled value that is not the matrix cell; a field the list does
not sample changed; another file of the deck changed or missing; a value outside its bounds; a run
script that runs another binary; a target whose column is switched off; a list row naming a slot
the deck does not have; a later scene that gives a sampled slot another plant-type file.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_validate_ecosys_ensemble.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.ecosys")
from models import registry  # noqa: E402
from models.ecosys.parameter_parser import write_values  # noqa: E402
from scripts import validate_ecosys_ensemble as v  # noqa: E402

FIXTURE_PLANT = REPO / "models" / "ecosys" / "tests" / "fixtures" / "ndlf62"
SCENE = ["w1950", "o1950", "NO", "pm"] + ["NO"] * 5 + ["dc"] + ["NO"] * 4
ON = (1, 51, 52)
X = np.array([[50.0, 0.04], [60.0, 0.05]])            # VCMX of slot 1, CNLF of slot 2


def write_deck(base: Path, scenes=(SCENE,), extra_pm=None):
    base.mkdir(parents=True)
    lines = ["1 1 2 1 0", "site", "topo", "1 1", f"{len(scenes)} 1"]
    for s in scenes:
        lines += s
    (base / "runscript").write_text("\n".join(lines + ["0 0", ""]))
    (base / "o1950").write_text("01011950 31121950\n")
    (base / "o1951").write_text("01011951 31121951\n")
    (base / "pm").write_text("1 1 2 1 2\nptya plnta ptyb plntb\n")
    if extra_pm:
        (base / "pm2").write_text(extra_pm)
    for f in ("ptya", "ptyb", "ptyc"):
        shutil.copy(FIXTURE_PLANT, base / f)
    for f in ("site", "topo", "w1950", "w1951", "plnta", "plntb", "plntc"):
        (base / f).write_text("x\n")
    (base / "dc").write_text("\r\n".join(["0101", "3112"] + ["YES" if k in ON else "NO" for k in range(1, 101)]) + "\r\n")


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    base, runs = tmp_path / "base", tmp_path / "runs"
    write_deck(base)
    exe = tmp_path / "ecosys.x"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    cfg = {"A2MC_OUTPUT_DIR": str(runs), "A2MC_MODEL_BINARY": str(exe), "A2MC_ECOSYS_RUNSCRIPT": "runscript",
           "A2MC_MODEL_RUNTEMPLATE": str(REPO / "models" / "ecosys" / "runtemplates" / "local_standalone.sh.tmpl")}
    be = registry.get_model("ecosys")
    ids = ["VCMX_1", "CNLF_2"]
    for i, row in [(0, None)] + list(enumerate(X, start=1)):
        mods = {} if row is None else dict(zip(ids, row))
        be.write_parameter_file(base, mods, runs / f"c_{i}")
        be.create_case(f"c_{i}", runs / f"c_{i}", cfg)
    (tmp_path / "list.csv").write_text("name,pft,lower_bound,upper_bound\nVCMX,1,30,90\nCNLF,2,0.02,0.08\n")
    np.savetxt(tmp_path / "matrix.txt", X)
    (tmp_path / "targets.yaml").write_text(
        "model: ecosys\ntargets:\n  shoot:\n    variable: SHOOT_C\n    tape: plant_daily_carbon\n    cell: [2, 1]\n"
        "    year: 1950\n    observed: 1.0\n")
    argv = ["--param-list", str(tmp_path / "list.csv"), "--matrix", str(tmp_path / "matrix.txt"), "--run-root", str(runs),
            "--base-param", str(base), "--case-pattern", "c_{N}", "--runscript", "runscript", "--binary", str(exe),
            "--expect-baseline"]
    return {"base": base, "runs": runs, "argv": argv, "tmp": tmp_path, "exe": exe}


def run(world, capsys, *extra):
    rc = v.main(world["argv"] + list(extra))
    return rc, capsys.readouterr()


def test_a_design_materialized_through_the_backend_validates(world, capsys):
    rc, out = run(world, capsys, "--targets-file", str(world["tmp"] / "targets.yaml"))
    assert rc == 0, out.out + out.err
    assert "3 case(s) validated" in out.out


def test_a_sampled_value_that_is_not_the_matrix_cell_fails(world, capsys):
    np.savetxt(world["tmp"] / "matrix.txt", X + np.array([[1.0, 0.0], [0.0, 0.0]]))
    rc, out = run(world, capsys)
    assert rc == 1 and "c_1" in out.out and "ptya VCMX: case holds 50.0, the design says 51.0" in out.out


def test_a_field_the_list_does_not_sample_changed_fails(world, capsys):
    f = world["runs"] / "c_2" / "ptya"
    write_values(f, {"CNLF": 0.07}, f, kind="plant_type")
    rc, out = run(world, capsys)
    assert rc == 1 and "c_2" in out.out and "ptya CNLF" in out.out and "does not sample it" in out.out


def test_another_file_changed_or_missing_fails(world, capsys):
    (world["runs"] / "c_1" / "o1950").write_text("01011950 30121950\n")
    (world["runs"] / "c_2" / "w1950").unlink()
    rc, out = run(world, capsys)
    assert rc == 1 and "o1950 differs from the base" in out.out and "w1950 is missing" in out.out


def test_a_value_outside_its_bounds_fails(world, capsys):
    (world["tmp"] / "list.csv").write_text("name,pft,lower_bound,upper_bound\nVCMX,1,30,55\nCNLF,2,0.02,0.08\n")
    rc, out = run(world, capsys)
    assert rc == 1 and "bounds" in out.out and "VCMX_1: sampled [50, 60] outside [30.0, 55.0]" in out.out


def test_a_run_script_for_another_binary_fails(world, capsys):
    other = world["tmp"] / "other.x"
    other.write_text("#!/bin/sh\n")
    sh = world["runs"] / "c_1" / "submit.sh"
    sh.write_text(sh.read_text().replace(str(world["exe"]), str(other)))
    rc, out = run(world, capsys)
    assert rc == 1 and "not the configured binary" in out.out


def test_a_target_whose_column_is_switched_off_fails(world, capsys):
    t = world["tmp"] / "targets.yaml"
    t.write_text(t.read_text().replace("SHOOT_C", "ROOT_C"))
    rc, out = run(world, capsys, "--targets-file", str(t))
    assert rc == 1 and "ROOT_C" in out.out and "is not switched on in control file 'dc'" in out.out


def test_a_slot_the_deck_does_not_have_is_an_input_error(world, capsys):
    (world["tmp"] / "list.csv").write_text("name,pft,lower_bound,upper_bound\nVCMX,3,30,90\nCNLF,2,0.02,0.08\n")
    rc, out = run(world, capsys)
    assert rc == 2 and "VCMX_3" in out.err


def _smoke_argv(world, monkeypatch):
    """What a sourced site config exports, for the scripts the corner smoke run starts as child processes."""
    monkeypatch.setenv("A2MC_MODEL_BINARY", str(world["exe"]))
    monkeypatch.setenv("A2MC_MODEL_RUNTEMPLATE",
                       str(REPO / "models" / "ecosys" / "runtemplates" / "local_standalone.sh.tmpl"))
    monkeypatch.delenv("A2MC_VALIDATION_TARGETS", raising=False)
    return ["--run-root", str(world["tmp"] / "smoke"), "--param-list", str(world["tmp"] / "list.csv"),
            "--base-param", str(world["base"]), "--dry-run"]


def test_the_corner_smoke_run_stages_two_decks_and_checks_them_with_this_models_validator(world, monkeypatch, capfd):
    # capfd, not capsys: the validator runs as a child process and prints to the file descriptor
    from scripts import run_ecosys_smoke_ensemble as smoke
    assert smoke.main(_smoke_argv(world, monkeypatch)) == 0, capfd.readouterr()
    out = capfd.readouterr().out
    assert "2 case(s) validated" in out and "nothing submitted" in out
    # the validator the file-based models share expects one parameter file named after the base, and
    # an ecosys case is a deck: run through it, the same corners are refused
    from scripts import run_smoke_ensemble as shared
    assert shared.run_corner_smoke("ecosys", None, "", _smoke_argv(world, monkeypatch)) == 1


def test_a_later_scene_that_gives_the_slot_another_file_fails(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    base = tmp_path / "base"
    second = ["w1951", "o1951", "NO", "pm2"] + ["NO"] * 5 + ["dc"] + ["NO"] * 4
    write_deck(base, scenes=(SCENE, second), extra_pm="1 1 2 1 2\nptyc plntc ptyb plntb\n")
    ids, bad = v.slot_files(base, "runscript", ["VCMX_1", "CNLF_2"])
    assert "CNLF_2" in ids and any("VCMX_1" in b and "scene 2 (pm2)" in b and "ptyc" in b for b in bad)
