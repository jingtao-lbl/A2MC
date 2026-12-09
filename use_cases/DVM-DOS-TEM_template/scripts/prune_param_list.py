#!/usr/bin/env python3
"""Prune a drafted DVM-DOS-TEM parameter list to a round's parameters and set their provisional bounds.

Reads the draft `scripts/model_generate_bounds.py --model dvmdostem` wrote (one row per curated
parameter and plant type, bounds at the baseline plus or minus a fraction) and keeps the rows of
the parameter names given with --keep, in that order. A compartment a plant type does not have is
zero in the file, and a row whose baseline is zero is dropped unless --keep-zero is given, since a
band around zero is no band.

Bounds:
  * every kept rate: the draft's band (baseline +/- --frac x |baseline| when the draft was made with
    that --frac), with a provisional `bound_source`;
  * `krb(0..2)`: baseline +/- --krb-delta, ADDITIVE, because krb sits inside an exponential,
    kr = exp(kra * vegc + krb) (src/Vegetation_Bgc.cpp:955-957); a percentage band on a value near
    -16 would change the coefficient by a factor of thousands;
  * a fraction (`frg`): clamped to [0, 1].

The header written above the column line names the case, the round and the community type from the
arguments, and says that every bound is provisional.

Run (from the repository root, the case's site config sourced):
  python scripts/model_generate_bounds.py --model dvmdostem --frac 0.5 --out <draft.csv>
  python <this file> <draft.csv> <out.csv> --case <Model>_<Case> --round 1 --cmt-label "5 (Tussock Tundra)" \\
      --keep cmax,nmax,cfall(0),krb(0)

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import csv
from collections import Counter

FRACTIONS = {"frg"}
RATE = ("provisional: baseline +/-{pct:g}%; a calibration coefficient with no literature range (the developers' "
        "own tools bound a parameter as its starting value +/- a fraction); not reviewed")
KRB = ("provisional: baseline +/-{d:g}, a factor of e^{d:g} each way on the respiration coefficient "
       "kr = exp(kra*vegc + krb) (src/Vegetation_Bgc.cpp:955-957); not reviewed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("draft")
    ap.add_argument("out")
    ap.add_argument("--keep", required=True, help="comma-separated parameter names, as labelled in the files")
    ap.add_argument("--case", required=True)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--cmt-label", required=True, help="the community type, as the header should name it")
    ap.add_argument("--frac", type=float, default=0.5, help="the --frac the draft was made with, for the bound note")
    ap.add_argument("--krb-delta", type=float, default=1.0)
    ap.add_argument("--keep-zero", action="store_true", help="keep rows whose baseline is zero")
    a = ap.parse_args()

    keep = [k.strip() for k in a.keep.split(",") if k.strip()]
    rows = list(csv.DictReader(l for l in open(a.draft) if not l.startswith("#")))
    fields = list(rows[0].keys())
    names = {r["name"] for r in rows}
    missing = [k for k in keep if k not in names]
    if missing:
        raise SystemExit(f"not in the draft: {missing}")
    kept, dropped_zero = [], []
    for name in keep:
        for r in rows:
            if r["name"] != name:
                continue
            b = float(r["baseline"])
            if b == 0.0 and not a.keep_zero:
                dropped_zero.append(f"{name}_{r['pft']}" if r["pft"] else name)
                continue
            if name.startswith("krb"):
                r["lower_bound"], r["upper_bound"] = repr(round(b - a.krb_delta, 6)), repr(round(b + a.krb_delta, 6))
                r["bound_source"] = KRB.format(d=a.krb_delta)
            else:
                if name in FRACTIONS:
                    r["lower_bound"] = repr(max(0.0, float(r["lower_bound"])))
                    r["upper_bound"] = repr(min(1.0, float(r["upper_bound"])))
                r["bound_source"] = RATE.format(pct=100 * a.frac)
            r["description"] = r["description"].replace(",", ";")
            kept.append(r)
    pfts = sorted({int(r["pft"]) for r in kept if r["pft"]})
    with open(a.out, "w", newline="") as fh:
        fh.write(f"# {a.case} parameter list, round {a.round}: community type {a.cmt_label}. Written by\n"
                 f"# prune_param_list.py from the draft of scripts/model_generate_bounds.py. `pft` is the plant type\n"
                 f"# column, {pfts[0] if pfts else 1} to {pfts[-1] if pfts else 10} here (the model's PFT0 onward); a blank pft is a value for\n"
                 f"# the whole community type. A compartment a plant type does not have (baseline zero) has no row.\n"
                 f"# EVERY BOUND IS PROVISIONAL (bound_source).\n")
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(kept)
    print(len(kept), "rows;", dict(Counter(r["name"] for r in kept)))
    if dropped_zero:
        print("dropped, baseline zero:", ", ".join(dropped_zero))


if __name__ == "__main__":
    main()
