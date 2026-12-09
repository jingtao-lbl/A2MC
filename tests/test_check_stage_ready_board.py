"""The setup router reads the two setup gates from the case board instead of asking for them by hand.

visibility: public

`tools/check_stage_ready.py::_board_rows` (case-board plan, dev log 20261120p, step 5): with no
`CASE_STATE.json`, an INFO row naming the `init` command and the case's model; with a board, GATE 1
and GATE 2 as rows (passed by review PASS, by delegation INFO, otherwise FAIL) plus the board's own
`check`; and `--case` stops printing the two gates as `?` lines when the board records them. Each
test points the module's ROOT at a scratch repository holding one case.

Author: Jing Tao with Claude on Perlmutter.
"""
import importlib.util
import json
import sys
from pathlib import Path

from tools import case_state

REPO = Path(__file__).resolve().parents[1]
CASE = "Mod_Site"
LOG = "use_cases/Mod_Site/memory/logs/20261120a_Session.md"


def _router(monkeypatch, root):
    spec = importlib.util.spec_from_file_location("_csr_board", REPO / "tools" / "check_stage_ready.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "ROOT", root)
    return m


def scratch(tmp_path):
    root = tmp_path / "repo"
    case = root / "use_cases" / CASE
    (case / "memory" / "logs").mkdir(parents=True)
    (case / "config").mkdir()
    (case / "config" / "mod_site_config.sh").write_text('export A2MC_MODEL="mod"\n')
    (case / "research_plan.md").write_text("# plan\n")
    (case / "memory" / "workflow_state_offline_r01.json").write_text(json.dumps({"open_threads": []}))
    (root / LOG).write_text("# Session\n\n> do not wait for me, go ahead\n> the design is agreed\n")
    return root, case


def rows(m, case):
    return {label: (status, detail) for status, label, detail in m._board_rows(case)}


def test_no_board_names_the_init_command_with_the_cases_model(tmp_path, monkeypatch):
    root, case = scratch(tmp_path)
    r = rows(_router(monkeypatch, root), case)
    status, detail = r["case board"]
    assert status == "INFO" and f"init --case {CASE} --model mod" in detail


def test_the_case_audit_carries_the_board_rows(tmp_path, monkeypatch):
    root, case = scratch(tmp_path)
    case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    labels = [label for _s, label, _d in _router(monkeypatch, root).stage3_rows(CASE)]
    assert "GATE 1: research plan approved" in labels and "case board valid (case_state.py check)" in labels


def test_pending_gates_fail_and_a_valid_board_passes(tmp_path, monkeypatch):
    root, case = scratch(tmp_path)
    case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    r = rows(_router(monkeypatch, root), case)
    assert r["GATE 1: research plan approved"][0] == "FAIL"
    assert r["GATE 2: parameter list and ensemble design agreed"][0] == "FAIL"
    assert r["case board valid (case_state.py check)"][0] == "PASS"


def test_a_delegated_gate_is_info_and_a_reviewed_one_passes(tmp_path, monkeypatch):
    root, case = scratch(tmp_path)
    case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    case_state.main(["gate", "--case", CASE, "G1", "passed_by_delegation", "--confirmed-by", "PI",
                     "--where", f"file:{LOG}:3", "--quote", "do not wait for me, go ahead"], repo=root)
    case_state.main(["gate", "--case", CASE, "G2", "passed_by_review", "--confirmed-by", "PI",
                     "--where", f"file:{LOG}:4", "--quote", "the design is agreed"], repo=root)
    r = rows(_router(monkeypatch, root), case)
    assert r["GATE 1: research plan approved"][0] == "INFO" and "review is still owed" in r["GATE 1: research plan approved"][1]
    assert r["GATE 2: parameter list and ensemble design agreed"][0] == "PASS"


def test_a_hand_edited_view_fails_the_board_row(tmp_path, monkeypatch):
    root, case = scratch(tmp_path)
    case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    (case / "TODO.md").write_text((case / "TODO.md").read_text() + "- [ ] my own line\n")
    r = rows(_router(monkeypatch, root), case)
    assert r["case board valid (case_state.py check)"][0] == "FAIL"


def test_the_gates_leave_the_hand_confirm_list_when_the_board_records_them(tmp_path, monkeypatch, capsys):
    root, case = scratch(tmp_path)
    m = _router(monkeypatch, root)
    monkeypatch.setattr(sys, "argv", ["check_stage_ready.py", "--case", CASE])
    m.main()
    assert "? GATE 1: research_plan.md approved by the user" in capsys.readouterr().out
    case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    m.main()
    out = capsys.readouterr().out
    assert "? GATE 1" not in out and "GATE 1: research plan approved" in out
