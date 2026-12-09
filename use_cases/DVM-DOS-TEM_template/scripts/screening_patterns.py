#!/usr/bin/env python3
"""The trade-offs between a screened ensemble's targets: how the targets' errors move together across all cases, how many cases meet each pair of targets at once, the signed errors of the leading cases, their miss patterns, and the parameters that separate them from the rest.

The leaders are also grouped by the set of targets they miss, one named case per pattern, and with `--design` and
`--problem` each parameter's rank-biserial separation of the leaders from the rest of the scored cases is reported
(+1: every leader above every other case), with the leaders' 10th to 90th percentile and, with `--base NAME=VALUE`,
where a base run's value sits among the leaders. A leader above or below the band is read from the ranking's own
in-band flag, so the tolerance is the one the screen applied.

Reads the ranked table `tools/screen_model_ensemble.py` wrote (`<label>_ranked.csv`: per case the
relative error `re_<target>` = simulated / observed - 1 and the in-band flag `in_band_<target>`) and
a list of leading cases. Writes, in `--out-dir` (by default beside itself):

  screening_patterns_target_correlation.csv   Spearman rank correlation of ln(simulated / observed)
                                              between every pair of targets, over all scored cases
  screening_patterns_pairs_in_band.csv        for every pair of targets, the cases with both in band
  screening_patterns_leaders.csv              the leading cases' signed relative errors per target
  screening_patterns_miss_patterns.csv        the leaders grouped by the set of targets they miss
  screening_patterns_separation.csv           with --design: each parameter's separation of leaders from the rest
and prints them.

Run (from the repository root):
    python <this file> --ranked <stem>/<label>_ranked.csv --leaders <a list of leading cases, one per line> \\
        [--design <morris matrix> --problem <salib problem> --base <parameter>=<base value> --show <parameter>] [--out-dir <stem>]

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from morris_step_effects import problem_names  # noqa: E402


def rankdata(a):
    order = np.argsort(a, kind="mergesort")
    r = np.empty(len(a), dtype=float)
    r[order] = np.arange(1, len(a) + 1)
    vals, inv, cnt = np.unique(a, return_inverse=True, return_counts=True)
    sums = np.zeros(len(vals))
    np.add.at(sums, inv, r)
    return (sums / cnt)[inv]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ranked", required=True, type=Path)
    ap.add_argument("--leaders", required=True, type=Path)
    ap.add_argument("--out-dir", type=Path, default=HERE)
    ap.add_argument("--design", type=Path, default=None, help="the design matrix, case N = row N-1")
    ap.add_argument("--problem", type=Path, default=None, help="the SALib problem file of that design")
    ap.add_argument("--base", action="append", default=[], help="NAME=VALUE, a base run's value of a parameter")
    ap.add_argument("--show", action="append", default=[], help="a parameter to report whatever its rank")
    ap.add_argument("--top-separation", type=int, default=10)
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.ranked)))
    names = [k[3:] for k in rows[0] if k.startswith("re_")]
    re = np.array([[float(r[f"re_{n}"]) for n in names] for r in rows])
    band = np.array([[int(r[f"in_band_{n}"]) for n in names] for r in rows])
    case = np.array([int(r["case"]) for r in rows])
    lr = np.log(np.maximum(1.0 + re, 0.01))
    n = len(names)

    ranks = np.column_stack([rankdata(lr[:, j]) for j in range(n)])
    rho = np.corrcoef(ranks, rowvar=False)
    with open(a.out_dir / "screening_patterns_target_correlation.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["target"] + names)
        for i in range(n):
            w.writerow([names[i]] + [f"{rho[i, j]:.3f}" for j in range(n)])

    with open(a.out_dir / "screening_patterns_pairs_in_band.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["target_a", "target_b", "cases_a_in_band", "cases_b_in_band", "cases_both_in_band"])
        for i in range(n):
            for j in range(i + 1, n):
                w.writerow([names[i], names[j], int(band[:, i].sum()), int(band[:, j].sum()),
                            int((band[:, i] & band[:, j]).sum())])

    leaders = [int(l.split()[0]) for l in a.leaders.read_text().splitlines() if l.strip() and not l.startswith("#")]
    pos = {c: k for k, c in enumerate(case)}
    with open(a.out_dir / "screening_patterns_leaders.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "cost", "n_in_band"] + [f"re_{x}" for x in names])
        for c in leaders:
            r = rows[pos[c]]
            w.writerow([c, f"{float(r['cost']):.4f}", r["n_in_band"]] + [f"{re[pos[c], j]:+.3f}" for j in range(n)])

    print(f"# {len(rows)} scored cases of {a.ranked.name}")
    print("Spearman rank correlation of ln(simulated / observed) between targets:")
    print("  " + " ".join(f"{x[:12]:>12}" for x in names))
    for i in range(n):
        print(f"  {names[i][:20]:<20} " + " ".join(f"{rho[i, j]:>+12.3f}" for j in range(n)))
    print("cases with both targets in band (pairs with at least one case):")
    for i in range(n):
        for j in range(i + 1, n):
            both = int((band[:, i] & band[:, j]).sum())
            print(f"  {names[i]} & {names[j]}: {both} (of {int(band[:, i].sum())} and {int(band[:, j].sum())})")
    lead = np.array([re[pos[c]] for c in leaders])
    out = np.array([band[pos[c]] for c in leaders]) == 0          # out of band, by the screen's own flag
    print(f"the {len(leaders)} leading cases, signed relative error per target: median, and how many are above / below the band")
    for j, x in enumerate(names):
        print(f"  {x}: median {np.median(lead[:, j]):+.3f}; above the band: {int((out[:, j] & (lead[:, j] > 0)).sum())}, "
              f"below it: {int((out[:, j] & (lead[:, j] < 0)).sum())}")

    # the leaders by the set of targets they miss, best case first within each pattern
    groups = defaultdict(list)
    for c in leaders:
        missed = tuple(x for j, x in enumerate(names) if not band[pos[c], j])
        groups[missed].append(c)
    with open(a.out_dir / "screening_patterns_miss_patterns.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["n_leaders", "targets_missed", "example_case", "example_cost"] + [f"example_re_{x}" for x in names])
        print(f"the {len(leaders)} leading cases by the targets they miss (pattern: leaders; example case and its signed errors):")
        for missed, cs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            c = cs[0]
            w.writerow([len(cs), " ".join(missed) or "none", c, f"{float(rows[pos[c]]['cost']):.4f}"]
                       + [f"{re[pos[c], j]:+.3f}" for j in range(n)])
            print(f"  misses {', '.join(missed) or 'none'}: {len(cs)}; case {c} (cost {float(rows[pos[c]]['cost']):.4f}): "
                  + ", ".join(f"{x} {re[pos[c], j]:+.3f}" for j, x in enumerate(names)))

    if a.design and a.problem:
        pnames = problem_names(a.problem)
        X = np.atleast_2d(np.loadtxt(a.design))
        xs = np.array([X[c - 1] for c in case])
        is_lead = np.isin(case, leaders)
        n1, n2 = int(is_lead.sum()), int((~is_lead).sum())
        base = {k: float(v) for k, v in (b.split("=", 1) for b in a.base)}
        sep = []
        for j, p in enumerate(pnames):
            r = rankdata(xs[:, j])
            u = r[is_lead].sum() - n1 * (n1 + 1) / 2
            rb = 2 * u / (n1 * n2) - 1
            p10, p90 = np.percentile(xs[is_lead, j], [10, 90])
            pct = (float(np.mean(xs[is_lead, j] <= base[p]) * 100) if p in base else None)
            sep.append((p, rb, p10, p90, pct))
        sep.sort(key=lambda t: -abs(t[1]))
        with open(a.out_dir / "screening_patterns_separation.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["parameter", "rank_biserial_leaders_vs_rest", "leaders_p10", "leaders_p90", "base_value",
                        "base_percentile_among_leaders"])
            for p, rb, p10, p90, pct in sep:
                w.writerow([p, f"{rb:+.3f}", f"{p10:.6g}", f"{p90:.6g}", base.get(p, ""), "" if pct is None else f"{pct:.0f}"])
        print(f"separation of the {n1} leaders from the other {n2} scored cases, rank-biserial (top {a.top_separation}):")
        shown = sep[:a.top_separation] + [t for t in sep[a.top_separation:] if t[0] in a.show]
        for p, rb, p10, p90, pct in shown:
            rank = [t[0] for t in sep].index(p) + 1
            extra = f"; base {base[p]:.6g} at the leaders' {pct:.0f}th percentile" if pct is not None else ""
            print(f"  {rank:3d} {p:16} {rb:+.3f}  leaders p10 {p10:.6g} to p90 {p90:.6g}{extra}")


if __name__ == "__main__":
    main()
