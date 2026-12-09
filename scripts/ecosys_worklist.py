#!/usr/bin/env python
"""Emit the list of ecosys ensemble cases that still need to run.

visibility: public

    python scripts/ecosys_worklist.py --run-root <dir> [--out <file>] [--prefix <case prefix>] [--reasons]

The ecosys member of the per-model worklists (`scripts/ecosim_worklist.py`,
`scripts/pflotran_worklist.py`, `scripts/ats_worklist.py`, `scripts/dvmdostem_worklist.py`). A case
is COMPLETE when all of these hold:

  * its run script wrote the `A2MC_COMPLETED` marker and no `A2MC_FAILED` marker;
  * the backend's verdict holds (`EcosysBackend.ran_to_the_end`): the last scene's per-cell soil
    file of the first daily output entry exists, holds a full year of daily rows, 365 or 366 by the
    model's own leap rule, and holds no NaN. ecosys can exit 0 having stopped short, or having
    carried a NaN state for decades, and a marker left by an earlier, shorter run of the same
    directory reads the same as a finished one; this catches all three.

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


def why_incomplete(case_dir: pathlib.Path, backend):
    """None when the case is complete, else the reason it is still to run."""
    if (case_dir / "A2MC_FAILED").exists():
        return "failed (A2MC_FAILED)"
    if not (case_dir / "A2MC_COMPLETED").exists():
        return "running or interrupted (A2MC_STARTED, no end marker)" if (case_dir / "A2MC_STARTED").exists() \
            else "never started"
    try:
        if not backend.ran_to_the_end(case_dir):
            return "marked complete but the last scene's soil file does not hold the whole year, or holds a NaN"
    except (KeyError, ValueError, FileNotFoundError) as e:
        return f"marked complete but its verdict cannot be read: {e}"
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--prefix", default=None, help="case-name prefix (default: A2MC_CASE_NAME_PATTERN up to {N})")
    ap.add_argument("--out", help="write the incomplete case directories here (default: stdout)")
    ap.add_argument("--reasons", action="store_true", help="print each case's reason on stderr")
    a = ap.parse_args(argv)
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
    importlib.import_module("models.ecosys")
    from models import registry
    backend = registry.get_model("ecosys")
    todo = []
    for d in cases:
        why = why_incomplete(d, backend)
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
