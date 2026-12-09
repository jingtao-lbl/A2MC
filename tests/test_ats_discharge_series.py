"""Tests for ATSBackend's `discharge_series` reduction (models/ats/backend.py).

visibility: public

Each test is a way the reduction must FAIL if its rule is removed: a perfect series must score
cost 0 and a shifted one must score worse; a calendar shifted by the time-integration offset must
score worse than the right one; a non-daily series, a truncated run and a target missing a
calendar field are refused rather than scored; and the paper's published discharge scores must
be reproduced from the paper's own output when the deposit is on this machine.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ats_discharge_series.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pytest

from models.ats.backend import ATSBackend

AREA = 1000.0
FACTOR = ATSBackend.WATER_MOLAR_MASS / 1000.0 / AREA * 1000.0   # mol/day -> mm/day


def _obs(tmp_path, values, start="2000-01-01"):
    d0 = dt.date.fromisoformat(start)
    f = tmp_path / "obs.csv"
    f.write_text("date,value\n" + "".join(f"{d0 + dt.timedelta(days=i)},{v}\n"
                                          for i, v in enumerate(values)))
    return f


def _target(obs_file, **kw):
    t = {"name": "q", "variable": "surface-water_flux", "region": "outlet",
         "reduce": "discharge_series", "observed": 1.0, "observed_series_file": str(obs_file),
         "model_start_date": "2000-01-01", "time_integrated": True, "area_m2": AREA,
         "obs_unit": "mm", "window": ["2000-01-01", "2000-01-30"]}
    t.update(kw)
    return t


def _extracted(depth_mm_per_day):
    """A time-integrated daily series: row k (k >= 1) covers day k-1; row 0 is the initial state."""
    q = np.asarray(depth_mm_per_day, dtype=float) / FACTOR
    return {"time": np.arange(len(q) + 1, dtype=float),
            "surface-water_flux@outlet": np.concatenate([[0.0], q])}


rng = np.random.default_rng(0)
OBS = 1.0 + rng.random(30) * 4.0


def test_a_perfect_series_costs_zero(tmp_path):
    m = ATSBackend().discharge_series_metrics(_extracted(OBS), _target(_obs(tmp_path, OBS)))
    assert m["kge"] == pytest.approx(1.0) and m["nse"] == pytest.approx(1.0)
    assert m["cost"] == pytest.approx(0.0) and m["n"] == 30


def test_the_reduce_returns_one_plus_cost(tmp_path):
    be = ATSBackend()
    t = _target(_obs(tmp_path, OBS))
    ex = _extracted(OBS * 1.3)
    assert be.reduce_derived(ex, t, "discharge_series") == pytest.approx(
        1.0 + be.discharge_series_metrics(ex, t)["cost"])
    assert be.reduce_derived(ex, t, "discharge_series") > 1.0


def test_the_time_integration_offset_is_applied(tmp_path):
    """Read as instantaneous, every row lands a day late, and the score must be worse."""
    be = ATSBackend()
    obs = _obs(tmp_path, OBS)
    right = be.discharge_series_metrics(_extracted(OBS), _target(obs))["kge"]
    wrong = be.discharge_series_metrics(_extracted(OBS),
                                        _target(obs, time_integrated=False,
                                                window=["2000-01-02", "2000-01-30"]))["kge"]
    assert right == pytest.approx(1.0) and wrong < 0.9


def test_a_non_daily_series_is_refused(tmp_path):
    ex = _extracted(OBS)
    ex["time"] = ex["time"] * 2.0
    with pytest.raises(ValueError, match="not daily"):
        ATSBackend().discharge_series_metrics(ex, _target(_obs(tmp_path, OBS)))


def test_a_truncated_run_is_refused(tmp_path):
    with pytest.raises(ValueError, match="does not cover"):
        ATSBackend().discharge_series_metrics(_extracted(OBS[:20]), _target(_obs(tmp_path, OBS)))


@pytest.mark.parametrize("field", ["model_start_date", "time_integrated", "area_m2", "obs_unit",
                                   "window", "observed_series_file"])
def test_a_missing_calendar_or_unit_field_is_refused(tmp_path, field):
    t = _target(_obs(tmp_path, OBS))
    del t[field]
    with pytest.raises(ValueError, match="needs"):
        ATSBackend().discharge_series_metrics(_extracted(OBS), t)


def test_the_papers_published_scores_are_reproduced(tmp_path):
    """Shaheen et al.: NSE 0.67, KGE 0.78, mKGE 0.85 for W1, 1995-01-01 to 1999-10-18."""
    base = Path("/global/cfs/cdirs/m4218/jingtao/HubbardBrook_W1/unpacked")
    if not (base / "RTM/base_case/water_balance.csv").is_file():
        pytest.skip("the Hubbard Brook deposit is not on this machine")
    import pandas as pd
    df = pd.read_csv(base / "data/HBEF_DailyStreamflow_1956-2023.csv")
    w1 = df[df["WS"] == 1]
    obs = tmp_path / "w1.csv"
    pd.DataFrame({"date": pd.to_datetime(w1["DATE"]).dt.date.astype(str),
                  "value": w1["Streamflow"] / 10.0}).to_csv(obs, index=False)
    be = ATSBackend()
    ex = be.extract_history_variables(base / "RTM/base_case", ["surface-water_flux"])
    m = be.discharge_series_metrics(ex, {
        "name": "w1", "variable": "surface-water_flux", "region": "external_sides",
        "observed_series_file": str(obs), "model_start_date": "1994-01-01",
        "time_integrated": True, "area_m2": 118200, "molar_mass_kg_per_mol": 0.018,
        "obs_unit": "cm", "window": ["1995-01-01", "1999-10-18"]})
    assert m["n"] == 1752
    assert round(m["nse"], 2) == 0.67 and round(m["kge"], 2) == 0.78
    assert round(m["kge_rescaled"], 2) == 0.85


def _case_with_observation(case_dir, depth_mm_per_day):
    """A completed ATS case: an observation file in ATS's own header format, the backend's
    completion marker, and a time-integrated daily `surface-water_flux` over `outlet`."""
    case_dir.mkdir(parents=True)
    ex = _extracted(depth_mm_per_day)
    head = ["# Observation File: water_balance.csv column names:",
            "# " + "-" * 77, "# Observation Name: time [d]",
            "# " + "-" * 77, "# Observation Name: net runoff [mol d^-1]", "# Region: outlet",
            "# Reduction: sum", "# Variable: surface-water_flux", "# Number of Vectors: 1",
            "# " + "=" * 77, '"time [d]","net runoff [mol d^-1]"']
    body = [f"{t:.12e},{q:.12e}" for t, q in zip(ex["time"], ex["surface-water_flux@outlet"])]
    (case_dir / "water_balance.csv").write_text("\n".join(head + body) + "\n")
    (case_dir / "A2MC_COMPLETED").write_text("")


def _screen(tmp_path, monkeypatch, target_fields):
    """Rank one completed case through phases/phase2_screening/screen_ensemble.py, the path
    the calibration takes, with the targets read by tools/targets_loader.py."""
    import yaml
    import importlib
    se = importlib.import_module("phases.phase2_screening.screen_ensemble")   # the package re-exports a function of that name
    from tools.targets_loader import parse_targets_yaml
    _case_with_observation(tmp_path / "ens" / "case1", OBS * 1.3)
    spec = {k: v for k, v in _target(_obs(tmp_path, OBS)).items() if k != "name"}
    (tmp_path / "targets.yaml").write_text(yaml.safe_dump({"targets": {"q": spec}}))
    targets = parse_targets_yaml(tmp_path / "targets.yaml")
    monkeypatch.setattr(ATSBackend, "TARGET_FIELDS", target_fields)
    monkeypatch.setenv("A2MC_MODEL", "ats")
    simulated, cases = se.load_ensemble_simulated(tmp_path / "ens", targets, se.ScreeningConfig(),
                                                  verbose=False, use_cache=False)
    return simulated["q"].ravel(), cases


def test_screening_passes_the_targets_own_fields_to_the_reduce(tmp_path, monkeypatch):
    """The region, calendar and unit fields reach the reduce through the shared screening path:
    the score equals the reduce run directly on the case."""
    got, cases = _screen(tmp_path, monkeypatch, ATSBackend.TARGET_FIELDS)
    be = ATSBackend()
    direct = be.reduce_derived(be.extract_history_variables(tmp_path / "ens" / "case1",
                                                            ["surface-water_flux"]),
                               _target(_obs(tmp_path, OBS)), "discharge_series")
    assert cases == [1] and got[0] == pytest.approx(direct) and direct > 1.0


def test_CONTROL_without_the_declared_fields_the_screening_score_is_nan(tmp_path, monkeypatch):
    """Before ATS declared TARGET_FIELDS, screening rebuilt each target from the shared fields
    alone, the reduce refused it for lack of `region` and the calendar, and every case scored NaN."""
    got, _ = _screen(tmp_path, monkeypatch, ())
    assert np.isnan(got[0])
