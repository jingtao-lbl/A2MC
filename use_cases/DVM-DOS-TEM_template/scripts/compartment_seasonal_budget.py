#!/usr/bin/env python3
"""One plant type's leaf, stem or root carbon month by month in DVM-DOS-TEM runs: how much of the compartment's loss is its own maintenance respiration, paid from the pool in months with no GPP, checked against the model's temperature factor.

WHAT IT DOES. For each run, reads the plant type's compartment carbon and GPP on a monthly tape through the model
backend (`extract_history_variables`, `select_group_series`), and the compartment's constants from the run's own
`parameters/cmt_calparbgc.txt` block for its community type: the litterfall fraction `cfall(i)`, and `kra` and
`krb(i)`, which set the maintenance-respiration constant kr = exp(kra * C + krb(i)) (src/Vegetation_Bgc.cpp:952-958),
i = 0 leaf, 1 stem, 2 root. In a month whose GPP is zero, maintenance respiration exceeds GPP, so the model gives each
compartment its share of GPP less its own respiration (src/Vegetation_Bgc.cpp:398, :414): the pool falls by its
respiration plus its litterfall, cfall(i) * C (:483, :747). So in those months the respiration is the pool's fall less
the litterfall, and its rate per unit of kr is the model's temperature factor. With `--climate`, the script also
computes that factor as the model does, q10 ** (tair / 10) with q10 = raq10a0 + raq10a1 tair + raq10a2 tair**2 +
raq10a3 tair**3 (src/Vegetation_Bgc.cpp:962-970, called with the air temperature at :221), from the month's air
temperature and the coefficients in the run's `cmt_bgcvegetation.txt`; their ratio is one when the route and the
litterfall term are both right. A month with GPP above zero can also be such a month (respiration above a small GPP);
the script cannot tell, so its zero-GPP months are a lower bound on them.

With `--observed` and `--at-record LABEL=value`, it also projects the compartment's response to a raised `krb(i)`:
with the growing season's input held, the pool settles where its losses match it, so a rise of d in `krb(i)`
multiplies it by about (R + L) / (exp(d) R + L), R the year's respiration paid in zero-GPP months and L its
litterfall. That holds for a pool near steady state only; growing-season respiration, paid from GPP before stem and
root split the remainder (:395, :441), also rises with d and is left out. `--morris-effect` draws a measured median
effect per unit of `krb(i)` beside it. The tolerance drawn about the observation is the targets file's
`cost_config.tolerance` (`--targets-file`, by default `$A2MC_VALIDATION_TARGETS`) unless `--tolerance` is given.

Writes, in `--outdir`: `<prefix>.txt`, `<prefix>.csv` (one row per run and month) and `<prefix>.png`.

Run (site config sourced, from the repository root):
    python <stem>/compartment_seasonal_budget.py --run V1=<case dir> [--run V2=<case dir> ...] \\
        --compartment <leaf|stem|root> --type <plant type> --cmt <community type> --climate <the tape's climate file> \\
        --first-year <year> --last-year <year> --stage-start <the tape's first calendar year> \\
        [--observed <observation> --at-record V1=<the compartment at the scored record> --morris-effect <median effect>] \\
        --outdir <stem> --prefix <prefix>

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import importlib
import math
import os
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
    cal = {p.name: p.values[n] for p in read_blocks(case / "parameters" / "cmt_calparbgc.txt")[cmt]["params"]}
    veg = {p.name: p.values[n] for p in read_blocks(case / "parameters" / "cmt_bgcvegetation.txt")[cmt]["params"]}
    return cal[f"cfall({i})"], cal["kra"], cal[f"krb({i})"], [veg[f"raq10a{k}"] for k in range(4)]


def model_factor(tair: float, a) -> float:
    q10 = a[0] + a[1] * tair + a[2] * tair ** 2 + a[3] * tair ** 3
    return q10 ** (tair / 10.0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", action="append", required=True, help="LABEL=<case directory>")
    ap.add_argument("--compartment", choices=list(INDEX), required=True)
    ap.add_argument("--type", type=int, required=True, help="the 1-based plant type")
    ap.add_argument("--cmt", type=int, required=True, help="the community type whose parameter block the runs use")
    ap.add_argument("--tape", default="monthly_tr")
    ap.add_argument("--climate", type=Path, default=None, help="the tape's climate file, months from its first record")
    ap.add_argument("--stage-start", type=int, required=True, help="calendar year of the tape's first record")
    ap.add_argument("--first-year", type=int, required=True)
    ap.add_argument("--last-year", type=int, required=True)
    ap.add_argument("--observed", type=float, default=None)
    ap.add_argument("--tolerance", type=float, default=None, help="default: the targets file's cost_config.tolerance")
    ap.add_argument("--targets-file", default=os.environ.get("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--at-record", action="append", default=[], help="LABEL=value, the compartment at the scored record")
    ap.add_argument("--morris-effect", type=float, default=None, help="median d ln(pool) per unit krb(i), drawn beside")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--title", default=None)
    a = ap.parse_args()
    if a.observed is not None and a.tolerance is None:
        import yaml
        cc = ((yaml.safe_load(open(a.targets_file)) or {}).get("cost_config") or {}) if a.targets_file else {}
        if "tolerance" not in cc:
            sys.exit(f"ERROR: no tolerance: pass --tolerance, or a --targets-file with cost_config.tolerance ({a.targets_file})")
        a.tolerance = float(cc["tolerance"])

    be = registry.get_model("dvmdostem")
    n, i = a.type - 1, INDEX[a.compartment]
    tair = None
    if a.climate:
        import netCDF4
        tair = np.asarray(netCDF4.Dataset(a.climate).variables["tair"][:], float).reshape(-1)
    scored = {k: float(v) for k, v in (s.split("=", 1) for s in a.at_record)}
    lo_rec, hi_rec = (a.first_year - a.stage_start) * 12, (a.last_year - a.stage_start + 1) * 12
    rows, L, budget = [], [], {}
    for spec in a.run:
        label, _, path = spec.partition("=")
        case = Path(path)
        ex = be.extract_history_variables(case, ["VEGC", "GPP"], tape=a.tape)
        pool = np.asarray(be.select_group_series(ex["VEGC"], {"variable": "VEGC", "pft": a.type, "compartment": a.compartment}), float)
        gpp = np.asarray(be.select_group_series(ex["GPP"], {"variable": "GPP", "pft": a.type}), float)
        cfall, kra, krb, raq = constants(case, a.cmt, n, i)
        resp_y, litter_y, gain_y, zero_n, factors, ratios, falls = [], [], [], [], [], [], 0
        for yr0 in range(lo_rec, hi_rec, 12):
            r_sum = l_sum = g_sum = 0.0
            n0 = 0
            for m in range(yr0, yr0 + 12):
                c_prev, d_c = pool[m - 1], pool[m] - pool[m - 1]
                litter = cfall * c_prev
                zero = gpp[m] <= 0.0
                resp = (-d_c - litter) if zero else float("nan")
                factor = resp / (math.exp(kra * c_prev + krb) * c_prev) if zero else float("nan")
                f_model = model_factor(float(tair[m]), raq) if tair is not None else float("nan")
                rows.append({"run": label, "record": m, "year": a.stage_start + m // 12, "month": m % 12 + 1,
                             "tair": round(float(tair[m]), 3) if tair is not None else "", "gpp": round(gpp[m], 6),
                             a.compartment: round(pool[m], 4), "change": round(d_c, 6), "litterfall": round(litter, 6),
                             "zero_gpp": zero, "respiration_from_pool": round(resp, 6) if zero else "",
                             "temperature_factor_implied": round(factor, 4) if zero else "",
                             "temperature_factor_model": round(f_model, 4) if tair is not None else "",
                             "implied_over_model": round(factor / f_model, 4) if zero and tair is not None else ""})
                l_sum += litter
                if zero:
                    n0 += 1
                    r_sum += resp
                    falls += d_c < 0
                    factors.append(factor)
                    if tair is not None:
                        ratios.append(factor / f_model)
                else:
                    g_sum += d_c + litter
            resp_y.append(r_sum); litter_y.append(l_sum); gain_y.append(g_sum); zero_n.append(n0)
        R, Lf, G = float(np.mean(resp_y)), float(np.mean(litter_y)), float(np.mean(gain_y))
        budget[label] = (R, Lf)
        f = np.array(factors)
        L.append(f"{label}: {a.compartment} of type {a.type}, {a.first_year}-{a.last_year}; constants from {case.name}/parameters: "
                 f"cfall({i}) {cfall:.8g}, kra {kra:.6g}, krb({i}) {krb:.8g}")
        L.append(f"   the {a.compartment} at the tape's first record ({a.stage_start}-01) {pool[0]:.4f}, at the window's last "
                 f"record ({a.last_year}-12) {pool[hi_rec - 1]:.4f} g C m-2")
        L.append(f"   zero-GPP months per year {min(zero_n)} to {max(zero_n)}; in them the pool falls in {falls} of {len(f)}")
        L.append(f"   implied temperature factor in zero-GPP months: min {np.min(f):.4f}, median {np.median(f):.4f}, "
                 f"max {np.max(f):.4f}; raq10 coefficients {raq}")
        if ratios:
            q = np.percentile(ratios, [0, 25, 50, 75, 100])
            L.append(f"   implied over the model's factor at the month's air temperature: min {q[0]:.4f}, quartiles {q[1]:.4f} "
                     f"to {q[3]:.4f}, median {q[2]:.4f}, max {q[4]:.4f}")
        L.append(f"   per year: respiration paid from the pool in zero-GPP months {R:.4f}, litterfall {Lf:.4f}, "
                 f"input in GPP months {G:.4f} g C m-2; respiration share of the pool's loss {R / (R + Lf):.4f}")
        s = scored.get(label)
        if s and a.observed:
            top = a.observed * (1 + a.tolerance)
            for name, goal in (("band top", top), ("observation", a.observed)):
                need = goal / s
                e = ((R + Lf) / need - Lf) / R          # (R + L) / (exp(d) R + L) = need
                d = math.log(e) if e > 0 else float("nan")
                L.append(f"   to the {name} ({goal:.4f}) from {s:.4f}: factor {need:.4f}, krb({i}) move {d:+.4f} by the budget"
                         + (f", {math.log(need) / a.morris_effect:+.4f} by the Morris median" if a.morris_effect else ""))

    a.outdir.mkdir(parents=True, exist_ok=True)
    with open(a.outdir / f"{a.prefix}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (a.outdir / f"{a.prefix}.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    plot(a, rows, budget, scored, i)


def plot(a, rows, budget, scored, i):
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
    project = bool(a.observed and scored)
    fig, axes = plt.subplots(1, 2 if project else 1, figsize=(9.2, 3.6) if project else (6.4, 3.6),
                             **({"width_ratios": [1.6, 1]} if project else {}))
    ax1 = axes[0] if project else axes
    labels = [s.split("=", 1)[0] for s in a.run]
    for k, label in enumerate(labels):
        sel = [r for r in rows if r["run"] == label]
        ax1.plot([r["year"] + (r["month"] - 0.5) / 12 for r in sel], [r["change"] for r in sel],
                 color=COLOURS[k % len(COLOURS)], lw=1.0, label=label)
    for r in (r for r in rows if r["run"] == labels[0] and r["zero_gpp"]):
        ax1.axvspan(r["year"] + (r["month"] - 1) / 12, r["year"] + r["month"] / 12, color="#BBBBBB", alpha=0.35, lw=0)
    ax1.axhline(0, color="black", lw=0.6)
    ax1.set_xlabel("calendar year (grey: months with zero GPP of the type)")
    ax1.set_ylabel(f"monthly change of the {a.compartment} pool (g C m$^{{-2}}$)")
    ax1.legend(loc="upper left", ncol=len(labels))
    ax1.text(-0.17, 1.06, "a", transform=ax1.transAxes, fontsize=11, fontweight="bold", va="top")
    if project:
        ax2 = axes[1]
        d = np.linspace(0, 2.0, 81)
        for k, label in enumerate(labels):
            s = scored.get(label)
            if not s:
                continue
            R, Lf = budget[label]
            ax2.plot(d, s * (R + Lf) / (np.exp(d) * R + Lf), color=COLOURS[k % len(COLOURS)], lw=1.4, label=f"{label}, budget")
            if a.morris_effect:
                ax2.plot(d, s * np.exp(a.morris_effect * d), color=COLOURS[k % len(COLOURS)], lw=1.0, ls="--",
                         label=f"{label}, Morris median")
        ax2.axhspan(a.observed * (1 - a.tolerance), a.observed * (1 + a.tolerance), color="#BBBBBB", alpha=0.5, lw=0)
        ax2.axhline(a.observed, color="black", lw=0.8)
        ax2.set_xlabel(f"rise in krb({i}) from the run's value")
        ax2.set_ylabel(f"projected {a.compartment} at the record (g C m$^{{-2}}$)")
        ax2.legend(loc="upper right", fontsize=7.5)
        ax2.text(-0.3, 1.06, "b", transform=ax2.transAxes, fontsize=11, fontweight="bold", va="top")
    fig.suptitle("\n".join(textwrap.wrap(a.title or f"plant type {a.type}'s {a.compartment} pool month by month", 105 if project else 70)),
                 fontsize=10)
    save_figure(fig, a.outdir / f"{a.prefix}.png", args=a, inputs=[s.split("=", 1)[1] for s in a.run],
                data=[a.outdir / f"{a.prefix}.csv"])


if __name__ == "__main__":
    main()
