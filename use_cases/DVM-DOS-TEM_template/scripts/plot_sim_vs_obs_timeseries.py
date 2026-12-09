#!/usr/bin/env python3
"""One or more DVM-DOS-TEM runs against the case's scored targets: every target's series over its whole tape and around the scored record, with the observation, its spread and its tolerance.

WHAT IT IS FOR. A scored value is one record, or the mean of a few, of a long series. The series
behind it is usually the diagnosis: does the pool settle, drift, cycle or crash, and is the scored
record typical of its season or an extreme? This draws it for a handful of runs at once (a baseline
and its corners, a base and its variants), during setup, diagnosis or refinement.

NOTHING HERE IS A CASE'S. The targets, variables, tapes, plant types, compartments, records and
observations are read from the targets file; the runs are named on the command line.

ONE ROW PER TARGET, TWO PANELS:
  left    the target's series over its whole tape, one line per run, the scored record marked;
  right   the scored record with --zoom records either side (default 30: two and a half years of a
          monthly tape), the observation, its uncertainty, and the scoring tolerance.
In both panels the tolerance is a box at the scored record, 3 % of the panel's span wide, as
tools/plot_ensemble_cases.py draws it: a band across the whole axis reads as a target at every date.
With --obs-sd <csv> (one row per target, its observation's standard deviation in --sd-column, and
the number of measurements in an `n` column, which the legend calls plots when the file has a
`plot_set` column) the black bar is plus and minus one SD, floored at 0;
without it, the target's `uncertainty` times the observation.

THE FIGURE AND THE SCORE CANNOT DISAGREE. The series is the backend's own selection
(`select_group_series`, which sums a target's `pfts` and its compartments as the scorer does), and
each run's scored value is `tools.model_evaluate_case.reduce_target`, the scorer's function. The
table written beside the figure gives that value, the observation and |ln(simulated / observed)|.

THE TIME AXIS. A transient or scenario tape is dated when --stage-start gives the first year of its
stage (the transient stage starts in the climate file's first year); a monthly record i is then the
calendar month start + i/12. Without it, the axis is the record index, which is the only honest
axis for the pre-run, equilibrium and spin-up stages.

THE CONTROL AND THE LOG AXIS. The run named by --control (default `baseline`) is drawn black dashed
on top, so a cycle's control reads at a glance whatever it is labelled. --log NAME,NAME draws those
targets' panels on a log y axis, its limits set from the runs and the tolerance, for a target whose runs
span orders of magnitude.

OUTPUTS, in --outdir: `<prefix>_sim_vs_obs_timeseries.png` (saved with its provenance stamp,
tools/figure_provenance.py) and `<prefix>_sim_vs_obs_scored_values.csv` (one row per run and target).

Usage (the case's site config sourced, from the repository root):
    python use_cases/DVM-DOS-TEM_<Case>/scripts/plot_sim_vs_obs_timeseries.py \\
        --run baseline=<case dir> [--run lower=<case dir> ...] --targets "$A2MC_VALIDATION_TARGETS" \\
        --outdir <phase_results/{stem}/> --prefix R1_baseline_3runs [--stage-start 1901] \\
        [--title "the finding, as a sentence"] [--only NAME,NAME] [--zoom 30] [--control LABEL] [--log NAME,NAME] \\
        [--obs-sd <observations csv> [--sd-column sd_gC]]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np
import yaml

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models").is_dir() and (p / "tools").is_dir())
sys.path.insert(0, str(REPO))

import importlib  # noqa: E402

importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402
from tools.figure_provenance import save_figure  # noqa: E402
from tools.model_evaluate_case import reduce_target  # noqa: E402

# Selected-run comparison of the A2MC biomass-vs-targets template (`plotting` skill): the baseline
# black dashed, every other run a solid line of its own colour (Okabe-Ito), the observation a black
# diamond, the tolerance a yellow box with an orange edge at the scored record, drawn over the lines.
RUN_COLOURS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]


def scored_index(target: dict, n: int):
    """The record index (or [lo, hi] window) the target scores, as non-negative indices."""
    if "window" in target:
        lo, hi = target["window"]
        lo = lo % n
        hi = n - 1 if hi == -1 else hi % n
        return lo, hi
    t = int(target.get("time", -1)) % n
    return t, t


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", action="append", required=True, help="LABEL=<case directory>; the run labelled by --control is drawn dashed")
    ap.add_argument("--targets", required=True)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True, help="the figure's file-name prefix: round, axis and run count")
    ap.add_argument("--stage-start", type=int, help="first calendar year of the tape's stage (transient or scenario)")
    ap.add_argument("--title", default=None, help="the finding, as a sentence")
    ap.add_argument("--only", default=None, help="comma-separated target names")
    ap.add_argument("--zoom", type=int, default=30, help="records either side of the scored one in the right panel")
    ap.add_argument("--control", default="baseline", help="the run drawn black dashed on top")
    ap.add_argument("--log", default="", help="comma-separated target names drawn on a log y axis")
    ap.add_argument("--obs-sd", type=Path, default=None,
                    help="CSV of each observation's standard deviation (a `target` column and --sd-column): the bar is then +/-1 SD")
    ap.add_argument("--sd-column", default="sd_gC")
    a = ap.parse_args()

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    plt.rcParams.update({"savefig.dpi": 135, "figure.constrained_layout.use": True, "font.size": 10,
                         "axes.titlesize": 11, "axes.labelsize": 10, "xtick.labelsize": 9,
                         "ytick.labelsize": 9, "legend.fontsize": 9})

    doc = yaml.safe_load(open(a.targets))
    targets = doc["targets"]
    tol = float(doc.get("cost_config", {}).get("tolerance", 0.2))
    if a.only:
        keep = [s.strip() for s in a.only.split(",")]
        targets = {k: targets[k] for k in keep}
    sd, n_obs, n_noun = {}, set(), "measurements"
    if a.obs_sd is not None:
        reader = csv.DictReader(open(a.obs_sd, newline=""))
        rows_sd = {r["target"]: r for r in reader}
        n_noun = "plots" if "plot_set" in (reader.fieldnames or []) else "measurements"   # what `n` counts, from the file
        missing = [k for k in targets if k not in rows_sd]
        if missing:
            sys.exit(f"--obs-sd {a.obs_sd} gives no row for {missing}")
        sd = {k: float(rows_sd[k][a.sd_column]) for k in targets}
        n_obs = {rows_sd[k]["n"] for k in targets if rows_sd[k].get("n")}
    runs = []
    for spec in a.run:
        label, _, path = spec.partition("=")
        runs.append((label, Path(path)))
    be = registry.get_model("dvmdostem")

    series, rows = {}, []
    for name, t in targets.items():
        for label, case in runs:
            ex = be.extract_history_variables(case, [t["variable"]], tape=t["tape"])
            s = np.asarray(be.select_group_series(ex[t["variable"]], t), dtype=float)
            v = reduce_target(be, ex, t)
            obs = float(t["observed"])
            series[(name, label)] = s
            rows.append({"run": label, "case_dir": str(case), "target": name, "tape": t["tape"],
                         "records": len(s), "simulated": round(v, 4), "observed": obs,
                         "ratio": round(v / obs, 4),
                         "abs_log_ratio": round(abs(math.log(max(v, 0.01 * obs) / obs)), 4),
                         "within_tolerance": abs(v / obs - 1.0) <= tol})

    a.outdir.mkdir(parents=True, exist_ok=True)
    csv_path = a.outdir / f"{a.prefix}_sim_vs_obs_scored_values.csv"
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    n_t = len(targets)
    fig, axes = plt.subplots(n_t, 2, figsize=(12, 2.4 * n_t + 0.6), squeeze=False,
                             gridspec_kw={"width_ratios": [2.2, 1]})
    for r, (name, t) in enumerate(targets.items()):
        obs, unc = float(t["observed"]), float(t.get("uncertainty", 0.0))
        units = t.get("units", "")
        for c in (0, 1):
            ax = axes[r][c]
            for k, (label, _case) in enumerate(runs):
                s = series[(name, label)]
                n = len(s)
                lo, hi = scored_index(t, n)
                monthly = t["tape"].startswith("monthly")
                x = (a.stage_start + np.arange(n) / (12.0 if monthly else 1.0)) if a.stage_start is not None else np.arange(n)
                if c == 1:
                    sl = slice(max(0, lo - a.zoom), min(n, hi + a.zoom + 1))
                    xs, ys = x[sl], s[sl]
                else:
                    xs, ys = x, s
                dashed = label == a.control
                ax.plot(xs, ys, ls="--" if dashed else "-", color="k" if dashed else RUN_COLOURS[k % len(RUN_COLOURS)],
                        lw=1.6 if c == 1 else 0.8, label=label, zorder=100 if dashed else 99)
            xo = 0.5 * (x[lo] + x[hi])
            for ax in (axes[r][c],):                  # this panel only: the other is drawn on its own pass
                # the tolerance as a box at the observation: a band across the whole axis reads as a target at every date
                x0, x1 = ax.get_xlim()
                bw = 0.03 * (x1 - x0)
                ax.add_patch(Rectangle((xo - bw / 2, obs * (1 - tol)), bw, 2 * tol * obs, facecolor="yellow",
                                       edgecolor="darkorange", alpha=0.4, lw=2, zorder=200))
                if name in sd:                         # +/-1 SD of the observation, the lower end floored at 0
                    ax.errorbar([xo], [obs], yerr=[[min(sd[name], obs)], [sd[name]]], fmt="none", ecolor="k", lw=3, zorder=201)
                elif unc:
                    ax.errorbar([xo], [obs], yerr=[[obs * unc]], fmt="none", ecolor="k", lw=3, zorder=201)
                ax.plot([xo], [obs], "kd", ms=9, zorder=202)
                ax.set_xlim(x0, x1)
            log_axis = name in a.log.split(",")
            axes[r][0].set_ylabel(f"{name}\n({units}{', log' if log_axis else ''})")
            if log_axis:
                # limits from the runs and the tolerance: the autoscale made before the switch reaches decades below both
                vals = np.concatenate([series[(name, label)] for label, _case in runs])
                vals = vals[np.isfinite(vals) & (vals > 0)]
                for ax in axes[r]:
                    ax.set_yscale("log")
                    ax.set_ylim(min(vals.min(), obs * (1 - tol)) / 1.5, max(vals.max(), obs * (1 + tol)) * 1.5)
        axes[r][0].set_title(f"{name}: {t['variable']} on {t['tape']}, whole tape", loc="left")
        axes[r][1].set_title("around the scored record", loc="left")
    xl = "calendar year" if a.stage_start is not None else "record index"
    axes[-1][0].set_xlabel(xl)
    axes[-1][1].set_xlabel(xl)
    handles, labels = axes[0][0].get_legend_handles_labels()
    if sd:
        from matplotlib.lines import Line2D
        from matplotlib.patches import Patch
        handles += [Patch(facecolor="yellow", edgecolor="darkorange", alpha=0.4), Line2D([], [], color="k", marker="d", ms=7, lw=3)]
        labels += [f"within {tol:.0%} of the observation",
                   "observation, +/-1 SD" + (f" of {sorted(n_obs)[0]} {n_noun}" if len(n_obs) == 1 else "")]
    fig.legend(handles, labels, loc="outside lower center", ncol=len(labels), frameon=False)   # off the data and the title
    fig.suptitle(a.title or f"{len(runs)} run(s) against {n_t} scored targets", fontsize=12)
    png = a.outdir / f"{a.prefix}_sim_vs_obs_timeseries.png"
    save_figure(fig, png, args=vars(a), inputs=[a.targets] + [str(c) for _, c in runs], data=[str(csv_path)])
    print(f"wrote {png} and {csv_path}")
    for row in rows:
        print(f"  {row['run']:>10} {row['target']:<24} sim {row['simulated']:>10} obs {row['observed']:>8} "
              f"ratio {row['ratio']:>7} |ln| {row['abs_log_ratio']}")


if __name__ == "__main__":
    main()
