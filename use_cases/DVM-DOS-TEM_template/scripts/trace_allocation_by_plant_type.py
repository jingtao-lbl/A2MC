#!/usr/bin/env python3
"""Each arm's carbon by plant type and compartment at the scored record, with each type's yearly NPP and GPP.

WHAT IT IS FOR. A target that sums a compartment over several plant types (`pfts` in the targets file)
does not say WHICH type moved. This splits
the scored pools by plant type and compartment, and sets each type's production for the scored year
beside them, so a change in a scored pool can be traced to the type and the flux that carry it.

Everything is read through the DVM-DOS-TEM backend's own extractor and selection
(`extract_history_variables`, `select_group_series`), the path the scorer uses, so the sum over the
types a target names reproduces that target's scored value; the script checks that it does, each
type reduced as the scorer reduces the target (its `time` record or its `window` mean, on the target's own
tape), and refuses otherwise. The per-type table reads `--tape` (default `monthly_tr`).

OUTPUTS, in --outdir: `<prefix>_carbon_by_plant_type.csv` (one row per arm and plant type),
`<prefix>_target_check.csv` (each target's sum against the scorer's value), and, with --plot-type N,
`<prefix>_type<N>_pools_and_production.png`: that type's leaf, stem and root at the scored record
(left, log axis) and its GPP and NPP over the scored year (right), one group of bars per arm, saved
with its provenance stamp (tools/figure_provenance.py).

Usage (the case's site config sourced, from the repository root):
    python <stem>/trace_allocation_by_plant_type.py --run V0=<case dir> [--run V1=<case dir> ...] \\
        --targets "$A2MC_VALIDATION_TARGETS" --record <scored monthly record> \\
        --year-start <first monthly record of the scored year> [--types 1,2,3] [--plot-type N] --outdir <stem> --prefix <prefix>

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import importlib
import sys
from pathlib import Path

import numpy as np
import yaml

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models").is_dir() and (p / "tools").is_dir())
sys.path.insert(0, str(REPO))
importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402
from tools.model_evaluate_case import reduce_target  # noqa: E402

PARTS = ("leaf", "stem", "root")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", action="append", required=True, help="LABEL=<case directory>")
    ap.add_argument("--targets", required=True)
    ap.add_argument("--record", type=int, required=True, help="the scored monthly record (0-based)")
    ap.add_argument("--year-start", type=int, required=True, help="first monthly record of the scored year")
    ap.add_argument("--types", default=None,
                    help="comma-separated 1-based plant types to report (default: every type the VEGC targets name)")
    ap.add_argument("--tape", default="monthly_tr", help="the tape the per-type pools and production are read from")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--plot-type", type=int, default=None, help="draw this plant type's pools and production")
    ap.add_argument("--title", default=None, help="the figure's finding, as a sentence")
    a = ap.parse_args()

    targets = yaml.safe_load(open(a.targets))["targets"]
    if a.types:
        types = [int(s) for s in a.types.split(",")]
    else:
        types = sorted({int(p) for t in targets.values() if t.get("variable") == "VEGC"
                        for p in (t.get("pfts") or [t.get("pft")]) if p is not None})
    be = registry.get_model("dvmdostem")
    year = slice(a.year_start, a.year_start + 12)

    rows, checks = [], []
    for spec in a.run:
        label, _, path = spec.partition("=")
        case = Path(path)
        ex = be.extract_history_variables(case, ["VEGC", "NPP", "GPP"], tape=a.tape)
        for n in types:
            row = {"run": label, "plant_type": n}
            for part in PARTS:
                s = be.select_group_series(ex["VEGC"], {"variable": "VEGC", "pft": n, "compartment": part})
                row[f"{part}_c_at_record"] = round(float(s[a.record]), 3)
            for flux in ("NPP", "GPP"):
                s = be.select_group_series(ex[flux], {"variable": flux, "pft": n})
                row[f"{flux.lower()}_scored_year"] = round(float(np.nansum(s[year])), 3)
            rows.append(row)
        for name, t in targets.items():
            if t.get("variable") != "VEGC":
                continue
            exv = be.extract_history_variables(case, ["VEGC"], tape=t["tape"])
            scored = float(reduce_target(be, exv, t))
            # each type's share, reduced as the scorer reduces the target (its `time` record or its `window`
            # mean, on the target's own tape), so the sum over the types is checked on any target
            total = 0.0
            for n in t.get("pfts") or [t.get("pft")]:
                one = {k: v for k, v in t.items() if k not in ("pfts", "pft")}
                one["pft"] = int(n)
                total += float(reduce_target(be, exv, one))
            ok = abs(total - scored) <= 1e-6 * max(1.0, abs(scored))
            checks.append({"run": label, "target": name, "sum_over_types": round(total, 4),
                           "scored": round(scored, 4), "agree": ok})
            if not ok:
                raise SystemExit(f"{label} {name}: the sum over types {total} is not the scored value {scored}")

    a.outdir.mkdir(parents=True, exist_ok=True)
    for fname, data in ((f"{a.prefix}_carbon_by_plant_type.csv", rows), (f"{a.prefix}_target_check.csv", checks)):
        with open(a.outdir / fname, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print(f"wrote {a.prefix}_carbon_by_plant_type.csv and {a.prefix}_target_check.csv "
          f"({sum(c['agree'] for c in checks)} of {len(checks)} target sums agree with the scorer)")
    print(f"{'run':>4} {'type':>4} {'leaf':>9} {'stem':>9} {'root':>9} {'NPP yr':>9} {'GPP yr':>9}")
    for r in rows:
        print(f"{r['run']:>4} {r['plant_type']:>4} {r['leaf_c_at_record']:>9} {r['stem_c_at_record']:>9} "
              f"{r['root_c_at_record']:>9} {r['npp_scored_year']:>9} {r['gpp_scored_year']:>9}")
    if a.plot_type is not None:
        plot_type(a, [r for r in rows if r["plant_type"] == a.plot_type], checks)


def plot_type(a, rows, checks):
    """One plant type's pools at the scored record and its production over the scored year, per arm."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from tools.figure_provenance import save_figure
    plt.rcParams.update({"savefig.dpi": 135, "figure.constrained_layout.use": True, "font.size": 10,
                         "axes.titlesize": 11, "axes.labelsize": 10, "xtick.labelsize": 9,
                         "ytick.labelsize": 9, "legend.fontsize": 9})
    runs = [r["run"] for r in rows]
    x = np.arange(len(runs))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.4), gridspec_kw={"width_ratios": [1.5, 1]})
    colours = {"leaf": "#009E73", "stem": "#8C6D31", "root": "#CC79A7"}
    w = 0.26
    for k, part in enumerate(PARTS):
        vals = [r[f"{part}_c_at_record"] for r in rows]
        bars = ax1.bar(x + (k - 1) * w, vals, w, color=colours[part], label=part)
        for b, v in zip(bars, vals):
            ax1.text(b.get_x() + b.get_width() / 2, v * 1.08, f"{v:.0f}", ha="center", va="bottom", fontsize=7.5,
                     rotation=90)   # upright labels collide on adjacent bars of four digits
    ax1.set_yscale("log")
    ax1.set_ylim(5, max(r["stem_c_at_record"] for r in rows) * 6)
    ax1.set_xticks(x, runs)
    ax1.set_ylabel("carbon at the scored record (g C m-2, log)")
    ax1.set_title(f"(a) plant type {a.plot_type}: leaf, stem and root", loc="left")
    ax1.legend(loc="upper left", ncol=3, frameon=False)
    for k, (flux, colour) in enumerate((("gpp", "#0072B2"), ("npp", "#E69F00"))):
        vals = [r[f"{flux}_scored_year"] for r in rows]
        bars = ax2.bar(x + (k - 0.5) * 0.36, vals, 0.36, color=colour, label=flux.upper())
        for b, v in zip(bars, vals):
            ax2.text(b.get_x() + b.get_width() / 2, v + 2, f"{v:.0f}", ha="center", va="bottom", fontsize=7.5)
    ax2.set_xticks(x, runs)
    ax2.set_ylim(0, max(r["gpp_scored_year"] for r in rows) * 1.25)
    ax2.set_ylabel("over the scored year (g C m-2 yr-1)")
    ax2.set_title(f"(b) plant type {a.plot_type}: GPP and NPP", loc="left")
    ax2.legend(loc="upper right", ncol=2, frameon=False)
    # wrapped: a finding stated as a sentence is longer than one line of a 12-inch figure, and an unwrapped
    # suptitle runs off both edges
    import textwrap
    fig.suptitle("\n".join(textwrap.wrap(a.title or f"plant type {a.plot_type} per arm", 125)), fontsize=12)
    png = a.outdir / f"{a.prefix}_type{a.plot_type}_pools_and_production.png"
    save_figure(fig, png, args=vars(a), inputs=[a.targets] + [s.partition("=")[2] for s in a.run],
                data=[str(a.outdir / f"{a.prefix}_carbon_by_plant_type.csv")])
    print(f"wrote {png}")


if __name__ == "__main__":
    main()
