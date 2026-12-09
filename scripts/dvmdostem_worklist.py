#!/usr/bin/env python
"""Emit the list of DVM-DOS-TEM ensemble cases that still need to run.

visibility: public

    python scripts/dvmdostem_worklist.py --run-root <dir> [--out <file>] [--prefix <case prefix>]
                                         [--tape yearly_eq --years N]

The DVM-DOS-TEM member of the per-model worklists (`scripts/ecosim_worklist.py`,
`scripts/pflotran_worklist.py`, `scripts/ats_worklist.py`). A case is COMPLETE when all of these hold:

  * its run script wrote the `A2MC_COMPLETED` marker and no `A2MC_FAILED` marker;
  * the model's own verdict, `output/run_status.nc`, reads 100 (success) for every pixel the
    case's run mask enables; a process can exit 0 with a pixel that failed or timed out;
  * with `--tape` and `--years`, at least one output file of that tape (`*_<tape>.nc`) exists and
    holds that many time steps. A run cut short and marked complete by hand, or a marker left by
    an earlier, shorter run of the same directory, is caught by this and by nothing else, so pass
    both for a production round.

Anything else is to run: a case never started, one still running, one that failed.

The prefix is the part of `A2MC_CASE_NAME_PATTERN` before `{N}` unless `--prefix` is given.
Exit 0 with the worklist on stdout (or in `--out`); 2 when the run root is missing, no prefix can
be resolved, or no case directory matches the prefix, since an empty worklist from a wrong prefix
reads the same as a finished ensemble.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import os
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def default_prefix():
    pat = os.environ.get("A2MC_CASE_NAME_PATTERN")
    return pat.split("{N}")[0] if pat and "{N}" in pat else None


def tape_length(case_dir: pathlib.Path, tape: str):
    """(number of files of the tape, the shortest time length among them); (0, None) when none."""
    import netCDF4 as nc
    files = sorted((case_dir / "output").glob(f"*_{tape}.nc")) if (case_dir / "output").is_dir() else []
    lengths = []
    for f in files:
        with nc.Dataset(f) as d:
            lengths.append(len(d.dimensions["time"]) if "time" in d.dimensions else 0)
    return len(files), (min(lengths) if lengths else None)


def why_incomplete(case_dir: pathlib.Path, backend, tape=None, years=None):
    """None when the case is complete, else the reason it is still to run."""
    if (case_dir / "A2MC_FAILED").exists():
        return "failed (A2MC_FAILED)"
    if not (case_dir / "A2MC_COMPLETED").exists():
        return "running or interrupted (A2MC_STARTED, no end marker)" if (case_dir / "A2MC_STARTED").exists() \
            else "never started"
    failed = backend.failed_pixels(case_dir)
    if failed is None:
        return "marked complete but wrote no output/run_status.nc"
    if failed:
        return f"the model reports pixel(s) {failed} did not run to the end"
    if tape:
        n, shortest = tape_length(case_dir, tape)
        if n == 0:
            return f"no output file of tape {tape}"
        if years is not None and shortest < years:
            return f"tape {tape} holds {shortest} time step(s), fewer than {years}"
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--prefix", default=None, help="case-name prefix (default: A2MC_CASE_NAME_PATTERN up to {N})")
    ap.add_argument("--tape", default=None, help="an output tape every case must have written, e.g. yearly_eq")
    ap.add_argument("--years", type=int, default=None, help="time steps that tape must hold (with --tape)")
    ap.add_argument("--out", help="write the incomplete case directories here (default: stdout)")
    ap.add_argument("--reasons", action="store_true", help="print each case's reason on stderr")
    a = ap.parse_args(argv)
    if a.years is not None and not a.tape:
        print("ERROR: --years needs --tape", file=sys.stderr)
        return 2
    root = pathlib.Path(a.run_root)
    prefix = a.prefix or default_prefix()
    if not root.is_dir():
        print(f"ERROR: run root not found: {root}", file=sys.stderr)
        return 2
    if not prefix:
        print("ERROR: no case prefix: give --prefix or source the site config (A2MC_CASE_NAME_PATTERN)", file=sys.stderr)
        return 2
    cases = sorted((d for d in root.iterdir() if d.is_dir() and d.name.startswith(prefix)),
                   key=lambda d: (len(d.name), d.name))
    if not cases:
        print(f"ERROR: no case directory under {root} starts with '{prefix}'", file=sys.stderr)
        return 2
    import importlib
    importlib.import_module("models.dvmdostem")
    from models import registry
    backend = registry.get_model("dvmdostem")
    todo = []
    for d in cases:
        why = why_incomplete(d, backend, a.tape, a.years)
        if why:
            todo.append(str(d))
            if a.reasons:
                print(f"{d.name}: {why}", file=sys.stderr)
    text = "\n".join(todo) + ("\n" if todo else "")
    if a.out:
        pathlib.Path(a.out).write_text(text)
    else:
        sys.stdout.write(text)
    print(f"{len(cases)} case(s) under {root}: {len(cases) - len(todo)} complete, {len(todo)} to run", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
