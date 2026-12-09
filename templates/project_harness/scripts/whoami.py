#!/usr/bin/env python3
"""Who is this session working with? Resolve it, do not guess it.

visibility: public

An agent that guesses the author writes the wrong name into a log and the wrong owner onto the
board, and neither is caught by reading the result, because a wrong name looks exactly like a right
one. Keep this even for a one-person project: the artifacts outlive the single author.

Resolution order, first hit wins:

  1. $<PROJECT>_USER              explicit, per shell. The project folder's name, upper-cased with
                                  every non-alphanumeric as `_`: a folder `MyProject` reads
                                  $MYPROJECT_USER.
  2. <Project>/.me                one line, your roster id. Gitignored, per clone.
  3. `git config user.name`       matched against a roster entry's `git_name`, `name` or `id`.
  4. nothing                      EXIT 1 with instructions. There is no default, because a default
                                  here is a wrong attribution that nobody notices.

The roster is the board's `people` list in PROJECT_STATE.json: `{"id": ..., "name": ...,
"git_name": ..., "role": ...}`, of which only `id` is required.

    python3 scripts/whoami.py            # print the roster id
    python3 scripts/whoami.py --verbose  # id, name, role, open tasks, and how it was resolved

Adopted from A2MC's `templates/project_harness/`; `create-project-agent` Step 9b. Plain stdlib,
Python 3.6 compatible.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.basename(ROOT)
STATE = os.path.join(ROOT, "PROJECT_STATE.json")
ME = os.path.join(ROOT, ".me")
ENV = re.sub(r"[^A-Za-z0-9]", "_", P).upper() + "_USER"


def board():
    with open(STATE) as f:
        return json.load(f)


def resolve(d):
    """Return (roster_id, how) or (None, None). Exits on an id that is not on the roster."""
    people = {p["id"]: p for p in d.get("people", []) if p.get("id")}

    env = os.environ.get(ENV, "").strip()
    if env:
        if env not in people:
            sys.exit("%s='%s' is not on the roster (%s)" % (ENV, env, ", ".join(sorted(people)) or "empty"))
        return env, "$" + ENV

    if os.path.isfile(ME):
        with open(ME) as f:
            v = f.read().strip()
        if v:
            if v not in people:
                sys.exit("%s/.me says '%s', which is not on the roster (%s)"
                         % (P, v, ", ".join(sorted(people)) or "empty"))
            return v, "%s/.me" % P

    try:
        gitname = subprocess.run(["git", "config", "user.name"], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, universal_newlines=True,
                                 timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        gitname = ""
    if gitname:
        for pid, p in people.items():
            for c in (p.get("git_name"), p.get("name"), pid):
                if c and c.lower() == gitname.lower():
                    return pid, "git config user.name = '%s'" % gitname

    return None, None


def main():
    d = board()
    pid, how = resolve(d)
    if not pid:
        people = sorted(p["id"] for p in d.get("people", []) if p.get("id"))
        sys.stderr.write(
            "Could not determine who you are, and the author is never assumed. Pick one:\n\n"
            "  export %s=<id>                 # per shell\n"
            "  echo <id> > %s/.me             # per clone, gitignored\n"
            "  git config user.name '<your name>'   # if it matches the roster\n\n"
            "Roster ids: %s\n"
            "Add yourself to `people` in %s/PROJECT_STATE.json if you are missing.\n"
            % (ENV, P, ", ".join(people) or "(the roster is empty)", P))
        sys.exit(1)

    p = {x["id"]: x for x in d.get("people", []) if x.get("id")}[pid]
    if "--verbose" in sys.argv or "-v" in sys.argv:
        mine = [t for t in d.get("tasks", [])
                if t.get("owner") == pid and t.get("status") not in ("completed", "abandoned")]
        print("id      : %s" % pid)
        print("name    : %s" % p.get("name", "?"))
        print("role    : %s" % p.get("role", "?"))
        print("open    : %d task(s)" % len(mine))
        print("via     : %s" % how)
    else:
        print(pid)


if __name__ == "__main__":
    main()
