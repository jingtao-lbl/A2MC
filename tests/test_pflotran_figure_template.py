"""The PFLOTRAN template's Phase-6 figure script draws what the backend scores, and refuses when it would not.

visibility: public

WHAT IS UNDER TEST: use_cases/PFLOTRAN_template/scripts/plot_sim_vs_obs_all_targets.py, the
all-targets simulated-vs-observed figure a PFLOTRAN case copies into its Phase-6 folder
(`pflotran-run-workflow` Step 7). Its promises, each held here:

  the curves ARE the scores        the concentration curve's window mean is the backend's
                                   outflow_concentration value, and a measured series built from
                                   the flux curve scores NRMSE 0 through the backend's outflow_flux
  the self-check refuses           a score the drawn curve does not reproduce stops the script
  measured data as measured        blank and non-numeric cells are gaps, CRLF files read, and the
                                   experiment start is added exactly once (hours or days)
  nothing silently dropped         an arm whose tape ends inside a window gets an unscored row
  the band is the target's         `uncertainty` before `cost_config.tolerance`
  a template is not run in place   the copy in scripts/ refuses; a reduce it cannot draw is refused

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).
All data are synthetic, so the test needs no case on disk.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pflotran_figure_template.py -p no:cacheprovider --basetemp=tmp/pytest_pflotran_figure
"""
from __future__ import annotations

import csv
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from models.pflotran.backend import PFLOTRAN_TIME_COLUMN, PFLOTRANBackend  # noqa: E402

TEMPLATE = REPO / "use_cases/PFLOTRAN_template/scripts/plot_sim_vs_obs_all_targets.py"
WATER, SI = "east Water Mass [kg/h]", "east SiO2(aq) [mol/h]"
START = 50.0                                   # the synthetic deck's experiment start [model h]


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def tpl():
    return load(TEMPLATE, "_pflotran_fig_template")


@pytest.fixture
def workdir(tmp_path):
    """A folder inside the repository: the script finds the repo root from its own location."""
    if REPO in tmp_path.resolve().parents:
        yield tmp_path
        return
    d = Path(tempfile.mkdtemp(prefix="pytest_pflotran_figure_", dir=REPO / "tmp"))
    yield d
    shutil.rmtree(d, ignore_errors=True)


def series(t_end: float = 200.0) -> dict:
    """A synthetic tape: outflow is negative (out of the domain), with two hours of zero outflow."""
    t = np.arange(0.0, t_end + 1.0, 1.0)
    w = -2.0 - 0.5 * np.sin(t / 7.0)
    w[[70, 71]] = 0.0
    x = -1.0e-3 * (1.0 + 0.2 * np.cos(t / 5.0))
    return {PFLOTRAN_TIME_COLUMN: list(t), WATER: list(w), SI: list(x)}


def conc_target(**kw) -> dict:
    t = dict(name="outflow_Si", variable=SI, denominator=WATER, reduce="outflow_concentration",
             window=[60.0, 120.0], observed=4.0e-4, units="mol/L", experiment_start_h=START)
    t.update(kw)
    return t


def write_tape(run_dir: Path, data: dict) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    cols = [PFLOTRAN_TIME_COLUMN, WATER, SI]
    lines = [",".join(f'"{c}"' for c in cols)]
    lines += ["  ".join(f"{data[c][i]:.12e}" for c in cols) for i in range(len(data[cols[0]]))]
    (run_dir / "pflotran-mas.dat").write_text("\n".join(lines) + "\n")


def write_flux_series(path: Path, data: dict, tpl, scale: float = 1.0) -> None:
    """A measured hydrograph equal to `scale` times the drawn flux curve, at hourly tape rows."""
    t = np.asarray(data[PFLOTRAN_TIME_COLUMN])
    q = tpl.flux_curve(data, dict(variable=WATER))
    sel = (t >= START) & (t <= 190.0)
    np.savetxt(path, np.column_stack([(t[sel] - START) / 24.0, scale * q[sel]]))


# ------------------------------------------------------------------------------ a template is not run in place

def test_the_template_refuses_to_run_from_scripts(tpl):
    with pytest.raises(SystemExit, match="THIS IS A TEMPLATE"):
        tpl.main(["--arm", "x|y", "--title", "t", "--out", "never.png"])


# ------------------------------------------------------------------------------ the curves are the scores

def test_the_concentration_curve_window_mean_is_the_backend_score(tpl):
    data, target = series(), conc_target()
    scored = PFLOTRANBackend().reduce_derived(data, target, "outflow_concentration")
    c = tpl.concentration_curve(data, target)
    assert np.isnan(c[70]) and np.isnan(c[71]), "zero outflow is no concentration, not zero"
    t = np.asarray(data[PFLOTRAN_TIME_COLUMN])
    sel = (t >= 60) & (t <= 120) & np.isfinite(c)
    assert np.mean(c[sel]) == pytest.approx(scored, rel=1e-12)
    tpl.self_check(data, target, scored, "control")          # passes


def test_the_self_check_refuses_a_score_the_curve_does_not_reproduce(tpl, monkeypatch):
    data, target = series(), conc_target()
    scored = PFLOTRANBackend().reduce_derived(data, target, "outflow_concentration")
    with pytest.raises(SystemExit, match="SELF-CHECK FAILED"):
        tpl.self_check(data, target, scored * (1 + 1e-6), "perturbed score")
    real = tpl.concentration_curve
    monkeypatch.setattr(tpl, "concentration_curve", lambda d, t: 2.0 * real(d, t))
    with pytest.raises(SystemExit, match="SELF-CHECK FAILED"):
        tpl.self_check(data, target, scored, "wrong formula")


def test_a_hydrograph_built_from_the_flux_curve_scores_nrmse_zero(tpl, workdir):
    data = series()
    target = dict(name="hydrograph", variable=WATER, reduce="outflow_flux", window=[START, 190.0],
                  observed=1.0, experiment_start_h=START)
    exact, doubled = workdir / "exact.txt", workdir / "doubled.txt"
    write_flux_series(exact, data, tpl)
    write_flux_series(doubled, data, tpl, scale=2.0)
    backend = PFLOTRANBackend()
    assert backend.reduce_derived(data, dict(target, observed_series_file=str(exact)),
                                  "outflow_flux") == pytest.approx(1.0, abs=1e-12)
    assert backend.reduce_derived(data, dict(target, observed_series_file=str(doubled)),
                                  "outflow_flux") > 1.1


# ------------------------------------------------------------------------------ measured data, as measured

def test_blank_and_text_cells_are_gaps_and_crlf_files_read(tpl, workdir):
    tab = workdir / "tab.txt"
    tab.write_bytes(b"Time (h)\tSi\tNa\r\n0\t1.5\t9\r\n1\t\t9\r\n2\tn.d.\t9\r\n3\t2.5\t9\r\n")
    t, v = tpl.read_measured(tab, "Time (h)", "Si")
    assert list(t) == [0.0, 3.0] and list(v) == [1.5, 2.5]
    comma = workdir / "comma.csv"
    comma.write_text("hour,Si\n4,0.5\n5,\n")
    t, v = tpl.read_measured(comma, "hour", "Si")
    assert list(t) == [4.0] and list(v) == [0.5]


def test_the_experiment_start_is_added_once_in_hours_or_days(tpl, workdir):
    f = workdir / "obs.txt"
    f.write_text("Time\tSi\n0\t1\n2\t1\n")
    t_h, _ = tpl.measured_series(conc_target(), f"{f}|Time|Si|h")
    t_d, _ = tpl.measured_series(conc_target(), f"{f}|Time|Si|d")
    assert list(t_h) == [START, START + 2.0]
    assert list(t_d) == [START, START + 48.0]
    assert tpl.measured_series(conc_target(), None) is None


def test_the_band_is_the_target_uncertainty_before_the_tolerance(tpl):
    assert tpl.band(dict(uncertainty=0.3), {"tolerance": 0.2}) == 0.3
    assert tpl.band({}, {"tolerance": 0.2}) == 0.2


# ------------------------------------------------------------------------------ the whole figure

def setup_case(workdir: Path, tpl, extra_target: dict | None = None):
    full, cut = series(), series(t_end=100.0)              # `cut` ends inside both windows
    write_tape(workdir / "control", full)
    write_tape(workdir / "truncated", cut)
    write_flux_series(workdir / "hydro.txt", full, tpl, scale=1.1)
    (workdir / "obs.txt").write_bytes(b"Time (h)\tSi\r\n10\t4e-4\r\n20\t\r\n40\t5e-4\r\n")
    targets = {"outflow_Si": {k: v for k, v in conc_target(uncertainty=0.30).items() if k != "name"},
               "hydrograph": dict(variable=WATER, reduce="outflow_flux", window=[START, 190.0],
                                  observed=1.0, uncertainty=0.25, experiment_start_h=START,
                                  observed_series_file=str(workdir / "hydro.txt"))}
    targets.update(extra_target or {})
    (workdir / "targets.yaml").write_text(yaml.safe_dump(
        {"cost_config": {"tolerance": 0.20}, "targets": targets}, sort_keys=False))
    copy_dir = workdir / "phase6_stem"
    copy_dir.mkdir(exist_ok=True)
    shutil.copy(TEMPLATE, copy_dir / TEMPLATE.name)
    return load(copy_dir / TEMPLATE.name, f"_pflotran_fig_copy_{id(workdir)}"), full


def argv(workdir: Path) -> list:
    return ["--targets", str(workdir / "targets.yaml"),
            "--arm", f"{workdir / 'control'}|control", "--arm", f"{workdir / 'truncated'}|truncated",
            "--obs", f"outflow_Si|{workdir / 'obs.txt'}|Time (h)|Si|h",
            "--shade", "150|170|held out", "--title", "a synthetic finding",
            "--out", str(workdir / "phase6_stem" / "R1_alltargets_2cases_test.png")]


def test_the_figure_writes_the_backend_scores_and_names_what_it_could_not_score(tpl, workdir):
    copy, full = setup_case(workdir, tpl)
    assert copy.main(argv(workdir)) == 0
    out = workdir / "phase6_stem" / "R1_alltargets_2cases_test.png"
    assert out.is_file() and out.with_suffix(".caption.md").is_file()
    rows = list(csv.DictReader(out.with_suffix(".csv").open()))
    assert [(r["arm"], r["target"]) for r in rows] == [
        ("control", "outflow_Si"), ("control", "hydrograph"),
        ("truncated", "outflow_Si"), ("truncated", "hydrograph")]
    backend = PFLOTRANBackend()
    doc = yaml.safe_load((workdir / "targets.yaml").read_text())["targets"]
    si = backend.reduce_derived(full, dict(doc["outflow_Si"], name="outflow_Si"), "outflow_concentration")
    hy = backend.reduce_derived(full, dict(doc["hydrograph"], name="hydrograph"), "outflow_flux")
    assert float(rows[0]["simulated"]) == pytest.approx(si, rel=1e-12)
    assert float(rows[0]["score"]) == pytest.approx(si / 4.0e-4, rel=1e-12)
    assert float(rows[0]["band"]) == 0.30                  # the target's, not the 0.20 tolerance
    assert rows[0]["in_band"] == str(abs(si / 4.0e-4 - 1.0) <= 0.30)
    assert float(rows[1]["simulated"]) == pytest.approx(hy, rel=1e-12)
    assert rows[2]["score"] == "" and rows[3]["score"] == "", "a truncated tape is unscored, not dropped"


def test_a_reduce_the_figure_cannot_draw_is_refused(tpl, workdir):
    copy, _ = setup_case(workdir, tpl, {"et": dict(variable=WATER, reduce="time_mean", window=[60, 120],
                                                  observed=1.0)})
    with pytest.raises(SystemExit, match="cannot draw"):
        copy.main(argv(workdir))


def test_an_obs_naming_no_target_is_refused(tpl, workdir):
    copy, _ = setup_case(workdir, tpl)
    with pytest.raises(SystemExit, match="not a target"):
        copy.main(argv(workdir) + ["--obs", f"outflow_Zz|{workdir / 'obs.txt'}|Time (h)|Si|h"])
