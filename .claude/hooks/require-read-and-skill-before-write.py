#!/usr/bin/env python3
"""PreToolUse (Write, Edit, NotebookEdit, Bash) hook: REFUSES an edit of a script that was not read in full, a write into a skill-governed path before its skill is loaded, and any shell write of a skill, a case log or a case report.

visibility: public

WHY THIS EXISTS
---------------

Two reminders already cover these moments, and both were read past. Across eight scored self-reviews
the largest class of lapse was a step done without its governing skill (24 findings), and the reminder
that names a script's unread lines fired and was ignored in three reviews in a row. The record of those
reviews shows the opposite for a refusal: every gate that refuses held. So the two cases with a file
write to key on are refused here, each with a remedy that is always available. Accounts:
`memory/dev_logs_adapterkit/20261113x_Synthesis_Of_Every_Self_Evaluation_And_What_Would_Improve_The_Work.md`
(sections 5, 7 and 9) and
`memory/dev_logs_adapterkit/20261114d_A_Write_Is_Refused_Until_The_Script_Is_Read_And_The_Skill_Loaded.md`.

WHAT IT GATES
-------------

A. AN EDIT OF AN EXISTING REPOSITORY SCRIPT (a file ending in .py, .sh or .bash, or starting with `#!`)
   while the session transcript, since its newest compaction, holds no read of some of its lines. The
   refusal names the unread line ranges. Reading them, by the Read tool or `cat`/`sed -n`, passes it. A
   file this session wrote whole counts as read. The read evidence is the same as the reminder's,
   `.claude/hooks/remind-read-script-before-run.py`, which this imports so the two cannot disagree.
   RUNNING a script is not gated here: before a run that hook shows the script's effects instead.

B. A WRITE INTO A SKILL-GOVERNED PATH while none of the skills that govern it has been invoked in this
   session since its newest compaction (a compaction discards a skill's text):

       memory/dev_logs*/**.md                  log
       use_cases/<Model>_<Case>/memory/logs/*.md   a PHASE log (its name a PhaseLogger stem, or a
                                               `write_phase_log.py --phase N` run): that phase's
                                               own skill; any other case log: calibration-log or
                                               a phase skill
       use_cases/<Model>_<Case>/reports/**.md  write-report, summarize-calibration-round,
                                               compare-calibration-rounds
       .claude/skills/<name>/SKILL.md          refine-skill, add-skill
       .claude/hooks/*, .claude/settings.json  update-harness-config
       .claude_memory/*.md                     manage-auto-memory, memory-checkup
       models/<m>/curated_seed*.yaml           wire-knowledge-graph, inject-knowledge, onboard-model,
                                               build-rag-from-scratch
       a NEW .py or .sh under tools/, scripts/ add-tool (creating the file only; an edit of an
       or a case's reports/                    existing script is held by A, not by this row; a
                                               case's scripts/ and results folders have their own
                                               commit checks and are not held here)

   The refusal names the skill to load. A governing skill that is not in this tree (a private skill
   in a released copy) is not required, so a copy that ships without it is never held on it.

C. THE SAME TWO RULES FOR A BASH COMMAND THAT WRITES A FILE IN ONE OF THE PLAIN FORMS: a redirection
   (`> path`, `>> path`), `tee path`, or `sed -i ... path`. The target is read from the command line,
   after a leading `cd`, with heredoc bodies removed. A shell variable assigned earlier in the same
   command is expanded first: a plain value (`D=tools`, `D="$C/x"`), or `$(ls -d <pattern>)` when the
   pattern matches exactly one path (resolved by glob, never run).
   ALSO HELD: a Python program given by heredoc or `-c` that writes a file (`.write_text(`,
   `.write_bytes(`, `open(...)` in a write mode, `shutil.copy`/`move`). Every existing repository
   script named among its arguments or as a string literal in the program is then a target. Only
   scripts: an argument that is data is not held. A heredoc rewrite of a script, and a `sed -i` on a
   path held in a variable, are how unread scripts were edited past this gate (self-review reflection
   `memory/dev_logs_adapterkit/reflection/20261127j_Reflection_A_Diagnostic_Figure_Was_Never_Checked_Against_The_Scorer.md`).
   ALSO HELD: a run of `tools/write_phase_log.py ... --site-dir <case>`, which writes a phase log into
   that case's `memory/logs/`; the skill rule for a case's calibration logs then applies, so the log is
   held until `calibration-log` or a phase skill has been invoked since the newest compaction. After a
   compaction, a phase's log written from recall of skills whose text was gone was refused only when its
   claims were checked (reflection
   `memory/dev_logs_adapterkit/reflection/20261127l_Reflection_The_Skills_Were_Gone_After_The_Compaction_And_The_Work_Went_On.md`).
   ALSO HELD: an AD HOC PROGRAM the command runs from a file: `python <file>`, `bash`/`sh`/`zsh <file>`,
   `source <file>`, or the file run directly, when git does not track it (a program written this
   session, in tmp/ or anywhere; in a tree git cannot read, a file under tmp/). A Python file is read as
   an inline program is, with the run's arguments; a shell file as a command is, one level deep. A
   tracked tool is not held: running a reviewed tool is a run, whose effects the reminder shows. Both
   legs of a sync were once edited unread through generated programs in tmp/, which this gate did not
   read (reflection
   `memory/dev_logs_adapterkit/reflection/20261218c_Reflection_A_Script_Slice_Was_Executed_And_Two_Legs_Were_Edited_Unread.md`).
   This is still the cheap version. NOT seen: a write by awk, `cp`, `mv`, `dd`, `patch` or `git apply`
   outside rule D, a program a tracked tool runs, a path built at run time inside the program, a variable
   set any other way (an export from an earlier command, a command substitution other than
   `ls -d`), and a redirection inside `bash -c "..."`. A quoted `>` (as in `echo "a > b"`) is text and
   is not read as a redirection.

D. A SHELL WRITE OF A SKILL, A CASE'S CALIBRATION LOG OR A CASE REPORT (`.claude/skills/<name>/SKILL.md`,
   `use_cases/<Model>_<Case>/memory/logs/*.md`, `use_cases/<Model>_<Case>/reports/**.md`), refused
   outright whatever skill is loaded: these are edited with the Edit tool, or written whole with Write, so
   the edit-time reminders fire and the transcript records the edit. Judged by where the write lands, not
   by a path the command mentions, so reading one and writing elsewhere passes. Read: the forms of C;
   `sed -i` and a redirection whose target still holds a loop variable (`.claude/skills/$s/SKILL.md`, a
   leftover variable or glob standing for one path segment); `cp`, `mv`, `install` and `ln` onto one,
   into a directory by the source's name; `perl -i`; `git apply` or `patch` whose patch touches one; and
   a Python program given by heredoc or `-c`, parsed with `ast`, whose write call (`.write_text`,
   `.write_bytes`, `open` in a write mode, `shutil.copy`/`move`, `os.rename`/`replace`, `Path.rename`)
   resolves to one, through string literals, f-strings, `Path(...)` and `/`, `sys.argv[i]` matched to
   the run's arguments, names assigned in the program and loop variables. A write whose target the
   parse cannot follow is held when the program names such a path, or `SKILL.md`; a program that does
   not parse under this Python is read by C's pattern instead. Passes: a read; git checkout, restore,
   cherry-pick and merge, which write committed content; a tool run by path whose job is to write the
   file (`tools/write_phase_log.py`, `tools/case_state.py --append-to`, `tools/self_eval_score.py
   --write`). A Python program's resolved write targets also reach A and B, so such a program creating a
   new script needs `add-tool`. Rule: the PI, 2026-11-28, designed with another session; account
   `memory/dev_logs_adapterkit/20261128r_The_Write_Gate_Refuses_A_Shell_Write_Of_A_Skill_A_Case_Log_Or_A_Report.md`.

OVERRIDE
--------

None is needed for a write through the write tools: each refusal names a remedy that is always
possible (read the lines, load the skill). A Bash command is read by pattern and can be misread, so
it alone takes `A2MC_WRITE_GATE_OVERRIDE="<why>"` on the command (at least 10 characters, so the
reason lands in the transcript). To switch the whole gate off for a session, set
`A2MC_WRITE_GATE=off` in the environment the harness starts hooks with
(`.claude/settings.local.json`, `env`).

DEGRADES
--------

With no transcript in the payload nothing can be shown to be unread or unloaded, so both checks are
skipped. If the reminder hook cannot be imported, check A and all of C are skipped (C uses its
command helpers). Every failure exits 0 and prints nothing, so a broken gate passes instead of
blocking every write.

Schema: denies via {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision":
"deny", "permissionDecisionReason": ...}}.

Author: Jing Tao with Claude on Perlmutter
"""
import ast
import glob
import json
import os
import re
import shlex
import subprocess
import sys

ROOT =os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))

#: (path pattern, relative to the repository; the skills any ONE of which governs it; what it is)
GOVERNED = (
    (r"^memory/dev_logs[^/]*/.+\.md$", ("log",), "a development log"),
    (r"^use_cases/[^/]+/memory/logs/[^/]+\.md$",
     ("calibration-log", "phase0-design", "phase1-exploration", "phase2-screening", "phase3-diagnosis",
      "phase4-hypothesis", "phase5-testing", "phase6-refinement"), "a case's calibration log"),
    (r"^use_cases/[^/]+/reports/.+\.md$",
     ("write-report", "summarize-calibration-round", "compare-calibration-rounds"), "a case report"),
    (r"^\.claude/skills/[^/]+/SKILL\.md$", ("refine-skill", "add-skill"), "a skill"),
    (r"^\.claude/(?:hooks/[^/]+|settings\.json)$", ("update-harness-config",), "the harness configuration"),
    (r"^\.claude_memory/[^/]+\.md$", ("manage-auto-memory", "memory-checkup"), "the memory bucket"),
    (r"^models/[^/]+/curated_seed[^/]*\.ya?ml$",
     ("wire-knowledge-graph", "inject-knowledge", "onboard-model", "build-rag-from-scratch"),
     "a model's curated seed"),
    # A fourth element, True, holds the row only for a file that does not exist yet.
    (r"^(?:tools|scripts|use_cases/[^/]+/reports)/.+\.(?:py|sh)$", ("add-tool",), "a new script", True),
)

#: A PHASE log is governed by its own phase skill, which its commit requires anyway (check C11), so a
#: log written with `calibration-log` alone is held here rather than refused at the commit. A copy of
#: `_PHASE_SKILL` in tools/check_calibration_log_conformance.py: this hook runs under the system python3
#: and cannot import that module, and tests/test_step_preflight_phase.py fails when the two disagree.
PHASE_SKILL = {0: "phase0-design", 1: "phase1-exploration", 2: "phase2-screening", 3: "phase3-diagnosis",
               4: "phase4-hypothesis", 5: "phase5-testing", 6: "phase6-refinement"}
PHASE_STEM = re.compile(r"^\d{8}z*[a-z]_phase([0-7])_")
PHASE_LOG_N = re.compile(r"^<the phase ([0-7]) log ")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def relpath(path):
    r = os.path.realpath(ROOT)
    p = os.path.realpath(path)
    return p[len(r) + 1:] if p.startswith(r + os.sep) else None


def reader():
    """The reminder hook's module, for its read evidence. None when it cannot be loaded."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_read_first", os.path.join(HERE, "remind-read-script-before-run.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def skills_since_compaction(transcript, own_id):
    """The skills invoked after the session's newest compaction, or None with no transcript."""
    found = set()
    try:
        fh = open(transcript, errors="ignore")
    except (OSError, TypeError):
        return None
    with fh:
        for line in fh:
            if '"compact_boundary"' in line:
                try:
                    if json.loads(line).get("subtype") == "compact_boundary":
                        found = set()
                except ValueError:
                    pass
                continue
            if '"Skill"' not in line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            content = (rec.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Skill" \
                        and b.get("id") != own_id:
                    name = str((b.get("input") or {}).get("skill") or "").strip().lstrip("/")
                    if name:
                        found.add(name.split(":")[-1])
    return found


def unread_script_lines(path, payload):
    """The unread line ranges of an existing repository script, as text, or '' when there are none
    or they cannot be established."""
    mod = reader()
    transcript = payload.get("transcript_path")
    if mod is None or not transcript or not os.path.isfile(transcript):
        return ""
    real = os.path.realpath(path)
    if not (os.path.isfile(real) and mod.in_repo(real) and mod.is_script(real)):
        return ""
    reads, _searched = mod.evidence(transcript, {real}, payload.get("tool_use_id"), payload.get("cwd") or ROOT)
    n = mod.line_count(real)
    gaps = mod.unread(reads.get(real, []), n)
    return "lines %s of %d" % (mod.fmt(gaps), n) if gaps else ""


def governing(rel):
    """(the skills that govern this path and exist in this tree, what the path is), or (None, None)."""
    for row in GOVERNED:
        pattern, skills, what = row[:3]
        if re.match(pattern, rel):
            if len(row) > 3 and row[3] and os.path.exists(os.path.join(ROOT, rel)):
                continue                        # the row governs CREATING the file, not editing it
            here = tuple(s for s in skills
                         if os.path.isfile(os.path.join(ROOT, ".claude", "skills", s, "SKILL.md")))
            if what == "a case's calibration log":
                base = rel.rsplit("/", 1)[-1]
                m = PHASE_STEM.match(base) or PHASE_LOG_N.match(base)
                ps = PHASE_SKILL.get(int(m.group(1))) if m else None
                if ps and os.path.isfile(os.path.join(ROOT, ".claude", "skills", ps, "SKILL.md")):
                    return (ps,), "a Phase %s log" % m.group(1)
            return here, what
    return None, None


BASH_OVERRIDE = re.compile(r"""\bA2MC_WRITE_GATE_OVERRIDE=(?:"([^"]*)"|'([^']*)'|(\S+))""")
VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")
LS_ASSIGN = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=\$\(\s*ls\s+-d\s+(\S+)\s*\)\s*$")
PYTHON = re.compile(r"^(?:.*/)?python[0-9.]*$")
PY_WRITES = re.compile(r"\.write_(?:text|bytes)\s*\(|\bopen\s*\([^)]*['\"][wax]b?\+?['\"]|\bshutil\.(?:copy\w*|move)\s*\(")
STR_LIT = re.compile(r"""(?:"([^"\n]+)"|'([^'\n]+)')""")

#: D. Paths a shell command may not write at all, whatever skill is loaded: each is edited with the Edit
#: tool, or written whole with Write, so the edit-time reminders fire and the transcript records the edit.
#: (pattern, what it is). A tool run by path whose job is to write one is not a shell write and passes.
SHELL_REFUSED = (
    (r"^\.claude/skills/[^/]+/SKILL\.md$", "a skill"),
    (r"^use_cases/[^/]+/memory/logs/[^/]+\.md$", "a case's calibration log"),
    (r"^use_cases/[^/]+/reports/.+\.md$", "a case report"),
)
#: A variable or glob left in a target stands for one path segment when matching SHELL_REFUSED.
WILD = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}|\$[A-Za-z_][A-Za-z0-9_]*|[*?]")
#: Words that open a command list inside a loop or a branch, before the command that writes.
CONTROL = ("do", "then", "else", "elif", "if", "while", "until", "{", "(", "!", "time")
UNKNOWN = "\x00"                                      # a part of a Python write target the parse cannot read
STR_NODES = tuple(t for t in (getattr(ast, "Str", None), getattr(ast, "Constant", None)) if t)
PATH_CALLS = ("Path", "PurePath", "PosixPath", "join", "abspath", "normpath", "expanduser", "realpath",
              "str", "fspath")
WRITE_MODE = re.compile(r"[wax+]")
ASSIGN_TOK = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def shell_refused(text, cwd):
    """(repository-relative path, what it is) when a write target is in SHELL_REFUSED, else None. A
    variable or glob left in the target stands for one segment, so `.claude/skills/$s/SKILL.md` inside a
    loop is still a skill."""
    tok = os.path.expanduser(str(text).strip("\"'"))
    tok = tok.replace("${CLAUDE_PROJECT_DIR}", ROOT).replace("$CLAUDE_PROJECT_DIR", ROOT)
    tok = WILD.sub("X", tok)
    if not tok or UNKNOWN in tok:
        return None
    rel = relpath(os.path.normpath(tok if os.path.isabs(tok) else os.path.join(cwd, tok)))
    if rel is None:
        return None
    for pattern, what in SHELL_REFUSED:
        if re.match(pattern, rel):
            return rel, what
    return None


def _str(n):
    """A string literal's value (Python 3.6 Str, 3.8+ Constant), or None."""
    if isinstance(n, STR_NODES):
        v = getattr(n, "s", None)
        if v is None:
            v = getattr(n, "value", None)
        return v if isinstance(v, str) else None
    return None


def _int(n):
    """An integer literal (Python 3.6 Num inside an Index, 3.8+ Constant), or None."""
    if hasattr(ast, "Index") and isinstance(n, getattr(ast, "Index")):
        n = n.value
    v = getattr(n, "n", None) if type(n).__name__ == "Num" else getattr(n, "value", None)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _fname(f):
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def python_program(toks, bodies):
    """(program text, its arguments as sys.argv[1:] sees them) for a Python run given by heredoc or -c, or
    None. The arguments stop at the first redirection."""
    core = toks
    while core and (ASSIGN_TOK.match(core[0]) or core[0] in ("env", "timeout", "nice", "stdbuf", "sudo")):
        core = core[1:]
    if not core or not PYTHON.match(os.path.basename(core[0])):
        return None
    rest = core[1:]
    if "-c" in rest:
        k = rest.index("-c")
        prog, args = (rest[k + 1] if k + 1 < len(rest) else ""), rest[k + 2:]
    elif bodies and "-" in rest:
        prog, args = bodies[0], rest[rest.index("-") + 1:]
    else:
        return None
    out = []
    for a in args:
        if a.startswith(("<", ">")) or re.match(r"^\d?>", a):
            break
        out.append(a)
    return prog, out


def py_writes(prog, args, cwd):
    """(the files a Python program writes, as path text with an unread segment written 'X', the string
    literals it holds) for a program run with these arguments. A target the parse cannot read holds
    UNKNOWN. None when the program does not parse under this Python."""
    try:
        tree = ast.parse(prog)
    except Exception:
        return None
    names = {}

    def cands(n, depth=0):
        if depth > 8:
            return [UNKNOWN]
        s = _str(n)
        if s is not None:
            return [s]
        if isinstance(n, ast.JoinedStr):
            return ["".join(_str(v) if _str(v) is not None else "X" for v in n.values)]
        if isinstance(n, ast.Name):
            return names.get(n.id, [UNKNOWN])
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            out = []
            for e in n.elts:
                out += cands(e, depth + 1)
            return out[:50] or [UNKNOWN]
        if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Attribute) and n.value.attr == "argv":
            i = _int(n.slice)
            return [args[i - 1]] if i is not None and 0 < i <= len(args) else [UNKNOWN]
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.Add)):
            sep = "/" if isinstance(n.op, ast.Div) else ""
            return [a + sep + b for a in cands(n.left, depth + 1) for b in cands(n.right, depth + 1)][:50]
        if isinstance(n, ast.Call):
            fn = _fname(n.func)
            if fn in ("glob", "rglob", "iterdir") and isinstance(n.func, ast.Attribute):
                pat = cands(n.args[0], depth + 1) if n.args else ["X"]
                if isinstance(n.func.value, ast.Name) and n.func.value.id == "glob":
                    return pat
                return [b + "/" + p for b in cands(n.func.value, depth + 1) for p in pat][:50]
            if fn in PATH_CALLS and n.args:
                out = [""]
                for a in n.args:
                    out = [x + ("/" if x else "") + y for x in out for y in cands(a, depth + 1)][:50]
                return out
        return [UNKNOWN]

    for _ in range(3):                                # three passes resolve a name built from a name
        new = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        new.setdefault(t.id, []).extend(cands(node.value))
                    elif isinstance(t, ast.Tuple) and isinstance(node.value, ast.Tuple) \
                            and len(t.elts) == len(node.value.elts):
                        for a, b in zip(t.elts, node.value.elts):
                            if isinstance(a, ast.Name):
                                new.setdefault(a.id, []).extend(cands(b))
            elif isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.target, ast.Name):
                new.setdefault(node.target.id, []).extend(cands(node.iter))
        names = dict((k, v[:50]) for k, v in new.items())

    targets = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f, fn = node.func, _fname(node.func)
        kw = dict((k.arg, k.value) for k in node.keywords if k.arg)
        dst = None
        if isinstance(f, ast.Attribute) and fn in ("write_text", "write_bytes"):
            dst = cands(f.value)
        elif fn == "open":
            builtin = isinstance(f, ast.Name) or (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                                                 and f.value.id in ("io", "codecs"))
            if builtin:
                mode_node = node.args[1] if len(node.args) > 1 else kw.get("mode")
            else:                                     # Path.open(mode)
                mode_node = node.args[0] if node.args else kw.get("mode")
            mode = _str(mode_node) if mode_node is not None else None
            if mode and WRITE_MODE.search(mode):
                dst = (cands(node.args[0]) if node.args else [UNKNOWN]) if builtin else cands(f.value)
        elif fn in ("copy", "copy2", "copyfile", "copytree", "move", "rename", "replace"):
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in ("shutil", "os"):
                if len(node.args) > 1:
                    srcs, dst = cands(node.args[0]), []
                    for d in cands(node.args[1]):
                        p = None if UNKNOWN in d else os.path.normpath(os.path.join(cwd, d))
                        if p and os.path.isdir(p):
                            dst += [os.path.join(d, os.path.basename(s.rstrip("/"))) for s in srcs]
                        else:
                            dst.append(d)
            elif isinstance(f, ast.Attribute) and fn in ("rename", "replace") and node.args:
                dst = cands(node.args[0])           # Path.rename(target)
            elif isinstance(f, ast.Name) and len(node.args) > 1:
                dst = cands(node.args[1])           # from shutil import copy
        if dst:
            targets.extend(dst)
    literals = []
    for node in ast.walk(tree):
        s = _str(node)
        if s is not None:
            literals.append(s)
        elif isinstance(node, ast.JoinedStr):
            literals.append("".join(_str(v) if _str(v) is not None else "X" for v in node.values))
    return targets, literals


def py_refused(text, args, cwd):
    """(repository-relative path, what it is, how) for each SHELL_REFUSED file a Python program writes."""
    out = []
    res = py_writes(text, args, cwd)
    if res is None:                                   # does not parse here: the regex reading, conservatively
        if PY_WRITES.search(text):
            for a in args + [m.group(1) or m.group(2) for m in STR_LIT.finditer(text)]:
                hit = shell_refused(a, cwd)
                if hit:
                    out.append(hit + ("a Python program that writes a file and names it",))
    else:
        targets, literals = res
        for t in targets:
            hit = shell_refused(t, cwd)
            if hit:
                out.append(hit + ("a Python program that writes it",))
        if any(UNKNOWN in t for t in targets):        # a write the parse could not follow
            for a in args + literals:
                hit = shell_refused(a, cwd)
                if hit or "SKILL.md" in a:
                    out.append((hit or (a, "a skill"))[:2] +
                               ("a Python program whose write target could not be read, naming it",))
    return out


def tracked(path):
    """True when git tracks this file in the repository. In a tree git cannot read, a file is treated as
    tracked unless it lies under the repository's tmp/, so only a scratch program is read as ad hoc."""
    rel = relpath(path)
    if rel is None:
        return False                                  # outside the repository: ad hoc by definition
    try:
        top = subprocess.run(["git", "-C", ROOT, "rev-parse", "--show-toplevel"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5,
                             universal_newlines=True)
        if top.returncode == 0 and os.path.realpath(top.stdout.strip()) == os.path.realpath(ROOT):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", "--", rel],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
            return r.returncode == 0
    except Exception:
        pass
    return not (rel == "tmp" or rel.startswith("tmp/"))


def adhoc_program(toks, cwd, mod):
    """(path, text, arguments, kind) when this command runs a program from a file git does not track:
    `python <file>`, `bash|sh|zsh <file>`, `source|. <file>`, or the file itself; kind is "python" or
    "shell". None otherwise, and for a file over 1 MB or one that cannot be read."""
    core = mod.strip_prefix(toks)
    if not core:
        return None
    w, rest = os.path.basename(core[0]), core[1:]
    if PYTHON.match(w):
        kind = "python"
    elif w in ("bash", "sh", "zsh") or core[0] in ("source", "."):
        kind = "shell"
    elif "/" in core[0] and core[0].endswith((".py", ".sh", ".bash")):
        kind, rest = ("python" if core[0].endswith(".py") else "shell"), [core[0]] + rest
    else:
        return None
    i = 0
    while i < len(rest):
        a = rest[i]
        if a in ("-c", "-", "-m") or a.startswith(("<", ">")):
            return None                               # inline programs are read elsewhere
        if a in ("-W", "-X", "-o", "-O"):
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        break
    if i >= len(rest):
        return None
    p = mod.resolve(rest[i], cwd)
    if not p or not os.path.isfile(p) or tracked(p):
        return None
    try:
        if os.path.getsize(p) > 1000000:
            return None
        with open(p, errors="ignore") as fh:
            text = fh.read()
    except OSError:
        return None
    args = []
    for a in rest[i + 1:]:
        if a.startswith(("<", ">")) or re.match(r"^\d?>", a):
            break
        args.append(a)
    return p, text, args, kind


def program_targets(path, text, args, cwd, mod):
    """The repository files an ad hoc Python program writes or, writing anything, names as a script: the
    same reading as python_targets and py_writes give an inline program. Never the program itself."""
    out = []
    if PY_WRITES.search(text):
        named = [a for a in args if not a.startswith("-")]
        named += [m.group(1) or m.group(2) for m in STR_LIT.finditer(text)]
        for n in named:
            p = mod.resolve(n, cwd)
            if p and mod.in_repo(p) and mod.is_script(p) and p not in out:
                out.append(p)
    res = py_writes(text, args, cwd)
    for t in (res[0] if res else []):
        p = mod.resolve(t, cwd) if UNKNOWN not in t else None
        if p and mod.in_repo(p) and p not in out:
            out.append(p)
    me = os.path.realpath(path)
    return [p for p in out if os.path.realpath(p) != me]


def shell_writes_refused(toks, bodies, cwd, mod):
    """(repository-relative path, what it is, how) for each file in SHELL_REFUSED that this one command
    writes: a Python program's write target, `cp`/`mv`/`install` onto it, `perl -i`, or a `git apply` or
    `patch` whose patch touches it. Redirections, `tee` and `sed -i` are read in bash_targets."""
    out = []
    prog = python_program(toks, bodies)
    if prog:
        out.extend(py_refused(prog[0], prog[1], cwd))
    if not toks:
        return out
    cmd, args = toks[0], toks[1:]
    stop = next((i for i, a in enumerate(args) if a.startswith(("<", ">")) or re.match(r"^\d?>", a)),
                len(args))
    files = [a for a in args[:stop] if not a.startswith("-")]
    if cmd in ("cp", "mv", "install", "ln"):
        tdir = None
        for i, a in enumerate(args[:stop]):
            if a in ("-t", "--target-directory") and i + 1 < stop:
                tdir = args[i + 1]
            elif a.startswith("--target-directory="):
                tdir = a.split("=", 1)[1]
        if tdir:
            dest, srcs = tdir, [f for f in files if f != tdir]
        elif len(files) >= 2:
            dest, srcs = files[-1], files[:-1]
        else:
            dest, srcs = None, []
        if dest:
            d = mod.resolve(dest, cwd)
            into = tdir or dest.endswith("/") or (d and os.path.isdir(d))
            for t in ([os.path.join(dest, os.path.basename(s.rstrip("/"))) for s in srcs] if into else [dest]):
                hit = shell_refused(t, cwd)
                if hit:
                    out.append(hit + ("`%s` onto it" % cmd,))
    elif cmd == "perl" and any(re.match(r"^-[A-Za-z]*i", a) for a in args):
        for a in files:
            hit = shell_refused(a, cwd)
            if hit:
                out.append(hit + ("`perl -i` on it",))
    elif (cmd == "git" and "apply" in args[:2]) or cmd == "patch":
        texts = list(bodies)
        for i, a in enumerate(args):
            if a.startswith("-") and a not in ("-i", "--input"):
                continue
            name = args[i + 1] if a in ("-i", "--input", "<") and i + 1 < len(args) else a
            p = mod.resolve(name, cwd)
            if p and os.path.isfile(p) and os.path.getsize(p) < 4000000:
                try:
                    with open(p, errors="ignore") as fh:
                        texts.append(fh.read())
                except OSError:
                    pass
        for t in texts:
            for m in re.finditer(r"^\+\+\+ (?:[ab]/)?(\S+)", t, re.M):
                hit = shell_refused(os.path.join(ROOT, m.group(1)), cwd)
                if hit:
                    out.append(hit + ("a patch that changes it",))
    return out


def expand(text, env):
    """`$NAME` and `${NAME}` replaced from `env`; a name it does not hold is left as it is."""
    return VAR.sub(lambda m: env.get(m.group(1) or m.group(2), m.group(0)), text)


def heredoc_bodies(cmd, mod):
    """The heredoc bodies of a command, in order (the same parse as the reminder's drop_heredocs)."""
    out, i = [], 0
    while True:
        m = mod.HEREDOC.search(cmd, i)
        eol = cmd.find("\n", m.end()) if m else -1
        if not m or eol < 0:
            return out
        end = re.compile(r"^[ \t]*" + re.escape(m.group(2)) + r"[ \t]*$", re.M).search(cmd, eol + 1)
        if not end:
            return out
        out.append(cmd[eol + 1:end.start()])
        i = end.end()


def assignment(seg, env, cwd, mod):
    """Update `env` from a segment that only assigns variables; True when the segment was one."""
    m = LS_ASSIGN.match(seg)
    if m:
        pat = expand(m.group(2).strip("\"'"), env)
        hits = [] if "$" in pat else sorted(glob.glob(pat if os.path.isabs(pat) else os.path.join(cwd, pat)))
        if len(hits) == 1:
            env[m.group(1)] = hits[0]
        else:
            env.pop(m.group(1), None)
        return True
    if "$(" in seg or "`" in seg:
        return False
    toks = mod.tokens(seg)
    if not toks or not all(re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t) for t in toks):
        return False
    for t in toks:
        k, _, v = t.partition("=")
        v = expand(v, env)
        if "$" in v:
            env.pop(k, None)
        else:
            env[k] = v
    return True


def python_targets(toks, bodies, cwd, mod):
    """Existing repository scripts named by a Python program (heredoc or -c) that writes a file."""
    core = mod.strip_prefix(toks)
    if not core or not PYTHON.match(os.path.basename(core[0])):
        return []
    rest = core[1:]
    if "-c" in rest:
        k = rest.index("-c")
        prog, args = (rest[k + 1] if k + 1 < len(rest) else ""), rest[k + 2:]
    elif bodies and "-" in rest:
        prog, args = bodies[0], rest[rest.index("-") + 1:]
    else:
        return []
    if not PY_WRITES.search(prog):
        return []
    named = []
    for a in args:
        if a.startswith(("<", ">")) or re.match(r"^\d?>", a):
            break                                   # the redirections that follow are not arguments
        if not a.startswith("-"):
            named.append(a)
    named += [m.group(1) or m.group(2) for m in STR_LIT.finditer(prog)]
    out = []
    for n in named:
        p = mod.resolve(n, cwd)
        if p and mod.in_repo(p) and mod.is_script(p) and p not in out:
            out.append(p)
    return out


#: The stand-in name for the log `tools/write_phase_log.py` writes: its stem is minted inside the program, so the
#: gate knows the folder (the case's memory/logs/) and not the file, which is all the skill rule needs.
PHASE_LOG = "<the phase log tools-write_phase_log.py writes>.md"


def phase_log_targets(toks, cwd, mod):
    """A run of tools/write_phase_log.py writes a phase log into <--site-dir>/memory/logs/: that folder's log."""
    k = next((i for i, t in enumerate(toks) if os.path.basename(t) == "write_phase_log.py"), None)
    if k is None:
        return []
    site, phase = None, None
    for i in range(k + 1, len(toks)):
        if toks[i] == "--site-dir" and i + 1 < len(toks):
            site = toks[i + 1]
        elif toks[i].startswith("--site-dir="):
            site = toks[i].split("=", 1)[1]
        elif toks[i] == "--phase" and i + 1 < len(toks):
            phase = toks[i + 1]
        elif toks[i].startswith("--phase="):
            phase = toks[i].split("=", 1)[1]
    p = mod.resolve(site, cwd) if site else None
    name = ("<the phase %s log tools-write_phase_log.py writes>.md" % phase
            if phase and re.match(r"^[0-7]$", phase) else PHASE_LOG)
    return [os.path.join(p, "memory", "logs", name)] if p else []


def bash_targets(cmd, cwd, refused=None, depth=0):
    """The files a Bash command writes in one of the plain forms (a redirection, `tee`, `sed -i`), with
    variables assigned earlier in the command expanded, the scripts a writing Python heredoc or `-c`
    program names, and the files whose path such a program's write calls resolve to. An ad hoc program
    the command runs from a file is read the same way (a shell file one level deep). When `refused` is a
    list, each write onto a SHELL_REFUSED path is appended to it as (path, what, how)."""
    mod = reader()
    if mod is None:
        return []
    found, env = [], {}
    bodies = heredoc_bodies(cmd, mod)
    for seg in mod.segments(cmd):
        if assignment(seg, env, cwd, mod):
            continue
        for part in re.split(r"(?<![|>])\|(?!\|)", seg):
            n_here = len(mod.HEREDOC.findall(part))
            mine, bodies = bodies[:n_here], bodies[n_here:]
            toks = [expand(t, env) for t in mod.tokens(part)]
            while toks and toks[0] in CONTROL:         # `do sed -i ...` inside a loop is still sed
                toks = toks[1:]
            for p in python_targets(toks, mine, cwd, mod) + phase_log_targets(toks, cwd, mod):
                if p not in found:
                    found.append(p)
            ad = adhoc_program(toks, cwd, mod) if depth < 2 else None
            if ad:
                apath, atext, aargs, kind = ad
                if kind == "python":
                    for p in program_targets(apath, atext, aargs, cwd, mod):
                        if p not in found:
                            found.append(p)
                    if refused is not None:
                        for h in py_refused(atext, aargs, cwd):
                            add_refused(refused, h[:2], h[2] + ", in the ad hoc program %s" % (relpath(apath) or apath))
                else:
                    for p in bash_targets(atext, cwd, refused, depth + 1):
                        if p not in found:
                            found.append(p)
            prog = python_program(toks, mine)
            if prog:
                res = py_writes(prog[0], prog[1], cwd)
                for t in (res[0] if res else []):
                    p = mod.resolve(t, cwd) if UNKNOWN not in t else None
                    if p and mod.in_repo(p) and p not in found:
                        found.append(p)
            while toks and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]):
                toks = toks[1:]
            if refused is not None:
                for h in shell_writes_refused(toks, mine, cwd, mod):
                    add_refused(refused, h[:2], h[2])
            if not toks:
                continue
            if toks[0] == "cd":
                if len(toks) > 1:
                    cwd = mod.resolve(toks[1], cwd) or cwd
                continue
            names, args = [], toks[1:]
            for i, t in enumerate(toks):
                if t in (">", ">>"):
                    names.extend(toks[i + 1:i + 2])
                elif re.match(r"^>>?[^&>]", t):
                    names.append(t.lstrip(">"))
            plain = [a for a in args if not a.startswith(("-", ">", "<", "&")) and a not in ("2", "1")]
            if toks[0] == "tee":
                stop = next((i for i, a in enumerate(args) if a.startswith((">", "<", "2>"))), len(args))
                names.extend(a for a in args[:stop] if not a.startswith("-"))
            elif toks[0] == "sed" and any(a == "--in-place" or re.match(r"^-[A-Za-z]*i", a) for a in args):
                names.extend(a for a in plain if os.path.isfile(mod.resolve(a, cwd) or ""))
                if refused is not None:                # a target with a loop variable is not a file yet
                    for a in plain:
                        add_refused(refused, shell_refused(a, cwd), "`sed -i` on it")
            for n in names:
                p = mod.resolve(n, cwd)
                if p and not p.startswith("/dev/") and p not in found:
                    found.append(p)
                if refused is not None:
                    add_refused(refused, shell_refused(n, cwd), "a redirection or `tee` onto it")
    return found


def add_refused(refused, hit, how):
    """Append (path, what, how) once per path."""
    if hit and not any(r[0] == hit[0] for r in refused):
        refused.append((hit[0], hit[1], how))


def problems_for(path, payload):
    rel = relpath(path)
    if rel is None:
        return []
    problems = []
    gaps = unread_script_lines(path, payload)
    if gaps:
        problems.append("READ IT FIRST: %s is a script and %s have not been read since this session's newest "
                        "compaction. Read them (the Read tool, or `sed -n A,Bp`), then make the edit. An edit "
                        "needs the whole file; a run needs only its effects." % (rel, gaps))

    skills, what = governing(rel)
    if skills:
        loaded = skills_since_compaction(payload.get("transcript_path"), payload.get("tool_use_id"))
        if loaded is not None and not (set(skills) & loaded):
            problems.append("LOAD THE SKILL FIRST: %s is %s, governed by %s, and %s loaded since this "
                            "session's newest compaction. Invoke it with the Skill tool, follow it, then "
                            "write." % (rel, what,
                                        " or ".join("`%s`" % s for s in skills),
                                        "none of them has been" if len(skills) > 1 else "it has not been"))
    return problems


def main():
    if os.environ.get("A2MC_WRITE_GATE", "").strip().lower() == "off":
        return
    payload = json.load(sys.stdin)
    tool = payload.get("tool_name")
    ti = payload.get("tool_input") or {}
    if tool == "Bash":
        cmd = ti.get("command") or ""
        if not isinstance(cmd, str) or not cmd:
            return
        m = BASH_OVERRIDE.search(cmd)
        if m and len((m.group(1) or m.group(2) or m.group(3) or "").strip()) >= 10:
            return
        problems, refused = [], []
        for path in bash_targets(cmd, payload.get("cwd") or ROOT, refused):
            problems.extend(problems_for(path, payload))
        for rel, what, how in refused:
            problems.insert(0, "WRITE IT WITH THE EDIT TOOL: %s is %s, and a shell command may not write one, "
                               "whatever skill is loaded (%s). Read the lines and use the Edit tool, or Write for "
                               "a new file, so the edit-time reminders fire and the edit is recorded. A tool run "
                               "by path whose job is to write it (`tools/write_phase_log.py` for a phase log, "
                               "`tools/self_eval_score.py --write` for a self-review score) is not held."
                            % (rel, what, how))
        if problems:
            deny("Write held: this command writes a file.\n" + "\n".join(problems) +
                 "\nIf the command was misread (it is read by pattern), put "
                 "A2MC_WRITE_GATE_OVERRIDE=\"<why>\" (at least 10 characters) on it.")
        return
    if tool not in ("Write", "Edit", "NotebookEdit"):
        return
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if not path:
        return
    problems = problems_for(path, payload)
    if problems:
        deny("Write held.\n" + "\n".join(problems))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
