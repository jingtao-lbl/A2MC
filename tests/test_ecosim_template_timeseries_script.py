"""Tests for the EcoSIM template's site-agnostic time-series script.

visibility: public

`use_cases/EcoSIM_template/scripts/plot_sim_vs_obs_timeseries.py` draws one case against every
target of its targets file. Its contract is that no reduction is implemented in it: each value
comes from the scorer's own function. So the test that matters runs it on a real finished case and
requires every value it writes to equal `evaluate_model_case`'s, for a target set it has no
knowledge of. That test needs the reference case and skips without it; the rest run anywhere.

Each rule has a case that must FAIL: a written value that differs from the scorer's, a target
name the file lacks, a start year taken from the wrong place, a negated or multi-variable series
drawn without its sign or its sum, a leap year given 365 records.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosim_template_timeseries_script.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import csv
import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
SCRIPT = REPO / "use_cases/EcoSIM_template/scripts/plot_sim_vs_obs_timeseries.py"
REF_CASE = Path("/global/cfs/cdirs/m5199/jingtao/EcoSIM_BioCON_fe075014/DIEL_hourly/HR_BEST")
REF_TARGETS = REPO / "use_cases/EcoSIM_BioCON/validation/targets.yaml"

spec = importlib.util.spec_from_file_location("plot_sim_vs_obs_timeseries", SCRIPT)
ts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ts)

TARGETS_YAML = """start_year: 1996
targets:
  GPP:
    variable: ECO_GPP_col
    reduce: year_end
    window_years: [2006, 2016]
    observed: 100.0
    uncertainty: 0.1
    units: gC/m2/yr
  Reco:
    variable: [ECO_RA_col, ECO_RH_col]
    reduce: year_end
    negate: true
    start_year: 2001
    window_years: [2006, 2016]
    observed: 80.0
"""


@pytest.fixture()
def targets_file(tmp_path):
    p = tmp_path / "targets.yaml"
    p.write_text(TARGETS_YAML)
    return p


def test_the_script_holds_no_case_and_no_target_name():
    text = SCRIPT.read_text()
    for word in ("BioCON", "Lusignan", "TeRaCON", "Kougarok", "plant_C", "NPP_pft", "ECO_ET"):
        assert word not in text.replace("plot_sim_vs_obs_timeseries_ecosim_biocon.py", ""), word


def test_every_target_of_the_file_is_loaded_in_file_order(targets_file, monkeypatch):
    monkeypatch.delenv("A2MC_VALIDATION_START_YEAR", raising=False)
    got = ts.load_targets(targets_file)
    assert [t["name"] for t in got] == ["GPP", "Reco"]


def test_the_start_year_is_the_targets_own_then_the_files_then_the_environment(targets_file, monkeypatch, tmp_path):
    monkeypatch.setenv("A2MC_VALIDATION_START_YEAR", "1900")
    got = {t["name"]: t["start_year"] for t in ts.load_targets(targets_file, start_year=1800)}
    assert got == {"GPP": 1996, "Reco": 2001}            # top-level, and the target's own
    bare = tmp_path / "bare.yaml"
    bare.write_text(TARGETS_YAML.replace("start_year: 1996\n", ""))
    got = {t["name"]: t["start_year"] for t in ts.load_targets(bare, start_year=1800)}
    assert got == {"GPP": 1900, "Reco": 2001}            # the environment, before --start-year
    monkeypatch.delenv("A2MC_VALIDATION_START_YEAR")
    assert ts.load_targets(bare, start_year=1800)[0]["start_year"] == 1800
    assert "start_year" not in ts.load_targets(bare)[0]  # nothing given: none invented


def test_only_selects_and_an_unknown_name_stops(targets_file):
    assert [t["name"] for t in ts.load_targets(targets_file, only=["Reco"])] == ["Reco"]
    with pytest.raises(SystemExit) as e:
        ts.load_targets(targets_file, only=["Reco", "NoSuchTarget"])
    assert "NoSuchTarget" in str(e.value)


def test_the_band_is_a_fraction_of_the_observation_and_absent_without_an_uncertainty(targets_file):
    gpp, reco = ts.load_targets(targets_file)
    assert ts.band(gpp) == pytest.approx((90.0, 110.0))
    assert ts.band(reco) is None


def test_the_tape_series_sums_variables_and_groups_drops_fill_and_negates():
    ex = {"A": np.array([[1.0, 2.0], [3.0, 1e30]]), "B": np.array([10.0, 20.0])}
    assert ts.tape_series({"variable": "A"}, ex).tolist() == [3.0, 3.0]            # fill dropped
    assert ts.tape_series({"variable": ["A", "B"]}, ex).tolist() == [13.0, 23.0]
    assert ts.tape_series({"variable": ["A", "B"], "negate": True}, ex).tolist() == [-13.0, -23.0]


def test_the_tape_series_keeps_the_targets_slots_and_takes_away_what_it_subtracts():
    """A per-type target is drawn for its own slots, not every plant type, and a `subtract`
    variable is taken away over the same slots: before this, an evergreen-leaf target drew all five
    types' leaf carbon and a fine-root target (Root_C minus RootST_C) could not be drawn at all."""
    ex = {"R": np.array([[10.0, 20.0, 30.0], [11.0, 21.0, 31.0]]),
          "S": np.array([[1.0, 2.0, 3.0], [1.0, 1.0, 1.0]])}
    assert ts.tape_series({"variable": "R", "pfts": [1]}, ex).tolist() == [10.0, 11.0]
    assert ts.tape_series({"variable": "R", "pfts": [1, 3]}, ex).tolist() == [40.0, 42.0]
    assert ts.tape_series({"variable": "R", "pfts": [1, 2], "subtract": ["S"]}, ex).tolist() == [27.0, 30.0]
    assert ts.tape_series({"variable": "R", "subtract": "S"}, ex).tolist() == [54.0, 60.0]


def test_the_variables_a_target_subtracts_are_read_from_the_tape(tmp_path):
    asked = {}

    class Backend:
        def extract_history_variables(self, case_dir, names, tape="h0"):
            asked[tape] = list(names)
            return {}
    ts.extract(Backend(), tmp_path, [{"variable": "Root_C_pft", "subtract": ["RootST_C_pft"]},
                                     {"variable": "LEAF_C_pft", "tape": "h1"}])
    assert asked == {"h0": ["RootST_C_pft", "Root_C_pft"], "h1": ["LEAF_C_pft"]}


def test_the_time_axis_gives_a_leap_year_366_days():
    n = 365 + 366 + 365                              # 1999, 2000 (leap), 2001
    t = ts.time_axis(n, 1999, 3)
    years = np.floor(t).astype(int)
    assert [(years == y).sum() for y in (1999, 2000, 2001)] == [365, 366, 365]
    hourly = ts.time_axis(n * 24, 1999, 3)
    assert (np.floor(hourly).astype(int) == 2000).sum() == 366 * 24


pytestmark_ref = pytest.mark.skipif(not (REF_CASE.is_dir() and REF_TARGETS.is_file()),
                                    reason="the reference case is not on this machine")


@pytestmark_ref
def test_every_written_value_is_the_scorers(tmp_path, monkeypatch):
    """The contract: on a case whose target names the script does not know, each scored value it
    writes equals `evaluate_model_case`'s, and each target's yearly values average to it."""
    import yaml
    from tools.model_evaluate_case import evaluate_model_case
    monkeypatch.setenv("A2MC_VALIDATION_START_YEAR", "2000")
    assert ts.main(["--case-dir", str(REF_CASE), "--targets", str(REF_TARGETS),
                    "--outdir", str(tmp_path)]) == 0
    rows = {r["target"]: r for r in csv.DictReader(open(tmp_path / "sim_vs_obs_window_values.csv"))}
    names = list(yaml.safe_load(REF_TARGETS.read_text())["targets"])
    assert set(rows) == set(names) and len(names) >= 3
    specs = ts.load_targets(REF_TARGETS)
    _cost, _err, simulated = evaluate_model_case(REF_CASE, specs, model="ecosim")
    for name in names:
        assert float(rows[name]["scored_window_value"]) == pytest.approx(simulated[name], rel=1e-12), name
        assert float(rows[name]["mean_of_yearly_values_in_window"]) == pytest.approx(
            simulated[name], rel=1e-9), name
    yearly = list(csv.DictReader(open(tmp_path / "sim_vs_obs_yearly_values.csv")))
    assert {r["target"] for r in yearly} == set(names)
    assert min(int(r["year"]) for r in yearly) == 2000
    assert (tmp_path / "sim_vs_obs_timeseries.png").stat().st_size > 10_000


@pytestmark_ref
def test_the_reference_case_is_present_where_it_should_be():
    """A skip must not hide a break on the machine that holds the data."""
    if os.path.isdir("/global/cfs"):
        assert REF_CASE.is_dir()
