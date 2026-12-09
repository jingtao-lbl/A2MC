#!/usr/bin/env python
"""Score a Phase-5 experiment's DVM-DOS-TEM variants against every target, check the control against its base case, and read extra yearly outputs, writing the tables and one figure a testing log and its refinement rule on.

Inputs: the variants' scored values (a Y matrix from scripts/extract_flat_ensemble_targets.py over the
variants), the base table (for the base case's row), the targets file, and the variants' run root
(for any extra yearly output, read through the model backend over the targets' last `--window` years).
An arm whose model status is not COMPLETED stops the script: score only completed runs.

An EXTRA ARM on a second base: `--extra-arm-y` (its own
extracted table, one row), `--extra-arm-label`, `--extra-arm-case` (its case directory) and
`--extra-arm-base-case` (its base's row in `--extra-arm-round-y`, default `--round-y`) add one arm
scored like the variants and checked against its own base, exactly as the control is.

AN ARM MAY LACK A TARGET. A diagnostic arm that writes a variable monthly has no yearly file for it
(the model writes one time step per variable, src/ModelData.cpp:385-405), so it is extracted against a
targets file without that target and its table has no such column. Such a target is NaN for that arm:
left out of its gate, its cost and its count within tolerance, and named in `targets_not_written`;
`targets_scored` gives each arm's count, so a cost over fewer targets is never read as comparable.
`--staging-record` (the staging script's `staging_record.json`) names the yearly outputs each arm gave
up (`yearly_outputs_given_up`); those `--extra` outputs are not read for that arm.

Writes, beside this script (or in --out-dir):
  variants_summary.json   control check (and the extra arm's); per arm: cost, targets within tolerance,
                          targets scored, NPP over unlimited NPP per plant type, plant types limited,
                          extra outputs
  variants_scores.csv     one row per arm
  variants_by_target.csv  simulated over target, every target and arm (`nan` where an arm has none)
  <prefix><n>variants_every_target_and_limitation.png

The cost is the root mean square of the relative errors over the targets an arm writes; "limited" is
NPP below 0.99 of unlimited NPP. The tolerance is the targets file's `cost_config.tolerance` unless
`--tolerance` is given, and panel b's dashed line is the targets' own NPP over unlimited NPP, from the
`npp_pft<n>` and `innpp_pft<n>` targets when the file has both. A targets file with no such pair has no
measure of nitrogen limitation: the limited count is then recorded as not measured (null, `n/a`), panel b
says so, and the title makes no claim about it. A cycle's own bars are ruled on in a separate script
reading these files.

Run (site config sourced, from the repository root, after copying this script into the phase's folder):
  python score_variants_against_base.py --variants-y variants_y.csv --round-y <the base's table> \
      --base-case <its row> --run-root <run root> --prefix <cycle>_VV --extra-arm-y d1_y.csv --extra-arm-label D1 \
      --extra-arm-case <cycle>_VD1 --extra-arm-base-case 0 --extra-arm-round-y <its base's table> \
      --staging-record staging_record.json --extra NETNMIN ...

Author: Jing Tao with Claude Code
"""
import argparse
import csv
import importlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent


def _repo():
    for p in [HERE, *HERE.parents]:
        if (p / "models" / "dvmdostem").is_dir():
            return p
    sys.exit("cannot find the repository root above this script")


REPO = _repo()
sys.path.insert(0, str(REPO))
from tools.dvmdostem_evaluate_case import targets_from_yaml  # noqa: E402
from tools.figure_provenance import save_figure  # noqa: E402

plt.rcParams.update({
    "savefig.dpi": 200, "figure.constrained_layout.use": True,
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8, "legend.frameon": False,
})
BLACK, VERMILLION, BLUE, GREY = "#000000", "#D55E00", "#0072B2", "#BBBBBB"
PALETTE = ["#000000", "#E69F00", "#56B4E9", "#009E73", "#CC79A7", "#0072B2", "#D55E00", "#F0E442"]


def gate(y, yb, names):
    """Compare an arm with its base on the targets both have."""
    both = np.isfinite(y) & np.isfinite(yb)
    out = {"identical_targets": int((y[both] == yb[both]).sum()), "targets": int(both.sum()),
           "largest_relative_difference": float(np.max(np.abs(y[both] - yb[both]) / np.maximum(np.abs(yb[both]), 1e-30)))}
    missing = [n for n, ok in zip(names, both) if not ok]
    if missing:
        out["targets_not_compared"] = missing
    return out


def row_values(row, names):
    return np.array([float(row[n]) if row.get(n, "") != "" else np.nan for n in names])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--variants-y", required=True, type=Path)
    ap.add_argument("--round-y", required=True, type=Path)
    ap.add_argument("--base-case", type=int, required=True)
    ap.add_argument("--run-root", required=True, type=Path)
    ap.add_argument("--prefix", required=True, help="the variants' case-name prefix before the number, e.g. <cycle>_VV")
    ap.add_argument("--control", default="V0")
    ap.add_argument("--extra-arm-y", type=Path, default=None, help="the extra arm's extracted table (one row)")
    ap.add_argument("--extra-arm-label", default="D0")
    ap.add_argument("--extra-arm-case", default=None, help="the extra arm's case directory name")
    ap.add_argument("--extra-arm-base-case", type=int, default=None, help="the extra arm's base row")
    ap.add_argument("--extra-arm-round-y", type=Path, default=None,
                    help="the table holding the extra arm's base row (default: --round-y)")
    ap.add_argument("--staging-record", type=Path, default=None,
                    help="staging_record.json: the yearly outputs each arm gave up are not read as extras")
    ap.add_argument("--extra", action="append", default=[], help="a yearly output to read for every arm")
    ap.add_argument("--tape", default="yearly_eq")
    ap.add_argument("--targets-file", default=os.environ.get("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--tolerance", type=float, default=None,
                    help="default: the targets file's cost_config.tolerance")
    ap.add_argument("--window", type=int, default=10)
    ap.add_argument("--figure-prefix", default="")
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
    vrows = sorted(csv.DictReader(open(a.variants_y, newline="")), key=lambda r: int(r["case"]))
    labels = [f"V{int(r['case'])}" for r in vrows]
    case_dirs = {l: f"{a.prefix}{l[1:]}" for l in labels}
    if a.extra_arm_y:
        xr = list(csv.DictReader(open(a.extra_arm_y, newline="")))
        if len(xr) != 1:
            sys.exit(f"ERROR: the extra arm's table holds {len(xr)} rows, not one")
        vrows.append(xr[0])
        labels.append(a.extra_arm_label)
        case_dirs[a.extra_arm_label] = a.extra_arm_case
    bad = [l for l, r in zip(labels, vrows) if r["status"] != "COMPLETED"]
    if bad:
        sys.exit(f"ERROR: arm(s) {bad} did not complete by the model's own status; score only completed runs")
    given_up = {}
    if a.staging_record:
        rec = json.loads(a.staging_record.read_text())
        given_up = {k: set(v) for k, v in rec.get("yearly_outputs_given_up", {}).items()}
    Y = np.array([row_values(r, names) for r in vrows])
    base_rows = {int(r["case"]): r for r in csv.DictReader(open(a.round_y, newline=""))}
    yb = row_values(base_rows[a.base_case], names)
    rel = (Y - obs) / obs
    scored = np.isfinite(rel).sum(axis=1)
    cost = np.sqrt(np.nanmean(rel ** 2, axis=1))
    met = (np.abs(np.nan_to_num(rel, nan=np.inf)) <= a.tolerance).sum(axis=1)
    pfts = sorted({int(n.rsplit("_pft", 1)[1]) for n in names if n.startswith("npp_pft") and f"innpp_pft{n.rsplit('_pft', 1)[1]}" in names})
    ratio = np.array([[Y[i, names.index(f"npp_pft{p}")] / Y[i, names.index(f"innpp_pft{p}")] for p in pfts] for i in range(len(labels))])
    ratio = ratio.reshape(len(labels), len(pfts))
    limited = (ratio < 0.99).sum(axis=1)
    # the targets' own NPP over unlimited NPP, per plant type; panel b draws their median
    target_ratio = [obs[names.index(f"npp_pft{p}")] / obs[names.index(f"innpp_pft{p}")] for p in pfts]
    target_ratio_mid = float(np.median(target_ratio)) if target_ratio else None

    extras = {}
    if a.extra:
        importlib.import_module("models.dvmdostem")
        from models import registry
        backend = registry.get_model("dvmdostem")
        for lab in labels:
            want = [v for v in a.extra if v not in given_up.get(lab, set())]
            got = backend.extract_history_variables(a.run_root / case_dirs[lab], want, tape=a.tape) if want else {}
            extras[lab] = {}
            for v in want:
                arr = np.asarray(got[v], dtype=float)
                m = np.nanmean(arr[-a.window:], axis=0)
                if m.ndim == 0:
                    extras[lab][v] = float(f"{float(m):.6g}")
                else:                                          # (pft,) or (part, pft): per plant type, parts summed
                    m = m.reshape(-1, m.shape[-1]).sum(axis=0)
                    extras[lab][v] = [float(f"{x:.6g}") for x in (m[:max(pfts)] if pfts else m)]

    ic = labels.index(a.control)
    control = gate(Y[ic], yb, names)
    control["base_case_row"] = a.base_case
    summary = {"variants": labels, "plant_types": pfts, "control_against_base_case": control}
    if a.extra_arm_y:
        xrows = (base_rows if a.extra_arm_round_y is None else
                 {int(r["case"]): r for r in csv.DictReader(open(a.extra_arm_round_y, newline=""))})
        yx = row_values(xrows[a.extra_arm_base_case], names)
        summary["extra_arm_against_its_base"] = dict(gate(Y[labels.index(a.extra_arm_label)], yx, names),
                                                     arm=a.extra_arm_label, base_case_row=a.extra_arm_base_case)
    summary.update({"cost": {l: round(float(c), 4) for l, c in zip(labels, cost)},
                    "targets_within_tolerance": {l: int(m) for l, m in zip(labels, met)},
                    "targets_scored": {l: int(s) for l, s in zip(labels, scored)},
                    "targets_not_written": {l: [n for n, ok in zip(names, np.isfinite(Y[i])) if not ok]
                                            for i, l in enumerate(labels) if not np.isfinite(Y[i]).all()},
                    "extra_outputs_given_up": {l: sorted(s) for l, s in given_up.items() if l in labels},
                    "npp_over_unlimited_npp": {l: [round(float(x), 4) for x in ratio[i]] for i, l in enumerate(labels)},
                    "limited_plant_types": {l: (int(v) if pfts else None) for l, v in zip(labels, limited)},
                    "extra_outputs_mean_of_last_window": extras, "window": a.window, "tolerance": a.tolerance})
    (a.out_dir / "variants_summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    with open(a.out_dir / "variants_scores.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["variant", "cost", "targets_within_tolerance", "limited_plant_types"]
                   + [f"npp_over_unlimited_pft{p}" for p in pfts] + ["targets_scored"])
        for i, l in enumerate(labels):
            w.writerow([l, f"{cost[i]:.4f}", met[i], limited[i] if pfts else "n/a"] + [f"{x:.4f}" for x in ratio[i]] + [scored[i]])
    with open(a.out_dir / "variants_by_target.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["target", "observed"] + labels)
        for t, n in enumerate(names):
            w.writerow([n, f"{obs[t]:.6g}"] + [f"{Y[i, t] / obs[t]:.4f}" for i in range(len(labels))])

    fig = plt.figure(figsize=(11.0, 7.4))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.5, 1.0])
    ax = fig.add_subplot(gs[0, :])
    cmap = plt.get_cmap("RdBu_r").copy()
    cmap.set_bad(GREY)
    im = ax.imshow(np.ma.masked_invalid(np.log2(np.clip(Y / obs, 0.05, 20))), aspect="auto", cmap=cmap, vmin=-2.5, vmax=2.5)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, rotation=90, fontsize=6.3)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(True)
    cb = fig.colorbar(im, ax=ax, shrink=0.8, pad=0.01)
    cb.set_label("log2(simulated / target)\n0 is the target; 1 is twice it"
                 + ("\ngrey: not written by that arm" if (scored < len(names)).any() else ""), fontsize=7.8)
    ax.text(-0.08, 1.08, "a", transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
    x = np.arange(len(labels))
    colors = [BLACK if i == ic else GREY for i in range(len(labels))]
    ax = fig.add_subplot(gs[1, 0])
    if pfts:
        for k, p in enumerate(pfts):
            ax.plot(x, ratio[:, k], marker="o", ms=3.5, lw=1, color=PALETTE[k % len(PALETTE)], label=f"type {p}")
        if target_ratio_mid is not None:
            ax.axhline(target_ratio_mid, color=VERMILLION, lw=0.8, ls="--")
        ax.set_xticks(x); ax.set_xticklabels(labels)
        ax.set_ylabel("NPP over unlimited NPP")
        ax.set_ylim(0, 1.08)
        ax.legend(loc="lower left", fontsize=6.8, ncol=2)
    else:
        ax.set_axis_off()
        ax.text(0.5, 0.5, "the targets file has no npp_pft and\ninnpp_pft pair, so nitrogen\nlimitation is not scored here",
                transform=ax.transAxes, ha="center", va="center", fontsize=8, color="0.25")
    ax.text(-0.26, 1.08, "b", transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
    ax = fig.add_subplot(gs[1, 1])
    ax.bar(x, cost, color=colors)
    ax.axhline(cost[ic], color=VERMILLION, lw=0.8, ls="--")
    ax.set_xticks(x); ax.set_xticklabels(labels)
    ax.set_ylabel("cost (RMS relative error, unitless)")
    for i in np.flatnonzero(scored < len(names)):
        ax.annotate(f"over {scored[i]}", (x[i], cost[i]), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=6.8)
    ax.text(-0.26, 1.08, "c", transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
    ax = fig.add_subplot(gs[1, 2])
    ax.bar(x, met, color=colors)
    ax.axhline(met[ic], color=VERMILLION, lw=0.8, ls="--")
    ax.set_xticks(x); ax.set_xticklabels(labels)
    ax.set_ylabel(f"targets within {a.tolerance:.0%} (of {len(names)})")
    for i in np.flatnonzero(scored < len(names)):
        ax.annotate(f"of {scored[i]}", (x[i], met[i]), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=6.8)
    ax.text(-0.26, 1.08, "d", transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
    ib = int(np.argmin(np.where(scored == len(names), cost, np.inf)))
    limited_text = (f"plant types limited per arm: " + ", ".join(f"{l} {v}" for l, v in zip(labels, limited))
                    if pfts else "nitrogen limitation not scored (no npp_pft/innpp_pft targets)")
    fig.suptitle(f"{len(labels)} arms against {len(names)} targets: the lowest cost is {labels[ib]}'s, {cost[ib]:.4f} against the control's {cost[ic]:.4f};\n"
                 + limited_text
                 + (f"  (b: dashed is the targets' {target_ratio_mid:.3f}; " if target_ratio_mid is not None else "  (")
                 + "c, d: dashed is the control)", fontsize=9.5)
    save_figure(fig, a.out_dir / f"{a.figure_prefix}{len(labels)}variants_every_target_and_limitation.png", args=a,
                inputs=[a.variants_y, a.round_y, a.targets_file] + ([a.extra_arm_y] if a.extra_arm_y else []),
                data=[a.out_dir / "variants_summary.json", a.out_dir / "variants_scores.csv", a.out_dir / "variants_by_target.csv"])
    plt.close(fig)
    print(json.dumps({k: v for k, v in summary.items() if k != "extra_outputs_mean_of_last_window"}, indent=1))


if __name__ == "__main__":
    main()
