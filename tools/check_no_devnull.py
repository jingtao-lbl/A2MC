#!/usr/bin/env python3
"""Refuse the null device on the lines a commit ADDS to a script; lines already there are left alone.

visibility: public
Not routed: only the pre-commit hook runs it; nobody runs it as a step of a task.
Author: Jing Tao with Claude

The rule is for new code: output thrown away is output nobody can read when the command goes wrong.
A script that predates the rule keeps its lines until someone changes them; a line this commit adds
may not send output to the null device, in any of these spellings:

    the device's path                 in a shell redirect, an argument, a string
    DEVNULL                           subprocess's constant, however it is imported
    os.devnull

Write output that is not needed to a file under the repository's tmp/ instead, or let it print; in
Python, capture it with subprocess.PIPE.

A line that has to NAME the device without using it (a checker's pattern, a test's sample) says so on
the same line with the marker `devnull-ok: <why>`, a reason of at least ten characters.

What it reads: the staged diff, with no context lines, of the framework's OWN scripts:
  - a name ending in .py or .sh under the code folders (OWN below) or at the repository's top level;
  - the same under a case TEMPLATE, use_cases/TEMPLATE/ or use_cases/<Model>_template/, since every new
    case is a copy of one;
  - a .tmpl file under models/, the job script an adapter renders into a case;
  - any file under .githooks/.
Markdown, logs and data are not scripts and may quote the device.
What it does not check:
  - a real case, use_cases/<Model>_<Case>/. Its folders can hold run scripts generated for a model's own
    case tooling, and what that tooling writes is the model's setting. The model checkout is outside
    this repository and is never read;
  - a script kept as a dev log's attachment, in a dated folder under memory/dev_logs*/: a record.
This checker and its test name every spelling in order to look for it, so they are not judged.
What it cannot see: a path built at run time from pieces, and a line moved without change, which a diff
shows as added (the marker, or leaving the move out, answers that).

    python3 tools/check_no_devnull.py --staged          # the lines the staged commit adds
    python3 tools/check_no_devnull.py --diff <file>     # the lines a saved unified diff adds

FAILS (exit 1) on an added script line that names the device with no marker. Exit 0 otherwise; exit 2
when the diff cannot be read.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEVICE = "/dev/" + "null"
PATTERN = re.compile(re.escape(DEVICE) + r"|\bDEVNULL\b|\bos\.devnull\b")
MARKER = re.compile(r"devnull-ok:\s*(\S.{9,})")
SELF = ("tools/check_no_devnull.py", "tests/test_check_no_devnull.py")
OWN = ("tools/", "scripts/", "phases/", "tests/", "reasoning/", "rag/", "memory/", "models/", "plot/",
       "templates/", ".claude/hooks/")
CASE_TEMPLATE = re.compile(r"^use_cases/(?:TEMPLATE|[^/]+_template)/")
LOG_ATTACHMENT = re.compile(r"^memory/dev_logs[^/]*/(?:[^/]+/)*\d{8}[a-z]+_[^/]+/")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def is_script(path):
    if path in SELF:
        return False
    if path.startswith(".githooks/"):
        return True
    if LOG_ATTACHMENT.match(path):
        return False
    if path.startswith("models/") and path.endswith(".tmpl"):
        return True
    if not path.endswith((".py", ".sh")):
        return False
    return "/" not in path or path.startswith(OWN) or bool(CASE_TEMPLATE.match(path))


def added_lines(diff_text):
    """(path, line number in the new file, text) for every line a unified diff adds."""
    path, n = None, 0
    for line in diff_text.split("\n"):
        if line.startswith("+++ "):
            target = line[4:].strip()
            path = None if target == DEVICE else (target[2:] if target.startswith("b/") else target)
            continue
        m = HUNK.match(line)
        if m:
            n = int(m.group(1))
            continue
        if path is None or line.startswith(("---", "diff ", "index ", "\\")):
            continue
        if line.startswith("+"):
            yield path, n, line[1:]
            n += 1
        elif not line.startswith("-"):
            n += 1


def violations(diff_text):
    """The added script lines that name the null device and carry no marker with a reason."""
    return [(path, n, text.strip()) for path, n, text in added_lines(diff_text)
            if is_script(path) and PATTERN.search(text) and not MARKER.search(text)]


def staged_diff(root=ROOT):
    proc = subprocess.run(["git", "-c", "core.quotePath=false", "diff", "--cached", "-U0", "--no-color",
                           "--diff-filter=ACMR"], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True)
    if proc.returncode != 0:
        raise OSError(proc.stderr.strip() or "git diff failed")
    return proc.stdout


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument("--staged", action="store_true", help="read the staged diff")
    how.add_argument("--diff", help="read a saved unified diff")
    a = ap.parse_args(argv)
    try:
        if a.staged:
            text = staged_diff()
        else:
            with open(a.diff, errors="replace") as fh:
                text = fh.read()
    except OSError as e:
        print("check_no_devnull: cannot read the diff: %s" % e, file=sys.stderr)
        return 2
    found = violations(text)
    for path, n, line in found:
        print("%s:%d: %s" % (path, n, line[:160]))
    if found:
        print("check_no_devnull: %d added line(s) send output to the null device. Write it to a file under "
              "tmp/, let it print, or in Python capture it with subprocess.PIPE. A line that only names the "
              "device carries `devnull-ok: <why>`." % len(found))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
