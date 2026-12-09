#!/usr/bin/env python3
"""Set each cell of one or more ecosys runs beside a per-cell reference table: one output column, summed over chosen plant slots, as its window maximum and one day's value, and their ratio to the reference.

The reference is a table with one row per cell and one column per group, such as a published run's per-cell model
output or field data mapped to cells: after `--skip-lines` title lines comes a header line whose first column labels
the cells, then one row per cell. Each `--cell <label>=<run dir>:<column>[,<row>]` maps a reference row to a cell of a
run, so a reference cell can be matched to a cell of a coupled multi-cell run or to the one cell of a one-cell run.
Each `--group "<reference column>=<slots>"` maps a reference column to the plant slots it sums, in the order the run's
plant-management file names them; give `0` for a soil tape, whose columns belong to the cell, not to a plant slot.

The run's daily series is read through the ecosys backend (`extract_history_variables`, `select_group_series`), which
indexes it by year, day, cell and plant slot. A plant row is written only while that plant type is present (the output
registry's `plant_rows_only_when_alive`), so a slot with no plants adds nothing to a sum. The window is in days of the
year, inclusive, and `--day` adds one day's value beside it.

Usage (from the repository root, with the case's site config sourced):
    python compare_cells_with_reference.py --reference <table.csv> --variable <column> --tape <registry tape> \
        --year <year> --cell <label>=<run dir>:<column>[,<row>] ... --group "<column>=<slot>[,<slot>...]" ... \
        [--skip-lines 1] [--window 152 273] [--day <doy>] [--runscript runscript] --out <csv>
Author: Jing Tao with Claude Code
"""
import argparse
import csv
import importlib
import os
import sys
from pathlib import Path

import numpy as np

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models" / "ecosys").is_dir())
sys.path.insert(0, str(REPO))


def reference_table(path: Path, skip: int, labels):
    """{label: {column: value}} for the rows whose first column is one of `labels`."""
    rows = [r for r in csv.reader(open(path, encoding="utf-8-sig")) if r]
    head = [h.strip() for h in rows[skip]]
    out = {}
    for r in rows[skip + 1:]:
        label = r[0].strip()
        if label in labels:
            out[label] = {h: float(v) for h, v in zip(head[1:], r[1:]) if v.strip()}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reference", required=True, type=Path)
    ap.add_argument("--skip-lines", type=int, default=1, help="title lines before the header line")
    ap.add_argument("--variable", required=True, help="the output column, as the tape's header names it")
    ap.add_argument("--tape", required=True, help="the output registry's daily tape, e.g. plant_daily_carbon")
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--cell", required=True, nargs="+", help="<label>=<run dir>:<column>[,<row>]")
    ap.add_argument("--group", required=True, action="append", help='"<reference column>=<slot>[,<slot>...]"')
    ap.add_argument("--window", type=int, nargs=2, default=[152, 273], metavar=("FIRST_DAY", "LAST_DAY"))
    ap.add_argument("--day", type=int, default=None)
    ap.add_argument("--runscript", default="runscript")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    os.environ.setdefault("A2MC_ECOSYS_RUNSCRIPT", a.runscript)
    importlib.import_module("models.ecosys")
    from models import registry
    be = registry.get_model("ecosys")
    groups = []
    for g in a.group:
        col, slots = g.rsplit("=", 1)
        groups.append((col.strip(), [int(s) for s in slots.split(",")]))
    cells = []
    for spec in a.cell:
        label, rest = spec.split("=", 1)
        run, where = rest.rsplit(":", 1)
        col_row = [int(x) for x in where.split(",")]
        cells.append((label, Path(run), col_row[0], col_row[1] if len(col_row) > 1 else 1))
    ref = reference_table(a.reference, a.skip_lines, {c[0] for c in cells})
    extracted, out = {}, []
    lo, hi = a.window
    for label, run, column, row in cells:
        if run not in extracted:
            extracted[run] = be.extract_history_variables(run, [a.variable], tape=a.tape)[a.variable]
        for col, slots in groups:
            target = {"variable": a.variable, "cell": [column, row], "year": a.year}
            if slots != [0]:
                target["pfts"] = slots
            s = np.asarray(be.select_group_series(extracted[run], target), dtype=float)
            win = s[lo:hi + 1]
            peak = float(np.nanmax(win)) if np.isfinite(win).any() else float("nan")
            r = ref[label][col]
            row_out = {"cell": label, "run": run.name, "run_cell": f"{column},{row}", "reference": a.reference.name,
                       "group": col, "slots": "+".join(map(str, slots)), "reference_value": r,
                       f"window_{lo}_{hi}_max": round(peak, 4)}
            if a.day is not None:
                row_out[f"day_{a.day}"] = round(float(s[a.day]), 4)
            row_out["window_max_over_reference"] = round(peak / r, 4) if r else float("nan")
            out.append(row_out)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for r in out:
        print(r)
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
