#!/usr/bin/env python3
"""PostToolUse hook: commits to this project are landing and the session log is not.

visibility: public

The git pre-commit rule is the enforcement: `scripts/log_debt.py` warns on the 3rd commit to this
project since your last log and refuses the 5th, for people and agents alike. This is the agent-side
half. Right after a `git commit` or `git push`, while the reasoning behind the commits is still in
the conversation, it tells the agent the log is behind, because that is when a log is cheapest to
write well. By the time the pre-commit refusal fires, the context that explains the commits may
already have been summarised away.

It uses the same counter as the git rule, imported rather than re-implemented, so the two cannot
disagree about what counts.

Silent unless the debt has reached the warn threshold, and once per author and HEAD, so the push
that follows a flagged commit does not repeat it. Never blocks, never raises: a hook that errors is
worse than one that is absent. Registered in the repository root's `.claude/settings.json` under
PostToolUse, matcher Bash; `tools/adopt_project_harness.py` writes that entry.

Adopted from A2MC's `templates/project_harness/`; `create-project-agent` Step 9b.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))           # <Project>/.claude/hooks
PROJ = os.path.dirname(os.path.dirname(HERE))               # <Project>
P = os.path.basename(PROJ)
STAMP = os.path.join(HERE, ".last_log_debt_reminder")       # gitignored in <Project>/.gitignore

GIT_RE = re.compile(r"\bgit\b[^;&|\n]*\b(commit|push)\b")


def _emit(msg):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))


def _fresh(key):
    """True the first time this exact condition is seen; suppresses repeats."""
    try:
        with open(STAMP) as fh:
            if fh.read().strip() == key:
                return False
    except OSError:
        pass
    try:
        with open(STAMP, "w") as fh:
            fh.write(key)
    except OSError:
        pass
    return True


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    try:
        if payload.get("tool_name") != "Bash":
            sys.exit(0)
        cmd = (payload.get("tool_input") or {}).get("command") or ""
        if not GIT_RE.search(cmd):
            sys.exit(0)
        sys.path.insert(0, os.path.join(PROJ, "scripts"))
        import log_debt
        author = log_debt.author_name()
        n, pending, paid = log_debt.debt(author)
        if n < log_debt.WARN:
            sys.exit(0)
        head = log_debt.git("rev-parse", "--short", "HEAD").strip()
        if not _fresh("%s:%s" % (author, head)):
            sys.exit(0)
        nxt = ("REFUSED by the pre-commit hook" if n + 1 >= log_debt.REFUSE
               else "warned by the pre-commit hook")
        _emit("SESSION LOG IS BEHIND: %d commits to %s/ since %s's last log%s.\n%s\n"
              "Write or update the session log NOW, while the reasoning for these commits is still in "
              "this conversation: the %s:log skill, in %s/logs/ or <area>/logs/. It can be "
              "`Status: in progress`; staging it with the next commit resets the count. The next commit "
              "to %s/ without one will be %s."
              % (n, P, author, " (%s)" % paid if paid else "",
                 "\n".join("  %s  %s" % (sha, subj[:80]) for sha, subj in pending),
                 P, P, P, nxt))
    except Exception:
        pass                                  # a hook must never break a session
    sys.exit(0)


if __name__ == "__main__":
    main()
