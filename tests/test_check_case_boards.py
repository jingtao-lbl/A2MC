"""The case-state checker validates case boards at commit, and flags a person's item left in the round state.

visibility: public

`tools/check_workflow_state_offline.py` (pre-commit check 9) gains two checks from the case-board
plan (dev log 20261120p, steps 7 and 9): `check_boards`, an ERROR for a board that fails
`case_state.py check` when that case's board or TODO.md is staged and a WARNING otherwise; and
`_check_person_threads`, a WARNING for an open thread addressed to a person in a case that has a
board. Each test points the module's ROOT at a scratch repository.

Author: Jing Tao with Claude on Perlmutter.
"""
import importlib.util
import json
import sys
from pathlib import Path

from tools import case_state

REPO = Path(__file__).resolve().parents[1]
CASE = "Mod_Site"


def _checker(monkeypatch, root):
    spec = importlib.util.spec_from_file_location("_cwso_boards", REPO / "tools" / "check_workflow_state_offline.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "ROOT", root)
    return m


def scratch(tmp_path, threads, board=True):
    root = tmp_path / "repo"
    case = root / "use_cases" / CASE
    (case / "memory").mkdir(parents=True)
    (case / "research_plan.md").write_text("# plan\n")
    st = {"calibration_round": 1, "open_threads": threads}
    path = case / "memory" / "workflow_state_offline_r01.json"
    path.write_text(json.dumps(st))
    if board:
        case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    return root, case, str(path), st


def test_a_persons_thread_in_a_case_with_a_board_warns(tmp_path, monkeypatch):
    root, case, path, st = scratch(tmp_path, [{"id": "review", "next_action": "PI: read the plan"},
                                              {"id": "work", "next_action": "score the arms"}])
    w = _checker(monkeypatch, root)._check_person_threads(path, st)
    assert len(w) == 1 and "review" in w[0] and "work" not in w[0] and "case_state.py add" in w[0]


def test_check_one_runs_the_person_thread_check(tmp_path, monkeypatch):
    root, case, path, st = scratch(tmp_path, [{"id": "review", "next_action": "PI: read the plan"}])
    _errors, warnings = _checker(monkeypatch, root).check_one(path)
    assert any("addressed to a" in w and "review" in w for w in warnings)


def test_without_a_board_the_round_state_is_still_the_home(tmp_path, monkeypatch):
    root, case, path, st = scratch(tmp_path, [{"id": "review", "next_action": "PI: read the plan"}], board=False)
    assert _checker(monkeypatch, root)._check_person_threads(path, st) == []


def test_a_broken_board_blocks_only_the_commit_that_stages_it(tmp_path, monkeypatch):
    root, case, path, st = scratch(tmp_path, [])
    (case / "TODO.md").write_text((case / "TODO.md").read_text() + "- [ ] my own line\n")
    m = _checker(monkeypatch, root)
    errs, warns = m.check_boards(staged=[f"use_cases/{CASE}/TODO.md"])
    assert len(errs) == 1 and "fails its check" in errs[0] and warns == []
    errs, warns = m.check_boards(staged=["use_cases/Other_Case/memory/logs/x.md"])
    assert errs == [] and len(warns) == 1


def test_a_valid_board_says_nothing(tmp_path, monkeypatch):
    root, case, path, st = scratch(tmp_path, [])
    assert _checker(monkeypatch, root).check_boards(staged=[f"use_cases/{CASE}/CASE_STATE.json"]) == ([], [])


def test_main_fails_on_a_board_error_even_with_no_round_state(tmp_path, monkeypatch, capsys):
    root, case, path, st = scratch(tmp_path, [])
    Path(path).unlink()
    m = _checker(monkeypatch, root)
    monkeypatch.setattr(m, "check_boards", lambda staged=None: (["Mod_Site: case board fails its check (1): x"], []))
    monkeypatch.setattr(sys, "argv", ["check_workflow_state_offline.py"])
    assert m.main() == 1
    assert "case boards" in capsys.readouterr().out
