#!/usr/bin/env python3
"""How many of your commits to this project have landed since your last log: the "log debt".

visibility: public

A log is meant to be written as the work happens, but on a long session the commits keep coming and
the log does not. The board's own rule (`state.py set <id> completed` refuses without a log) fires
only when a TASK closes; work on the plan, the board or the documents carries no such gate. So this
counts, for ONE author, walking their commits newest first:

  - a commit touching this project that adds or changes a log (`logs/` or `<area>/logs/`) ENDS the
    walk: the debt is paid;
  - a commit touching any other hand-written file in this project COUNTS one;
  - a commit touching only generated files (TODO.md, ROSTER.md) does not count, since nobody wrote it;
  - commits by other people neither count nor pay: their log does not explain your work;
  - merges carry no file list of their own and do not count;
  - nothing before the RULE STARTED counts, and the rule starts at the commit that added this file
    (read from git, never typed in). Without that, a person who had never written a log would
    arrive already in debt for commits made before the rule existed.

Commits made in a web editor run no hooks, so this can only count them, never stop them.

    python3 scripts/log_debt.py                 # your debt at HEAD
    python3 scripts/log_debt.py --no-cutoff     # ignore the rule's start, to check it on history
    python3 scripts/log_debt.py --pre-commit    # the git hook's call: judges the commit being made

In `--pre-commit` mode the commit being made is the (debt + 1)-th since your last log. It WARNS from
the WARN-th and is REFUSED from the REFUSE-th. Staging a log in that commit clears it, and the log
does not have to be finished: `**Status:** in progress` is enough. `git commit --no-verify` remains
the deliberate way past. Known over-count: `git commit --amend` is judged as a new commit.

Adopted from A2MC's `templates/project_harness/`; `create-project-agent` Step 9b. Plain stdlib,
Python 3.6 compatible, because a git hook runs it under whatever `python3` the machine has.
"""
import argparse
import os
import re
import subprocess
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # <Project>/
P = os.path.basename(ROOT)                                              # the project folder's name
# git runs from the REPOSITORY root: the pathspec `<Project>/` is resolved against the working
# directory, so run from inside the project folder it would match nothing and every count would be 0.
REPO = os.path.dirname(ROOT)
SELF = "%s/scripts/log_debt.py" % P

WARN = 3
REFUSE = 5
SCAN = 300           # commits to walk back; an author with no log in that span is simply in debt

LOG_RE = re.compile(r"^%s/([^/]+/)?logs/[^/]+\.md$" % re.escape(P))
GENERATED = {"%s/TODO.md" % P, "%s/ROSTER.md" % P}


def git(*args):
    return subprocess.check_output(("git",) + args, cwd=REPO, universal_newlines=True)


def rule_start():
    """The commit date of the commit that ADDED this file, or None before it is committed."""
    try:
        out = git("log", "--diff-filter=A", "--reverse", "--format=%cI", "--", SELF).split()
    except (OSError, subprocess.CalledProcessError):
        return None
    return out[0] if out else None


def is_log(path):
    return bool(LOG_RE.match(path)) and not path.endswith("/README.md")


def classify(files):
    """'log' if any file is a log, 'work' if any other hand-written project file, else None."""
    files = [f for f in files if f.startswith(P + "/")]
    if any(is_log(f) for f in files):
        return "log"
    if any(f not in GENERATED for f in files):
        return "work"
    return None


def author_name():
    """The name the NEXT commit will carry: what `git commit` itself resolves."""
    return git("var", "GIT_AUTHOR_IDENT").strip().split(" <")[0]


def debt(author, rev="HEAD", cutoff=True):
    """(count, [(short sha, subject)] newest first, sha of the commit that paid it or None)."""
    start = rule_start() if cutoff else None
    if cutoff and start is None:
        return 0, [], None                      # the rule has not started: nothing counts
    since = ["--since=" + start] if start else []
    try:
        out = git("log", rev, "-n", str(SCAN), "--no-merges", *since,
                  "--format=%x01%h%x02%an%x02%s", "--name-only", "--", P + "/")
    except subprocess.CalledProcessError:
        return 0, [], None                      # no commits yet
    count, pending = 0, []
    for chunk in out.split("\x01")[1:]:
        lines = [ln for ln in chunk.splitlines() if ln.strip()]
        if not lines:
            continue
        sha, an, subject = lines[0].split("\x02", 2)
        if an != author:
            continue
        kind = classify(lines[1:])
        if kind == "log":
            return count, pending, sha
        if kind == "work":
            count += 1
            pending.append((sha, subject))
    return count, pending, None


def staged_files():
    return git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()


def pre_commit():
    """Exit 1 to refuse, 0 otherwise. Messages go to stderr, as git hooks' do."""
    if classify(staged_files()) != "work":
        return 0                    # a log is staged, or nothing hand-written in this project
    author = author_name()
    n, pending, paid = debt(author)
    nth = n + 1
    if rule_start() is None or nth < WARN:
        return 0
    refuse = nth >= REFUSE
    err = sys.stderr
    print("", file=err)
    print("  %s: this would be commit %d to %s/ since %s's last log%s." % (
        "REFUSED" if refuse else "[warn]", nth, P, author, " (%s)" % paid if paid else ""), file=err)
    for sha, subject in pending:
        print("           %s  %s" % (sha, subject[:70]), file=err)
    print("", file=err)
    print("  Write down what these commits did while it is still fresh (the %s:log skill). It does" % P,
          file=err)
    print("  not have to be finished; stage it with this commit and the count resets:", file=err)
    print("      %s/logs/%sx_Topic_In_Title_Case.md   (or <area>/logs/)"
          % (P, datetime.now().strftime("%Y%m%d")), file=err)
    print("      **Status:** in progress", file=err)
    if refuse:
        print("", file=err)
        print("  Deliberately committing without one: git commit --no-verify", file=err)
    else:
        print("  It warns from commit %d and refuses from commit %d." % (WARN, REFUSE), file=err)
    return 1 if refuse else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pre-commit", action="store_true", help="judge the staged commit; exit 1 to refuse")
    ap.add_argument("--rev", default="HEAD", help="count as of this commit (default HEAD)")
    ap.add_argument("--author", help="whose debt (default: the next commit's author)")
    ap.add_argument("--no-cutoff", action="store_true",
                    help="count commits from before the rule started too")
    a = ap.parse_args()
    if a.pre_commit:
        sys.exit(pre_commit())
    author = a.author or author_name()
    n, pending, paid = debt(author, a.rev, cutoff=not a.no_cutoff)
    start = rule_start()
    print("  %s: %d commit(s) to %s/ since the last log%s (warn from %d, refuse from %d)%s"
          % (author, n, P, " (%s)" % paid if paid else "", WARN, REFUSE,
             "" if start or a.no_cutoff else "; the rule starts when %s is committed" % SELF))
    for sha, subject in pending:
        print("    %s  %s" % (sha, subject[:80]))


if __name__ == "__main__":
    main()
