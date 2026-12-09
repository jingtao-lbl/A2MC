"""EcoSIM's `sum_pft_season_mean`: a dated observation matched to the simulated months it was taken in.
visibility: public

A harvest taken in July 2016 is scored against the mean of the July 2016 daily records of the summed
plant-type series (`window_years: [2016, 2016]`, `season_months: [7, 7]`), the analog of ELM's July
2016 monthly history record. Each test fails on the code before the reducer existed: the keyword was in
no reducer list, so `reduce_target` fell through to the tape's last record, and the validator had no
G21. Synthetic tapes with known answers; no real EcoSIM output.
"""
import calendar
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.model_evaluate_case import (ECOSYSTEM_REDUCES, PFT_SUM_REDUCES, _resolve_backend,
                                       reduce_target)

REPO = Path(__file__).resolve().parents[1]


def _be():
    return _resolve_backend("ecosim")


def _day_index_tape(start_year, years, nslot=2):
    """Daily records on the real calendar; slot s (0-based) of record i holds i * (s + 1)."""
    n = sum(366 if calendar.isleap(y) else 365 for y in range(start_year, start_year + years))
    idx = np.arange(n, dtype=float)
    return np.column_stack([idx * (s + 1) for s in range(nslot)])


def _target(**kw):
    t = {"variable": "LEAF_C_pft", "reduce": "sum_pft_season_mean", "pfts": [1],
         "start_year": 2015, "window_years": [2016, 2016], "season_months": [7, 7]}
    t.update(kw)
    return t


def test_the_keyword_is_dispatched_and_sums_plant_type_slots():
    assert "sum_pft_season_mean" in ECOSYSTEM_REDUCES
    assert PFT_SUM_REDUCES <= ECOSYSTEM_REDUCES


def test_july_2016_is_the_mean_of_its_records_on_the_real_calendar():
    tape = _day_index_tape(2015, 2)               # 2015 (365 records) + 2016 (366)
    # 1 July 2016 is day 183 of a leap year, so July is records 365+182 .. 365+212, mean 365+197.
    # A fixed 365-day calendar would put it one record earlier, mean 365+196.
    assert reduce_target(_be(), {"LEAF_C_pft": tape}, _target()) == pytest.approx(365 + 197)


def test_it_is_not_the_years_peak():
    tape = _day_index_tape(2015, 2)
    peak = reduce_target(_be(), {"LEAF_C_pft": tape}, _target(reduce="sum_pft_peak"))
    assert peak == pytest.approx(730)              # the last record of 2016
    assert reduce_target(_be(), {"LEAF_C_pft": tape}, _target()) < peak


def test_pfts_and_subtract_apply_before_the_mean():
    tape = _day_index_tape(2015, 2, nslot=3)       # slots 1 and 2 sum to 3i per record
    st = np.ones_like(tape)
    v = reduce_target(_be(), {"Root_C_pft": tape, "RootST_C_pft": st},
                      _target(variable="Root_C_pft", pfts=[1, 2], subtract="RootST_C_pft"))
    assert v == pytest.approx(3 * (365 + 197) - 2)


def test_several_years_are_the_mean_of_each_years_month():
    tape = _day_index_tape(2015, 2)
    v = reduce_target(_be(), {"LEAF_C_pft": tape}, _target(window_years=[2015, 2016]))
    assert v == pytest.approx(((181 + 211) / 2 + (365 + 197)) / 2)   # July 2015 is records 181..211


@pytest.mark.parametrize("drop", ["window_years", "season_months"])
def test_a_missing_year_or_month_is_refused(drop):
    t = _target()
    t.pop(drop)
    with pytest.raises(ValueError, match=drop):
        reduce_target(_be(), {"LEAF_C_pft": _day_index_tape(2015, 2)}, t)


@pytest.mark.parametrize("sm", [[7], [8, 7], [0, 7], [7, 13], "7", [True, 7]])
def test_malformed_months_are_refused(sm):
    with pytest.raises(ValueError, match="season_months"):
        reduce_target(_be(), {"LEAF_C_pft": _day_index_tape(2015, 2)}, _target(season_months=sm))


def test_no_start_year_is_refused_not_defaulted(monkeypatch):
    monkeypatch.delenv("A2MC_VALIDATION_START_YEAR", raising=False)
    t = _target()
    t.pop("start_year")
    with pytest.warns(RuntimeWarning), pytest.raises(ValueError, match="start year"):
        reduce_target(_be(), {"LEAF_C_pft": _day_index_tape(2015, 2)}, t)


def test_a_year_the_tape_does_not_cover_is_refused():
    with pytest.raises(ValueError, match="selects no complete year"):
        reduce_target(_be(), {"LEAF_C_pft": _day_index_tape(2015, 2)}, _target(window_years=[2017, 2017]))


# --- the targets validator, G18 and G21 ---------------------------------------------------------

def _validate(tmp_path, target):
    doc = {"site": "TestSite", "model": "ecosim", "targets": {"leaf": target}}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump(doc))
    r = subprocess.run([sys.executable, str(REPO / "tools" / "validate_model_targets.py"),
                        "--model", "ecosim", "--targets", str(p)],
                       capture_output=True, text=True, cwd=str(REPO))
    return r.returncode, r.stdout + r.stderr


def _valid_target(**kw):
    t = {"variable": "LEAF_C_pft", "reduce": "sum_pft_season_mean", "pfts": [1], "start_year": 2015,
         "window_years": [2016, 2016], "season_months": [7, 7], "observed": 60.0, "units": "gC/m2"}
    t.update(kw)
    return t


def test_the_validator_accepts_pfts_on_the_new_reduce(tmp_path):
    _rc, out = _validate(tmp_path, _valid_target())
    assert "[G18]" not in out and "[G21]" not in out and "[G4]" not in out, out


@pytest.mark.parametrize("drop", ["window_years", "season_months"])
def test_the_validator_refuses_a_missing_year_or_month(tmp_path, drop):
    t = _valid_target()
    t.pop(drop)
    rc, out = _validate(tmp_path, t)
    assert rc == 2 and "[G21]" in out, out
