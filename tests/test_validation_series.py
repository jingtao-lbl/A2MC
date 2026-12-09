"""The validation spec checker refuses each defect it names, and passes a clean spec.
visibility: public

Builds a small case in a temporary folder (a targets file with one calibration target, a MODIS
monthly file and a soil monthly file) and a clean spec over it; each test then plants one defect.

Run:  ~/a2mc_env/bin/python3 -m pytest tests/test_validation_series.py -p no:cacheprovider -q
"""
import copy
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from tools.validation_series import check_spec, read_observations  # noqa: E402

TARGETS = """targets:
  PFT11_leaf:
    pft: 11
    variable: FATES_LEAFC_SZPF
    observed: 124.7
    uncertainty: 0.2
    uncertainty_type: relative
    units: g C/m2
"""
MODIS = "year,month,day_mid,GPP_value\n" + "".join(
    "%d,%d,15.5,%s\n" % (y, m, "nan" if m < 5 or m > 9 else "%.2f" % (m / 2.0))
    for y in (2017, 2018) for m in range(1, 13))
SOIL = "target,year,month,mean,std_across_sites,n_sites,sites,units\n" + "".join(
    "SOIL_tsoi_2cm,%d,%d,%.2f,1.5,8,1 2 3,K\n" % (y, m, 270 + m) for y in (2017, 2018) for m in range(1, 13))

CLEAN = {
    "case": "Site_Case",
    "seasons": {"warm": [5, 6, 7, 8, 9], "cold": [10, 11, 12, 1, 2, 3, 4]},
    "series": {
        "ECO_gpp": {"kind": "process", "observations": {"file": "validation/data/modis/gpp.csv", "reader": "modis_monthly",
                                     "column": "GPP_value"},
                    "window": {"years": [2017, 2018], "months": [5, 6, 7, 8, 9]},
                    "metrics": ["nse", "bias"]},
        "SOIL_tsoi_2cm": {"kind": "process", "observations": {"file": "validation/data/soil/soil.csv", "reader": "soil_monthly",
                                           "target": "SOIL_tsoi_2cm", "uncertainty": "std_across_sites"},
                          "window": {"years": [2017, 2018]},
                          "metrics": ["bias_warm", "bias_cold", "rmse"]},
    },
    "acceptance": {"no_worse_than_baseline": {"ECO_gpp": "nse", "SOIL_tsoi_2cm": "rmse"}},
}


@pytest.fixture
def case(tmp_path):
    (tmp_path / "validation" / "data" / "modis").mkdir(parents=True)
    (tmp_path / "validation" / "data" / "soil").mkdir(parents=True)
    (tmp_path / "validation" / "targets.yaml").write_text(TARGETS)
    (tmp_path / "validation" / "data" / "modis" / "gpp.csv").write_text(MODIS)
    (tmp_path / "validation" / "data" / "soil" / "soil.csv").write_text(SOIL)
    return tmp_path


def _with(change):
    spec = copy.deepcopy(CLEAN)
    change(spec)
    return spec


def _messages(spec, case):
    return [m for _key, m in check_spec(spec, case)]


def test_a_clean_spec_passes(case):
    assert check_spec(copy.deepcopy(CLEAN), case) == []


def test_reading_drops_missing_values_and_keeps_the_uncertainty(case):
    gpp = read_observations(CLEAN["series"]["ECO_gpp"], case)
    assert len(gpp) == 10 and all(5 <= m <= 9 for _y, m, _v, _u in gpp)
    soil = read_observations(CLEAN["series"]["SOIL_tsoi_2cm"], case)
    assert len(soil) == 24 and soil[0][3] == 1.5


def test_a_series_without_a_known_kind_is_refused(case):
    spec = _with(lambda s: s["series"]["ECO_gpp"].pop("kind"))
    assert any("is not `process`" in m for m in _messages(spec, case))
    spec = _with(lambda s: s["series"]["ECO_gpp"].__setitem__("kind", "holdout"))
    assert any("is not `process`" in m for m in _messages(spec, case))


def test_a_process_series_on_a_calibration_targets_quantity_is_refused(case):
    spec = _with(lambda s: s["series"].__setitem__("PFT11_leaf", copy.deepcopy(s["series"]["ECO_gpp"])))
    assert any("cannot be a `process` series" in m for m in _messages(spec, case))


def test_a_split_series_names_a_calibration_target_the_case_holds(case):
    split = copy.deepcopy(CLEAN["series"]["ECO_gpp"])
    split["kind"] = "split"
    spec = _with(lambda s: s["series"].__setitem__("PFT11_leaf", copy.deepcopy(split)))
    assert check_spec(spec, case) == []                      # the target's own key: it splits that target
    spec = _with(lambda s: s["series"].__setitem__("ECO_gpp", dict(split)))
    assert any("names no calibration target" in m for m in _messages(spec, case))
    spec = _with(lambda s: s["series"].__setitem__("ECO_gpp", dict(split, target="PFT99_leaf")))
    assert any("which the targets file does not hold" in m for m in _messages(spec, case))


def test_a_key_no_model_variable_resolves_to_is_refused(case):
    spec = _with(lambda s: s["series"].__setitem__("ECO_nosuchvariable", s["series"].pop("ECO_gpp")))
    spec["acceptance"]["no_worse_than_baseline"].pop("ECO_gpp")
    assert any("resolves to no model variable" in m for m in _messages(spec, case))


def test_a_missing_observation_file_is_refused(case):
    spec = _with(lambda s: s["series"]["ECO_gpp"]["observations"].__setitem__("file", "validation/data/none.csv"))
    assert any("does not exist" in m for m in _messages(spec, case))


def test_an_unknown_reader_and_a_missing_column_are_refused(case):
    spec = _with(lambda s: s["series"]["ECO_gpp"]["observations"].__setitem__("reader", "fluxnet_daily"))
    assert any("is not one of" in m for m in _messages(spec, case))
    spec = _with(lambda s: s["series"]["ECO_gpp"]["observations"].__setitem__("column", "LAI_value"))
    assert any("column 'LAI_value' is not in" in m for m in _messages(spec, case))


def test_a_malformed_window_and_an_empty_window_are_refused(case):
    spec = _with(lambda s: s["series"]["ECO_gpp"].__setitem__("window", {"years": [2018, 2017]}))
    assert any("first <= last" in m for m in _messages(spec, case))
    spec = _with(lambda s: s["series"]["ECO_gpp"].__setitem__("window", {"years": [2002, 2010]}))
    assert any("no observation" in m for m in _messages(spec, case))


def test_an_unknown_metric_and_an_undefined_season_are_refused(case):
    spec = _with(lambda s: s["series"]["ECO_gpp"]["metrics"].append("r_squared"))
    assert any("metric 'r_squared' is not one of" in m for m in _messages(spec, case))
    spec = _with(lambda s: s["series"]["SOIL_tsoi_2cm"]["metrics"].append("bias_spring"))
    assert any("names a season" in m for m in _messages(spec, case))


def test_an_acceptance_rule_on_an_unlisted_series_or_unreported_metric_is_refused(case):
    spec = _with(lambda s: s["acceptance"]["no_worse_than_baseline"].__setitem__("SOIL_tsoi_20cm", "rmse"))
    assert any("names a series the spec does not list" in m for m in _messages(spec, case))
    spec = _with(lambda s: s["acceptance"]["no_worse_than_baseline"].__setitem__("ECO_gpp", "kge"))
    assert any("does not report" in m for m in _messages(spec, case))
