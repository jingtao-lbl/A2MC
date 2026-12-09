#!/usr/bin/env python3
"""Keep a case's board of open items, CASE_STATE.json, and render the case TODO.md from it.

visibility: public
Author: Jing Tao with Claude on Perlmutter

Run (the case is a name under use_cases/, a path, or $A2MC_USE_CASE_DIR when --case is omitted):

    python3 tools/case_state.py init  --case <Model>_<Case> --model <model key>
    python3 tools/case_state.py       --case <Model>_<Case>            # what is next (default)
    python3 tools/case_state.py check --case <Model>_<Case>            # 0 clean, 1 warnings, 2 errors
    python3 tools/case_state.py add   --case X --subject "..." --owner PI [--scope model] [--blocked-by T1,G1]
    python3 tools/case_state.py set   --case X T3 completed --evidence file:<path>[:<line>] | commit:<hash>
    python3 tools/case_state.py set   --case X T4 completed --confirmed-by PI --where file:<log>:<line> --quote "..."
    python3 tools/case_state.py gate  --case X G1 passed_by_review --confirmed-by PI --where ... --quote "..."
    python3 tools/case_state.py decide --case X open --subject "..." --owner PI
    python3 tools/case_state.py decide --case X close D1 --outcome "..." --confirmed-by PI --where ... --quote "..."
    python3 tools/case_state.py revise --case X D3 --detail "..." [--subject "..."] [--refs a,b] --note "why"
    python3 tools/case_state.py excerpt --case X --item G1 --quote "..." --transcript <session file> [--append-to <log>]
    python3 tools/case_state.py note | person | plan | stage | rounds | fact | chores | ran | todo [--check]

THE BOARD IS THE SOURCE; TODO.md IS A VIEW. Every write goes through this tool, which stamps
`updated` and `updated_by` and rewrites TODO.md in the same call. The view is rendered from the
board ALONE: the round's open threads and the root TODO.md change on their own schedule, so they are
listed live by `next`, never written into the committed view, and a stale view can only come from a
hand edit, which `check` reports as an error.

THE CONTRACT IS THE PROJECT BOARD'S (`create-project-agent` Steps 6 and 10): the five task
statuses, the task record, ids namespaced by collection (T tasks, G gates, D decisions, C chores),
`blockedBy`, chores that never close, a date-free view, standard library only and Python 3.6
compatible, since the session-start hook runs under the system python3.

WHAT THE AGENT CANNOT CLOSE ON ITS OWN. An item owned by a person (the PI, the model's developers),
a setup gate passed by review or by delegation, and a decision a person owns are closed only with a
CONFIRMATION: who, when, their words, and a pointer the tool resolves (`file:<path>:<line>`, whose
line must contain the words, or `commit:<hash>`). A confirmation given in chat is recorded first as
an excerpt in the case's calibration log (`excerpt` writes it, naming the account and the session
transcript it came from), and the board points at that line, so the commit check can verify it in
any clone. The pointer proves the words are where it says, not who typed them: the strongest
evidence is `excerpt`'s own check that the words sit in a message the person typed. An agent's task
closes with EVIDENCE, a pointer of the same kind. `--force` closes without either and writes
CLOSED WITHOUT EVIDENCE or CLOSED WITHOUT CONFIRMATION into the item's notes: possible, never silent.

WRITES ARE GUARDED. A command re-reads the board just before writing and refuses when another
writer changed it since it was read, then replaces the file atomically, so two sessions working on
one case cannot silently overwrite each other.

Design and decisions: memory/dev_logs_adapterkit/20261120h_Revised_Plan_For_The_Case_Board_After_Auditing_The_First.md
"""
import argparse
import getpass
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BOARD_NAME = "CASE_STATE.json"
VIEW_NAME = "TODO.md"
SCHEMA = 1

# The five task statuses are a CONTRACT shared with the project board (create-project-agent Step 6,
# bound by tests/test_wrap_scaffold_board_contract.py). `done` and `open` are NOT statuses.
STATUSES = ("pending", "in_progress", "completed", "blocked", "abandoned")
UNFINISHED = ("pending", "in_progress", "blocked")
CLOSED = ("completed", "abandoned")
GATE_STATUSES = ("pending", "passed_by_review", "passed_by_delegation", "reopened")
GATE_PASSED = ("passed_by_review", "passed_by_delegation")
STAGES = ("setup", "calibration", "round_close", "converged", "paused")
SCOPES = ("case", "model")
ROUND_STATUSES = ("active", "closed", "converged")
KEYS = ("schema", "case", "model", "updated", "updated_by", "note", "stage", "plan", "gates",
        "rounds", "people", "key_facts", "decisions_open", "decisions_closed", "tasks", "chores")
COLLECTIONS = (("tasks", "T"), ("gates", "G"), ("decisions_open", "D"), ("decisions_closed", "D"),
               ("chores", "C"))
AGENT = "agent"
RELAY = "PI"        # the person who may confirm on behalf of another person, whose answers reach the case through them
FORCED_EVIDENCE = "CLOSED WITHOUT EVIDENCE"
FORCED_CONFIRMATION = "CLOSED WITHOUT CONFIRMATION"
STALE_DAYS = 14
QUOTE_SCAN = 15     # lines above a quoted excerpt searched for its record's heading

# A next action addressed to a person rather than to the agent. One list, imported by the
# session-start hook and the round-state checker, so the prefixes live in one place.
PERSON_PREFIX = re.compile(r"^\s*(?:PI\s*:|For the PI\b|Ask\s*:)")
TRANSCRIPT_REF = re.compile(r"^transcript:([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)#([A-Za-z0-9._-]+)$")
RECORD_HEAD = re.compile(r"^#{2,4}\s+Confirmation\b")
RECORD_ITEM = re.compile(r"^\s*-\s*\*\*Board item:\*\*\s*(.+?)\s*$")
SYSTEM_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
LOCAL_OUTPUT = re.compile(r"^\s*<local-command-(?:stdout|stderr)>")   # a command's output, echoed by the harness


# ---------------------------------------------------------------------------------------- basics
def today():
    """UTC, the clock a commit date is compared with."""
    return datetime.utcnow().strftime("%Y-%m-%d")


def addressed_to_a_person(text, people=()):
    """True when a next action is addressed to a person rather than to the agent: it opens with
    "PI:", "For the PI" or "Ask:", or with "<id>:" for a person on the board other than the agent."""
    text = text or ""
    if PERSON_PREFIX.match(text):
        return True
    t = text.lstrip()
    return any(p and p != AGENT and t.startswith(p + ":") for p in people)


def _norm(s):
    return " ".join((s or "").split())


def _split(csv):
    return [x.strip() for x in (csv or "").split(",") if x.strip()]


def _git(repo, *args):
    try:
        r = subprocess.run(["git", "-C", str(repo)] + list(args), stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, universal_newlines=True)
    except OSError:
        return 1, ""
    return r.returncode, r.stdout.strip()


def case_dir_of(case, repo):
    """A bare name is a folder under use_cases/; anything with a slash is a path."""
    if not case:
        case = os.environ.get("A2MC_USE_CASE_DIR", "")
        if not case:
            raise SystemExit("name the case: --case <Model>_<Case>, or source its site config, "
                             "which sets A2MC_USE_CASE_DIR")
    p = Path(case)
    if not p.is_absolute():
        p = repo / ("use_cases/" + case if len(p.parts) == 1 else case)
    return p.resolve()


def _rel(path, repo):
    try:
        return str(Path(path).resolve().relative_to(repo.resolve()))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------------------------------- pointers
def parse_pointer(ref):
    """(kind, target, line): kind is file, commit or transcript; a bare path is a file."""
    ref = (ref or "").strip()
    if ref.startswith("commit:"):
        return "commit", ref[len("commit:"):], None
    if ref.startswith("transcript:"):
        return "transcript", ref, None
    body = ref[len("file:"):] if ref.startswith("file:") else ref
    m = re.match(r"^(.*?):(\d+)$", body)
    if m:
        return "file", m.group(1), int(m.group(2))
    return "file", body, None


def resolve(ref, repo, quote=None):
    """None when the pointer resolves (and, for a file, holds the quoted words); else the reason."""
    kind, target, line = parse_pointer(ref)
    if not target:
        return "the pointer is empty"
    if kind == "commit":
        if not re.match(r"^[0-9a-f]{7,40}$", target):
            return "commit %r is not a hash" % target
        rc, _ = _git(repo, "cat-file", "-e", target + "^{commit}")
        return None if rc == 0 else "commit %s does not resolve in this repository" % target
    if kind == "transcript":
        return ("a transcript lies outside the repository, where the commit check cannot read it: "
                "record the excerpt in the case's calibration log with `excerpt` and point at that "
                "line with file:<log>:<line>")
    if Path(target).is_absolute():
        return "file %s: give the path relative to the repository root" % target
    p = repo / target
    if not p.is_file():
        return "file %s does not exist" % target
    text = p.read_text(encoding="utf-8", errors="replace")
    if line is None:
        if quote and _norm(quote) not in _norm(text):
            return "%s does not contain the quoted words" % target
        return None
    lines = text.splitlines()
    if not 1 <= line <= len(lines):
        return "%s has no line %d" % (target, line)
    if quote and _norm(quote) not in _norm(lines[line - 1]):
        return "line %d of %s does not contain the quoted words" % (line, target)
    return None


def record_problem(ref, repo, item_id):
    """When the pointed line is the quote of a confirmation record (an excerpt under a
    `### Confirmation` heading), the record must name this board item. None when fine."""
    kind, target, line = parse_pointer(ref)
    if kind != "file" or line is None:
        return None
    lines = (repo / target).read_text(encoding="utf-8", errors="replace").splitlines()
    named, head = [], False
    for i in range(line - 2, max(-1, line - 2 - QUOTE_SCAN), -1):
        m = RECORD_ITEM.match(lines[i])
        if m:
            named += _split(m.group(1))
        if RECORD_HEAD.match(lines[i]):
            head = True
            break
    if head and item_id not in named:
        return "the confirmation record at %s names %s, not %s" % (ref, ", ".join(named) or "no item", item_id)
    return None


def confirmation_problem(conf, owner, item_id, repo):
    """Why a confirmation record does not stand, or None."""
    if not isinstance(conf, dict):
        return "has no confirmation record"
    for k in ("by", "on", "quote", "where"):
        if not conf.get(k):
            return "has a confirmation without %r" % k
    if conf["by"] == AGENT:
        return "is confirmed by the agent, which cannot confirm a person's item"
    if owner and owner != AGENT and conf["by"] not in (owner, RELAY):
        return "is confirmed by %s, not by its owner %s or by %s relaying" % (conf["by"], owner, RELAY)
    kind = parse_pointer(conf["where"])[0]
    why = resolve(conf["where"], repo, conf["quote"] if kind == "file" else None)
    if why:
        return "has a confirmation that does not resolve: " + why
    return record_problem(conf["where"], repo, item_id)


# ---------------------------------------------------------------------------------------- the board
def board_path(cdir):
    return cdir / BOARD_NAME


def load(cdir):
    path = board_path(cdir)
    try:
        raw = path.read_bytes()
    except (FileNotFoundError, IsADirectoryError):
        raise SystemExit("no %s in %s; create it: python3 tools/case_state.py init --case %s --model <model>"
                         % (BOARD_NAME, cdir, cdir.name))
    try:
        return json.loads(raw.decode("utf-8")), raw
    except ValueError as e:
        raise SystemExit("%s is not valid JSON: %s" % (path, e))


def _atomic_write(path, text):
    tmp = path.with_name(".%s.tmp.%d" % (path.name, os.getpid()))
    tmp.write_text(text, encoding="utf-8")
    os.replace(str(tmp), str(path))


def save(cdir, d, raw_before, who, repo):
    """Refuse if the board changed since it was read; then write the board and its view."""
    path = board_path(cdir)
    now = path.read_bytes() if path.exists() else None
    if now != raw_before:
        raise SystemExit("REFUSED: %s changed since this command read it (another session, or a hand "
                         "edit). Nothing was written; run the command again." % _rel(path, repo))
    d["updated"] = today()
    d["updated_by"] = who
    _atomic_write(path, json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    _atomic_write(cdir / VIEW_NAME, render(d, cdir, repo))


def index(d):
    """{id: (collection, record)} over every collection."""
    out = {}
    for coll, _p in COLLECTIONS:
        for x in d.get(coll, []) or []:
            out.setdefault(x.get("id"), (coll, x))
    return out


def next_id(d, prefix):
    n = 0
    for coll, p in COLLECTIONS:
        if p != prefix:
            continue
        for x in d.get(coll, []) or []:
            m = re.match(r"^%s(\d+)$" % prefix, str(x.get("id", "")))
            if m:
                n = max(n, int(m.group(1)))
    return "%s%d" % (prefix, n + 1)


def finished(entry):
    if entry is None:
        return False
    coll, x = entry
    if coll == "tasks":
        return x.get("status") == "completed"
    if coll == "gates":
        return x.get("status") in GATE_PASSED
    return coll == "decisions_closed"


def ready(x, idx):
    return x.get("status") == "pending" and all(finished(idx.get(b)) for b in x.get("blockedBy", []))


def people_ids(d):
    return [p.get("id") for p in d.get("people", []) if p.get("id")]


def gate_owner(g):
    return g.get("owner") or RELAY


def gate_open(g):
    """A gate still owed by a person: not passed, or passed by delegation with the review owed."""
    return g.get("status") != "passed_by_review"


# ---------------------------------------------------------------------------------------- the view
def _link(ref, cdir, repo):
    kind, target, line = parse_pointer(ref)
    if kind != "file":
        return "`%s`" % ref
    rel = os.path.relpath(str(repo / target), str(cdir))
    return "[%s](%s)" % (target + (":%d" % line if line else ""), rel)


def _item_line(x, coll, idx, cdir, repo):
    tag = {"tasks": "", "gates": "gate ", "decisions_open": "decision ", "decisions_closed": "decision "}[coll]
    bits = ["- [ ] **%s** %s%s" % (x.get("id"), tag, x.get("subject", ""))]
    if coll == "tasks" and x.get("scope") == "model":
        bits.append("*(model-level)*")
    if coll == "gates":
        st = x.get("status")
        bits.append("*(%s)*" % ("passed by delegation on %s; the review is owed" % x.get("on")
                                if st == "passed_by_delegation" else st.replace("_", " ")))
    elif x.get("status") not in (None, "pending", "open"):
        bits.append("*(%s)*" % str(x.get("status")).replace("_", " "))
    waits = [b for b in x.get("blockedBy", []) if not finished(idx.get(b))]
    if waits:
        bits.append("*(waits on %s)*" % ", ".join(waits))
    out = [" ".join(bits)]
    if x.get("detail"):
        out.append("  %s" % x["detail"])
    if x.get("refs"):
        out.append("  See: %s" % ", ".join(_link(r, cdir, repo) for r in x["refs"]))
    return out


def open_by_owner(d):
    """[(owner, [(collection, record)])], the PI first, other people next, the agent last."""
    groups = {}
    for g in d.get("gates", []):
        if gate_open(g):
            groups.setdefault(gate_owner(g), []).append(("gates", g))
    for t in d.get("tasks", []):
        if t.get("status") in UNFINISHED:
            groups.setdefault(t.get("owner") or AGENT, []).append(("tasks", t))
    for x in d.get("decisions_open", []):
        groups.setdefault(x.get("owner") or AGENT, []).append(("decisions_open", x))
    order = [RELAY] + [p for p in people_ids(d) if p not in (RELAY, AGENT)] + [AGENT]
    order += sorted(k for k in groups if k not in order)
    return [(o, groups[o]) for o in order if o in groups]


def render(d, cdir, repo):
    """TODO.md from the board alone. Nothing here may depend on the date or on another file."""
    case = d.get("case") or cdir.name
    idx = index(d)
    L = ["<!-- GENERATED FILE: do not edit. The source is %s; change it with tools/case_state.py, "
         "which rewrites this file. -->" % BOARD_NAME, "",
         "# %s: open items" % case, "",
         "Model `%s`, stage `%s`. This file is generated from `%s`; `python3 tools/case_state.py "
         "--case %s` lists the same items with what is ready now." % (d.get("model"), d.get("stage"),
                                                                       BOARD_NAME, case), ""]
    plan = d.get("plan") or {}
    if plan.get("path"):
        owed = plan.get("sections_to_review") or []
        L += ["The research plan is `%s`%s." % (plan["path"], "; sections still owed a read: %s"
                                                % ", ".join(owed) if owed else ""), ""]
    active = [r for r in d.get("rounds", []) if r.get("status") == "active"]
    if active:
        L += ["The calibration loop's own work for round %s (its phase, counters and in-round "
              "threads) is kept in `%s`." % (active[-1].get("round"), active[-1].get("state_file")), ""]
    for owner, rows in open_by_owner(d):
        L += ["## %s" % ("The agent's work" if owner == AGENT else "Waiting on the %s" % owner
                         if owner in (RELAY, "developers") else "Waiting on %s" % owner), ""]
        for coll, x in rows:
            L += _item_line(x, coll, idx, cdir, repo)
        L.append("")
    if d.get("gates"):
        L += ["## Setup gates", "", "| gate | subject | status | on |", "|---|---|---|---|"]
        for g in d["gates"]:
            L.append("| %s | %s | %s | %s |" % (g.get("id"), g.get("subject", ""),
                                                str(g.get("status", "")).replace("_", " "), g.get("on") or ""))
        L.append("")
    if d.get("chores"):
        L += ["## Chores (recurring)", ""]
        for c in d["chores"]:
            L.append("- **%s** every %s day(s), last run %s: %s" % (c.get("id"), c.get("cadence_days"),
                                                                  c.get("last_run") or "never", c.get("subject", "")))
        L.append("")
    closed = [x for x in d.get("tasks", []) if x.get("status") in CLOSED] + list(d.get("decisions_closed", []))
    closed += [g for g in d.get("gates", []) if g.get("status") == "passed_by_review"]
    if closed:
        closed.sort(key=lambda x: (str(x.get("closed") or x.get("on") or ""), str(x.get("id"))), reverse=True)
        L += ["## Recently closed", ""]
        for x in closed[:10]:
            how = x.get("outcome") or str(x.get("status", "")).replace("_", " ")
            L.append("- [x] **%s** %s: %s (%s)" % (x.get("id"), x.get("subject", ""), how,
                                                  x.get("closed") or x.get("on") or ""))
        L.append("")
    return "\n".join(L).rstrip() + "\n"


# ---------------------------------------------------------------------------------------- checks
def _walk_cycles(idx, problems):
    colour = {}

    def walk(i, trail):
        if colour.get(i) == "done":
            return
        if colour.get(i) == "open":
            problems.append("dependency cycle: %s" % " -> ".join(trail + [i]))
            return
        colour[i] = "open"
        for b in idx.get(i, (None, {}))[1].get("blockedBy", []):
            if b in idx:
                walk(b, trail + [i])
        colour[i] = "done"

    for i in list(idx):
        walk(i, [])


def check(d, cdir, repo):
    """Errors: the board is wrong. Each one names what to fix."""
    p = []
    for k in KEYS:
        if k not in d:
            p.append("missing top-level key %r" % k)
    if d.get("schema") != SCHEMA:
        p.append("schema is %r; this tool reads schema %d" % (d.get("schema"), SCHEMA))
    if d.get("stage") not in STAGES:
        p.append("stage %r is not one of %s" % (d.get("stage"), ", ".join(STAGES)))
    people = people_ids(d)
    seen = set()
    for coll, prefix in COLLECTIONS:
        for x in d.get(coll, []) or []:
            i = x.get("id")
            if not i or not re.match(r"^%s\d+$" % prefix, str(i)):
                p.append("%s item %r: its id must be %s<number>" % (coll, i, prefix))
            elif i in seen:
                p.append("id %s is used twice" % i)
            seen.add(i)
    idx = index(d)
    for t in d.get("tasks", []):
        i, owner = t.get("id"), t.get("owner") or AGENT
        if t.get("status") not in STATUSES:
            p.append("task %s has status %r; it must be one of %s" % (i, t.get("status"), ", ".join(STATUSES)))
        if t.get("scope", "case") not in SCOPES:
            p.append("task %s has scope %r; it must be one of %s" % (i, t.get("scope"), ", ".join(SCOPES)))
        if owner not in people:
            p.append("task %s is owned by %r, who is not among the board's people" % (i, owner))
        notes = " ".join(t.get("notes", []))
        if t.get("status") in CLOSED and owner != AGENT and FORCED_CONFIRMATION not in notes:
            why = confirmation_problem(t.get("confirmation"), owner, i, repo)
            if why:
                p.append("task %s is %s and owned by %s, but %s" % (i, t.get("status"), owner, why))
        if t.get("status") == "completed" and owner == AGENT and FORCED_EVIDENCE not in notes:
            if not t.get("evidence"):
                p.append("task %s is completed with no evidence; close it with --evidence, or --force" % i)
            else:
                why = resolve(t["evidence"], repo)
                if why:
                    p.append("task %s: its evidence does not resolve: %s" % (i, why))
    for g in d.get("gates", []):
        i = g.get("id")
        if g.get("status") not in GATE_STATUSES:
            p.append("gate %s has status %r; it must be one of %s" % (i, g.get("status"), ", ".join(GATE_STATUSES)))
        if g.get("status") in GATE_PASSED and FORCED_CONFIRMATION not in " ".join(g.get("notes", [])):
            why = confirmation_problem(g.get("confirmation"), gate_owner(g), i, repo)
            if why:
                p.append("gate %s is %s, but %s" % (i, g.get("status").replace("_", " "), why))
    for x in d.get("decisions_open", []) + d.get("decisions_closed", []):
        owner = x.get("owner") or AGENT
        if owner not in people:
            p.append("decision %s is owned by %r, who is not among the board's people" % (x.get("id"), owner))
    for x in d.get("decisions_closed", []):
        owner = x.get("owner") or AGENT
        if not x.get("outcome"):
            p.append("decision %s is closed with no outcome" % x.get("id"))
        if owner != AGENT and FORCED_CONFIRMATION not in " ".join(x.get("notes", [])):
            why = confirmation_problem(x.get("confirmation"), owner, x.get("id"), repo)
            if why:
                p.append("decision %s is closed and owned by %s, but %s" % (x.get("id"), owner, why))
    for i, (coll, x) in idx.items():
        for b in x.get("blockedBy", []) or []:
            if b not in idx:
                p.append("%s is blockedBy %r, which is on no list of this board" % (i, b))
            elif finished((coll, x)) and not finished(idx[b]):
                p.append("%s is finished but still blockedBy %s, which is not" % (i, b))
        for r in x.get("refs", []) or []:
            why = resolve(r, repo)
            if why:
                p.append("%s: ref %s does not resolve: %s" % (i, r, why))
    _walk_cycles(idx, p)
    for c in d.get("chores", []):
        cad = c.get("cadence_days")
        if not isinstance(cad, int) or isinstance(cad, bool) or cad < 1:
            p.append("chore %s has cadence_days %r; it must be a whole number of days, 1 or more" % (c.get("id"), cad))
        if c.get("last_run") is not None:
            try:
                datetime.strptime(str(c["last_run"]), "%Y-%m-%d")
            except ValueError:
                p.append("chore %s has last_run %r; it must be YYYY-MM-DD or null" % (c.get("id"), c["last_run"]))
    for r in d.get("rounds", []):
        if r.get("status") not in ROUND_STATUSES:
            p.append("round %s has status %r; it must be one of %s" % (r.get("round"), r.get("status"), ", ".join(ROUND_STATUSES)))
        if not (cdir / str(r.get("state_file", ""))).is_file():
            p.append("round %s names state file %r, which does not exist" % (r.get("round"), r.get("state_file")))
    plan = d.get("plan") or {}
    # A new case has no plan until it is drafted (onboard-case Step 4); past setup it must exist.
    if plan.get("path") and d.get("stage") != "setup" and not (cdir / plan["path"]).is_file():
        p.append("plan.path %r does not exist in the case folder" % plan["path"])
    view = cdir / VIEW_NAME
    if not view.is_file() or view.read_text(encoding="utf-8") != render(d, cdir, repo):
        p.append("%s differs from a fresh render of the board (edited by hand, or not regenerated): "
                 "python3 tools/case_state.py todo --case %s" % (VIEW_NAME, d.get("case") or cdir.name))
    return p


def chore_due(c, on=None):
    on = on or date.today()
    last = c.get("last_run")
    if not last:
        return True, "never run"
    try:
        age = (on - datetime.strptime(str(last), "%Y-%m-%d").date()).days
    except ValueError:
        return True, "last_run %r is not a date" % last
    return age >= int(c.get("cadence_days") or 0), "%d day(s) since %s" % (age, last)


def root_pointer_lines(repo, case):
    """The open bullets of the root TODO.md that point at this case's view."""
    p = repo / "TODO.md"
    if not p.is_file():
        return None
    needle = "use_cases/%s/%s" % (case, VIEW_NAME)
    return [l for l in p.read_text(encoding="utf-8", errors="replace").splitlines()
            if needle in l and l.lstrip().startswith("- [ ]")]


def warnings(d, cdir, repo):
    """The signs that the board has fallen behind the work. Reported, never failing."""
    out = []
    case = d.get("case") or cdir.name
    rel = _rel(board_path(cdir), repo)
    rc, ct = _git(repo, "log", "-1", "--format=%ct", "--", rel)
    if rc == 0 and ct:
        committed = datetime.utcfromtimestamp(int(ct)).strftime("%Y-%m-%d")
        if committed > str(d.get("updated", "")):
            out.append("%s was committed on %s but its `updated` stamp says %s: edited by hand?"
                       % (rel, committed, d.get("updated")))
    rc, st = _git(repo, "status", "--porcelain", "--", rel)
    if rc == 0 and st:
        out.append("%s has changes that are not committed; commit it with the work it records" % rel)
    for c in d.get("chores", []):
        due, why = chore_due(c)
        if due:
            out.append("chore %s is due (%s, every %s day(s)): %s" % (c.get("id"), why, c.get("cadence_days"), c.get("subject", "")))
    for t in d.get("tasks", []):
        if t.get("status") == "in_progress" and t.get("updated"):
            try:
                age = (date.today() - datetime.strptime(t["updated"], "%Y-%m-%d").date()).days
            except ValueError:
                continue
            if age > STALE_DAYS:
                out.append("task %s has been in progress, untouched, for %d days: still under way?" % (t.get("id"), age))
    model_open = [t for t in d.get("tasks", []) if t.get("scope") == "model" and t.get("status") in UNFINISHED]
    ptr = root_pointer_lines(repo, case)
    if ptr is not None:
        if model_open and not ptr:
            out.append("%d model-level item(s) are open on this board and the root TODO.md has no open "
                       "bullet tagged (MODEL: %s) pointing at use_cases/%s/%s" % (len(model_open), d.get("model"), case, VIEW_NAME))
        if ptr and not model_open:
            out.append("the root TODO.md still points at use_cases/%s/%s, but no model-level item is open here"
                       % (case, VIEW_NAME))
    on_disk = sorted(p.name for p in (cdir / "memory").glob("workflow_state_offline_r*.json")) if (cdir / "memory").is_dir() else []
    listed = {Path(str(r.get("state_file", ""))).name for r in d.get("rounds", [])}
    for name in on_disk:
        if name not in listed:
            out.append("memory/%s exists but the board lists no such round: python3 tools/case_state.py rounds --case %s" % (name, case))
    return out


# ---------------------------------------------------------------------------------------- live listing
def active_threads(d, cdir):
    active = [r for r in d.get("rounds", []) if r.get("status") == "active"]
    if not active:
        return []
    try:
        st = json.loads((cdir / active[-1]["state_file"]).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError):
        return []
    return st.get("open_threads", []) or []


def root_model_bullets(repo, model, case):
    p = repo / "TODO.md"
    if not p.is_file() or not model:
        return []
    tag, needle = "(MODEL: %s)" % model, "use_cases/%s/%s" % (case, VIEW_NAME)
    return [l.strip() for l in p.read_text(encoding="utf-8", errors="replace").splitlines()
            if l.lstrip().startswith("- [ ]") and tag in l and needle not in l]


def summary(d):
    """What the session-start line needs."""
    groups = dict(open_by_owner(d))
    pi = groups.get(RELAY, [])
    return {"case": d.get("case"), "stage": d.get("stage"),
            "open": sum(len(v) for v in groups.values()),
            "waiting_on_pi": len(pi),
            "first_pi": (pi[0][1].get("subject") if pi else None)}


# ---------------------------------------------------------------------------------------- the seed
def seed(case, model, cdir):
    """The board a new case starts with, built here rather than copied from a template file."""
    rounds = rounds_on_disk(cdir, [])
    setup = not rounds
    gates = [
        {"id": "G1", "subject": "research plan approved", "owner": RELAY, "status": "pending",
         "on": None, "blockedBy": ["T4"] if setup else [], "notes": []},
        {"id": "G2", "subject": "parameter list and ensemble design agreed", "owner": RELAY,
         "status": "pending", "on": None, "blockedBy": ["T5"] if setup else ["G1"], "notes": []},
    ]
    tasks = []
    if setup:
        rows = [("T1", "Target granularity established in the model's own terms", AGENT, []),
                ("T2", "Output location and HPC account given and recorded in the site config", RELAY, []),
                ("T3", "Case bound to a verified model install, its drift stated", AGENT, []),
                ("T4", "Research plan drafted", AGENT, ["T1", "T3"]),
                ("T5", "Parameter list built, a bound source per parameter", AGENT, ["G1"]),
                ("T6", "calibration_rounds.yaml generated and checked", AGENT, ["T5"]),
                ("T7", "tools/check_setup_ready.py exits 0", AGENT, ["T2", "T6"]),
                ("T8", "Hand-off to Phase 0", AGENT, ["G2", "T7"])]
        for i, subj, owner, blk in rows:
            tasks.append({"id": i, "subject": subj, "detail": "", "status": "pending", "owner": owner,
                          "scope": "case", "blockedBy": blk, "refs": [], "notes": []})
    return {
        "schema": SCHEMA, "case": case, "model": model, "updated": today(), "updated_by": AGENT,
        "note": "The case board. TODO.md is generated from it by tools/case_state.py; change both through the tool.",
        "stage": "setup" if setup else "calibration",
        "plan": {"path": "research_plan.md", "sections_to_review": []},
        "gates": gates, "rounds": rounds,
        "people": [{"id": RELAY}, {"id": AGENT}],
        "key_facts": {}, "decisions_open": [], "decisions_closed": [], "tasks": tasks,
        "chores": [
            {"id": "C1", "subject": "Reconcile the board with the work: close what is done, record what "
                                    "is under way, add what only a person can close",
             "how": "python3 tools/case_state.py check --case %s, then fix each warning" % case,
             "cadence_days": 3, "last_run": None},
            {"id": "C2", "subject": "Check that every item a person owns is still accurate and still theirs",
             "how": "python3 tools/case_state.py --case %s, then read each Waiting on section" % case,
             "cadence_days": 7, "last_run": None},
        ],
    }


def rounds_on_disk(cdir, rounds):
    """The board's rounds, with any round state file on disk added; the newest is active."""
    mem = cdir / "memory"
    found = sorted(mem.glob("workflow_state_offline_r*.json")) if mem.is_dir() else []
    have = {Path(str(r.get("state_file", ""))).name: r for r in rounds}
    out = list(rounds)
    for f in found:
        if f.name not in have:
            m = re.search(r"_r(\d+)\.json$", f.name)
            out.append({"round": int(m.group(1)) if m else None, "state_file": "memory/" + f.name, "status": "closed"})
    out.sort(key=lambda r: (r.get("round") or 0))
    if out and found:
        # The newest round on disk is the active one; every earlier round not converged is closed.
        newest = "memory/" + found[-1].name
        for r in out:
            if r.get("status") != "converged":
                r["status"] = "active" if r.get("state_file") == newest else "closed"
    return out


# ---------------------------------------------------------------------------------------- transcripts
def transcript_messages(path):
    """[(uuid, timestamp, session id, text)] of the messages a person TYPED in a Claude Code
    session file: not tool results, not injected text, not the agent's own replies, and not the
    two kinds of record the harness writes in the person's name: the summary of a compacted
    context, which quotes the person's earlier words, and a command's echoed output.

    A message the person sends while the agent is working is recorded as an attachment of type
    `queued_command` rather than as a user record; it counts when its origin is `human`, and not
    when it is a peer session's message (origin `peer`), a task notification or an automatic
    continuation."""
    out = []
    with open(str(path), encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            att = r.get("attachment")
            if r.get("type") == "attachment" and isinstance(att, dict) and att.get("type") == "queued_command":
                origin = att.get("origin")
                if not (isinstance(origin, dict) and origin.get("kind") == "human"
                        and att.get("commandMode", "prompt") == "prompt"):
                    continue
                c = att.get("prompt")
                if isinstance(c, list):
                    c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
                if isinstance(c, str) and not LOCAL_OUTPUT.match(c):
                    out.append((att.get("source_uuid") or r.get("uuid", ""), att.get("timestamp") or r.get("timestamp", ""),
                                r.get("sessionId", ""), SYSTEM_REMINDER.sub(" ", c)))
                continue
            if r.get("type") != "user" or r.get("isMeta") or "toolUseResult" in r:
                continue
            if r.get("isCompactSummary") or r.get("isVisibleInTranscriptOnly"):
                continue
            origin = r.get("origin")
            if isinstance(origin, dict) and origin.get("kind") not in (None, "human"):
                continue
            msg = r.get("message") or {}
            if msg.get("role") != "user":
                continue
            c = msg.get("content")
            if isinstance(c, list):
                if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                    continue
                c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
            if not isinstance(c, str) or LOCAL_OUTPUT.match(c):
                continue
            out.append((r.get("uuid", ""), r.get("timestamp", ""), r.get("sessionId", ""),
                        SYSTEM_REMINDER.sub(" ", c)))
    return out


def excerpt_block(case, items, person, user, session, message, when, harness, checked, quote):
    return "\n".join([
        "### Confirmation: %s (%s)" % (", ".join(items), case), "",
        "- **Board item:** %s" % ", ".join(items),
        "- **Person:** %s" % person,
        "- **Transcript:** transcript:%s/%s#%s" % (user, session, message),
        "- **Harness:** %s" % harness,
        "- **Message time:** %s" % (when or "not recorded"),
        "- **Checked against the transcript:** %s" % (
            "yes, the words are in a message the person typed" if checked else
            "no; the transcript was not available to this tool in a format it reads"),
        "", "> %s" % _norm(quote), ""])


# ---------------------------------------------------------------------------------------- commands
def _confirmation(a, repo, owner, item_id):
    if not (a.confirmed_by and a.where and a.quote):
        return None
    conf = {"by": a.confirmed_by, "on": a.on or today(), "quote": _norm(a.quote), "where": a.where}
    why = confirmation_problem(conf, owner, item_id, repo)
    if why:
        raise SystemExit("REFUSED: %s %s." % (item_id, why))
    return conf


def _need_confirmation(item_id, owner, what):
    raise SystemExit(
        "REFUSED: %s is owned by %s, so the agent cannot %s it on its own. Record their words first "
        "(a chat confirmation: `excerpt --item %s --quote ... --transcript <session file> --append-to "
        "<the case's calibration log>`), then rerun with --confirmed-by %s --where file:<log>:<line> "
        "--quote \"...\". --force closes it anyway and the board says so." % (item_id, owner, what, item_id, owner))


def cmd_init(a, repo):
    cdir = case_dir_of(a.case, repo)
    if not cdir.is_dir():
        raise SystemExit("no case folder %s" % cdir)
    if cdir.name == "TEMPLATE" or cdir.name.endswith("_template"):
        raise SystemExit("REFUSED: %s is a template, not a case; a board belongs to a real case" % cdir.name)
    if board_path(cdir).exists():
        raise SystemExit("REFUSED: %s already has a %s; change it with the other commands" % (cdir.name, BOARD_NAME))
    if not a.model:
        raise SystemExit("init needs --model <model key>, the adapter's key (for example dvmdostem)")
    d = seed(cdir.name, a.model, cdir)
    save(cdir, d, None, a.who, repo)
    print("wrote %s and %s (stage %s, %d task(s), %d gate(s))"
          % (_rel(board_path(cdir), repo), _rel(cdir / VIEW_NAME, repo), d["stage"], len(d["tasks"]), len(d["gates"])))
    return 0


def cmd_next(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, _ = load(cdir)
    if a.json:
        print(json.dumps(summary(d)))
        return 0
    idx = index(d)
    groups = open_by_owner(d)
    if not groups:
        print("%s: nothing open on the board." % d.get("case"))
    for owner, rows in groups:
        print("%s (%d):" % ("The agent" if owner == AGENT else "Waiting on the %s" % owner, len(rows)))
        for coll, x in rows:
            mark = "READY" if coll == "tasks" and ready(x, idx) else ""
            print("  %-4s %-5s %s" % (x.get("id"), mark, x.get("subject", "")))
    th = active_threads(d, cdir)
    if th:
        print("\nLive, the active round's open threads (memory/...offline_rNN.json; not on the board):")
        for t in th:
            flag = "  [addressed to a person: belongs on the board]" if addressed_to_a_person(t.get("next_action", ""), people_ids(d)) else ""
            print("  %s: %s%s" % (t.get("id"), _norm(t.get("next_action", ""))[:110], flag))
    mb = root_model_bullets(repo, d.get("model"), d.get("case"))
    if mb:
        print("\nLive, other open root TODO.md bullets tagged (MODEL: %s):" % d.get("model"))
        for l in mb:
            print("  " + l[:130])
    return 0


def cmd_add(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    owner = a.owner
    if owner not in people_ids(d):
        raise SystemExit("REFUSED: %r is not among the board's people (%s); add them: person --case %s %s"
                         % (owner, ", ".join(people_ids(d)), cdir.name, owner))
    idx = index(d)
    blk = _split(a.blocked_by)
    for b in blk:
        if b not in idx:
            raise SystemExit("REFUSED: blockedBy %s is on no list of this board" % b)
    refs = _split(a.refs)
    for r in refs:
        why = resolve(r, repo)
        if why:
            raise SystemExit("REFUSED: ref %s: %s" % (r, why))
    if a.scope not in SCOPES:
        raise SystemExit("REFUSED: scope must be one of %s" % ", ".join(SCOPES))
    i = next_id(d, "T")
    d.setdefault("tasks", []).append({"id": i, "subject": a.subject, "detail": a.detail or "", "status": "pending",
                                      "owner": owner, "scope": a.scope, "blockedBy": blk, "refs": refs,
                                      "notes": [], "updated": today()})
    save(cdir, d, raw, a.who, repo)
    print("  %s added (owner %s, scope %s)" % (i, owner, a.scope))
    return 0


def cmd_set(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    t = {x.get("id"): x for x in d.get("tasks", [])}.get(a.id)
    if t is None:
        raise SystemExit("no task %s (gates change with `gate`, decisions with `decide`)" % a.id)
    if a.status not in STATUSES:
        raise SystemExit("status must be one of %s" % ", ".join(STATUSES))
    owner = t.get("owner") or AGENT
    idx = index(d)
    if a.status == "completed":
        waits = [b for b in t.get("blockedBy", []) if not finished(idx.get(b))]
        if waits:
            raise SystemExit("REFUSED: %s still waits on %s" % (a.id, ", ".join(waits)))
    notes = t.setdefault("notes", [])
    if a.status in CLOSED and owner != AGENT:
        conf = _confirmation(a, repo, owner, a.id)
        if conf:
            t["confirmation"] = conf
        elif a.force:
            notes.append("%s %s (--force): no confirmation from %s." % (today(), FORCED_CONFIRMATION, owner))
        else:
            _need_confirmation(a.id, owner, "close")
    elif a.status == "completed":
        if a.evidence:
            why = resolve(a.evidence, repo)
            if why:
                raise SystemExit("REFUSED: the evidence does not resolve: %s" % why)
            t["evidence"] = a.evidence
        elif a.force:
            notes.append("%s %s (--force)." % (today(), FORCED_EVIDENCE))
        else:
            raise SystemExit("REFUSED: %s is closed with EVIDENCE a reader can check: --evidence "
                             "file:<path>[:<line>] or commit:<hash>. --force closes it anyway and the "
                             "board says so." % a.id)
    elif a.status == "abandoned" and not a.note:
        raise SystemExit("REFUSED: say why %s is abandoned: --note \"...\"" % a.id)
    if a.status not in CLOSED and t.get("status") in CLOSED:
        for k in ("evidence", "confirmation"):
            if k in t:
                notes.append("%s reopened; earlier %s: %s" % (today(), k, json.dumps(t.pop(k))))
        t.pop("closed", None)
    if a.note:
        notes.append("%s %s" % (today(), a.note))
    old = t.get("status")
    t["status"] = a.status
    t["updated"] = today()
    if a.status in CLOSED:
        t["closed"] = a.on or today()
    save(cdir, d, raw, a.who, repo)
    print("  %s %s -> %s" % (a.id, old, a.status))
    return 0


def cmd_gate(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    g = {x.get("id"): x for x in d.get("gates", [])}.get(a.id)
    if g is None:
        raise SystemExit("no gate %s" % a.id)
    if a.status not in GATE_STATUSES:
        raise SystemExit("gate status must be one of %s" % ", ".join(GATE_STATUSES))
    notes = g.setdefault("notes", [])
    if a.status in GATE_PASSED:
        idx = index(d)
        waits = [b for b in g.get("blockedBy", []) if not finished(idx.get(b))]
        if waits:
            raise SystemExit("REFUSED: %s still waits on %s" % (a.id, ", ".join(waits)))
        conf = _confirmation(a, repo, gate_owner(g), a.id)
        if conf:
            if "confirmation" in g:
                notes.append("%s earlier confirmation: %s" % (today(), json.dumps(g["confirmation"])))
            g["confirmation"] = conf
        elif a.force:
            notes.append("%s %s (--force): %s with no confirmation." % (today(), FORCED_CONFIRMATION, a.status))
        else:
            _need_confirmation(a.id, gate_owner(g), "pass")
        g["on"] = a.on or today()
    else:
        g["on"] = None
    if a.note:
        notes.append("%s %s" % (today(), a.note))
    old = g.get("status")
    g["status"] = a.status
    save(cdir, d, raw, a.who, repo)
    print("  %s %s -> %s" % (a.id, old, a.status))
    return 0


def cmd_decide(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    if a.action == "open":
        if not a.subject or not a.owner:
            raise SystemExit("decide open needs --subject and --owner")
        if a.owner not in people_ids(d):
            raise SystemExit("REFUSED: %r is not among the board's people" % a.owner)
        i = next_id(d, "D")
        d.setdefault("decisions_open", []).append({"id": i, "subject": a.subject, "detail": a.detail or "",
                                                   "owner": a.owner, "status": "open", "blockedBy": _split(a.blocked_by),
                                                   "refs": _split(a.refs), "notes": [], "opened": today()})
        save(cdir, d, raw, a.who, repo)
        print("  %s opened (owner %s)" % (i, a.owner))
        return 0
    x = {y.get("id"): y for y in d.get("decisions_open", [])}.get(a.id)
    if x is None:
        raise SystemExit("no open decision %s" % a.id)
    if not a.outcome:
        raise SystemExit("REFUSED: closing a decision records its outcome: --outcome \"...\"")
    owner = x.get("owner") or AGENT
    if owner != AGENT:
        conf = _confirmation(a, repo, owner, a.id)
        if conf:
            x["confirmation"] = conf
        elif a.force:
            x.setdefault("notes", []).append("%s %s (--force)." % (today(), FORCED_CONFIRMATION))
        else:
            _need_confirmation(a.id, owner, "decide")
    x.update({"status": "closed", "outcome": a.outcome, "closed": a.on or today()})
    d["decisions_open"] = [y for y in d["decisions_open"] if y is not x]
    d.setdefault("decisions_closed", []).append(x)
    save(cdir, d, raw, a.who, repo)
    print("  %s closed: %s" % (a.id, a.outcome))
    return 0


def cmd_note(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    e = index(d).get(a.id)
    if e is None:
        raise SystemExit("no item %s" % a.id)
    e[1].setdefault("notes", []).append("%s %s" % (today(), " ".join(a.text)))
    e[1]["updated"] = today()
    save(cdir, d, raw, a.who, repo)
    print("  %s note added" % a.id)
    return 0


REVISABLE = ("subject", "detail", "refs")


def cmd_revise(a, repo):
    """Rewrite an open item's subject, detail or refs as the work moves on. The view shows only the
    current text, so the earlier text goes into the item's notes, with the reason, and is never lost.
    A closed item is history and is not revised: reopen it with `set`, or add a new item."""
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    e = index(d).get(a.id)
    if e is None:
        raise SystemExit("no item %s" % a.id)
    coll, x = e
    if coll in ("decisions_closed", "chores") or (coll == "tasks" and x.get("status") in CLOSED):
        raise SystemExit("REFUSED: %s is %s; only an open item is revised" % (
            a.id, "a chore" if coll == "chores" else "closed"))
    if not (a.note or "").strip():
        raise SystemExit("REFUSED: say why %s is revised: --note \"...\"" % a.id)
    new = {}
    if a.subject is not None:
        new["subject"] = a.subject
    if a.detail is not None:
        new["detail"] = a.detail
    if a.refs is not None:
        new["refs"] = _split(a.refs)
        for r in new["refs"]:
            why = resolve(r, repo)
            if why:
                raise SystemExit("REFUSED: ref %s: %s" % (r, why))
    changed = [k for k in REVISABLE if k in new and new[k] != x.get(k, [] if k == "refs" else "")]
    if not changed:
        raise SystemExit("REFUSED: nothing to revise on %s: give a --subject, --detail or --refs that differs "
                         "from what it holds" % a.id)
    notes = x.setdefault("notes", [])
    notes.append("%s revised %s: %s" % (today(), ", ".join(changed), a.note.strip()))
    for k in changed:
        notes.append("%s earlier %s: %s" % (today(), k, json.dumps(x.get(k, [] if k == "refs" else ""),
                                                                    ensure_ascii=False)))
        x[k] = new[k]
    x["updated"] = today()
    save(cdir, d, raw, a.who, repo)
    print("  %s revised: %s" % (a.id, ", ".join(changed)))
    return 0


def cmd_person(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    if a.id in people_ids(d):
        raise SystemExit("%s is already among the board's people" % a.id)
    rec = {"id": a.id}
    if a.note:
        rec["note"] = a.note
    d.setdefault("people", []).insert(max(0, len(d["people"]) - 1), rec)
    save(cdir, d, raw, a.who, repo)
    print("  person %s added" % a.id)
    return 0


def cmd_plan(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    plan = d.setdefault("plan", {})
    if a.path:
        plan["path"] = a.path
    if a.sections is not None:
        plan["sections_to_review"] = _split(a.sections)
    save(cdir, d, raw, a.who, repo)
    print("  plan: %s" % json.dumps(plan))
    return 0


def cmd_stage(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    if a.value not in STAGES:
        raise SystemExit("stage must be one of %s" % ", ".join(STAGES))
    d["stage"] = a.value
    save(cdir, d, raw, a.who, repo)
    print("  stage -> %s" % a.value)
    return 0


def cmd_rounds(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    d["rounds"] = rounds_on_disk(cdir, d.get("rounds", []))
    save(cdir, d, raw, a.who, repo)
    for r in d["rounds"]:
        print("  round %s  %-9s %s" % (r.get("round"), r.get("status"), r.get("state_file")))
    return 0


def cmd_fact(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    kf = d.setdefault("key_facts", {})
    if a.remove:
        kf.pop(a.key, None)
    else:
        kf[a.key] = " ".join(a.text)
    save(cdir, d, raw, a.who, repo)
    print("  key fact %s %s" % (a.key, "removed" if a.remove else "set"))
    return 0


def cmd_chores(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, _ = load(cdir)
    for c in d.get("chores", []):
        due, why = chore_due(c)
        print("  %s %-4s every %sd, %s: %s" % ("DUE" if due else "ok ", c.get("id"), c.get("cadence_days"), why, c.get("subject", "")))
        if c.get("how"):
            print("         how: %s" % c["how"])
    return 0


def cmd_ran(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    c = {x.get("id"): x for x in d.get("chores", [])}.get(a.id)
    if c is None:
        raise SystemExit("no chore %s" % a.id)
    old = c.get("last_run") or "never"
    c["last_run"] = today()
    save(cdir, d, raw, a.who, repo)
    print("  %s last_run %s -> %s" % (a.id, old, c["last_run"]))
    return 0


def cmd_todo(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, raw = load(cdir)
    new = render(d, cdir, repo)
    view = cdir / VIEW_NAME
    if a.check:
        cur = view.read_text(encoding="utf-8") if view.is_file() else ""
        if cur != new:
            print("%s is stale: python3 tools/case_state.py todo --case %s" % (_rel(view, repo), cdir.name))
            return 1
        print("%s is current" % _rel(view, repo))
        return 0
    _atomic_write(view, new)
    print("wrote %s" % _rel(view, repo))
    return 0


def cmd_check(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, _ = load(cdir)
    errs = check(d, cdir, repo)
    warns = warnings(d, cdir, repo)
    for w in warns:
        print("  [warn] " + w)
    for e in errs:
        print("  [error] " + e)
    if errs:
        return 2
    print("board ok: %s, %d task(s), %d gate(s), %d open decision(s), %d chore(s)%s"
          % (d.get("case"), len(d.get("tasks", [])), len(d.get("gates", [])),
             len(d.get("decisions_open", [])), len(d.get("chores", [])),
             ", %d warning(s)" % len(warns) if warns else ""))
    return 1 if warns else 0


def cmd_excerpt(a, repo):
    cdir = case_dir_of(a.case, repo)
    d, _ = load(cdir)
    items = _split(a.item)
    idx = index(d)
    for i in items:
        if i not in idx:
            raise SystemExit("REFUSED: %s is on no list of this board" % i)
    quote = _norm(a.quote)
    user = a.user or getpass.getuser()
    checked, session, message, when, harness = False, a.session, a.message, a.time, a.harness
    if a.transcript:
        path = Path(a.transcript).expanduser()
        if not path.is_file():
            raise SystemExit("no transcript file %s" % path)
        hits = [m for m in transcript_messages(path) if quote and quote in _norm(m[3])]
        if not hits:
            raise SystemExit("REFUSED: no message the person typed in %s contains those words. The agent's "
                             "own replies, tool output and injected text are not searched." % path.name)
        message, when, session = hits[-1][0], hits[-1][1], hits[-1][2] or path.stem
        checked, harness = True, harness or "Claude Code"
    if not (session and message):
        raise SystemExit("give --transcript <session file>, or --session and --message for a transcript "
                         "this tool cannot read (the record will say it was not checked)")
    block = excerpt_block(d.get("case") or cdir.name, items, a.person, user, session, message, when,
                          harness or "not recorded", checked, quote)
    if not a.append_to:
        print(block)
        return 0
    log = (repo / a.append_to) if not Path(a.append_to).is_absolute() else Path(a.append_to)
    if not log.is_file():
        raise SystemExit("no log %s; write the session's calibration log first (calibration-log)" % a.append_to)
    text = log.read_text(encoding="utf-8")
    add = ("" if text.endswith("\n") else "\n") + ("" if "\n## Confirmations\n" in "\n" + text else "\n## Confirmations\n")
    new = text + add + "\n" + block
    _atomic_write(log, new)
    line = new.splitlines().index("> " + quote, len(text.splitlines())) + 1
    print("appended to %s; close the item with:\n  --confirmed-by %s --where file:%s:%d --quote %s"
          % (_rel(log, repo), a.person, _rel(log, repo), line, json.dumps(quote)))
    return 0


def _common(top):
    """--case and --as, accepted before or after the subcommand. A subparser's default would
    overwrite a value given before the subcommand, so the subparsers' copies SUPPRESS theirs."""
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--case", default=None if top else argparse.SUPPRESS,
                   help="the case: a name under use_cases/, or a path (default $A2MC_USE_CASE_DIR)")
    p.add_argument("--as", dest="who", default=AGENT if top else argparse.SUPPRESS,
                   help="who is writing, stamped as updated_by (default agent)")
    return p


def build_parser():
    common = _common(False)
    conf = argparse.ArgumentParser(add_help=False)
    conf.add_argument("--confirmed-by", help="the person whose words close the item")
    conf.add_argument("--where", help="file:<path>:<line> or commit:<hash>, holding their words")
    conf.add_argument("--quote", help="their words, verbatim")
    conf.add_argument("--on", help="the date they said it, YYYY-MM-DD (default today)")
    conf.add_argument("--force", action="store_true", help="close without confirmation or evidence; the board says so")
    conf.add_argument("--note", help="a note added to the item")

    ap = argparse.ArgumentParser(prog="case_state.py", description=__doc__.split("\n")[0], parents=[_common(True)])
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("init", parents=[common]); s.add_argument("--model")
    s = sub.add_parser("next", parents=[common]); s.add_argument("--json", action="store_true")
    s = sub.add_parser("add", parents=[common])
    s.add_argument("--subject", required=True); s.add_argument("--owner", default=AGENT)
    s.add_argument("--scope", default="case"); s.add_argument("--detail")
    s.add_argument("--blocked-by"); s.add_argument("--refs")
    s = sub.add_parser("set", parents=[common, conf]); s.add_argument("id"); s.add_argument("status")
    s.add_argument("--evidence", help="file:<path>[:<line>] or commit:<hash>")
    s = sub.add_parser("gate", parents=[common, conf]); s.add_argument("id"); s.add_argument("status")
    s = sub.add_parser("decide", parents=[common, conf]); s.add_argument("action", choices=("open", "close"))
    s.add_argument("id", nargs="?"); s.add_argument("--subject"); s.add_argument("--owner"); s.add_argument("--detail")
    s.add_argument("--outcome"); s.add_argument("--blocked-by"); s.add_argument("--refs")
    s = sub.add_parser("note", parents=[common]); s.add_argument("id"); s.add_argument("text", nargs="+")
    s = sub.add_parser("revise", parents=[common]); s.add_argument("id")
    s.add_argument("--subject"); s.add_argument("--detail")
    s.add_argument("--refs", help="the item's full list of refs, comma-separated; it replaces the list")
    s.add_argument("--note", help="why the item is revised (required)")
    s = sub.add_parser("person", parents=[common]); s.add_argument("id"); s.add_argument("--note")
    s = sub.add_parser("plan", parents=[common]); s.add_argument("--path"); s.add_argument("--sections")
    s = sub.add_parser("stage", parents=[common]); s.add_argument("value")
    sub.add_parser("rounds", parents=[common])
    s = sub.add_parser("fact", parents=[common]); s.add_argument("key"); s.add_argument("text", nargs="*")
    s.add_argument("--remove", action="store_true")
    sub.add_parser("chores", parents=[common])
    s = sub.add_parser("ran", parents=[common]); s.add_argument("id")
    s = sub.add_parser("todo", parents=[common]); s.add_argument("--check", action="store_true")
    sub.add_parser("check", parents=[common])
    s = sub.add_parser("excerpt", parents=[common])
    s.add_argument("--item", required=True, help="the board item(s) it confirms, comma-separated")
    s.add_argument("--quote", required=True); s.add_argument("--person", default=RELAY)
    s.add_argument("--transcript", help="the session file to check the words against (Claude Code: ~/.claude/projects/<project>/<session>.jsonl)")
    s.add_argument("--user", help="the account the transcript belongs to (default: this account)")
    s.add_argument("--session"); s.add_argument("--message"); s.add_argument("--time"); s.add_argument("--harness")
    s.add_argument("--append-to", help="a calibration log, repository-relative, to append the record to")
    return ap


COMMANDS = {"init": cmd_init, "next": cmd_next, "add": cmd_add, "set": cmd_set, "gate": cmd_gate,
            "decide": cmd_decide, "note": cmd_note, "revise": cmd_revise, "person": cmd_person, "plan": cmd_plan,
            "stage": cmd_stage, "rounds": cmd_rounds, "fact": cmd_fact, "chores": cmd_chores,
            "ran": cmd_ran, "todo": cmd_todo, "check": cmd_check, "excerpt": cmd_excerpt}


def main(argv=None, repo=REPO):
    a = build_parser().parse_args(argv)
    if not a.cmd:
        a.cmd, a.json = "next", False
    if a.cmd == "decide" and a.action == "close" and not a.id:
        raise SystemExit("decide close needs the decision's id")
    return COMMANDS[a.cmd](a, Path(repo))


if __name__ == "__main__":
    sys.exit(main())
