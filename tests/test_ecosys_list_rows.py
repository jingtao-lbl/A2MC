"""Tests for the ecosys backend's parameter-list rows, which `scripts/model_generate_bounds.py` drafts a list from.

visibility: public

The base of an ecosys case is a DECK, a directory, and each plant slot of its first scene reads its own
plant-type file. A seed parameter must therefore give one row per slot, `pft` the slot and `value` that
slot's file's value, and the rows must be ids the writer and `read_list_value` accept. Each refusal is
tested too: a base that is a file, a field no plant-type file holds, an integer type flag, a slot the
deck does not have. Finally the generator itself, run on the deck, must write those rows.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosys_list_rows.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import csv
import importlib
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.ecosys")
from models import registry  # noqa: E402
from models.ecosys.parameter_parser import EcosysParameterParser, write_values  # noqa: E402
from tests.test_validate_ecosys_ensemble import write_deck  # noqa: E402


@pytest.fixture()
def deck(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    base = tmp_path / "base"
    write_deck(base)                                   # slots 1 and 2 read ptya and ptyb, copies of one fixture
    write_values(base / "ptyb", {"VCMX": 61.0}, base / "ptyb", kind="plant_type")
    return base


def rows(base, name, groups=None):
    return registry.get_model("ecosys").list_rows_for_seed_parameter(name, {}, {"primary": base}, groups)


def test_one_row_per_plant_slot_with_that_slots_value(deck):
    got = rows(deck, "VCMX")
    assert [(r["name"], r["pft"], r["surface"]) for r in got] == [("VCMX", "1", "primary"), ("VCMX", "2", "primary")]
    first = EcosysParameterParser().parse(deck / "ptya", kind="plant_type")["VCMX"].value
    assert got[0]["value"] == first and got[1]["value"] == 61.0
    be = registry.get_model("ecosys")
    for r in got:                                      # the id a row makes is one the reader resolves
        assert be.read_list_value(deck, f"{r['name']}_{r['pft']}") == r["value"]
    assert "," not in got[0]["description"]            # list readers are told not to expect a comma in free text


def test_groups_restrict_the_slots(deck):
    assert [r["pft"] for r in rows(deck, "VCMX", groups=["2"])] == ["2"]
    with pytest.raises(LookupError, match="outside 1..2"):
        rows(deck, "VCMX", groups=["3"])


def test_what_has_no_row_is_refused_with_its_reason(deck):
    with pytest.raises(LookupError, match="not a deck directory"):
        rows(deck / "ptya", "VCMX")
    with pytest.raises(LookupError, match="not a field of ptya"):
        rows(deck, "NOT_A_PLANT_FIELD")
    with pytest.raises(LookupError, match="an integer field"):
        rows(deck, "ICTYP")


def test_the_generator_drafts_a_list_from_the_deck(deck, tmp_path):
    out = tmp_path / "draft.csv"
    seed = tmp_path / "seed.yaml"
    seed.write_text("parameters:\n  VCMX: {category: photosynthesis}\n  ICTYP: {category: photosynthesis}\n")
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "model_generate_bounds.py"), "--model", "ecosys",
                        "--seed", str(seed), "--pft-file", str(deck), "--out", str(out)],
                       capture_output=True, text=True, cwd=str(REPO))
    assert r.returncode == 0, r.stderr
    body = [ln for ln in out.read_text().splitlines() if not ln.startswith("#")]
    got = list(csv.DictReader(body))
    assert [(g["name"], g["pft"]) for g in got] == [("VCMX", "1"), ("VCMX", "2")]
    assert float(got[1]["baseline"]) == 61.0
    assert float(got[1]["lower_bound"]) < 61.0 < float(got[1]["upper_bound"])
    assert "ICTYP" in out.read_text()                  # the refused flag is named in the file's header
