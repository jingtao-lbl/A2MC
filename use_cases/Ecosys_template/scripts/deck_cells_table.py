#!/usr/bin/env python3
"""Print an ecosys deck's per-cell inputs as one labeled table: each cell's widths from the site file and every field of the topography-file block covering it, with its soil file.

Why a table rather than the files themselves. The topography file is a sequence of two-line blocks: a rectangle of
cells, its aspect, slope, an unused slope and an initial snow depth, then the soil file every cell of the rectangle
reads (`f77src/ecosys_core/readi.f:158-160`). Printed raw, the numbers sit unlabeled beside the four rectangle indices,
and a difference between cells in any of them is easy to miss when writing what sets one cell apart from another.
This prints one row per cell with each field under the name the reader gives it, and a last line naming every field
whose value differs between the cells listed, so a statement about what differs is checked against all of them.

Fields (the ecosys codebase wiki, `02_inputs_and_initialization/site_and_topography_files.md`):
  DHI, DVI   the site file's records 5 and 6: the column's west-east width and the row's north-south width (m)
  ASPX       aspect as a compass bearing (degrees)
  SL0        slope (degrees), the one the model uses
  SLX        a second slope, read and never used
  DPTHSX     initial snowpack depth (m)
  soil file  the soil file the cell reads
  block      which topography block covers the cell; where several do, the last one, as the reader overwrites

Usage (from the repository root):
    python deck_cells_table.py --deck <deck folder> [--runscript runscript] [--cells 3 4 5] [--out <file>]
Author: Jing Tao with Claude Code
"""
import argparse
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models" / "ecosys").is_dir())
sys.path.insert(0, str(REPO))
from models.ecosys.deck import parse_runscript  # noqa: E402

TOPO_FIELDS = ["ASPX", "SL0", "SLX", "DPTHSX"]


def lines_of(path: Path):
    return [ln for ln in path.read_text(encoding="ascii").splitlines() if ln.strip()]


def topography_blocks(path: Path):
    """[(rectangle NH1 NV1 NH2 NV2, {field: value}, soil file)] in file order."""
    tp = lines_of(path)
    out = []
    for i in range(0, len(tp) - 1, 2):
        vals = tp[i].replace(",", " ").split()
        rect = [int(v) for v in vals[:4]]
        fields = dict(zip(TOPO_FIELDS, vals[4:8]))
        out.append((rect, fields, tp[i + 1].split()[0]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--deck", type=Path, required=True)
    ap.add_argument("--runscript", default="runscript")
    ap.add_argument("--cells", type=int, nargs="+", default=None,
                    help="columns of the deck's first row to list (default: every column of the grid)")
    ap.add_argument("--out", type=Path, default=None, help="also write the table to this file")
    a = ap.parse_args(argv)

    rs = parse_runscript(a.deck, a.runscript)
    nhw, nvn, nhe, nvs = rs.grid
    site = lines_of(a.deck / rs.site)
    dhi = site[4].split()
    dvi = site[5].split()
    blocks = topography_blocks(a.deck / rs.topography)

    rows = []
    for ny in range(nvn, nvs + 1):
        for nx in (a.cells or range(nhw, nhe + 1)):
            hit = [(k, b) for k, b in enumerate(blocks, 1)
                   if b[0][0] <= nx <= b[0][2] and b[0][1] <= ny <= b[0][3]]
            if not hit:
                raise SystemExit(f"no topography block covers cell ({nx}, {ny})")
            k, (rect, fields, soil) = hit[-1]
            row = {"cell": f"{nx},{ny}", "DHI": dhi[nx - 1], "DVI": dvi[ny - 1]}
            row.update(fields)
            row.update({"soil file": soil, "block": str(k)})
            rows.append(row)

    cols = ["cell", "DHI", "DVI"] + TOPO_FIELDS + ["soil file", "block"]
    width = {c: max(len(c), *(len(r.get(c, "")) for r in rows)) for c in cols}
    text = ["  ".join(c.ljust(width[c]) for c in cols)]
    text += ["  ".join(r.get(c, "").ljust(width[c]) for c in cols) for r in rows]
    differs = [c for c in cols[1:] if c != "block" and len({r.get(c) for r in rows}) > 1]
    text.append("")
    text.append(f"deck {a.deck}; site file {rs.site}; topography file {rs.topography}")
    text.append("differs between the cells listed: " + (", ".join(differs) if differs else "nothing"))
    out = "\n".join(text) + "\n"
    print(out, end="")
    if a.out:
        a.out.write_text(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
