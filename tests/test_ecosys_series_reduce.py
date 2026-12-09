"""Tests for ecosys's `daily_series` reduce: a whole daily series scored against a measured one.

visibility: public

A one-cell case whose output files are written in the model's own layout for two scene years,
2020 (a leap year, 366 rows) and 2021: the soil daily carbon tape's CO2_FLUX as a running total
reset on day 1 (the registry's `cumulative_year_resetting`), the water tape's WTR_3 and WTR_TBL,
and the heat tape's daily maximum and minimum temperature of layer 3. Each test states a behaviour
whose opposite it would catch: a cumulative column scored as if it were daily; a day placed on the
wrong date across a leap year; the sign or unit not applied; two columns not combined; a censored
day mis-scored; a measured day the run does not cover scored rather than refused; a censored
window without its direction accepted; the cost not reaching the shared scorer through the sentinel.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosys_series_reduce.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import datetime as dt
import importlib
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.ecosys")
from models import registry  # noqa: E402
from models.ecosys.output_parser import output_file_name  # noqa: E402
from tools.model_evaluate_case import evaluate_model_case  # noqa: E402

YEARS = (2020, 2021)
UMOL = 86400 * 12.011e-6                      # g C m-2 d-1 per umol CO2 m-2 s-1


def emission(d):                              # g C m-2 d-1 leaving the soil on day of year d
    return 1.0 + 0.01 * d


def depth(year, d):                           # water table depth, m, positive downward
    return 1.0 + 0.005 * d + (0.5 if year == 2021 else 0.0)


def write_tape(path, cols, rows):
    with open(path, "w") as f:
        f.write("    DOY     DATE    " + "".join("%-16s" % c for c in cols) + "\n")
        for d, vals in rows:
            f.write("%8.3f    %-8s" % (d, "01012020") + "".join("%16.8E" % v for v in vals) + "\n")


def make_case(root: Path, years=YEARS) -> Path:
    case = root / "case"
    (case / "outputs").mkdir(parents=True)
    scenes = []
    for y in years:
        (case / f"o{y}").write_text(f"0101{y} 3112{y}\n")
        scenes += [f"w{y}", f"o{y}", "NO", "NO"] + ["NO"] * 5 + ["dc", "dw", "NO", "NO", "dh"]
    (case / "runscript").write_text("\n".join(["1 1 1 1 0", "site", "topo", "1 1", f"{len(years)} 1"] + scenes + ["0 0", ""]))
    (case / "ecosys_runscript.txt").write_text("runscript\n")
    for y in years:
        n = 366 if y % 4 == 0 else 365
        cum = np.cumsum([-emission(d) for d in range(1, n + 1)])       # into the soil is positive
        write_tape(case / "outputs" / output_file_name(1, 1, 0, y, "dc"), ["CO2_FLUX"],
                   [(d, [cum[d - 1]]) for d in range(1, n + 1)])
        write_tape(case / "outputs" / output_file_name(1, 1, 0, y, "dw"), ["WTR_3", "WTR_TBL"],
                   [(d, [0.30 + 0.0001 * d, -depth(y, d)]) for d in range(1, n + 1)])
        write_tape(case / "outputs" / output_file_name(1, 1, 0, y, "dh"), ["TMAX_SOIL_3", "TMIN_SOIL_3"],
                   [(d, [12.0 + 0.01 * d, 8.0 + 0.01 * d]) for d in range(1, n + 1)])
    return case


def date_of(y, d):
    return dt.date(y, 1, 1) + dt.timedelta(days=d - 1)


def write_obs(path: Path, rows):
    path.write_text("date,value,censored\n" + "".join(f"{d.isoformat()},{v},{int(c)}\n" for d, v, c in rows))
    return str(path)


@pytest.fixture()
def be():
    return registry.get_model("ecosys")


def extract(be, case, tape, variables):
    return be.extract_history_variables(case, variables, tape=tape)


def target(**kw):
    base = {"name": "t", "reduce": "daily_series", "observed": 1.0, "cell": [1, 1],
            "window": ["2020-01-01", "2021-12-31"]}
    base.update(kw)
    return base


def test_a_running_total_is_scored_as_its_daily_flux_in_the_measured_unit(tmp_path, be, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    case = make_case(tmp_path)
    obs = [(date_of(y, d), emission(d) / UMOL, 0) for y in YEARS for d in range(1, (366 if y % 4 == 0 else 365) + 1)]
    t = target(variable="CO2_FLUX", tape="soil_daily_carbon", sim_scale=-1 / UMOL,
               observed_series_file=write_obs(tmp_path / "flux.csv", obs))
    ex = extract(be, case, "soil_daily_carbon", ["CO2_FLUX"])
    al = be.daily_series(ex, t)
    assert len(al["days"]) == 366 + 365
    assert al["simulated"][0] == pytest.approx(emission(1) / UMOL)                     # day 1 is its own value
    assert al["simulated"][-1] == pytest.approx(emission(365) / UMOL)                  # not the year's total
    assert be.daily_series_metrics(ex, t)["cost"] == pytest.approx(0.0, abs=1e-6)


def test_a_leap_year_puts_every_day_on_its_date(tmp_path, be, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    case = make_case(tmp_path)
    ex = extract(be, case, "soil_daily_water", ["WTR_TBL"])
    t = target(variable="WTR_TBL", tape="soil_daily_water", sim_scale=-1,
               observed_series_file=write_obs(tmp_path / "wt.csv", [(dt.date(2020, 12, 31), depth(2020, 366), 0),
                                                                    (dt.date(2021, 3, 1), depth(2021, 60), 0)]))
    al = be.daily_series(ex, t)
    assert list(al["simulated"]) == pytest.approx([depth(2020, 366), depth(2021, 60)])  # day 366 of 2020; 1 March 2021


def test_two_columns_combine_and_a_percent_scales(tmp_path, be, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    case = make_case(tmp_path)
    ex = extract(be, case, "soil_daily_heat", ["TMAX_SOIL_3", "TMIN_SOIL_3"])
    t = target(variable=["TMAX_SOIL_3", "TMIN_SOIL_3"], combine="mean", tape="soil_daily_heat",
               observed_series_file=write_obs(tmp_path / "t.csv", [(date_of(2021, 100), 11.0, 0)]))
    assert be.daily_series(ex, t)["simulated"][0] == pytest.approx(10.0 + 0.01 * 100)
    with pytest.raises(ValueError, match="combine"):
        be.daily_series(ex, dict(t, combine=None))
    exw = extract(be, case, "soil_daily_water", ["WTR_3"])
    tw = target(variable="WTR_3", tape="soil_daily_water", obs_scale=0.01,
                observed_series_file=write_obs(tmp_path / "w.csv", [(date_of(2020, 10), 100 * (0.30 + 0.001), 0)]))
    assert be.daily_series(exw, tw)["observed"][0] == pytest.approx(0.301)


def test_a_censored_well_matches_a_model_beyond_its_sensor_and_penalises_one_short(tmp_path, be, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    case = make_case(tmp_path)
    sensor = 2.0
    rows = []
    for d in range(1, 366):
        true = depth(2021, d)                  # 1.505 to 3.325 m: below the sensor from day 101
        rows.append((date_of(2021, d), sensor if true > sensor else true, true > sensor))
    f = write_obs(tmp_path / "well.csv", rows)
    ex = extract(be, case, "soil_daily_water", ["WTR_TBL"])
    t = target(variable="WTR_TBL", tape="soil_daily_water", sim_scale=-1, observed_series_file=f,
               window=["2021-01-01", "2021-12-31"], metric="rmse")
    with pytest.raises(ValueError, match="censored_beyond"):
        be.daily_series_metrics(ex, t)
    m = be.daily_series_metrics(ex, dict(t, censored_beyond="above"))
    assert m["n_censored"] == sum(c for _, _, c in rows) == 265 and m["cost"] == pytest.approx(0.0, abs=1e-9)
    # a model 2.5 m shallower than the truth throughout: matched on no day, penalised by its distance
    shallow = dict(t, censored_beyond="above", sim_offset=-2.5)
    al = be.daily_series(ex, shallow)
    expect = np.where(al["censored"], np.maximum(sensor - al["simulated"], 0.0), np.abs(al["simulated"] - al["observed"]))
    assert be.daily_series_metrics(ex, shallow)["cost"] == pytest.approx(float(np.sqrt(np.mean(expect ** 2))))


def test_a_measured_day_the_run_does_not_cover_is_refused(tmp_path, be, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    case = make_case(tmp_path)
    ex = extract(be, case, "soil_daily_water", ["WTR_3"])
    t = target(variable="WTR_3", tape="soil_daily_water", window=["2021-12-01", "2022-01-31"],
               observed_series_file=write_obs(tmp_path / "w.csv", [(dt.date(2021, 12, 31), 0.3, 0),
                                                                   (dt.date(2022, 1, 2), 0.3, 0)]))
    with pytest.raises(ValueError, match="does not cover 1 measured day"):
        be.daily_series(ex, t)


def test_the_shared_scorer_recovers_the_cost_through_the_sentinel(tmp_path, be, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    case = make_case(tmp_path)
    obs = [(date_of(2021, d), 0.30 + 0.0001 * d + 0.01, 0) for d in range(1, 366)]   # 0.01 wetter every day
    t = target(variable="WTR_3", tape="soil_daily_water", metric="rmse", window=["2021-01-01", "2021-12-31"],
               observed_series_file=write_obs(tmp_path / "w.csv", obs))
    total, errors, sim = evaluate_model_case(case, [t], backend=be, method="relative_error", aggregation="rmsre")
    assert sim["t"] == pytest.approx(1.01) and errors["t"] == pytest.approx(0.01) and total == pytest.approx(0.01)
