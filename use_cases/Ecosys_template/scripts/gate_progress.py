#!/usr/bin/env python3
"""Report how far a packed ecosys submission's cases have run, one summary line per poll, for a Monitor to read.

For each case directory of a worklist it reads the last `NOW EXECUTING DAY d OF YEAR y` line of the case's
`ecosys.log` (the model's progress line), its A2MC_STARTED / A2MC_COMPLETED / A2MC_FAILED markers, and whether the
newest daily water file (`*dw.txt`) holds a NaN, since a NaN state writes no error and runs to the end. One line per
poll: how many cases have started, finished or failed; the slowest and the fastest case, each with the year and day
it has reached, then the median as a decimal year; the cases with a NaN; and the hours since the first case started.
The range leads, in years and days, because a median or a decimal year (1952.75 is still 1952) relayed as every
case's position overstates the slowest case's progress. With `--named` it adds the year of each named case (the baseline
and the corners). With `--csv` each poll also appends one row per case, so a pace can be computed afterwards.

With `--years FIRST LAST` (the deck's first and last simulated year) it adds when the last case would finish at its pace
so far, and with `--full-run-hours H` (the slowest case's full-run estimate that `pace_from_probe.py` writes) when it
would finish at that estimate. Both are printed because a deck's later years can run slower than its first ones, so a
projection from the pace so far is the early end of the range. Each case's end is projected from its own start (its
A2MC_STARTED marker) and the latest is printed, since the cases of one worklist can start at different times: two nodes
of one job, started apart, share a worklist. A case's pace counts once it has run MIN_PACE_SECONDS, because its first
minutes are mostly start-up. The `hours` field and the CSV's `hours_since_first_start` stay counted from the first start.

It exits when the process that started it does (the Monitor's shell, `--owner`, default the parent), checking every
30 s, so an expired Monitor leaves no copy running.

Usage:
    python3 gate_progress.py --worklist <file> [--interval 1800] [--named <case> ...] [--csv <file>] [--once]
                             [--years <first> <last>] [--full-run-hours <h>]

Author: Jing Tao with Claude Code
"""
import argparse
import os
import re
import statistics
import sys
import time
from pathlib import Path

PROGRESS = re.compile(rb"NOW EXECUTING DAY\s+(\d+)\s+OF YEAR\s+(\d+)")
MIN_PACE_SECONDS = 600


def year_of(log: Path):
    """(year, day) of the last progress line in the log's tail, or None."""
    try:
        with open(log, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 8192))
            tail = fh.read()
    except OSError:
        return None
    hits = PROGRESS.findall(tail)
    return (int(hits[-1][1]), int(hits[-1][0])) if hits else None


def nan_in_newest_water(case: Path) -> bool:
    files = sorted((case / "outputs").glob("*dw.txt"), key=lambda p: p.stat().st_mtime) if (case / "outputs").is_dir() else []
    if not files:
        return False
    try:
        return re.search(rb"(?i)\bnan\b", files[-1].read_bytes()) is not None
    except OSError:
        return False


def projected_ends(now, starts, progress, span, full_run_hours):
    """When the last case finishes, each case timed from its own start: at its pace so far (needs --years) and at the
    probe's estimate. `starts` maps a started case to its start time, `progress` to its (year, day) where it has one."""
    def clock(t):
        return time.strftime("%m-%d_%H:%M", time.localtime(t))
    parts = []
    if span:
        first, last = span
        ends = []
        for name, (y, d) in progress.items():
            done = y + d / 366.0 - first
            elapsed = now - starts[name]
            if done > 0 and elapsed >= MIN_PACE_SECONDS:
                ends.append(starts[name] + elapsed * (last + 1 - first) / done)
        if ends:
            parts.append(f"slowest_end_at_pace={clock(max(ends))}")
    if full_run_hours and starts:
        parts.append(f"slowest_end_at_probe={clock(max(starts.values()) + full_run_hours * 3600)}")
    return parts


def poll(cases, named, csv_path, span=None, full_run_hours=None):
    now = time.time()
    started = [c for c in cases if (c / "A2MC_STARTED").exists()]
    done = [c for c in cases if (c / "A2MC_COMPLETED").exists()]
    failed = [c for c in cases if (c / "A2MC_FAILED").exists()]
    years = {c.name: year_of(c / "ecosys.log") for c in started}
    reached = sorted((y, name) for name, y in years.items() if y)
    ys = [y[0] + y[1] / 366.0 for y, _ in reached]
    nans = [c.name for c in started if nan_in_newest_water(c)]
    starts = {c.name: (c / "A2MC_STARTED").stat().st_mtime for c in started}
    t0 = min(starts.values(), default=now)
    hours = (now - t0) / 3600.0
    parts = [f"PROGRESS {time.strftime('%Y-%m-%d %H:%M')}", f"hours={hours:.2f}",
             f"started={len(started)}/{len(cases)}", f"done={len(done)}", f"failed={len(failed)}"]
    if reached:
        (y0, d0), slow = reached[0]
        (y1, d1), fast = reached[-1]
        parts.append(f"slowest={slow}@{y0}d{d0} fastest={fast}@{y1}d{d1} median_year={statistics.median(ys):.2f}")
        parts.extend(projected_ends(now, starts, {n: y for n, y in years.items() if y}, span, full_run_hours))
    for n in named:
        y = years.get(n)
        parts.append(f"{n}={y[0]}d{y[1]}" if y else f"{n}=-")
    parts.append(f"nan={','.join(nans) if nans else 'none'}")
    if failed:
        parts.append(f"FAILED_CASES={','.join(c.name for c in failed)}")
    print(" ".join(parts), flush=True)
    if csv_path:
        new = not csv_path.exists()
        with open(csv_path, "a") as fh:
            if new:
                fh.write("poll_time,case,hours_since_first_start,year,day,completed,failed\n")
            for c in cases:
                y = years.get(c.name)
                fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')},{c.name},{hours:.4f},"
                         f"{y[0] if y else ''},{y[1] if y else ''},{int(c in done)},{int(c in failed)}\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--worklist", required=True, type=Path)
    ap.add_argument("--interval", type=int, default=1800, help="seconds between polls")
    ap.add_argument("--named", nargs="*", default=[], help="case names whose year is printed on each line")
    ap.add_argument("--csv", type=Path, help="append one row per case per poll")
    ap.add_argument("--owner", type=int, default=os.getppid(), help="exit when this process does (default: the parent)")
    ap.add_argument("--once", action="store_true", help="poll once and exit")
    ap.add_argument("--years", nargs=2, type=int, metavar=("FIRST", "LAST"),
                    help="the deck's first and last simulated year: adds the slowest case's end at its pace so far")
    ap.add_argument("--full-run-hours", type=float,
                    help="the slowest case's full-run hours from pace_from_probe.py: adds its end at that estimate")
    a = ap.parse_args()
    cases = [Path(ln.strip()) for ln in a.worklist.read_text().splitlines() if ln.strip()]
    while True:
        poll(cases, a.named, a.csv, a.years, a.full_run_hours)
        if a.once:
            return 0
        waited = 0
        while waited < a.interval:
            try:
                os.kill(a.owner, 0)
            except OSError:
                return 0
            time.sleep(30)
            waited += 30


if __name__ == "__main__":
    sys.exit(main())
