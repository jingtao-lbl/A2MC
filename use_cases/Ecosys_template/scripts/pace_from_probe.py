#!/usr/bin/env python3
"""Compute how much slower an ecosys case runs packed on a node than alone, from two equal-length probe runs' progress records.

Two probes run for the same wall time through the packed launcher (`case_template/submit_ensemble_packed.sh`,
each case capped by `A2MC_PACKED_CASE_TIMEOUT_S`): one with copies of a gate's cases packed on one node, one
with a copy of the baseline alone. Each case's last `NOW EXECUTING DAY d OF YEAR y` line is then recorded by
`gate_progress.py --once --csv` (one row per case: year, day). This script turns each case's last line into
days simulated since the run's first day (1 January of `--start-year`, the real calendar: a year divisible by
4 holds 366 days, as the model's calendar does) and writes the slowdown, the solo case's days over a packed
case's days. It reports the slowdown of the packed copy of the solo case's own deck (`--pair`, the
like-for-like number) and the spread over every packed case, whose parameters differ.

What a full run then takes:
  --solo-hours H       the hours a full run of the solo deck takes alone, when one has been run; the packed
                       hours follow from the slowdown.
  --probe-seconds S and --end-year Y
                       without a full solo run: the solo probe's own pace, extrapolated over the whole run
                       (--start-year to the end of --end-year). It is the pace of the run's first years, a
                       lower bound when later years run slower (plants grown, more output written).

Usage:
    python3 pace_from_probe.py --packed <packed csv> --solo <solo csv> --pair <packed case> <solo case> \
        --start-year <deck's first year> [--solo-hours H] [--probe-seconds S --end-year Y] --out <summary txt>

Author: Jing Tao with Claude Code
"""
import argparse
import csv
import statistics
from pathlib import Path


def days_since(year: int, day: int, start: int) -> int:
    return sum(366 if y % 4 == 0 else 365 for y in range(start, year)) + day


def last_rows(path: Path) -> dict:
    """{case: (year, day)} from a progress CSV's last poll."""
    rows = list(csv.DictReader(open(path)))
    last = max(r["poll_time"] for r in rows)
    return {r["case"]: (int(r["year"]), int(r["day"])) for r in rows if r["poll_time"] == last and r["year"]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--packed", required=True, type=Path)
    ap.add_argument("--solo", required=True, type=Path)
    ap.add_argument("--pair", nargs=2, required=True, metavar=("PACKED_CASE", "SOLO_CASE"))
    ap.add_argument("--start-year", type=int, required=True, help="the deck's first simulated year")
    ap.add_argument("--solo-hours", type=float, default=None, help="hours a full run of the solo deck takes alone")
    ap.add_argument("--probe-seconds", type=float, default=None, help="wall seconds each probe case ran (its cap)")
    ap.add_argument("--end-year", type=int, default=None, help="the deck's last simulated year")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    if (a.probe_seconds is None) != (a.end_year is None):
        ap.error("--probe-seconds and --end-year go together")
    packed, solo = last_rows(a.packed), last_rows(a.solo)
    sd = days_since(*solo[a.pair[1]], a.start_year)
    pd = {c: days_since(y, d, a.start_year) for c, (y, d) in packed.items()}
    ratios = sorted(sd / v for v in pd.values() if v > 0)
    pair = sd / pd[a.pair[0]]
    lines = [
        f"solo {a.pair[1]}: {solo[a.pair[1]][0]} day {solo[a.pair[1]][1]}, {sd} days simulated",
        f"packed {a.pair[0]}: {packed[a.pair[0]][0]} day {packed[a.pair[0]][1]}, {pd[a.pair[0]]} days simulated",
        f"slowdown of the same deck packed: {pair:.3f}",
        f"packed cases read: {len(pd)} of the worklist; slowdown over them (solo days / each case's days): "
        f"min {ratios[0]:.3f}, median {statistics.median(ratios):.3f}, max {ratios[-1]:.3f}",
    ]
    if a.solo_hours is not None:
        lines.append(f"a full run alone takes {a.solo_hours:g} h; packed, the same deck would take "
                     f"{a.solo_hours * pair:.1f} h, and the slowest case at its probe pace {a.solo_hours * ratios[-1]:.1f} h")
    if a.probe_seconds is not None:
        full_days = days_since(a.end_year + 1, 0, a.start_year)
        solo_h = full_days / sd * a.probe_seconds / 3600.0
        lines.append(f"at the solo probe's pace ({sd} days in {a.probe_seconds:g} s), a full run of {full_days} days "
                     f"({a.start_year} to {a.end_year}) takes {solo_h:.1f} h alone, {solo_h * pair:.1f} h packed, and "
                     f"{solo_h * ratios[-1]:.1f} h for the slowest packed case: the first years' pace, a lower bound "
                     f"when later years run slower")
    a.out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
