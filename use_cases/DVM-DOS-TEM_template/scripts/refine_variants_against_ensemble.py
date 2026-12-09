#!/usr/bin/env python
"""Refinement figures for one experiment cycle of a DVM-DOS-TEM case: every scored target's series for each test variant, and every run the round has tested so far against the round's ensemble.

EACH SERIES IS CHECKED BY THE SCORER'S OWN REDUCTION. `tools.model_evaluate_case.reduce_target`, with a pass-through
selection since the series file already holds each target's group-selected series, reduces every series to the value
it is scored on (the target's `window` mean, or its single `time` record), and the script refuses when those differ
from the scored values. So a case scoring an equilibrium-window mean and one scoring a dated record on a transient
tape are both checked. The series figure dates the tape (`--stage-start-year`, records per year from the tape's time
step), draws the last `--last-years` years and marks each target's scored record; the swing and its period are
measured on the scored month, one value a year, so a monthly tape's seasonal cycle is not counted as swing. The
cumulative figure's upper x limit covers every tested run and the ensemble's most-in-band case.

Reads the cycle's variant series (scripts/extract_dvmdostem_trajectories.py), the cycle's scored values
(the testing phase's variants_y.csv), the scored values of the round's earlier cycles (their
variants_y.csv, one --earlier per cycle), and the round's Y matrix. Writes, into --out-dir:

  <label>_<n>variants_<t>targets_series_against_targets.png    one panel per scored target
  <label>_ensemble_<N>cases_and_<M>tested_cost_and_domination.png
  tested_against_ensemble.csv    every tested run: cost, targets in band, the ensemble case or the
                                 earlier tested run it reproduces (a control), and how many ensemble
                                 cases dominate it
  refinement_summary.json        the same, plus the swing of each variant's series and the period of
                                 the cycle in its most-swinging target, when one is found

Two questions the cumulative figure answers, the skill's way (phase6-refinement, Step 1c): does any
tested run have a lower cost than the ensemble's best, and does any occupy ground no ensemble case
reaches (dominated by none, with equality counted as domination so a control is never "new"). The
second is calibrated by how many ensemble cases no other ensemble case dominates: with many targets
that is most of them, and then "undominated" says little about a tested run.

A cycle that tested variants from more than one base passes each base's scored file (`--variants-y a.csv b.csv`,
variant labels unique across them) and each base's control (`--control V0,V6`); every control is drawn black, each
with its own dash, and the series title counts targets against the first. `--title` replaces the series figure's
computed title with a finding the caller states from the cycle's readings: the computed title counts a target as
swinging by range over mean of its scored month, so a steady rise reads as year-to-year variation. `--log-cost`
draws the cumulative figure's cost axis on a log scale, for a round whose tested costs span orders of magnitude.
`--design <json> [...] --colour-by <parameter>` colours each variant's series by its value of that parameter, read from
the cycle's design files, on the plotting skill's spectral ramp with a colour bar (up to nine distinct values take one
listed step each, in rank order, as the skill gives ordered classes); a variant that also moves another
parameter is drawn dotted and its label names the change. `--cycle-ramp` colours the cumulative figure's cycles in
order on the same ramp's steps. Without these options the figures keep their categorical colours.

Run (site config sourced, from the repository root):
  python <this file> --traj <npz> --variants-y <csv> [<csv> ...] --round-y <csv> --label R1_c01 \
      --cycle c01 --earlier c00=<cycle 0 variants_y.csv> --control V0[,V6] [--title "<the finding>"]

Author: Jing Tao with Claude Code
"""
import argparse
import csv
import json
import os
import sys
import textwrap
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap, ListedColormap, Normalize
import matplotlib.patheffects as pe
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent


def _repo():
    for p in [HERE, *HERE.parents]:
        if (p / "tools" / "dvmdostem_evaluate_case.py").is_file():
            return p
    sys.exit("cannot find the repository root above this script")


REPO = _repo()
sys.path.insert(0, str(REPO))
from tools.dvmdostem_evaluate_case import targets_from_yaml  # noqa: E402
from tools.figure_provenance import save_figure  # noqa: E402
from tools.model_evaluate_case import reduce_target  # noqa: E402

STEPS_PER_YEAR = {"monthly": 12, "yearly": 1}


class _PassThrough:
    """The series file holds each target's group-selected series, so selection is the identity."""
    def select_group_series(self, data, target):
        return data


def reduce_as_scorer(series, target):
    """One target's scored value from its series, by the scorer's own reduction."""
    return reduce_target(_PassThrough(), {target["variable"]: np.asarray(series)}, target)


def scored_index(target, n):
    """The record a target scores: its `time`, or the last record of its `window`."""
    if "window" in target:
        hi = target["window"][1]
        return n - 1 if hi == -1 else int(hi)
    return int(target.get("time", -1)) % n

plt.rcParams.update({
    "savefig.dpi": 200, "figure.constrained_layout.use": True,
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8, "legend.frameon": False,
})
BLACK, VERMILLION, BLUE, GREY = "#000000", "#D55E00", "#0072B2", "#BBBBBB"
PALETTE = ["#000000", "#E69F00", "#56B4E9", "#009E73", "#CC79A7", "#0072B2", "#D55E00", "#F0E442"]
# A cycle's style is (marker j mod 14, colour j mod 7 from the palette without black): every pair differs for 14
# cycles, enough for a round's experiment limit. Eight markers indexed like the palette gave the ninth cycle the
# first cycle's marker and colour.
CYCLE_MARKERS = ["s", "^", "o", "v", "P", "X", "h", "*", "D", "p", "<", ">", "d", "H"]
CYCLE_COLOURS = PALETTE[1:]
# The plotting skill's preferred spectral ramp, for a value or an order with no meaningful centre.
SPECTRAL9 = ["#4E6BAE", "#6EA9A7", "#9ED7A3", "#E0F1A1", "#F4E692", "#FCCB7C", "#F68A55", "#D64844", "#A60745"]
SPECTRAL = LinearSegmentedColormap.from_list("a2mc_spectral9", SPECTRAL9)


def spectral_steps(n):
    """n ordered colours spread across the nine steps (every second for five), as the skill gives them."""
    if n > len(SPECTRAL9):
        return [SPECTRAL(v) for v in np.linspace(0, 1, n)]
    return [SPECTRAL9[int(round(i))] for i in np.linspace(0, len(SPECTRAL9) - 1, n)] if n > 1 else [SPECTRAL9[0]]


def read_y(path, names):
    """{variant label: scored values in target order} from a testing phase's variants_y.csv."""
    out = {}
    for r in csv.DictReader(open(path, newline="")):
        if r.get("status", "COMPLETED") != "COMPLETED":
            continue
        out[f"V{int(r['case'])}"] = np.array([float(r[n]) for n in names])
    return out


def dominant_period(x, min_lag=2, threshold=0.2):
    """The lag of the first autocorrelation peak above `threshold` after the autocorrelation first
    falls below zero, on the series with its linear trend removed; None when there is none."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 4 * min_lag or np.std(x) == 0:
        return None
    t = np.arange(len(x))
    x = x - np.polyval(np.polyfit(t, x, 1), t)
    n = len(x)
    acf = np.correlate(x, x, mode="full")[n - 1:] / (np.arange(n, 0, -1) * np.var(x))
    below = np.where(acf[min_lag:] < 0)[0]
    if not len(below):
        return None
    for k in range(min_lag + below[0] + 1, n // 2):
        if acf[k] > threshold and acf[k] >= acf[k - 1] and acf[k] >= acf[k + 1]:
            return {"lag_years": int(k), "autocorrelation": round(float(acf[k]), 3)}
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--traj", required=True, type=Path, help="this cycle's series (extract_dvmdostem_trajectories.py)")
    ap.add_argument("--variants-y", required=True, type=Path, nargs="+",
                    help="this cycle's scored values: one file per base, variant labels unique across them")
    ap.add_argument("--round-y", required=True, type=Path, help="the round's Y matrix")
    ap.add_argument("--label", required=True, help="figure-name prefix, e.g. R1_c01")
    ap.add_argument("--cycle", required=True, help="this cycle's name in the cumulative figure, e.g. c01")
    ap.add_argument("--earlier", action="append", default=[], help="NAME=variants_y.csv of an earlier cycle (repeatable)")
    ap.add_argument("--control", default="V0", help="the control, or one per base comma-separated (V0,V6)")
    ap.add_argument("--title", default=None, help="the series figure's finding, as a sentence (default: the computed swing title)")
    ap.add_argument("--log-cost", action="store_true", help="the cumulative figure's cost axis on a log scale")
    ap.add_argument("--design", type=Path, nargs="+", default=[], help="the cycle's design files (base_case, variants)")
    ap.add_argument("--colour-by", default=None, help="colour the series by this parameter's value in the design files")
    ap.add_argument("--cycle-ramp", action="store_true", help="colour the cumulative figure's cycles in order on the spectral ramp")
    ap.add_argument("--targets-file", default=os.environ.get("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--tolerance", type=float, default=None,
                    help="default: the targets file's cost_config.tolerance")
    ap.add_argument("--window", type=int, default=10,
                    help="unused: each series is reduced by the scorer's own reduction of its target; kept so older commands parse")
    ap.add_argument("--dominance-tolerance", type=float, default=1e-9)
    ap.add_argument("--last-years", type=int, default=300,
                    help="years of each series drawn (a transient case passes the years around its scored record)")
    ap.add_argument("--stage-start-year", type=int, default=None,
                    help="calendar year of the tape's first record (a transient tape); without it the axis is the stage's year")
    ap.add_argument("--swing", type=float, default=0.30,
                    help="range over mean of the scored month's yearly values, within the years drawn, above which a target is counted as swinging")
    ap.add_argument("--out-dir", type=Path, default=HERE)
    a = ap.parse_args()

    if a.tolerance is None:
        import yaml
        cc = (yaml.safe_load(open(a.targets_file)) or {}).get("cost_config") or {}
        if "tolerance" not in cc:
            sys.exit(f"ERROR: {a.targets_file} gives no cost_config.tolerance; pass --tolerance")
        a.tolerance = float(cc["tolerance"])
    targets = targets_from_yaml(a.targets_file)
    names = [t["name"] for t in targets]
    obs = np.array([float(t["observed"]) for t in targets])
    z = np.load(a.traj, allow_pickle=True)
    if list(z["targets"]) != names:
        sys.exit("ERROR: the series file's targets are not the targets file's, in order")
    traj = z["traj"]
    labels = [f"V{int(c)}" for c in z["cases"]]
    controls = [c.strip() for c in a.control.split(",") if c.strip()]
    ics = [labels.index(c) for c in controls]
    ic = ics[0]
    vy = {}
    for path in a.variants_y:
        got = read_y(path, names)
        if set(got) & set(vy):
            sys.exit(f"ERROR: variant labels {sorted(set(got) & set(vy))} appear in more than one --variants-y file")
        vy.update(got)
    Y = np.array([vy[l] for l in labels])
    R = np.array([[reduce_as_scorer(traj[i, k], targets[k]) for k in range(len(names))] for i in range(len(labels))])
    worst = float(np.max(np.abs(R - Y) / np.maximum(np.abs(Y), 1e-30)))
    if worst > 1e-4:
        sys.exit(f"ERROR: the series reduced by the scorer's reduction differ from the scored values by up to {worst:.2e}")

    # ---- figure 1: one panel per scored target, this cycle's variants
    tapes = [str(t) for t in z["tapes"]]
    spy = STEPS_PER_YEAR[tapes[0].split("_")[0]]
    if any(STEPS_PER_YEAR[t.split("_")[0]] != spy for t in tapes):
        sys.exit("ERROR: the targets' tapes have different time steps; this figure draws one axis")
    nrec = traj.shape[2]
    last = min(nrec, a.last_years * spy)
    rec = np.arange(nrec)[-last:]
    x = (a.stage_start_year + rec / spy) if a.stage_start_year is not None else rec / spy
    # four panels a row (the legend takes the slot after the last target): one row of seven panels drew each
    # monthly series at a width no reader can follow
    ncol = min(4, len(names) + 1)
    nrow = int(np.ceil((len(names) + 1) / ncol))
    fig, axes = plt.subplots(nrow, ncol, figsize=(3.6 * ncol, 2.8 * nrow), squeeze=False)
    style = {l: dict(color=PALETTE[i % len(PALETTE)], ls="-", label=l) for i, l in enumerate(labels)}
    norm = None
    if a.colour_by:
        moves, bases = {}, {}
        for path in a.design:
            d = json.loads(Path(path).read_text())
            for v, changes in d["variants"].items():
                moves[v], bases[v] = changes, d.get("base_case", "")
        vals = {l: moves[l][a.colour_by] for l in labels if a.colour_by in moves.get(l, {})}
        if not vals:
            sys.exit(f"ERROR: no variant of the design files moves {a.colour_by}")
        levels = sorted(set(vals.values()))
        if len(levels) <= len(SPECTRAL9):              # ordered classes: one listed step each, by rank
            steps = spectral_steps(len(levels))
            colour_of = {v: steps[levels.index(v)] for v in levels}
            cmap_used, norm = ListedColormap(steps), BoundaryNorm(np.arange(len(levels) + 1) - 0.5, len(levels))
        else:                                          # a continuous value: the colormap
            norm = Normalize(levels[0], levels[-1])
            colour_of = {v: SPECTRAL(norm(v)) for v in levels}
            cmap_used = SPECTRAL
        for l, v in vals.items():
            other = {p: q for p, q in moves[l].items() if p != a.colour_by}
            style[l] = dict(color=colour_of[v], ls=":" if other else "-",
                            label=f"{l} ({bases[l]}): {v:g}" + "".join(f", {p} {q:g}" for p, q in other.items()))
    for k, n in enumerate(names):
        ax = axes[k // ncol][k % ncol]
        for i, l in enumerate(labels):
            if i not in ics:
                line, = ax.plot(x, traj[i, k, -last:], color=style[l]["color"], ls=style[l]["ls"],
                                lw=1.0 if a.colour_by else 0.8, label=style[l]["label"])
                if a.colour_by:                        # a dark edge keeps the ramp's pale middle steps visible
                    line.set_path_effects([pe.Stroke(linewidth=2.0, foreground="0.25"), pe.Normal()])
        for j, i in enumerate(ics):
            ax.plot(x, traj[i, k, -last:], color=BLACK, lw=1.0, ls=["--", "-.", (0, (5, 1, 1, 1, 1, 1))][j % 3],
                    label=f"{labels[i]} control")
        si = scored_index(targets[k], nrec)
        xs = (a.stage_start_year + si / spy) if a.stage_start_year is not None else si / spy
        ax.axvline(xs, color=VERMILLION, lw=0.8, ls=":")
        # the target as a box at its scored record, 3 % of the panel's span wide, with the observation a diamond on it,
        # as tools/plot_ensemble_cases.py draws it: a band or a line across the whole axis reads as a target at every date
        bw = 0.03 * (x[-1] - x[0])
        ax.add_patch(Rectangle((xs - bw / 2, obs[k] * (1 - a.tolerance)), bw, 2 * a.tolerance * obs[k], facecolor="yellow",
                               edgecolor="darkorange", alpha=0.4, lw=2, zorder=200))
        ax.plot([xs], [obs[k]], "kd", ms=7, zorder=202)
        ax.set_title(f"{n} ({z['units'][k]})", fontsize=8.4)
        ax.tick_params(labelsize=7)
    for k in range(len(names), nrow * ncol):
        axes[k // ncol][k % ncol].axis("off")
    h, lab = axes[0][0].get_legend_handles_labels()
    axes[-1][-1].legend(h, lab, loc="center", fontsize=7.6 if a.colour_by else 8,
                        title=f"yellow box: within {a.tolerance:.0%} of the target\ndiamond: the target\n"
                              + (f"vertical dotted: the scored record\ncolour: {a.colour_by}, low to high" if a.colour_by
                                 else "dotted: the scored record"))
    if a.colour_by:
        cb = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap_used), ax=axes[-1][-1], location="bottom", shrink=0.8, pad=0.02)
        if isinstance(norm, BoundaryNorm):
            cb.set_ticks(range(len(levels)))
            cb.set_ticklabels([f"{v:g}" for v in levels])
        cb.set_label(f"{a.colour_by} (its file's units)", fontsize=8)
    fig.supxlabel("calendar year" if a.stage_start_year is not None else "year of the stage")
    # each target's scored month, one value a year, over the years drawn
    swing = np.zeros((len(labels), len(names)))
    seg_k = {}
    for k in range(len(names)):
        si = scored_index(targets[k], nrec)
        idx = np.arange(si, nrec - last - 1, -spy)[::-1]
        seg_k[k] = traj[:, k, idx]
        s = seg_k[k]
        swing[:, k] = (np.nanmax(s, axis=1) - np.nanmin(s, axis=1)) / np.maximum(np.abs(np.nanmean(s, axis=1)), 1e-30)
    nsw = (swing > a.swing).sum(axis=1)
    more = [l for i, l in enumerate(labels) if nsw[i] > nsw[ic]]
    swings = {}
    for i, l in enumerate(labels):
        kk = int(np.argmax(swing[i]))
        swings[l] = {"targets_swinging": int(nsw[i]), "largest_swing": round(float(swing[i, kk]), 3),
                     "largest_swing_target": names[kk], "period_of_largest_swing": dominant_period(seg_k[kk][i])}
    title = (f"{a.label}: the {len(labels)} variants over the last {last // spy} years; "
             f"{', '.join(more) if more else 'no variant'} {'has' if len(more) <= 1 else 'have'} more targets than the control "
             f"whose scored-month value varies year to year by over {a.swing:.0%} of its mean ({int(nsw[ic])} in the control)")
    if a.title:
        title = a.title
    fig.suptitle("\n".join(textwrap.wrap(title, 150)), fontsize=10.5)
    f1 = a.out_dir / f"{a.label}_{len(labels)}variants_{len(names)}targets_series_against_targets.png"
    save_figure(fig, f1, args=a, inputs=[a.traj, a.targets_file] + list(a.variants_y))
    plt.close(fig)

    # ---- every tested run of the round against the round's ensemble
    rows = [r for r in csv.DictReader(open(a.round_y, newline="")) if r.get("status", "COMPLETED") == "COMPLETED"]
    E = np.array([[float(r[n]) for n in names] for r in rows])
    ecase = np.array([int(r["case"]) for r in rows])
    eerr = np.abs(E - obs) / obs
    ecost = np.sqrt((((E - obs) / obs) ** 2).mean(axis=1))
    emet = (eerr <= a.tolerance).sum(axis=1)
    tested = []
    for spec in a.earlier:
        cyc, path = spec.split("=", 1)
        tested += [(cyc, l, y) for l, y in read_y(path, names).items()]
    tested += [(a.cycle, l, Y[i]) for i, l in enumerate(labels)]
    cycles = list(dict.fromkeys(t[0] for t in tested))
    table = []
    for j, (cyc, l, y) in enumerate(tested):
        err = np.abs(y - obs) / obs
        same = np.where(np.all(np.abs(E - y) <= 1e-9 * np.maximum(np.abs(y), 1e-30), axis=1))[0]
        # a control whose base is an earlier cycle's run reproduces that run, not an ensemble case
        again = [f"{c} {v}" for c, v, y2 in tested[:j] if np.all(np.abs(y2 - y) <= 1e-9 * np.maximum(np.abs(y), 1e-30))]
        dom = np.where(np.all(eerr <= err + a.dominance_tolerance, axis=1))[0]
        cost = float(np.sqrt((((y - obs) / obs) ** 2).mean()))
        met = int((err <= a.tolerance).sum())
        table.append({"cycle": cyc, "variant": l, "cost": round(cost, 4), "targets_within_tolerance": met,
                      "reproduces_ensemble_case": int(ecase[same[0]]) if len(same) else "",
                      "reproduces_tested_run": again[0] if again and not len(same) else "",
                      "ensemble_cases_that_dominate_it": int(len(dom)),
                      "ensemble_cases_with_lower_cost": int((ecost < cost - 1e-12).sum()),
                      "ensemble_cases_with_more_targets": int((emet > met).sum())})
    with open(a.out_dir / "tested_against_ensemble.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)

    # a run is new only if it reproduces neither an ensemble case nor an earlier tested run
    new = [t for t in table if t["reproduces_ensemble_case"] == "" and t["reproduces_tested_run"] == ""]
    beats = [t for t in new if t["cost"] < float(ecost.min()) - 1e-12]
    undominated = [t for t in new if t["ensemble_cases_that_dominate_it"] == 0]
    # how informative "dominated by no ensemble case" is: with many targets most cases are undominated
    e_und = 0
    for i in range(len(E)):
        le = np.all(eerr <= eerr[i] + a.dominance_tolerance, axis=1)
        le[i] = False
        e_und += int(not le.any())
    best = min(new, key=lambda t: (-t["targets_within_tolerance"], t["cost"])) if new else None
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    ax.scatter(ecost, emet, s=7, color=GREY, alpha=0.6, lw=0, label=f"round ensemble ({len(rows)} cases)")
    ramp = spectral_steps(len(cycles)) if a.cycle_ramp else None
    for j, cyc in enumerate(cycles):
        tt = [t for t in table if t["cycle"] == cyc]
        mk, col = CYCLE_MARKERS[j % len(CYCLE_MARKERS)], (ramp[j] if ramp else CYCLE_COLOURS[j % len(CYCLE_COLOURS)])
        for t in tt:
            ctrl = t["reproduces_ensemble_case"] != "" or t["reproduces_tested_run"] != ""
            if ctrl and ramp:                          # a pale step's hollow outline needs a dark edge beneath it
                ax.scatter(t["cost"], t["targets_within_tolerance"], s=48, marker=mk, facecolor="none",
                           edgecolor="0.2", lw=2.4, zorder=5)
            ax.scatter(t["cost"], t["targets_within_tolerance"], s=48, marker=mk,
                       facecolor="none" if ctrl else col, edgecolor=col if ctrl else "k", lw=1.3 if (ctrl and ramp) else 0.9, zorder=5)
        ax.scatter([], [], s=48, marker=mk, color=col, edgecolor="k", lw=0.5,
                   label=f"cycle {cyc}: {len(tt)} runs (hollow: a control)")
    if best:
        # to the right of the point and half a row down, in the gap between its row and the next: at its own height
        # the arrow crossed the next run of the same row (here c01 V8 beside c00 V3), and the next row down holds runs
        ax.annotate(f"{best['cycle']} {best['variant']}", xy=(best["cost"], best["targets_within_tolerance"]),
                    xytext=(40, -24), textcoords="offset points", fontsize=7.6, va="center",
                    arrowprops=dict(arrowstyle="->", lw=0.7))
    # the lower limit covers the tested runs as well as the ensemble: once a tested run's cost falls more than the
    # margin below the ensemble's lowest, a limit set from the ensemble alone clips the round's best run off the axes
    lo = min(float(ecost.min()), min(t["cost"] for t in table))
    # the upper limit covers every tested run and the ensemble's most-in-band case, which the title names: the
    # template's cap at 2.0 clipped both off the axes in a case whose moss overshoot makes costs above 2 common
    hi = max(min(2.0, float(np.nanmax(ecost)) * 1.02), max(t["cost"] for t in table), float(ecost[int(np.argmax(emet))]))
    if a.log_cost:
        ax.set_xscale("log")
        ax.set_xlim(lo / 1.25, hi * 1.25)
    else:
        ax.set_xlim(max(0.0, lo - 0.05), hi * 1.03)
    ax.set_xlabel("cost (RMS relative error over the scored targets, unitless" + (", log axis)" if a.log_cost else ")"))
    ax.set_ylabel(f"targets within {a.tolerance:.0%} (of {len(names)})")
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5), fontsize=7.6)
    # wrapped and left-aligned: centred over the plot (narrower than the figure, the legend sits right of
    # it), a long line runs off the figure's left edge
    title = (f"{len(beats)} of the {len(new)} tested runs that are not controls beat the ensemble's lowest cost ({ecost.min():.4f}, case {int(ecase[int(np.argmin(ecost))])}); "
             f"{len(undominated)} {'is' if len(undominated) == 1 else 'are'} dominated by no ensemble case, as {e_und} of the {len(E)} ensemble cases are by no other",
             f"(best tested by targets in band, then cost: {best['cycle']} {best['variant']}, {best['targets_within_tolerance']} in band, cost {best['cost']:.4f}; "
             f"the ensemble's most in band: {int(emet.max())})") if best else ("no tested run besides controls",)
    ax.set_title("\n".join(line for part in title for line in textwrap.wrap(part, 112)), fontsize=8.6, loc="left")
    f2 = a.out_dir / f"{a.label}_ensemble_{len(rows)}cases_and_{len(table)}tested_cost_and_domination.png"
    save_figure(fig, f2, args=a, inputs=[a.round_y, *a.variants_y, a.targets_file] + [Path(s.split("=", 1)[1]) for s in a.earlier],
                data=[a.out_dir / "tested_against_ensemble.csv"])
    plt.close(fig)

    summary = {"series_against_scores_largest_relative_difference": worst, "ensemble_cases": len(rows),
               "ensemble_best_cost": {"case": int(ecase[int(np.argmin(ecost))]), "cost": round(float(ecost.min()), 4)},
               "ensemble_most_targets": {"case": int(ecase[int(np.argmax(emet))]), "targets": int(emet.max())},
               "tested": table, "tested_runs_that_beat_the_ensemble_cost": [f"{t['cycle']} {t['variant']}" for t in beats],
               "tested_runs_dominated_by_no_ensemble_case": [f"{t['cycle']} {t['variant']}" for t in undominated],
               "ensemble_cases_dominated_by_no_other_ensemble_case": e_und,
               "best_tested_by_targets_then_cost": best,
               "swing_within_the_years_drawn": swings}
    (a.out_dir / "refinement_summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "tested"}, indent=1))


if __name__ == "__main__":
    main()
