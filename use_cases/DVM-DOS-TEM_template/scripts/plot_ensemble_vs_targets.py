#!/usr/bin/env python3
"""A DVM-DOS-TEM round's whole ensemble against its scored targets: every case's series over the tape and around the scored record, and the spread of the scored values against each observation.


WHAT IT IS FOR. A round's verification figure (Phase 0) and its screening figure (Phase 2): did the
round run sensibly, and where does its ensemble sit against each target? The whole-ensemble companion
of `plot_sim_vs_obs_timeseries.py`, which draws a few runs one line each. With
`--cases FILE` (one case number per line, `#` lines skipped): the cloud and the lowest-cost and
most-in-band cases are drawn from those cases alone, with the baseline always drawn, so a screening's
leaders are the same figure over a smaller case set (phase2-screening Step 1b); with few cases the
cloud's lines are drawn heavier, since the whole-ensemble alpha leaves 20 lines invisible.

THE SERIES are the trajectory file of `scripts/extract_dvmdostem_trajectories.py` (the backend's own
selection, checked against the scorer on its first cases), so each case's scored value here is the
series at the target's scored record. The cost is the targets file's `cost_config`: the root mean
square of ln(simulated / observed) over the targets (log_ratio, rmsre).

ONE ROW PER TARGET, THREE PANELS (the A2MC ensemble-figure template, `plotting` skill):
  a   the series over the whole tape: every case a light purple line, the baseline black dashed, the
      lowest-cost case red and the case with the most targets inside the tolerance blue (only when it
      is a different case);
  b   the scored record with --zoom records either side;
  c   the scored values of all cases (a histogram, log axis), the observation and its tolerance band.
With --obs-sd <csv> (one row per target, its observation's standard deviation in --sd-column, the number of measurements in an `n`
column, which the legend calls plots when the file has a `plot_set` column) the black bar beside
each observation in a and b is plus and minus one SD, its lower end floored at 0, as the template gives it; without
it the bar is the target's `uncertainty` times the observation.

OUTPUTS, in --outdir: `<prefix>_ensemble_vs_targets.png` (saved with its provenance stamp),
`<prefix>_ensemble_scored_values.csv` (one row per case: each target's scored value, the cost, the
targets in band) and `<prefix>_ensemble_bracket_summary.txt` (per target: the range, the share of
cases in band, whether the ensemble brackets the observation).

Usage (the case's site config sourced, from the repository root):
    python <this file> --traj <trajectories.npz> --targets "$A2MC_VALIDATION_TARGETS" \\
        --outdir <phase_results/{stem}/> --prefix <round>_<axis>_<N>cases --stage-start <first year> \\
        [--baseline-case 0] [--title "the finding, as a sentence"] [--zoom 30] [--cases <file of case numbers>] \\
        [--obs-sd <observations csv> [--sd-column sd_gC]]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import yaml

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models").is_dir() and (p / "tools").is_dir())
sys.path.insert(0, str(REPO))

from tools.figure_provenance import save_figure  # noqa: E402

CLOUD = (0.7, 0.6, 1.0)


def scored_index(target: dict, n: int):
    """The record index (or [lo, hi] window) the target scores, as non-negative indices."""
    if "window" in target:
        lo, hi = target["window"]
        return lo % n, (n - 1 if hi == -1 else hi % n)
    t = int(target.get("time", -1)) % n
    return t, t


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--traj", required=True, type=Path)
    ap.add_argument("--targets", required=True)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True, help="round, axis and case count")
    ap.add_argument("--stage-start", type=int, help="first calendar year of the tape's stage")
    ap.add_argument("--baseline-case", type=int, default=0)
    ap.add_argument("--title", default=None, help="the finding, as a sentence")
    ap.add_argument("--zoom", type=int, default=30)
    ap.add_argument("--obs-sd", type=Path, default=None,
                    help="CSV of each observation's standard deviation (a `target` column and --sd-column): the bar is then +/-1 SD")
    ap.add_argument("--sd-column", default="sd_gC")
    ap.add_argument("--cases", type=Path, default=None, help="draw only these cases (one number per line) and the baseline")
    a = ap.parse_args()

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.patches import Rectangle
    from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter
    plt.rcParams.update({"savefig.dpi": 135, "figure.constrained_layout.use": True, "font.size": 10,
                         "axes.titlesize": 11, "axes.labelsize": 10, "xtick.labelsize": 9,
                         "ytick.labelsize": 9, "legend.fontsize": 9})

    d = np.load(a.traj)
    traj, cases, names = d["traj"].astype(float), d["cases"], [str(x) for x in d["targets"]]
    if a.cases is not None:
        want = {int(l.split()[0]) for l in a.cases.read_text().splitlines() if l.strip() and not l.startswith("#")}
        keep = np.isin(cases, sorted(want | {a.baseline_case}))
        missing = sorted(want - set(int(c) for c in cases[keep]))
        if missing:
            sys.exit(f"--cases names {len(missing)} case(s) the trajectory file does not hold: {missing[:5]}")
        traj, cases = traj[keep], cases[keep]
    doc = yaml.safe_load(open(a.targets))
    tg = doc["targets"]
    cc = doc.get("cost_config", {})
    tol = float(cc.get("tolerance", 0.2))
    if (cc.get("error_method"), cc.get("aggregation_method")) != ("log_ratio", "rmsre"):
        sys.exit(f"this script computes log_ratio / rmsre only; the targets file asks {cc}")
    n_case, n_t, n_rec = traj.shape

    obs = np.array([float(tg[k]["observed"]) for k in names])
    sd, n_obs, n_noun = None, set(), "measurements"
    if a.obs_sd is not None:
        reader = csv.DictReader(open(a.obs_sd, newline=""))
        rows = {r["target"]: r for r in reader}
        n_noun = "plots" if "plot_set" in (reader.fieldnames or []) else "measurements"   # what `n` counts, from the file
        missing = [k for k in names if k not in rows]
        if missing:
            sys.exit(f"--obs-sd {a.obs_sd} gives no row for {missing}")
        sd = np.array([float(rows[k][a.sd_column]) for k in names])
        n_obs = {rows[k]["n"] for k in names if rows[k].get("n")}
    idx = [scored_index(tg[k], n_rec) for k in names]
    scored = np.stack([traj[:, j, lo:hi + 1].mean(axis=1) for j, (lo, hi) in enumerate(idx)], axis=1)
    lr = np.log(np.maximum(scored, 0.01 * obs) / obs)
    cost = np.sqrt(np.mean(lr ** 2, axis=1))
    inband = (np.abs(scored / obs - 1.0) <= tol).sum(axis=1)
    i_base = int(np.where(cases == a.baseline_case)[0][0])
    i_best = int(np.argmin(cost))
    most = np.flatnonzero(inband == inband.max())
    i_most = int(most[np.argmin(cost[most])])

    a.outdir.mkdir(parents=True, exist_ok=True)
    csv_path = a.outdir / f"{a.prefix}_ensemble_scored_values.csv"
    with open(csv_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case"] + names + ["cost_rmsre_log_ratio", "targets_in_band"])
        for i in range(n_case):
            w.writerow([int(cases[i])] + [f"{v:.4f}" for v in scored[i]] + [f"{cost[i]:.4f}", int(inband[i])])

    summ = a.outdir / f"{a.prefix}_ensemble_bracket_summary.txt"
    with open(summ, "w") as fh:
        fh.write(f"# {n_case} cases of {a.traj.name}; scored record of each target; tolerance {tol:g} (relative); cost = rms of ln(sim/obs)\n")
        fh.write(f"# baseline case {int(cases[i_base])}: cost {cost[i_base]:.4f}, {int(inband[i_base])} of {n_t} in band\n")
        fh.write(f"# lowest-cost case {int(cases[i_best])}: cost {cost[i_best]:.4f}, {int(inband[i_best])} of {n_t} in band\n")
        fh.write(f"# most targets in band: {int(inband.max())} of {n_t}, reached by {len(most)} case(s); of these the lowest cost is case {int(cases[i_most])} ({cost[i_most]:.4f})\n")
        fh.write(f"# cases by targets in band: " + ", ".join(f"{k}: {int((inband == k).sum())}" for k in range(n_t + 1)) + "\n")
        fh.write("target observed min p5 median p95 max share_in_band brackets\n")
        for j, k in enumerate(names):
            v = scored[:, j]
            p = np.percentile(v, [5, 50, 95])
            br = "yes" if v.min() <= obs[j] <= v.max() else ("above" if v.min() > obs[j] else "below")
            fh.write(f"{k} {obs[j]:g} {v.min():.3f} {p[0]:.3f} {p[1]:.3f} {p[2]:.3f} {v.max():.3f} "
                     f"{(np.abs(v / obs[j] - 1) <= tol).mean():.4f} {br}\n")

    # records per year from the targets' tapes, so a yearly tape is dated as well as a monthly one
    steps = {12 if str(tg[k]["tape"]).startswith("monthly") else 1 for k in names}
    if len(steps) > 1:
        sys.exit("the targets' tapes have different time steps; this figure draws one time axis")
    x = (a.stage_start + np.arange(n_rec) / float(steps.pop())) if a.stage_start is not None else np.arange(n_rec)
    fig, axes = plt.subplots(n_t, 3, figsize=(15, 2.5 * n_t + 0.8), squeeze=False,
                             gridspec_kw={"width_ratios": [2.2, 1, 1]})
    for r, k in enumerate(names):
        t = tg[k]
        lo, hi = idx[r]
        xo = 0.5 * (x[lo] + x[hi])
        for c, sl in ((0, slice(0, n_rec)), (1, slice(max(0, lo - a.zoom), min(n_rec, hi + a.zoom + 1)))):
            ax = axes[r][c]
            xs = x[sl]
            segs = [np.column_stack([xs, traj[i, r, sl]]) for i in range(n_case)]
            few = n_case <= 200
            ax.add_collection(LineCollection(segs, colors=[CLOUD], linewidths=0.7 if few else 0.3,
                                             alpha=0.6 if few else 0.05, zorder=50))
            ax.plot(xs, traj[i_best, r, sl], color="red", lw=1.6 if c else 0.8, zorder=100,
                    label=f"lowest cost, case {int(cases[i_best])}")
            if i_most != i_best:
                ax.plot(xs, traj[i_most, r, sl], color="blue", lw=1.6 if c else 0.8, zorder=99,
                        label=f"most targets in band, case {int(cases[i_most])}")
            ax.plot(xs, traj[i_base, r, sl], "k--", lw=1.4 if c else 0.8, zorder=101,
                    label=f"baseline, case {int(cases[i_base])}")
            # the tolerance as a box at the observation, 3 % of the panel's span wide, as tools/plot_ensemble_cases.py
            # draws it: a band across the whole tape reads as though the target held at every date
            bw = 0.03 * (xs[-1] - xs[0])
            ax.add_patch(Rectangle((xo - bw / 2, obs[r] * (1 - tol)), bw, 2 * tol * obs[r], facecolor="yellow",
                                   edgecolor="darkorange", alpha=0.4, lw=2, zorder=200))
            unc = float(t.get("uncertainty", 0.0))
            if sd is not None:                         # +/-1 SD of the observation, the lower end floored at 0
                ax.errorbar([xo], [obs[r]], yerr=[[min(sd[r], obs[r])], [sd[r]]], fmt="none", ecolor="k", lw=3, zorder=201)
            elif unc:
                ax.errorbar([xo], [obs[r]], yerr=[[obs[r] * unc]], fmt="none", ecolor="k", lw=3, zorder=201)
            ax.plot([xo], [obs[r]], "kd", ms=9, zorder=202)
            ax.set_xlim(xs[0], xs[-1])
            top = obs[r] * (1 + tol) if sd is None else max(obs[r] * (1 + tol), obs[r] + sd[r])
            ax.set_ylim(0, max(np.percentile(traj[:, r, sl], 99.5), top) * 1.05)
        ax = axes[r][2]
        v = scored[:, r]
        bins = np.logspace(np.log10(max(v.min(), 1e-3) * 0.9), np.log10(max(v.max(), obs[r] * (1 + tol)) * 1.1), 40)
        ax.hist(v, bins=bins, color=CLOUD, edgecolor="0.4", lw=0.4, zorder=50)
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda val, _pos: f"{val:g}"))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.axvspan(obs[r] * (1 - tol), obs[r] * (1 + tol), color="yellow", ec="darkorange", alpha=0.4, zorder=200)
        ax.axvline(obs[r], color="k", lw=1.6, zorder=201)
        ax.axvline(v[i_base], color="k", ls="--", lw=1.2, zorder=202)
        ax.set_title("scored values of all cases", loc="left")
        ax.set_xlabel(f"scored value, {t.get('units', '')} (log axis)")
        ax.set_ylabel("cases")
        axes[r][0].set_ylabel(f"{k}\n({t.get('units', '')})")
        axes[r][0].set_title(f"{k}: {t['variable']} on {t['tape']}, whole tape", loc="left")
        axes[r][1].set_title("around the scored record", loc="left")
    xl = "calendar year" if a.stage_start is not None else "record index"
    axes[-1][0].set_xlabel(xl)
    axes[-1][1].set_xlabel(xl)
    handles, labels = axes[0][0].get_legend_handles_labels()
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=CLOUD, lw=2)] + handles
    labels = [f"the cases drawn, {n_case}" if a.cases is not None else f"the ensemble, {n_case} cases"] + labels
    if sd is not None:
        from matplotlib.patches import Patch
        handles += [Patch(facecolor="yellow", edgecolor="darkorange", alpha=0.4),
                    Line2D([], [], color="k", marker="d", ms=7, lw=3)]
        labels += [f"within {tol:.0%} of the observation",
                   "observation, +/-1 SD" + (f" of {sorted(n_obs)[0]} {n_noun}" if len(n_obs) == 1 else "")]
    fig.legend(handles, labels, loc="outside lower center", ncol=len(labels), frameon=False)
    fig.suptitle(a.title or f"{n_case} cases against {n_t} scored targets", fontsize=12)
    png = a.outdir / f"{a.prefix}_ensemble_vs_targets.png"
    save_figure(fig, png, args=vars(a), inputs=[a.targets, str(a.traj)], data=[str(csv_path), str(summ)])
    print(f"wrote {png}, {csv_path}, {summ}")
    print(open(summ).read())


if __name__ == "__main__":
    main()
