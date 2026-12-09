#!/usr/bin/env python3
"""PreToolUse (Bash) hook: refuse a command that uses /dev/null, which this machine's rule forbids.

visibility: public

WHY THIS EXISTS
---------------

The PI's standing instruction on this HPC system: "we are on hpc and we should not use /dev/null at
all" (2026-11-27). Output thrown away is output nobody can read when the command goes wrong, and a
redirect to /dev/null is typed most often in a quick diagnostic command, where nothing else checks
it. Recording each lapse in a self-review did not change the habit: one calibration drive made four
such redirects in one review window and five in the next
(`memory/dev_logs_adapterkit/reflection/20261128b_Reflection_The_Gates_Caught_What_The_Preflight_Would_Have_Named.md`).
So the rule sits in front of the command.

WHAT IT REFUSES
---------------

A Bash command whose text contains `/dev/null` anywhere outside the body of a here-document: a
redirect in any form (`>/dev/null`, `2>/dev/null`, `&>/dev/null`, `< /dev/null`), an argument
(`--output=/dev/null`, `cp x /dev/null`), inside `bash -c "..."` or `python -c "..."`. A here-document
fed to an interpreter (`python`, `bash`, `sh`, `perl`, `node`, `Rscript`) is code, so its body is
checked too; one fed to anything else (`cat > file`, `git commit -F -`) is text, a file's content or
a message, and is not.

Instead: send output you do not need to a file under the repository's `tmp/`
(`> tmp/<name>.txt 2>&1`), or let it print.

OVERRIDE
--------

A command that only MENTIONS the string, a search for it say, carries
`DEVNULL_OVERRIDE="<why>"`, at least 10 characters, so the reason is in the transcript:
`DEVNULL_OVERRIDE="searching the hooks for the string" git grep -n /dev/null -- .claude`.

NOT SEEN
--------

A script file that uses /dev/null when run (`bash run.sh`), and a here-document that writes one into
a file. Files are a commit-time question (the `TODO.md` item on /dev/null).

DEGRADES
--------

Every failure of the hook itself is silent and allows the command.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import re
import sys

#: A here-document: group 1 the line up to `<<`, group 3 its delimiter, group 4 its body.
HEREDOC = re.compile(r"([^\n]*?)<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2[^\n]*\n(.*?)\n[ \t]*\3[ \t]*(?=\n|$)", re.S)

#: A command word that makes a here-document's body code rather than text.
INTERPRETER = re.compile(r"(?:^|[\s/(|;&])(?:python[0-9.]*|bash|sh|zsh|ksh|perl|node|Rscript)\b(?:\s+-\S*)*\s*-?\s*$")

OVERRIDE = re.compile(r"DEVNULL_OVERRIDE=(?:\"([^\"]*)\"|'([^']*)'|(\S*))")

REASON = ("/dev/null is not used on this machine (the PI's rule: \"we are on hpc and we should not use /dev/null "
          "at all\"). Send output you do not need to a file under the repository's tmp/, for example "
          "`> tmp/<name>.txt 2>&1`, or let it print. If the command only mentions the string (a search for it), "
          "prefix it with DEVNULL_OVERRIDE=\"<why, 10 characters or more>\".")


def code_text(cmd):
    """The command with every TEXT here-document body removed; an interpreter's body stays."""
    def keep(m):
        return m.group(0) if INTERPRETER.search(m.group(1)) else m.group(1) + "\n"
    return HEREDOC.sub(keep, (cmd or "").replace("\\\n", " "))


def refused(cmd):
    """True when the command uses /dev/null and carries no override of 10 characters or more."""
    if "/dev/null" not in (cmd or ""):
        return False
    o = OVERRIDE.search(cmd)
    why = next((g for g in o.groups() if g), "") if o else ""
    if len(why.strip()) >= 10:
        return False
    return "/dev/null" in code_text(cmd)


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") != "Bash":
            return
        cmd = (data.get("tool_input") or {}).get("command", "") or ""
        if not refused(cmd):
            return
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": REASON}}))
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
