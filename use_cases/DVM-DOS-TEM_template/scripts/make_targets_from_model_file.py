#!/usr/bin/env python
"""Write a DVM-DOS-TEM case's targets.yaml from one community type's entry of the model's own calibration targets file.

The model repository holds its developers' calibration targets in
`pyddt/src/pyddt/calibration/calibration_targets.py`, one entry per community type (CMT). This
script reads the entry whose `cmtnumber` is the case's, and writes one A2MC target for each
NON-ZERO value whose `meta` block names an output variable (`ncname`):

  per plant type            GPPAllIgnoringNitrogen -> INGPP, NPPAllIgnoringNitrogen -> INNPP, NPPAll -> NPP
  per plant type and part   VegCarbon -> VEGC, VegStructuralNitrogen -> VEGNSTR (Leaf, Stem, Root)
  per pixel                 CarbonShallow -> SHLWC, CarbonDeep -> DEEPC, CarbonMineralSum -> MINEC,
                            OrganicNitrogenSum -> ORGN, AvailableNitrogenSum -> AVLN

Left out, and listed in the output's header: a value of zero (a relative error against zero is
undefined), and a target whose `ncname` is not an output variable (`Nuptake` is `?`). The meta
block writes `VEGN` for structural nitrogen; the output the developers' own tool switches on for
it is `VEGNSTR`, which is what is written here.

Every target reads the yearly equilibrium tape and takes the mean of its last ten years.

Run (the case's site config sourced, for $A2MC_MODEL_PATH and $A2MC_DVMDOSTEM_CMT):
  python make_targets_from_model_file.py --out <targets.yaml> [--summary <summary.json>]

Author: Jing Tao with Claude Code
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

REL = "pyddt/src/pyddt/calibration/calibration_targets.py"
PER_PFT = {"GPPAllIgnoringNitrogen": "INGPP", "NPPAllIgnoringNitrogen": "INNPP", "NPPAll": "NPP"}
PER_PART = {"VegCarbon": ("VEGC", "g C m-2"), "VegStructuralNitrogen": ("VEGNSTR", "g N m-2")}
PER_PIXEL = {"CarbonShallow": ("SHLWC", "g C m-2"), "CarbonDeep": ("DEEPC", "g C m-2"),
             "CarbonMineralSum": ("MINEC", "g C m-2"), "OrganicNitrogenSum": ("ORGN", "g N m-2"),
             "AvailableNitrogenSum": ("AVLN", "g N m-2")}
NOT_SCORED = ("Nuptake", "MossDeathC")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--checkout", default=os.environ.get("A2MC_MODEL_PATH"))
    ap.add_argument("--cmt", type=int, default=int(os.environ.get("A2MC_DVMDOSTEM_CMT") or 0))
    ap.add_argument("--site", default=Path(os.environ.get("A2MC_USE_CASE_DIR") or "MySite").name,
                    help="the case directory name, which the targets validator holds the `site:` key to")
    ap.add_argument("--out", required=True)
    ap.add_argument("--summary")
    a = ap.parse_args()
    src = Path(a.checkout or "") / REL
    if not src.is_file() or not a.cmt:
        sys.exit(f"ERROR: need the model checkout ({src}) and a community type (--cmt)")
    spec = importlib.util.spec_from_file_location("calibration_targets", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    found = [(k, v) for k, v in mod.calibration_targets.items() if k != "meta" and v.get("cmtnumber") == a.cmt]
    if len(found) != 1:
        sys.exit(f"ERROR: {len(found)} entries of {REL} have cmtnumber {a.cmt}; the case needs exactly one")
    entry_name, e = found[0]
    names = e["PFTNames"]
    commit = subprocess.run(["git", "-C", a.checkout, "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True).stdout.strip()

    targets, skipped_zero, summary = [], [], {"entry": entry_name, "cmt": a.cmt, "commit": commit, "groups": {}}

    def add(key, variable, value, units, what, pft=None, part=None):
        if not value:
            skipped_zero.append(key)
            return
        lines = [f"  {key}:", f"    variable: {variable}"]
        if pft is not None:
            lines.append(f"    pft: {pft}")
        if part is not None:
            lines.append(f"    compartment: {part}")
        lines += ["    tape: yearly_eq", "    window: [-10, -1]", "    reduce: mean", f"    observed: {value}",
                  f'    units: "{units}"', f'    description: "{what}"', ""]
        targets.append("\n".join(lines))
        summary["groups"][variable] = summary["groups"].get(variable, 0) + 1

    for src_key, var in PER_PFT.items():
        for i, v in enumerate(e[src_key]):
            add(f"{var.lower()}_pft{i + 1}", var, v, "g C m-2 yr-1", f"{src_key} of {names[i] or 'plant type ' + str(i + 1)} (the model's PFT{i})", pft=i + 1)
    for src_key, (var, units) in PER_PART.items():
        for part in ("Leaf", "Stem", "Root"):
            for i, v in enumerate(e[src_key][part]):
                add(f"{var.lower()}_{part.lower()}_pft{i + 1}", var, v, units, f"{src_key} {part} of {names[i] or 'plant type ' + str(i + 1)} (the model's PFT{i})", pft=i + 1, part=part.lower())
    for src_key, (var, units) in PER_PIXEL.items():
        add(var.lower(), var, e[src_key], units, f"{src_key}, whole pixel")

    summary.update(n_targets=len(targets), n_skipped_zero=len(skipped_zero), not_scored=[k for k in NOT_SCORED if k in e])
    head = f"""# =============================================================================
# {a.site}: calibration targets for DVM-DOS-TEM community type {a.cmt} ("{entry_name}")
# =============================================================================
# WRITTEN BY make_targets_from_model_file.py from the model's own targets file,
#   {REL}
# at commit {commit}, entry "{entry_name}" (cmtnumber {a.cmt}). Edit the source or the script, not this file.
#
# The source gives NO uncertainty, measurement year or citation for any value (its `ref` fields
# are empty). Each target is a snapshot compared with the mean of the last ten years of the
# equilibrium stage.
#
# {len(targets)} targets. Left out: {len(skipped_zero)} value(s) of zero (a relative error against zero is
# undefined); and {', '.join(k for k in NOT_SCORED if k in e)} (Nuptake names no output variable in the source;
# MossDeathC is zero).
#
# pft is the plant type column, 1 to 10 (the model's PFT0 to PFT9): {', '.join(f'{i + 1} {n}' for i, n in enumerate(names) if n and not n.startswith('PFT'))}.
# =============================================================================

{'site'}: {a.site}
model: dvmdostem
observation_source: "DVM-DOS-TEM developers' calibration targets, {REL} at {commit}, entry '{entry_name}'"
observation_period: "not stated in the source"

grouping_axis: pft

cost_config:
  error_method: relative_error
  aggregation_method: rmsre
  tolerance: 0.20
  tolerance_type: relative

targets:

"""
    Path(a.out).write_text(head + "\n".join(targets))
    if a.summary:
        Path(a.summary).write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
