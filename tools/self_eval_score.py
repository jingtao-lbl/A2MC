#!/usr/bin/env python3
"""Score a self-review log out of 100 from its tagged findings: each finding deducts its class's weight, scaled by who caught it.

visibility: public

WHY. A self-evaluation that states its own score is a number with no script to derive it, which is
one of the mistakes it exists to catch. So the score is COMPUTED from the findings the self-review
log tags, with the weights defined once in `tools/step_preflight.py` (`CLASSES`):

    score = max(0, 100 - sum over findings of weight(class) x factor(caught by))

    caught by   `by-self`  0.5   by the agent in the course of the work, before any gate, commit or report
                `by-gate`  1.0   by a hook or a checker, BEFORE it reached a commit or a report
                (none)     1.0   it REACHED a commit or a report, and was caught afterwards
                `by-pi`    2.0   by the PI: every layer that should have caught it did not

A finding is a class tag in backticks in a table row or a list item (`step_preflight.findings`), so
the class legend, a summary row keyed on a class and a prose mention are not counted. An `invented`
finding that REACHED a commit or a report (untagged, or `by-pi`) is a RED ALARM whatever the
score. One a gate stopped first (`by-gate`) is not: the record never carried it.

The target is at least 90 (the `self-evals` skill). Below it, or on any red alarm, the review owes a
reflection on what went wrong and the mechanism that prevents it.

    python3 tools/self_eval_score.py <self-review log>              # one period: the whole log
    python3 tools/self_eval_score.py <log> --by-row                  # a retroactive log: per firing row
    python3 tools/self_eval_score.py <log> --write                   # and paste it into the log's ## Score

`--write` puts the printed report into the first fenced block of the log's `## Score` section, or adds
one there, so the score is pasted by the tool that computed it. A self-review log is a case log, and
the write gate refuses a shell edit of one; a run of this tool is not a shell edit.

Exit 0 when every period scores at least the target with no red alarm, 1 otherwise, 2 when `--write` finds
no `## Score` section.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.step_preflight import CAUGHT_BY, CLASSES, REACHED_THE_RECORD, findings  # noqa: E402

TARGET = 90
_ROW = re.compile(r"\s*\|\s*(\d+)\s*\|")


def score(found) -> dict:
    """Score a list of (line, [(class, caught_by), ...]) findings."""
    deductions, alarms = defaultdict(float), []
    n = 0
    for line, pairs in found:
        for c, by in pairs:
            n += 1
            deductions[(c, by)] += CLASSES[c][1] * CAUGHT_BY[by]
            if c == "invented" and by in REACHED_THE_RECORD:
                alarms.append(line.strip()[:160])
    total = sum(deductions.values())
    return {"score": max(0.0, 100.0 - total), "deducted": total, "findings": n,
            "deductions": dict(deductions), "red_alarm": alarms}


def periods(text: str, by_row: bool) -> dict:
    """{period: [findings]}: one period for the whole log, or one per numbered table row."""
    out = defaultdict(list)
    if by_row:                                            # a firing with no finding scores 100, not absent
        for line in text.splitlines():
            m = _ROW.match(line)
            if m:
                out[f"firing {m.group(1)}"]
    for f in findings(text):
        if by_row:
            m = _ROW.match(f[0])
            out[f"firing {m.group(1)}" if m else "outside the table"].append(f)
        else:
            out["whole log"].append(f)
    return out


def report(name: str, s: dict) -> str:
    lines = [f"{name}: {s['score']:.1f} / 100 ({s['findings']} finding(s), -{s['deducted']:.1f})"
             + ("  BELOW TARGET" if s["score"] < TARGET else "")
             + ("  RED ALARM" if s["red_alarm"] else "")]
    for (c, by), d in sorted(s["deductions"].items(), key=lambda kv: -kv[1]):
        lines.append(f"    -{d:.1f}  {c} ({by})")
    for a in s["red_alarm"]:
        lines.append(f"    RED ALARM: {a}")
    return "\n".join(lines)


def write_score(path: Path, text: str, block: str) -> bool:
    """Put `block` in the first fenced block of the log's `## Score` section, adding one when it has none.
    False when the log has no `## Score` section."""
    m = re.search(r"^## Score[^\n]*\n", text, re.M)
    if not m:
        return False
    nxt = re.search(r"^## ", text[m.end():], re.M)
    stop = m.end() + nxt.start() if nxt else len(text)
    sec = text[m.end():stop]
    fence = re.search(r"^```[^\n]*\n.*?^```[ \t]*$", sec, re.M | re.S)
    new = "```\n" + block + "\n```"
    sec = sec[:fence.start()] + new + sec[fence.end():] if fence else sec.rstrip("\n") + "\n\n" + new + "\n\n"
    path.write_text(text[:m.end()] + sec + text[stop:])
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", type=Path)
    ap.add_argument("--by-row", action="store_true", help="score each numbered table row as its own period")
    ap.add_argument("--write", action="store_true", help="also paste the report into the log's ## Score section")
    a = ap.parse_args(argv)
    text = a.log.read_text(errors="replace")
    per = periods(text, a.by_row)
    out, ok = [], True
    if not per:
        out.append(f"{a.log.name}: 100.0 / 100 (no findings tagged)")
    keys = sorted(per, key=lambda k: (not k.startswith("firing"), int(k.split()[1]) if k.startswith("firing") else 0))
    for k in keys:
        s = score(per[k])
        ok &= s["score"] >= TARGET and not s["red_alarm"]
        out.append(report(k, s))
    print("\n".join(out))
    if a.write and not write_score(a.log, text, "\n".join(out)):
        print(f"{a.log.name}: no '## Score' section to write into", file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
