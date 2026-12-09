#!/usr/bin/env python3
"""Split a one-row multi-cell ecosys deck into one one-cell deck per cell, each cell alone with its own width, slope, soil and management.

Why a transect's uncoupled twin is built this way. On a grid of more than one cell, setting the lateral-exchange
option `NCNG` to 3 in the site file leaves the distances between cells unset (`f77src/ecosys_core/starts.f:662`,
`:688`), and the snow-drift code still divides by them for every neighbour (`f77src/ecosys_core/watsub.f:2941`), so
the state goes NaN once a snowpack is deeper than the snow routine's threshold. A one-cell deck has no neighbour and
never reaches that code. Deck `<prefix><c>` is the source deck with every rectangle narrowed to cell 1 and that cell
given cell c's inputs:

  runscript, line 1        `1 1 1 1` and the rest of the line unchanged
  site file, record 5      cell c's column width only; every other record unchanged
  topography file          the block covering cell c, written `1 1 1 1`, with its aspect, slope (0 with --flatten),
                           initial snow depth and soil file
  every soil- and plant-   the block covering cell c, written `1 1 1 1` (plant management keeps its plant-type count);
  management file the      where several blocks cover the cell the last one is kept, as the model's reader lets a
  scenes name              later block overwrite an earlier one

Every other file is copied unchanged, and each edited file keeps its own line endings. A grid of more than one row is
refused. With `--run-root` each deck is made a case through the ecosys backend's own `create_case`.

Usage (from the repository root; source the case's site config first when making cases):
    python split_deck_into_one_cell_decks.py --deck <multi-cell deck> --out <decks root> --prefix <deck name prefix> \
        [--cells 1 2 ...] [--flatten] [--runscript runscript] [--run-root <runs dir> --case-prefix <name> [--cases-only]]
Author: Jing Tao with Claude Code
"""
import argparse
import importlib
import json
import os
import shutil
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models" / "ecosys").is_dir())
sys.path.insert(0, str(REPO))
from models.ecosys.deck import parse_runscript  # noqa: E402


def read_lines(path: Path):
    """The file's lines without their ends, and the end it uses, so a rewrite keeps it."""
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("ascii").split(eol), eol


def write_lines(path: Path, lines, eol: str):
    path.write_bytes(eol.join(lines).encode("ascii"))


def ints(line: str, n: int):
    return [int(x) for x in line.replace(",", " ").split()[:n]]


def covering_block(blocks, cell: int, row: int):
    """The last (rectangle, other lines) whose rectangle holds (cell, row)."""
    hit = [b for b in blocks if b[0][0] <= cell <= b[0][2] and b[0][1] <= row <= b[0][3]]
    if not hit:
        raise SystemExit(f"no block covers cell ({cell}, {row})")
    return hit[-1]


def management_blocks(lines, plant: bool):
    """[(rectangle and count, [first line, names line or nothing])] of a soil- or plant-management file."""
    body = [ln for ln in lines if ln.strip()]
    out, i = [], 0
    while i < len(body):
        head = ints(body[i], 5 if plant else 4)
        n = 2 if (not plant or head[4] > 0) else 1
        out.append((head, body[i:i + n]))
        i += n
    return out


def one_cell(src: Path, out: Path, runscript: str, cell: int, flatten: bool) -> dict:
    rs = parse_runscript(src, runscript)
    row = rs.grid[1]
    out.mkdir(parents=True, exist_ok=False)
    for p in src.iterdir():
        if p.is_file():
            shutil.copy2(p, out / p.name)

    lines, eol = read_lines(out / runscript)
    head = lines[0].replace(",", " ").split()
    lines[0] = " ".join(["1", "1", "1", "1"] + head[4:])
    write_lines(out / runscript, lines, eol)

    lines, eol = read_lines(out / rs.site)
    widths = lines[4].split()
    width = widths[cell - 1]
    lines[4] = width
    ncng = lines[2].split()[3]
    write_lines(out / rs.site, lines, eol)

    tp, eol = read_lines(src / rs.topography)
    tp = [ln for ln in tp if ln.strip()]
    blocks = [(ints(tp[i], 4), [tp[i], tp[i + 1]]) for i in range(0, len(tp), 2)]
    _, (fields_line, soil_line) = covering_block(blocks, cell, row)
    fields = fields_line.split()
    slope_before = fields[5]
    if flatten:
        fields[5] = "0.0"
    write_lines(out / rs.topography, [" ".join(["1", "1", "1", "1"] + fields[4:]), soil_line, ""], eol)

    managed = {}
    names = {(s.soil_management, False) for s in rs.scenes} | {(s.plant_management, True) for s in rs.scenes}
    for name, plant in sorted(names):
        if name.upper() == "NO":
            continue
        ml, eol = read_lines(src / name)
        head, block = covering_block(management_blocks(ml, plant), cell, row)
        first = block[0].replace(",", " ").split()
        block = [" ".join(["1", "1", "1", "1"] + first[4:])] + block[1:]
        write_lines(out / name, block + [""], eol)
        managed[name] = head
    manifest = {"from": str(src), "cell": [cell, row], "width_m": float(width), "aspect": fields[4],
                "slope": fields[5], "slope_in_source": slope_before, "soil_file": soil_line.split()[0],
                "lateral_switch_NCNG": ncng, "management_blocks_kept": managed}
    (out / "deck_manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--deck", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="the folder the one-cell decks are written in")
    ap.add_argument("--prefix", required=True, help="deck <prefix><c> for cell c")
    ap.add_argument("--cells", type=int, nargs="+", default=None, help="default: every cell of the row")
    ap.add_argument("--flatten", action="store_true", help="set each one-cell deck's slope to 0")
    ap.add_argument("--runscript", default="runscript")
    ap.add_argument("--run-root", type=Path, default=None)
    ap.add_argument("--case-prefix", default=None, help="case <case-prefix><c>; required with --run-root")
    ap.add_argument("--cases-only", action="store_true", help="the decks exist; only make the cases")
    a = ap.parse_args(argv)
    rs = parse_runscript(a.deck, a.runscript)
    nhw, nvn, nhe, nvs = rs.grid
    if nvn != nvs:
        raise SystemExit(f"the grid has rows {nvn} to {nvs}; only a one-row deck is split")
    cells = a.cells or list(range(nhw, nhe + 1))
    decks = {c: a.out / f"{a.prefix}{c}" for c in cells}
    if not a.cases_only:
        for c, d in decks.items():
            print(f"{d.name}:", json.dumps(one_cell(a.deck, d, a.runscript, c, a.flatten)))
    if a.run_root:
        if os.environ.get("A2MC_MODEL") != "ecosys" or not a.case_prefix:
            raise SystemExit("--run-root needs --case-prefix and the case's site config sourced (A2MC_MODEL=ecosys)")
        importlib.import_module("models.ecosys")
        from models import registry
        backend = registry.get_model("ecosys")
        config = dict(os.environ, A2MC_OUTPUT_DIR=str(a.run_root))
        for c, d in decks.items():
            case = backend.create_case(f"{a.case_prefix}{c}", d, config)
            print(f"{a.case_prefix}{c}: {case}  final output checked: "
                  f"outputs/{backend.final_output(case, config.get('A2MC_ECOSYS_RUNSCRIPT', a.runscript))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
