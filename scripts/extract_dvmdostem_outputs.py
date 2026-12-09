#!/usr/bin/env python3
"""Build dvmdostem_output_info_<commit>.json, the commit-pinned registry of DVM-DOS-TEM's output variables.

visibility: public

The DVM-DOS-TEM member of the per-model output-registry extractors (`scripts/extract_ecosim_outputs.py`,
`scripts/extract_pflotran_outputs.py`, `scripts/extract_ats_outputs.py`).

WHERE THE REGISTRY COMES FROM. The model has no history tape to read. Which variables it can
write, and at which resolution, is its own table `config/output_spec.csv` in the source tree, one
row per variable; a run writes one NetCDF file per variable it has switched on. So the registry
is that table at a commit, and it is MODEL-scoped: it does not depend on a case. What a case
switches on is the case's own copy of the table, not this file.

WHAT IS WRITTEN. One JSON holding the commit, the source file, and for each variable its name,
description, units, the state of each of its six resolution columns (`invalid`, `available`,
`on`, `forced`), and what follows from them: its time steps, its axes, its NetCDF dimensions.
`models/dvmdostem/output_parser.py` reads this file back into the same records.

`--check-run DIR` compares the registry with the files a real run wrote under `DIR/output`: every
`<Name>_<step>_<stage>.nc` there must be a variable the registry knows, at a time step and with
the dimensions the registry says, or the script exits 1. That is the test that the table
describes what the model does.

Usage:
    python scripts/extract_dvmdostem_outputs.py --checkout <dvm-dos-tem checkout> \\
        [--out docs/dvmdostem-knowledge-base/dvmdostem_output_info_<commit>.json] [--check-run <run dir>]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from models.dvmdostem.output_parser import STAGES, read_output_spec  # noqa: E402

SPEC_REL = "config/output_spec.csv"
_FILE_RE = re.compile(r"^(?P<name>[A-Za-z0-9]+)_(?P<step>yearly|monthly|daily)_(?P<stage>%s)\.nc$" % "|".join(STAGES))


def head_commit(checkout: Path) -> str:
    r = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"ERROR: {checkout} is not a git checkout: {r.stderr.strip()}")
    return r.stdout.strip()


def build_registry(checkout: Path, commit: str, today: str) -> dict:
    spec = checkout / SPEC_REL
    if not spec.is_file():
        raise SystemExit(f"ERROR: {spec} not found; is {checkout} a dvm-dos-tem checkout?")
    variables = read_output_spec(spec)
    return {
        "registry_schema_version": 1, "model": "dvmdostem", "model_commit": commit, "generated": today,
        "source_file": SPEC_REL,
        "scope_note": "MODEL-scoped: the model's own table of what it can write, at this commit. "
                      "What a case writes is its own copy of the table with variables switched on.",
        "format_note": "A run writes one NetCDF file per variable, <Name>_<yearly|monthly|daily>_<stage>.nc, "
                       "stage one of %s. A column state is invalid, available, on or forced." % ", ".join(STAGES),
        "n_variables": len(variables),
        "variables": [v.to_dict() for v in variables.values()],
    }


def check_run(registry: dict, run_dir: Path) -> list:
    """Problems found comparing the registry with the output files of a real run."""
    import netCDF4 as nc
    by_name = {v["name"]: v for v in registry["variables"]}
    out_dir = run_dir / "output"
    files = sorted(f for f in out_dir.iterdir() if _FILE_RE.match(f.name)) if out_dir.is_dir() else []
    if not files:
        return [f"no <Name>_<step>_<stage>.nc file under {out_dir}"]
    problems = []
    for f in files:
        m = _FILE_RE.match(f.name)
        v = by_name.get(m["name"])
        if v is None:
            problems.append(f"{f.name}: the registry has no variable {m['name']}")
            continue
        if m["step"] not in v["time_steps"]:
            problems.append(f"{f.name}: the registry says {m['name']} cannot be written {m['step']}")
        with nc.Dataset(f) as d:
            if m["name"] not in d.variables:
                problems.append(f"{f.name}: holds no variable named {m['name']}")
                continue
            dims = list(d.variables[m["name"]].dimensions)
        allowed = set(v["dimensions"])
        if not set(dims) <= allowed or dims[0] != "time" or dims[-2:] != ["y", "x"]:
            problems.append(f"{f.name}: dimensions {dims} are not within the registry's {v['dimensions']}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--checkout", required=True, type=Path, help="the dvm-dos-tem source checkout")
    ap.add_argument("--out", type=Path, default=None,
                    help="default docs/dvmdostem-knowledge-base/dvmdostem_output_info_<commit8>.json")
    ap.add_argument("--check-run", type=Path, default=None, help="a run directory whose output/ is compared")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    a = ap.parse_args(argv)

    commit = head_commit(a.checkout)
    reg = build_registry(a.checkout, commit, a.today)
    if a.check_run:
        problems = check_run(reg, a.check_run)
        if problems:
            print("ERROR: the registry does not describe the run; nothing written:", file=sys.stderr)
            for p in problems:
                print(f"  {p}", file=sys.stderr)
            return 1
        print(f"checked against the files of {a.check_run}/output: they agree")
    out = a.out or REPO / "docs" / "dvmdostem-knowledge-base" / f"dvmdostem_output_info_{commit[:8]}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reg, indent=1) + "\n")
    n = reg["n_variables"]
    by = {k: sum(1 for v in reg["variables"] if v["dimension_level"] == k)
          for k in ("site", "pft", "pft_compartment", "layer")}
    print(f"wrote {out}: {n} variables at commit {commit[:8]} ({by})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
