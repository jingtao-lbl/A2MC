#!/usr/bin/env python3
"""A scheduled self-review series that has ended owes a self-evaluation report.

visibility: public

`calibration-discipline` sets the trigger and `self-evals` Step 6 writes the report: once the review's
cron is deleted, the series is over and its report is due. This reads a session transcript for every
cron that fired a self-review at least once and was then deleted, finds the case it reviewed, and
looks for a report folder `use_cases/<Model>_<Case>/reports/<YYYYMMDDx>_Self_Evaluation_<topic>/` holding a
markdown file and dated on or after the deletion (the folder's date, in the machine's local time).

  * a self-review cron is one whose firing prompt names `self-evals` or a self-review;
  * the case is every `use_cases/<Model>_<Case>` its prompt names, else every case directory whose name
    appears in the prompt; for a series whose prompt names no case (one that describes its case in
    words), the report is any case's report dated since the deletion whose markdown names the cron id;
  * a cron deleted before it ever fired is not a series, and a cron still running is not over.

    python3 tools/check_self_eval_report.py                          # this clone's newest session transcript
    python3 tools/check_self_eval_report.py --transcript <session .jsonl>

Exit 0 when every ended series has its report, 1 when one does not, 2 when no transcript is found.
The Stop hook `.claude/hooks/check-records-on-stop.py` runs the same check at the end of every turn.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELF_REVIEW = re.compile(r"self-evals|self[- ]review", re.I)
CASE_PATH = re.compile(r"use_cases/([A-Za-z0-9][A-Za-z0-9_.\-]*)")
REPORT_DIR = re.compile(r"^(\d{8})[a-z]{1,3}_.*self_evaluation", re.I)


def _t(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def ended_series(transcript: Path) -> list:
    """Every self-review cron in the transcript that fired at least once and was then deleted."""
    fired, deleted = {}, {}
    for line in Path(transcript).open(errors="replace"):
        if "scheduled_task_fire" not in line and "CronDelete" not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ts = d.get("timestamp")
        if d.get("subtype") == "scheduled_task_fire" and d.get("taskId"):
            s = fired.setdefault(d["taskId"], {"id": d["taskId"], "prompt": str(d.get("prompt") or ""), "fires": []})
            s["fires"].append(ts)
        elif d.get("type") == "assistant":
            for b in (d.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "CronDelete":
                    cid = str((b.get("input") or {}).get("id") or "")
                    if cid:
                        deleted.setdefault(cid, ts)
    out = []
    for cid, s in fired.items():
        if cid in deleted and SELF_REVIEW.search(s["prompt"]):
            out.append({**s, "deleted_at": deleted[cid]})
    return out


def cases_of(prompt: str, root: Path = ROOT) -> list:
    """The case(s) a review prompt names: its `use_cases/<Model>_<Case>` paths, else case names it mentions."""
    named = sorted(set(CASE_PATH.findall(prompt)))
    if named:
        return named
    base = root / "use_cases"
    known = [p.name for p in base.iterdir() if p.is_dir()] if base.is_dir() else []
    return sorted(n for n in known if n in prompt)


def report_for(case: str, deleted_at: str, root: Path = ROOT):
    """The newest self-evaluation report folder of the case dated on or after the deletion, or None."""
    day = _t(deleted_at).astimezone().strftime("%Y%m%d")
    reports = root / "use_cases" / case / "reports"
    if not reports.is_dir():
        return None
    hits = [p for p in reports.iterdir()
            if p.is_dir() and (m := REPORT_DIR.match(p.name)) and m.group(1) >= day and any(p.glob("*.md"))]
    return max(hits, key=lambda p: p.name) if hits else None


def report_naming_cron(cron_id: str, deleted_at: str, root: Path = ROOT):
    """For a series whose prompt names no case: the newest self-evaluation report folder in any case,
    dated on or after the deletion, whose markdown names the cron id, or None."""
    day = _t(deleted_at).astimezone().strftime("%Y%m%d")
    hits = []
    for reports in sorted((root / "use_cases").glob("*/reports")):     # one level of case folders
        for p in reports.iterdir():
            if (p.is_dir() and (m := REPORT_DIR.match(p.name)) and m.group(1) >= day
                    and any(cron_id in f.read_text(errors="replace") for f in p.glob("*.md"))):
                hits.append(p)
    return max(hits, key=lambda p: p.name) if hits else None


def problems(transcript: Path, root: Path = ROOT) -> list:
    """One line per ended self-review series with no report."""
    out = []
    for s in ended_series(transcript):
        when = _t(s["deleted_at"]).astimezone().strftime("%Y-%m-%d %H:%M")
        cases = cases_of(s["prompt"], root)
        if not cases:
            if report_naming_cron(s["id"], s["deleted_at"], root) is None:
                out.append(f"self-review cron {s['id']} ({len(s['fires'])} firing(s)) was deleted at {when}, and its "
                           f"prompt names no case, so its report is found by the cron id: write it (self-evals "
                           f"Step 6) in the reviewed case's reports/ as <date>x_Self_Evaluation_<topic>/, "
                           f"naming cron {s['id']} in its markdown")
            continue
        for case in cases:
            if report_for(case, s["deleted_at"], root) is None:
                out.append(f"{case}: the self-review series of cron {s['id']} ({len(s['fires'])} firing(s)) ended "
                           f"when the cron was deleted at {when}, and use_cases/{case}/reports/ holds no "
                           f"<date>x_Self_Evaluation_<topic>/ report dated since. Write it: self-evals Step 6, "
                           f"tools/self_eval_report.py, under write-report")
    return out


def newest_transcript():
    try:
        sys.path.insert(0, str(ROOT))
        from tools.check_skill_claims import transcript_dirs
    except Exception:
        return None
    files = sorted((f for d in transcript_dirs() for f in d.glob("*.jsonl")), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--transcript", type=Path, help="a session transcript (default: this clone's newest)")
    a = ap.parse_args(argv)
    t = a.transcript or newest_transcript()
    if t is None or not Path(t).is_file():
        print("check_self_eval_report: no session transcript found")
        return 2
    found = problems(Path(t))
    if not found:
        n = len(ended_series(Path(t)))
        print(f"✔ check_self_eval_report: {n} ended self-review series in {Path(t).name}, each with its report")
        return 0
    print("✘ check_self_eval_report:\n  - " + "\n  - ".join(found))
    return 1


if __name__ == "__main__":
    sys.exit(main())
