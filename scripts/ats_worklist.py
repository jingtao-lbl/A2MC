#!/usr/bin/env python
"""Emit the list of ATS ensemble cases that still need to run.

visibility: public

    python scripts/ats_worklist.py --run-root <dir> [--out <file>] [--prefix <case prefix>]
                                   [--t-final <time>] [--tol 1e-6]

The ATS counterpart of `scripts/pflotran_worklist.py`. A case is COMPLETE when all of these hold:

  * its run script wrote the `A2MC_COMPLETED` marker, which the ATS run template writes only
    after ATS exited 0 and every observation file the deck names exists;
  * it holds no `A2MC_FAILED` marker;
  * it holds at least one observation file with at least one data row;
  * with `--t-final`, the last row of every observation file reaches that time, in the time
    units the observation file itself is written in. A run cut short and then marked complete
    by hand, or a marker left by an earlier run of the same directory, is caught by this and by
    nothing else, so pass it for a production round.

Anything else is to run: a case never started, one that failed, and one whose series stops
short. An observation file is recognised by the line ATS writes at its top, not by its name.

Exit 0 with the worklist on stdout (or in `--out`); 2 when the run root is missing, no prefix
can be resolved, or no case directory matches the prefix, since an empty worklist from a wrong
prefix reads the same as a finished ensemble.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from models.ats.output_parser import (  # noqa: E402
    is_observation_file, read_observation_header, split_observation_row,
)

COMPLETED_MARKER = "A2MC_COMPLETED"
FAILED_MARKER = "A2MC_FAILED"


def default_prefix():
    """The case-name prefix from `A2MC_CASE_NAME_PATTERN`: the pattern up to its `{N}`."""
    pat = os.environ.get("A2MC_CASE_NAME_PATTERN")
    if not pat or "{N}" not in pat:
        return None
    return pat.split("{N}")[0]


def observation_end(path: pathlib.Path):
    """(number of complete data rows, time of the last one) of an ATS observation file.

    Reading stops at the first row that does not parse or is short, which can only be a run's
    torn last line; the time is the first column.
    """
    labels, delimiter, n_header = read_observation_header(path)
    n, last = 0, None
    with open(path) as fh:
        for i, line in enumerate(fh):
            if i < n_header or not line.strip():
                continue
            fields = split_observation_row(line, delimiter)
            try:
                row = [float(f) for f in fields]
            except ValueError:
                break
            if len(row) != len(labels):
                break
            n, last = n + 1, row[0]
    return n, last


def case_state(case_dir: pathlib.Path, t_final=None, tol: float = 1e-6):
    """('complete' | 'failed' | 'short' | 'not run', why) for one case directory."""
    if (case_dir / FAILED_MARKER).exists():
        return "failed", f"holds {FAILED_MARKER}"
    if not (case_dir / COMPLETED_MARKER).exists():
        return "not run", f"no {COMPLETED_MARKER}"
    obs = sorted(p for p in case_dir.iterdir() if p.is_file() and is_observation_file(p))
    if not obs:
        return "short", f"{COMPLETED_MARKER} and no observation file"
    for p in obs:
        n, last = observation_end(p)
        if n == 0:
            return "short", f"{p.name} has no data row"
        if t_final is not None and last < t_final - tol:
            return "short", f"{p.name} ends at {last:g}, before {t_final:g}"
    return "complete", f"{len(obs)} observation file(s)"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--prefix", default=None,
                    help="case-dir name prefix; default: derived from $A2MC_CASE_NAME_PATTERN")
    ap.add_argument("--t-final", type=float, default=None,
                    help="the time every observation series must reach, in the observation "
                         "file's own time units (default: not checked)")
    ap.add_argument("--tol", type=float, default=1e-6)
    ap.add_argument("--out", help="write the case names to run here (default: stdout)")
    a = ap.parse_args(argv)

    root = pathlib.Path(a.run_root)
    if not root.is_dir():
        print(f"ERROR: no run root at {root}", file=sys.stderr)
        return 2
    prefix = a.prefix or default_prefix()
    if not prefix:
        print("ERROR: no --prefix given and $A2MC_CASE_NAME_PATTERN is unset or carries no "
              "'{N}'. Source the site config first, or pass --prefix. A guessed prefix would "
              "return an empty worklist that reads as nothing left to run.", file=sys.stderr)
        return 2
    cases = sorted(d for d in root.glob(f"{prefix}*") if d.is_dir())
    if not cases:
        print(f"ERROR: no case directory matches '{prefix}*' under {root}. That is a wrong "
              f"prefix, not a finished ensemble.", file=sys.stderr)
        return 2

    states = {d.name: case_state(d, a.t_final, a.tol) for d in cases}
    todo = [n for n, (s, _) in states.items() if s != "complete"]
    print(f"run root : {root}", file=sys.stderr)
    print(f"prefix   : {prefix}{'' if a.prefix else '  (from $A2MC_CASE_NAME_PATTERN)'}",
          file=sys.stderr)
    for label in ("complete", "short", "failed", "not run"):
        names = [n for n, (s, _) in states.items() if s == label]
        print(f"{label:9s}: {len(names)}", file=sys.stderr)
        if label in ("short", "failed"):
            for n in names[:10]:
                print(f"    {n}: {states[n][1]}", file=sys.stderr)
    print(f"to run   : {len(todo)}"
          + ("" if a.t_final is not None else
             "   (no --t-final: a series that stops short is not detected)"), file=sys.stderr)
    text = "\n".join(todo) + ("\n" if todo else "")
    if a.out:
        pathlib.Path(a.out).write_text(text)
        print(f"wrote {len(todo)} case names -> {a.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
