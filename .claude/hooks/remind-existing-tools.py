#!/usr/bin/env python3
"""PreToolUse (Write, Bash) hook: before a NEW script is written, names the indexed tools that already do something like it.

visibility: public

WHY THIS EXISTS
---------------

The tool index, `docs/a2mc_reference/tools_index.md`, lists every script under `tools/` and `scripts/`
with its one-line summary, and nothing put it in front of the agent at the moment it mattered: when a
new script is about to be written. A script written from scratch where an existing tool did the job
is one of the scored lapses of the self-reviews (`existing-script-not-reused` in
`tools/step_preflight.py`). Being listed is not being read; this shows the few rows that matter,
when they matter. Account:
`memory/dev_logs_adapterkit/20261114g_The_Tool_Index_Is_Kept_Current_And_Shown_Before_A_New_Script_Is_Written.md`.

WHAT IT DOES
------------

On a Write that CREATES a `.py` or `.sh` file under `tools/`, `scripts/`, a case's `scripts/` or a
case's `memory/phase_results/`, it reads the committed index and prints up to six scripts whose file
name or summary shares telling words with the new file's name, with the command that searches by
other words (`python3 tools/generate_tool_index.py --like <words>`). The matching is the generator's
own (`alike()` in `tools/generate_tool_index.py`), imported, so the hook and the command agree.

The same holds for a Bash command that creates the script from a heredoc (`cat > <file> <<'EOF'` or
`tee <file> <<'EOF'`), read with the reminder hook's own pattern (`HEREDOC_WRITE` in
`remind-read-script-before-run.py`), imported so the two hooks read that form alike. A heredoc was how
one script reached a phase folder unseen by this hook (reflection
`memory/dev_logs_adapterkit/reflection/20261127l_Reflection_The_Skills_Were_Gone_After_The_Compaction_And_The_Work_Went_On.md`).
A relative target is resolved against the command's working directory, not after a `cd` inside the
command; a target held in a shell variable is not resolved.

It is a REMINDER, never a block: writing a new script is right when none of the listed ones does the
job. An existing file, a file elsewhere, and a name that matches nothing draw nothing.

DEGRADES
--------

With no index file, or if the generator cannot be imported, it prints nothing. Every failure is
silent and exits 0.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import os
import re
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INDEX = os.path.join("docs", "a2mc_reference", "tools_index.md")
WHERE = re.compile(r"^(?:tools/|scripts/|use_cases/[^/]+/scripts/|use_cases/[^/]+/memory/phase_results/).*\.(?:py|sh)$")


def generator():
    """The index generator's module, for its matching. It lives beside this hook's repository, not
    under CLAUDE_PROJECT_DIR, which a test repoints."""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "tools", "generate_tool_index.py")
    spec = importlib.util.spec_from_file_location("_tool_index", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def heredoc_reader():
    """The reminder hook's module, for its heredoc-write pattern and path resolution."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_read_first", os.path.join(os.path.dirname(os.path.abspath(__file__)), "remind-read-script-before-run.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def written_paths(payload):
    """The files this call creates: a Write's file, or the targets of a Bash command's heredoc writes."""
    tool = payload.get("tool_name")
    ti = payload.get("tool_input") or {}
    if tool == "Write":
        return [ti.get("file_path") or ""]
    if tool == "Bash":
        mod = heredoc_reader()
        cwd = payload.get("cwd") or ROOT
        return [p for p in (mod.resolve(t, cwd) for t in mod.HEREDOC_WRITE.findall(ti.get("command") or "")) if p]
    return []


def new_script(path):
    """`path` relative to the repository when it is a script that does not exist yet in a script folder."""
    if not path or os.path.exists(path):
        return None
    root = os.path.realpath(ROOT)
    real = os.path.realpath(path)
    if not real.startswith(root + os.sep):
        return None
    rel = real[len(root) + 1:]
    return rel if WHERE.match(rel) else None


def message(payload):
    rels = [r for r in (new_script(p) for p in written_paths(payload)) if r]
    if not rels:
        return None
    index = os.path.join(os.path.realpath(ROOT), INDEX)
    if not os.path.isfile(index):
        return None
    gen = generator()
    with open(index, errors="replace") as fh:
        pairs = gen.index_pairs(fh.read())
    out = []
    for rel in rels:
        found = [(r, s) for r, s in gen.alike(os.path.basename(rel), pairs) if r != rel]
        if not found:
            continue
        out += (["EXISTING TOOLS -- %s is a new script. The tool index (%s) lists these with a similar name or "
                 "purpose:" % (rel, INDEX.replace(os.sep, "/"))] +
                ["  %s -- %s" % (r, s[:110]) for r, s in found] +
                ["  Use or extend one of them if it does the job; a new script is right when none does. Search by "
                 "other words: python3 tools/generate_tool_index.py --like <words>"])
    return "\n".join(out) or None


def main():
    try:
        msg = message(json.load(sys.stdin))
        if msg:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                     "additionalContext": msg}}))
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
