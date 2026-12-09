#!/usr/bin/env python3
"""Rank a Phase-5 experiment's DVM-DOS-TEM arms by targets in band and then by the round's declared cost, beside each arm's parameter moves, one plant type's pools at the scored record and its nitrogen limitation, for the refinement's verdict and its ranked set.

WHAT IT DOES. Reads, per base, the declared-cost ranking `tools/screen_model_ensemble.py` writes for the arms
(`<label>_ranked.csv`: each case's `cost`, `n_in_band` and per-target relative error), the experiment's design
files (each arm's moves from its base, under `variants`), the per-plant-type carbon table
`trace_allocation_by_plant_type.py` writes (`<prefix>_carbon_by_plant_type.csv`) and the nitrogen table
`gpp_against_ingpp_by_arm.py` writes (`<prefix>_gpp_against_ingpp_type<N>.csv`). Arms are labelled `V<case>`,
the label every one of those files uses. A case found in more than one ranking, or an arm with no row in a
table, stops the script, since the rank would then rest on a value it never read.

Writes, in `--out-dir`: `<prefix>_arms_ranked.csv` (one row per arm, best first), `<prefix>_arms_ranked.txt` (the
same as lines, then the arms holding every target) and `<prefix>_arms_ranked.json`.

Run (from the repository root):
    python <stem>/rank_arms_by_declared_cost.py --ranked <stem>/<label>_ranked.csv \\
        [--ranked <another base's ranking> ...] --design <hypothesis stem>/<design>.json [--design ...] \\
        --carbon <stem>/<prefix>_carbon_by_plant_type.csv --nitrogen <stem>/<prefix>_gpp_against_ingpp_type<N>.csv \\
        --type <N> --out-dir <stem> --prefix <prefix>

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ranked", action="append", required=True, type=Path, help="a screen_model_ensemble.py ranking (repeatable, one per base)")
    ap.add_argument("--design", action="append", required=True, type=Path, help="a design file with a `variants` block (repeatable)")
    ap.add_argument("--carbon", required=True, type=Path, help="trace_allocation_by_plant_type.py's carbon table")
    ap.add_argument("--nitrogen", required=True, type=Path, help="gpp_against_ingpp_by_arm.py's table for the plant type")
    ap.add_argument("--type", type=int, required=True, help="the 1-based plant type whose pools are reported")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    a = ap.parse_args()

    rank, ntargets = {}, None
    for path in a.ranked:
        for r in csv.DictReader(open(path, newline="")):
            arm = f"V{int(float(r['case']))}"
            if arm in rank:
                sys.exit(f"ERROR: {arm} is in more than one --ranked file")
            n = sum(1 for k in r if k.startswith("in_band_"))
            if ntargets not in (None, n):
                sys.exit(f"ERROR: the rankings score different numbers of targets ({ntargets} and {n})")
            ntargets = n
            rank[arm] = {"cost": float(r["cost"]), "n_in_band": int(r["n_in_band"]), "viable": r.get("viable", ""),
                         "out_of_band": [k[len("in_band_"):] for k in r if k.startswith("in_band_") and r[k] in ("0", "False")],
                         "ranking": path.name}
    moves, base_of = {}, {}
    for path in a.design:
        d = json.loads(path.read_text())
        for arm, mv in d["variants"].items():
            moves[arm] = mv
            base_of[arm] = d.get("base_case") or d.get("base") or path.name
    carbon = {r["run"]: r for r in csv.DictReader(open(a.carbon, newline="")) if int(r["plant_type"]) == a.type}
    nitro = {r["run"]: r for r in csv.DictReader(open(a.nitrogen, newline="")) if int(r["plant_type"]) == a.type}
    missing = {arm: [n for n, t in (("design", moves), ("carbon", carbon), ("nitrogen", nitro)) if arm not in t] for arm in rank}
    missing = {k: v for k, v in missing.items() if v}
    if missing:
        sys.exit(f"ERROR: arms missing from a table: {missing}")

    rows = []
    for arm, r in rank.items():
        c, nn = carbon[arm], nitro[arm]
        rows.append({"arm": arm, "base": base_of[arm], "moves": json.dumps(moves[arm], sort_keys=True),
                     "n_in_band": r["n_in_band"], "of": ntargets, "declared_cost": r["cost"],
                     "out_of_band": " ".join(r["out_of_band"]),
                     f"type{a.type}_leaf": float(c["leaf_c_at_record"]), f"type{a.type}_stem": float(c["stem_c_at_record"]),
                     f"type{a.type}_root": float(c["root_c_at_record"]), f"type{a.type}_npp_year": float(c["npp_scored_year"]),
                     f"type{a.type}_npp_over_innpp": float(nn["npp_over_innpp"]),
                     "soil_available_n": float(nn["soil_available_n_scored_year"]), "ranking": r["ranking"]})
    rows.sort(key=lambda x: (-x["n_in_band"], x["declared_cost"]))
    for i, x in enumerate(rows, 1):
        x["rank"] = i
    a.out_dir.mkdir(parents=True, exist_ok=True)
    cols = ["rank"] + [k for k in rows[0] if k != "rank"]
    with open(a.out_dir / f"{a.prefix}_arms_ranked.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    t = a.type
    L = [f"{len(rows)} arms ranked by targets in band (of {ntargets}), then by the declared cost; plant type {t}'s pools at the scored "
         f"record and its NPP over not-nitrogen-limited NPP (rankings: {', '.join(p.name for p in a.ranked)})"]
    for x in rows:
        L.append(f"  {x['rank']}. {x['arm']} from {x['base']} {x['moves']}: {x['n_in_band']} of {ntargets}, cost {x['declared_cost']:.5f}"
                 + (f", out of band: {x['out_of_band']}" if x["out_of_band"] else "")
                 + f"; type {t} leaf {x[f'type{t}_leaf']:.3f}, stem {x[f'type{t}_stem']:.3f}, root {x[f'type{t}_root']:.3f}, "
                   f"NPP {x[f'type{t}_npp_year']:.3f}, NPP/INNPP {x[f'type{t}_npp_over_innpp']:.4f}")
    allin = [x["arm"] for x in rows if x["n_in_band"] == ntargets]
    limited = [x["arm"] for x in rows if x[f"type{t}_npp_over_innpp"] < 1.0]
    L.append(f"arms holding all {ntargets} targets, best first: {', '.join(allin) if allin else 'none'}")
    L.append(f"arms whose plant type {t} is nitrogen-limited (NPP below INNPP): {', '.join(limited) if limited else 'none'}")
    (a.out_dir / f"{a.prefix}_arms_ranked.txt").write_text("\n".join(L) + "\n")
    (a.out_dir / f"{a.prefix}_arms_ranked.json").write_text(json.dumps({"arms": rows, "all_targets": allin, "nitrogen_limited": limited}, indent=1) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
