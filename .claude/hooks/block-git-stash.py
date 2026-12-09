#!/usr/bin/env python3
"""PreToolUse (Bash) hook: refuse a `git stash` that takes changes out of the working tree or deletes a stash.

visibility: public

WHY THIS EXISTS
---------------

`git stash` is reached for as a quick way to see the tree without a change ("did this fail before
my edit?"). It is the wrong tool for that, three ways. It moves uncommitted work out of the files a
running task is reading, so the next command sees an edit gone with no error. Without a path it
takes EVERY uncommitted change, and a shared clone holds other sessions' and other people's work.
And it needs a second command to put the work back, which is the one that gets forgotten. An agent
stashed its own edits by mistake twice in one session, the second time inside a command whose
output was sent to /dev/null, and found out only when a later check read the old file
(`memory/dev_logs_adapterkit/20261118w_A_Hook_Refuses_Git_Stash.md`).

Comparing with the committed version never needs the working tree changed:
`git diff -- <path>`, `git show HEAD:<path>`, or a second tree with `git worktree add <dir> HEAD`.

WHAT IT REFUSES
---------------

A Bash command that RUNS `git stash` in a form that changes something: bare `git stash`, `push`,
`save`, `create`, `store`, an option or a path in the subcommand's place (`git stash -u`,
`git stash -- <path>`), and `drop` and `clear`, which delete a stash that may be someone else's.

It allows the forms that read or that put work back: `list`, `show`, `pop`, `apply`, `branch`. A
stash that already exists must stay recoverable.

Only a `git stash` that is the command of a simple command counts (after splitting on ; & | and
newlines, with here-document bodies removed), so a commit message, an `echo` or a `grep` that
mentions the words is not refused. One wrapped in `bash -c "..."` or run from a script file is not
seen.

OVERRIDE
--------

Prefix the command with `STASH_OVERRIDE="<why>"`, at least 10 characters, so the reason is in the
transcript: `STASH_OVERRIDE="the PI asked for a stash of this file" git stash -- <path>`.

DEGRADES
--------

Every failure of the hook itself is silent and allows the command: a guard that breaks the tool
call for its own reasons is worse than the mistake it prevents.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import re
import sys

#: Subcommands that read a stash or put its work back into the tree.
ALLOWED = ("list", "show", "pop", "apply", "branch")

#: `git stash [word]` as the COMMAND of a simple command: after an opening bracket, `sudo`, and any
#: leading VAR=value assignments. Group 1 is what follows `stash`, empty for a bare `git stash`.
STASH = re.compile(
    r"^[\s({]*(?:sudo\s+)?(?:[A-Za-z_][A-Za-z0-9_]*=(?:\"[^\"]*\"|'[^']*'|\S*)\s+)*"
    r"git\s+(?:-C\s+\S+\s+|-c\s+\S+\s+|--no-pager\s+)*stash\b\s*(\S*)")

OVERRIDE = re.compile(r"STASH_OVERRIDE=(?:\"([^\"]*)\"|'([^']*)'|(\S*))")

#: A here-document's body: text for a file or a commit message, not commands.
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1[^\n]*\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)

REASON = ("`git stash %s` is refused: it takes uncommitted changes out of the working tree (every one of them "
          "when no path is given, and this clone may hold other work's), or deletes a stash, and the work "
          "comes back only if a second command is remembered. To compare with the committed version leave "
          "the tree alone: `git diff -- <path>`, `git show HEAD:<path>`, or a second tree with "
          "`git worktree add <dir> HEAD`. `git stash list`, `show`, `pop`, `apply` and `branch` are allowed. "
          "If a stash really is what was asked for, prefix the command with "
          "STASH_OVERRIDE=\"<why, 10 characters or more>\".")


def refused(cmd):
    """The offending subcommand text ('' for a bare `git stash`), or None when nothing is refused."""
    text = HEREDOC.sub("\n", (cmd or "").replace("\\\n", " "))
    for seg in re.split(r"[;&|\n]+", text):
        m = STASH.match(seg)
        if not m:
            continue
        sub = m.group(1)
        if sub in ALLOWED:
            continue
        o = OVERRIDE.search(seg)
        why = next((g for g in o.groups() if g), "") if o else ""
        if len(why.strip()) >= 10:
            continue
        return sub
    return None


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") != "Bash":
            return
        cmd = (data.get("tool_input") or {}).get("command", "") or ""
        if "stash" not in cmd:
            return
        sub = refused(cmd)
        if sub is None:
            return
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": REASON % sub}}))
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
