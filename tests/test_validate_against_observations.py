"""The validation comparison: extracts as the scorer does, keeps held-out years out of diagnosis,
never reads a split series in diagnosis, refuses validation before convergence, and judges acceptance
against the baseline.
visibility: public

Builds a small case in a temporary folder (a validation spec over a MODIS-like GPP file and a soil
temperature file) and synthetic extracted monthly files, whose values are known, then runs the tool's
`main()` in process.

Run:  ~/a2mc_env/bin/python3 -m pytest tests/test_validate_against_observations.py -p no:cacheprovider -q
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

netCDF4 = pytest.importorskip("netCDF4")

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import tools.validate_against_observations as vao  # noqa: E402
from tools.extract_site_common import LEVGRND_NODE_DEPTHS_M  # noqa: E402

YEARS = (2016, 2018)
GPP_GCM2DAY = 3.0          # every month, in the synthetic file
TSOI_K = 275.0             # every month and level


def _write_nc(path, gpp_gcm2day=GPP_GCM2DAY, tsoi=TSOI_K, with_tsoi=True):
    n = (YEARS[1] - YEARS[0] + 1) * 12
    with netCDF4.Dataset(str(path), "w") as d:
        d.createDimension("time", n)
        d.createDimension("levgrnd", len(LEVGRND_NODE_DEPTHS_M))
        d.createDimension("lndgrid", 1)
        g = d.createVariable("FATES_GPP", "f8", ("time", "lndgrid"))
        g.units = "kg m-2 s-1"
        g[:] = np.full((n, 1), gpp_gcm2day / 1000.0 / 86400.0)
        lv = d.createVariable("levgrnd", "f8", ("levgrnd",))
        lv[:] = np.asarray(LEVGRND_NODE_DEPTHS_M)
        if with_tsoi:
            t = d.createVariable("TSOI", "f8", ("time", "levgrnd", "lndgrid"))
            t.units = "K"
            t[:] = np.full((n, len(LEVGRND_NODE_DEPTHS_M), 1), tsoi)
    return path


def _spec():
    return {
        "case": "Site_Case",
        "seasons": {"warm": [5, 6, 7, 8, 9], "cold": [10, 11, 12, 1, 2, 3, 4]},
        "series": {
            "ECO_gpp": {"kind": "process", "observations": {"file": "validation/data/modis/gpp.csv", "reader": "modis_monthly",
                                         "column": "GPP_value", "units": "gC/m^2/day"},
                        "window": {"years": list(YEARS), "months": [5, 6, 7, 8, 9]},
                        "metrics": ["bias", "rmse", "peak_month"]},
            "SOIL_tsoi_2cm": {"kind": "process", "observations": {"file": "validation/data/soil/soil.csv", "reader": "soil_monthly",
                                               "target": "SOIL_tsoi_2cm", "uncertainty": "std_across_sites",
                                               "units": "K"},
                              "window": {"years": list(YEARS)}, "metrics": ["bias_warm", "bias_cold", "rmse"]},
        },
        "acceptance": {"no_worse_than_baseline": {"ECO_gpp": "rmse", "SOIL_tsoi_2cm": "rmse"}},
    }


@pytest.fixture
def case(tmp_path):
    v = tmp_path / "case" / "validation"
    (v / "data" / "modis").mkdir(parents=True)
    (v / "data" / "soil").mkdir(parents=True)
    (v / "targets.yaml").write_text("targets:\n  PFT11_leaf: {pft: 11, variable: FATES_LEAFC_SZPF, observed: 124.7, "
                                    "uncertainty: 0.2, uncertainty_type: relative}\n")
    rows = ["year,month,day_mid,GPP_value"] + ["%d,%d,15.5,%s" % (y, m, "nan" if m < 5 or m > 9 else "2.0")
                                               for y in range(YEARS[0], YEARS[1] + 1) for m in range(1, 13)]
    (v / "data" / "modis" / "gpp.csv").write_text("\n".join(rows) + "\n")
    rows = ["target,year,month,mean,std_across_sites,n_sites,sites,units"] + [
        "SOIL_tsoi_2cm,%d,%d,%.1f,1.0,8,1 2,K" % (y, m, 280.0 if 5 <= m <= 9 else 270.0)
        for y in range(YEARS[0], YEARS[1] + 1) for m in range(1, 13)]
    (v / "data" / "soil" / "soil.csv").write_text("\n".join(rows) + "\n")
    (v / "validation_series.yaml").write_text(yaml.safe_dump(_spec()))
    (tmp_path / "case" / "memory").mkdir()
    return tmp_path / "case"


def _nc(tmp_path, name="run", **kw):
    return _write_nc(tmp_path / ("%s_all_variables_monthly_%d_%d.nc" % (name, YEARS[0], YEARS[1])), **kw)


def _metrics(out):
    with open(out / "metrics.csv") as fh:
        return {(r["run"], r["series"], r["metric"]): r for r in csv.DictReader(fh)}


def test_diagnostic_mode_extracts_as_the_scorer_does_and_records_the_reading(case, tmp_path):
    out = tmp_path / "out"
    rc = vao.main(["--case", str(case), "--run", "b=%s" % _nc(tmp_path), "--out", str(out),
                   "--mode", "diagnostic", "--round", "1", "--reason", "test", "--no-plots"])
    assert rc == 0
    m = _metrics(out)
    assert float(m[("b", "ECO_gpp", "bias")]["simulated"]) == pytest.approx(GPP_GCM2DAY - 2.0)   # unit conversion
    assert float(m[("b", "SOIL_tsoi_2cm", "bias_warm")]["simulated"]) == pytest.approx(TSOI_K - 280.0)
    assert float(m[("b", "SOIL_tsoi_2cm", "bias_cold")]["simulated"]) == pytest.approx(TSOI_K - 270.0)
    with open(out / "points.csv") as fh:
        pts = list(csv.DictReader(fh))
    assert len([p for p in pts if p["series"] == "ECO_gpp"]) == 15        # 3 years x May-Sep
    assert json.loads((out / "consultation.json").read_text())["reason"] == "test"


def test_diagnostic_mode_never_reads_a_split_series(case, tmp_path):
    spec = _spec()
    spec["series"]["PFT11_leaf"] = dict(spec["series"]["ECO_gpp"], kind="split")   # the target's own quantity
    (case / "validation" / "validation_series.yaml").write_text(yaml.safe_dump(spec))
    out = tmp_path / "out"
    args = ["--case", str(case), "--run", "b=%s" % _nc(tmp_path), "--out", str(out), "--mode", "diagnostic", "--no-plots"]
    assert vao.main(args) == 0
    with open(out / "points.csv") as fh:
        assert {p["series"] for p in csv.DictReader(fh)} == {"ECO_gpp", "SOIL_tsoi_2cm"}
    assert json.loads((out / "consultation.json").read_text())["held_out"] == ["PFT11_leaf"]
    assert vao.main(args + ["--series", "PFT11_leaf"]) == 2


def test_validation_mode_is_refused_before_convergence(case, tmp_path):
    nc = _nc(tmp_path)
    args = ["--case", str(case), "--run", "baseline=%s" % nc, "--run", "final=%s" % nc,
            "--out", str(tmp_path / "out"), "--mode", "validation", "--round", "1", "--no-plots"]
    assert vao.main(args) == 2
    assert vao.main(args + ["--pre-convergence", "the PI asked for the best candidate"]) == 0


def test_validation_mode_judges_acceptance_against_the_baseline(case, tmp_path):
    (case / "memory" / "workflow_state_offline_r01.json").write_text(json.dumps({"phase6_decision": {"decision": "converge"}}))
    base = _nc(tmp_path, "base", gpp_gcm2day=2.5)        # nearer the observed 2.0
    worse = _nc(tmp_path, "worse", gpp_gcm2day=4.0)
    out = tmp_path / "out"
    assert vao.main(["--case", str(case), "--run", "baseline=%s" % base, "--run", "final=%s" % worse,
                     "--out", str(out), "--mode", "validation", "--round", "1", "--no-plots"]) == 0
    s = json.loads((out / "summary.json").read_text())
    assert s["verdict"] == "degraded" and s["acceptance"]["ECO_gpp"]["no_worse_than_baseline"] is False
    assert s["acceptance"]["SOIL_tsoi_2cm"]["no_worse_than_baseline"] is True


def test_a_spec_with_findings_stops_before_reading(case, tmp_path):
    spec = _spec()
    spec["series"]["PFT11_leaf"] = spec["series"]["ECO_gpp"]          # a target's quantity as a process series
    (case / "validation" / "validation_series.yaml").write_text(yaml.safe_dump(spec))
    assert vao.main(["--case", str(case), "--run", "b=%s" % _nc(tmp_path), "--out", str(tmp_path / "out"),
                     "--mode", "diagnostic", "--no-plots"]) == 2
    assert not (tmp_path / "out").exists()


def test_a_series_missing_from_a_run_is_reported(case, tmp_path, capsys):
    out = tmp_path / "out"
    assert vao.main(["--case", str(case), "--run", "b=%s" % _nc(tmp_path, with_tsoi=False), "--out", str(out),
                     "--mode", "diagnostic", "--no-plots"]) == 1
    assert "NOT EXTRACTED  SOIL_tsoi_2cm in b" in capsys.readouterr().err


def _axis_after_plot(points, label):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    ax.plot([y + (m - 0.5) / 12.0 for y, m, _v, _u in points], [v for _y, _m, v, _u in points], "o")
    if label:
        vao._time_axis(ax, points)
    fig.canvas.draw()
    out = (ax.xaxis.get_offset_text().get_text(), [t.get_text() for t in ax.get_xticklabels()], ax.get_xlabel())
    plt.close(fig)
    return out


def test_a_window_inside_one_year_is_labelled_by_month_never_by_an_offset():
    pts = [(2016, m, 0.3, 0.1) for m in range(7, 13)]
    offset_default, _ticks, _x = _axis_after_plot(pts, label=False)
    assert offset_default, "the default axis shows no offset here, so this test cannot see the defect it guards"
    offset, ticks, xlabel = _axis_after_plot(pts, label=True)
    assert offset == ""
    assert ticks == ["Jul\n2016", "Aug\n2016", "Sep\n2016", "Oct\n2016", "Nov\n2016", "Dec\n2016"]
    assert xlabel == "month"


def test_a_window_of_several_years_is_labelled_by_plain_years():
    pts = [(y, m, 1.0, None) for y in range(2005, 2016) for m in (6, 7, 8)]
    offset, ticks, xlabel = _axis_after_plot(pts, label=True)
    assert offset == ""
    assert xlabel == "year"
    assert all("e" not in t and "+" not in t for t in ticks if t)
