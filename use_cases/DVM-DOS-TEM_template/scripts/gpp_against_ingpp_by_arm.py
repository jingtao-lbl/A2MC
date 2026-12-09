#!/usr/bin/env python3
"""One plant type's GPP against its not-nitrogen-limited GPP (INGPP) and its NPP against INNPP over the scored year, per arm, to say whether an arm's low production is nitrogen limitation or potential.

WHAT IT IS FOR. `Vegetation_Bgc::getGPP` (src/Vegetation_Bgc.cpp:843-870 at a0d37bcb) computes the
not-nitrogen-limited GPP from cmax and the plant-size factor ffoliage; the GPP the model reports is that
value after nitrogen limitation when the stage's `nfeed` is on. Their ratio for the scored year says how
much of an arm's production is lost to nitrogen.

Reads each arm's outputs of one run stage (`--stage`, default `tr`, the transient) through the DVM-DOS-TEM backend's
extractor and selection (the scorer's path): each flux from the monthly tape where the run's own
`config/output_spec.csv` writes it monthly, else from the yearly tape (the scored year's record), and the soil
available nitrogen from the yearly tape. The script stops on a variable the run does not write. It and writes `<prefix>_gpp_against_ingpp_type<N>.csv`: per arm, the scored year's sums of GPP,
INGPP, NPP and INNPP for the plant type, GPP/INGPP and NPP/INNPP, INGPP less INNPP (the year's respiration
at unlimited production), and the pixel's soil available nitrogen
(AVLN, g N m-2) in that year.

Run (site config sourced, from the repository root):
    python <stem>/gpp_against_ingpp_by_arm.py --run V0=<case dir> [--run V1=<case dir> ...] \\
        --type <plant type> --year-start <first monthly record of the scored year> --outdir <stem> --prefix <prefix>

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import importlib
import sys
from pathlib import Path

import numpy as np

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models").is_dir() and (p / "tools").is_dir())
sys.path.insert(0, str(REPO))
importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402
from models.dvmdostem.output_parser import read_output_spec  # noqa: E402

FLUXES = ("GPP", "INGPP", "NPP", "INNPP")
WRITTEN = ("on", "forced")      # an output_spec.csv cell that writes the variable at that time step


def tapes_of(case: Path, names, stage: str, steps=("Monthly", "Yearly")):
    """{variable: tape} from the run's own config/output_spec.csv: the first of `steps` the run writes it at."""
    spec = read_output_spec(case / "config" / "output_spec.csv")
    out = {}
    for v in names:
        states = spec[v].states if v in spec else {}
        step = next((s for s in steps if states.get(s) in WRITTEN), None)
        if step is None:
            sys.exit(f"ERROR: {case}/config/output_spec.csv writes {v} at none of {steps}")
        out[v] = f"{step.lower()}_{stage}"
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", action="append", required=True, help="LABEL=<case directory>")
    ap.add_argument("--type", type=int, required=True, help="1-based plant type")
    ap.add_argument("--year-start", type=int, required=True, help="first monthly record of the scored year")
    ap.add_argument("--stage", default="tr", help="the run stage whose tapes are read (tr: the transient)")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    a = ap.parse_args()

    be = registry.get_model("dvmdostem")
    year = slice(a.year_start, a.year_start + 12)
    rows = []
    for spec in a.run:
        label, _, path = spec.partition("=")
        row = {"run": label, "plant_type": a.type}
        tapes = tapes_of(Path(path), FLUXES, a.stage)
        tapes.update(tapes_of(Path(path), ("AVLN",), a.stage, steps=("Yearly",)))
        for f in FLUXES:
            ex = be.extract_history_variables(Path(path), [f], tape=tapes[f])
            s = be.select_group_series(ex[f], {"variable": f, "pft": a.type})
            # a monthly tape: the scored year's twelve records summed; a yearly tape: that year's record
            v = np.nansum(s[year]) if tapes[f].startswith("monthly") else s[a.year_start // 12]
            row[f"{f.lower()}_scored_year"] = round(float(v), 3)
        row["gpp_over_ingpp"] = round(row["gpp_scored_year"] / row["ingpp_scored_year"], 4) if row["ingpp_scored_year"] else ""
        row["npp_over_innpp"] = round(row["npp_scored_year"] / row["innpp_scored_year"], 4) if row["innpp_scored_year"] else ""
        # unlimited gross less unlimited net production: the year's maintenance and growth respiration
        row["ingpp_less_innpp"] = round(row["ingpp_scored_year"] - row["innpp_scored_year"], 3)
        # the pixel's soil available nitrogen in the scored year (whole pixel, yearly tape)
        av = np.asarray(be.extract_history_variables(Path(path), ["AVLN"], tape=tapes["AVLN"])["AVLN"])
        row["soil_available_n_scored_year"] = round(float(av[a.year_start // 12]), 4)
        rows.append(row)
    a.outdir.mkdir(parents=True, exist_ok=True)
    out = a.outdir / f"{a.prefix}_gpp_against_ingpp_type{a.type}.csv"
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}")
    for r in rows:
        print("  ".join(f"{k}={v}" for k, v in r.items()))


if __name__ == "__main__":
    main()
