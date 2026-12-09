#!/usr/bin/env python3
"""Compare runs with a case's validation data, the observations the case never scores.
visibility: public

    python tools/validate_against_observations.py --case use_cases/<Model>_<Case> \\
        --run baseline=<{case}_all_variables_monthly_{y0}_{y1}.nc> [--run final=<...nc>] \\
        --out use_cases/<Model>_<Case>/memory/phase_results/<stem>/validation \\
        --mode diagnostic|validation [--round R] [--series ECO_gpp,SOIL_tsoi_2cm] \\
        [--reason "<what is being diagnosed>"] [--pre-convergence "<why>"]

Reads the case's validation spec, `validation/validation_series.yaml`, and refuses to read anything
when `tools/validation_series.py::check_spec` finds a problem in it. Each `--run` is one extracted
monthly file of a transient run (`tools/extract_monthly_variables_FATES.py` writes them). Every series
is extracted with the scorer's own dispatcher, `tools/evaluate_case.py::extract_all_series`, so its
model variable, depth and unit conversion are those the scorer would use, and compared with its
observations point by point, each point one month. Metrics come from `tools/cost_functions.py`; the
spec's seasons define `bias_<season>` and `rmse_<season>`; `peak_month` and `amplitude` are read from
the monthly climatology of the window.

MODES.
    diagnostic  Phases 2 and 3: read to locate a model error. Only `process` series are read, a
                different quantity from every target; a `split` series, a target's quantity over another
                period or place, is skipped, and naming one with --series is refused, since reading it
                before Phase 7 lets the test data steer the calibration. Writes `consultation.json`, the
                record of the reading (series, reason, runs).
    validation  Phase 7: the final configuration against the baseline. Refused before the round's
                Phase-6 `converge` decision unless `--pre-convergence "<why>"` says why (a
                non-converged round's best candidate, run when the PI asks). Judges the spec's
                `acceptance` and writes the verdict.

OUTPUT, in `--out`: `metrics.csv` (run, series, metric, simulated, observed, n), `points.csv` (each
compared month: run, series, year, month, observed, uncertainty, simulated), `summary.json`, and per
series a figure `<key>.png`, stamped with its provenance (`tools/figure_provenance.py`), and its caption
`<key>.caption.md`, which names the reader that read the runs.

EXIT. 2: the spec has findings, a run file is missing, or validation mode is refused. 1: a series
could not be extracted from a run (a missing variable), reported by name. 0: otherwise.

ADAPTER MODELS. This file is the FATES script and the shared driver. A model under `models/` has its own
script, `tools/<model>_validate_against_observations.py`, whose `--run NAME=<case directory>` it reads with its
backend and its own calendar, and which passes that reader to `main(argv, simulate_run=...)`. Everything else,
the spec checks, the modes, the metrics, the figures and the outputs, is this code path for every model.

Design: memory/dev_logs/20261125d_Plan_A_Validation_Step_For_The_Offline_Agent.md (sections 3 and 4).
Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.validation_series import (check_spec, default_spec_path, load_spec, read_observations,  # noqa: E402
                                    readable_in_diagnosis)

FATES_READER = "`tools/evaluate_case.py::extract_all_series`"
FILE_YEARS = re.compile(r"_all_variables_monthly_(\d{4})_(\d{4})\.nc$")
HIGHER_IS_BETTER = {"nse", "kge", "correlation"}


def file_years(path):
    """(first, last) year of an extracted monthly file, from its name; None when it does not say."""
    m = FILE_YEARS.search(Path(path).name)
    return (int(m.group(1)), int(m.group(2))) if m else None


def series_points(series, case_dir):
    """The observation points a series is compared at, those inside its window.
    [(year, month, value, uncertainty)]"""
    w = series["window"]
    out = []
    for y, m, v, u in read_observations(series, case_dir):
        if not (w["years"][0] <= y <= w["years"][1]) or (w.get("months") and m not in w["months"]):
            continue
        out.append((y, m, v, u))
    return out


def simulate(nc_file, key, units, points, year_start):
    """Simulated values at each point, through the scorer's dispatcher; None when not extracted."""
    from tools.evaluate_case import extract_all_series
    windows = {key: [[(y - year_start) * 12 + (m - 1)] for y, m, _v, _u in points]}
    got = extract_all_series(Path(nc_file), {key: {"units": units}}, windows).get(key)
    if got is None or len(got) != len(points):
        return None
    return np.asarray(got, dtype=float)


def _climatology(months, values):
    by = {}
    for m, v in zip(months, values):
        if np.isfinite(v):
            by.setdefault(m, []).append(v)
    return {m: float(np.mean(vs)) for m, vs in sorted(by.items())}


def metric_values(metric, sim, obs, months, seasons):
    """(simulated, observed) for one metric: for a skill or error metric the value itself in the
    first slot and None in the second; for peak_month and amplitude, the simulated and observed."""
    from tools.cost_functions import CostFunction
    ok = np.isfinite(sim) & np.isfinite(obs)
    sim, obs, months = sim[ok], obs[ok], np.asarray(months)[ok]
    if metric in ("peak_month", "amplitude"):
        cs, co = _climatology(months, sim), _climatology(months, obs)
        if not cs or not co:
            return None, None
        if metric == "peak_month":
            return float(max(cs, key=cs.get)), float(max(co, key=co.get))
        return max(cs.values()) - min(cs.values()), max(co.values()) - min(co.values())
    base, season = metric, None
    for prefix in ("bias_", "rmse_"):
        if metric.startswith(prefix):
            base, season = prefix[:-1], metric[len(prefix):]
    if season:
        keep = np.isin(months, seasons[season])
        sim, obs = sim[keep], obs[keep]
    if sim.size < (3 if base in ("nse", "kge", "correlation") else 1):
        return None, None
    return float(CostFunction(base).compute(sim, obs).value), None


def better_or_equal(metric, final, baseline):
    """Is `final` no worse than `baseline` on `metric`? Skill scores higher, errors smaller (|bias|)."""
    if final is None or baseline is None:
        return None
    if metric in HIGHER_IS_BETTER:
        return final >= baseline
    return abs(final) <= abs(baseline)


def _break(t, values, gap):
    """(t, values) with a NaN inserted before each point that starts a new run of months, so a
    plotted line is not drawn across a gap in the data."""
    t2, v2 = [], []
    for ti, vi, gi in zip(t, values, gap):
        if gi:
            t2.append(np.nan)
            v2.append(np.nan)
        t2.append(ti)
        v2.append(vi)
    return np.array(t2), np.array(v2)


def _time_axis(ax, points):
    """Label panel (a)'s time axis: a window under two years by month and year, a longer one by plain whole years.
    Never matplotlib's offset notation, which prints a window inside one year as small fractions plus '+2.016e3'."""
    import calendar
    ym = sorted({(y, m) for y, m, _v, _u in points})
    if ym and (ym[-1][0] * 12 + ym[-1][1]) - (ym[0][0] * 12 + ym[0][1]) < 24:
        ticks = ym[::1 if len(ym) <= 12 else 2]
        ax.set_xticks([y + (m - 0.5) / 12.0 for y, m in ticks])
        ax.set_xticklabels(["%s\n%d" % (calendar.month_abbr[m], y) for y, m in ticks])
        ax.set_xlabel("month")
    else:
        ax.ticklabel_format(axis="x", useOffset=False, style="plain")
        ax.set_xlabel("year")


def plot_series(key, series, points, sims, metrics_by_run, out_dir, mode, reader=FATES_READER):
    """One figure per series: (a) the window's monthly points, (b) the monthly climatology. `reader` names what
    read the runs, for the caption."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"savefig.dpi": 200, "figure.constrained_layout.use": True, "font.size": 9,
                         "axes.labelsize": 9.5, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
                         "legend.fontsize": 8.5, "axes.spines.top": False, "axes.spines.right": False,
                         "legend.frameon": False})
    colours = ["#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#F0E442"]   # Okabe-Ito
    t = np.array([y + (m - 0.5) / 12.0 for y, m, _v, _u in points])
    # a line joins consecutive months only: a gap the window leaves (a winter) is not bridged
    k = np.array([y * 12 + m for y, m, _v, _u in points])
    gap = np.concatenate([[False], np.diff(k) > 1])
    obs = np.array([v for _y, _m, v, _u in points])
    unc = np.array([u if u is not None else np.nan for _y, _m, _v, u in points])
    months = [m for _y, m, _v, _u in points]
    units = series["observations"].get("units", "")
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"width_ratios": [2.2, 1]})
    if np.isfinite(unc).any():
        tb, lo = _break(t, obs - unc, gap)
        _tb, hi = _break(t, obs + unc, gap)
        a.fill_between(tb, lo, hi, color="#BBBBBB", alpha=0.6, lw=0, label="observed ± spread")
    a.plot(t, obs, "o", color="#000000", ms=2.5, label="observed")
    cl_o = _climatology(months, obs)
    b.plot(list(cl_o), list(cl_o.values()), "o-", color="#000000", lw=1.2, ms=3, label="observed")
    for i, (run, sim) in enumerate(sims.items()):
        c = colours[i % len(colours)]
        a.plot(*_break(t, sim, gap), "-", color=c, lw=0.9, label=run)
        cl_s = _climatology(months, sim)
        b.plot(list(cl_s), list(cl_s.values()), "o-", color=c, lw=1.2, ms=3, label=run)
    _time_axis(a, points)
    a.set_ylabel("%s (%s)" % (key, units))
    b.set_xlabel("month")
    b.set_xticks(sorted(set(months)))
    b.set_ylabel("monthly mean (%s)" % units)
    b.legend(loc="upper left", bbox_to_anchor=(1.02, 1.0))
    for ax, s in ((a, "a"), (b, "b")):
        ax.text(-0.12, 1.06, s, transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
    first = next(iter(sims))
    parts = []
    for metric in ("bias_warm", "bias_cold", "bias", "nse"):
        v = metrics_by_run.get(first, {}).get(metric, (None, None))[0]
        if v is not None:
            parts.append("%s %+.3g" % (metric, v))
    fig.suptitle("%s, %s: %s" % (key, first, ", ".join(parts) if parts else "no metric computed"))
    png = out_dir / ("%s.png" % key)
    (out_dir / ("%s.caption.md" % key)).write_text(
        "# %s.png\n\n![](%s.png)\n\n"
        "**%s, %s mode.** (a) Each month in the window: observed (black; grey band, the spread the "
        "observation file reports, when it reports one) and each run. (b) The monthly climatology of the "
        "same months. Observations: `%s`; model output read through %s. "
        "Drawn by `tools/validate_against_observations.py`; the points are in `points.csv` and the metrics in "
        "`metrics.csv` beside it.\n"
        % (key, key, key, mode, series["observations"]["file"], reader))
    from tools.figure_provenance import save_figure
    save_figure(fig, png, inputs=[series["observations"]["file"]],
                data=[str(out_dir / "points.csv"), str(out_dir / "metrics.csv")])
    plt.close(fig)
    return png


def phase6_decision(case_dir, rnd):
    """The round's recorded Phase-6 decision, or None."""
    p = Path(case_dir) / "memory" / ("workflow_state_offline_r%02d.json" % int(rnd))
    try:
        d = json.loads(p.read_text()).get("phase6_decision") or {}
    except (OSError, ValueError):
        return None
    return d.get("decision") if isinstance(d, dict) else None


def main(argv=None, simulate_run=None, run_label="extracted monthly file", reader=FATES_READER):
    """The driver. `simulate_run(run_path, key, series, points)` -> simulated values at the points, or None
    when the series cannot be read from that run; None here means the FATES reader (`simulate`). `reader`
    names, for the captions, what read the runs."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case", required=True)
    ap.add_argument("--run", action="append", required=True, help="NAME=%s; repeatable" % run_label)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", choices=("diagnostic", "validation"), required=True)
    ap.add_argument("--round", type=int, default=None)
    ap.add_argument("--spec", default=None, help="default: <case>/validation/validation_series.yaml")
    ap.add_argument("--series", default=None, help="comma-separated keys; default: every series")
    ap.add_argument("--year-start", type=int, default=None, help="first year of the files, if their names do not say")
    ap.add_argument("--reason", default="", help="diagnostic mode: what is being diagnosed")
    ap.add_argument("--pre-convergence", default="", help="validation mode before convergence: why")
    ap.add_argument("--no-plots", action="store_true")
    a = ap.parse_args(argv)

    case = Path(a.case)
    spec_path = Path(a.spec) if a.spec else default_spec_path(case)
    spec = load_spec(spec_path)
    findings = check_spec(spec, case)
    if findings:
        for key, msg in findings:
            print("SPEC  %s: %s" % (key, msg), file=sys.stderr)
        return 2
    if a.mode == "validation":
        if a.round is None:
            print("REFUSE: validation mode needs --round", file=sys.stderr)
            return 2
        if phase6_decision(case, a.round) != "converge" and len(a.pre_convergence.strip()) < 10:
            print("REFUSE: round %d has no Phase-6 'converge' decision; validation mode runs after it, or "
                  "with --pre-convergence \"<why>\"" % a.round, file=sys.stderr)
            return 2
        if not {"baseline", "final"} <= {r.split("=", 1)[0] for r in a.run}:
            print("REFUSE: validation mode compares --run final=<...> with --run baseline=<...>", file=sys.stderr)
            return 2
    runs = {}
    for r in a.run:
        name, _, path = r.partition("=")
        if not path or not (Path(path).is_file() if simulate_run is None else Path(path).exists()):
            print("ERROR: run %r: no %s %s" % (name, run_label, path), file=sys.stderr)
            return 2
        runs[name] = Path(path)
    keys = [k.strip() for k in a.series.split(",")] if a.series else list(spec["series"])
    unknown = [k for k in keys if k not in spec["series"]]
    if unknown:
        print("ERROR: --series names %s, which the spec does not list" % ", ".join(unknown), file=sys.stderr)
        return 2
    held = [k for k in keys if not readable_in_diagnosis(spec["series"][k])]
    if a.mode == "diagnostic" and held:
        if a.series:
            print("REFUSE: %s is a split series (a calibration target's quantity over another period or "
                  "place), read only in validation mode" % ", ".join(held), file=sys.stderr)
            return 2
        for k in held:
            print("HELD OUT  %s: a split series, read only in validation mode" % k)
        keys = [k for k in keys if k not in held]
    seasons = spec.get("seasons") or {}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    rows, point_rows, summary, missing = [], [], {"series": {}}, []
    for key in keys:
        s = spec["series"][key]
        pts = series_points(s, case)
        obs = np.array([v for _y, _m, v, _u in pts])
        months = [m for _y, m, _v, _u in pts]
        sims, mets = {}, {}
        for run, nc_file in runs.items():
            if simulate_run is None:
                y0 = (file_years(nc_file) or (a.year_start, None))[0]
                if y0 is None:
                    print("ERROR: %s names no first year; give --year-start" % nc_file.name, file=sys.stderr)
                    return 2
                sim = simulate(nc_file, key, s["observations"].get("units"), pts, y0)
            else:
                sim = simulate_run(nc_file, key, s, pts)
            if sim is None:
                missing.append("%s in %s" % (key, run))
                continue
            sims[run] = sim
            for (y, m, v, u), x in zip(pts, sim):
                point_rows.append({"run": run, "series": key, "year": y, "month": m, "observed": "%.6g" % v,
                                   "uncertainty": "" if u is None else "%.6g" % u, "simulated": "%.6g" % x})
            mets[run] = {m: metric_values(m, sim, obs, months, seasons) for m in s.get("metrics") or []}
            for m, (vs, vo) in mets[run].items():
                rows.append({"run": run, "series": key, "metric": m,
                             "simulated": "" if vs is None else "%.6g" % vs,
                             "observed": "" if vo is None else "%.6g" % vo, "n": len(pts)})
        summary["series"][key] = {"n_points": len(pts), "metrics": {r: {m: v[0] for m, v in mm.items()}
                                                                     for r, mm in mets.items()}}
        if sims and not a.no_plots:
            plot_series(key, s, pts, sims, mets, out, a.mode, reader)

    with open(out / "metrics.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["run", "series", "metric", "simulated", "observed", "n"])
        w.writeheader()
        w.writerows(rows)
    with open(out / "points.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["run", "series", "year", "month", "observed", "uncertainty", "simulated"])
        w.writeheader()
        w.writerows(point_rows)
    summary.update({"case": str(case), "spec": str(spec_path), "mode": a.mode, "round": a.round,
                    "runs": {k: str(v) for k, v in runs.items()}, "not_extracted": missing,
                    "written": datetime.now().isoformat(timespec="seconds")})
    if a.mode == "validation":
        checks, verdict = {}, "pass"
        for key, metric in ((spec.get("acceptance") or {}).get("no_worse_than_baseline") or {}).items():
            m = summary["series"].get(key, {}).get("metrics", {})
            ok = better_or_equal(metric, (m.get("final") or {}).get(metric), (m.get("baseline") or {}).get(metric))
            checks[key] = {"metric": metric, "no_worse_than_baseline": ok}
            if ok is not True:
                verdict = "degraded"
        summary.update({"acceptance": checks, "verdict": verdict, "pre_convergence": a.pre_convergence or None})
    else:
        (out / "consultation.json").write_text(json.dumps(
            {"series": keys, "held_out": held, "reason": a.reason, "round": a.round, "runs": list(runs),
             "at": summary["written"]}, indent=2) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("wrote %s: %d metric rows over %d series and %d run(s)%s"
          % (out, len(rows), len(keys), len(runs), "; verdict " + summary["verdict"] if "verdict" in summary else ""))
    for m in missing:
        print("NOT EXTRACTED  %s" % m, file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
