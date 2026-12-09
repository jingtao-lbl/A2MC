#!/usr/bin/env python3
"""Check the ecosys output registry against the files a real run wrote, and inventory what it wrote.

visibility: public

The ecosys member of the per-model output-registry extractors (`scripts/extract_ecosim_outputs.py`,
`scripts/extract_pflotran_outputs.py`, `scripts/extract_ats_outputs.py`,
`scripts/extract_dvmdostem_outputs.py`).

WHERE THE REGISTRY COMES FROM. ecosys writes no history tape and no table of its outputs. Its
registry, `docs/ecosys-knowledge-base/ecosys_output_info_8e15619.yaml`, is written by hand from the
source: which header each control-file slot writes on each of the twenty tapes, and the column's
temporal meaning and area basis, which can only be read from the code. So this script does not
rebuild the registry. It checks the part a run can confirm, the column SET, as DVM-DOS-TEM's
`--check-run` does for its registry.

WHAT IT CHECKS. From a run directory it reads the runscript (which control file each of the ten
output-control entries names, `models/ecosys/deck.py`), each named control file (lines 3 to 102
switch slots 1 to 100 on or off; slots 1-50 are a tape's soil columns, 51-100 its plant columns),
and every per-cell file `<XX><YY><Z><YYYY><tape>.txt` under `outputs/`. For each file, the header
must be the tape's leading columns followed by the registry's names of the slots its control file
switches on, in slot order. A selected slot with no registry column, a header that differs, a
file whose suffix no output-control entry names, and one control file named by two entries are
each a problem, and the script exits 1. The header is read by its fixed widths (12, 8, 8 on
hourly tapes, then 16 per column), so a 16-character name with no space after it is still one
name. Landscape files (no `.txt`) are not checked.

`--inventory-out FILE` writes what the run wrote, per tape: the control file, the selected slots,
the header, and the files, years, cells and plant slots found.

Usage:
    python scripts/extract_ecosys_outputs.py --run <run directory> [--runscript runscript] \\
        [--registry docs/ecosys-knowledge-base/ecosys_output_info_8e15619.yaml] [--inventory-out FILE]

Exit codes: 0 the registry describes every file, 1 a problem was found, 2 an input is missing.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from models.ecosys.deck import parse_runscript  # noqa: E402
from models.ecosys.output_parser import ENTRY_TAPE, REGISTRY, registry, tape_name  # noqa: E402

_FILE_RE = re.compile(r"^0(?P<col>\d)0(?P<row>\d)(?P<z>\d)(?P<year>\d{4})(?P<suffix>.+)\.txt$")
N_SLOTS = 100
SOIL_SLOTS = range(1, 51)
PLANT_SLOTS = range(51, 101)


def control_entries(run: Path, runscript: str) -> Tuple[Dict[str, int], List[str]]:
    """{control-file name: output-control entry 1..10} over every scene, and any name two entries share."""
    rs = parse_runscript(run, runscript)
    entry_of: Dict[str, int] = {}
    problems: List[str] = []
    for scene in rs.scenes:
        for i, name in enumerate(scene.outputs, start=1):
            if not name or name.upper() == "NO":
                continue
            if entry_of.setdefault(name, i) != i:
                problems.append(f"control file '{name}' is named by output-control entries {entry_of[name]} "
                                f"and {i}: the model would write both tapes to one file name")
    return entry_of, problems


def selected_slots(control_file: Path) -> List[int]:
    """The slots a control file switches on: line k+2 holds YES or NO for slot k."""
    lines = control_file.read_text().replace("\r", "").split("\n")
    flags = [ln.strip().upper() for ln in lines[2:2 + N_SLOTS]]
    return [k for k, flag in enumerate(flags, start=1) if flag.startswith("YES")]


def header_names(line: str, hourly: bool) -> List[str]:
    """A header line by its fixed widths: A12 DOY, A8 DATE, [A8 HOUR], then A16 per column."""
    line = line.rstrip("\r\n")
    lead = [line[0:12], line[12:20]] + ([line[20:28]] if hourly else [])
    start = 28 if hourly else 20
    cols = [line[i:i + 16] for i in range(start, len(line), 16)]
    return [s.strip() for s in lead + cols if s.strip()]


def check_run(run: Path, runscript: str, registry_file: Path) -> Tuple[List[str], Dict[str, dict], int]:
    """(problems, inventory by tape, files checked) for one run directory."""
    reg = registry(str(registry_file))
    entry_of, problems = control_entries(run, runscript)
    suffix_of = {name[:7]: name for name in entry_of}          # the model keeps 7 characters of the name
    out_dir = run / "outputs"
    files = sorted(f for f in out_dir.iterdir() if _FILE_RE.match(f.name)) if out_dir.is_dir() else []
    if not files:
        return [f"no per-cell <XX><YY><Z><YYYY><tape>.txt file under {out_dir}"], {}, 0
    expected: Dict[Tuple[str, str], List[str]] = {}
    inventory: Dict[str, dict] = {}
    seen_headers: Dict[Tuple[str, Tuple[str, ...]], List[str]] = defaultdict(list)
    for f in files:
        m = _FILE_RE.match(f.name)
        name = suffix_of.get(m["suffix"])
        if name is None:
            problems.append(f"{f.name}: no output-control entry of {runscript} names a control file '{m['suffix']}'")
            continue
        kind = "soil" if m["z"] == "0" else "plant"
        tape = tape_name(kind, entry_of[name])
        t = reg["tapes"][tape]
        hourly = t["resolution"] == "hourly"
        if (tape, name) not in expected:
            slots = [k for k in selected_slots(run / name) if k in (SOIL_SLOTS if kind == "soil" else PLANT_SLOTS)]
            by_slot = {int(c["slot"]): c["name"] for c in t["columns"]}
            missing = [k for k in slots if k not in by_slot]
            for k in missing:
                problems.append(f"{tape}: control file '{name}' switches on slot {k}, which the registry has no column for")
            expected[(tape, name)] = list(t["leading_columns"]) + [by_slot.get(k, f"<slot {k}>") for k in slots]
            inventory[tape] = {"control_file": name, "output_control_entry": entry_of[name], "selected_slots": slots,
                               "expected_header": expected[(tape, name)], "files": 0, "years": set(),
                               "cells": set(), "plant_slots": set()}
        first = f.read_text().split("\n", 1)[0]
        if not first.strip():
            problems.append(f"{f.name}: empty file, no header")
            continue
        got = header_names(first, hourly)
        if got != expected[(tape, name)]:
            seen_headers[(tape, tuple(got))].append(f.name)
        inv = inventory[tape]
        inv["files"] += 1
        inv["years"].add(int(m["year"]))
        inv["cells"].add((int(m["col"]), int(m["row"])))
        if kind == "plant":
            inv["plant_slots"].add(int(m["z"]))
    for (tape, got), names in sorted(seen_headers.items()):
        exp = inventory[tape]["expected_header"]
        diff = next((i for i, (a, b) in enumerate(zip(got, exp)) if a != b), min(len(got), len(exp)))
        problems.append(f"{tape}: {len(names)} file(s) (first {names[0]}) differ from the registry at column {diff + 1}: "
                        f"file has {list(got[diff:diff + 3])}, the registry expects {exp[diff:diff + 3]} "
                        f"({len(got)} columns against {len(exp)})")
    for inv in inventory.values():
        inv["years"] = [min(inv["years"]), max(inv["years"])] if inv["years"] else []
        inv["cells"] = sorted(inv["cells"])
        inv["plant_slots"] = sorted(inv["plant_slots"])
    return problems, inventory, len(files)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", required=True, type=Path, help="a run directory holding the runscript and outputs/")
    ap.add_argument("--runscript", default="runscript", help="the runscript's name in the run directory (default runscript)")
    ap.add_argument("--registry", type=Path, default=REGISTRY, help="the output registry (default the committed one)")
    ap.add_argument("--inventory-out", type=Path, default=None, help="write what the run wrote, per tape, as JSON")
    a = ap.parse_args(argv)
    for p in (a.run / a.runscript, a.registry):
        if not p.is_file():
            print(f"ERROR: {p} not found", file=sys.stderr)
            return 2
    problems, inventory, n = check_run(a.run, a.runscript, a.registry)
    if a.inventory_out:
        a.inventory_out.parent.mkdir(parents=True, exist_ok=True)
        a.inventory_out.write_text(json.dumps({"run": str(a.run), "registry": str(a.registry), "files_checked": n,
                                               "tapes": inventory}, indent=1) + "\n")
        print(f"wrote {a.inventory_out}")
    tapes = ", ".join(f"{t} ({v['files']} files, {len(v['selected_slots'])} columns)" for t, v in sorted(inventory.items()))
    print(f"{n} per-cell file(s) under {a.run / 'outputs'}; tapes: {tapes or 'none'}")
    if problems:
        print(f"ERROR: the registry does not describe the run ({len(problems)} problem(s)):", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 1
    print("the registry describes every per-cell file: each header is its tape's leading columns and the "
          "selected slots' names, in slot order")
    return 0


if __name__ == "__main__":
    sys.exit(main())
