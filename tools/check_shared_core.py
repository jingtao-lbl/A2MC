#!/usr/bin/env python3
"""Check that the marked shared core of a file is identical to another branch's copy, holds no private block, and fits a byte budget.

visibility: public

WHY. Two branches keep a file each (the agent contract, for one) and agree that one part of it is
worded identically on both, so a reader gets the same text whichever branch's release they hold.
Nothing but a check keeps two hand-edited copies identical.

THE CORE is the text between a line `<!-- core:begin -->` and a line `<!-- core:end -->`. Inside
it, a whole line of the form `<!-- branch: ... -->` is a slot each branch fills in its own words:
the slot line and everything up to the next blank line are left out of the comparison and of the
byte count. A file may hold several core blocks; they are compared in order.

WHAT MAKES IT FAIL (exit 1):
  * the core differs from the other copy's, in any character outside a slot;
  * a private block marker (`<!-- private -->`) inside the core, since a core must read the same
    with or without a release filter;
  * a core begin without its end, or nested;
  * with --max-bytes, a core larger than the budget.
A file with no core markers passes with a note: there is nothing to compare yet. A reference or a
file that cannot be read is exit 2, never a pass.

Usage:
    python3 tools/check_shared_core.py --file AGENTS.md --against origin/<other-branch> [--max-bytes 22000]
    python3 tools/check_shared_core.py --file AGENTS.md --against-file /path/to/other/AGENTS.md
    python3 tools/check_shared_core.py --file AGENTS.md --max-bytes 22000        # the budget alone
    python3 tools/check_shared_core.py --file AGENTS.md --staged --against origin/<other-branch>   # in a commit hook

`--against` reads `<ref>:<file>` with `git show`, so no checkout of the other branch is needed; give
`--other-path` when the file has another name there.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import difflib
import re
import subprocess
import sys
from pathlib import Path

BEGIN, END = "<!-- core:begin -->", "<!-- core:end -->"
SLOT = re.compile(r"^\s*<!-- branch:.*-->\s*$")
PRIVATE = re.compile(r"<!--\s*/?private\s*-->")


class CoreError(Exception):
    """The file's core markers are malformed, or its core holds a private block."""


def core_of(text: str, name: str = "the file"):
    """The shared core of `text`: its lines between the markers with branch slots removed, or None when unmarked."""
    out, inside, in_slot, seen = [], False, False, False
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s == BEGIN:
            if inside:
                raise CoreError(f"{name}:{n}: a core begins inside a core")
            inside, in_slot, seen = True, False, True
            continue
        if s == END:
            if not inside:
                raise CoreError(f"{name}:{n}: a core ends that never began")
            inside = False
            continue
        if not inside:
            continue
        if PRIVATE.search(line):
            raise CoreError(f"{name}:{n}: a private block marker inside the core")
        if SLOT.match(line):
            in_slot = True
            continue
        if in_slot:
            if s:
                continue
            in_slot = False
        out.append(line.rstrip())
    if inside:
        raise CoreError(f"{name}: a core begins and never ends")
    return out if seen else None


def core_of_or_none(text: str, name: str):
    """`core_of`, with a malformed core read as "it has one": the caller only asks whether a core is there."""
    try:
        return core_of(text, name)
    except CoreError:
        return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--file", required=True)
    ap.add_argument("--against", help="a git reference holding the other copy, such as origin/<branch>")
    ap.add_argument("--other-path", help="the file's path at --against, when it differs from --file")
    ap.add_argument("--against-file", help="the other copy as a file on disk")
    ap.add_argument("--max-bytes", type=int)
    ap.add_argument("--staged", action="store_true",
                    help="judge the STAGED copy of --file (git show :<file>), which is what a commit will hold, "
                         "not the working tree")
    a = ap.parse_args(argv)

    # The other copy is read FIRST, so a reference that cannot be read is exit 2 even when this file
    # holds no core yet: an unreadable copy is never reported as a pass.
    other_name = other_text = None
    if a.against_file:
        other_name = a.against_file
        try:
            other_text = Path(a.against_file).read_text()
        except OSError as e:
            print(f"check_shared_core: cannot read {a.against_file}: {e}", file=sys.stderr)
            return 2
    elif a.against:
        other_name = f"{a.against}:{a.other_path or a.file}"
        r = subprocess.run(["git", "show", other_name], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        if r.returncode != 0:
            print(f"check_shared_core: cannot read {other_name}: {r.stderr.strip()}", file=sys.stderr)
            return 2
        other_text = r.stdout

    try:
        if a.staged:
            # A gate measures what the commit holds. With a file staged and then edited again, or
            # staged in part, the working tree is not what is being committed.
            r = subprocess.run(["git", "show", ":" + a.file], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True)
            if r.returncode != 0:
                print(f"check_shared_core: cannot read the staged {a.file}: {r.stderr.strip()}", file=sys.stderr)
                return 2
            my_text = r.stdout
        else:
            my_text = Path(a.file).read_text()
        mine = core_of(my_text, a.file)
    except OSError as e:
        print(f"check_shared_core: cannot read {a.file}: {e}", file=sys.stderr)
        return 2
    except CoreError as e:
        print(f"✘ check_shared_core: {e}", file=sys.stderr)
        return 1
    if mine is None:
        if other_text is not None and core_of_or_none(other_text, other_name) is not None:
            print(f"✘ check_shared_core: {other_name} has a core, and {a.file} has no core markers", file=sys.stderr)
            return 1
        print(f"check_shared_core: {a.file} has no core markers; nothing to compare")
        return 0

    size = len("\n".join(mine).encode()) + 1
    problems = []
    if a.max_bytes is not None and size > a.max_bytes:
        problems.append(f"the core is {size} bytes, over the budget of {a.max_bytes}")

    if other_text is not None:
        try:
            theirs = core_of(other_text, other_name)
        except CoreError as e:
            problems.append(str(e))
            theirs = None
        else:
            if theirs is None:
                problems.append(f"{other_name} has no core markers, and {a.file} does")
            elif theirs != mine:
                diff = list(difflib.unified_diff(theirs, mine, other_name, a.file, lineterm="", n=0))
                problems.append("the core differs:\n    " + "\n    ".join(diff[:40]))

    if problems:
        for p in problems:
            print(f"✘ check_shared_core: {p}", file=sys.stderr)
        return 1
    what = f", identical to {other_name}" if other_text is not None else ""
    print(f"✔ check_shared_core: {a.file}: core of {size} bytes{what}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
