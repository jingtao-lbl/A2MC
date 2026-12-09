#!/usr/bin/env python3
"""PreToolUse (Bash, Write, Edit, NotebookEdit, Agent) hook: before a repository script is RUN its side effects are shown, and before it is EDITED it is read in full.

visibility: public

WHY THIS EXISTS
---------------

On 2026-10-23 an audit of the repository's checkers sent agents to measure them, and they ran the test
suite in the repository -- 29 pytest sessions in six minutes -- with nobody having read the tests. Two
sessions collided on the shared scratch folder, and a test's git command reached the real repository and
switched its commit hooks off. The same day a setup script was run before it was read. The PI's rule
since: before a script is run or edited, read it end to end, search where it is used, and state its
purpose. A header is not enough, because a header can be wrong or thin and the side effect that mattered
sat in a helper. Memory: `feedback_read_a_script_end_to_end_before_running_or_editing`. Accounts:
`memory/dev_logs_adapterkit/reflection/20261023k_Reflection_The_Audit_Ran_The_Test_Suite_Without_Reading_It.md`
and `memory/dev_logs_adapterkit/20261023m_A_Script_Is_Read_In_Full_Before_It_Is_Run_Or_Edited.md`.

Since 2026-11-14 (PI) the two actions are held to different things. What both incidents had in common
was a SIDE EFFECT nobody knew about, and a full read before every run cost hundreds of lines per script,
again after each compaction, so the reminder was read past. Before a RUN the hook now prints the
script's effects itself, read from the code by `tools/script_effects.py`: the lines that write, delete,
execute, submit or change a repository, one call deep. A script with none is read-only and draws
nothing. Before an EDIT the full read and the search stay. Account:
`memory/dev_logs_adapterkit/20261114c_Before_A_Run_The_Hook_Shows_A_Scripts_Effects.md`.

WHAT IT DOES
------------

* Bash: finds each repository script the command RUNS: through an interpreter (`python...`, a path
  ending in /python, `$PY`, `bash`, `sh`), by `source` or `.`, as the command word itself (`./x.sh`,
  `tools/x.py`), as `python -m pkg.mod`, or through pytest (each test file named, every test file of a
  directory named, `tests/` when none is, plus `pytest.ini` and the `conftest.py` files).
* Write, Edit, NotebookEdit: an EXISTING repository script about to be changed.
* Agent: a prompt that asks for scripts or tests to be run, which cannot be checked from here.

A script is a file inside this repository (case folders included) ending in .py, .sh or .bash, or
starting with `#!`.

READ means: since the session's newest compaction, which drops file text from context, the transcript
holds reads covering every line. A read is the Read tool (the whole file, or an offset and limit; at most
2000 lines per call without a limit), a Bash `cat`, `sed -n A,Bp`, `head` or `tail` of the file whose
output is not piped onward, or the file written whole by this session (Write, or `cat > file <<`). Each
must have succeeded. It also looks for a search of the script's name since the compaction (`grep`,
`git grep`, `rg`, or the Grep tool).

It is a REMINDER, never a block. For an edit it names each script's unread line ranges and the search
still to do. For a run it prints each script's effect lines, once per script content per compaction
(state under tmp/.harness_governs/), and nothing for a read-only script. If `tools/script_effects.py`
cannot be imported, a run is held to the full read as an edit is.

DEGRADES
--------

With no transcript it cannot tell what was read, so it reminds once per session per script (state under
the repository's tmp/.harness_governs/). A run of more than 20 scripts at once (a whole test suite) is
not checked line by line; it gets one reminder naming the count. Every failure is silent and exits 0.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import os
import re
import shlex
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MEMORY = "feedback_read_a_script_end_to_end_before_running_or_editing"
SCRIPT_EXT = (".py", ".sh", ".bash")
READ_DEFAULT_LIMIT = 2000
MAX_CHECKED = 20

INTERPRETER = re.compile(r"^(?:.*/)?(?:python[0-9.]*|bash|sh|zsh)$|^\$\{?\w*PY\w*\}?$")
WRAPPERS = {"timeout", "nohup", "env", "time", "exec", "command", "sudo", "nice", "stdbuf"}
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
#: A whole-file write from a heredoc: `cat > f <<` or `tee f <<`. Not `>>` and not `tee -a`, which append.
HEREDOC_WRITE = re.compile(r"(?:^|[;&|\n(])\s*(?:cat\s+>(?!>)|tee\s+(?!-a))\s*([^\s<;&|>]+)\s*<<")
#: A search COMMAND, matched at the start of one pipeline stage: the script's name must be in that
#: stage, not merely somewhere in the same command line (`python x.py; grep -n y z` searched for y).
SEARCH_STAGE = re.compile(r"^\s*(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*(?:git\s+(?:-C\s+\S+\s+)?grep|grep|egrep|rg)\b")
PYTEST_VALUE_OPTS = {"-k", "-m", "-p", "-o", "-c", "-W", "--basetemp", "--rootdir", "--deselect",
                     "--ignore", "--junitxml", "--confcutdir", "--maxfail", "-n"}
AGENT_RUN = re.compile(r"\b(?:pytest|py\.test|test suite)\b|\bpython[0-9.]*\s+\S+\.py\b|\bbash\s+\S+\.sh\b"
                       r"|\b(?:run|runs|running)\s+(?:it|them|the\s+\w+|each|every|its|a|any)\b",
                       re.I)

try:                                        # the effects reader lives beside this hook's repository,
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "tools"))     # not under CLAUDE_PROJECT_DIR, which a test repoints
    import script_effects as EFFECTS
except Exception:
    EFFECTS = None

NOT_HERE = ("  (The note cited above is the maintainer's internal development note and does not ship "
            "with A2MC; the rule is the part that matters.)")


def realroot():
    return os.path.realpath(ROOT)


def in_repo(path):
    r = realroot()
    p = os.path.realpath(path)
    return p == r or p.startswith(r + os.sep)


def is_script(path):
    if not os.path.isfile(path):
        return False
    if path.endswith(SCRIPT_EXT):
        return True
    try:
        with open(path, "rb") as fh:
            return fh.read(2) == b"#!"
    except OSError:
        return False


def resolve(token, cwd):
    """A command token as a normalized path, or None when it cannot be resolved statically."""
    tok = os.path.expanduser(token.strip("\"'"))
    tok = tok.replace("${CLAUDE_PROJECT_DIR}", ROOT).replace("$CLAUDE_PROJECT_DIR", ROOT)
    if not tok or "$" in tok or "*" in tok or "?" in tok:
        return None
    return os.path.normpath(tok if os.path.isabs(tok) else os.path.join(cwd, tok))


def drop_heredocs(cmd):
    """Heredoc bodies are input to a command, not shell commands; remove them."""
    out, i = [], 0
    while True:
        m = HEREDOC.search(cmd, i)
        eol = cmd.find("\n", m.end()) if m else -1
        if not m or eol < 0:
            out.append(cmd[i:])
            return "".join(out)
        out.append(cmd[i:eol + 1])
        end = re.compile(r"^[ \t]*" + re.escape(m.group(2)) + r"[ \t]*$", re.M).search(cmd, eol + 1)
        if not end:
            return "".join(out)
        i = end.end()


def segments(cmd):
    """(segment text) for each simple command list item, heredoc bodies removed."""
    return [s for s in re.split(r"\|\||&&|[;\n]|(?<![>&])&(?!>)", drop_heredocs(cmd)) if s.strip()]


def tokens(text):
    try:
        return shlex.split(text, comments=True)
    except ValueError:
        return text.split()


def strip_prefix(toks):
    """Drop leading environment assignments and wrappers such as `timeout 600` or `env X=1`."""
    i = 0
    while i < len(toks):
        t = toks[i]
        if ASSIGN.match(t):
            i += 1
        elif t in WRAPPERS:
            i += 1
            if t == "timeout":
                while i < len(toks) and toks[i].startswith("-"):
                    i += 1
                i += 1
            while i < len(toks) and toks[i].startswith("-") and t in ("env", "nice", "stdbuf", "sudo"):
                i += 1
        else:
            break
    return toks[i:]


def module_path(mod, cwd):
    base = os.path.join(cwd, *mod.split("."))
    for cand in (base + ".py", os.path.join(base, "__main__.py")):
        if os.path.isfile(cand):
            return cand
    return None


def pytest_targets(args, cwd):
    paths, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a in PYTEST_VALUE_OPTS:
            skip = True
            continue
        if a.startswith("-"):
            continue
        p = resolve(a.split("::", 1)[0], cwd)
        if p:
            paths.append(p)
    if not paths:
        paths = [os.path.join(ROOT, "tests")]
    files = []
    for p in paths:
        if os.path.isdir(p) and in_repo(p):
            for d, _subdirs, names in os.walk(p):
                files += [os.path.join(d, n) for n in sorted(names)
                          if n.endswith(".py") and (n.startswith("test_") or n.endswith("_test.py"))]
                if os.path.isfile(os.path.join(d, "conftest.py")):
                    files.append(os.path.join(d, "conftest.py"))
        elif os.path.isfile(p):
            files.append(p)
            conf = os.path.join(os.path.dirname(p), "conftest.py")
            if os.path.isfile(conf):
                files.append(conf)
    for extra in (os.path.join(ROOT, "pytest.ini"), os.path.join(ROOT, "conftest.py")):
        if os.path.isfile(extra):
            files.append(extra)
    return files


def run_targets(cmd, cwd):
    """The files a Bash command runs, in order, before any filtering to repository scripts."""
    found = []
    for seg in segments(cmd):
        for stage in seg.split("|"):
            toks = strip_prefix(tokens(stage))
            if not toks:
                continue
            w = toks[0]
            if w == "cd" and len(toks) > 1:
                d = resolve(toks[1], cwd)
                if d and os.path.isdir(d):
                    cwd = d
                continue
            if w in ("pytest", "py.test"):
                found += pytest_targets(toks[1:], cwd)
                continue
            if w in ("source", "."):
                if len(toks) > 1:
                    p = resolve(toks[1], cwd)
                    found += [p] if p else []
                continue
            if INTERPRETER.match(w):
                rest = toks[1:]
                i = 0
                while i < len(rest):
                    a = rest[i]
                    if a in ("-c", "-"):
                        rest = []
                        break
                    if a == "-m" and i + 1 < len(rest):
                        if rest[i + 1] == "pytest":
                            found += pytest_targets(rest[i + 2:], cwd)
                        else:
                            mp = module_path(rest[i + 1], cwd)
                            found += [mp] if mp else []
                        rest = []
                        break
                    if a in ("-W", "-X", "-o") and i + 1 < len(rest):
                        i += 2
                        continue
                    if a.startswith("-"):
                        i += 1
                        continue
                    p = resolve(a, cwd)
                    found += [p] if p else []
                    break
                continue
            if "/" in w or w.endswith(SCRIPT_EXT):
                p = resolve(w, cwd)
                found += [p] if p else []
    return found


def line_count(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return 0
    return data.count(b"\n") + (0 if not data or data.endswith(b"\n") else 1)


REDIRECT_OUT = re.compile(r"^(?:\d|&)?>>?(?:&\d)?$")


def read_args(args):
    """A command's arguments without its OUTPUT redirections: `cat >> f` writes f, it does not read it.
    An input redirection (`cat < f`) does read f, so its target is kept."""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if REDIRECT_OUT.match(a) or a.startswith("<<"):
            skip = not a.endswith("&1") and not a.endswith("&2")
            continue
        if re.match(r"^(?:\d|&)?>", a):
            continue                                # an attached form, `>file` or `2>/dev/null`
        if a == "<":
            continue                                # the next token is the file being read
        out.append(a.lstrip("<") if a.startswith("<") else a)
    return out


def bash_reads(cmd, cwd, targets):
    """{target: [(start, end or None)]} for the reads a Bash command makes of target files."""
    out = {}
    for m in HEREDOC_WRITE.finditer(cmd):
        p = resolve(m.group(1), cwd)
        if p and os.path.realpath(p) in targets:
            out.setdefault(os.path.realpath(p), []).append((1, None))
    for seg in segments(cmd):
        toks = strip_prefix(tokens(seg))
        if not toks:
            continue
        if toks[0] == "cd" and len(toks) > 1:
            d = resolve(toks[1], cwd)
            if d and os.path.isdir(d):
                cwd = d
            continue
        if "|" in seg:
            continue                                # output piped onward was not seen in full
        if any(re.match(r"^(?:1|&)?>", a) for a in toks[1:]):
            continue                                # output redirected to a file was not seen at all
        verb, args = toks[0], read_args(toks[1:])
        files = [os.path.realpath(p) for p in (resolve(a, cwd) for a in args if not a.startswith("-"))
                 if p and os.path.realpath(p) in targets]
        if not files:
            continue
        rng = None
        if verb == "cat":
            rng = (1, None)
        elif verb == "sed" and "-n" in args:
            for a in args:
                m = re.match(r"^(\d+)(?:,(\d+|\$))?p$", a)
                if m:
                    a1 = int(m.group(1))
                    rng = (a1, None if m.group(2) == "$" else int(m.group(2) or a1))
        elif verb == "head":
            n = 10
            for i, a in enumerate(args):
                if a == "-n" and i + 1 < len(args) and args[i + 1].isdigit():
                    n = int(args[i + 1])
                elif re.match(r"^-n?\d+$", a):
                    n = int(a.lstrip("-n"))
            rng = (1, n)
        elif verb == "tail":
            for i, a in enumerate(args):
                v = args[i + 1] if a == "-n" and i + 1 < len(args) else (a[2:] if a.startswith("-n") else None)
                if v and v.startswith("+") and v[1:].isdigit():
                    rng = (int(v[1:]), None)
        if rng:
            for f in files:
                out.setdefault(f, []).append(rng)
    return out


def evidence(transcript, targets, own_id, cwd):
    """({target: [(start, end or None)]} read, {target searched}) since the newest compaction."""
    stems = {t: os.path.splitext(os.path.basename(t))[0] for t in targets}
    # Lines are kept by the name WITHOUT its extension: a search is usually written that way
    # (`git grep -n read_probe`), and every line naming the file contains it too.
    names = sorted(set(stems.values()), key=len, reverse=True)
    hit = re.compile("|".join(re.escape(n) for n in names)) if names else None
    reads, searched, pending, growing = {}, set(), {}, {}
    with open(transcript, errors="ignore") as fh:
        for line in fh:
            if '"compact_boundary"' in line:
                try:
                    if json.loads(line).get("subtype") == "compact_boundary":
                        reads, searched, pending, growing = {}, set(), {}, {}
                except ValueError:
                    pass
                continue
            if not (hit and hit.search(line)) and not any(k in line for k in pending) \
                    and not any(k in line for k in growing):
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            content = (rec.get("message") or {}).get("content")
            if not isinstance(content, list):
                continue
            for b in content:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                    got = pending.pop(b["tool_use_id"])
                    if not b.get("is_error"):
                        for t, rs in got.items():
                            reads.setdefault(t, []).extend(rs)
                    continue
                if b.get("type") == "tool_result" and b.get("tool_use_id") in growing:
                    p, delta = growing.pop(b["tool_use_id"])
                    if not b.get("is_error"):
                        grow(reads, p, delta)
                    continue
                if b.get("type") != "tool_use" or b.get("id") == own_id:
                    continue
                name, inp = b.get("name"), b.get("input") or {}
                got = {}
                if name == "Edit" and b.get("id"):
                    # The lines this session's own edit ADDS are known to it: without this, each
                    # further edit of a growing file is held until the lines just written are read.
                    p = os.path.realpath(inp.get("file_path") or "")
                    delta = str(inp.get("new_string") or "").count("\n") - str(inp.get("old_string") or "").count("\n")
                    if p in targets and delta > 0:
                        growing[b["id"]] = (p, delta)
                if name in ("Read", "Write"):
                    p = os.path.realpath(inp.get("file_path") or "")
                    if p in targets:
                        if name == "Write":
                            got[p] = [(1, None)]
                        else:
                            start = max(int(inp.get("offset") or 1), 1)
                            limit = inp.get("limit")
                            limit = int(limit) if limit else READ_DEFAULT_LIMIT
                            got[p] = [(start, start + limit - 1)]
                elif name == "Bash":
                    c = inp.get("command") or ""
                    got = bash_reads(c, cwd, targets)
                    for stage in re.split(r"\|\||&&|[;\n|]", drop_heredocs(c)):
                        if SEARCH_STAGE.match(stage):
                            # The name must be in the PATTERN: a token naming the file itself is the
                            # file being searched (`grep -n x tools/a.py`), not a search for its uses.
                            for tok in tokens(stage)[1:]:
                                p = resolve(tok, cwd)
                                searched |= {t for t in targets if stems[t] in tok
                                             and not (p and os.path.realpath(p) == t)}
                elif name == "Grep":
                    pat = str(inp.get("pattern") or "")
                    searched |= {t for t in targets if stems[t] in pat}
                if got and b.get("id"):
                    pending[b["id"]] = got
    # A call whose result is not in the transcript yet was made in this same batch of tool calls, and
    # has already run: the transcript records a batch's results only after the whole batch. Counted.
    for got in pending.values():
        for t, rs in got.items():
            reads.setdefault(t, []).extend(rs)
    for p, delta in growing.values():
        grow(reads, p, delta)
    return reads, searched


def grow(reads, path, delta):
    """A successful Edit by this session added `delta` lines to `path`: the read range reaching furthest
    is extended by them, so text the session itself wrote does not count as unread. A file with no
    read at all gains nothing, and an edit that removes lines changes nothing."""
    rs = reads.get(path)
    if not rs or delta <= 0 or any(b is None for _a, b in rs):
        return
    i = max(range(len(rs)), key=lambda k: rs[k][1])
    rs[i] = (rs[i][0], rs[i][1] + delta)


def unread(ranges, n):
    """The line ranges of 1..n no read covers."""
    covered = sorted((a, n if b is None else min(b, n)) for a, b in ranges)
    gaps, nxt = [], 1
    for a, b in covered:
        if a > nxt:
            gaps.append((nxt, a - 1))
        nxt = max(nxt, b + 1)
    if nxt <= n:
        gaps.append((nxt, n))
    return gaps


def once(session, key):
    """True the first time `key` is seen in this session. Fails open: a repeat beats silence."""
    try:
        d = os.path.join(ROOT, "tmp", ".harness_governs")
        if not os.path.isdir(d):
            os.makedirs(d)
        f = os.path.join(d, (session or "nosession").replace("/", "_")[:64] + ".readscript")
        seen = set()
        if os.path.isfile(f):
            with open(f) as fh:
                seen = set(l.strip() for l in fh)
        if key in seen:
            return False
        with open(f, "a") as fh:
            fh.write(key + "\n")
    except Exception:
        return True
    return True


def rule_lines(run=False):
    if run:
        out = ["  Know these before the run: what it writes and where, what it deletes, what it executes. "
               "They are read from the code, one call deep; an effect built at run time or further away is "
               "not shown. Reading the WHOLE file is owed before EDITING a script, not before running it.",
               "  REMEMBER %s." % MEMORY]
    else:
        out = ["  Before EDITING a script: read it END TO END (what it runs, writes and deletes, "
               "including its helpers), search where it is used (git grep -n <name>), and state its purpose "
               "in one line. A header is not enough.",
               "  REMEMBER %s." % MEMORY]
    if not os.path.isfile(os.path.join(ROOT, ".claude_memory", MEMORY + ".md")):
        out.append(NOT_HERE)
    return out


def compactions(transcript):
    """How many compactions the session has had: a digest shown before the newest one is shown again."""
    n = 0
    try:
        with open(transcript, errors="ignore") as fh:
            for line in fh:
                if '"compact_boundary"' in line:
                    try:
                        n += json.loads(line).get("subtype") == "compact_boundary"
                    except ValueError:
                        pass
    except OSError:
        pass
    return n


def content_key(path):
    import hashlib
    try:
        with open(path, "rb") as fh:
            return hashlib.md5(fh.read()).hexdigest()[:10]
    except OSError:
        return "unread"


def effects_message(targets, payload):
    """The effect digest of the scripts a command runs, or None when there is nothing new to show."""
    found = []
    for t in targets:
        e = EFFECTS.effects(t, ROOT)
        if not EFFECTS.is_read_only(e):
            found.append((t, e))
    if not found:
        return None
    transcript = payload.get("transcript_path")
    epoch = compactions(transcript) if transcript and os.path.isfile(transcript) else 0
    fresh = [(t, e) for t, e in found
             if once(payload.get("session_id"), "effects %s %s %d" % (rel(t), content_key(t), epoch))]
    if not fresh:
        return None
    rows = []
    for _t, e in fresh:
        rows += EFFECTS.render(e)
    return "\n".join(["EFFECTS -- what this run will write, delete or execute, read from the code "
                      "(tools/script_effects.py):"] + rows + rule_lines(run=True))


def rel(path):
    r = realroot()
    p = os.path.realpath(path)
    return p[len(r) + 1:] if p.startswith(r + os.sep) else path


def fmt(gaps):
    return ", ".join("%d-%d" % g if g[0] != g[1] else "%d" % g[0] for g in gaps)


def message(payload):
    tool = payload.get("tool_name")
    ti = payload.get("tool_input") or {}
    cwd = payload.get("cwd") or ROOT
    if tool == "Agent":
        text = " ".join(str(ti.get(k) or "") for k in ("prompt", "description"))
        if not AGENT_RUN.search(text):
            return None
        return "\n".join(["AGENT RUN -- this prompt may have the agent run scripts or tests. Delegating a run "
                          "is running it: read in full anything it is told to run, and say in the prompt what "
                          "it must NOT run (never the whole test suite, whose scratch folder every session "
                          "shares)."] + rule_lines())
    if tool in ("Write", "Edit", "NotebookEdit"):
        p = ti.get("file_path") or ti.get("notebook_path") or ""
        cands, verb = [p] if p and os.path.isfile(p) else [], "edits"
    elif tool == "Bash":
        cands, verb = run_targets(ti.get("command") or "", cwd), "runs"
    else:
        return None
    targets = []
    for c in cands:
        if c and in_repo(c) and is_script(c) and os.path.realpath(c) not in targets:
            targets.append(os.path.realpath(c))
    if not targets:
        return None
    if len(targets) > MAX_CHECKED:
        return "\n".join(["MANY AT ONCE -- this command %s %d repository scripts at once (%s, ...). Run the "
                          "ones that read what you changed, alone, with their own --basetemp; a whole "
                          "test suite is never the way to check one thing." % (verb, len(targets),
                                                                              ", ".join(rel(t) for t in targets[:3]))]
                         + rule_lines(run=True))
    if verb == "runs" and EFFECTS is not None:
        return effects_message(targets, payload)
    transcript = payload.get("transcript_path")
    if not transcript or not os.path.isfile(transcript):
        fresh = [t for t in targets if once(payload.get("session_id"), t)]
        if not fresh:
            return None
        return "\n".join(["READ IT FIRST -- this %s %s; whether it was read cannot be checked here (no "
                          "session transcript)." % (verb, ", ".join(rel(t) for t in fresh))] + rule_lines())
    reads, searched = evidence(transcript, set(targets), payload.get("tool_use_id"), cwd)
    rows = []
    for t in targets:
        n = line_count(t)
        gaps = unread(reads.get(t, []), n)
        parts = []
        if gaps:
            parts.append("lines %s of %d not read" % (fmt(gaps), n))
        if t not in searched:
            parts.append("its uses not searched")
        if parts:
            rows.append("  %s: %s" % (rel(t), "; ".join(parts)))
    if not rows:
        return None
    return "\n".join(["READ IT FIRST -- since this session's last compaction, the script(s) this %s have "
                      "not been read in full and searched:" % verb] + rows + rule_lines())


def main():
    try:
        payload = json.load(sys.stdin)
        msg = message(payload)
        if msg:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                     "additionalContext": msg}}))
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
