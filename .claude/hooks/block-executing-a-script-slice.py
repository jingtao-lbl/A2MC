#!/usr/bin/env python3
"""PreToolUse (Bash) hook: REFUSES a command that executes text a reader command cuts out of a script (`eval "$(sed ... x.sh)"`, `source <(awk ... x.sh)`, a slice piped into `bash`).

visibility: public

WHY THIS EXISTS
---------------

A slice of a script is code, and executing it runs every line in it with none of the script's earlier
lines run first: no variables, no guards. On 2026-12-18 a helper read a sync leg's array with
`eval "$(sed -n '/^INCLUDE_FILES=(/,/^)/p' <leg>)"`. The start pattern matched a second line further down,
so `sed` printed 813 lines instead of 170 and `eval` executed them with no destination, no source and no
dry-run flag set. Nothing was written only because every write in that stretch happened to be guarded.
What the helper wanted was DATA, and data is read, not run. Account:
`memory/dev_logs_adapterkit/reflection/20261218c_Reflection_A_Script_Slice_Was_Executed_And_Two_Legs_Were_Edited_Unread.md`.

WHAT IT REFUSES
---------------

In a Bash command, or in an ad hoc shell script the command runs (one git does not track, read one level
deep), any of these whose text comes from a reader command (`sed`, `awk`, `grep`, `head`, `tail`, `cut`,
`perl`) naming a script (a repository script, or any argument ending in .sh, .bash or .py):

    eval "$(sed ... x.sh)"     eval `awk ... x.sh`        source <(head ... x.sh)    . <(sed ... x.sh)
    bash <(sed ... x.sh)       bash -c "$(sed ... x.sh)"  sed ... x.sh | bash        (and sh, zsh)

It does not refuse reading a slice (`sed -n 5,9p x.sh`), reading one into an array as data
(`mapfile -t A < <(sed ... x.sh)`), sourcing or running a whole script, or `eval` of a command that is not
a reader (`eval "$(ssh-agent -s)"`, a tool that prints its settings).

OVERRIDE
--------

`A2MC_SLICE_OVERRIDE="<why>"` on the command (at least 10 characters, so the reason lands in the
transcript).

DEGRADES
--------

It reads the command's words with the read-before-run reminder's helpers
(`.claude/hooks/remind-read-script-before-run.py`); if those cannot be loaded, or the payload is broken,
it exits 0 and prints nothing.

Schema: denies via {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision":
"deny", "permissionDecisionReason": ...}}.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))

READERS = ("sed", "gsed", "awk", "gawk", "mawk", "grep", "egrep", "head", "tail", "cut", "perl")
SHELLS = ("bash", "sh", "zsh")
OVERRIDE = re.compile(r"""\bA2MC_SLICE_OVERRIDE=(?:"([^"]*)"|'([^']*)'|(\S+))""")
SCRIPT_NAME = re.compile(r"\.(?:sh|bash|py)[\"']?$")


def reader_module():
    """The reminder hook's module, for its command helpers. None when it cannot be loaded."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_read_first", os.path.join(HERE, "remind-read-script-before-run.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def closing(text, i):
    """The index of the `)` closing the `(` at text[i], counting nested parentheses; -1 if none."""
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "(":
            depth += 1
        elif text[j] == ")":
            depth -= 1
            if depth == 0:
                return j
    return -1


def sliced_script(inner, cwd, mod):
    """The script a reader stage of `inner` names, when one of its stages is a reader; else None."""
    for stage in re.split(r"\|\||&&|[;\n|]", inner):
        toks = mod.strip_prefix(mod.tokens(stage))
        if not toks or os.path.basename(toks[0]) not in READERS:
            continue
        for a in toks[1:]:
            if a.startswith("-"):
                continue
            if SCRIPT_NAME.search(a):
                return a.strip("\"'")
            p = mod.resolve(a, cwd)
            if p and mod.in_repo(p) and mod.is_script(p):
                return a
    return None


def executed_slices(text, cwd, mod):
    """(construct, script) for each place `text` executes a slice of a script."""
    found = []
    body = mod.drop_heredocs(text)
    # eval "$( ... )", eval $( ... ), eval `...`
    for m in re.finditer(r"\beval\s+[\"']?(\$\(|`)", body):
        if m.group(1) == "`":
            end = body.find("`", m.end())
            inner = body[m.end():end] if end > 0 else ""
        else:
            k = m.end() - 1
            end = closing(body, k)
            inner = body[k + 1:end] if end > 0 else ""
        s = sliced_script(inner, cwd, mod)
        if s:
            found.append(("`eval` of its output", s))
    # source <( ... ), . <( ... ), bash|sh|zsh [opts] <( ... )
    for m in re.finditer(r"(?:^|[\s;&|(])(source|\.|bash|sh|zsh)(?:\s+-\w+)*\s+<\(", body):
        k = m.end() - 1
        end = closing(body, k)
        s = sliced_script(body[k + 1:end] if end > 0 else "", cwd, mod)
        if s:
            found.append(("`%s <(...)` of its output" % m.group(1), s))
    # bash|sh|zsh -c "$( ... )"
    for m in re.finditer(r"\b(bash|sh|zsh)\s+-c\s+[\"']?\$\(", body):
        k = m.end() - 1
        end = closing(body, k)
        s = sliced_script(body[k + 1:end] if end > 0 else "", cwd, mod)
        if s:
            found.append(("`%s -c` of its output" % m.group(1), s))
    # reader ... | bash   (a pipeline whose later stage is a shell reading standard input)
    for seg in re.split(r"\|\||&&|[;\n]", body):
        stages = re.split(r"(?<!\|)\|(?!\|)", seg)
        for i in range(1, len(stages)):
            toks = mod.strip_prefix(mod.tokens(stages[i]))
            if toks and os.path.basename(toks[0]) in SHELLS and all(t.startswith("-") for t in toks[1:]):
                s = sliced_script("|".join(stages[:i]), cwd, mod)
                if s:
                    found.append(("a pipe into `%s`" % os.path.basename(toks[0]), s))
    return found


def untracked(path):
    """True when git does not track this file in the repository; in a tree git cannot read, a file
    under the repository's tmp/. Only such ad hoc scripts are read: committed code was reviewed."""
    r = os.path.realpath(ROOT)
    p = os.path.realpath(path)
    if not p.startswith(r + os.sep):
        return True
    rel = p[len(r) + 1:]
    try:
        top = subprocess.run(["git", "-C", ROOT, "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=5, universal_newlines=True)
        if top.returncode == 0 and os.path.realpath(top.stdout.strip()) == r:
            ls = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", "--", rel],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
            return ls.returncode != 0
    except Exception:
        pass
    return rel == "tmp" or rel.startswith("tmp/")


def findings(cmd, cwd, mod):
    """(where, construct, script) for the command and each ad hoc shell script it runs."""
    out = [("the command", c, s) for c, s in executed_slices(cmd, cwd, mod)]
    for p in mod.run_targets(cmd, cwd):
        if not p or not os.path.isfile(p) or not p.endswith((".sh", ".bash")) or not untracked(p):
            continue
        try:
            if os.path.getsize(p) > 1000000:
                continue
            with open(p, errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        r = os.path.realpath(ROOT)
        rel = os.path.realpath(p)[len(r) + 1:] if os.path.realpath(p).startswith(r + os.sep) else p
        out += [("the ad hoc script %s it runs" % rel, c, s) for c, s in executed_slices(text, cwd, mod)]
    return out


def main():
    payload = json.load(sys.stdin)
    if payload.get("tool_name") != "Bash":
        return
    cmd = (payload.get("tool_input") or {}).get("command") or ""
    if not isinstance(cmd, str) or not cmd:
        return
    m = OVERRIDE.search(cmd)
    if m and len((m.group(1) or m.group(2) or m.group(3) or "").strip()) >= 10:
        return
    mod = reader_module()
    if mod is None:
        return
    hits = findings(cmd, payload.get("cwd") or ROOT, mod)
    if not hits:
        return
    rows = ["  %s: %s, on text cut out of %s" % h for h in hits]
    reason = ("Held: this executes a slice of a script.\n" + "\n".join(rows) + "\n"
              "A slice of a script is code: executing it runs every line in it, with none of the script's "
              "earlier lines run first (no variables, no guards). A range pattern that matches twice runs far "
              "more than you meant: on 2026-12-18 an `eval` of a `sed` range ran 813 lines of a sync leg with "
              "its destination unset. If you want DATA from the script, extract it to a file under tmp/, look "
              "at it, and read it as data (quoted values, `mapfile`), never execute it. If executing it is "
              "really meant, put A2MC_SLICE_OVERRIDE=\"<why>\" (at least 10 characters) on the command.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
