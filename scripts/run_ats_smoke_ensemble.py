#!/usr/bin/env python
"""Submit a two-case ATS ensemble at the corners of a parameter list, to test the backend on a live scheduler.

visibility: public

The ATS member of the per-model smoke runs (`scripts/run_ecosim_smoke_ensemble.py`,
`scripts/run_pflotran_smoke_ensemble.py`). Case 1 sets every parameter of the list to its lower
bound and case 2 to its upper, so the two decks are the extremes the sampler can reach: a deck
address the writer cannot resolve, a value ATS refuses, or a submit script that does not start
shows up here, on two jobs, before a round spends hundreds.

It goes through the scripts a round uses (`scripts/materialize_adapter_ensemble.py`, then
`scripts/validate_model_ensemble.py`, then the backend's `submit_ensemble`); the steps and the
exit codes are `run_corner_smoke`'s in `scripts/run_smoke_ensemble.py`, which also runs this
script for `--model ats`.

RUN LENGTH. `--run-length <value>` rewrites the deck's `end time` parameter in both cases, in the
deck's own `end time units` (`--run-length 30` on a deck that counts days ends the run at day
30). Without it the deck's own end time is kept and the run is full length. Observations the deck
writes after the new end time are not written, so a target scored there has no value: a smoke run
tests that the model starts and writes, not the score.

FOR AN AGENT. Stage with `--dry-run`, archive each case's `submit.sh` and run deck in the stem
folder's `submit_scripts/`, and submit each case with `tools/submit_run.py`, which registers the run
in the case's run ledger. Without `--dry-run` this script submits through the backend, which the
ledger does not see.

Usage (source the case's site config first, from the repository root):
    python scripts/run_ats_smoke_ensemble.py --run-root DIR [--run-length 30] [--dry-run]
        [--param-list LIST] [--base-param DECK]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_smoke_ensemble import run_corner_smoke  # noqa: E402

_END_TIME = re.compile(r'(<Parameter\s+name="end time"\s+type="double"\s+value=")([^"]*)(")')
_UNITS = re.compile(r'<Parameter\s+name="end time units"\s+type="string"\s+value="([^"]*)"')


def run_deck(case_dir: Path) -> Path:
    """The deck an ATS case runs: `<case name>.xml`, which the backend's create_case writes and
    the submit script names. The copy under the base deck's name beside it is not run."""
    return Path(case_dir) / f"{Path(case_dir).name}.xml"


def shorten(case_dir: Path, deck_name: str, value: str):
    """Rewrite the one `end time` parameter of the deck the case runs; return (the deck, what was
    done). `deck_name`, the base deck's name, is not the file ATS reads here."""
    try:
        new = repr(float(value))
    except ValueError:
        raise SystemExit(f"ERROR: --run-length must be a number, in the deck's end time units; got {value!r}")
    deck = run_deck(case_dir)
    if not deck.is_file():
        raise SystemExit(f"ERROR: {deck} is missing; expected exactly one deck named for the case")
    text = deck.read_text()
    found = _END_TIME.findall(text)
    if len(found) != 1:
        raise SystemExit(f'ERROR: {deck} has {len(found)} "end time" parameters of type double; '
                         f"expected exactly one")
    units = _UNITS.search(text)
    unit = units.group(1) if units else "(no end time units in the deck)"
    deck.write_text(_END_TIME.sub(lambda k: f"{k.group(1)}{new}{k.group(3)}", text, count=1))
    return deck, f"end time {found[0][1]} -> {new} {unit}"


def main(argv=None) -> int:
    return run_corner_smoke(
        "ats", shorten,
        "the run's end time, a number in the deck's own end time units, written to the deck's "
        "\"end time\" parameter (default: the deck's own, a full-length run)", argv)


if __name__ == "__main__":
    raise SystemExit(main())
