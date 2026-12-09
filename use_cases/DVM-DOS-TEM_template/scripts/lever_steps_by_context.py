#!/usr/bin/env python3
"""One parameter's Morris steps on one target, listed with the values of other parameters at each step, and the rank correlation of the step's effect with each of them: whether a lever's strength depends on where in the design it is moved.

WHAT IT DOES. Reads `morris_step_effects.py`'s step table in this folder (one row per step and target: the two
cases, the parameter's two values, the target's two values and the effect), the design matrix (case N is row N - 1)
and its SALib problem file. For `--param` and `--target`, lists each step by the parameter's lower value with the
effect (`--effect`: `dln_y_per_dx` per unit, or `dln_y_per_dln_x` per unit of ln), the effect of the same step on
`--also` targets, and the `--context` parameters' values at the step's first case; then the Spearman rank correlation
over the steps between the effect and each context parameter, with its p-value. A Morris design puts each parameter on
a few levels, so context values tie across steps; tied values share their average rank (scipy.stats.spearmanr), or
the correlation would depend on the order the steps are listed in.

Writes `<prefix>.txt` in `--out-dir`, by default beside this script (the phase's copy).

Run (from the repository root):
    python <stem>/lever_steps_by_context.py --steps <stem>/<prefix>_lever_steps.csv --design <matrix> \\
        --problem <problem> --param <parameter> --target <target> [--also <target> ...] \\
        --effect dln_y_per_dx --context <parameter> [<parameter> ...] --prefix <prefix> [--out-dir <stem>]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from morris_step_effects import problem_names  # noqa: E402


def spearman(x, y):
    """Spearman's rho and its p-value, tied values given their average rank."""
    r = spearmanr(x, y)
    return f"{float(r.statistic):+.3f} (p {float(r.pvalue):.3f})"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--steps", required=True, type=Path)
    ap.add_argument("--design", required=True, type=Path)
    ap.add_argument("--problem", required=True, type=Path)
    ap.add_argument("--param", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--also", nargs="*", default=[])
    ap.add_argument("--effect", choices=("dln_y_per_dx", "dln_y_per_dln_x"), required=True)
    ap.add_argument("--context", nargs="+", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--out-dir", type=Path, default=HERE)
    a = ap.parse_args()

    names = problem_names(a.problem)
    X = np.atleast_2d(np.loadtxt(a.design))
    by = {}
    for r in csv.DictReader(open(a.steps)):
        if r["parameter"] == a.param:
            by.setdefault((int(r["case_a"]), int(r["case_b"])), {})[r["target"]] = r
    steps = []
    for (ca, cb), d in by.items():
        if a.target not in d:
            continue
        s = d[a.target]
        xa, xb = float(s["x_a"]), float(s["x_b"])
        ya, yb = float(s["y_a"]), float(s["y_b"])
        ctx = [float(X[ca - 1][names.index(p)]) for p in a.context]
        also = [float(d[t][a.effect]) if t in d and d[t][a.effect] != "" else float("nan") for t in a.also]
        steps.append((min(xa, xb), max(xa, xb), ca, cb, ya if xa < xb else yb, float(s[a.effect]), also, ctx))
    steps.sort()
    L = [f"{a.param} steps on {a.target} ({len(steps)}), effect {a.effect}, by the parameter's lower value; "
         f"context at the step's first case",
         f"{'from':>9} {'to':>9} {'case_a':>6} {'case_b':>6} {a.target[:14] + ' at lower':>24} {'effect':>9} "
         + " ".join(f"{t[:18]:>18}" for t in a.also) + " " + " ".join(f"{p:>12}" for p in a.context)]
    for lo, hi, ca, cb, ylo, e, also, ctx in steps:
        L.append(f"{lo:9.4f} {hi:9.4f} {ca:>6} {cb:>6} {ylo:24.2f} {e:+9.4f} "
                 + " ".join(f"{v:+18.4f}" for v in also) + " " + " ".join(f"{v:12.6g}" for v in ctx))
    eff = np.array([s[5] for s in steps])
    L.append(f"median effect {np.median(eff):+.4f}, quartiles {np.percentile(eff, 25):+.4f} to {np.percentile(eff, 75):+.4f}")
    for k, p in enumerate(a.context):
        L.append(f"Spearman rank correlation of the effect with {p} at the step: {spearman(eff, np.array([s[7][k] for s in steps]))}")
    L.append(f"Spearman rank correlation of the effect with {a.target} at the lower value: "
             f"{spearman(eff, np.array([s[4] for s in steps]))}")
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir / f"{a.prefix}.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
