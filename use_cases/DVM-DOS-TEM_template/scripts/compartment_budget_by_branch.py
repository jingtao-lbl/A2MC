#!/usr/bin/env python3
"""One plant type's leaf, stem or root carbon month by month in DVM-DOS-TEM runs, split by the allocation branch the model took that month: how much the compartment gained in months whose GPP covered the whole plant's maintenance respiration, and how much it gained or lost in months whose respiration exceeded GPP.

WHAT IT DOES. For each run, reads the plant type's compartment carbon, GPP and NPP on a monthly tape through the
model backend (`extract_history_variables`, `select_group_series`), and the compartment's litterfall fraction
`cfall(i)` from the run's own `parameters/cmt_calparbgc.txt` block for its community type (i = 0 leaf, 1 stem,
2 root). The model takes one of two branches each month (src/Vegetation_Bgc.cpp:395-460 at a0d37bcb). When the whole
plant's maintenance respiration is above GPP (`:398`), each compartment gets its share of GPP by `cpart` less ITS OWN
respiration (`:414`), so the type's NPP is at or below zero that month. Otherwise (`:424`) the leaf is served first
(`:431`) and stem and root split what GPP leaves after the WHOLE plant's respiration and the leaf's growth (`:441`,
`:456`), and NPP is above zero. So the sign of the type's monthly NPP names the branch. The pool is updated by
NPP less litterfall, cfall(i) * C (`:483`, `:747`), so the compartment's NPP in a month is its change plus its
litterfall; the script sums that per branch and per year. A stem respiration rise reaches the root only in the
second branch, through the shared remainder; in the first it reaches only the stem.

The litterfall is taken as cfall(i) times the previous month's pool, as `compartment_seasonal_budget.py` takes it, an approximation of the
model's integrated litterfall; it moves only how a month's NPP is split between change and litterfall, and the
yearly litterfall is printed so its size beside the branch sums can be read.

Writes, in `--outdir`: `<prefix>.txt`, `<prefix>.csv` (one row per run and month) and `<prefix>.png` (the yearly
input in each branch per run).

Run (site config sourced, from the repository root):
    python <stem>/compartment_budget_by_branch.py --run V0=<case dir> [--run V1=<case dir> ...] \\
        --compartment <leaf|stem|root> --type <plant type> --cmt <community type> --first-year <year> \\
        --last-year <year> --stage-start <the tape's first calendar year> [--series V0,V1] [--detail-last-year <year>] \\
        --outdir <stem> --prefix <prefix>

Its sibling `compartment_seasonal_budget.py` reads the same compartment's months with no GPP against the model's
temperature factor and projects a respiration rise; this one splits every month by the allocation branch.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import json
import importlib
import sys
import textwrap
from pathlib import Path

import numpy as np

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models").is_dir() and (p / "tools").is_dir())
sys.path.insert(0, str(REPO))
importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402
from models.dvmdostem.parameter_parser import read_blocks  # noqa: E402

INDEX = {"leaf": 0, "stem": 1, "root": 2}
COLOURS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#000000", "#E69F00"]


def constants(case: Path, cmt: int, n: int, i: int):
    # rows of the whole community type (one value, e.g. micbnup and the kdc rates) have no column n; only the
    # plant-type rows, which carry every value read here, are indexed
    cal = {p.name: p.values[n] for p in read_blocks(case / "parameters" / "cmt_calparbgc.txt")[cmt]["params"]
           if len(p.values) > n}
    veg = {p.name: p.values[n] for p in read_blocks(case / "parameters" / "cmt_bgcvegetation.txt")[cmt]["params"]
           if len(p.values) > n}
    return cal[f"cfall({i})"], cal["kra"], cal[f"krb({i})"], [veg[f"raq10a{k}"] for k in range(4)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", action="append", required=True, help="LABEL=<case directory>")
    ap.add_argument("--compartment", choices=list(INDEX), required=True)
    ap.add_argument("--type", type=int, required=True, help="the 1-based plant type")
    ap.add_argument("--cmt", type=int, required=True, help="the community type whose parameter block the runs use")
    ap.add_argument("--tape", default="monthly_tr")
    ap.add_argument("--stage-start", type=int, required=True, help="calendar year of the tape's first record")
    ap.add_argument("--first-year", type=int, required=True)
    ap.add_argument("--last-year", type=int, required=True)
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--title", default=None)
    ap.add_argument("--series", default=None, help="labels drawn month by month in panel a, comma-separated (default: the first six)")
    ap.add_argument("--detail-last-year", type=int, default=None,
                    help="last of the three years panel a draws month by month (default: --last-year); income can be "
                         "episodic, and the window's last three years need not show it")
    a = ap.parse_args()
    if a.detail_last_year is not None and not a.first_year + 2 <= a.detail_last_year <= a.last_year:
        sys.exit(f"--detail-last-year {a.detail_last_year} is outside {a.first_year + 2}-{a.last_year}")

    be = registry.get_model("dvmdostem")
    n, i = a.type - 1, INDEX[a.compartment]
    lo_rec, hi_rec = (a.first_year - a.stage_start) * 12, (a.last_year - a.stage_start + 1) * 12
    rows, L, budget = [], [], {}
    for spec in a.run:
        label, _, path = spec.partition("=")
        case = Path(path)
        ex = be.extract_history_variables(case, ["VEGC", "GPP", "NPP"], tape=a.tape)
        pool = np.asarray(be.select_group_series(ex["VEGC"], {"variable": "VEGC", "pft": a.type, "compartment": a.compartment}), float)
        gpp = np.asarray(be.select_group_series(ex["GPP"], {"variable": "GPP", "pft": a.type}), float)
        npp = np.asarray(be.select_group_series(ex["NPP"], {"variable": "NPP", "pft": a.type}), float)
        cfall = constants(case, a.cmt, n, i)[0]
        ya, yb, yl, na, gpa, gpb, npa, npb, actual = ([] for _ in range(9))
        for yr0 in range(lo_rec, hi_rec, 12):
            s = dict(a=0.0, b=0.0, l=0.0, n=0, ga=0.0, gb=0.0, pa=0.0, pb=0.0)
            for m in range(yr0, yr0 + 12):
                c_prev, d_c = pool[m - 1], pool[m] - pool[m - 1]
                litter = cfall * c_prev
                second = npp[m] > 0.0          # GPP covered the whole plant's respiration (src/Vegetation_Bgc.cpp:424)
                gain = d_c + litter
                rows.append({"run": label, "record": m, "year": a.stage_start + m // 12, "month": m % 12 + 1,
                             "gpp": round(gpp[m], 6), "npp": round(npp[m], 6), a.compartment: round(pool[m], 4),
                             "change": round(d_c, 6), "litterfall": round(litter, 6),
                             "branch": "remainder_shared" if second else "respiration_above_gpp",
                             "compartment_npp": round(gain, 6)})
                s["l"] += litter
                if second:
                    s["a"] += gain; s["n"] += 1; s["ga"] += gpp[m]; s["pa"] += npp[m]
                else:
                    s["b"] += gain; s["gb"] += gpp[m]; s["pb"] += npp[m]
            ya.append(s["a"]); yb.append(s["b"]); yl.append(s["l"]); na.append(s["n"])
            gpa.append(s["ga"]); gpb.append(s["gb"]); npa.append(s["pa"]); npb.append(s["pb"])
            actual.append(pool[yr0 + 11] - pool[yr0 - 1])
        A, B, Lf = float(np.mean(ya)), float(np.mean(yb)), float(np.mean(yl))
        budget[label] = {"input_shared_remainder": A, "balance_respiration_above_gpp": B, "litterfall": Lf,
                         "months_shared_remainder": float(np.mean(na)), "type_gpp_shared": float(np.mean(gpa)),
                         "type_gpp_respiration_above": float(np.mean(gpb)), "type_npp_shared": float(np.mean(npa)),
                         "type_npp_respiration_above": float(np.mean(npb))}
        L.append(f"{label}: {a.compartment} of type {a.type}, {a.first_year}-{a.last_year}, means per year; cfall({i}) {cfall:.8g} "
                 f"from {case.name}/parameters")
        L.append(f"   months whose GPP covered the plant's respiration (type NPP > 0): {min(na)} to {max(na)} a year; type GPP "
                 f"{np.mean(gpa):.4f} in them and {np.mean(gpb):.4f} in the others; type NPP {np.mean(npa):.4f} and {np.mean(npb):.4f}")
        L.append(f"   {a.compartment} NPP (change plus litterfall): {A:.4f} in the shared-remainder months, {B:+.4f} in the others; "
                 f"litterfall {Lf:.4f}; the pool's yearly change {np.mean(actual):+.4f}")
        L.append(f"   {a.compartment} at {a.last_year}-12: {pool[hi_rec - 1]:.4f} g C m-2")

    a.outdir.mkdir(parents=True, exist_ok=True)
    with open(a.outdir / f"{a.prefix}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (a.outdir / f"{a.prefix}.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    (a.outdir / f"{a.prefix}.json").write_text(json.dumps(budget, indent=1) + "\n")
    plot(a, rows, budget, i)


def plot(a, rows, budget, i):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from tools.figure_provenance import save_figure
    plt.rcParams.update({
        "savefig.dpi": 200, "figure.constrained_layout.use": True,
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8, "legend.frameon": False,
    })
    labels = [s.split("=", 1)[0] for s in a.run]
    drawn = [s.strip() for s in a.series.split(",")] if a.series else labels[:6]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 3.9), width_ratios=[1.3, 1])
    last = a.detail_last_year if a.detail_last_year is not None else a.last_year
    shown = range(last - 2, last + 1)
    for k, label in enumerate(drawn):
        sel = [r for r in rows if r["run"] == label and r["year"] in shown]
        ax1.plot([r["year"] + (r["month"] - 0.5) / 12 for r in sel], [r["compartment_npp"] for r in sel],
                 color=COLOURS[k % len(COLOURS)], lw=1.0, label=label)
    for r in (r for r in rows if r["run"] == drawn[0] and r["year"] in shown and r["branch"] != "remainder_shared"):
        ax1.axvspan(r["year"] + (r["month"] - 1) / 12, r["year"] + r["month"] / 12, color="#BBBBBB", alpha=0.35, lw=0)
    ax1.axhline(0, color="black", lw=0.6)
    ax1.set_xlabel(f"calendar year (grey: {drawn[0]}'s months with respiration above GPP)")
    ax1.set_ylabel(f"{a.compartment} NPP, change plus litterfall (g C m$^{{-2}}$ month$^{{-1}}$)")
    # below the axis, as panel b's: a legend inside panel a sits on the series, which span the whole width
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=min(5, len(drawn)), fontsize=7.5)
    ax1.set_title("a", loc="left", fontsize=11, fontweight="bold")     # a title cannot collide with the y label
    x = np.arange(len(labels))
    A = [budget[l]["input_shared_remainder"] for l in labels]
    B = [budget[l]["balance_respiration_above_gpp"] for l in labels]
    ax2.bar(x - 0.2, A, 0.4, color="#009E73", label="months GPP covers respiration (shared remainder)")
    ax2.bar(x + 0.2, B, 0.4, color="#D55E00", label="months respiration exceeds GPP (own share less own respiration)")
    ax2.axhline(0, color="black", lw=0.6)
    ax2.set_xticks(x, labels, rotation=45 if len(labels) > 6 else 0, ha="right" if len(labels) > 6 else "center")
    ax2.set_ylabel(f"{a.compartment} NPP per year\n(g C m$^{{-2}}$, {a.first_year}-{a.last_year} mean)")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22 if len(labels) > 6 else -0.12), fontsize=7.5)
    ax2.set_title("b", loc="left", fontsize=11, fontweight="bold")
    fig.suptitle("\n".join(textwrap.wrap(a.title or f"plant type {a.type}'s {a.compartment} by allocation branch", 110)), fontsize=10)
    save_figure(fig, a.outdir / f"{a.prefix}.png", args=a, inputs=[s.split("=", 1)[1] for s in a.run],
                data=[a.outdir / f"{a.prefix}.csv", a.outdir / f"{a.prefix}.json"])


if __name__ == "__main__":
    main()
