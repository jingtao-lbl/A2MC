"""Tests for the cited-stem check in tools/check_offline_log_evidence.py: a phase-log stem a log names must start a real log or results folder.

visibility: public

The check FAILS a log that names a stem whose descriptor was mistyped or shortened, which is how a phase-6 log
reached a commit citing a diagnosis that does not exist; it must PASS the exact stem, a prefix of it (the case
logs' shorthand), and a stem from another case, and it must leave logs dated before the rule alone.

Run: ~/a2mc_env/bin/python -m pytest tests/test_offline_log_evidence_stems.py

Author: Jing Tao with Claude Code
"""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

cole = pytest.importorskip("check_offline_log_evidence")

REAL = "20261127a_phase3_diagnosis_r01_c01_iter01_what_holds_the_shrub_back"
OTHER_CASE = "20261120c_phase6_refinement_r02_c03_the_other_case_s_finding"


def _tree(tmp_path, stem, text):
    """A use_cases/ tree with one real diagnosis log and folder, one log in another case, and the log under test."""
    root = tmp_path / "repo"
    case = root / "use_cases" / "EcoSIM_Demo"
    for s in (REAL, stem):
        (case / "memory" / "phase_results" / s).mkdir(parents=True, exist_ok=True)
        (case / "memory" / "phase_results" / s / "data.csv").write_text("x\n")
    (case / "memory" / "logs").mkdir(parents=True, exist_ok=True)
    (case / "memory" / "logs" / f"{REAL}.md").write_text("# the real diagnosis\n")
    other = root / "use_cases" / "PFLOTRAN_Other" / "memory" / "logs"
    other.mkdir(parents=True)
    (other / f"{OTHER_CASE}.md").write_text("# a log in another case\n")
    log = case / "memory" / "logs" / f"{stem}.md"
    log.write_text(text)
    getattr(cole, "_KNOWN_STEMS", {}).clear()   # the cache of known stems, reset per tree
    return log, root


def _stem_errors(log, root):
    errs, _ = cole.check_log(log, root)
    return [e for e in errs if "starts no log or results folder" in e]


NEW = "20261127b_phase4_hypothesis_r01_c01_iter01_does_the_shrub_hold"


def test_a_mistyped_descriptor_is_refused(tmp_path):
    wrong = "20261127a_phase3_diagnosis_r01_c01_iter01_what_holds_the_shrubs"
    log, root = _tree(tmp_path, NEW, f"Inherited from the diagnosis `{wrong}` and its `data.csv`.\n")
    errs = _stem_errors(log, root)
    assert len(errs) == 1 and wrong in errs[0]


def test_the_exact_stem_a_prefix_and_another_case_pass(tmp_path):
    text = (f"Inherited from `{REAL}` (`data.csv`), the cycle's diagnosis `20261127a_phase3_diagnosis`, "
            f"and the other case's `{OTHER_CASE}`.\n")
    log, root = _tree(tmp_path, NEW, text)
    assert _stem_errors(log, root) == []


def test_a_log_dated_before_the_rule_is_exempt(tmp_path):
    old = "20261126b_phase4_hypothesis_r01_c01_iter01_does_the_shrub_hold"
    wrong = "20261126a_phase3_diagnosis_r01_c01_iter01_a_stem_nobody_wrote"
    log, root = _tree(tmp_path, old, f"Inherited from `{wrong}` (`data.csv`).\n")
    assert _stem_errors(log, root) == []
