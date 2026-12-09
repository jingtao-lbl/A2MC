"""The adapter models' validation scripts: how a series is read, how records become months, and what the spec accepts.
visibility: public

Each test names the defect it guards in its function name.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools import model_validate_against_observations as mv  # noqa: E402


class FakeBackend:
    def __init__(self, data):
        self.data = data

    def extract_history_variables(self, case_path, names, tape="h0"):
        return {n: self.data[n] for n in names}


def test_series_values_sums_the_named_positions_and_scales():
    b = FakeBackend({"LAI": np.array([[1.0, 2.0, 9.0], [3.0, 4.0, 9.0]])})
    v, _ = mv.series_values(b, ".", {"variable": "LAI", "index": [0, 1], "scale": 2.0})
    assert list(v) == [6.0, 14.0]


def test_series_values_treats_fill_values_as_missing():
    b = FakeBackend({"T": np.array([[1.0, 1e30], [2.0, 4.0]])})
    v, _ = mv.series_values(b, ".", {"variable": "T", "index": [0, 1], "combine": "mean"})
    assert list(v) == [1.0, 3.0]


def test_a_layered_one_column_variable_is_indexed_by_layer():
    # EcoSIM writes TEMP_vr as (time, levsoi, column) with one column
    t = np.zeros((2, 4, 1))
    t[:, 3, 0] = [5.0, 7.0]
    b = FakeBackend({"TEMP_vr": t})
    v, _ = mv.series_values(b, ".", {"variable": "TEMP_vr", "index": 3, "offset": 273.15})
    assert list(v) == [278.15, 280.15]


def test_series_values_refuses_a_2d_variable_without_index():
    b = FakeBackend({"T": np.zeros((3, 2))})
    with pytest.raises(ValueError):
        mv.series_values(b, ".", {"variable": "T"})


def test_a_within_year_cumulative_becomes_daily_increments_restarting_each_january():
    # 30 Dec, 31 Dec, 1 Jan, 2 Jan: the cumulative reaches 10 and 12, then restarts at 3 and reaches 7
    inc = mv.within_year_increments([10.0, 12.0, 3.0, 7.0], [(2015, 12), (2015, 12), (2016, 1), (2016, 1)])
    assert list(inc) == [10.0, 2.0, 3.0, 4.0]


def test_offset_is_added_after_scale_and_refused_beside_accumulates():
    b = FakeBackend({"T": np.array([1.0, 2.0])})
    v, _ = mv.series_values(b, ".", {"variable": "T", "scale": 2.0, "offset": 273.15})
    assert list(v) == [275.15, 277.15]
    with pytest.raises(ValueError):
        mv.series_values(b, ".", {"variable": "T", "offset": 273.15, "accumulates": "within_year"})


def test_monthly_means_average_the_records_of_each_month():
    by = mv.monthly_means([1.0, 3.0, 10.0, np.nan], [(2016, 1), (2016, 1), (2016, 2), (2016, 2)])
    assert by == {(2016, 1): 2.0, (2016, 2): 10.0}


def test_months_from_offsets_places_hours_after_the_start():
    assert mv.months_from_offsets([0, 31 * 24, 31 * 24 + 29 * 24], 3600.0, "2016-01-01") == \
        [(2016, 1), (2016, 2), (2016, 3)]


def test_ecosim_months_follow_the_runfile_start_on_the_real_calendar(tmp_path):
    from tools.ecosim_validate_against_observations import record_months
    (tmp_path / "runfile.nml").write_text("&ecosys\n  start_date = '19400101000000'\n/\n")
    m = record_months(tmp_path, {}, 61)
    assert m[59] == (1940, 2)          # 1940 is a leap year: day index 59 is 29 February
    assert m[60] == (1940, 3)


def _tape(path, n):
    import netCDF4
    with netCDF4.Dataset(path, "w") as ds:
        ds.createDimension("time", None)
        v = ds.createVariable("X", "f8", ("time",))
        v[:] = np.arange(n, dtype=float)


def test_ecosim_months_of_a_continued_run_follow_each_tapes_own_stamp(tmp_path):
    # a run continued from a 1981 restart under a 1581 start_date holds h0.1881 and h0.1981; dating every record
    # from start_date put the 1981-2018 transient in the 1680s and no sensor month was ever read
    from tools.ecosim_validate_against_observations import record_months
    (tmp_path / "runfile.nml").write_text("&ecosys\n  start_date = '15810101000000'\n/\n")
    _tape(tmp_path / "K.ecosim.h0.1881-01-01-00000.nc", 3)
    _tape(tmp_path / "K.ecosim.h0.1981-01-01-00000.nc", 2)
    assert record_months(tmp_path, {}, 5) == [(1881, 1)] * 3 + [(1981, 1)] * 2


def test_ecosim_months_fall_back_to_the_runfile_start_when_the_tapes_do_not_account_for_every_record(tmp_path):
    from tools.ecosim_validate_against_observations import record_months
    (tmp_path / "runfile.nml").write_text("&ecosys\n  start_date = '15810101000000'\n/\n")
    _tape(tmp_path / "K.ecosim.h0.1881-01-01-00000.nc", 3)
    assert record_months(tmp_path, {}, 4) == [(1581, 1)] * 4


def test_dvmdostem_months_run_on_from_the_stage_start():
    from tools.dvmdostem_validate_against_observations import stage_months
    assert stage_months("1901-11", 3) == [(1901, 11), (1901, 12), (1902, 1)]


def test_the_spec_accepts_a_series_that_declares_its_model_variable():
    from tools.validation_series import _resolves
    assert _resolves("SOIL_tsoi_10cm_ecosim", {"model": {"variable": "TKS_vr"}}) == ["TKS_vr"]
    assert _resolves("NOT_A_REGISTRY_KEY", {}) == []


def test_a_model_start_is_required_where_the_output_does_not_carry_one():
    from tools.pflotran_validate_against_observations import main
    with pytest.raises(SystemExit):
        main(["--case", "x", "--run", "a=b", "--out", "o", "--mode", "diagnostic"])


def test_a_figure_caption_names_its_reader_and_five_runs_get_five_colours(tmp_path, monkeypatch):
    # the driver's caption named the FATES reader for every model, and its four colours repeated on a fifth run
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib.axes import Axes
    from tools import validate_against_observations as vao
    colours, plot = [], Axes.plot

    def spy(self, *args, **kw):
        if str(kw.get("label", "")).startswith("run"):
            colours.append(kw.get("color"))
        return plot(self, *args, **kw)
    monkeypatch.setattr(Axes, "plot", spy)
    pts = [(2016, m, 1.0 + m, None) for m in (6, 7, 8)]
    sims = {"run%d" % i: np.array([1.0, 2.0, 3.0]) + i for i in range(5)}
    vao.plot_series("S", {"observations": {"file": "obs.csv", "units": "K"}}, pts, sims, {}, tmp_path,
                    "diagnostic", reader="the test reader")
    caption = (tmp_path / "S.caption.md").read_text()
    assert "the test reader" in caption and "extract_all_series" not in caption
    assert not (tmp_path / "S.md").exists()
    assert len(set(colours)) == 5, colours


def test_a_monthly_total_becomes_a_daily_rate_by_its_own_months_days():
    # DVM-DOS-TEM writes monthly GPP as the month's total; MODIS is per day. A constant divisor would be
    # wrong by up to about 2 percent in a 31-day or a 30-day month, and by 9 in February.
    m = [(2016, 1), (2016, 2), (2016, 4)]
    assert list(mv.per_day_of_month([31.0, 28.0, 30.0], m, "noleap")) == [1.0, 1.0, 1.0]
    assert list(mv.per_day_of_month([31.0, 29.0, 30.0], m, "gregorian")) == [1.0, 1.0, 1.0]   # 2016 is a leap year
    with pytest.raises(ValueError):
        mv.per_day_of_month([1.0], [(2016, 1)], "julian")


# ---- at_depth: a layered variable whose layer stack moves with the parameters ------------------------
# DVM-DOS-TEM_Kougarok's calibration thinned the organic layers, so the baseline's layer 3 (6.1-14.2 cm)
# held 10 cm while the calibrated runs' layer 3 lay at 5.4-7.8 cm; a fixed index read the wrong depth.

def _stacks():
    """Two records of a three-layer stack (m): record 0 has 10 cm in layer 1, record 1, thinner on top, in layer 2."""
    top = np.array([[0.00, 0.05, 0.15], [0.00, 0.03, 0.08]])
    dz = np.array([[0.05, 0.10, 0.10], [0.03, 0.05, 0.10]])
    val = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
    return FakeBackend({"T": val, "TOP": top, "DZ": dz})


AT10 = {"variable": "T", "at_depth": {"depth_m": 0.10, "top": "TOP", "thickness": "DZ"}}


def test_at_depth_reads_the_layer_holding_the_depth_in_each_record():
    v, got = mv.series_values(_stacks(), ".", AT10)
    assert list(v) == [2.0, 6.0]
    assert list(got["_at_depth_layers"]) == [1, 2]


def test_a_fixed_index_reads_the_wrong_layer_where_the_stack_moved():
    v, _ = mv.series_values(_stacks(), ".", {"variable": "T", "index": 1})
    assert list(v) == [2.0, 5.0]          # record 1's layer 1 is 3-8 cm, not the 10 cm at_depth reads


def test_at_depth_refuses_index_beside_it_two_variables_and_a_missing_field():
    b = _stacks()
    for block in (dict(AT10, index=1), dict(AT10, variable=["T", "T"]),
                  {"variable": "T", "at_depth": {"depth_m": 0.1, "top": "TOP"}}):
        with pytest.raises(ValueError):
            mv.series_values(b, ".", block)


def test_a_depth_no_layer_holds_is_missing_not_zero():
    # record 0: the depth lies below the stack; record 1: the last layer has a real top but a fill-value
    # thickness, so it holds nothing. A lone missing part must stay missing: summed with nansum it became 0,
    # which an offset turns into a plausible 273.15 K
    b = FakeBackend({"T": np.array([[1.0, 2.0, 3.0], [1.0, 2.0, 1e30]]),
                     "TOP": np.array([[0.0, 0.05, 0.15], [0.0, 0.05, 0.15]]),
                     "DZ": np.array([[0.05, 0.10, 0.10], [0.05, 0.10, 1e30]])})
    v, got = mv.series_values(b, ".", {"variable": "T", "offset": 273.15,
                                       "at_depth": {"depth_m": 0.5, "top": "TOP", "thickness": "DZ"}})
    assert np.isnan(v).all() and list(got["_at_depth_layers"]) == [-1, -1]


def test_the_driver_prints_the_layers_it_read_in_the_compared_months(monkeypatch, capsys):
    monkeypatch.setattr(mv, "backend_for", lambda model: _stacks())
    sim = mv.make_simulate_run("fake", lambda run_dir, got, n: [(2016, 7), (2016, 8)])
    vals = sim("runA", "SOIL_x_10cm", {"model": AT10}, [(2016, 8, 0.0, None)])
    assert list(vals) == [6.0]
    out = capsys.readouterr().out
    assert "AT DEPTH  SOIL_x_10cm in runA: 0.1 m read from layer 2 in 1 record(s)" in out, out
