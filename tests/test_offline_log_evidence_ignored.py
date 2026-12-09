"""Tests for the ignored-citation check in tools/check_offline_log_evidence.py: a cited artifact git ignores is refused.

visibility: public

The check FAILS a log that cites a file which exists on disk but which git ignores and does not track, because the
commit then carries the citation without the file; it must PASS a cited file git keeps, a cited file that matches an
ignore pattern but is tracked, and a log dated before the rule.

Run: ~/a2mc_env/bin/python -m pytest tests/test_offline_log_evidence_ignored.py

Author: Jing Tao with Claude Code
"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

cole = pytest.importorskip("check_offline_log_evidence")

NEW = "20261127r_phase3_diagnosis_r01_c05_iter01_what_holds_the_lichen"
OLD = "20261126r_phase3_diagnosis_r01_c05_iter01_what_holds_the_lichen"


def _git(root, *args):
    subprocess.run(["git", "-C", str(root)] + list(args), check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)


def _tree(tmp_path, stem, cited, force_track=False):
    """A git repository holding a case log that cites `cited` in its own results folder, beside a .gitignore that
    ignores `*_status.txt`; the cited file exists, and is tracked only when force_track is set."""
    root = tmp_path / "repo"
    case = root / "use_cases" / "EcoSIM_Demo"
    folder = case / "memory" / "phase_results" / stem
    folder.mkdir(parents=True)
    (folder / cited).write_text("readings\n")
    (case / "memory" / "logs").mkdir(parents=True)
    (root / ".gitignore").write_text("**/*_status.txt\n")
    log = case / "memory" / "logs" / f"{stem}.md"
    log.write_text(f"The readings are in `../phase_results/{stem}/{cited}`.\n")
    _git(root, "init", "-q")
    if force_track:
        _git(root, "add", "-f", str(folder / cited))
    getattr(cole, "_KNOWN_STEMS", {}).clear()
    return log, root


def _ignored_errors(log, root):
    errs, _ = cole.check_log(log, root)
    return [e for e in errs if "git IGNORES" in e]


def test_a_cited_file_git_ignores_is_refused(tmp_path):
    log, root = _tree(tmp_path, NEW, "readings_c05i1_status.txt")
    errs = _ignored_errors(log, root)
    assert len(errs) == 1 and "readings_c05i1_status.txt" in errs[0] and ".gitignore" in errs[0]


def test_a_cited_file_git_keeps_passes(tmp_path):
    log, root = _tree(tmp_path, NEW, "readings_c05i1_stand.txt")
    assert _ignored_errors(log, root) == []


def test_a_tracked_file_matching_a_pattern_passes(tmp_path):
    log, root = _tree(tmp_path, NEW, "readings_c05i1_status.txt", force_track=True)
    assert _ignored_errors(log, root) == []


def test_a_log_dated_before_the_rule_is_exempt(tmp_path):
    log, root = _tree(tmp_path, OLD, "readings_c05i1_status.txt")
    assert _ignored_errors(log, root) == []


P5 = "20261127q_phase5_testing_r01_c05_four_arms_in_flight"


def test_a_monitoring_claim_backed_only_by_an_ignored_state_file_is_warned(tmp_path):
    """Fails if the snapshot check counts a watcher state file git ignores, which never reaches the commit,
    or if it still warns once a copy is archived under a name git keeps."""
    root = tmp_path / "repo"
    case = root / "use_cases" / "EcoSIM_Demo"
    rt = case / "memory" / "phase_results" / P5 / "run_tracking"
    rt.mkdir(parents=True)
    (rt / "arm_V0.watch_state.json").write_text("{}\n")
    (case / "memory" / "logs").mkdir(parents=True)
    log = case / "memory" / "logs" / f"{P5}.md"
    log.write_text("## Monitoring Armed\n\nThree layers, one watcher per arm, armed at submission.\n")
    (root / ".gitignore").write_text("**/*watch_state.json\n")
    _git(root, "init", "-q")
    getattr(cole, "_KNOWN_STEMS", {}).clear()

    def warned():
        return [w for w in cole.check_log(log, root)[1] if "STATE-FILE" in w]
    assert len(warned()) == 1
    (rt / "state_arm_V0_final.json").write_text("{}\n")
    assert warned() == []
