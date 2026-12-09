#!/usr/bin/env python3
"""PreToolUse (Write, Edit, NotebookEdit) hook: refuse the first write into a new phase or report folder until the step preflight has run for it.

visibility: public

WHY THIS EXISTS
---------------

`tools/step_preflight.py` lists what a step needs before its first write: the governing skills, the
case's script templates, the memories bound to its files, the checks that will refuse the commit,
and the case's past self-review findings for that kind of step. It is the first item of
`calibration-discipline`'s per-cycle checklist, and the edit hook names it for a new stem's first
file, as text beside a write already under way. One calibration drive ran it before none of its
steps over a whole review window, and nearly every gate refusal of that window (a skill loaded after
its figure was drawn, a file written before its governing skill, numbers and citations the commit
checks refused) named something the preflight would have listed first; the reflection is
`memory/dev_logs_adapterkit/reflection/20261128b_Reflection_The_Gates_Caught_What_The_Preflight_Would_Have_Named.md`.
So the preflight is asked for before the first write rather than suggested beside it.

WHAT IT GATES
-------------

A Write, Edit or NotebookEdit into `use_cases/<Model>_<Case>/memory/phase_results/<stem>/` or
`use_cases/<Model>_<Case>/reports/<folder>/` when git holds no file of that folder yet (a folder being made
in this piece of work; a committed folder is not gated). It is allowed once the session, after its
newest context compaction, has run a Bash command calling `step_preflight` that names the folder.
The refusal gives the command, with the kind of step read from the folder's name.

OVERRIDE
--------

None is needed: the preflight is one quick command, and running it is what satisfies the gate.

NOT SEEN
--------

A Bash command that writes into the folder (a script's `--out-dir`, a `cp`, a heredoc). The first
file of a stem that the agent itself writes is usually a payload, a script or a caption, written
with these tools.

DEGRADES
--------

No transcript, no git, an unreadable payload or any error of the hook itself: the write is allowed.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import os
import re
import subprocess
import sys

FOLDER = re.compile(r"(use_cases/([^/]+)/(?:memory/phase_results|reports)/([^/]+))/")


def repo_root():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and os.path.isdir(env):
        return os.path.realpath(env)
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def tracked(root, folder):
    """True when git holds a file of the folder; None when git cannot answer."""
    try:
        r = subprocess.run(["git", "-C", root, "ls-files", "--", folder], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=5)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    return bool(r.stdout.strip())


def preflight_ran(path, name):
    """True when a Bash call after the newest compaction ran step_preflight naming `name`; None with no transcript."""
    try:
        fh = open(path, errors="ignore")
    except (OSError, TypeError):
        return None
    boundary, hits = -1, []
    with fh:
        for lineno, line in enumerate(fh):
            if '"compact_boundary"' in line:
                try:
                    if json.loads(line).get("subtype") == "compact_boundary":
                        boundary = lineno
                except Exception:
                    pass
                continue
            if "step_preflight" not in line or name not in line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            for blk in (rec.get("message") or {}).get("content") or []:
                if isinstance(blk, dict) and blk.get("type") == "tool_use" and blk.get("name") == "Bash":
                    cmd = (blk.get("input") or {}).get("command") or ""
                    if "step_preflight" in cmd and name in cmd:
                        hits.append(lineno)
    return any(ln > boundary for ln in hits)


def kind_of(folder, name):
    if "/reports/" in folder:
        return "report"
    if "Self_Review" in name:
        return "self-review"
    return "log"


def main():
    try:
        data = json.load(sys.stdin)
        if data.get("tool_name") not in ("Write", "Edit", "NotebookEdit"):
            return
        inp = data.get("tool_input") or {}
        target = inp.get("file_path") or inp.get("notebook_path") or ""
        root = repo_root()
        rel = os.path.relpath(os.path.realpath(target), root) if os.path.isabs(target) else target
        m = FOLDER.search(rel.replace(os.sep, "/"))
        if not m:
            return
        folder, case, name = m.group(1), m.group(2), m.group(3)
        if tracked(root, folder) is not False:
            return
        if preflight_ran(data.get("transcript_path"), name) is not False:
            return
        cmd = ("~/a2mc_env/bin/python tools/step_preflight.py --kind %s --case use_cases/%s --stem %s"
               % (kind_of(folder, name), case, name))
        reason = ("This is the first write into %s, which git does not hold yet, and this session has not run the "
                  "step preflight for it since its newest compaction. Run `%s`, load the skills it lists, then write. "
                  "The preflight lists the step's governing skills, the case's script templates and the checks that "
                  "will refuse the commit." % (folder, cmd))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
