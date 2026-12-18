"""The benchmark-candidate builder reads real findings, ranks them, and covers every class and group.

visibility: public

Runs with no case: every log here is written by the test, so it passes on any branch.

What would make these FAIL:
  * a class legend row or a prose mention counted as a finding;
  * a lapse the PI caught ranked below one the review caught, for the same class;
  * one busy group taking every chosen slot of a class;
  * exit 0 when the globs match no log.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools import draft_benchmark_items as dbi  # noqa: E402
from tools.step_preflight import CLASSES  # noqa: E402

CLS = list(CLASSES)[0]


def _log(root: Path, group: str, name: str, rows) -> Path:
    p = root / group / "memory" / "logs" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "# Self-Review\n\n## Findings\n\n| # | what | class |\n|---|---|---|\n"
    body += "".join("| F%d | %s | %s |\n" % (i, what, tag) for i, (what, tag) in enumerate(rows, 1))
    body += "\n- `%s` is the class legend, not a finding\n\nA sentence naming `%s` in prose.\n" % (CLS, CLS)
    p.write_text(body)
    return p


def test_findings_are_read_and_a_legend_or_prose_is_not(tmp_path):
    _log(tmp_path, "alpha", "20260101a_Self_Review_X.md", [("a number stated that no script derives", "`%s`" % CLS)])
    rows, logs = dbi.gather([str(tmp_path / "*/memory/logs/*.md")], 3)
    assert len(logs) == 1 and len(rows) == 1
    assert rows[0]["group"] == "alpha" and rows[0]["class"] == CLS and "no script derives" in rows[0]["text"]


def test_a_lapse_the_pi_caught_outranks_one_the_review_caught(tmp_path):
    _log(tmp_path, "alpha", "20260101a_Self_Review_X.md",
         [("caught by the review", "`%s`" % CLS), ("caught by the PI", "`%s` `by-pi`" % CLS)])
    rows, _ = dbi.gather([str(tmp_path / "*/memory/logs/*.md")], 3)
    dbi.choose(rows, per_cell=1)
    chosen = [r for r in rows if r["chosen"]]
    assert len(chosen) == 1 and "the PI" in chosen[0]["text"]


def test_each_group_gets_its_own_candidates(tmp_path):
    _log(tmp_path, "alpha", "20260101a_Self_Review_X.md", [("lapse %d of alpha" % i, "`%s`" % CLS) for i in range(6)])
    _log(tmp_path, "beta", "20260101a_Self_Review_Y.md", [("the one lapse of beta", "`%s`" % CLS)])
    rows, _ = dbi.gather([str(tmp_path / "*/memory/logs/*.md")], 3)
    dbi.choose(rows, per_cell=2)
    by_group = {g: sum(r["chosen"] for r in rows if r["group"] == g) for g in ("alpha", "beta")}
    assert by_group == {"alpha": 2, "beta": 1}
    table = dbi.coverage(rows)
    assert "| alpha | beta | all |" in table and "6 (2)" in table and "1 (1)" in table


def test_no_log_is_an_error_and_a_run_writes_both_files(tmp_path):
    assert dbi.main(["--logs", str(tmp_path / "none/*.md"), "--out-dir", str(tmp_path / "out")]) == 1
    _log(tmp_path, "alpha", "20260101a_Self_Review_X.md", [("a lapse", "`%s`" % CLS)])
    assert dbi.main(["--logs", str(tmp_path / "*/memory/logs/*.md"), "--out-dir", str(tmp_path / "out"),
                     "--exclude-group", "nobody"]) == 0
    assert (tmp_path / "out" / "candidates.tsv").read_text().count("\n") == 2
    assert (tmp_path / "out" / "coverage.md").is_file()
