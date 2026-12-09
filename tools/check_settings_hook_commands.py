#!/usr/bin/env python3
"""Refuse a hook command in .claude/settings.json that names its hook without the project-directory variable.

visibility: public

THE RULE. `.claude/settings.json` ships on both sync legs, so every hook command names its script
through Claude Code's project-directory variable, which the harness sets to wherever the clone is:

    python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/<name>.py"

The bare form `$CLAUDE_PROJECT_DIR`, a quoted variable (`"$CLAUDE_PROJECT_DIR"/.claude/hooks/...`)
and a sub-folder after the variable (`${CLAUDE_PROJECT_DIR}/<Project>/.claude/hooks/...`, which a
downstream project repository uses for its own hooks) are all accepted. Refused:

  HOOK-PATH     a `.claude/hooks/` path that does not start with the variable. An absolute path
                works on one machine only; a relative one works only when the harness happens to
                start in the clone's root.
  MACHINE-PATH  an absolute path inside this clone, by any spelling of it, anywhere in a hook
                command. That is the variable already filled in.
  JSON          the file does not parse. A malformed settings file disables every setting in it,
                and a check that cannot read the file must not report it clean.
  SHAPE         `hooks` is not nested as event -> [group] -> {"hooks": [hook]}, so its commands
                cannot be read, and the check would otherwise pass over nothing.

WHY. The harness fills the variable in when it hands a skill's text to the agent, so a command
template inside a skill reaches the agent as this clone's absolute path, and copied into the
settings file it would ship that path to every downstream user. The `update-harness-config` skill
says to copy an existing entry instead; this is the gate behind that instruction. Account:
`memory/dev_logs_adapterkit/20261023n_A_Hook_Command_Names_Its_Hook_Through_The_Project_Variable.md`.

Hook commands only: permissions, environment variables and a status line are not read. Written for
Python 3.6 and later, since a downstream clone's pre-commit may fall back to the system python3.

Exit 0 clean, 1 a finding (pre-commit check 37 blocks on it).

Usage:  python3 tools/check_settings_hook_commands.py --staged    # the index version (pre-commit)
        python3 tools/check_settings_hook_commands.py             # the working-tree file
        python3 tools/check_settings_hook_commands.py --file <settings.json>

Author: Jing Tao with Claude on Perlmutter.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ".claude/settings.json"
HOOKS_DIR = ".claude/hooks/"
# What may stand before `.claude/hooks/` once quotes are removed: the variable, braced or bare,
# then any number of relative folders.
ANCHORED = re.compile(r"^\$(?:\{CLAUDE_PROJECT_DIR\}|CLAUDE_PROJECT_DIR)/(?:[^/]+/)*$")
# A shell word ends at whitespace or an operator. Quotes do not end it: `"$X"/a` is one word.
WORD_END = set(" \t\n;&|()<>")
# An absolute path: a `/` that does not continue a variable, a word or another path.
ABSPATH = re.compile(r"(?<![\w$}./~-])/[^\s\"';&|()<>]+")


def hook_path_prefix(cmd, i):
    """The part of the shell word before position `i`, with quotes removed and any `NAME=` dropped."""
    j = i
    while j > 0 and cmd[j - 1] not in WORD_END:
        j -= 1
    prefix = cmd[j:i].replace('"', "").replace("'", "")
    return prefix.rsplit("=", 1)[-1]


def inside(path, root_real):
    real = os.path.realpath(path)
    return real == root_real or real.startswith(root_real + os.sep)


def commands(data):
    """(where, command) for every hook command, and the SHAPE problems that hid any of them."""
    out, shape = [], []
    if not isinstance(data, dict):
        return out, ["the file is a JSON %s, not an object" % type(data).__name__]
    hooks = data.get("hooks")
    if hooks is None:
        return out, shape
    if not isinstance(hooks, dict):
        return out, ["`hooks` is a %s, not an object of events" % type(hooks).__name__]
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            shape.append("%s is a %s, not a list of groups" % (event, type(groups).__name__))
            continue
        for gi, group in enumerate(groups):
            where = "%s[%d]" % (event, gi)
            if isinstance(group, dict) and group.get("matcher"):
                where += " (matcher %s)" % group["matcher"]
            entries = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(entries, list):
                shape.append("%s has no `hooks` list" % where)
                continue
            for hi, hook in enumerate(entries):
                if not isinstance(hook, dict):
                    shape.append("%s hook %d is not an object" % (where, hi))
                elif hook.get("type", "command") == "command":
                    cmd = hook.get("command")
                    if not isinstance(cmd, str):
                        shape.append("%s hook %d has no command string" % (where, hi))
                    else:
                        out.append(("%s hook %d" % (where, hi), cmd))
    return out, shape


def findings(text, repo):
    """[(code, where, detail)] for one settings file's text; empty means clean."""
    try:
        data = json.loads(text)
    except ValueError as e:
        return [("JSON", SETTINGS, "does not parse (%s); a malformed file disables every setting in it" % e)]
    cmds, shape = commands(data)
    out = [("SHAPE", SETTINGS, s) for s in shape]
    root_real = os.path.realpath(str(repo))
    for where, cmd in cmds:
        for m in re.finditer(re.escape(HOOKS_DIR), cmd):
            prefix = hook_path_prefix(cmd, m.start())
            if not ANCHORED.match(prefix):
                out.append(("HOOK-PATH", where, "names %s%s... without the project-directory variable: %s"
                            % (prefix or "(nothing)", HOOKS_DIR, cmd)))
        for m in ABSPATH.finditer(cmd):
            if inside(m.group(0), root_real):
                out.append(("MACHINE-PATH", where, "carries this clone's own path %s: %s" % (m.group(0), cmd)))
    return out


def staged_text(repo):
    """The index version of the settings file, or None when the index holds none."""
    r = subprocess.run(["git", "-C", str(repo), "show", ":" + SETTINGS],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    return r.stdout if r.returncode == 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--staged", action="store_true", help="read the staged (index) version")
    g.add_argument("--file", type=Path, help="read this file instead of the repository's")
    ap.add_argument("--repo", type=Path, default=ROOT,
                    help="the clone whose settings and whose own path are checked (default: this one)")
    a = ap.parse_args(argv)

    if a.staged:
        text, label = staged_text(a.repo), "staged " + SETTINGS
        if text is None:
            print("check_settings_hook_commands: no %s in the index; nothing to check" % SETTINGS)
            return 0
    else:
        path = a.file or (a.repo / SETTINGS)
        if not path.is_file():
            print("check_settings_hook_commands: %s not found; nothing to check" % path)
            return 0
        text, label = path.read_text(), str(path)

    bad = findings(text, a.repo)
    if not bad:
        print("check_settings_hook_commands: %s -- every hook command names its hook through "
              "the project-directory variable" % label)
        return 0
    print("check_settings_hook_commands: %d problem(s) in %s:" % (len(bad), label))
    for code, where, detail in bad:
        print("  %-12s %s: %s" % (code, where, detail))
    print('  Write a hook command as:  python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/<name>.py"')
    print("  Easiest: copy an existing entry and change only the hook's filename. A command shown in a")
    print("  skill may arrive with the variable already filled in as this clone's path, so do not copy it")
    print("  from there. Skill: update-harness-config, step 5.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
