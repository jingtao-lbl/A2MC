#!/usr/bin/env python3
"""Stop hook: names the numbers and clock times in the turn's final reply that nothing the turn read contains.

visibility: public

WHY. A status reply can state a pace, an end time or a count that no reading in the turn holds: worked
out in the head, carried from an older turn, or generalised from a partial report. No other check reads
replies. Reflections 20261209c (its mechanism 5) and 20261211d.

WHAT IT DOES. Hands the transcript to `tools/reply_number_check.py`, which splits off the turn (every
user record of a turn carries its `promptId`), and lists each number and clock time in the final reply
that the turn's opening message, tool outputs, hook outputs and tool inputs do not hold. Items held by
nothing the turn or the ten turns before it read are NEW and shown; items held only by an earlier turn
are RESTATED. Both go to a ledger, `tmp/.harness_governs/reply_numbers_<session>.jsonl`, for the
self-reviews. What is never flagged is listed in the tool's docstring (code spans, paths and other
identifiers, dates, integers below ten, rounded readings).

MODE. `A2MC_REPLY_NUMBER_CHECK`: `remind` (the default) shows the new items to the user as a system
message and lets the turn end; `block` stops the turn once with them as the reason to continue; `off`
does nothing. No override is needed: in block mode it never stops a turn when the harness says a stop
hook is already active.

SILENT for a reply with nothing new to name, with no transcript, and for a turn whose opening message
lies beyond the part of the transcript read.

DEGRADES. With the tool missing, an unreadable payload or any error it prints nothing. It never raises
and always exits 0.

Python 3.6 compatible: the harness runs hooks with the system python3.

Author: Jing Tao with Claude on Perlmutter
"""
import os
import sys


def main():
    try:
        # the tool is read beside this hook's own repository, not under CLAUDE_PROJECT_DIR
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                        "tools"))
        import reply_number_check
        reply_number_check.hook_main()
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
