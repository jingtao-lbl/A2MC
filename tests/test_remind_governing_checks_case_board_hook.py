"""The edit-time reminder says a case board and its TODO.md change only through tools/case_state.py.

visibility: public

Runs the REAL `.claude/hooks/remind-governing-checks.py` under the system `python3` with
`PATH=/usr/bin:/bin`, as the harness does (case-board plan, dev log 20261120p, step 10).

Author: Jing Tao with Claude on Perlmutter.
"""
import json
import subprocess
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "remind-governing-checks.py"


def remind(rel):
    payload = {"tool_input": {"file_path": str(REPO / rel)}, "session_id": "test-" + uuid.uuid4().hex}
    out = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                         env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(REPO)}, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)["hookSpecificOutput"]["additionalContext"] if out.stdout.strip() else ""


def test_a_case_board_and_its_view_get_the_reminder():
    for rel in ("use_cases/Mod_Site/CASE_STATE.json", "use_cases/Mod_Site/TODO.md"):
        text = remind(rel)
        assert "CASE BOARD" in text and "tools/case_state.py" in text, rel


def test_a_todo_file_elsewhere_does_not():
    assert "CASE BOARD" not in remind("use_cases/Mod_Site/memory/TODO.md")
    assert "CASE BOARD" not in remind("TODO.md")


def test_a_broken_payload_is_silent():
    out = subprocess.run(["python3", str(HOOK)], input="{not json", capture_output=True, text=True,
                         env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(REPO)}, timeout=60)
    assert out.returncode == 0 and out.stdout == ""
