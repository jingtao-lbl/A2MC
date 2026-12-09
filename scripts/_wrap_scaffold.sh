#!/usr/bin/env bash
# visibility: public
#
# _wrap_scaffold.sh — write the project half of a wrapped repo. Called by
# wrap_for_project_agent.sh --init; not meant to be run on its own.
#
# GENERATED, NOT COPIED. An earlier design scaffolded by copying a live instance, which needs a
# donor the user does not have and drifts from whatever that one project happened to grow. Every
# file here is written from this script, so a fresh wrap is reproducible and carries no other
# project's vocabulary.
#
#   $1 = destination repo root   $2 = project folder name   $3 = comma-separated models
#   $4 = yes|no, whether calibration is part of the project (decides the root documents' wording)
#
# Author: Jing Tao with Claude on Perlmutter.
set -euo pipefail

DEST="$1" ; P="$2" ; MODELS="${3:-}" ; CAL="${4:-no}"
D="$DEST/$P"
mkdir -p "$D"/{logs,scripts,.claude/hooks,.claude/skills,.githooks}

# ---------------------------------------------------------------- root banners (destination-owned)
cat > "$DEST/README.md" <<EOF
# $P

A project repository built on the A2MC framework.

\`$P/\` holds everything this project authors: its goals, its board, its logs, its scripts and its
agent. Everything else in this repository is the A2MC framework, and is **replaced wholesale** by
\`scripts/wrap_for_project_agent.sh --refresh\`. A framework fix belongs upstream in A2MC, not here.

Start: \`python3 $P/scripts/check_setup.py\`
EOF

cat > "$DEST/CLAUDE.md" <<EOF
# CLAUDE.md — $P

**This is a PROJECT repository, not an A2MC development clone.**

Read \`$P/CLAUDE.md\` — it is the contract for every session here. $( [ "$CAL" = yes ] && printf '%s' "This is the project banner, written from the research plan
at create-project-agent Step 5b. A2MC's own guide follows below the marker line as reference,
because calibration is part of this project." || printf '%s' "This file exists so an agent
landing at the repository root is not sent to A2MC's own development guide, which describes a
framework rather than this project." )

| | |
|---|---|
| what this project is for | \`$P/RESEARCH_PLAN.md\` |
| what to do next | \`python3 $P/scripts/state.py next\` |
| how work is recorded | \`$P/logs/\`, one log per piece of work |
| the framework half | replaced on every refresh; fix it upstream, never here |
EOF

cat > "$DEST/AGENTS.md" <<EOF
# AGENTS.md — $P

The harness-neutral operating contract for an agent working in **this project**.

$( [ "$CAL" = yes ] && printf '%s' "This is the project banner. A2MC's own operating contract follows below the marker
line, copied because calibration is part of this project; read it for everything that is A2MC's." || printf '%s' "A2MC ships its own \`AGENTS.md\` describing a calibration framework and routing every session to its
own router. That document is true in A2MC and false here, which is why this repository owns this
file instead of receiving it." )

## Every session

1. \`python3 $P/scripts/check_setup.py\` — the clone is wired, or it says what is missing.
2. Read \`$P/CLAUDE.md\`, then \`$P/RESEARCH_PLAN.md\`.
3. \`python3 $P/scripts/state.py next\` — the board proposes; you choose.

## Two rules that are not negotiable

- **No work without a log.** Open the log in \`$P/logs/\` before starting, not after finishing.
- **A framework fix goes upstream.** Anything outside \`$P/\` is replaced on the next refresh, so a
  change made there is lost and, worse, looks fine until it is.
EOF

# ---------------------------------------------------------------- project documents
cat > "$D/CLAUDE.md" <<EOF
# CLAUDE.md — $P

What an agent must know in **every** session in this project.

## What this project is

See \`RESEARCH_PLAN.md\`. Do not infer the goal from the board: the board holds tasks, the plan holds
the question they serve.

## Where things go

| | |
|---|---|
| the goal, and how it is being answered | \`RESEARCH_PLAN.md\` |
| tasks, decisions, people, key facts | \`PROJECT_STATE.json\` — the board, and the single source |
| \`TODO.md\` | **GENERATED** from the board. Never hand-edit it |
| a record of work done | \`logs/YYYYMMDDx_Topic_In_Title_Case.md\` |
| this project's own scripts | \`scripts/\` |
| this project's own skills | \`.claude/skills/\` — discovered as \`$P:<name>\` |

## The loop

1. \`python3 $P/scripts/state.py next\` proposes a task; you choose.
2. Open the log **before** starting.
3. Do the work. Anything outside \`$P/\` is framework and is not yours to edit here.
4. \`python3 $P/scripts/todo.py\` to regenerate \`TODO.md\`, then commit.

## The framework half

Everything outside \`$P/\` arrives from A2MC and is replaced on every refresh. It is there to be
used — its tools, its checkers, its knowledge bases and whichever models this project asked for
(\`${MODELS:-none}\`). It is not there to be edited.
EOF

cat > "$D/RESEARCH_PLAN.md" <<EOF
# $P — research plan

> **Fill this in before the first task.** It is the document every later "is this worth doing?"
> refers back to, and a board built without it holds tasks nobody can justify.

## The question

<!-- One paragraph. What is not known, and what would count as knowing it. -->

## Why it is answerable

<!-- The data, models and methods that make this tractable. Name what already exists. -->

## How it will be answered

<!-- The steps, in order. Each becomes one or more tasks on the board. -->

## What would make this fail

<!-- State it now, while it is cheap to say. -->

## Models

\`${MODELS:-none}\` — wrapped into this repository at creation. Adding another later means a refresh
with a wider \`--models\`.
EOF

# ---------------------------------------------------------------- the board
cat > "$D/PROJECT_STATE.json" <<EOF
{
  "schema": 1,
  "project": "$P",
  "updated": "$(date -u +%Y-%m-%d)",
  "note": "The board. TODO.md is generated from this file; edit here, never there.",
  "plan": "$P/RESEARCH_PLAN.md",
  "models": "${MODELS:-none}",
  "people": [],
  "key_facts": {},
  "decisions_open": [],
  "decisions_closed": [],
  "chores": [
    {
      "id": "C1",
      "subject": "Reconcile the board with the work: close what is done, claim what is under way, note decisions",
      "how": "python3 $P/scripts/state.py check, then fix each warning it prints; regenerate TODO.md",
      "cadence_days": 3,
      "last_run": null,
      "owner": null
    },
    {
      "id": "C2",
      "subject": "Housekeeping sweep: bring every durable record back into agreement with reality",
      "skill": "$P/.claude/skills/housekeeping/SKILL.md",
      "cadence_days": 7,
      "last_run": null,
      "owner": null
    }
  ],
  "tasks": [
    {
      "id": "T1",
      "subject": "Fill in RESEARCH_PLAN.md",
      "detail": "Everything else on this board should be justifiable by the plan.",
      "status": "pending",
      "owner": null,
      "blockedBy": [],
      "notes": []
    }
  ]
}
EOF

cat > "$D/logs/README.md" <<EOF
# logs

One log per piece of work, opened **before** the work starts.

\`\`\`
YYYYMMDDx_Topic_In_Title_Case.md
\`\`\`

\`x\` is a per-day letter: a, b, c … Past \`z\`, keep \`z\` as a prefix and append a second letter
(\`za\`, \`zb\` …), which stays sort-stable where \`aa\` would not.

## Required header

\`\`\`markdown
# Title

**Date:** September 25, 2026
**Author:** <name>
**Status:** in progress | complete | abandoned
**Task:** <board id> | none

---
\`\`\`

Free prose below. \`python3 ../scripts/check_log.py <file>\` validates it, and the commit hook runs
it on staged logs.
EOF

# ---------------------------------------------------------------- the project's scripts
# NO `from __future__ import annotations` in anything generated here. The project's own
# documents tell a user to run `python3 <script>`, and the system python3 on some machines is
# 3.6, where that import is a SyntaxError. A scaffold that only runs under the author's
# interpreter is not a scaffold, and the failure lands on the first command a project's own
# documents tell a user to run.
cat > "$D/scripts/state.py" <<'PYEOF'
#!/usr/bin/env python3
"""The board: read PROJECT_STATE.json, answer what is next, validate it, and change a task's status.

visibility: public

The board is the single source. TODO.md is a VIEW of it, regenerated by todo.py, which is why this
file refuses to be the second place a task is written down.

A TASK IS DONE WHEN A LOG SAYS WHAT WAS DONE. `set <id> completed` refuses unless some log's
`**Task:**` header names the task, and `check` reports a completed task that no log names. Closing
without one is possible, never silent: `--force` writes CLOSED WITHOUT A LOG into the task's notes,
and `check` accepts that note. These are two of the four "no work without a log" layers in
`create-project-agent` Step 10.

    python3 scripts/state.py                    # what is next
    python3 scripts/state.py check              # validate the board
    python3 scripts/state.py set T3 in_progress
    python3 scripts/state.py set T3 completed   # refused unless a log names T3
    python3 scripts/state.py note T3 "what someone picking this up needs"
    python3 scripts/state.py chores             # the recurring chores, and which are due
    python3 scripts/state.py ran C1             # record that a chore was done today

A BOARD THAT FALLS BEHIND IS TRUSTED ANYWAY, which makes it worse than none. Nothing updates it on
its own, so `check` also WARNS (without failing) on the signs that it has fallen behind the work: a
log that says complete for a task that is not; a task in progress with no log, or none for
STALE_DAYS; a board committed later than its own `updated` stamp (edited by hand, or saved and left
uncommitted); a chore overdue or never run. Chores are recurring work: a task closes, a chore
returns, so only when it was last done carries information.
"""
import json, re, subprocess, sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "PROJECT_STATE.json"
# The five statuses, and they are a CONTRACT rather than this script's preference: the realised
# project boards use exactly these, `create-project-agent` Step 6 specifies them, and a board that
# invents its own cannot be moved between the two. `done` is the word people reach for and is NOT a
# status. Neither is `open` -- a task nobody has started is `pending`.
STATUSES = ("pending", "in_progress", "completed", "blocked", "abandoned")
UNFINISHED = ("pending", "in_progress", "blocked")
TASK_FIELD = re.compile(r"^\*\*Task:\*\*\s*(.+)$")
STATUS_FIELD = re.compile(r"^\*\*Status:\*\*\s*(.+)$")
FORCED = "CLOSED WITHOUT A LOG"
STALE_DAYS = 14


def log_records():
    """[(task id, log path, log status, log date)] from each log's header.

    Reads this project's logs/ and every one-level <area>/logs/, and only the first 20 lines of
    each log: bounded by construction, never a walk of the tree. The date is the filename's
    YYYYMMDD prefix, or None.
    """
    out = []
    for d in [ROOT / "logs"] + sorted(p / "logs" for p in ROOT.iterdir() if p.is_dir()):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name == "README.md":
                continue
            try:
                head = f.read_text(errors="replace").splitlines()[:20]
            except OSError:
                continue
            task = status = None
            for ln in head:
                m, s = TASK_FIELD.match(ln.strip()), STATUS_FIELD.match(ln.strip())
                if m:
                    task = m.group(1).strip()
                if s:
                    status = s.group(1).strip().lower()
            if not task or task.lower() in ("none", "-"):
                continue
            try:
                day = datetime.strptime(f.name[:8], "%Y%m%d").date()
            except ValueError:
                day = None
            out.append((task.lstrip("#").split()[0], str(f.relative_to(ROOT)), status or "", day))
    return out


def logs_by_task():
    """{task id: [log paths]}, from the `**Task:**` line in each log's header."""
    out = {}
    for tid, path, _status, _day in log_records():
        out.setdefault(tid, []).append(path)
    return out


def chore_due(c, today=None):
    """(due, how stale) for one chore: never run is due; otherwise due once cadence_days have passed."""
    today = today or date.today()
    last = c.get("last_run")
    if not last:
        return True, "never run"
    try:
        age = (today - datetime.strptime(last, "%Y-%m-%d").date()).days
    except ValueError:
        return True, "last_run %r is not a date" % last
    return age >= int(c.get("cadence_days") or 0), "%d day(s) since %s" % (age, last)


def warnings(d):
    """The signs that the board has fallen behind the work. Reported, never failing."""
    out = []
    tasks = {t.get("id"): t for t in d.get("tasks", [])}
    records = log_records()
    newest = {}
    for tid, path, status, day in records:
        t = tasks.get(tid)
        if t and status == "complete" and t.get("status") not in ("completed", "abandoned"):
            out.append("%s says complete, but task %s is %s -- close it: state.py set %s completed"
                       % (path, tid, t.get("status"), tid))
        if day and (tid not in newest or day > newest[tid]):
            newest[tid] = day
    for tid, t in tasks.items():
        if t.get("status") != "in_progress":
            continue
        if tid not in newest and tid not in {r[0] for r in records}:
            out.append("task %s is in progress and no log names it -- open one with **Task:** %s" % (tid, tid))
        elif tid in newest and (date.today() - newest[tid]).days > STALE_DAYS:
            out.append("task %s is in progress, but its newest log is %d days old -- still under way?"
                       % (tid, (date.today() - newest[tid]).days))
    try:
        ct = subprocess.check_output(
            ["git", "log", "-1", "--format=%ct", "--", BOARD.name], cwd=str(ROOT),
            stderr=subprocess.DEVNULL, universal_newlines=True).strip()
        # UTC on both sides: save() stamps `updated` in UTC, so a local commit date near midnight
        # would read as a day apart from a stamp written the same minute.
        committed = datetime.utcfromtimestamp(int(ct)).strftime("%Y-%m-%d") if ct else ""
    except (OSError, ValueError, subprocess.CalledProcessError):
        committed = ""
    stamp = str(d.get("updated", ""))[:10]
    if committed and stamp and committed > stamp:
        out.append("%s was committed on %s but its `updated` stamp says %s -- it was edited by hand or "
                   "saved and left uncommitted; change it with state.py so the stamp stays true"
                   % (BOARD.name, committed, stamp))
    for c in d.get("chores", []):
        due, why = chore_due(c)
        if due:
            out.append("chore %s is due (%s, every %s day(s)): %s" % (c.get("id"), why, c.get("cadence_days"),
                                                                   c.get("subject", "")))
    return out


def ready(t, idx):
    """Ready means pending AND every blocker completed.

    This is the whole point of `blockedBy`: without it `next` can only answer "what is open", which
    is a weaker question and pushes the real dependency into prose inside a note, where nothing can
    read it.
    """
    return t.get("status") == "pending" and all(
        idx.get(b, {}).get("status") == "completed" for b in t.get("blockedBy", []))


def load():
    try:
        return json.loads(BOARD.read_text())
    except FileNotFoundError:
        sys.exit("no %s — is this a wrapped project repo?" % BOARD.name)
    except ValueError as e:
        sys.exit("%s is not valid JSON: %s" % (BOARD.name, e))


def check(d):
    problems = []
    for k in ("schema", "project", "tasks"):
        if k not in d:
            problems.append("missing top-level key %r" % k)
    seen = set()
    for t in d.get("tasks", []):
        tid = t.get("id")
        if not tid:
            problems.append("a task has no id")
        elif tid in seen:
            problems.append("duplicate task id %r" % tid)
        seen.add(tid)
        if t.get("status") not in STATUSES:
            problems.append("task %s has status %r -- must be one of %s"
                            % (tid, t.get("status"), ", ".join(STATUSES)))
    idx = {t.get("id"): t for t in d.get("tasks", [])}
    named = logs_by_task()
    for t in d.get("tasks", []):
        tid = t.get("id")
        if (t.get("status") == "completed" and not named.get(tid)
                and not any(FORCED in n for n in t.get("notes", []))):
            problems.append("task %s is completed but no log names it -- `**Task:** %s` appears in none"
                            % (tid, tid))
        for b in t.get("blockedBy", []):
            if b not in idx:
                problems.append("task %s is blockedBy %r, which is not a task" % (tid, b))
            elif t.get("status") == "completed" and idx[b].get("status") != "completed":
                problems.append("task %s is completed but still blockedBy %s, which is not" % (tid, b))
    # chores: recurring work, validated like tasks, never closed
    cids = set()
    for c in d.get("chores", []):
        cid = c.get("id")
        if not cid:
            problems.append("a chore has no id")
        elif cid in cids or cid in idx:
            problems.append("chore id %r is used twice" % cid)
        cids.add(cid)
        cad = c.get("cadence_days")
        if not isinstance(cad, int) or cad < 1:
            problems.append("chore %s has cadence_days %r -- must be a whole number of days, 1 or more" % (cid, cad))
        last = c.get("last_run")
        if last is not None:
            try:
                datetime.strptime(str(last), "%Y-%m-%d")
            except ValueError:
                problems.append("chore %s has last_run %r -- must be YYYY-MM-DD or null" % (cid, last))
    # dependency cycles: a board that can deadlock itself should say so rather than hang `next`
    colour = {}

    def walk(tid, trail):
        if colour.get(tid) == "done":
            return
        if colour.get(tid) == "open":
            problems.append("dependency cycle: %s" % " -> ".join(trail + [tid]))
            return
        colour[tid] = "open"
        for b in idx.get(tid, {}).get("blockedBy", []):
            if b in idx:
                walk(b, trail + [tid])
        colour[tid] = "done"

    for t in d.get("tasks", []):
        walk(t.get("id"), [])
    return problems


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "next"
    d = load()
    if cmd == "check":
        p = check(d)
        for w in warnings(d):
            print("  [warn] " + w)
        if p:
            print("\n".join("  - " + x for x in p)); return 1
        print("board ok: %d task(s), %d chore(s), project %s"
              % (len(d.get("tasks", [])), len(d.get("chores", [])), d.get("project")))
        return 0
    if cmd == "chores":
        for c in d.get("chores", []):
            due, why = chore_due(c)
            print("  %s %-4s every %sd, %s: %s%s" % ("DUE" if due else "ok ", c.get("id"), c.get("cadence_days"),
                                                    why, c.get("subject", ""),
                                                    ("\n         how: " + (c.get("how") or c.get("skill"))) if (c.get("how") or c.get("skill")) else ""))
        return 0
    if cmd == "ran" and len(sys.argv) > 2:
        c = {x.get("id"): x for x in d.get("chores", [])}.get(sys.argv[2])
        if c is None:
            sys.exit("no chore %s" % sys.argv[2])
        old = c.get("last_run") or "never"
        c["last_run"] = date.today().strftime("%Y-%m-%d")
        save(d)
        print("  %s last_run %s -> %s   (regenerate the view: python3 %s/scripts/todo.py)"
              % (sys.argv[2], old, c["last_run"], ROOT.name))
        return 0
    if cmd == "next":
        idx = {t.get("id"): t for t in d.get("tasks", [])}
        running = [t for t in d.get("tasks", []) if t.get("status") == "in_progress"]
        nxt = running + [t for t in d.get("tasks", []) if ready(t, idx)]
        if not nxt:
            stuck = [t for t in d.get("tasks", []) if t.get("status") in UNFINISHED]
            if stuck:
                print("nothing READY -- %d unfinished task(s), each waiting on a blocker." % len(stuck))
                for t in stuck[:5]:
                    print("   %s  %s   blockedBy: %s"
                          % (t.get("id"), t.get("subject", ""), ", ".join(t.get("blockedBy", [])) or "-"))
                return 0
            print("nothing open. Add a task to %s." % BOARD.name); return 0
        t = nxt[0]
        print("%s  %s" % (t["id"], t.get("subject", "")))
        if t.get("detail"): print("   %s" % t["detail"])
        return 0
    if cmd == "set":
        return set_status(d, sys.argv[2:])
    if cmd == "note" and len(sys.argv) > 3:
        t = {x.get("id"): x for x in d.get("tasks", [])}.get(sys.argv[2])
        if t is None:
            sys.exit("no task %s" % sys.argv[2])
        t.setdefault("notes", []).append("%s %s" % (datetime.now().strftime("%Y-%m-%d"), " ".join(sys.argv[3:])))
        save(d)
        print("  %s note added" % sys.argv[2])
        return 0
    sys.exit("usage: state.py [next | check | set <id> <status> [--force] | note <id> <text> | chores | ran <chore id>]")


def save(d):
    d["updated"] = datetime.utcnow().strftime("%Y-%m-%d")
    BOARD.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def set_status(d, args):
    if len(args) < 2:
        sys.exit("usage: state.py set <id> <status> [--force]")
    tid, st, forced = args[0], args[1], "--force" in args[2:]
    if st not in STATUSES:
        sys.exit("status must be one of %s" % ", ".join(STATUSES))
    t = {x.get("id"): x for x in d.get("tasks", [])}.get(tid)
    if t is None:
        sys.exit("no task %s" % tid)
    has_log = logs_by_task().get(tid)
    hint = "logs/%sa_Topic_In_Title_Case.md" % datetime.now().strftime("%Y%m%d")
    if st == "completed" and not has_log and not forced:
        print("  REFUSED: no log names task %s.\n"
              "  A task is done when a reader can check what was done. Write the log first:\n"
              "    write   %s/%s\n"
              "    header  **Task:** %s\n"
              "  If this task genuinely produced no narrative, re-run with --force; the board\n"
              "  will record that it was closed without one." % (tid, ROOT.name, hint, tid))
        return 1
    if st == "in_progress" and not has_log:
        print("  [note] no log names task %s yet. Open one now: a log written along the way records\n"
              "         what was tried, one written afterwards only the conclusion. %s/%s"
              % (tid, ROOT.name, hint))
    old = t.get("status")
    t["status"] = st
    if st == "completed" and not has_log and forced:
        t.setdefault("notes", []).append("%s %s (--force): no log names this task."
                                         % (datetime.utcnow().strftime("%Y-%m-%d"), FORCED))
        print("  [warn] closed with no log, and the board now says so.")
    save(d)
    print("  %s %s -> %s   (regenerate the view: python3 %s/scripts/todo.py)" % (tid, old, st, ROOT.name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF

cat > "$D/scripts/todo.py" <<'PYEOF'
#!/usr/bin/env python3
"""Regenerate TODO.md from the board. TODO.md is a VIEW; the board is the source.

visibility: public
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "PROJECT_STATE.json"
OUT = ROOT / "TODO.md"
CMD = "python3 %s/scripts/todo.py" % ROOT.name


def render(d):
    L = ["<!-- GENERATED FILE. Do not edit. Regenerate: %s -->" % CMD, "",
         "# %s — TODO" % d.get("project", "project"), ""]
    by = {}
    for t in d.get("tasks", []):
        by.setdefault(t.get("status", "pending"), []).append(t)
    for status, head in (("in_progress", "In progress"), ("blocked", "Blocked"),
                         ("pending", "Open"), ("completed", "Done"), ("abandoned", "Abandoned")):
        rows = by.get(status, [])
        if not rows:
            continue
        L += ["## %s" % head, ""]
        for t in rows:
            mark = "x" if status == "completed" else " "
            owner = (" — %s" % t["owner"]) if t.get("owner") else ""
            blockers = t.get("blockedBy", [])
            waits = ("  *(waits on %s)*" % ", ".join(blockers)) if blockers else ""
            L.append("- [%s] **%s** %s%s%s"
                     % (mark, t.get("id", "?"), t.get("subject", ""), owner, waits))
        L.append("")
    # Chores are listed with their cadence and last run, NOT with whether they are due: a generated
    # view must not change with today's date, or `--check` would call it stale every morning.
    # What is due is printed at session start and by `state.py chores`.
    if d.get("chores"):
        L += ["## Chores (recurring)", ""]
        for c in d["chores"]:
            L.append("- **%s** every %s day(s), last run %s: %s"
                     % (c.get("id", "?"), c.get("cadence_days"), c.get("last_run") or "never",
                        c.get("subject", "")))
        L.append("")
    return "\n".join(L).rstrip() + "\n"


def main():
    d = json.loads(BOARD.read_text())
    new = render(d)
    if "--check" in sys.argv:
        cur = OUT.read_text() if OUT.exists() else ""
        if cur != new:
            print("TODO.md is stale — regenerate with: %s" % CMD); return 1
        print("TODO.md is current"); return 0
    OUT.write_text(new)
    print("wrote %s" % OUT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF

cat > "$D/scripts/check_log.py" <<'PYEOF'
#!/usr/bin/env python3
"""Validate a project log: its filename, its header, and that it says something.

visibility: public
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEM = re.compile(r"^\d{8}[a-z]{1,3}_[A-Za-z0-9][A-Za-z0-9_]*\.md$")
NEED = ("**Date:**", "**Author:**", "**Status:**", "**Task:**")
STATUS = ("in progress", "complete", "abandoned")


def check(p: Path):
    bad = []
    if not STEM.match(p.name):
        bad.append("filename must be YYYYMMDDx_Topic_In_Title_Case.md")
    text = p.read_text(errors="replace")
    head = text.split("---", 1)[0]
    for k in NEED:
        if k not in head:
            bad.append("header missing %s" % k)
    m = re.search(r"\*\*Status:\*\*\s*(.+)", head)
    if m and m.group(1).strip().lower() not in STATUS:
        bad.append("Status must be one of: %s" % ", ".join(STATUS))
    if not text.lstrip().startswith("# "):
        bad.append("must open with a `# Title` line")
    body = text.split("---", 1)[1] if "---" in text else ""
    if len(body.strip()) < 40:
        bad.append("no body — a log with a header and nothing under it records nothing")
    return bad


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    files = [Path(a) for a in args] if args else sorted((ROOT / "logs").glob("2*.md"))
    rc = 0
    for f in files:
        bad = check(f)
        if bad:
            rc = 1
            print("✘ %s" % f.name)
            for b in bad:
                print("    - %s" % b)
    if rc == 0:
        print("✔ %d log(s) conform" % len(files))
    return rc


if __name__ == "__main__":
    sys.exit(main())
PYEOF

cat > "$D/scripts/check_setup.py" <<'PYEOF'
#!/usr/bin/env python3
"""Is this clone wired? One command instead of remembering four.

visibility: public

It DERIVES what it expects -- it enumerates the hooks this project actually has rather than
hardcoding their names, because a checker that hardcodes one name says nothing when a second
hook goes missing.
"""
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent      # the project folder
REPO = ROOT.parent
OK, BAD = "  ok  ", " FAIL "


def run(*a):
    try:
        # stdout=PIPE + universal_newlines, not capture_output=True + text=True: both of those
        # are 3.7+, and this script is run with whatever python3 the user has.
        r = subprocess.run(a, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=15)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def rows():
    out = []
    rc, top = run("git", "rev-parse", "--show-toplevel")
    out.append(("Repository", rc == 0, top or "not a git repository", None))

    rc, hp = run("git", "config", "--get", "core.hooksPath")
    want = "%s/.githooks" % ROOT.name
    out.append(("Git hooks", hp == want, hp or "unset",
                "git config core.hooksPath %s" % want))

    board = ROOT / "PROJECT_STATE.json"
    ok = board.is_file()
    if ok:
        try:
            json.loads(board.read_text())
        except ValueError:
            ok = False
    out.append(("Board", ok, board.name, "fix %s" % board.name))

    # DERIVED: every hook this project ships must be registered in the repo's settings.
    settings = REPO / ".claude" / "settings.json"
    hooks = sorted(p.name for p in (ROOT / ".claude" / "hooks").glob("*.py"))
    reg = settings.read_text() if settings.is_file() else ""
    missing = [h for h in hooks if h not in reg]
    out.append(("Agent hooks", not missing,
                "%d registered" % (len(hooks) - len(missing)) if hooks else "none to register",
                "register %s in .claude/settings.json" % ", ".join(missing) if missing else None))

    rc, _ = run("python3", "%s/scripts/check_log.py" % ROOT.name)
    out.append(("Logs", rc == 0, "conform" if rc == 0 else "see check_log.py", None))

    # The adopted harness (templates/project_harness/, create-project-agent Step 9b). Each row
    # appears only once its component is here, so a project that has not adopted it is unaffected.
    if (ROOT / "scripts" / "whoami.py").is_file():
        rc, who = run("python3", "%s/scripts/whoami.py" % ROOT.name)
        out.append(("Identity", rc == 0, who if rc == 0 else "unresolved",
                    "echo <your roster id> > %s/.me   (and be on the board's people list)" % ROOT.name))
    bucket_dir = ROOT / ".claude_memory"
    if bucket_dir.is_dir():
        # The harness keys memory by the clone's PHYSICAL path with '/' as '-' (setup_memory.sh).
        key = os.path.realpath(str(REPO)).replace("/", "-")
        harness = Path.home() / ".claude" / "projects" / key / "memory"
        wired = harness.is_symlink() and os.path.realpath(str(harness)) == os.path.realpath(str(bucket_dir))
        out.append(("Memory bucket", wired, "wired" if wired else "not wired to %s/.claude_memory" % ROOT.name,
                    "bash %s/scripts/setup_memory.sh --wire" % ROOT.name))
        if (ROOT / "scripts" / "check_memory.py").is_file():
            rc, _ = run("python3", "%s/scripts/check_memory.py" % ROOT.name)
            out.append(("Memories", rc == 0, "valid" if rc == 0 else "see check_memory.py", None))
    inventory = ROOT / "REGISTRATIONS.md"
    if inventory.is_file():
        text = inventory.read_text()
        unlisted = [h for h in hooks if h not in text]
        out.append(("Registrations", not unlisted,
                    "every hook inventoried" if not unlisted else "not in REGISTRATIONS.md: %s" % ", ".join(unlisted),
                    "add them to %s/REGISTRATIONS.md" % ROOT.name if unlisted else None))
    return out


def main():
    print("%s setup — %s\n" % (ROOT.name, REPO))
    bad = 0
    for name, ok, detail, fix in rows():
        print("  [%s] %-14s %s" % (OK if ok else BAD, name, detail))
        if not ok:
            bad += 1
            if fix:
                print("                        -> %s" % fix)
    print()
    if bad:
        print("%d row(s) need attention." % bad)
        return 1
    print("Every row ok. Next: python3 %s/scripts/state.py next" % ROOT.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF
chmod +x "$D/scripts/"*.py

# ---------------------------------------------------------------- the agent layer
cat > "$D/.claude/hooks/session-start.py" <<'PYEOF'
#!/usr/bin/env python3
"""Print this project's board at session start, so a session opens knowing where it is.

visibility: public
"""
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]          # the project folder
BOARD = ROOT / "PROJECT_STATE.json"


def main():
    try:
        d = json.loads(BOARD.read_text())
    except (OSError, ValueError):
        return 0                                     # never block a session on the board
    lines = ["%s — project board" % d.get("project", ROOT.name)]
    if d.get("models") and d["models"] != "none":
        lines.append("  models wrapped: %s" % d["models"])
    tasks = d.get("tasks", [])
    idx = {t.get("id"): t for t in tasks}
    unfinished = [t for t in tasks if t.get("status") in ("pending", "in_progress", "blocked")]
    nxt = [t for t in tasks if t.get("status") == "in_progress"] + [
        t for t in tasks
        if t.get("status") == "pending"
        and all(idx.get(b, {}).get("status") == "completed" for b in t.get("blockedBy", []))]
    lines.append("  %d task(s), %d unfinished, %d ready" % (len(tasks), len(unfinished), len(nxt)))
    if nxt:
        t = nxt[0]
        lines.append("  NEXT: %s  %s" % (t.get("id", "?"), t.get("subject", "")))
    # What has fallen behind, from the board's own `warnings` so the two cannot disagree. Due chores
    # are named; the other drift signs are counted, with the command that lists them.
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import state
        warns = state.warnings(d)
        due = ["%s (%s)" % (c.get("id"), state.chore_due(c)[1]) for c in d.get("chores", []) if state.chore_due(c)[0]]
        if due:
            lines.append("  CHORES DUE: %s -- python3 %s/scripts/state.py chores" % (", ".join(due), ROOT.name))
        other = len([w for w in warns if not w.startswith("chore ")])
        if other:
            lines.append("  BOARD BEHIND THE WORK: %d sign(s) -- python3 %s/scripts/state.py check"
                         % (other, ROOT.name))
    except Exception:
        pass                                         # a hook must never break a session
    lines.append("  plan: %s   loop: %s/CLAUDE.md" % (d.get("plan", "RESEARCH_PLAN.md"), ROOT.name))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF

cat > "$D/.githooks/pre-commit" <<HOOKEOF
#!/bin/bash
# visibility: public
#
# BOTH HALVES RUN. \`core.hooksPath\` is repository-wide and single-valued, so pointing it here would
# REPLACE the repository root's \`.githooks/\` for this clone. It does not, because the last step of
# this script CALLS the root hook. So a commit gets this project's checks AND the framework's.
#
# Do NOT \`git config --unset core.hooksPath\` to "get the framework checks back": that silences the
# project checks below and changes nothing about the framework's.
set -u
ROOT="\$(git rev-parse --show-toplevel)"
P="$P"
rc=0

staged() { git diff --cached --name-only --diff-filter=ACM; }

# --- staged project logs must conform -------------------------------------------------------
LOGS=\$(staged | grep -E "^\$P/logs/2.*\.md\$" || true)
if [ -n "\$LOGS" ]; then
    if ! python3 "\$ROOT/\$P/scripts/check_log.py" \$LOGS; then
        echo "pre-commit: a staged log does not conform (see above)." >&2
        rc=1
    fi
fi

# --- the board must stay valid, and TODO.md is generated from it -----------------------------
if staged | grep -q "^\$P/PROJECT_STATE.json\$"; then
    python3 "\$ROOT/\$P/scripts/state.py" check || rc=1
    if ! python3 "\$ROOT/\$P/scripts/todo.py" --check >/dev/null 2>&1; then
        echo "  [warn] TODO.md is stale — regenerate: python3 \$P/scripts/todo.py" >&2
    fi
fi

# --- a staged log can run ahead of its board: show what has fallen behind, never block ---------
if [ -n "\$LOGS" ] && ! staged | grep -q "^\$P/PROJECT_STATE.json\$"; then
    python3 "\$ROOT/\$P/scripts/state.py" check | grep -F '[warn]' >&2 || true
fi

# --- TODO.md is GENERATED --------------------------------------------------------------------
if staged | grep -q "^\$P/TODO.md\$" && ! staged | grep -q "^\$P/PROJECT_STATE.json\$"; then
    echo "  [warn] TODO.md is staged without the board. It is GENERATED; a hand edit is overwritten." >&2
fi

# --- the framework's own checks, chained ------------------------------------------------------
# Safe because every framework check is gated on a framework path, so a commit touching only
# \$P/ passes it silently. What DOES still fire is its ungated oversized-blob guard, which this
# project wants anyway: a host rejects a large file at PUSH, when the commit already exists.
if [ -x "\$ROOT/.githooks/pre-commit" ]; then
    "\$ROOT/.githooks/pre-commit" || rc=1
fi

exit \$rc
HOOKEOF

cat > "$D/.githooks/commit-msg" <<'HOOKEOF'
#!/bin/bash
# visibility: public
#
# Chains the framework's commit-msg rather than duplicating its rules, so the framework's copy
# stays authoritative and this file cannot drift from it.
set -u
ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$ROOT/.githooks/commit-msg" ]; then
    exec "$ROOT/.githooks/commit-msg" "$1"
fi
exit 0
HOOKEOF
chmod +x "$D/.githooks/pre-commit" "$D/.githooks/commit-msg" "$D/.claude/hooks/session-start.py"

# ---------------------------------------------------------------- register the project's hooks
python3 - "$DEST" "$P" <<'PYEOF'
import json, sys, pathlib
dest, p = pathlib.Path(sys.argv[1]), sys.argv[2]
f = dest / ".claude" / "settings.json"
f.parent.mkdir(parents=True, exist_ok=True)
try:
    d = json.loads(f.read_text())
except (OSError, ValueError):
    d = {}
hooks = d.setdefault("hooks", {})
entry = {"type": "command",
         "command": 'python3 "${CLAUDE_PROJECT_DIR}/%s/.claude/hooks/session-start.py"' % p}
groups = hooks.setdefault("SessionStart", [])
if not any(h.get("command") == entry["command"] for g in groups for h in g.get("hooks", [])):
    groups.append({"hooks": [entry]})
f.write_text(json.dumps(d, indent=2) + "\n")
print("  registered %s/.claude/hooks/session-start.py in .claude/settings.json" % p)
PYEOF

# ---------------------------------------------------------------- generate TODO.md
python3 "$D/scripts/todo.py" >/dev/null 2>&1 || true
