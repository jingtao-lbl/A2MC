#!/usr/bin/env python3
"""Run each ecosys deck for its first scene's first N days on the login node and report whether its state stays finite and reaches the condition it is probing.

A probe costs seconds and catches what a long run hides until its end: a NaN state runs to the end and exits 0. A
copy of each deck is cut to its first scene, and that scene's options file is given an end date N days in (line 2,
`DDMMYYYY`). The archived binary runs it with the stack unlimited (the default stack cannot hold the model's static
arrays) under a time limit. Then every per-cell output file is checked for NaN, and for each cell the first day its
snowpack (`SNOWPACK` on the daily water tape, mm of depth) is deeper than the snow-drift threshold is reported: snow
drift between cells applies only past that depth (`DPTHSX`, 0.075 m, `f77src/ecosys_core/watsub.f:77`), so a probe
of a multi-cell deck that never gets there has not tested the drift code. Choose N to reach the condition the probe is
for; give another column and threshold with `--column` and `--threshold`.

Each edited file keeps its own line endings. Run it on a login node only for a short probe, never a full run.

A deck whose first scenes write no daily output (to save the files of a long spin-up) gives a probe nothing to check;
`--output-on` gives the cut scene the output entries of the deck's first scene that writes any.

Usage (from the repository root; the binary is the archived one the site config names):
    python probe_deck_first_days.py --decks <decks dir> --names <deck> ... --binary <archived ecosys.x> \
        --days 60 --probe-root <dir> --out <json> [--runscript runscript] [--column SNOWPACK --threshold 75] [--timeout 900]
        [--output-on]
Author: Jing Tao with Claude Code
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / "models" / "ecosys").is_dir())
sys.path.insert(0, str(REPO))
from models.ecosys.deck import SCENE_LINES, parse_runscript  # noqa: E402
from models.ecosys.output_parser import output_file_name  # noqa: E402

WATER_ENTRY = 7      # the runscript's daily water output-control entry, of the ten (6 carbon, 7 water, 8 N, 9 P, 10 heat)


def read_lines(path: Path):
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    return raw.decode("ascii").split(eol), eol


def cut(deck: Path, probe: Path, runscript: str, days: int, output_on: bool = False) -> str:
    """Copy the deck to `probe`, keep its first scene only, and end that scene `days` days in.

    With `output_on`, a first scene whose five daily output entries are all `NO` (a deck that writes
    nothing in its early scenes) takes the entries of the deck's first scene that writes any, so the
    probe has files to check."""
    parsed = parse_runscript(deck, runscript)
    first = parsed.scenes[0]
    shutil.copytree(deck, probe)
    rs, eol = read_lines(probe / runscript)
    scene = rs[5:5 + SCENE_LINES]
    if scene[1].split()[0] != first.options:
        raise SystemExit(f"{deck / runscript}: the first scene does not start on line 6 as the probe expects")
    daily = slice(SCENE_LINES - 5, SCENE_LINES)       # the scene's last five lines: daily carbon, water, N, P, heat
    if output_on and all(v.strip().upper() == "NO" for v in scene[daily]):
        writer = next((s for s in parsed.scenes if any(o.upper() != "NO" for o in s.outputs[-5:])), None)
        if writer is None:
            raise SystemExit(f"{deck / runscript}: no scene writes daily output, so --output-on has nothing to copy")
        scene[daily] = list(writer.outputs[-5:])
    (probe / runscript).write_bytes(eol.join(rs[:3] + ["1 1", "1 1"] + scene + ["0 0", ""]).encode("ascii"))
    ol, eol = read_lines(probe / first.options)
    start = dt.datetime.strptime(ol[0].strip()[:8], "%d%m%Y")
    ol[1] = (start + dt.timedelta(days=days - 1)).strftime("%d%m%Y")
    (probe / first.options).write_bytes(eol.join(ol).encode("ascii"))
    return ol[1]


def scan(f: Path, column=None, threshold=None):
    """(rows, NaN values, first day the column exceeds the threshold) of one daily file."""
    text = f.read_text().split("\n")
    head = text[0].split()
    k = head.index(column) if column and column in head else None
    n_rows, n_nan, first_over = 0, 0, None
    for ln in text[1:]:
        t = ln.split()
        if not t:
            continue
        n_rows += 1
        n_nan += sum("nan" in v.lower() for v in t[2:])
        if k is not None and first_over is None and "nan" not in t[k].lower() and float(t[k]) > threshold:
            first_over = float(t[0])
    return n_rows, n_nan, first_over


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--decks", type=Path, required=True)
    ap.add_argument("--names", nargs="+", required=True)
    ap.add_argument("--binary", required=True)
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--probe-root", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--runscript", default="runscript")
    ap.add_argument("--column", default="SNOWPACK", help="a column of the daily water tape, reported per cell")
    ap.add_argument("--threshold", type=float, default=75.0, help="in the column's own units (SNOWPACK: mm of depth)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds")
    ap.add_argument("--output-on", action="store_true",
                    help="give a first scene that writes no daily output the entries of the first scene that does")
    a = ap.parse_args(argv)
    results = {}
    for name in a.names:
        probe = a.probe_root / name
        end = cut(a.decks / name, probe, a.runscript, a.days, a.output_on)
        rs = parse_runscript(probe, a.runscript)
        scene = rs.scenes[0]
        t0 = dt.datetime.now()
        rc = subprocess.run(["bash", "-c", f"ulimit -s unlimited; mkdir -p outputs; "
                             f"timeout {a.timeout} {a.binary} < {a.runscript} > ecosys.log 2>&1"], cwd=str(probe)).returncode
        secs = round((dt.datetime.now() - t0).total_seconds(), 1)
        per_cell = sorted((probe / "outputs").glob("*.txt"))
        nan_files = {f.name: scan(f)[1] for f in per_cell}
        nan_files = {k: v for k, v in nan_files.items() if v}
        over = {}
        ctl = scene.outputs[WATER_ENTRY - 1]
        if ctl.upper() != "NO" and scene.year is not None:
            for c, r in rs.cells:
                f = probe / "outputs" / output_file_name(c, r, 0, scene.year, ctl)
                over[f"{c},{r}"] = scan(f, a.column, a.threshold)[2] if f.is_file() else "no file"
        results[name] = {"end_date": end, "exit": rc, "seconds": secs, "per_cell_files": len(per_cell),
                         "files_with_nan": nan_files, f"first_day_{a.column}_over_{a.threshold:g}": over}
        print(name, json.dumps(results[name]))
    a.out.write_text(json.dumps(results, indent=1) + "\n")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
