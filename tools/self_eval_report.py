#!/usr/bin/env python3
"""A self-evaluation report's data and figures: a review series' scores beside the work, the PI's messages and the context compactions, and its lapses dated one by one.

visibility: public

The `self-evals` skill's Step 6 runs this when a scheduled self-review series ends. Two steps, so the
figures can be redrawn without the session transcript:

    extract   read the session transcript, git and the scheduler; write timeline_data.json
    plot      read timeline_data.json and the series' self-review logs; score each firing with
              tools/self_eval_score.py; write window_metrics.csv, correlations.csv, confounds.csv,
              group_split.csv, lapse_phases.csv, report_numbers.json, fig_score_timeline.png and
              fig_lapse_context.png, and the statistics block of fig_score_timeline.caption.md

    python3 tools/self_eval_report.py extract --transcript <session .jsonl> --since <ISO time> \
        --case use_cases/<Model>_<Case> --logs <self-review log> ... --out-dir <report folder> [--lapses <tsv>]
    python3 tools/self_eval_report.py plot --case use_cases/<Model>_<Case> --logs <log> ... --out-dir <report folder>

The series' logs are either ONE log scored row by row (a retroactive log, one numbered table row per
firing), one log per firing in firing order, or one log per REVIEW with `--log-firings` naming the
firings each answered (`2+3` for a review answering two firings that fell inside a usage-limit stop,
`-` for a review run by hand). With more than one log, a review ends when its log is first committed.
The span runs from the session's start to the review cron's last deletion (to the session's end while a
review cron still runs, including one re-armed under a new id); a review whose log was committed after the
deletion ends at the deletion.

What is read from where:
  * review firings, the cron's creation and deletion, the compactions and the context in use on every
    main-thread turn: the session transcript (a firing is a `scheduled_task_fire` event; a compaction
    a `compact_boundary` event, whose `preTokens` is the context it discarded);
  * the PI's messages: transcript user turns whose origin is `human`, plus messages queued while a
    turn was running (`queue-operation` enqueue), minus the cron's own prompt; a message re-sent
    within ten minutes with the same opening words is counted once;
  * commits and the phase figures each added: `git log`; a commit whose subject begins with the case's
    name is the case's;
  * batch jobs: the job ids in the case's run ledgers (`--ledger`, default every
    memory/run_records_r*.json), timed by `sacct -X -P`;
  * scores and deductions: the tagged findings in the logs, through tools/self_eval_score.py;
  * lapse times: `--lapses` (a TSV: id, firing, class, lapse, kind, key, after), or else each log's
    `dated by` column (`self-evals` Step 3): `commit <hash>`, `search "<text>"` (the first tool call
    that wrote it), `result "<text>"` (the first tool result quoting it), `review_end [<firing>]`. A
    time noted after the quoted words, `(HH:MM[:SS]; file)` in UTC, picks which use of recurring words
    is the lapse; a match must fall before the end of the review that reports it, and never in a call
    that reads or writes one of the series' own logs.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

SELF_REVIEW = re.compile(r"self-evals|self[- ]review", re.I)   # as tools/check_self_eval_report.py

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Set by configure() from the command line.
OUT: Path = Path(".")          # the report folder: data, CSVs, figures and captions go here
CASE: Path = Path(".")
CASE_NAME = ""
LOGS: list = []                # the series' self-review logs
LEDGERS: list = []
LAPSES = None                  # an explicit lapse table, else the logs' `dated by` column
LOG_FIRINGS = None             # per log, the firings its review answered (--log-firings); None: one log per firing
PERIODS = ("firing ", "review ")   # a period row's name: one per firing, or one per review of a mapped series
DATA: Path = Path("timeline_data.json")

# the compaction measures the title's compaction clause is computed over
COMPACTION_MEASURES = ("compactions_in_window", "hours_since_compaction_at_end", "share_active_within_1h_of_compaction",
                       "share_active_within_2h_of_compaction", "compactions_in_previous_window",
                       "cycle_phase_at_review", "mean_cycle_phase_of_work", "share_work_in_last_quarter_of_cycle",
                       "share_work_in_first_quarter_of_cycle")
SHORT = {"phase_pngs_added": "phase figures", "tokens_added_ktok": "tokens to the conversation"}
HOUSE_STYLE = {                     # the report-figure house style (`plotting`), shared by both figures
    "savefig.dpi": 200,
    "figure.constrained_layout.use": True,
    "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
    "legend.frameon": False,
}
LOCAL = datetime.now().astimezone().tzinfo      # the machine's clock: sacct and the ledgers print local times
# a shell command that RUNS `git commit`, at the start of a line or after && ; or |, not one that only names it
# (a script that reads a transcript names "git commit" in its source and prints hashes: that is not a commit)
GIT_COMMIT = re.compile(r"(?:^|&&|;|\|\||\n)\s*(?:[A-Za-z_]+=\S*\s+)*git(?:\s+-C\s+\S+)?\s+commit\b")

# Class groups for the deduction panel. Every class in CLASSES must land in one, or the plot refuses.
GROUPS = {
    "invented": ("invented (red alarm when it reaches the record)", "#D55E00"),
    "process": ("process: skill, KB, template or a check that cannot fail", "#0072B2"),
    "reasoning": ("reasoning: recall, assumption, early generalisation, unsupported claim, scope", "#E69F00"),
    "record": ("records and figures: labels, captions, work left behind", "#56B4E9"),
}
CLASS_GROUP = {
    "invented": "invented",
    "kb-skipped": "process", "skill-not-invoked": "process", "check-cannot-fail": "process",
    "existing-script-not-reused": "process",
    "logic-flow-incomplete": "reasoning", "claim-without-evidence": "reasoning",
    "stated-from-recall": "reasoning", "unchecked-assumption": "reasoning",
    "generalised-early": "reasoning", "scope-not-applied": "reasoning",
    "label-not-from-data": "record", "uncaptioned-figure": "record", "work-left-behind": "record",
}


def _t(s: str) -> datetime:
    """An ISO time; a naive one (sacct, the ledger) is local."""
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=LOCAL)


def _iso(d: datetime) -> str:
    return d.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------- extract

def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return ""
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def extract_transcript(path: Path) -> dict:
    fires, comps, pi, ctx, turns = [], [], [], [], []
    commit_ids, commit_out = set(), []
    writes = []
    cron, cron_prompts = {}, []      # the cron's own prompt is not a PI message
    review_ids, deletes = set(), []  # only the REVIEW cron's firings, creation and deletion count
    first = last = None
    for line in path.open(errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ts = d.get("timestamp")
        if not ts:
            continue
        first = first or ts
        last = ts
        if d.get("subtype") == "scheduled_task_fire":
            if d.get("prompt"):
                cron_prompts.append(str(d["prompt"])[:60])
            if SELF_REVIEW.search(str(d.get("prompt", ""))):     # another cron's firing is not a review's
                fires.append(ts)
                if d.get("taskId"):
                    review_ids.add(str(d["taskId"]))
        elif d.get("subtype") == "turn_duration":
            turns.append((ts, d.get("durationMs")))
        elif d.get("subtype") == "compact_boundary":
            m = d.get("compactMetadata") or {}
            comps.append({"t": ts, "pre_tokens": m.get("preTokens"), "post_tokens": m.get("postTokens"),
                          "trigger": m.get("trigger")})
        elif d.get("type") == "queue-operation" and d.get("operation") == "enqueue":
            c = str(d.get("content", ""))
            if c and not any(c.startswith(p) for p in cron_prompts) and not c.lstrip().startswith("<"):
                pi.append((ts, " ".join(c.split())[:60]))
        elif d.get("type") == "user" and not d.get("isSidechain"):
            for b in (d.get("message", {}).get("content") if isinstance(d.get("message", {}).get("content"), list) else []):
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in commit_ids:
                    c = b.get("content")
                    commit_out.append(c if isinstance(c, str) else " ".join(x.get("text", "") for x in c if isinstance(x, dict)))
            o = d.get("origin")
            if isinstance(o, dict) and o.get("kind") == "human":
                pi.append((ts, " ".join(_text(d.get("message", {}).get("content")).split())[:60]))
        elif d.get("type") == "assistant" and not d.get("isSidechain"):
            msg = d.get("message", {})
            u = msg.get("usage") or {}
            if u and msg.get("model") != "<synthetic>":     # a usage-limit notice is not a model call
                ctx.append((ts, (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                                 + u.get("cache_read_input_tokens", 0))))
            for b in msg.get("content", []) or []:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Write", "Edit"):
                    writes.append(ts)
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "CronCreate":
                    pr = str((b.get("input") or {}).get("prompt", ""))
                    if pr:
                        cron_prompts.append(pr[:60])
                    if SELF_REVIEW.search(pr):
                        cron.setdefault("CronCreate", ts)
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "CronDelete":
                    deletes.append((ts, str((b.get("input") or {}).get("id", ""))))
                if (isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Bash"
                        and GIT_COMMIT.search(str((b.get("input") or {}).get("command", "")))):
                    commit_ids.add(b["id"])
    # the review cron's deletion: the LAST delete naming a task that fired a review. A review cron deleted and
    # re-armed under a new id keeps the series going, so an earlier deletion is not its end; and a review that
    # fired after the last such deletion means a re-armed cron is still running, so the series has no end yet.
    review_deletes = [ts_d for ts_d, task in deletes if task in review_ids]
    if review_deletes and not (fires and _t(fires[-1]) > _t(review_deletes[-1])):
        cron["CronDelete"] = review_deletes[-1]
    # one PI message per instruction: a re-send with the same opening words within ten minutes is one
    pi.sort()
    kept = []
    for ts, head in pi:
        if kept and head[:25] == kept[-1][1][:25] and _t(ts) - _t(kept[-1][0]) < timedelta(minutes=10):
            continue
        kept.append((ts, head))
    # one context sample per minute is enough for a line
    thin, seen = [], set()
    for ts, n in ctx:
        k = ts[:16]
        if k not in seen:
            seen.add(k)
            thin.append([ts, n])
    # tokens ADDED to the conversation: each turn's rise over the previous turn, summed per minute
    # (a compaction is a fall and adds nothing; the context's regrowth after it is counted)
    added = defaultdict(int)
    for (_t0, n0), (t1, n1) in zip(ctx, ctx[1:]):
        if n1 > n0:
            added[t1[:16]] += n1 - n0
    return {"session_start": first, "session_end": last, "firings": fires, "review_ends": review_ends(fires, turns),
            "compactions": comps, "cron_created": cron.get("CronCreate"), "cron_deleted": cron.get("CronDelete"),
            "pi_messages": [ts for ts, _ in kept], "pi_message_heads": [h for _, h in kept],
            "pi_messages_raw": len(pi), "context_tokens": thin,
            "context_added_per_minute": [[k + ":00Z", v] for k, v in sorted(added.items())],
            "write_times": writes, "_commit_output": "\n".join(commit_out)}


def review_ends(fires: list, turns: list) -> list:
    """When each firing's review stopped: the end of the turn it started, followed through any turn
    that began within ten seconds of the previous one ending (a stop-hook continuation is a new turn)."""
    span = [(_t(e) - timedelta(milliseconds=ms or 0), _t(e), e) for e, ms in turns]
    out = []
    for f in fires:
        ft = _t(f)
        k = next((i for i, (s, e, _) in enumerate(span) if e > ft and s >= ft - timedelta(seconds=5)), None)
        if k is None:
            out.append(None)
            continue
        while k + 1 < len(span) and span[k + 1][0] - span[k][1] <= timedelta(seconds=10):
            k += 1
        out.append(span[k][2])
    return out


def review_ends_by_commit(fires: list, chain_ends: list, added: list) -> list:
    """For a series with one log per firing: each review ends at the commit that first added its log,
    when that falls after its firing, and otherwise at the end of its turns (`review_ends`).

    A stop hook that keeps the work going leaves no gap between a review's turns and the work after
    them, so the turns of one review can run on past the next firing; the commit is when the review
    reached the record."""
    return [a if a and _t(a) >= _t(f) else c for f, c, a in zip(fires, chain_ends, added)]


def parse_log_firings(token: str) -> list:
    """One --log-firings token: a firing number, several joined by '+' (a review answering firings that
    fell inside a usage-limit stop), or '-' (a review run by hand, set off by no firing)."""
    return [] if token == "-" else [int(x) for x in token.split("+")]


def reviews_by_log(fires: list, turn_ends: list, added: list, log_firings: list):
    """For a series of reviews that is not one per firing: each review ends when its log is first
    committed, and was set off by the first firing it answers (None for a review run by hand).
    Refuses a firing no log answers, one answered twice, and one the transcript does not hold."""
    named = [f for fs in log_firings for f in fs]
    if sorted(named) != list(range(1, len(fires) + 1)):
        raise SystemExit(f"--log-firings must answer each of the {len(fires)} firings once; it names {sorted(named)}")
    ends, fired = [], []
    for k, (a, fs) in enumerate(zip(added, log_firings), 1):
        if a is None:
            if not fs:
                raise SystemExit(f"log {k} was run by hand and never committed: its review has no end")
            a = turn_ends[fs[-1] - 1]
        ends.append(a)
        fired.append(fires[fs[0] - 1] if fs else None)
    return ends, fired


def log_added_at(paths: list) -> list:
    """When each log was first committed (git), or None for a log never committed."""
    out = []
    for p in paths:
        s = subprocess.run(["git", "-C", str(ROOT), "log", "--diff-filter=A", "--format=%aI", "--", str(p)],
                           capture_output=True, text=True, check=True).stdout.split()
        out.append(_iso(_t(s[-1])) if s else None)          # git lists newest first: the last is the first add
    return out


def extract_commits(since: str) -> list:
    out = subprocess.run(["git", "-C", str(ROOT), "log", f"--since={since}", "--diff-filter=A",
                          "--name-only", "--format=@@%H|%aI|%s"], capture_output=True, text=True, check=True).stdout
    added = defaultdict(int)
    cur = None
    for line in out.splitlines():
        if line.startswith("@@"):
            cur = line[2:].split("|", 1)[0]
        elif line.strip() and "/memory/phase_results/" in line and line.endswith(".png"):
            added[cur] += 1
    log = subprocess.run(["git", "-C", str(ROOT), "log", f"--since={since}", "--format=%H|%aI|%s"],
                         capture_output=True, text=True, check=True).stdout
    commits = []
    for line in log.splitlines():
        h, t, s = line.split("|", 2)
        kind = "case" if CASE_NAME and s.startswith(CASE_NAME) else "other"
        commits.append({"hash": h[:8], "t": _iso(_t(t)), "kind": kind, "phase_pngs_added": added.get(h, 0),
                        "subject": s[:90]})
    return commits


def extract_jobs() -> list:
    recs = [r for f in LEDGERS for r in json.loads(Path(f).read_text()).get("records", [])]
    ids = sorted({str(r["job_id"]) for r in recs if r.get("job_id")})
    if not ids:
        return []
    out = subprocess.run(["sacct", "-X", "-P", "-n", "-o", "JobID,JobName,Submit,Start,End,State", "-j", ",".join(ids)],
                         capture_output=True, text=True, check=True).stdout
    jobs = {}
    for line in out.splitlines():
        jid, name, sub, start, end, state = line.split("|")
        base = jid.split("_")[0]
        j = jobs.setdefault(base, {"job_id": base, "name": name, "submit": sub, "start": None, "end": None, "states": set()})
        if start not in ("None", "Unknown", ""):
            j["start"] = min(j["start"] or start, start)
        if end not in ("None", "Unknown", ""):
            j["end"] = max(j["end"] or end, end)
        j["states"].add(state.split()[0])
    stems = {str(r["job_id"]): r.get("stem", "") for r in recs}
    res = []
    for j in jobs.values():
        res.append({"job_id": j["job_id"], "name": j["name"], "stem": stems.get(j["job_id"], ""),
                    "submit": _iso(_t(j["submit"])), "start": _iso(_t(j["start"])) if j["start"] else None,
                    "end": _iso(_t(j["end"])) if j["end"] else None, "states": sorted(j["states"])})
    return sorted(res, key=lambda r: r["submit"])


DATED_BY = re.compile(r"^(commit|search|result|review_end)\b\s*(.*)$")


def lapses_from_logs() -> list:
    """The lapse table from the logs' `dated by` column (`self-evals` Step 3), one lapse per finding row.

    A row with several classes is one lapse of its heaviest class; a cell reading `not datable: ...`
    is skipped. In a one-log series the firing is the row's number; otherwise the log's position.
    """
    from tools.step_preflight import CLASSES, findings
    rows = []
    for k, log in enumerate(LOGS, 1):
        col = None
        for line in Path(log).read_text().splitlines():
            if not line.lstrip().startswith("|"):
                col = None
                continue
            # a cell may hold an escaped pipe (`\|`, markdown's only way to write one inside a table)
            cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if set("".join(cells)) <= set("-: "):
                continue
            if col is None:
                low = [c.lower() for c in cells]
                col = low.index("dated by") if "dated by" in low else None
                continue
            found = list(findings(line))
            if not found or col >= len(cells):
                continue
            m = DATED_BY.match(cells[col].strip("` "))
            if not m:
                continue
            cls = max((c for c, _ in found[0][1]), key=lambda c: CLASSES[c][1])
            rest = m.group(2).strip()
            # the quoted words, without a trailing (time; file) note; a quote inside them is written \"
            quoted = re.match(r'"((?:[^"\\]|\\.)*)"', rest)
            kind = m.group(1)
            key = quoted.group(1).replace('\\"', '"') if quoted else rest.strip("`").strip('"')
            # a time noted after the words, "(HH:MM[:SS]; file)", in UTC as the transcript prints it, says
            # which use of recurring words is the lapse
            note = re.search(r"\([^)]*?\b(\d{2}:\d{2}(?::\d{2})?)\b", rest[quoted.end():]) if quoted else None
            firing = cells[0] if len(LOGS) == 1 else str(k)
            if kind == "review_end" and not key:
                key = firing
            rows.append({"id": str(len(rows) + 1), "firing": firing, "class": cls,
                         "lapse": cells[1][:100] if len(cells) > 1 else "", "kind": kind, "key": key, "after": "",
                         "at": note.group(1) if note else ""})
    return rows


def read_lapse_table() -> list:
    if LAPSES is None:
        return lapses_from_logs()
    rows = []
    for line in Path(LAPSES).read_text().splitlines():
        if line.startswith("#") or not line.strip() or line.startswith("id\t"):
            continue
        f = line.split("\t")
        rows.append(dict(zip(("id", "firing", "class", "lapse", "kind", "key", "after"), f + [""] * (7 - len(f)))))
    return rows


def resolve_lapses(path: Path, review_ends: list) -> list:
    """Date each lapse in lapse_times.tsv: the first matching tool call or tool result, a commit's time, or a review's end."""
    rows = read_lapse_table()
    found = {}

    def until(r):
        """A lapse is written by the end of the review that names it; a later match is someone quoting it."""
        try:
            k = int(r["firing"])
        except (TypeError, ValueError):
            return None
        return _t(review_ends[k - 1]) if 0 < k <= len(review_ends) and review_ends[k - 1] else None
    bound = {r["id"]: until(r) for r in rows}

    def at(r):
        """A noted clock time, placed on the latest UTC date at or before the review's end: the match must
        fall within its second (or minute, when no seconds are noted)."""
        if not r.get("at") or bound[r["id"]] is None:
            return None
        end = bound[r["id"]].astimezone(timezone.utc)
        hms = [int(x) for x in r["at"].split(":")] + [0]
        t = end.replace(hour=hms[0], minute=hms[1], second=hms[2], microsecond=0)
        t = t - timedelta(days=1) if t > end else t
        return t, t + timedelta(seconds=2 if r["at"].count(":") == 2 else 60)
    noted = {r["id"]: at(r) for r in rows}
    # the series' own logs quote every key in their findings tables: a call that reads or writes one,
    # and its result, is never the lapse (a key matching only there must refuse, not date the log)
    own_logs, own_calls = {Path(x).name for x in LOGS}, set()
    for line in path.open(errors="replace"):
        names_log = any(n in line for n in own_logs)
        if not names_log and not any(r["key"] in line or json.dumps(r["key"])[1:-1] in line
                                     for r in rows if r["kind"] in ("search", "result")):
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ts = d.get("timestamp")
        msg = d.get("message", {}) if isinstance(d.get("message"), dict) else {}
        for b in msg.get("content", []) or []:
            if not isinstance(b, dict):
                continue
            if (d.get("type") == "assistant" and b.get("type") == "tool_use"
                    and Path(str((b.get("input") or {}).get("file_path") or (b.get("input") or {}).get("path")
                                 or "")).name in own_logs):
                own_calls.add(b.get("id"))
                continue
            if d.get("type") == "user" and b.get("type") == "tool_result" and b.get("tool_use_id") in own_calls:
                continue
            # any tool call that writes the words (`self-evals` Step 3): a file, a command, a Monitor's
            # filter, a subagent's prompt, a search pattern (reading source before the knowledge base is one)
            if d.get("type") == "assistant" and b.get("type") == "tool_use":
                kind, text = "search", json.dumps(b.get("input"))
            elif d.get("type") == "user" and b.get("type") == "tool_result":
                kind, text = "result", json.dumps(b.get("content"))
            else:
                continue
            for r in rows:
                if (r["id"] not in found and r["kind"] == kind and json.dumps(r["key"])[1:-1] in text
                        and (not r["after"] or _t(ts) >= _t(r["after"]))
                        and (bound[r["id"]] is None or _t(ts) <= bound[r["id"]])
                        and (noted[r["id"]] is None or noted[r["id"]][0] <= _t(ts) < noted[r["id"]][1])):
                    i = text.find(json.dumps(r["key"])[1:-1])
                    found[r["id"]] = (ts, text[max(0, i - 60):i + 60])
    out = []
    for r in rows:
        if r["kind"] == "commit":
            t = subprocess.run(["git", "-C", str(ROOT), "show", "-s", "--format=%aI", r["key"]],
                               capture_output=True, text=True, check=True).stdout.strip()
            when, ev = _iso(_t(t)), f"commit {r['key']}"
        elif r["kind"] == "review_end":
            when, ev = review_ends[int(r["key"]) - 1], f"end of review turn {r['key']}"
        else:
            when, ev = found.get(r["id"], (None, "NOT FOUND"))
        out.append({**r, "t": when, "evidence": ev})
    missing = [r["id"] for r in out if not r["t"]]
    if missing:
        raise SystemExit(f"lapse_times.tsv rows not found in the transcript: {missing}")
    return out


def cmd_extract(a) -> int:
    data = extract_transcript(a.transcript)
    if LOG_FIRINGS is not None:                                   # reviews mapped to the firings they answer
        data["review_turn_ends"] = data["review_ends"]
        data["review_ends"], data["review_fired"] = reviews_by_log(data["firings"], data["review_turn_ends"],
                                                                   log_added_at(LOGS), LOG_FIRINGS)
        data["review_firings"] = LOG_FIRINGS
    elif len(LOGS) > 1 and len(LOGS) == len(data["firings"]):     # one log per firing, in firing order
        data["review_turn_ends"] = data["review_ends"]
        data["review_ends"] = review_ends_by_commit(data["firings"], data["review_turn_ends"], log_added_at(LOGS))
    data["lapses"] = resolve_lapses(a.transcript, data["review_ends"])
    data["transcript"] = a.transcript.name
    data["commits"] = extract_commits(a.since)
    # whose commits these are: a hash printed in this session's own `git commit` output is this session's
    out = data.pop("_commit_output")
    for c in data["commits"]:
        c["in_session_commit_output"] = c["hash"][:7] in out
    data["jobs"] = extract_jobs()
    data["extracted_at"] = _iso(datetime.now(timezone.utc))
    data["commands"] = {"commits": f"git log --since={a.since}", "jobs": "sacct -X -P -n -o JobID,JobName,Submit,Start,End,State -j <run_records_r03 job ids>"}
    DATA.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {DATA.name}: {len(data['firings'])} firings, {len(data['compactions'])} compactions, "
          f"{len(data['pi_messages'])} PI messages ({data['pi_messages_raw']} before de-duplication), "
          f"{len(data['commits'])} commits, {len(data['jobs'])} jobs, {len(data['context_tokens'])} context samples, "
          f"{len(data['lapses'])} dated lapses, {len(data['write_times'])} writes")
    return 0


# ---------------------------------------------------------------- metrics

WINDOWS = {
    "review_end": "from the end of the previous review turn to the end of this one (the figure's windows)",
    "fire": "from the previous firing to this firing",
    "fire_plus_1h": "from one hour after the previous firing to one hour after this one",
}


def in_span(data: dict) -> dict:
    """The extracted timeline cut to the review's lifetime: session start to the cron's deletion."""
    end = _t(data["cron_deleted"] or data["session_end"])          # a review still running ends at the session's end
    d = dict(data)
    keep = [i for i, x in enumerate(data["pi_messages"]) if _t(x) <= end]
    d["pi_messages"] = [data["pi_messages"][i] for i in keep]
    d["pi_message_heads"] = [data["pi_message_heads"][i] for i in keep]
    d["commits"] = [c for c in data["commits"] if _t(c["t"]) <= end]
    d["compactions"] = [c for c in data["compactions"] if _t(c["t"]) <= end]
    d["all_compactions"] = list(data["compactions"])          # a cycle's END may fall after the span
    d["write_times"] = [x for x in data.get("write_times", []) if _t(x) <= end]
    d["context_tokens"] = [x for x in data["context_tokens"] if _t(x[0]) <= end]
    d["context_added_per_minute"] = [x for x in data["context_added_per_minute"] if _t(x[0]) <= end]
    start = _t(data["session_start"])           # jobs that overlap the span: submitted before its end, ended after its start
    d["jobs"] = [j for j in data["jobs"] if _t(j["submit"]) <= end and (j["end"] is None or _t(j["end"]) >= start)]
    d["span_end"] = data["cron_deleted"] or data["session_end"]
    # a review whose log reached the record after the cron was deleted (the session paused across the
    # deletion) ends at the deletion: every measure stops there, so a longer window would only dilute them
    d["review_ends"] = [x if x is None or _t(x) <= end else _iso(end) for x in data["review_ends"]]
    return d


def periods(data: dict, mode: str = "review_end") -> list:
    """One review period per firing, each with its window and score.

    A firing's findings are the lapses its review named: mostly work since the previous review, and
    sometimes work done while the review itself ran, so no single window boundary is exact and the
    correlations are computed under every definition in WINDOWS.
    """
    from tools import self_eval_score as S
    reviews = data.get("review_fired") is not None      # logs mapped to firings by --log-firings
    unit = "review" if reviews else "firing"
    if len(LOGS) == 1:                       # one retroactive log, one numbered table row per firing
        per = S.periods(Path(LOGS[0]).read_text(), True)
    else:                                    # one log per firing (or per review), in order
        per = {f"firing {k}": S.periods(Path(log).read_text(), False).get("whole log", [])
               for k, log in enumerate(LOGS, 1)}
        if not reviews and len(LOGS) != len(data["firings"]):
            raise SystemExit(f"{len(LOGS)} logs for {len(data['firings'])} firings: give one log per firing, in "
                             f"order, or map each log to the firings it answers with --log-firings")
    # what set each review off: its firing, or, for a review run by hand, its own end
    fired = ([_t(f) if f else _t(e) for f, e in zip(data["review_fired"], data["review_ends"])] if reviews
             else [_t(x) for x in data["firings"]])
    if mode == "review_end":
        ends = [_t(x) for x in data["review_ends"]]
    elif mode == "fire":
        ends = fired
    elif mode == "fire_plus_1h":
        ends = [x + timedelta(hours=1) for x in fired]
    else:
        raise ValueError(mode)
    if data.get("span_end"):                 # no window runs past the span (in_span): an hour after the last firing may
        ends = [min(e, _t(data["span_end"])) for e in ends]
    out, prev = [], _t(data["session_start"])
    for i, e in enumerate(ends, 1):
        s = S.score(per.get(f"firing {i}", []))
        out.append({"name": f"{unit} {i}", "label": str(i), "start": prev, "end": e,
                    "fired": fired[i - 1], "s": s, "found": per.get(f"firing {i}", [])})
        prev = e
    return out


def _round_or_none(x, nd=2):
    return None if x is None else round(x, nd)


def window_metrics(data: dict, per: list) -> list:
    comps = [_t(c["t"]) for c in data["compactions"]]
    pis = [_t(x) for x in data["pi_messages"]]
    ctx = [(_t(t), n) for t, n in data["context_tokens"]]
    added = [(_t(t), n) for t, n in data["context_added_per_minute"]]

    def after_compaction(t, hours):
        last = [c for c in comps if c <= t]
        return bool(last) and (t - max(last)) <= timedelta(hours=hours)

    bounds = [_t(data["session_start"])] + [_t(c["t"]) for c in data.get("all_compactions", data["compactions"])]

    def phase(t):
        """Position in the compaction cycle: 0 just after a compaction (or the session start), 1 just before the next."""
        last = max((x for x in bounds if x <= t), default=None)
        nxt = min((x for x in bounds if x > t), default=None)
        return None if last is None or nxt is None else (t - last) / (nxt - last)

    rows = []
    prev_window = None
    for p in per:
        a, b = p["start"], p["end"]
        inw = lambda t: a < t <= b                                  # noqa: E731
        cm = [c for c in data["commits"] if inw(_t(c["t"]))]
        ctxw = [n for t, n in ctx if inw(t)]
        before = [c for c in comps if c <= b]
        jobs_end = [j for j in data["jobs"] if j["end"] and inw(_t(j["end"]))]
        # work after the last compaction sits in an open cycle and has no phase: left out, not guessed
        phases_in_window = [ph for ph in (phase(t) for t, _ in ctx if inw(t)) if ph is not None]
        rows.append({
            "period": p["name"], "start_local": a.astimezone(LOCAL).strftime("%m-%d %H:%M"),
            "end_local": b.astimezone(LOCAL).strftime("%m-%d %H:%M"),
            "hours": round((b - a).total_seconds() / 3600, 2),
            "score": p["s"]["score"], "findings": p["s"]["findings"], "deducted": p["s"]["deducted"],
            "red_alarm": bool(p["s"]["red_alarm"]),
            "commits": len(cm), "case_commits": sum(c["kind"] == "case" for c in cm),
            "other_commits": sum(c["kind"] == "other" for c in cm),
            "phase_pngs_added": sum(c["phase_pngs_added"] for c in cm),
            "pi_messages": sum(inw(t) for t in pis),
            "compactions_in_window": sum(inw(c) for c in comps),
            "hours_since_compaction_at_end": round((b - max(before)).total_seconds() / 3600, 2) if before else None,
            "mean_context_ktok": round(sum(ctxw) / len(ctxw) / 1000, 1) if ctxw else None,
            "jobs_ending": len(jobs_end),
            "tokens_added_ktok": round(sum(n for t, n in added if inw(t)) / 1000),
            "tokens_added_per_hour_ktok": round(sum(n for t, n in added if inw(t)) / 1000 / ((b - a).total_seconds() / 3600)),
            "active_minutes": sum(inw(t) for t, _ in ctx),
            "share_active_within_1h_of_compaction": round(sum(after_compaction(t, 1) for t, _ in ctx if inw(t)) / max(1, sum(inw(t) for t, _ in ctx)), 2),
            "share_active_within_2h_of_compaction": round(sum(after_compaction(t, 2) for t, _ in ctx if inw(t)) / max(1, sum(inw(t) for t, _ in ctx)), 2),
            "compactions_in_previous_window": (sum(prev_window[0] < c <= prev_window[1] for c in comps) if prev_window else 0),
            "cycle_phase_at_review": (round(phase(p["fired"]), 2) if p.get("fired") and phase(p["fired"]) is not None else None),
            "mean_cycle_phase_of_work": _round_or_none(_mean([ph for ph in phases_in_window])),
            "share_work_in_last_quarter_of_cycle": _round_or_none(_mean([ph >= 0.75 for ph in phases_in_window])),
            "share_work_in_first_quarter_of_cycle": _round_or_none(_mean([ph < 0.25 for ph in phases_in_window])),
        })
        prev_window = (a, b)
    return rows


def _mean(xs):
    xs = [float(x) for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


N_PERM = 20000           # shuffles behind every permutation p; recorded in report_numbers.json


def spearman_perm(x, y, n_perm=N_PERM, seed=0):
    """Spearman rho and a two-sided permutation p (a series is a handful of firings, so no asymptotic p).

    A constant measure has no rank correlation: rho and p are both NaN, never a p of 1/(n_perm+1).
    A missing value (a window with no samples) is left out pair by pair; under three complete pairs
    there is no correlation."""
    import numpy as np
    from scipy.stats import rankdata
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return float("nan"), float("nan")
    rx, ry = rankdata(x), rankdata(y)
    rho = np.corrcoef(rx, ry)[0, 1]
    rng = np.random.default_rng(seed)
    perm = rng.permuted(np.tile(ry, (n_perm, 1)), axis=1)          # each row one shuffle of the ranks
    a, b = rx - rx.mean(), perm - perm.mean(axis=1, keepdims=True)
    null = (b @ a) / (np.sqrt((a * a).sum()) * np.sqrt((b * b).sum(axis=1)))
    return float(rho), float((np.sum(np.abs(null) >= abs(rho) - 1e-12) + 1) / (n_perm + 1))


METRICS = [("commits", "commits in the window"), ("case_commits", "commits to the case"),
           ("other_commits", "commits outside the case (framework, docs, other cases)"), ("phase_pngs_added", "phase figures added"),
           ("pi_messages", "PI messages"), ("compactions_in_window", "compactions in the window"),
           ("hours_since_compaction_at_end", "hours since the last compaction, at the firing"),
           ("mean_context_ktok", "mean context in use"), ("jobs_ending", "batch jobs ending"),
           ("tokens_added_ktok", "tokens added to the conversation"),
           ("tokens_added_per_hour_ktok", "tokens added per hour"),
           ("share_active_within_1h_of_compaction", "share of active minutes within 1 h after a compaction"),
           ("share_active_within_2h_of_compaction", "share of active minutes within 2 h after a compaction"),
           ("compactions_in_previous_window", "compactions in the previous window"),
           ("cycle_phase_at_review", "the review's position in its compaction cycle"),
           ("mean_cycle_phase_of_work", "mean position of the window's work in its compaction cycle"),
           ("share_work_in_last_quarter_of_cycle", "share of the window's work in the last quarter of a cycle"),
           ("share_work_in_first_quarter_of_cycle", "share of the window's work in the first quarter of a cycle"),
           ("findings", "findings tagged")]


def _pairs(xs, ys) -> int:
    """How many (x, y) pairs have both values: the n a correlation was computed on."""
    bad = lambda v: v is None or (isinstance(v, float) and v != v)      # noqa: E731
    return sum(not bad(a) and not bad(b) for a, b in zip(xs, ys))


def correlations(data: dict) -> list:
    out = []
    for mode, desc_w in WINDOWS.items():
        fr = [r for r in window_metrics(data, periods(data, mode)) if r["period"].startswith(PERIODS)]
        for k, desc in METRICS:
            xs, ys = [r[k] for r in fr], [r["score"] for r in fr]
            rho, p = spearman_perm(xs, ys)
            out.append({"window": mode, "metric": k, "description": desc, "spearman_rho_with_score": round(rho, 2),
                        "permutation_p": round(p, 3), "n": _pairs(xs, ys)})
    return out


def confounds(rows: list) -> list:
    """How the PI-message count moves with the other window measures: an exposure confound shows here."""
    fr = [r for r in rows if r["period"].startswith(PERIODS)]
    out = []
    for k, desc in METRICS:
        if k in ("pi_messages", "findings"):
            continue
        xs, ys = [r["pi_messages"] for r in fr], [r[k] for r in fr]
        rho, p = spearman_perm(xs, ys)
        out.append({"metric": k, "description": desc, "spearman_rho_with_pi_messages": round(rho, 2),
                    "permutation_p": round(p, 3), "n": _pairs(xs, ys)})
    return out


def group_split(per: list, rows: list) -> list:
    """Points deducted per class group, in firing windows with and without a PI message."""
    out = []
    for quiet in (True, False):
        sel = [p for p, r in zip(per, rows) if p["name"].startswith(PERIODS) and (r["pi_messages"] == 0) == quiet]
        tot = defaultdict(float)
        for p in sel:
            for (c, _who), d in p["s"]["deductions"].items():
                tot[CLASS_GROUP[c]] += d
        row = {"windows": "no PI message" if quiet else "one or more PI messages", "n_windows": len(sel),
               "firings": " ".join(p["label"] for p in sel),
               "mean_score": round(sum(p["s"]["score"] for p in sel) / len(sel), 1)}
        for g in GROUPS:
            row[f"mean_deducted_{g}"] = round(tot[g] / len(sel), 1)
        out.append(row)
    return out


def found_late(lapses: list, starts: list) -> list:
    """The dated lapses a review reported from before its own window opened: written inside an earlier
    review's window, so that earlier review did not find them."""
    out = []
    for l in lapses:
        try:
            k = int(l["firing"])
        except (TypeError, ValueError):
            continue
        t = _t(l["t"]) if l.get("t") else None
        if t is not None and 0 < k <= len(starts) and t <= starts[k - 1]:
            out.append({"id": l["id"], "reported_by": k,
                        "written_in_window_of": max((i for i, s in enumerate(starts, 1) if s < t), default=0)})
    return out


def score_without(s: dict, cls: str) -> float:
    """A review's score had it made no finding of class `cls`: 100 less every OTHER deduction, floored at 0
    as tools/self_eval_score.py floors it. Adding the class's points back to the floored score instead
    would overstate any review whose other deductions alone already exceed 100."""
    rest = s["deducted"] - sum(d for (c, _w), d in s["deductions"].items() if c == cls)
    return max(0.0, 100.0 - rest)


def _minmax(xs, nd=None):
    """[min, max] of the values present, rounded to nd places when given; None when there are none."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    return [round(min(xs), nd), round(max(xs), nd)] if nd is not None else [min(xs), max(xs)]


def report_numbers(data: dict, per: list, rows: list) -> dict:
    """Every number the report quotes that is not already a cell of the CSVs."""
    fr = [r for r in rows if r["period"].startswith(PERIODS)]
    pre = [c["pre_tokens"] for c in data["compactions"]]
    post = [c["post_tokens"] for c in data["compactions"]]
    comp_t = [_t(c["t"]) for c in data["compactions"]]
    gaps = [(b - a).total_seconds() / 3600 for a, b in zip(comp_t, comp_t[1:])]
    # minutes from what set a review off to its end; a mapped series pairs each review with its own firing
    pairs = zip(data["review_fired"] if data.get("review_fired") is not None else data["firings"], data["review_ends"])
    review_min = [(_t(e) - _t(f)).total_seconds() / 60 for f, e in pairs if f]
    ctx = [n for _, n in data["context_tokens"]]
    span_h = (_t(data["span_end"]) - _t(data["session_start"])).total_seconds() / 3600
    fp = [p for p in per if p["name"].startswith(PERIODS)]
    by_class, n_class = defaultdict(float), defaultdict(int)
    for p in fp:
        for _line, pairs in p["found"]:
            for c, _w in pairs:
                n_class[c] += 1
        for (c, _w), d in p["s"]["deductions"].items():
            by_class[c] = round(by_class[c] + d, 1)
    return {
        "hours_session_start_to_cron_deleted": round(span_h, 1),
        # a mapped series has one period per review, which is not one per firing; the score lists are per period
        "period_unit": "review" if data.get("review_fired") is not None else "firing",
        "n_reviews_hand_run": sum(f is None for f in data.get("review_fired") or []),
        "n_firings": len(data["firings"]), "n_periods": len(fr), "n_below_target": sum(r["score"] < 90 for r in fr),
        "firing_scores": [r["score"] for r in fr],
        "firing_mean_score": round(sum(r["score"] for r in fr) / len(fr), 1),
        "firing_total_findings": sum(r["findings"] for r in fr),
        # a span can hold one compaction or none (the next can fall after the cron's deletion): no range then
        "n_compactions": len(comp_t), "compaction_pre_tokens_min_max": _minmax(pre),
        "compaction_post_tokens_min_max": _minmax(post),
        "hours_between_compactions_min_max": _minmax(gaps, 1),
        "context_ktok_min_max_overall": [round(min(ctx) / 1000), round(max(ctx) / 1000)],
        "window_mean_context_ktok_min_max": [min(r["mean_context_ktok"] for r in fr), max(r["mean_context_ktok"] for r in fr)],
        "review_turn_minutes_min_max": [round(min(review_min), 1), round(max(review_min), 1)],
        "n_pi_messages": len(data["pi_messages"]),
        "n_commits": len(data["commits"]), "n_case_commits": sum(c["kind"] == "case" for c in data["commits"]),
        "n_commits_hash_in_session_commit_output": sum(c["in_session_commit_output"] for c in data["commits"]),
        "commits_not_in_output": [f"{c['hash']} {c['subject']}" for c in data["commits"] if not c["in_session_commit_output"]],
        "n_jobs": len(data["jobs"]),
        # lapses an earlier review's window held and that review did not report (windows ending at the review's end)
        "lapses_found_late": found_late(data.get("lapses") or [], [p["start"] for p in fp]),
        "points_by_class_all_firings": dict(sorted(by_class.items(), key=lambda kv: -kv[1])),
        "findings_by_class_all_firings": dict(sorted(n_class.items(), key=lambda kv: -kv[1])),
        "total_points_deducted_all_firings": round(sum(by_class.values()), 1),
        "score_without_invented": [round(score_without(p["s"], "invented"), 1) for p in fp],
        "n_below_target_without_invented": sum(score_without(p["s"], "invented") < 90 for p in fp),
        "chain_tokens_added_vs_compactions_in_window": dict(zip(("rho", "permutation_p"), (round(v, 3) for v in spearman_perm(
            [r["tokens_added_ktok"] for r in fr], [r["compactions_in_window"] for r in fr])))),
        "n_permutations": N_PERM,
        "n_tests_per_window_definition": len(METRICS) - 1,
        "chance_of_one_p_below_0.05_among_them": round(1 - 0.95 ** (len(METRICS) - 1), 2),
    }


def cycle_phase(data: dict, t: datetime):
    """Position of time t in its compaction cycle: 0 just after a compaction (or the session start), 1 just before the next."""
    bounds = [_t(data["session_start"])] + [_t(c["t"]) for c in data["all_compactions"]]
    last = max((x for x in bounds if x <= t), default=None)
    nxt = min((x for x in bounds if x > t), default=None)
    return None if last is None or nxt is None else (t - last) / (nxt - last)


CONTEXT_GAP_MIN = 60     # context samples further apart than this are a gap in panel c, not a line
EPISODE_GAP_MIN = 60     # lapses less than an hour apart are one episode, not independent events
NEAR_LIMIT_KTOK = 900    # "near compaction": compactions fired at 966,879 to 993,473 tokens
JUST_AFTER_MIN = 15      # "just after a compaction": a descriptive check, reported as post hoc
LABELLED_LAPSES_MAX = 40  # more lapses than this are drawn unlabelled in the lapse panel (ids in lapse_phases.csv)
LABELLED_COMPACTIONS_MAX = 12   # more compactions than this are labelled by number, at two alternating heights
COMPACTION_RUN_GAP = 0.006      # share of the time axis, about half a number's width: closer compactions are one run, labelled once
RED_LABEL_REACH = 0.4           # share of the time axis the red-alarm label covers: a later alarm within it shares that label


def compaction_runs(times: list, gap) -> list:
    """Group compaction times into runs whose consecutive gaps are all under `gap`, as (first number, last number,
    first time, last time); numbers count from 1. Alternating label heights cannot separate a run like this."""
    runs = []
    for i, c in enumerate(times, 1):
        if runs and c - runs[-1][3] < gap:
            runs[-1] = (runs[-1][0], i, runs[-1][2], c)
        else:
            runs.append((i, i, c, c))
    return runs


def compaction_label(n: int) -> str:
    """The time axis's name for the dashed compaction lines: a range only when there are several."""
    return "no compaction" if n == 0 else "compaction C1" if n == 1 else f"compactions C1-C{n}"


def time_tick_step(span_h: float) -> int:
    """Hours between the time axis's ticks for a span of `span_h` hours. Each tick prints its time and its
    date on two lines, so the step widens with the span to keep the date labels apart: a day's step from
    five days, two days' from ten."""
    return 3 if span_h <= 30 else 6 if span_h <= 60 else 12 if span_h <= 120 else 24 if span_h <= 240 else 48


def context_at(data: dict, t: datetime):
    """Context in use (thousand tokens) at the last model call at or before t."""
    import bisect
    ts = [_t(x) for x, _ in data["context_tokens"]]
    i = bisect.bisect_right(ts, t) - 1
    return data["context_tokens"][i][1] / 1000 if i >= 0 else None


def lapse_test(data: dict) -> dict:
    """Were the dated lapses written at a fuller context, or later in the compaction cycle, than the agent's writes?

    Primary measure: the context in use when the lapse was written (thousand tokens), the quantity the
    PI's mechanism runs through. Secondary: the position in the cycle by clock time, which idle stretches
    (the PI's night, job waits) distort. Robustness: lapses less than EPISODE_GAP_MIN apart are one episode.
    """
    from scipy.stats import binomtest, ks_2samp, mannwhitneyu
    from statistics import median
    comps = [_t(c["t"]) for c in data["all_compactions"]]

    def minutes_after(t):
        last = [c for c in comps if c <= t]
        return (t - max(last)).total_seconds() / 60 if last else None

    def fill(t):
        """The context when a lapse was written; None for one older than the transcript's first model call
        (written earlier and found by a later review), whose context the transcript does not hold."""
        c = context_at(data, t)
        return None if c is None else round(c)

    lap = [dict(l, fill_ktok=fill(_t(l["t"])), phase=_round_or_none(cycle_phase(data, _t(l["t"])), 3),
                minutes_after_compaction=(round(minutes_after(_t(l["t"]))) if minutes_after(_t(l["t"])) is not None else ""))
           for l in data["lapses"]]
    wt = [_t(x) for x in data["write_times"]]
    wf = [x for x in (context_at(data, x) for x in wt) if x is not None]
    wp = [x for x in (cycle_phase(data, x) for x in wt) if x is not None]
    lf = [l["fill_ktok"] for l in lap if l["fill_ktok"] is not None]     # the context tests use the lapses that have one
    lp = [l["phase"] for l in lap if l["phase"] is not None]     # a lapse after the last compaction has no phase
    eps = []
    for l in sorted(lap, key=lambda l: l["t"]):
        if eps and (_t(l["t"]) - _t(eps[-1][-1]["t"])) <= timedelta(minutes=EPISODE_GAP_MIN):
            eps[-1].append(l)
        else:
            eps.append([l])
    ef = [median(x["fill_ktok"] for x in e if x["fill_ktok"] is not None) for e in eps
          if any(x["fill_ktok"] is not None for x in e)]
    near_l = sum(x >= NEAR_LIMIT_KTOK for x in lf)
    near_w = sum(x >= NEAR_LIMIT_KTOK for x in wf) / len(wf)
    s = {"near_limit_ktok": NEAR_LIMIT_KTOK, "episode_gap_min": EPISODE_GAP_MIN, "just_after_min": JUST_AFTER_MIN,
         "n_lapses": len(lap), "n_lapses_with_context": len(lf), "n_writes": len(wf), "n_episodes": len(eps),
         "episodes": [[x["id"] for x in e] for e in eps],
         "median_fill_lapses_ktok": round(median(lf)), "median_fill_writes_ktok": round(median(wf)),
         "fill_mann_whitney_p": round(float(mannwhitneyu(lf, wf).pvalue), 3),
         "fill_ks_p": round(float(ks_2samp(lf, wf).pvalue), 3),
         "episode_median_fill_ktok": round(median(ef)),
         "episode_fill_mann_whitney_p": round(float(mannwhitneyu(ef, wf).pvalue), 3),
         "lapses_above_near_limit": near_l, "share_writes_above_near_limit": round(near_w, 3),
         "episodes_with_a_lapse_above_near_limit": sum(any(x["fill_ktok"] is not None and x["fill_ktok"] >= NEAR_LIMIT_KTOK
                                                           for x in e) for e in eps),
         "near_limit_binomial_p": round(float(binomtest(near_l, len(lf), near_w).pvalue), 3),
         "median_phase_lapses": round(median(lp), 2), "median_phase_writes": round(median(wp), 2),
         "phase_mann_whitney_p": round(float(mannwhitneyu(lp, wp).pvalue), 3),
         "episode_phase_mann_whitney_p": round(float(mannwhitneyu([median(x["phase"] for x in e if x["phase"] is not None) for e in eps if any(x["phase"] is not None for x in e)], wp).pvalue), 3),
         "share_writes_first_quarter_phase": round(sum(x < 0.25 for x in wp) / len(wp), 2)}
    wm = [x for x in (minutes_after(x) for x in wt) if x is not None]
    ja = [l for l in lap if l["minutes_after_compaction"] != "" and l["minutes_after_compaction"] <= JUST_AFTER_MIN]
    share_ja = sum(x <= JUST_AFTER_MIN for x in wm) / len(wm)
    s.update({"lapses_just_after_compaction": len(ja), "ids_just_after_compaction": [l["id"] for l in ja],
              "episodes_just_after_compaction": sum(any(x in ja for x in e) for e in eps),
              "share_writes_just_after_compaction": round(share_ja, 3),
              "just_after_binomial_p_post_hoc": round(float(binomtest(len(ja), len(lap), share_ja).pvalue), 3)})
    for c in sorted({l["class"] for l in lap}):
        v = [l["fill_ktok"] for l in lap if l["class"] == c and l["fill_ktok"] is not None]
        s[f"fill_ktok_{c}"] = v
    return {"stats": s, "lapses": lap, "write_fill": wf}


def plot_lapses(data: dict, a) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from tools.figure_provenance import save_figure
    plt.rcParams.update(HOUSE_STYLE)
    lt = lapse_test(data)
    s, lap, w = lt["stats"], lt["lapses"], lt["write_fill"]
    with (OUT / "lapse_phases.csv").open("w", newline="") as fh:
        cols = ["id", "firing", "class", "lapse", "t", "fill_ktok", "phase", "minutes_after_compaction", "evidence"]
        wr = csv.DictWriter(fh, fieldnames=cols)
        wr.writeheader()
        wr.writerows({k: l[k] for k in cols} for l in lap)
    lo = min(c["pre_tokens"] for c in data["all_compactions"]) / 1000
    hi = max(c["pre_tokens"] for c in data["all_compactions"]) / 1000
    xmax = 1050
    fig, axs = plt.subplots(3, 1, figsize=(7.4, 7.2), sharex=True, gridspec_kw={"height_ratios": [0.8, 1.0, 1.0]})
    groups = sorted({CLASS_GROUP[l["class"]] for l in lap}, key=list(GROUPS).index)
    short = {g: GROUPS[g][0].split(" (")[0].split(":")[0] for g in groups}
    ax = axs[0]                                      # a: each dated lapse, one row per class group (no quantity on y)
    labelled = len(lap) <= LABELLED_LAPSES_MAX       # past that, ids go to lapse_phases.csv, not the panel
    placed = defaultdict(list)                       # points within 45 thousand tokens in one row are stacked
    for l in sorted((l for l in lap if l["fill_ktok"] is not None), key=lambda l: l["fill_ktok"]):
        g = CLASS_GROUP[l["class"]]
        level = sum(abs(l["fill_ktok"] - x) < 45 for x in placed[g])
        placed[g].append(l["fill_ktok"])
        # a large series is spread inside its own row, never stacked into the row above
        off = 0.3 * level if labelled else 0.7 * ((int(l["id"]) * 0.618034) % 1.0 - 0.5)
        y = (len(groups) - 1 - groups.index(g)) + off
        ax.plot(l["fill_ktok"], y, "o", ms=6.5 if labelled else 4.5, color=GROUPS[g][1], mec="black", mew=0.4,
                alpha=1.0 if labelled else 0.8, zorder=3)
        if labelled:
            ax.text(l["fill_ktok"] + 9, y, l["id"], fontsize=6.4, ha="left", va="center", color="0.25")
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([short[g] + " lapses" for g in reversed(groups)], fontsize=7.8)
    ax.set_ylim(-0.6, len(groups) - 0.1)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.axvspan(lo, hi, color="#D55E00", alpha=0.15, lw=0)
    ax = axs[1]                                      # b: every file write, as a share of all writes per 50-thousand-token bin
    ax.hist(w, bins=21, range=(0, xmax), weights=[100.0 / len(w)] * len(w), color="#BBBBBB")
    ax.axvspan(lo, hi, color="#D55E00", alpha=0.15, lw=0)
    ax.text((lo + hi) / 2, ax.get_ylim()[1] * 0.5, "compaction\nfires", rotation=90, fontsize=7.4, color="#D55E00",
            ha="center", va="center")
    ax.set_ylabel(f"share of the agent's\n{s['n_writes']} file writes\n(% per 50k-token bin)")
    ax = axs[2]
    ws = sorted(w)
    ax.step(ws, [(i + 1) / len(ws) for i in range(len(ws))], where="post", color="black", lw=1.0, label="every file written")
    ls = sorted(l["fill_ktok"] for l in lap if l["fill_ktok"] is not None)
    ax.step([0] + ls, [0] + [(i + 1) / len(ls) for i in range(len(ls))], where="post", color="#D55E00", lw=1.4,
            label=f"dated lapses (n = {s['n_lapses_with_context']})")
    ax.axvspan(lo, hi, color="#D55E00", alpha=0.15, lw=0)
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("context in use when written (thousand tokens)")
    ax.set_ylabel("cumulative share")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7.6)
    ax.text(1.03, 0.0, f"medians: lapses {s['median_fill_lapses_ktok']}, writes {s['median_fill_writes_ktok']}\n"
            f"Mann-Whitney p = {s['fill_mann_whitney_p']:.3f}\nKS p = {s['fill_ks_p']:.3f}\n"
            f"at or above {NEAR_LIMIT_KTOK}: {s['lapses_above_near_limit']} of {s['n_lapses_with_context']} lapses,\n"
            f"  from {s['episodes_with_a_lapse_above_near_limit']} of {s['n_episodes']} episodes,\n"
            f"  vs {s['share_writes_above_near_limit']:.0%} of writes "
            f"({'p < 0.001' if s['near_limit_binomial_p'] < 0.001 else 'p = %.3f' % s['near_limit_binomial_p']})\n"
            f"as {s['n_episodes']} episodes: p = {s['episode_fill_mann_whitney_p']:.2f}",
            transform=ax.transAxes, fontsize=7.6, color="0.25", va="bottom")
    for ax, lab in zip(axs, "abc"):
        ax.text(-0.16, 1.08, lab, transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")
    fuller = s["fill_mann_whitney_p"] < 0.05 and s["median_fill_lapses_ktok"] > s["median_fill_writes_ktok"]
    robust = s["episode_fill_mann_whitney_p"] < 0.05
    fig.suptitle((f"The dated lapses were written at a fuller context than the agent's writes\n"
                  f"(median {s['median_fill_lapses_ktok']} against {s['median_fill_writes_ktok']} thousand tokens);\n"
                  + ("the difference holds when each episode counts once" if robust else
                     f"counted as {s['n_episodes']} episodes rather than {s['n_lapses']} lapses, the difference is no longer significant"))
                 if fuller else "The dated lapses were written at a context no fuller than the agent's writes", fontsize=10)
    save_figure(fig, OUT / "fig_lapse_context.png", args=a,
                inputs=[str(DATA)] + ([str(LAPSES)] if LAPSES else [str(x) for x in LOGS]), data=[str(OUT / "lapse_phases.csv"), str(OUT / "report_numbers.json")])
    return s


# ---------------------------------------------------------------- plot

STATS_BEGIN, STATS_END = "<!-- statistics:begin (written by tools/self_eval_report.py) -->", "<!-- statistics:end -->"


def caption_stats(path: Path, lines: list, n_firings: int, unit: str = "firings") -> None:
    """Write the figure's statistics into its caption file, between markers, leaving the rest as written."""
    head = ("**Statistics behind the figure.** Spearman rank correlation of each measure with the score over the "
            f"{n_firings} {unit}, two-sided permutation p over {N_PERM:,} shuffles of the ranks, windows ending at the review's end "
            "(`correlations.csv`, `confounds.csv`; the shuffle count is in `report_numbers.json`):")
    block = "\n".join([STATS_BEGIN, head, "", *lines, STATS_END])
    text = path.read_text()
    if STATS_BEGIN in text:
        i, j = text.index(STATS_BEGIN), text.index(STATS_END) + len(STATS_END)
        text = text[:i] + block + text[j:]
    else:
        anchor = "**How to read it.**"
        text = text.replace(anchor, block + "\n\n" + anchor, 1) if anchor in text else text + "\n" + block + "\n"
    path.write_text(text)


def cmd_plot(a) -> int:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    from tools.figure_provenance import save_figure
    from tools.self_eval_score import TARGET
    from tools.step_preflight import CLASSES

    missing = set(CLASSES) - set(CLASS_GROUP)
    if missing:
        raise SystemExit(f"classes with no group in the deduction panel: {sorted(missing)}")

    data = in_span(json.loads(DATA.read_text()))
    per = periods(data)
    rows = window_metrics(data, per)
    cors = correlations(data)
    nums = report_numbers(data, per, rows)
    nums["lapse_cycle_test"] = plot_lapses(data, a) if data.get("lapses") else None
    comp_rows = [c for c in cors if c["metric"] in COMPACTION_MEASURES]
    big = max(comp_rows, key=lambda c: abs(c["spearman_rho_with_score"]))
    nums["compaction_measures"] = {"n": len(COMPACTION_MEASURES), "n_tested": len(comp_rows),
                                   "any_p_below_0.05": any(c["permutation_p"] < 0.05 for c in comp_rows),
                                   "largest_abs_rho": big}
    (OUT / "report_numbers.json").write_text(json.dumps(nums, indent=1) + "\n")
    for name, rs in (("window_metrics.csv", rows), ("correlations.csv", cors), ("confounds.csv", confounds(rows)),
                     ("group_split.csv", group_split(per, rows))):
        with (OUT / name).open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rs[0]))
            w.writeheader()
            w.writerows(rs)

    plt.rcParams.update(HOUSE_STYLE)
    L = lambda s: _t(s).astimezone(LOCAL).replace(tzinfo=None)    # noqa: E731  matplotlib draws naive local
    t0 = L(data["session_start"]) - timedelta(minutes=30)
    t1 = L(data["span_end"]) + timedelta(minutes=40)

    fig, axs = plt.subplots(5, 1, figsize=(7.4, 9.6), sharex=True,
                            gridspec_kw={"height_ratios": [1.25, 1.0, 0.9, 0.75, 0.75]})
    comps = [L(c["t"]) for c in data["compactions"]]
    for ax in axs:
        for c in comps:
            ax.axvline(c, color="0.55", lw=0.8, ls=(0, (4, 3)), zorder=0)
        ax.axvline(L(data["span_end"]), color="black", lw=0.8, ls=":", zorder=0)

    # a: the score of each review period, drawn across the window it reviewed
    ax = axs[0]
    ax.axhline(TARGET, color="0.25", lw=0.8, ls="--")
    ax.text(t0 + timedelta(minutes=15), TARGET + 2, f"target {TARGET}", fontsize=7.6, color="0.25", va="bottom")
    above = []                                       # score labels placed above their points
    red_at = None                                    # where the red-alarm label sits
    for p in per:
        a_, b_ = p["start"].astimezone(LOCAL).replace(tzinfo=None), p["end"].astimezone(LOCAL).replace(tzinfo=None)
        sc = p["s"]["score"]
        col = "black"
        ax.plot([a_, b_], [sc, sc], color=col, lw=1.0, alpha=0.45, solid_capstyle="butt")
        ax.plot([b_], [sc], marker="o", ms=5.5, color=col, zorder=3)
        if p["s"]["red_alarm"]:
            ax.plot([b_], [sc], marker="o", ms=11, mfc="none", mec="#D55E00", mew=1.6, zorder=4)
            # an alarm within the label's width of the previous one would print a second label over it: it
            # shares that label, drawn again invisibly so its line leaves from the label's edge
            share = red_at is not None and b_ - red_at[0] < (t1 - t0) * RED_LABEL_REACH
            if not share:
                red_at = (b_ + timedelta(hours=0.6), sc - 34)
            ax.annotate("red alarm: an invented claim\nreached the record", xy=(b_, sc), xytext=red_at,
                        fontsize=7.6, color="none" if share else "#D55E00",
                        arrowprops=dict(arrowstyle="-", color="#D55E00", lw=0.7))
        # a label that would sit on its neighbour's (close in time and in score) goes below its point
        clash = any(abs((b_ - x).total_seconds()) < 9000 and abs(sc - y) < 10 for x, y in above)
        below = clash and sc >= 12                   # near zero there is no room below: stack higher instead
        ax.text(b_, sc - 4 if below else sc + (13 if clash else 4), f"{sc:g}", ha="center",
                va="top" if below else "bottom", fontsize=7.6, color=col)
        if not clash:
            above.append((b_, sc))
    ax.set_ylim(0, 112)
    ax.set_ylabel("self-evaluation score\n(of 100)")
    below = sum(r["score"] < TARGET for r in rows if r["period"].startswith(PERIODS))

    # b: deductions by class group, stacked at each firing
    ax = axs[1]
    # one bar per review at its end; a bar that would cover the previous one is set beside it instead
    width = timedelta(minutes=40) if len(per) > LABELLED_COMPACTIONS_MAX else timedelta(hours=1.5)
    xs, last = [], None
    for p in per:
        e_ = p["end"].astimezone(LOCAL).replace(tzinfo=None)
        last = e_ if last is None or e_ - last >= width * 1.1 else last + width * 1.1
        xs.append(last)
    for p, b_ in zip(per, xs):
        by = defaultdict(float)
        for (c, _who), d in p["s"]["deductions"].items():
            by[CLASS_GROUP[c]] += d
        bottom = 0.0
        for g, (lab, col) in GROUPS.items():
            if by[g]:
                ax.bar(b_ - width / 2, by[g], width=width, bottom=bottom, color=col, align="edge",
                       edgecolor="white", lw=0.4)
                bottom += by[g]
    for g, (lab, col) in GROUPS.items():
        ax.bar([t0], [0], color=col, label=lab)
    ax.set_ylabel("points deducted")
    ax.legend(loc="upper left", fontsize=7.4, handlelength=1.0, borderaxespad=0.2)
    ax.set_ylim(0, max(p["s"]["deducted"] for p in per) * 1.75)

    # c: context in use, with the compactions that emptied it
    ax = axs[2]
    xs = [L(t) for t, _ in data["context_tokens"]]
    ys = [n / 1000 for _, n in data["context_tokens"]]
    # a gap with no samples (the session idle, or waiting on a question) is drawn as a gap, not a slope
    gx, gy = [], []
    for k, (x, y) in enumerate(zip(xs, ys)):
        if k and (x - xs[k - 1]) > timedelta(minutes=CONTEXT_GAP_MIN):
            gx.append(xs[k - 1] + (x - xs[k - 1]) / 2)
            gy.append(float("nan"))
        gx.append(x)
        gy.append(y)
    ax.plot(gx, gy, color="black", lw=0.7)
    top = max(ys) * 1.12
    many = len(comps) > LABELLED_COMPACTIONS_MAX          # then numbers only, alternating heights, so none overlap
    # a run of compactions closer than half a number's width is labelled once, as a range ("20–24")
    for k, (i, j, first, last) in enumerate(compaction_runs(comps, (t1 - t0) * COMPACTION_RUN_GAP)):
        name = (str(i) if i == j else f"{i}–{j}") if many else (f"C{i}" if i == j else f"C{i}–C{j}")
        ax.text(first + (last - first) / 2, top * (1.0 + 0.09 * (k % 2 == 1 and many)), name,
                ha="center", va="bottom", fontsize=7.0 if many else 7.4, color="0.35")
    ax.set_ylim(0, top * (1.28 if many else 1.16))
    ax.set_ylabel("context in use\n(thousand tokens)")

    # d: PI messages and commits
    ax = axs[3]
    rows_d = [("PI messages", [L(x) for x in data["pi_messages"]], "black", "v"),
              (f"{CASE_NAME} commits", [L(c["t"]) for c in data["commits"] if c["kind"] == "case"], "#0072B2", "|"),
              ("other commits", [L(c["t"]) for c in data["commits"] if c["kind"] == "other"], "#E69F00", "|")]
    for k, (lab, ts, col, m) in enumerate(rows_d):
        ax.plot(ts, [2 - k] * len(ts), ls="none", marker=m, ms=6 if m == "v" else 9, color=col,
                mew=1.0 if m == "|" else 0.5)
    ax.set_yticks([2, 1, 0])
    ax.set_yticklabels([f"{lab} ({len(ts)})" for lab, ts, _, _ in rows_d])
    ax.set_ylim(-0.7, 2.7)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)

    # e: batch jobs, submit to end, packed into lanes
    ax = axs[4]
    lanes = []
    for j in data["jobs"]:
        s, e = L(j["submit"]), L(j["end"]) if j["end"] else t1
        st = L(j["start"]) if j["start"] else None
        for k, lane_end in enumerate(lanes):
            if lane_end <= s:
                lanes[k] = e
                break
        else:
            lanes.append(e)
            k = len(lanes) - 1
        ax.plot([s, st or e], [k, k], color="#BBBBBB", lw=3.2, solid_capstyle="butt")
        if st:
            ax.plot([st, e], [k, k], color="0.25", lw=3.2, solid_capstyle="butt")
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_ylim(-0.8, len(lanes) - 0.2)
    ax.set_ylabel(f"batch jobs ({len(data['jobs'])})")
    # above the panel's top-right corner, in axes coordinates: inside the data area, jobs submitted at the
    # series' start drew their bars over it
    ax.text(1.0, 1.02, "grey: queued, dark: running", transform=ax.transAxes, ha="right", va="bottom",
            fontsize=7.6, color="0.25")

    axs[-1].set_xlim(t0, t1)
    step = time_tick_step((t1 - t0).total_seconds() / 3600)    # ticks every 3 h for a day, wider for longer
    axs[-1].xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, step)) if step < 24
                                    else mdates.DayLocator(interval=step // 24))
    axs[-1].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M\n%b %d"))
    off = LOCAL.utcoffset(None).total_seconds() / 3600
    # two lines: on one, the label is wider than the panels once nothing else widens the right margin, and
    # constrained layout does not shrink an axis to fit its label's width
    axs[-1].set_xlabel(f"local time (UTC{off:+g}), {t0.year}\ndashed: {compaction_label(len(comps))};  dotted: cron deleted")
    for ax, s in zip(axs, "abcde"):
        ax.text(-0.14, 1.06, s, transform=ax.transAxes, fontsize=11, fontweight="bold", va="top")

    prim = {c["metric"]: c for c in cors if c["window"] == "review_end"}
    late = {c["metric"]: c for c in cors if c["window"] == "fire_plus_1h"}
    strongest = max((c for k, c in prim.items() if k != "findings" and c["spearman_rho_with_score"] == c["spearman_rho_with_score"]),
                    key=lambda c: abs(c["spearman_rho_with_score"]))   # a NaN rho (a constant measure) is never the strongest
    comp = prim["compactions_in_window"]
    n_f = sum(r["period"].startswith(PERIODS) for r in rows)
    fmt = lambda c: f"rho {c['spearman_rho_with_score']:+.2f}, p {c['permutation_p']:.2f}"   # noqa: E731
    if strongest["permutation_p"] < 0.05:
        trend = "lower" if strongest["spearman_rho_with_score"] < 0 else "higher"
        what = f"scores are {trend} in windows with more {strongest['description']}"
        if strongest["metric"] == "pi_messages":
            # what else those windows held more of: every positive co-variate at p < 0.05, a rate
            # left out where its total is in (tokens per hour beside tokens)
            conf = sorted((c for c in confounds(rows) if c["permutation_p"] < 0.05
                           and c["spearman_rho_with_pi_messages"] > 0 and not c["metric"].endswith("_per_hour_ktok")),
                          key=lambda c: -c["spearman_rho_with_pi_messages"])
            if conf:
                what += "\n(those windows also added more " + " and more ".join(SHORT.get(c["metric"], c["description"]) for c in conf) + ");"
        clear = all(prim[k]["permutation_p"] >= 0.05 for k in COMPACTION_MEASURES)
        if strongest["metric"] not in COMPACTION_MEASURES:     # else the clause repeats the line above it
            what += ("" if what.endswith(";") else ";")
            what += ("\nno compaction measure at the level of a review's window tracks the score" if clear
                     else "\na compaction measure also tracks the score")
    else:
        what = "no work or compaction measure tracks the score"
    noun = "reviews" if data.get("review_fired") is not None else "review firings"
    fig.suptitle(f"{below} of {n_f} {noun} score below {TARGET};\n{what}", fontsize=10)
    # the statistics, in panel a's empty lower left: the window each review saw, and the same an hour later
    cf = {c["metric"]: c for c in confounds(rows)}
    tok_comp = spearman_perm([r["tokens_added_ktok"] for r in rows], [r["compactions_in_window"] for r in rows])
    out = OUT / "fig_score_timeline.png"
    save_figure(fig, out, args=a, inputs=[str(DATA)] + [str(x) for x in LOGS],
                data=[str(OUT / n) for n in ("window_metrics.csv", "correlations.csv", "confounds.csv",
                                              "group_split.csv", "report_numbers.json")])
    # the statistics go in the caption file, not on the figure: a generated block between markers,
    # written after the save so a new report folder has the caption draft to write into
    caption_stats(OUT / "fig_score_timeline.caption.md", [
        f"- {prim['pi_messages']['description']} in the window: {fmt(prim['pi_messages'])} "
        f"(every window one hour later: {fmt(late['pi_messages'])});",
        f"- {prim['tokens_added_ktok']['description']}: {fmt(prim['tokens_added_ktok'])};",
        f"- {comp['description']}: {fmt(comp)};",
        f"- {prim['share_active_within_2h_of_compaction']['description']}: {fmt(prim['share_active_within_2h_of_compaction'])};",
        f"- the chain from messages to compactions: PI messages against tokens added, rho "
        f"{cf['tokens_added_ktok']['spearman_rho_with_pi_messages']:+.2f}, p {cf['tokens_added_ktok']['permutation_p']:.2f}; "
        f"tokens added against compactions in the window, rho {tok_comp[0]:+.2f}, p {tok_comp[1]:.2f}."], n_f,
        "reviews" if data.get("review_fired") is not None else "firings")
    print(f"wrote {out.name}, window_metrics.csv, correlations.csv, confounds.csv, group_split.csv, report_numbers.json")
    for c in cors:
        print(f"  {c['window']:13s} {c['metric']:32s} rho {c['spearman_rho_with_score']:+.2f}  p {c['permutation_p']:.3f}")
    return 0


def configure(a) -> None:
    """Set the module's paths from the command line."""
    global OUT, CASE, CASE_NAME, LOGS, LEDGERS, LAPSES, DATA, LOG_FIRINGS
    OUT = Path(a.out_dir).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    CASE = Path(a.case).resolve()
    CASE_NAME = CASE.name
    LOGS = sorted(Path(x).resolve() for x in a.logs)
    lf = getattr(a, "log_firings", None)
    if lf and len(lf) != len(a.logs):
        raise SystemExit(f"--log-firings gives {len(lf)} tokens for {len(a.logs)} logs: one per log, in the order given")
    by_log = {Path(x).resolve(): parse_log_firings(t) for x, t in zip(a.logs, lf)} if lf else None
    LOG_FIRINGS = [by_log[p] for p in LOGS] if by_log else None
    LEDGERS = [Path(x) for x in (a.ledger or sorted((CASE / "memory").glob("run_records_r*.json")))]
    LAPSES = Path(a.lapses).resolve() if a.lapses else None
    DATA = OUT / "timeline_data.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("extract", "plot"):
        s = sub.add_parser(name)
        s.add_argument("--case", required=True, help="use_cases/<Model>_<Case>")
        s.add_argument("--logs", nargs="+", required=True,
                       help="the series' self-review logs: one log scored row by row, or one log per firing")
        s.add_argument("--out-dir", required=True, help="the report folder")
        s.add_argument("--lapses", help="a lapse table (TSV); default: the logs' `dated by` column")
        s.add_argument("--log-firings", nargs="+",
                       help="one token per log, in the order of --logs: the firing it answers (1-based), several "
                            "joined by '+', or '-' for a review run by hand; default: one log per firing")
        if name == "extract":
            s.add_argument("--transcript", type=Path, required=True, help="the session transcript (.jsonl)")
            s.add_argument("--since", required=True, help="git log --since boundary, e.g. 2026-10-21T21:00:00-07:00")
            s.add_argument("--ledger", nargs="*", help="run ledgers (default: <case>/memory/run_records_r*.json)")
    a = ap.parse_args(argv)
    if not hasattr(a, "ledger"):
        a.ledger = None
    configure(a)
    return cmd_extract(a) if a.cmd == "extract" else cmd_plot(a)


if __name__ == "__main__":
    sys.exit(main())
