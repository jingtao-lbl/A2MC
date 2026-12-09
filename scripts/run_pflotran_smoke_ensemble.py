#!/usr/bin/env python
"""Submit a two-case PFLOTRAN ensemble at the corners of a parameter list, to test the backend on a live scheduler.

visibility: public

The PFLOTRAN member of the per-model smoke runs (`scripts/run_ecosim_smoke_ensemble.py`,
`scripts/run_ats_smoke_ensemble.py`). Case 1 sets every parameter of the list to its lower bound
and case 2 to its upper, so the two decks are the extremes the sampler can reach: a deck card the
writer cannot address, a value PFLOTRAN refuses, or a submit script that does not start shows up
here, on two jobs, before a round spends hundreds.

It goes through the scripts a round uses (`scripts/materialize_adapter_ensemble.py`, then
`scripts/validate_model_ensemble.py`, then the backend's `submit_ensemble`); the steps and the
exit codes are `run_corner_smoke`'s in `scripts/run_smoke_ensemble.py`, which also runs this
script for `--model pflotran`.

RUN LENGTH. `--run-length "<value> <unit>"` rewrites the deck's `FINAL_TIME` card in both cases
(`--run-length "2 day"`). Without it the deck's own final time is kept and the run is full
length. A deck that restarts from a checkpoint and keeps the checkpoint's clock resumes at that
time, so a final time before it ends the run at once; a deck whose `RESTART` block says
`RESET_TO_TIME_ZERO` starts at zero, and any final time is a run of that length.

FOR AN AGENT. Stage with `--dry-run`, archive each case's `submit.sh` and deck in the stem folder's
`submit_scripts/`, and submit each case with `tools/submit_run.py`, which registers the run in the
case's run ledger. Without `--dry-run` this script submits through the backend, which the ledger
does not see.

Usage (source the case's site config first, from the repository root):
    python scripts/run_pflotran_smoke_ensemble.py --run-root DIR [--run-length "2 day"] [--dry-run]
        [--param-list LIST] [--base-param DECK]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_smoke_ensemble import run_corner_smoke  # noqa: E402

_FINAL_TIME = re.compile(r"^(?P<indent>\s*)FINAL_TIME\s+\S+\s+\S+(?P<rest>.*)$", re.M)
_LENGTH = re.compile(r"^\s*(\d+(?:\.\d*)?(?:[eEdD][+-]?\d+)?)\s+([A-Za-z]+)\s*$")


def shorten(case_dir: Path, deck_name: str, value: str):
    """Rewrite the one `FINAL_TIME <value> <unit>` card of the deck the case runs, which keeps the
    base deck's name; return (the deck, what was done)."""
    m = _LENGTH.match(value)
    if not m:
        raise SystemExit(f'ERROR: --run-length must be "<value> <unit>", such as "2 day"; got {value!r}')
    deck = Path(case_dir) / deck_name
    text = deck.read_text()
    cards = _FINAL_TIME.findall(text)
    if len(cards) != 1:
        raise SystemExit(f"ERROR: {deck} has {len(cards)} FINAL_TIME cards; expected exactly one")
    old = _FINAL_TIME.search(text).group(0).strip()
    new = f"FINAL_TIME {m.group(1)} {m.group(2)}"
    deck.write_text(_FINAL_TIME.sub(lambda k: f"{k.group('indent')}{new}", text, count=1))
    return deck, f"{old.split('#')[0].strip()} -> {new}"


def main(argv=None) -> int:
    return run_corner_smoke(
        "pflotran", shorten,
        'the run\'s final time as "<value> <unit>", written to the deck\'s FINAL_TIME card '
        '(default: the deck\'s own, a full-length run)', argv)


if __name__ == "__main__":
    raise SystemExit(main())
