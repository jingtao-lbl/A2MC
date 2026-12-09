#!/usr/bin/env python3
"""every scored target, simulated against observed over the whole run, one panel each, the control on top, and each arm's score against its tolerance band.

The PFLOTRAN Phase-6 figure (`pflotran-run-workflow` Step 7, `phase6-refinement` Step 1b), generalized
from a PFLOTRAN case's Phase-6 figures: the targets come from `validation/targets.yaml`, and the arms,
the measured series and the shaded held-out periods are arguments. What it draws:

  ONE PANEL PER SCORED TARGET, every target in targets.yaml, not only the one an experiment aimed at.
      A change that fixes its own target while pushing two others out of band has failed, and only
      an all-target figure shows that.
  THE OBSERVATIONS AS MEASURED, at their own times (measured clock + the target's experiment start),
      with blank cells left as gaps. A target given no measured series is drawn as its `observed`
      window mean across its window, labelled as a mean, and the script says so: a mean is a summary
      of the data, not the data.
  THE CONTROL ON TOP: the first --arm, black and dashed, drawn last.
  THE WHOLE TRAJECTORY, with the target's own scored window shaded and any --shade period (held-out
      data, a spin-up) shaded grey and labelled, except on a panel whose own window scores that
      period. The y range is what --xlim shows.
  A SUMMARY PANEL: each arm's score for every target against that target's tolerance band
      (`uncertainty`, else `cost_config.tolerance`); the legend gives each arm's marker and how many
      targets it has in band. Each panel's score line lists the arms in --arm order, the legend's.
  A LEGEND THAT NAMES ONLY WHAT IS DRAWN: "observed, as measured" appears only beside a measured
      series, and a window mean is labelled as one.

THE CURVES AND THE SCORES CANNOT DISAGREE. Each curve is the target's own reduce before its time mean,
the same formula as `models/pflotran/backend.py`:
    outflow_concentration   C(t) = variable / (denominator / rho * 1000)        [mol/L], 0 outflow skipped
    outflow_flux            q(t) = -variable / rho / area * 1000                     [mm/h]
and each score is `PFLOTRANBackend.reduce_derived` itself on the same extracted columns. SELF-CHECK
before drawing: for every arm and every concentration target, the drawn curve's mean over the target's
window must reproduce the reduce's value (relative 1e-9), or the script refuses. A target with any
other reduce is refused: the backend scores a windowed PFLOTRAN target only through these two.

A case that cannot be scored for one target (a tape that ends inside the window, a missing column) is
drawn without a score for it and named in the output; it is never silently dropped.

Writes the figure through `tools/figure_provenance.save_figure` (the PNG carries its script, commit
and arguments, and a caption draft is written beside it until you write the real one) and
<figure>.csv: one row per arm and target, with the simulated value, the observed value, the score and
whether it is inside the band.

THIS IS A TEMPLATE. Copy it into the Phase-6 folder `memory/phase_results/{stem}/`, add a `Template:`
line naming this file to the copy's docstring, and run the copy; it refuses to run from `scripts/`.

Usage (from the repo root, the case's site config sourced):
    python <stem>/plot_sim_vs_obs_all_targets.py \\
        --arm "<run dir of the control>|control (base case 12)" \\
        --arm "<run dir of an arm>|arm 1: RATE_CONSTANT_Glass_FB +0.15" \\
        --obs "outflow_Si|<measured file>|Time (h)|Si|h" \\
        --shade "1191|1238|held out" \\
        --title "<the finding, as a sentence>" --out <stem>/<round>_alltargets_<N>cases_<purpose>.png
  --targets defaults to $A2MC_VALIDATION_TARGETS. A run dir is any directory holding the arm's
  *-mas.dat. --obs TIME units: h or d of the MEASURED clock; the target's `experiment_start_h` (else
  the backend's default) is added once. A flux target's measured series is its `observed_series_file`.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                     # no display on an HPC login node; never plt.show()
import matplotlib.pyplot as plt
import numpy as np
import yaml

HERE = Path(__file__).resolve().parent
REPO = next(p for p in HERE.parents if (p / "tools").is_dir() and (p / "models").is_dir())
sys.path.insert(0, str(REPO))
from models.pflotran.backend import (PFLOTRAN_EXPERIMENT_START_H, PFLOTRAN_PLAN_AREA_M2,  # noqa: E402
                                     PFLOTRAN_TIME_COLUMN, PFLOTRAN_WATER_DENSITY, PFLOTRANBackend)

# The A2MC report-figure house style (`plotting` skill): Okabe-Ito, no top or right spines, no grid,
# frameless legend, bold panel letters, units on every axis, the finding as the title.
plt.rcParams.update({
    "savefig.dpi": 200, "figure.constrained_layout.use": True,
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
    "legend.frameon": False,
})
BLACK, GREY, SCORED = "#000000", "#BBBBBB", "#F0E442"
ARM_COLOURS = ["#D55E00", "#0072B2", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]
ARM_MARKERS = ["o", "s", "^", "v", "D", "P"]
REDUCES = ("outflow_concentration", "outflow_flux")
DENSE_ABOVE = 200           # a measured series longer than this is drawn with small markers


# ------------------------------------------------------------------------------ the curves

def concentration_curve(extracted: dict, target: dict) -> np.ndarray:
    """The outflow_concentration reduce before its time mean: NaN where the outflow is exactly 0."""
    rho = float(target.get("water_density", PFLOTRAN_WATER_DENSITY))
    x = np.asarray(extracted[target["variable"]], float)
    w = np.asarray(extracted[target["denominator"]], float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(w != 0, x / (w / rho * 1000.0), np.nan)


def flux_curve(extracted: dict, target: dict) -> np.ndarray:
    """The outflow_flux reduce's simulated series: outflow depth rate [mm/h], positive out of the domain."""
    rho = float(target.get("water_density", PFLOTRAN_WATER_DENSITY))
    area = float(target.get("plan_area_m2", PFLOTRAN_PLAN_AREA_M2))
    return -np.asarray(extracted[target["variable"]], float) / rho / area * 1000.0


def curve(extracted: dict, target: dict) -> np.ndarray:
    return concentration_curve(extracted, target) if target["reduce"] == "outflow_concentration" \
        else flux_curve(extracted, target)


def self_check(extracted: dict, target: dict, scored: float, name: str) -> None:
    """Refuse when the drawn concentration curve's window mean is not the reduce's value."""
    if target["reduce"] != "outflow_concentration":
        return
    t = np.asarray(extracted[PFLOTRAN_TIME_COLUMN], float)
    lo, hi = target["window"]
    c = concentration_curve(extracted, target)
    sel = (t >= lo) & (t <= hi) & np.isfinite(c)
    drawn = float(np.mean(c[sel]))
    if not math.isclose(drawn, scored, rel_tol=1e-9, abs_tol=0.0):
        raise SystemExit(f"SELF-CHECK FAILED for {name}: the drawn curve's window mean {drawn!r} is not "
                         f"the reduce's {scored!r}; the figure would show something other than the score")


# ------------------------------------------------------------------------------ the inputs

def parse_arm(spec: str) -> tuple:
    path, _, label = spec.partition("|")
    return Path(path), label or Path(path).name


def read_measured(path: Path, time_col: str, value_col: str) -> tuple:
    """(times, values) of a delimited file with a header row; a blank cell is a gap, not a zero."""
    lines = path.read_text(errors="replace").splitlines()
    sep = "\t" if "\t" in lines[0] else ("," if "," in lines[0] else None)
    head = [h.strip() for h in lines[0].split(sep)]
    jt, jv = head.index(time_col), head.index(value_col)
    ts, vs = [], []
    for line in lines[1:]:
        cells = [c.strip() for c in line.split(sep)]
        if max(jt, jv) >= len(cells) or not cells[jt] or not cells[jv]:
            continue
        try:
            tv = float(cells[jt]), float(cells[jv])   # both parsed before either is kept
        except ValueError:
            continue                                  # "n.d." and the like are gaps
        ts.append(tv[0]); vs.append(tv[1])
    return np.asarray(ts), np.asarray(vs)


def measured_series(target: dict, obs_spec: str | None) -> tuple | None:
    """Model-clock (hours, values) of a target's measured series, or None when it has none."""
    start = float(target.get("experiment_start_h", PFLOTRAN_EXPERIMENT_START_H))
    if target["reduce"] == "outflow_flux" and target.get("observed_series_file"):
        p = Path(target["observed_series_file"])
        data = np.loadtxt(p if p.is_absolute() else REPO / p)
        return data[:, 0] * 24.0 + start, data[:, 1]
    if not obs_spec:
        return None
    path, time_col, value_col, unit = obs_spec.split("|")
    t, v = read_measured(Path(path), time_col, value_col)
    return t * (24.0 if unit == "d" else 1.0) + start, v


def band(target: dict, cost: dict) -> float:
    return float(target.get("uncertainty", cost.get("tolerance", 0.25)))


# ------------------------------------------------------------------------------ the figure

def main(argv=None) -> int:
    if HERE.name == "scripts":
        raise SystemExit("THIS IS A TEMPLATE: copy it into memory/phase_results/{stem}/, add a "
                         "`Template:` line naming this file, and run the copy (the scripts/ README)")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--targets", type=Path, default=os.environ.get("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--arm", action="append", required=True,
                    help="'<run dir>|<label>'; the FIRST is the control, drawn black and dashed on top")
    ap.add_argument("--obs", action="append", default=[],
                    help="'<target>|<file>|<time column>|<value column>|<h or d>' (the measured clock)")
    ap.add_argument("--shade", action="append", default=[], help="'<lo h>|<hi h>|<label>' (model hours)")
    ap.add_argument("--title", required=True, help="the FINDING, as a sentence")
    ap.add_argument("--out", type=Path, required=True, help="the PNG to write")
    ap.add_argument("--xlim", help="'<lo>,<hi>' model hours (default: the tapes' span)")
    a = ap.parse_args(argv)
    if not a.targets:
        raise SystemExit("--targets not given and $A2MC_VALIDATION_TARGETS unset: source the site config")

    doc = yaml.safe_load(Path(a.targets).read_text())
    targets = {k: dict(v, name=k) for k, v in (doc.get("targets") or {}).items()}
    cost = doc.get("cost_config") or {}
    bad = [k for k, t in targets.items() if t.get("reduce") not in REDUCES]
    if bad:
        raise SystemExit(f"targets with a reduce this figure cannot draw ({', '.join(REDUCES)} only): {bad}")
    obs_by_target = {}
    for spec in a.obs:
        tname = spec.split("|", 1)[0]
        if tname not in targets:
            raise SystemExit(f"--obs names {tname!r}, which is not a target in {a.targets}")
        obs_by_target[tname] = spec.split("|", 1)[1]

    backend = PFLOTRANBackend()
    columns = sorted({c for t in targets.values() for c in (t["variable"], t.get("denominator")) if c})
    arms = [parse_arm(s) for s in a.arm]
    data, rows, unscored = {}, [], []
    for run_dir, label in arms:
        data[label] = backend.extract_history_variables(run_dir, columns)
        for name, t in targets.items():
            try:
                scored = backend.reduce_derived(data[label], t, t["reduce"])
            except (ValueError, KeyError, FileNotFoundError) as e:
                unscored.append(f"{label} / {name}: {e}")
                rows.append(dict(arm=label, target=name, reduce=t["reduce"], simulated="", observed=t.get("observed"),
                                 score="", band=band(t, cost), in_band=""))
                continue
            self_check(data[label], t, scored, f"{label} / {name}")
            obs = t.get("observed")
            score = scored / obs if obs else float("nan")
            rows.append(dict(arm=label, target=name, reduce=t["reduce"], simulated=scored, observed=obs,
                             score=score, band=band(t, cost), in_band=abs(score - 1.0) <= band(t, cost)))

    names = list(targets)
    ncol = 3
    nrow = math.ceil((len(names) + 1) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(11.0, 2.9 * nrow), squeeze=False)
    axes = axes.ravel()
    tmin = min(float(np.min(d[PFLOTRAN_TIME_COLUMN])) for d in data.values())
    tmax = max(float(np.max(d[PFLOTRAN_TIME_COLUMN])) for d in data.values())
    xlim = tuple(float(x) for x in a.xlim.split(",")) if a.xlim else (tmin, tmax)
    order = list(range(1, len(arms))) + [0]            # the control is drawn LAST, on top
    drew = set()                                       # which kinds of observation the legend may name
    for i, name in enumerate(names):
        ax, t = axes[i], targets[name]
        wide = (min(t["window"][1], xlim[1]) - max(t["window"][0], xlim[0])) > 0.5 * (xlim[1] - xlim[0])
        ax.axvspan(*t["window"], color=SCORED, alpha=0.15 if wide else 0.35, lw=0, zorder=0)
        for spec in a.shade:
            lo, hi, _ = spec.split("|")
            if float(hi) <= t["window"][0] or float(lo) >= t["window"][1]:   # never over a scored period
                ax.axvspan(float(lo), float(hi), color=GREY, alpha=0.45, lw=0, zorder=0)
        allpos, visible = True, []
        for k in order:
            label = arms[k][1]
            y = curve(data[label], t)
            allpos &= bool(np.all(y[np.isfinite(y)] > 0))
            tt = np.asarray(data[label][PFLOTRAN_TIME_COLUMN], float)
            visible.append(y[(tt >= xlim[0]) & (tt <= xlim[1]) & np.isfinite(y)])
            if k == 0:
                ax.plot(data[label][PFLOTRAN_TIME_COLUMN], y, color=BLACK, ls="--", lw=1.4, zorder=6)
            else:
                ax.plot(data[label][PFLOTRAN_TIME_COLUMN], y, color=ARM_COLOURS[(k - 1) % len(ARM_COLOURS)],
                        lw=1.3, zorder=5)
        meas = measured_series(t, obs_by_target.get(name))
        if meas is not None:
            dense = len(meas[0]) > DENSE_ABOVE         # markers would bury the curves under a long record
            ax.plot(*meas, "d", color=BLACK, mfc="white", ms=1.6 if dense else 3.6, mew=0.4 if dense else 0.8,
                    zorder=7)
            visible.append(np.asarray(meas[1])[(meas[0] >= xlim[0]) & (meas[0] <= xlim[1])])
            drew.add("measured")
        elif t.get("observed") is not None:
            ax.plot(t["window"], [t["observed"]] * 2, color=BLACK, lw=2.2, zorder=7)
            visible.append(np.asarray([float(t["observed"])]))
            drew.add("mean")
            print(f"  NOTE {name}: no measured series given; drawn as its window MEAN, not as measured")
        if allpos:
            ax.set_yscale("log")
        shown = np.concatenate([v for v in visible if v.size]) if any(v.size for v in visible) else np.array([])
        shown = shown[shown > 0] if allpos else shown
        if shown.size:                                 # the y range is what --xlim shows, not the spin-up
            lo_y, hi_y = float(shown.min()), float(shown.max())
            pad = 0.08 * (hi_y - lo_y) or 0.05 * abs(hi_y) or 1.0
            ax.set_ylim(*((lo_y / 1.6, hi_y * 1.6) if allpos else (lo_y - pad, hi_y + pad)))
        ax.set_xlim(*xlim)
        ax.set_xlabel("model time (h)")
        ax.set_ylabel(t.get("units", "") if t["reduce"] == "outflow_concentration" else "outflow (mm/h)")
        scores = [r for r in rows if r["target"] == name]
        what = "sim/obs" if t["reduce"] == "outflow_concentration" else "1 + NRMSE"
        txt = "  ".join("--" if r["score"] == "" else f"{r['score']:.2f}" for r in scores)
        ax.set_title(name, pad=13)
        ax.text(0.5, 1.0, f"{what}  {txt}   (band ±{band(t, cost):.2f})", transform=ax.transAxes,
                ha="center", va="bottom", fontsize=7.6, color="0.25")
        ax.text(-0.16, 1.13, "abcdefghijklmnopqrstuvwxyz"[i], transform=ax.transAxes, fontsize=11,
                fontweight="bold", va="top")

    ax = axes[len(names)]
    for j, name in enumerate(names):
        u = band(targets[name], cost)
        ax.add_patch(plt.Rectangle((j - 0.4, 1 - u), 0.8, 2 * u, color=GREY, alpha=0.6, lw=0, zorder=0))
    ax.axhline(1.0, color=BLACK, lw=0.8)
    for k, (_, label) in enumerate(arms):
        xs = [j for j, n in enumerate(names) for r in rows if r["arm"] == label and r["target"] == n and r["score"] != ""]
        ys = [r["score"] for n in names for r in rows if r["arm"] == label and r["target"] == n and r["score"] != ""]
        colour = BLACK if k == 0 else ARM_COLOURS[(k - 1) % len(ARM_COLOURS)]
        marker = "_" if k == 0 else ARM_MARKERS[(k - 1) % len(ARM_MARKERS)]
        ax.plot(np.asarray(xs) + (k - (len(arms) - 1) / 2) * 0.18, ys, marker, color=colour, ms=6,
                mew=1.6, ls="none")
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, rotation=55, ha="right", fontsize=7.5)
    ax.set_ylabel("score (1 = obs.)")
    ax.set_title("each target against its band (grey)", pad=13)
    ax.text(-0.16, 1.13, "abcdefghijklmnopqrstuvwxyz"[len(names)], transform=ax.transAxes, fontsize=11,
            fontweight="bold", va="top")
    for ax in axes[len(names) + 1:]:
        ax.axis("off")

    def met(label):                                     # the summary panel's markers, and how many hit
        return f"{label}  ({sum(1 for r in rows if r['arm'] == label and r['in_band'] is True)}/{len(names)} in band)"
    handles = [plt.Line2D([], [], color=BLACK, ls="--", lw=1.4, marker="_", ms=8, mew=1.6, label=met(arms[0][1]))]
    handles += [plt.Line2D([], [], color=ARM_COLOURS[(k - 1) % len(ARM_COLOURS)], lw=1.3,
                           marker=ARM_MARKERS[(k - 1) % len(ARM_MARKERS)], ms=5, label=met(arms[k][1]))
                for k in range(1, len(arms))]
    if "measured" in drew:
        handles.append(plt.Line2D([], [], marker="d", color=BLACK, mfc="white", ls="none", label="observed, as measured"))
    if "mean" in drew:                                 # a summary of the data, and the legend says so
        handles.append(plt.Line2D([], [], color=BLACK, lw=2.2, label="observed window mean (no series given)"))
    handles.append(plt.Rectangle((0, 0), 1, 1, color=SCORED, alpha=0.35, label="scored window"))
    handles += [plt.Rectangle((0, 0), 1, 1, color=GREY, alpha=0.45, label=s.split("|")[2]) for s in a.shade[:1]]
    fig.legend(handles=handles, loc="outside lower center", ncol=min(len(handles), 4))
    fig.suptitle(a.title, fontsize=10.5)

    sys.path.insert(0, str(REPO / "tools"))
    from figure_provenance import save_figure
    a.out.parent.mkdir(parents=True, exist_ok=True)
    png, cap = save_figure(fig, a.out, args=a,
                           inputs=[str(a.targets)] + [str(p) for p, _ in arms], data=[str(a.out.with_suffix(".csv"))])
    with a.out.with_suffix(".csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {png}" + (f" and a caption draft {cap.name}" if cap else ""))
    print(f"wrote {a.out.with_suffix('.csv')}")
    for u in unscored:
        print(f"  NOT SCORED {u}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
