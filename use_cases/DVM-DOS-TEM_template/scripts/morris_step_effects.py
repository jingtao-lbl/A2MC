#!/usr/bin/env python3
"""Each named parameter's effect on each named target along the round's own Morris steps, as a change in ln(target) per change in the parameter, with an optional projection and figure.

WHAT IT IS FOR. A Morris trajectory's consecutive rows differ in one parameter, so each such pair
of cases is a controlled single-parameter experiment the round has already run. For a positive
parameter (an allocation share, a rate) the useful measure is the elasticity d ln(y) / d ln(x);
for a parameter entering an exponent (a respiration intercept krb) it is d ln(y) / d x. This reads
the design, the problem file (parameter order) and the round's scored table, finds every step of
each named parameter, and reports both measures per step and their median and quartiles.

INPUTS. --matrix (the design the ensemble was materialized from, one row per case, case N on row
N-1), --problem (the SALib problem file, whose numbered list gives the column order), --y (the
round's scored table with a `case` column), --params, --targets.

OUTPUTS, in --outdir: `<prefix>_lever_steps.csv` (one row per step and target) and
`<prefix>_lever_steps_summary.txt` (per parameter and target: steps, median and quartiles). With
--project-target, --project-from and one or more --move PARAM=FROM:TO, also `<prefix>_projection.txt`:
the target after those moves by the steps' median effects, and by their quartiles, each move applied
as an elasticity (ln x) for a positive parameter and as a slope (x) otherwise. A projection carries
the steps' regime: it is a reading of the round's own steps, not a prediction for a state the round
never sampled. With --plot, also `<prefix>_lever_steps.png`: one panel per parameter and target, each
step's change in ln(target) against its change in the parameter (ln x for a positive one), the
median effect drawn as a line through the origin, saved with its provenance stamp.

Run (site config sourced, from the repository root, on a copy in the phase's stem folder):
    python <stem>/morris_step_effects.py --matrix "$A2MC_ENSEMBLE_MATRIX_FILE" --problem "$A2MC_SALIB_PROBLEM_FILE" \
        --y <Phase 1 stem>/<the round's Y matrix>.csv --params <parameter> [<parameter> ...] \
        --targets <target> [<target> ...] --outdir <stem> --prefix <prefix> [--plot]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import numpy as np


def problem_names(path: Path):
    """The parameter names in column order, from the problem file's first numbered list."""
    names = []
    for line in path.read_text().splitlines():
        m = re.match(r"^\s*(\d+)\.\s+(\S+)\s*$", line)
        if m:
            if int(m.group(1)) != len(names) + 1:
                break
            names.append(m.group(2))
    return names


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--matrix", required=True, type=Path)
    ap.add_argument("--problem", required=True, type=Path)
    ap.add_argument("--y", required=True, type=Path)
    ap.add_argument("--params", nargs="+", required=True)
    ap.add_argument("--targets", nargs="+", required=True)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--project-target", default=None)
    ap.add_argument("--project-from", type=float, default=None, help="the target's starting value")
    ap.add_argument("--move", action="append", default=[], help="PARAM=FROM:TO")
    ap.add_argument("--plot", action="store_true", help="draw the steps per parameter and target")
    ap.add_argument("--title", default=None, help="the figure's finding, as a sentence")
    a = ap.parse_args()

    names = problem_names(a.problem)
    design = np.loadtxt(a.matrix)
    if design.shape[1] != len(names):
        raise SystemExit(f"{a.matrix} has {design.shape[1]} columns, {a.problem} lists {len(names)} parameters")
    ys = {}
    for r in csv.DictReader(open(a.y)):
        if r.get("status", "COMPLETED") == "COMPLETED":
            ys[int(r["case"])] = {t: float(r[t]) for t in a.targets}

    rows, summary = [], []
    for p in a.params:
        j = names.index(p)
        for i in range(len(design) - 1):
            d = design[i + 1] - design[i]
            moved = np.flatnonzero(np.abs(d) > 1e-12 * np.maximum(1.0, np.abs(design[i])))
            if list(moved) != [j]:
                continue
            c_lo, c_hi = i + 1, i + 2          # case N is design row N-1
            if c_lo not in ys or c_hi not in ys:
                continue
            x0, x1 = design[i, j], design[i + 1, j]
            for t in a.targets:
                y0, y1 = ys[c_lo][t], ys[c_hi][t]
                if y0 <= 0 or y1 <= 0:
                    continue
                dln = np.log(y1 / y0)
                rows.append({"parameter": p, "target": t, "case_a": c_lo, "case_b": c_hi, "x_a": x0, "x_b": x1,
                             "y_a": round(y0, 4), "y_b": round(y1, 4),
                             "dln_y_per_dln_x": round(dln / np.log(x1 / x0), 4) if x0 > 0 and x1 > 0 else "",
                             "dln_y_per_dx": round(dln / (x1 - x0), 4)})
        for t in a.targets:
            sel = [r for r in rows if r["parameter"] == p and r["target"] == t]
            for key in ("dln_y_per_dln_x", "dln_y_per_dx"):
                v = np.array([r[key] for r in sel if r[key] != ""], float)
                if v.size:
                    q1, med, q3 = np.percentile(v, [25, 50, 75])
                    summary.append(f"{p:12} {t:22} {key:16} steps {v.size:3d}  median {med:+9.4f}  quartiles {q1:+9.4f} to {q3:+9.4f}")

    a.outdir.mkdir(parents=True, exist_ok=True)
    with open(a.outdir / f"{a.prefix}_lever_steps.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (a.outdir / f"{a.prefix}_lever_steps_summary.txt").write_text("\n".join(summary) + "\n")
    print("\n".join(summary))
    if a.project_target and a.move:
        project(a, rows)
    if a.plot:
        plot(a, rows)


def project(a, rows):
    """The target after the --move list, by the steps' median and quartile effects."""
    out = [f"projection of {a.project_target} from {a.project_from} by the round's own Morris steps"]
    total = {"q1": 0.0, "median": 0.0, "q3": 0.0}
    for mv in a.move:
        p, _, rng = mv.partition("=")
        x0, x1 = (float(v) for v in rng.split(":"))
        positive = x0 > 0 and x1 > 0
        key = "dln_y_per_dln_x" if positive else "dln_y_per_dx"
        v = np.array([r[key] for r in rows if r["parameter"] == p and r["target"] == a.project_target and r[key] != ""], float)
        q1, med, q3 = np.percentile(v, [25, 50, 75])
        dx = np.log(x1 / x0) if positive else (x1 - x0)
        parts = {"q1": q1 * dx, "median": med * dx, "q3": q3 * dx}
        for k in total:
            total[k] += parts[k]
        out.append(f"  {p} {x0} -> {x1}: d{'ln ' if positive else ''}x {dx:+.4f}; ln change {parts['median']:+.4f} "
                   f"(quartile effects {parts['q1']:+.4f}, {parts['q3']:+.4f}); factor {np.exp(parts['median']):.4f}")
    lo, hi = sorted([total["q1"], total["q3"]])
    out.append(f"  all moves: factor {np.exp(total['median']):.4f} (quartile effects {np.exp(lo):.4f} to {np.exp(hi):.4f}); "
               f"{a.project_target} {a.project_from * np.exp(total['median']):.2f} "
               f"({a.project_from * np.exp(lo):.2f} to {a.project_from * np.exp(hi):.2f})")
    (a.outdir / f"{a.prefix}_projection.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out))


def plot(a, rows):
    """Each step's change in ln(target) against its change in the parameter, one panel per pair."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    REPO = next(p for p in Path(__file__).resolve().parents if (p / "models").is_dir() and (p / "tools").is_dir())
    import sys
    sys.path.insert(0, str(REPO))
    from tools.figure_provenance import save_figure
    plt.rcParams.update({"savefig.dpi": 135, "figure.constrained_layout.use": True, "font.size": 10,
                         "axes.titlesize": 10, "axes.labelsize": 9.5, "xtick.labelsize": 9, "ytick.labelsize": 9})
    import textwrap
    width = max(8.0, 3.4 * len(a.params))
    fig, axes = plt.subplots(len(a.targets), len(a.params), figsize=(width, 2.9 * len(a.targets)), squeeze=False)
    for i, t in enumerate(a.targets):
        for j, p in enumerate(a.params):
            ax = axes[i][j]
            sel = [r for r in rows if r["parameter"] == p and r["target"] == t]
            positive = all(r["dln_y_per_dln_x"] != "" for r in sel)
            xs = [np.log(r["x_b"] / r["x_a"]) if positive else (r["x_b"] - r["x_a"]) for r in sel]
            ys = [np.log(r["y_b"] / r["y_a"]) for r in sel]
            key = "dln_y_per_dln_x" if positive else "dln_y_per_dx"
            med = float(np.median([r[key] for r in sel])) if sel else 0.0
            ax.axhline(0, color="0.7", lw=0.8)
            ax.scatter(xs, ys, s=22, color="#0072B2", zorder=3)
            if xs:
                xx = np.array([min(xs + [0]), max(xs + [0])])
                ax.plot(xx, med * xx, color="#D55E00", lw=1.4)
            ax.set_title(f"{p} on {t}\nmedian {med:+.3f}", loc="left")   # in the title, not a legend over the steps
            ax.set_xlabel(f"change in {'ln ' if positive else ''}{p}")
            ax.set_ylabel(f"change in ln {t}" if j == 0 else "")
    fig.suptitle(textwrap.fill(a.title or "Morris steps: each step's effect on each target", int(width * 11)), fontsize=11)
    png = a.outdir / f"{a.prefix}_lever_steps.png"
    save_figure(fig, png, args=vars(a), inputs=[str(a.matrix), str(a.problem), str(a.y)],
                data=[str(a.outdir / f"{a.prefix}_lever_steps.csv")])
    print(f"wrote {png}")


if __name__ == "__main__":
    main()
