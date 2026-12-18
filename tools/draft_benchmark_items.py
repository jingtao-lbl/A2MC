#!/usr/bin/env python3
"""Draft agent-benchmark item candidates from the lapses that self-review logs record, ranked and counted by mistake class.

visibility: public

WHY. A benchmark item should come from a lapse an agent really made, not from a rule someone
thought of. Self-review logs already record those lapses as tagged findings, each with its mistake
class (`tools/step_preflight.py` `CLASSES`) and who caught it. This tool gathers them into the raw
material an item author works from. It does not write items: turning a lapse into a scenario a fresh
agent meets, with the points a correct answer contains, is authored work.

WHAT IT WRITES, into --out-dir:

    candidates.tsv   one row per finding: group, log, class, caught_by, priority, text
    coverage.md      findings per class and group, and the candidates chosen per cell

A GROUP is the folder a log belongs to: the path component --group-depth levels above the log file
(3 by default, which for `<root>/<group>/memory/logs/<log>.md` is the group folder). Nothing in this
file names a model, a case or a repository layout beyond that default.

PRIORITY is the class's weight times the factor for who caught it, as `tools/self_eval_score.py`
uses them: a lapse the PI had to catch ranks above one a gate stopped. Within a class and group the
--per-cell highest-priority findings are marked chosen, so every class and every group that has a
finding gets candidates, and one busy group cannot fill the file.

Usage:
    python3 tools/draft_benchmark_items.py --logs 'use_cases/*/memory/logs/*_Self_Review_*.md' \
        --out-dir tmp/benchmark_candidates [--per-cell 3] [--group-depth 3] [--exclude-group NAME ...]

Exit 0 when at least one finding was read, 1 when the globs matched no log or no log held a finding.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import glob
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.step_preflight import CAUGHT_BY, CLASSES, findings  # noqa: E402


def weight(cls: str) -> float:
    """The class's weight: CLASSES maps a class to (meaning, weight)."""
    value = CLASSES[cls]
    return float(value[1]) if isinstance(value, (tuple, list)) else float(value)


def clean(line: str) -> str:
    """A finding line as one cell of text: table pipes and runs of space collapsed."""
    text = re.sub(r"\s*\|\s*", " | ", line.strip().strip("|"))
    return re.sub(r"\s+", " ", text).strip(" |-*")


def gather(patterns, group_depth: int, exclude=()):
    """Every finding of every log the patterns match: a list of dict rows, and the logs read."""
    logs = sorted({p for pat in patterns for p in glob.glob(pat, recursive=False)})
    rows = []
    for log in logs:
        parts = Path(log).parts
        group = parts[-1 - group_depth] if len(parts) > group_depth else ""
        if group in exclude:
            continue
        for line, pairs in findings(Path(log).read_text(errors="replace")):
            for cls, by in pairs:
                rows.append({"group": group, "log": log, "class": cls, "caught_by": by,
                             "priority": weight(cls) * CAUGHT_BY.get(by, 1.0), "text": clean(line)})
    return rows, logs


def choose(rows, per_cell: int):
    """Mark the per_cell highest-priority distinct findings of each (class, group) cell as chosen."""
    cells = defaultdict(list)
    for r in rows:
        cells[(r["class"], r["group"])].append(r)
    for cell in cells.values():
        seen, n = set(), 0
        for r in sorted(cell, key=lambda r: (-r["priority"], r["log"])):
            key = r["text"][:80]
            r["chosen"] = n < per_cell and key not in seen
            if r["chosen"]:
                seen.add(key)
                n += 1
    return rows


def coverage(rows) -> str:
    """A markdown table: findings per class and group, with the chosen count in brackets."""
    groups = sorted({r["group"] for r in rows})
    total, picked = Counter(), Counter()
    for r in rows:
        total[(r["class"], r["group"])] += 1
        picked[(r["class"], r["group"])] += bool(r.get("chosen"))
    out = ["| class (weight) | " + " | ".join(groups) + " | all |", "|---|" + "---|" * (len(groups) + 1)]
    for cls in CLASSES:
        cells = ["%d (%d)" % (total[(cls, g)], picked[(cls, g)]) if total[(cls, g)] else "" for g in groups]
        n = sum(total[(cls, g)] for g in groups)
        out.append("| `%s` (%g) | %s | %d |" % (cls, weight(cls), " | ".join(cells), n))
    out.append("")
    out.append("Each cell: findings read (candidates chosen). %d findings in all, %d chosen."
               % (len(rows), sum(bool(r.get("chosen")) for r in rows)))
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--logs", action="append", required=True, help="a glob of self-review logs; repeatable")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--per-cell", type=int, default=3)
    ap.add_argument("--group-depth", type=int, default=3)
    ap.add_argument("--exclude-group", action="append", default=[])
    a = ap.parse_args(argv)

    rows, logs = gather(a.logs, a.group_depth, set(a.exclude_group))
    if not rows:
        print("no finding read: %d log(s) matched %s" % (len(logs), a.logs), file=sys.stderr)
        return 1
    choose(rows, a.per_cell)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cols = ("chosen", "group", "class", "caught_by", "priority", "log", "text")
    with open(out / "candidates.tsv", "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in sorted(rows, key=lambda r: (not r["chosen"], r["class"], r["group"], -r["priority"])):
            fh.write("\t".join(str(int(r[c]) if c == "chosen" else r[c]).replace("\t", " ") for c in cols) + "\n")
    (out / "coverage.md").write_text(coverage(rows))
    print("%d log(s), %d finding(s), %d chosen -> %s" % (len(logs), len(rows),
                                                         sum(r["chosen"] for r in rows), out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
