#!/usr/bin/env python3
"""Rank an ensemble's cases against the case's validation targets, from the Phase 1 Y matrix.

visibility: public

Phase 2 screening for any adapter model. It reads the Y matrix that
`scripts/extract_flat_ensemble_targets.py` writes (one row per case: `case`, `status`, then one
column per target, each value already reduced by that target's own `reduce` through the model's
backend), so it never reads model output and nothing in it depends on the model.

NOTHING IN IT NAMES A TARGET, A PLANT TYPE, A COST FUNCTION OR A PATH. Everything comes from the
case's targets file or from the options:
  * the targets and their observations      `targets:` (a `scored: false` guard or a `track:` entry
                                             is reported, never aggregated)
  * each target's acceptance band            `--band uncertainty`: the target's own relative
                                             `uncertainty`; `--band tolerance`: `cost_config.tolerance`
                                             (relative). Never a silent default: a target with no
                                             band of the chosen kind stops the run
  * the per-target error and the aggregate   `cost_config.error_method` and `aggregation_method`,
                                             evaluated by compute_snapshot_cost in
                                             tools/cost_functions.py, the scorer the rest of A2MC uses
  * each target's weight in the aggregate    the target's own `weight` (default 1.0); a weight that
                                             is not a finite number greater than 0 stops the run.
                                             The distance outside the bands and the count of
                                             targets met are not weighted
  * targets kept out of the aggregate        `--cost-exclude NAME`: still banded and counted as met,
                                             left out of the cost, for a target whose Y value is
                                             already an error (a normalised RMSE against a sentinel
                                             observation) and would be counted twice
  * which cases count                        `status == COMPLETED` and every scored target finite;
                                             `--require 'COL>=VALUE'` adds a viability rule on any
                                             Y-matrix column
  * the base case                            `--base-case` (default 0, the materializer's
                                             `--baseline-index`), reported and never ranked
  * where the leading cases sit in the       `--design` (the matrix the ensemble was materialized
    parameter bounds (optional)              from, case N = row N-1) with `--problem` (its SALib
                                             problem file: names and bounds in column order). The
                                             cases are the best of each design block with
                                             `--block-size`, else the `--positions-top` lowest-cost
                                             cases; a parameter is at an edge when `--edge-share` of
                                             them sit within `--edge-margin` of the same bound

Two rankings, because a good average can hide a failing target: by the aggregate cost, and by
the distance outside the bands (for each target, how far it sits outside its band in band
widths, zero inside, summed). Also the number of targets each case meets, the best case per
target, and the cases that beat the base.

Writes to --out-dir:
  <label>_ranked.csv          rank, case, cost, distance, n_in_band, viable, then per target the
                              signed relative error and in-band flag
  <label>_summary.json        counts by status, the band source, the rankings' heads, per-target bests
  <label>_top<N>_by_cost.txt, <label>_top<N>_by_distance.txt   one case per line, for the next phase
  <label>_signed_error_<n>cases_screening.png   every scored case's signed error per target, with
                              the bands, the base and the best case
  with --design and --problem:
  <label>_parameter_positions.csv   per parameter: bounds, each chosen case's position (0 lower,
                              1 upper), their mean and spread, the shares near each bound, the edge
  <label>_parameter_positions_<n>cases.png   those positions, parameters furthest from the middle first

A model or a case that needs different handling copies this file into
`use_cases/<Model>_template/scripts/` or into its phase folder and adapts it there; the copy's
docstring says `Template: tools/screen_model_ensemble.py`.

Usage (run in place; outputs go to the phase folder):
    source use_cases/<Model>_<Case>/config/<site>_config.sh && \
    ~/a2mc_env/bin/python tools/screen_model_ensemble.py --y <Y_matrix.csv> [--y <more.csv>] \
        [--targets "$A2MC_VALIDATION_TARGETS"] [--band uncertainty|tolerance] [--base-case 0] \
        [--cost-exclude <target>] [--require '<column>>=<value>'] [--top-n 100] \
        [--block-size <rows per design block>] [--label R1] --out-dir <phase_results/stem> \
        [--design "$A2MC_ENSEMBLE_MATRIX_FILE" --problem "$A2MC_SALIB_PROBLEM_FILE"]

Author: Jing Tao with Claude Code
"""
import argparse
import csv
import json
import math
import os
import re
import sys
from pathlib import Path


def repo_root():
    """The A2MC checkout this copy sits in: the nearest parent holding tools/cost_functions.py."""
    for p in Path(__file__).resolve().parents:
        if (p / "tools" / "cost_functions.py").is_file():
            return p
    raise SystemExit("cannot find the A2MC checkout (tools/cost_functions.py) above this script")


ROOT = repo_root()
sys.path.insert(0, str(ROOT))
from tools.cost_functions import compute_snapshot_cost, target_weight  # noqa: E402

STYLE = {                                          # the report-figure house style (`plotting` skill)
    "savefig.dpi": 200, "figure.constrained_layout.use": True,
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
    "legend.frameon": False,
}
OPS = {">=": lambda a, b: a >= b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b, "<": lambda a, b: a < b}


def die(msg):
    raise SystemExit("ERROR: " + msg)


def load_targets(path):
    import yaml
    doc = yaml.safe_load(open(path))
    targets = doc.get("targets") or {}
    if not targets:
        die(f"{path} has no `targets:`")
    cc = doc.get("cost_config") or {}
    for key in ("error_method", "aggregation_method"):
        if not cc.get(key):
            die(f"{path}: cost_config has no `{key}`, and this script does not choose one")
    scored = [n for n, t in targets.items() if t.get("scored", True) is not False and not t.get("track")]
    guards = [n for n in targets if n not in scored]
    if not scored:
        die(f"{path}: no scored target")
    bad = [n for n in scored if as_float(targets[n].get("observed")) in (None, 0.0)]
    if bad:
        die(f"{path}: scored targets whose `observed` is not a finite non-zero number "
            f"(a relative error needs one): {[(n, targets[n].get('observed')) for n in bad]}")
    for n, t in targets.items():
        try:
            target_weight(n, t)
        except ValueError as e:
            die(f"{path}: {e}")
    return targets, cc, scored, guards


def bands(targets, scored, cc, choice):
    """{target: relative half-width}, and a sentence saying where it came from."""
    if choice == "tolerance":
        tol = cc.get("tolerance")
        if tol is None:
            die("--band tolerance, but cost_config has no `tolerance`")
        if cc.get("tolerance_type", "relative") != "relative":
            die(f"cost_config.tolerance_type is '{cc.get('tolerance_type')}'; this script applies a relative band")
        return {n: float(tol) for n in scored}, f"cost_config.tolerance = {tol} (relative), every target"
    missing = [n for n in scored if targets[n].get("uncertainty") is None]
    if missing:
        die(f"--band uncertainty, but these scored targets carry no `uncertainty`: {missing}; "
            f"give them one, or pass --band tolerance")
    return {n: float(targets[n]["uncertainty"]) for n in scored}, "each target's own `uncertainty` (relative)"


def as_float(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def load_y(paths):
    """{case: row} over every file; a case in two files must carry the same values."""
    rows, columns = {}, None
    for p in paths:
        with open(p, newline="") as fh:
            rd = csv.DictReader(fh)
            if "case" not in rd.fieldnames or "status" not in rd.fieldnames:
                die(f"{p}: a Y matrix needs `case` and `status` columns, got {rd.fieldnames[:6]}")
            columns = columns or rd.fieldnames
            for r in rd:
                c = int(r["case"])
                if c in rows and rows[c] != r:
                    die(f"case {c} appears in two Y matrices with different values")
                rows[c] = r
    return rows, columns


def parse_requires(exprs, columns):
    out = []
    for e in exprs:
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(>=|<=|>|<)\s*([-+0-9.eE]+)\s*$", e)
        if not m:
            die(f"--require {e!r}: write COLUMN OP VALUE, OP one of >= > <= <")
        if m.group(1) not in columns:
            die(f"--require {e!r}: no column '{m.group(1)}' in the Y matrix")
        out.append((m.group(1), m.group(2), float(m.group(3)), e))
    return out


def score(row, scored, targets, band, cc, in_cost):
    sim = {n: as_float(row.get(n)) for n in scored}
    obs = {n: float(targets[n]["observed"]) for n in scored}
    cost, _ = compute_snapshot_cost({n: sim[n] for n in in_cost}, {n: obs[n] for n in in_cost},
                                    method=cc["error_method"], aggregation=cc["aggregation_method"],
                                    weights={n: target_weight(n, targets[n]) for n in in_cost})
    re_ = {n: (sim[n] - obs[n]) / abs(obs[n]) for n in scored}
    inb = {n: abs(re_[n]) <= band[n] for n in scored}
    dist = sum(max(0.0, abs(re_[n]) - band[n]) / band[n] for n in scored)
    return {"cost": float(cost), "distance": dist, "n_in_band": sum(inb.values()), "re": re_, "in_band": inb}


def load_design(design_path, problem_path):
    """(names, lower, upper, X) from the SALib problem file and the design matrix, checked against
    each other. Row i of X is case i + 1: the materializer gives case N the matrix row N - 1."""
    import numpy as np
    from phases.phase1_exploration.morris_sensitivity_analysis import load_salib_problem
    prob = load_salib_problem(str(problem_path))
    names = list(prob.get("names") or [])
    bounds = [tuple(float(v) for v in b) for b in prob.get("bounds") or []]
    if not names or len(names) != len(bounds):
        die(f"{problem_path}: {len(names)} names and {len(bounds)} bounds")
    flat = [n for n, (lo, hi) in zip(names, bounds) if not hi > lo]
    if flat:
        die(f"{problem_path}: parameters whose upper bound is not above the lower: {flat}")
    X = np.atleast_2d(np.loadtxt(design_path))
    if X.shape[1] != len(names):
        die(f"{design_path} has {X.shape[1]} columns and {problem_path} names {len(names)} parameters; "
            f"they are not the same design")
    return names, [b[0] for b in bounds], [b[1] for b in bounds], X


def parameter_positions(rec, by_cost, names, lower, upper, X, block_size, top, margin, share):
    """Where the leading cases sit inside each parameter's bounds (0 the lower, 1 the upper).

    The cases are the best of each design block when `block_size` is given, since neighbours in one
    Morris trajectory are one parameter step apart and agree by construction; otherwise the `top`
    lowest-cost cases. A parameter is at an edge when at least `share` of them sit within `margin`
    of the same bound."""
    if block_size:
        best = {}
        for c in rec:
            k = (c - 1) // block_size
            if k not in best or (rec[c]["cost"], c) < (rec[best[k]]["cost"], best[k]):
                best[k] = c
        chosen = sorted(best.values(), key=lambda c: (rec[c]["cost"], c))
        selection = f"the best cases of {len(chosen)} design blocks of {block_size} rows"
    else:
        chosen = by_cost[:top]
        selection = f"the {len(chosen)} lowest-cost cases"
    outside = [c for c in chosen if not 1 <= c <= X.shape[0]]
    if outside:
        die(f"cases {outside[:5]} have no row in the design matrix ({X.shape[0]} rows, case N is row N-1)")
    rows = []
    for j, n in enumerate(names):
        pos = [(float(X[c - 1, j]) - lower[j]) / (upper[j] - lower[j]) for c in chosen]
        mean = sum(pos) / len(pos)
        sd = math.sqrt(sum((p - mean) ** 2 for p in pos) / len(pos))
        near_lo = sum(p <= margin for p in pos) / len(pos)
        near_hi = sum(p >= 1 - margin for p in pos) / len(pos)
        edge = "lower" if near_lo >= share and near_lo >= near_hi else ("upper" if near_hi >= share else "")
        rows.append({"parameter": n, "lower": lower[j], "upper": upper[j], "positions": pos, "mean": mean,
                     "sd": sd, "share_near_lower": near_lo, "share_near_upper": near_hi, "edge": edge})
    return chosen, selection, rows


def positions_figure(path, rows, chosen, selection, margin, share, args_ns, inputs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from tools.figure_provenance import save_figure
    plt.rcParams.update(STYLE)
    order = sorted(rows, key=lambda r: (-abs(r["mean"] - 0.5), r["parameter"]))
    per_col = 35
    cols = [order[i:i + per_col] for i in range(0, len(order), per_col)]
    height = max(3.0, 0.2 * len(cols[0]) + 1.4)
    width = max(7.5, 4.6 * len(cols) + 0.6)
    fig, axes = plt.subplots(1, len(cols), figsize=(width, height), squeeze=False)
    for ax, part in zip(axes[0], cols):
        k = len(part)
        for y, r in enumerate(part):
            yy = len(cols[0]) - 1 - y                  # every column starts at the top
            xs = r["positions"]
            jit = [yy + 0.25 * (((i * 0.618034) % 1.0) - 0.5) for i in range(len(xs))]
            ax.scatter(xs[1:], jit[1:], s=9, color="#BBBBBB", lw=0, zorder=2)
            ax.scatter(xs[:1], [yy], s=22, color="#D55E00", lw=0, zorder=4)
            ax.plot([r["mean"]] * 2, [yy - 0.35, yy + 0.35], color="#000000", lw=1.2, zorder=3)
        for x0, x1 in ((0.0, margin), (1 - margin, 1.0)):
            ax.axvspan(x0, x1, color="#0072B2", alpha=0.08, lw=0, zorder=1)
        top_row = len(cols[0]) - 1
        ax.set_yticks([top_row - y for y in range(k)])
        ax.set_yticklabels([r["parameter"] for r in part])
        for tick, r in zip(ax.get_yticklabels(), part):
            if r["edge"]:
                tick.set_color("#D55E00")
        ax.set_ylim(-0.7, len(cols[0]) - 0.3)
        ax.set_xlim(-0.03, 1.03)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
        ax.set_xticklabels(["lower", "0.25", "0.5", "0.75", "upper"])
        ax.set_xlabel("position inside the parameter's bounds")
    n_edge = sum(1 for r in rows if r["edge"])
    import textwrap
    line = (f"{n_edge} of {len(rows)} parameters sit within {margin:.0%} of one bound in at least {share:.0%} "
            f"of {selection}")
    fig.suptitle(textwrap.fill(line, int(width * 13)) + "\n" + textwrap.fill(
        "dots: those cases (vermillion: the best by cost); bar: their mean; vermillion name: at an edge",
        int(width * 13)), fontsize=9.5)
    save_figure(fig, path, args=vars(args_ns), inputs=inputs)
    plt.close(fig)


def figure(path, scored, band, rec, base, best, n_counts, args_ns, inputs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from tools.figure_provenance import save_figure
    plt.rcParams.update(STYLE)
    K, N = len(scored), len(rec)
    per_row = 13                                   # at most this many targets on one axis
    chunks = [scored[i:i + per_row] for i in range(0, K, per_row)]
    width = max(6.5, 0.75 * len(chunks[0]) + 2.5)
    fig, axes = plt.subplots(len(chunks), 1, figsize=(width, 3.9 * len(chunks) + 0.5), squeeze=False)
    alpha = max(0.03, min(0.5, 40.0 / max(N, 1)))
    excluded = set(getattr(args_ns, "cost_exclude", None) or ())
    for row, (ax, names) in enumerate(zip(axes[:, 0], chunks)):
        k = len(names)
        for i, n in enumerate(names):
            w = band[n] * 100
            ax.add_patch(plt.Rectangle((i - 0.38, -w), 0.76, 2 * w, color="#0072B2", alpha=0.12, lw=0, zorder=1))
            ys = [r["re"][n] * 100 for r in rec.values()]
            xs = [i + 0.3 * (((j * 0.618034) % 1.0) - 0.5) for j in range(len(ys))]
            ax.scatter(xs, ys, s=4, color="#BBBBBB", alpha=alpha, lw=0, zorder=2)
            n_in = sum(r["in_band"][n] for r in rec.values())
            ax.text(i, 1.02, f"{n_in}\nin band", transform=ax.get_xaxis_transform(), ha="center",
                    va="bottom", fontsize=7.6, color="0.25", linespacing=1.0)
        if base is not None:
            ax.scatter(range(k), [base["re"][n] * 100 for n in names], marker="D", s=26, color="#000000",
                       zorder=4, label=f"base case {args_ns.base_case}")
        if best is not None:
            ax.scatter(range(k), [rec[best]["re"][n] * 100 for n in names], marker="o", s=30,
                       color="#D55E00", zorder=5, label=f"best by cost, case {best}")
        ax.axhline(0, color="#000000", lw=0.8, zorder=3)
        ax.set_yscale("symlog", linthresh=50, linscale=1.5)
        vals = [r["re"][n] * 100 for r in rec.values() for n in names]
        vals += [band[n] * 100 * sgn for n in names for sgn in (-1, 1)]
        lo, hi = min(vals), max(vals)
        lo, hi = lo * 1.1 if lo < -50 else lo - 5, hi * 1.3 if hi > 50 else hi + 5
        ax.set_ylim(lo, hi)
        ticks = [t for t in (-100, -50, -20, 0, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000) if lo <= t <= hi]
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"{t:+d}" if t else "0" for t in ticks])
        ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_xticks(range(k))
        ax.set_xticklabels([f"{n}\n(not in cost)" if n in excluded else n for n in names],
                           rotation=30 if k > 4 else 0, ha="right" if k > 4 else "center")
        ax.set_xlim(-0.6, len(chunks[0]) - 0.4)
        ax.set_ylabel("signed relative error (%;\nlog scale beyond ±50)")
        if row == 0:
            ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
    n_all = n_counts["all_in_band"]
    best_k = rec[best]["n_in_band"] if best is not None else 0
    fig.suptitle(f"{n_all} of {N} scored cases meet all {K} targets; the best by cost meets {best_k}\n"
                 f"(bands shaded; {n_counts['not_completed']} not completed, "
                 f"{n_counts['unscored']} completed but unscored)", fontsize=10)
    save_figure(fig, path, args=vars(args_ns), inputs=inputs)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--y", action="append", required=True, help="a Y matrix CSV (repeatable; cases de-duplicated)")
    ap.add_argument("--targets", default=os.environ.get("A2MC_VALIDATION_TARGETS"),
                    help="the targets file (default $A2MC_VALIDATION_TARGETS)")
    ap.add_argument("--band", choices=("uncertainty", "tolerance"), default="uncertainty",
                    help="where each target's band comes from (default: its own `uncertainty`)")
    ap.add_argument("--base-case", type=int, default=0, help="the unperturbed case, reported and not ranked")
    ap.add_argument("--no-base", action="store_true", help="the ensemble has no base case")
    ap.add_argument("--cost-exclude", action="append", default=[], metavar="NAME",
                    help="a scored target kept out of the aggregate cost but still banded (repeatable)")
    ap.add_argument("--require", action="append", default=[], help="a viability rule, COLUMN OP VALUE (repeatable)")
    ap.add_argument("--top-n", type=int, default=100)
    ap.add_argument("--block-size", type=int, help="rows per design block (e.g. a Saltelli or Morris stride)")
    ap.add_argument("--label", default="screen", help="file-name prefix, e.g. the round (R1)")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--no-figure", action="store_true")
    ap.add_argument("--design", help="the design matrix the ensemble was materialized from (case N = row N-1); "
                                     "with --problem, adds where the leading cases sit inside each parameter's bounds")
    ap.add_argument("--problem", help="the SALib problem file of that design (names and bounds, in column order)")
    ap.add_argument("--positions-top", type=int, default=20,
                    help="without --block-size, how many lowest-cost cases the positions describe (default 20)")
    ap.add_argument("--edge-margin", type=float, default=0.1,
                    help="a position this close to 0 or 1 counts as at that bound (default 0.1)")
    ap.add_argument("--edge-share", type=float, default=0.5,
                    help="a parameter is at an edge when at least this share of the cases is (default 0.5)")
    a = ap.parse_args(argv)
    if not a.targets:
        die("no targets file: pass --targets or source the case's config (A2MC_VALIDATION_TARGETS)")
    if bool(a.design) != bool(a.problem):
        die("--design and --problem go together: the matrix's columns are named and bounded by the problem file")
    if not (0 < a.edge_margin < 0.5 and 0 < a.edge_share <= 1):
        die("--edge-margin must lie in (0, 0.5) and --edge-share in (0, 1]")
    design = load_design(a.design, a.problem) if a.design else None
    if design is not None and not a.block_size:
        print(f"NOTE: without --block-size the positions describe the {a.positions_top} lowest-cost cases. In a "
              f"Morris design those are mostly neighbours on one trajectory and agree by construction; pass "
              f"--block-size {len(design[0]) + 1} (parameters + 1) for one case per trajectory")

    targets, cc, scored, guards = load_targets(a.targets)
    band, band_src = bands(targets, scored, cc, a.band)
    rows, columns = load_y(a.y)
    missing = [n for n in scored if n not in columns]
    if missing:
        die(f"scored targets with no Y-matrix column: {missing}")
    requires = parse_requires(a.require, columns)
    unknown = [n for n in a.cost_exclude if n not in scored]
    if unknown:
        die(f"--cost-exclude names no scored target: {unknown}; scored: {scored}")
    in_cost = [n for n in scored if n not in a.cost_exclude]
    if not in_cost:
        die("--cost-exclude leaves no target in the aggregate cost")
    if not a.no_base and a.base_case not in rows:
        print(f"NOTE: base case {a.base_case} is not in the Y matrix; nothing is compared with a base "
              f"(pass --no-base when the design has none)")

    status_counts, unscored, rec, base = {}, {}, {}, None
    for c, r in sorted(rows.items()):
        st = r["status"]
        status_counts[st] = status_counts.get(st, 0) + 1
        if st != "COMPLETED":
            continue
        bad = [n for n in scored if as_float(r.get(n)) is None]
        if bad:
            for n in bad:
                key = r.get(n) if str(r.get(n, "")).startswith("SCORE_ERROR") else "NaN or empty"
                unscored[key] = unscored.get(key, 0) + 1
            continue
        s = score(r, scored, targets, band, cc, in_cost)
        s["viable"] = all(OPS[op](as_float(r.get(col)) if as_float(r.get(col)) is not None else float("nan"), v)
                          for col, op, v, _ in requires)
        if not a.no_base and c == a.base_case:
            base = s
            continue
        rec[c] = s
    if not rec:
        die(f"no scored case: status counts {status_counts}; unscored target values {unscored}")

    by_cost = sorted(rec, key=lambda c: (rec[c]["cost"], rec[c]["distance"], c))
    by_dist = sorted(rec, key=lambda c: (rec[c]["distance"], rec[c]["cost"], c))
    for i, c in enumerate(by_cost, 1):
        rec[c]["rank"] = i
    K = len(scored)
    dist_counts = {k: sum(1 for r in rec.values() if r["n_in_band"] == k) for k in range(K + 1)}
    viable = [c for c in rec if rec[c]["viable"]]
    top_cost, top_dist = by_cost[:a.top_n], by_dist[:a.top_n]

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{a.label}_ranked.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["rank", "case", "cost", "distance", "n_in_band", "viable"]
                   + [f"re_{n}" for n in scored] + [f"in_band_{n}" for n in scored])
        for c in by_cost:
            r = rec[c]
            w.writerow([r["rank"], c, f"{r['cost']:.10g}", f"{r['distance']:.10g}", r["n_in_band"], int(r["viable"])]
                       + [f"{r['re'][n]:.6g}" for n in scored] + [int(r["in_band"][n]) for n in scored])
    (out / f"{a.label}_top{a.top_n}_by_cost.txt").write_text("".join(f"{c}\n" for c in top_cost))
    (out / f"{a.label}_top{a.top_n}_by_distance.txt").write_text("".join(f"{c}\n" for c in top_dist))

    best_per_target = {n: min(rec, key=lambda c: (abs(rec[c]["re"][n]), c)) for n in scored}

    positions = None
    if design is not None:
        chosen, selection, prow = parameter_positions(rec, by_cost, *design, a.block_size, a.positions_top,
                                                      a.edge_margin, a.edge_share)
        with open(out / f"{a.label}_parameter_positions.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["parameter", "lower", "upper"] + [f"case{c}" for c in chosen]
                       + ["mean_position", "sd_position", "share_near_lower", "share_near_upper", "edge"])
            for r in prow:
                w.writerow([r["parameter"], f"{r['lower']:.10g}", f"{r['upper']:.10g}"]
                           + [f"{v:.4f}" for v in r["positions"]]
                           + [f"{r['mean']:.4f}", f"{r['sd']:.4f}", f"{r['share_near_lower']:.3f}",
                              f"{r['share_near_upper']:.3f}", r["edge"]])
        positions = {
            "design": str(a.design), "problem": str(a.problem), "selection": selection, "cases": chosen,
            "edge_margin": a.edge_margin, "edge_share": a.edge_share,
            "edge_parameters": [{"parameter": r["parameter"], "bound": r["edge"],
                                 "share": r["share_near_lower"] if r["edge"] == "lower" else r["share_near_upper"],
                                 "mean_position": r["mean"]}
                                for r in sorted(prow, key=lambda r: -max(r["share_near_lower"], r["share_near_upper"]))
                                if r["edge"]],
        }
    summary = {
        "targets_file": str(a.targets), "y_matrices": [str(p) for p in a.y],
        "scored_targets": scored, "guards_not_aggregated": guards,
        "error_method": cc["error_method"], "aggregation_method": cc["aggregation_method"],
        "cost_excluded": list(a.cost_exclude),
        "band_source": band_src, "bands": band,
        "status_counts": status_counts, "completed_but_unscored": unscored,
        "n_scored_cases": len(rec), "requires": [e for *_, e in requires], "n_viable": len(viable),
        "n_targets_met_distribution": dist_counts,
        "n_meeting_all_targets": dist_counts[K],
        "n_meeting_all_targets_viable": sum(1 for c in viable if rec[c]["n_in_band"] == K),
        "base_case": None if (a.no_base or base is None) else a.base_case,
        "base": None if base is None else {"cost": base["cost"], "distance": base["distance"],
                                           "n_in_band": base["n_in_band"]},
        "n_cases_beating_base_cost": None if base is None else sum(1 for r in rec.values() if r["cost"] < base["cost"]),
        "best_by_cost": [{"case": c, "cost": rec[c]["cost"], "n_in_band": rec[c]["n_in_band"]} for c in by_cost[:10]],
        "best_by_distance": [{"case": c, "distance": rec[c]["distance"], "n_in_band": rec[c]["n_in_band"]}
                             for c in by_dist[:10]],
        "top_n": a.top_n, "top_n_overlap_cost_vs_distance": len(set(top_cost) & set(top_dist)),
        "best_per_target": {n: {"case": c, "signed_relative_error": rec[c]["re"][n]} for n, c in best_per_target.items()},
        "parameter_positions": positions,
    }
    if a.block_size:
        summary["distinct_blocks_in_top_n_by_cost"] = len({(c - 1) // a.block_size for c in top_cost})
    (out / f"{a.label}_summary.json").write_text(json.dumps(summary, indent=1) + "\n")

    print(f"scored {len(rec)} cases on {K} targets ({cc['error_method']}, {cc['aggregation_method']}"
          + (f" over {len(in_cost)}, excluding {a.cost_exclude}" if a.cost_exclude else "") + f"); band: {band_src}")
    print(f"status: {status_counts}; completed but unscored: {unscored or 'none'}")
    print(f"targets met (0..{K}): {dist_counts}; all {K}: {dist_counts[K]}")
    if base is not None:
        print(f"base case {a.base_case}: cost {base['cost']:.4g}, {base['n_in_band']} in band; "
              f"{summary['n_cases_beating_base_cost']} cases beat its cost")
    print("best by cost:", ", ".join(f"{c} ({rec[c]['cost']:.4g}, {rec[c]['n_in_band']}/{K})" for c in by_cost[:5]))
    print(f"top {a.top_n}: by cost and by distance share {summary['top_n_overlap_cost_vs_distance']} cases")
    if positions is not None:
        e = positions["edge_parameters"]
        print(f"parameter positions over {selection}: {len(e)} of {len(prow)} at an edge "
              f"(within {a.edge_margin:g} of a bound in at least {a.edge_share:.0%} of them)"
              + (": " + ", ".join(f"{x['parameter']} ({x['bound']}, {x['share']:.0%})" for x in e[:8]) if e else ""))

    if not a.no_figure:
        counts = {"all_in_band": dist_counts[K], "unscored": sum(unscored.values()),
                  "not_completed": sum(v for k, v in status_counts.items() if k != "COMPLETED")}
        figure(out / f"{a.label}_signed_error_{len(rec)}cases_screening.png", scored, band, rec, base,
               by_cost[0], counts, a, inputs=[a.targets] + list(a.y))
        if positions is not None:
            positions_figure(out / f"{a.label}_parameter_positions_{len(chosen)}cases.png", prow, chosen, selection,
                             a.edge_margin, a.edge_share, a, inputs=[a.targets, a.design, a.problem] + list(a.y))
    return 0


if __name__ == "__main__":
    sys.exit(main())
