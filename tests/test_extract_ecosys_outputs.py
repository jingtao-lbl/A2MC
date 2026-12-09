"""Tests for the ecosys output-registry check against a run's files.

visibility: public

A small run directory (a runscript naming one daily carbon control file, the control file, a soil
and a plant output file whose headers are the registry's names for the selected slots) must pass.
Each way the registry and a run can disagree must fail: two header names swapped; a selected slot
the registry has no column for; a file whose suffix no output-control entry names; one control
file named by two entries. The header is read by its fixed widths, so a 16-character name with no
space after it stays one name. A missing runscript is an input error (exit 2).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_extract_ecosys_outputs.py -v

Author: Jing Tao with Claude Code
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from models.ecosys.output_parser import registry  # noqa: E402
from scripts import extract_ecosys_outputs as ex  # noqa: E402

REG = registry()


def names(tape, slots):
    by_slot = {int(c["slot"]): c["name"] for c in REG["tapes"][tape]["columns"]}
    return [by_slot[k] for k in slots]


def header(cols, hourly=False):
    return "    DOY     " + "DATE    " + ("HOUR    " if hourly else "") + "".join(f"{c:<16}" for c in cols)


def make_run(tmp_path, soil_cols=None, outputs=("NO",) * 5 + ("dc",) + ("NO",) * 4, on=(1, 2, 51, 52)):
    run = tmp_path / "run"
    (run / "outputs").mkdir(parents=True)
    scene = ["weather", "opts", "NO", "NO"] + list(outputs)
    (run / "runscript").write_text("\n".join(["1 1 1 1 0", "site", "topo", "1 1", "1 1"] + scene + ["0 0", ""]))
    (run / "dc").write_text("\r\n".join(["0101", "3112"] + ["YES" if k in on else "NO" for k in range(1, 101)]) + "\r\n")
    soil = soil_cols if soil_cols is not None else names("soil_daily_carbon", [k for k in on if k <= 50])
    plant = names("plant_daily_carbon", [k for k in on if k > 50])
    (run / "outputs" / "010101950dc.txt").write_text(header(soil) + "\n   1.000    19500101" + "  0.10000000E+01" * len(soil) + "\n")
    (run / "outputs" / "010111950dc.txt").write_text(header(plant) + "\n")
    return run


def test_a_run_the_registry_describes_passes(tmp_path):
    run = make_run(tmp_path)
    problems, inv, n = ex.check_run(run, "runscript", ex.REGISTRY)
    assert problems == [] and n == 2
    assert inv["soil_daily_carbon"]["selected_slots"] == [1, 2]
    assert inv["plant_daily_carbon"]["plant_slots"] == [1]
    assert ex.main(["--run", str(run)]) == 0


def test_two_header_names_swapped_fail(tmp_path):
    run = make_run(tmp_path, soil_cols=list(reversed(names("soil_daily_carbon", [1, 2]))))
    problems, _, _ = ex.check_run(run, "runscript", ex.REGISTRY)
    assert any("soil_daily_carbon" in p and "differ from the registry at column 3" in p for p in problems)
    assert ex.main(["--run", str(run)]) == 1


def test_a_selected_slot_with_no_registry_column_fails(tmp_path):
    # soil daily carbon has no column for slots 33-40 (fouts.f leaves them unused)
    missing = next(k for k in range(1, 51) if k not in {int(c["slot"]) for c in REG["tapes"]["soil_daily_carbon"]["columns"]})
    run = make_run(tmp_path, soil_cols=names("soil_daily_carbon", [1]) + ["X"], on=(1, missing, 51))
    problems, _, _ = ex.check_run(run, "runscript", ex.REGISTRY)
    assert any(f"switches on slot {missing}, which the registry has no column for" in p for p in problems)


def test_a_file_no_entry_names_fails(tmp_path):
    run = make_run(tmp_path)
    (run / "outputs" / "010101950zz.txt").write_text(header(["A"]) + "\n")
    problems, _, _ = ex.check_run(run, "runscript", ex.REGISTRY)
    assert any("010101950zz.txt" in p and "names a control file 'zz'" in p for p in problems)


def test_one_control_file_named_by_two_entries_fails(tmp_path):
    run = make_run(tmp_path, outputs=("NO",) * 5 + ("dc", "dc") + ("NO",) * 3)
    problems, _, _ = ex.check_run(run, "runscript", ex.REGISTRY)
    assert any("named by output-control entries 6 and 7" in p for p in problems)


def test_a_sixteen_character_name_stays_one_name():
    line = header(["ABCDEFGHIJKLMNOP", "NEXT"])
    assert "ABCDEFGHIJKLMNOPNEXT" in line                       # no space between the two
    assert ex.header_names(line, hourly=False) == ["DOY", "DATE", "ABCDEFGHIJKLMNOP", "NEXT"]
    assert ex.header_names(header(["X"], hourly=True), hourly=True) == ["DOY", "DATE", "HOUR", "X"]


def test_a_missing_runscript_is_an_input_error(tmp_path):
    (tmp_path / "empty").mkdir()
    assert ex.main(["--run", str(tmp_path / "empty")]) == 2
