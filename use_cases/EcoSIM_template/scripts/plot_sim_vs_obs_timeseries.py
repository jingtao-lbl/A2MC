#!/usr/bin/env python3
"""one EcoSIM case against its observations over the whole run: every target of the case's targets.yaml, its tape series and its scored value year by year.

Template: none (first use). Generalized from `plot_sim_vs_obs_timeseries_ecosim_biocon.py`, which
two cases carry in their own `scripts/` with one case's three target names written into it.

WHAT IT IS FOR. A scored value is one number over the observation window. The trajectory behind it
is usually the diagnosis: does the quantity plateau, drift, overshoot and crash, or only reach the
band in the last year of the window? This draws that trajectory for ONE case, during diagnosis
(Phase 3) or beside an experiment's result (Phase 6).

NOTHING HERE IS A CASE'S. The targets, their variables, tapes, reductions, windows, observations,
uncertainties and units are all read from the targets file given. A target named anything, on any
tape, with any reduction the EcoSIM backend implements, gets a row.

ONE ROW PER TARGET, TWO PANELS:
  left    the tape series the target is computed from, as written on the tape (several variables
          are summed, a per-plant-type variable is summed over the target's `pfts` slots or over
          every plant type when it names none, a `subtract` variable is taken away the same way, a
          `negate: true` target is negated), in the tape's own units;
  right   the target's OWN reduction evaluated for each simulated year, with the observation, its
          uncertainty band and the scored window.

THE FIGURE AND THE SCORE CANNOT DISAGREE, BECAUSE THEY ARE ONE FUNCTION. Every number on the right
panel comes from `tools.model_evaluate_case.reduce_target`, the function the scorer calls: the
window value is the target as written, and each year's value is the same target with its
`window_years` set to that one year. No reduction is implemented here. The table printed and
written beside the figure gives the scorer's window value and the mean of the yearly values, so a
reduction that is not a mean of years is visible as a difference between the two, not hidden.

A target with no `window_years` (a single record or an index window) has no yearly values; its row
shows the tape series and the scored value only.

THE CALENDAR. EcoSIM runs a real Gregorian calendar, so a year is 365 or 366 days. The year each
record belongs to comes from `tools.calendar_blocks.year_blocks`, the routine the backend uses,
with the run's start year: the target's `start_year`, else the file's top-level `start_year`, else
`$A2MC_VALIDATION_START_YEAR`, else `--start-year`. That is record 0's calendar year, not the
first scored year.

OUTPUTS, in --outdir: `sim_vs_obs_timeseries.png`, `sim_vs_obs_window_values.csv` (one row per
target) and `sim_vs_obs_yearly_values.csv` (one row per target and year).

Usage (source the case's site config first, from the repository root):
    python use_cases/EcoSIM_<Case>/scripts/plot_sim_vs_obs_timeseries.py --case-dir <a finished case> \\
        --targets "$A2MC_VALIDATION_TARGETS" --outdir <phase_results/{stem}/> \\
        [--only NAME,NAME] [--title "the finding, as a sentence"] [--start-year YYYY]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import warnings
from pathlib import Path

import numpy as np


def _repo_root(here: Path) -> Path:
    """The A2MC root above this file, found by walking up: this script is copied into phase
    folders at other depths, where a counted number of parents would point somewhere else."""
    for p in [here, *here.parents]:
        if (p / "orchestrator.py").is_file() and (p / "tools").is_dir():
            return p
    raise SystemExit(f"could not locate the A2MC repository root above {here}")


REPO = _repo_root(Path(__file__).resolve().parent)
sys.path.insert(0, str(REPO))

SPVAL = 1.0e29
BLACK, VERMILLION, BLUE, GREY = "#000000", "#D55E00", "#0072B2", "#BBBBBB"


def load_targets(path: Path, only=None, start_year=None):
    """[target spec] in file order, each with its `name` and the run's start year."""
    import yaml
    doc = yaml.safe_load(Path(path).read_text())
    top = doc.get("start_year")
    env = os.environ.get("A2MC_VALIDATION_START_YEAR")
    out = []
    for name, spec in (doc.get("targets") or {}).items():
        if only and name not in only:
            continue
        t = dict(spec, name=name)
        if t.get("start_year") is None:
            sy = top if top is not None else (env if env not in (None, "") else start_year)
            if sy is not None:
                t["start_year"] = int(sy)
        out.append(t)
    missing = sorted(set(only or ()) - {t["name"] for t in out})
    if missing:
        raise SystemExit(f"ERROR: --only names target(s) not in {path}: {missing}")
    return out


def variables_of(t) -> list:
    v = t["variable"]
    return list(v) if isinstance(v, (list, tuple)) else [v]


def subtracted_of(t) -> list:
    s = t.get("subtract") or []
    return list(s) if isinstance(s, (list, tuple)) else [s]


def extract(backend, case_dir: Path, targets) -> dict:
    """{tape: {variable: array}}, one read of each tape for every variable its targets need,
    the ones a target subtracts included."""
    by_tape = {}
    for t in targets:
        need = (variables_of(t) + subtracted_of(t)
                + ([t["denominator"]] if t.get("denominator") else []))
        by_tape.setdefault(t.get("tape", "h0"), set()).update(need)
    return {tape: backend.extract_history_variables(case_dir, sorted(v), tape=tape)
            for tape, v in by_tape.items()}


def _summed(t, a) -> np.ndarray:
    """One variable as a time series: fill values dropped, the target's `pfts` slots kept
    (1-based, on the grouping axis) when it names them, every other axis summed."""
    a = np.asarray(a, dtype=float)
    a = np.where(np.abs(a) > SPVAL, np.nan, a)
    if t.get("pfts") and a.ndim == 2:
        a = a[:, [int(p) - 1 for p in t["pfts"]]]
    if a.ndim > 1:
        a = np.nansum(a.reshape(a.shape[0], -1), axis=1)
    return a


def tape_series(t, extracted) -> np.ndarray:
    """The series the target is computed from, as the tape holds it: variables summed over the
    target's `pfts` slots (every slot when it names none) and every other axis, the `subtract`
    variables taken away the same way, fill values dropped, `negate: true` applied."""
    total = None
    for v in variables_of(t):
        a = _summed(t, extracted[v])
        total = a if total is None else total + a
    for v in subtracted_of(t):
        total = total - _summed(t, extracted[v])
    return -total if t.get("negate") else total


def yearly_values(backend, extracted, t, max_years: int = 400):
    """([year], [value]): the target's own reduction with its window set to one year at a time,
    from the run's start year until the scorer reports no such year on the tape."""
    from tools.model_evaluate_case import reduce_target
    if not t.get("window_years") or t.get("start_year") is None:
        return [], []
    years, values = [], []
    y = int(t["start_year"])
    for _ in range(max_years):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                val = float(reduce_target(backend, extracted, dict(t, window_years=[y, y])))
        except Exception:
            break
        years.append(y)
        values.append(val)
        y += 1
    return years, values


def time_axis(n: int, start_year: int, n_years: int) -> np.ndarray:
    """A calendar-year coordinate for each of `n` records, from the backend's own year blocks.
    The cadence is whichever of daily and hourly splits the tape into `n_years` whole years."""
    from tools.calendar_blocks import year_blocks
    for per_day in (1, 24, 48, 8, 4, 2):
        blocks = year_blocks(n, start_year, per_day)
        if blocks and (len(blocks) == n_years or n_years == 0):
            t = np.full(n, np.nan)
            for year, lo, hi in blocks:
                t[lo:hi] = year + (np.arange(hi - lo) + 0.5) / (hi - lo)
            tail = np.isnan(t)                      # an incomplete last year, drawn after the rest
            if tail.any() and blocks:
                year, lo, hi = blocks[-1]
                t[tail] = year + 1 + (np.arange(tail.sum()) + 0.5) / (hi - lo)
            return t
    return start_year + np.arange(n) / (n / max(n_years, 1))


def band(t):
    """(low, high) of the observation's uncertainty band, or None when the target gives none.
    `uncertainty` is a fraction of the observation, as the scorer's tolerance is."""
    obs, unc = t.get("observed"), t.get("uncertainty")
    if obs is None or unc is None:
        return None
    half = abs(float(obs)) * float(unc)
    return float(obs) - half, float(obs) + half


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--case-dir", required=True, help="a finished case directory, holding its history tapes")
    ap.add_argument("--targets", default=os.environ.get("A2MC_VALIDATION_TARGETS"),
                    help="the case's targets.yaml (default $A2MC_VALIDATION_TARGETS)")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--only", default="", help="comma-separated target names (default: every target)")
    ap.add_argument("--start-year", type=int, default=None,
                    help="record 0's calendar year, used only when neither the targets file nor "
                         "$A2MC_VALIDATION_START_YEAR gives it")
    ap.add_argument("--title", default="", help="the figure's title: the finding, as a sentence")
    a = ap.parse_args(argv)
    if not a.targets or not Path(a.targets).is_file():
        print(f"ERROR: targets file not given or not found: {a.targets!r}", file=sys.stderr)
        return 2
    case_dir = Path(a.case_dir)
    if not case_dir.is_dir():
        print(f"ERROR: --case-dir is not a directory: {case_dir}", file=sys.stderr)
        return 2

    from tools.model_evaluate_case import _resolve_backend, reduce_target
    backend = _resolve_backend("ecosim")
    only = [s.strip() for s in a.only.split(",") if s.strip()]
    targets = load_targets(Path(a.targets), only, a.start_year)
    if not targets:
        print(f"ERROR: no target in {a.targets}", file=sys.stderr)
        return 2
    by_tape = extract(backend, case_dir, targets)

    rows, yearly_rows, drawn = [], [], []
    for t in targets:
        ex = by_tape[t.get("tape", "h0")]
        try:
            score = float(reduce_target(backend, ex, t))
        except Exception as e:
            print(f"  {t['name']}: could not be scored on this case ({e}); left out")
            continue
        years, values = yearly_values(backend, ex, t)
        raw = tape_series(t, ex)
        win = t.get("window_years")
        in_win = [v for y, v in zip(years, values) if win and win[0] <= y <= win[1]]
        mean_years = float(np.nanmean(in_win)) if in_win else float("nan")
        b = band(t)
        obs = t.get("observed")
        verdict = "" if b is None else ("in band" if b[0] <= score <= b[1] else "out of band")
        rows.append([t["name"], t.get("reduce", ""), t.get("tape", "h0"), "+".join(variables_of(t)),
                     f"{win[0]}-{win[1]}" if win else "", repr(score), repr(mean_years),
                     "" if obs is None else repr(float(obs)),
                     "" if b is None else repr(b[0]), "" if b is None else repr(b[1]),
                     t.get("units", ""), verdict])
        yearly_rows += [[t["name"], y, repr(v)] for y, v in zip(years, values)]
        drawn.append((t, raw, years, values, score, b))

    if not drawn:
        print("ERROR: no target could be scored on this case", file=sys.stderr)
        return 1
    outdir = Path(a.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    with (outdir / "sim_vs_obs_window_values.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["target", "reduce", "tape", "variables", "window_years", "scored_window_value",
                    "mean_of_yearly_values_in_window", "observed", "band_low", "band_high", "units",
                    "verdict"])
        w.writerows(rows)
    with (outdir / "sim_vs_obs_yearly_values.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["target", "year", "value_of_the_targets_reduction_for_that_year"])
        w.writerows(yearly_rows)

    print(f"{'target':24s} {'scored value':>14s} {'observed':>12s}  verdict")
    for r in rows:
        print(f"{r[0]:24s} {float(r[5]):14.6g} {(float(r[7]) if r[7] else float('nan')):12.6g}  {r[11]}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "savefig.dpi": 200, "figure.constrained_layout.use": True,
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
        "legend.frameon": False,
    })
    n = len(drawn)
    fig, axes = plt.subplots(n, 2, figsize=(11.0, 2.35 * n + 0.9), squeeze=False)
    n_band = sum(1 for d in drawn if d[5] is not None)
    n_in = sum(1 for d in drawn if d[5] is not None and d[5][0] <= d[4] <= d[5][1])
    for i, (t, raw, years, values, score, b) in enumerate(drawn):
        left, right = axes[i]
        sy = t.get("start_year")
        win = t.get("window_years")
        x = time_axis(len(raw), int(sy), len(years)) if sy is not None else np.arange(len(raw))
        left.plot(x, raw, color=BLUE, lw=0.5)
        left.set_ylabel(f"{t['name']}\n(tape units)")
        left.text(0.01, 0.97, "+".join(variables_of(t))
                  + "".join(f" - {s}" for s in subtracted_of(t))
                  + (f", slots {','.join(str(p) for p in t['pfts'])}" if t.get("pfts") else "")
                  + f"  ({t.get('tape', 'h0')} tape"
                  + (", negated" if t.get("negate") else "") + ")", transform=left.transAxes,
                  fontsize=7.6, color="0.25", va="top")
        if win and sy is not None:
            left.axvspan(win[0], win[1] + 1, color=GREY, alpha=0.25, lw=0)
            right.axvspan(win[0] - 0.5, win[1] + 0.5, color=GREY, alpha=0.25, lw=0)
        if years:
            right.plot(years, values, "-o", color=VERMILLION, lw=1.1, ms=3)
        if win:
            right.plot([win[0] - 0.5, win[1] + 0.5], [score, score], color=VERMILLION, lw=2.2)
        else:
            right.axhline(score, color=VERMILLION, lw=2.2)
        obs = t.get("observed")
        if obs is not None:
            right.axhline(float(obs), color=BLACK, lw=1.1, ls="--")
            if b is not None:
                right.axhspan(b[0], b[1], color=BLACK, alpha=0.08, lw=0)
        units = t.get("units", "")
        right.set_ylabel(f"{t['name']}" + (f"\n({units})" if units else ""))
        note = f"{t.get('reduce', 'value')}: scored {score:.4g}" + (
            "" if obs is None else f", observed {float(obs):.4g}")
        if b is not None:
            note += " — in band" if b[0] <= score <= b[1] else " — out of band"
        right.text(0.01, 0.97, note, transform=right.transAxes, fontsize=7.6, color="0.25", va="top")
        for ax, s in ((left, "abcdefghijklmnopqrstuvwxyz"[(2 * i) % 26]),
                      (right, "abcdefghijklmnopqrstuvwxyz"[(2 * i + 1) % 26])):
            ax.text(-0.13, 1.08, s, transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
            ax.margins(y=0.18)
    axes[-1][0].set_xlabel("calendar year" if drawn[-1][0].get("start_year") is not None else "record")
    axes[-1][1].set_xlabel("calendar year")
    default = (f"{case_dir.name}: {n_in} of {n_band} targets with an uncertainty band are inside it"
               if n_band else f"{case_dir.name}: {n} targets, none with an uncertainty band")
    fig.suptitle((a.title or default)
                 + "\nLeft: the series on the tape. Right: the target's own reduction for each year (points) "
                   "and for its scored window (thick line),\nwith the observation (dashed) and its "
                   "uncertainty band. Grey: the scored window.", fontsize=9)
    out = outdir / "sim_vs_obs_timeseries.png"
    try:
        from tools.figure_provenance import save_figure
        save_figure(fig, out, args=vars(a), inputs=[str(a.targets), str(case_dir)],
                    data=[str(outdir / "sim_vs_obs_window_values.csv"),
                          str(outdir / "sim_vs_obs_yearly_values.csv")])
    except Exception as e:                    # the figure is still saved; its provenance is not stamped
        print(f"note: saved without a provenance stamp ({e})")
        fig.savefig(out)
    plt.close(fig)
    print(f"\nfigure -> {out}")
    print(f"tables -> {outdir / 'sim_vs_obs_window_values.csv'}, {outdir / 'sim_vs_obs_yearly_values.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
