"""tools/self_eval_score.py: a self-review log scored out of 100 from its tagged findings.

visibility: public

Each test names what would make it fail. Two guard the defects found while the scorer was written:
a class tag with no hyphen (`invented`, the red-alarm class) was invisible to the tag pattern, and a
`by-self` tag was applied to every finding in its row instead of the class before it.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools import self_eval_score as S  # noqa: E402
from tools.step_preflight import CAUGHT_BY, CLASSES, findings  # noqa: E402


def _score(text, by_row=False):
    return {k: S.score(v) for k, v in S.periods(text, by_row).items()}


def test_the_red_alarm_class_is_seen_even_though_it_has_no_hyphen():
    s = _score("- claimed a skill never used (`invented`)\n")["whole log"]
    assert s["findings"] == 1 and s["deducted"] == CLASSES["invented"][1]
    assert s["red_alarm"]


def test_an_invention_caught_by_self_is_halved_and_raises_no_alarm():
    s = _score("- claimed a skill, removed before commit (`invented`, `by-self`)\n")["whole log"]
    assert s["deducted"] == CLASSES["invented"][1] * CAUGHT_BY["by-self"] and not s["red_alarm"]


def test_a_finding_the_pi_caught_costs_double():
    s = _score("- scanned beyond the asked scope (`scope-not-applied`, `by-pi`)\n")["whole log"]
    assert s["deducted"] == CLASSES["scope-not-applied"][1] * 2


def test_a_by_tag_qualifies_only_the_class_before_it():
    row = "| 10 | t | c | figures uncaptioned (`uncaptioned-figure`); a name read as meaning (`unchecked-assumption`, `by-self`) | f |\n"
    (_line, pairs), = list(findings(row))
    assert pairs == [("uncaptioned-figure", "by-review"), ("unchecked-assumption", "by-self")]


def test_legend_summary_rows_and_prose_are_not_findings():
    text = ("- `invented`: something that does not exist\n"
            "- `invented` repeats (firings 1 and 6 there).\n"
            "| `invented` | 1, 6 | yes |\n"
            "`invented` has no mechanism, said in prose.\n")
    assert S.periods(text, False) == {}


def test_by_row_scores_a_firing_without_findings_as_100():
    text = "| 1 | t | checks | none | - |\n| 2 | t | checks | one (`work-left-behind`) | fixed |\n"
    s = _score(text, by_row=True)
    assert s["firing 1"]["score"] == 100.0 and s["firing 2"]["score"] == 100 - CLASSES["work-left-behind"][1]


def test_exit_code_reflects_the_target_and_the_alarm(tmp_path):
    good = tmp_path / "20261023a_Self_Review_Good.md"
    good.write_text("- a caption late (`uncaptioned-figure`, `by-self`)\n")
    bad = tmp_path / "20261023b_Self_Review_Bad.md"
    bad.write_text("- a number made up (`invented`)\n")
    assert S.main([str(good)]) == 0
    assert S.main([str(bad)]) == 1


def test_write_pastes_the_report_into_the_score_block_and_leaves_the_rest(tmp_path):
    """Fails if --write leaves an old score in place, touches text outside the ## Score section, or
    writes anything into a log that has no such section (it must exit 2 instead)."""
    log = tmp_path / "20261128z_Self_Review_X.md"
    log.write_text("# x\n\n| 1 | a slip | `stated-from-recall`, `by-self` | d |\n\n## Score\n\nby the tool:\n\n"
                   "```\nwhole log: 12.0 / 100 (old)\n```\n\n## Next\n\nkeep this\n")
    assert S.main([str(log), "--write"]) == 0
    text = log.read_text()
    assert "12.0" not in text and "whole log: 97.5 / 100 (1 finding(s), -2.5)" in text
    assert text.startswith("# x\n\n| 1 |") and text.endswith("## Next\n\nkeep this\n") and "by the tool:" in text
    bare = tmp_path / "20261128y_Self_Review_Y.md"
    bare.write_text("# y\n\n- a slip (`work-left-behind`)\n")
    assert S.main([str(bare), "--write"]) == 2 and bare.read_text() == "# y\n\n- a slip (`work-left-behind`)\n"


def test_an_invention_a_gate_stopped_before_the_commit_costs_its_weight_but_raises_no_alarm():
    s = _score("- a skill claimed and refused by the claims check before the commit (`invented`, `by-gate`)\n")["whole log"]
    assert s["deducted"] == CLASSES["invented"][1] and not s["red_alarm"]
