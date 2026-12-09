"""The session-start snapshot shows a person's action as waiting on them, and the active case's board.

visibility: public

`case_next_and_board` in `.claude/hooks/session-start.py` (case-board plan, dev log 20261120p, steps
C and 6): a thread addressed to a person is never printed with "execute it"; NEXT is the first
thread the agent can act on; the resolver's action is printed with it; a case with no
`CASE_STATE.json` gets the `init` command, and one with a board gets its counts. Each test builds a
scratch repository root whose `tools/` and `models/` link to this repository's.

Author: Jing Tao with Claude on Perlmutter.
"""
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "session-start.py"
CASE = "Mod_Site"
THREADS = [{"id": "review", "next_action": "PI: read the research plan"},
           {"id": "work", "next_action": "score the cycle's arms against their bars"}]


def _hook():
    spec = importlib.util.spec_from_file_location("_session_start_board", HOOK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def scratch(tmp_path, tools=("tools", "models")):
    root = tmp_path / "repo"
    case = root / "use_cases" / CASE
    (case / "memory").mkdir(parents=True)
    (case / "config").mkdir()
    (case / "config" / "mod_site_config.sh").write_text('export A2MC_MODEL="mod"\n')
    for name in tools:
        (root / name).symlink_to(REPO / name)
    st = {"calibration_round": 1, "current_phase": "testing", "experiment_count": 2,
          "max_experiments": 10, "converged": False, "open_threads": THREADS}
    path = case / "memory" / "workflow_state_offline_r01.json"
    path.write_text(json.dumps(st))
    return root, str(path), st


def lines_for(root, path, st):
    out = []
    _hook().case_next_and_board(str(root), CASE, path, st, out)
    return out


def test_a_persons_action_waits_and_next_is_the_agents_own(tmp_path):
    out = lines_for(*scratch(tmp_path))
    assert any("WAITING ON A PERSON" in l and "PI: read the research plan" in l for l in out)
    assert any("NEXT: score the cycle's arms" in l and "execute it" in l for l in out)
    assert not any("PI: read" in l and "execute it" in l for l in out)


def test_the_resolvers_action_is_printed(tmp_path):
    out = lines_for(*scratch(tmp_path))
    assert any(l.strip().startswith("resolver: run_phase testing") for l in out)


def test_a_case_with_no_board_gets_the_init_command_with_its_model(tmp_path):
    out = lines_for(*scratch(tmp_path))
    assert any("has no case board yet" in l and f"init --case {CASE} --model mod" in l for l in out)


def test_a_case_with_a_board_gets_its_counts(tmp_path):
    root, path, st = scratch(tmp_path)
    from tools import case_state
    case_state.main(["init", "--case", CASE, "--model", "mod"], repo=root)
    out = lines_for(root, path, st)
    assert any(l.strip().startswith("board: ") and "waiting on the PI" in l for l in out)
    assert not any("no case board" in l for l in out)


def test_without_the_board_tool_the_old_wording_returns_and_nothing_raises(tmp_path):
    root, path, st = scratch(tmp_path, tools=("models",))
    (root / "tools").mkdir()
    (root / "tools" / "workflow_state_offline.py").symlink_to(REPO / "tools" / "workflow_state_offline.py")
    out = lines_for(root, path, st)
    assert any("NEXT: PI: read the research plan" in l for l in out)
    assert not any("board" in l for l in out)
