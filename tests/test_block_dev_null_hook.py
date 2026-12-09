"""Tests for .claude/hooks/block-dev-null.py, which refuses a Bash command that uses /dev/null.

visibility: public

The REAL hook is run as a subprocess under the system `python3` with a bare PATH, as the harness
runs it. Controls that must FAIL the command: every redirect form, an argument, the string inside
`bash -c` and `python -c`, and the body of a here-document fed to an interpreter. Controls that must
pass: commands without the string, a here-document that is text (a commit message, a file's content),
a declared override, a too-short override, and a broken payload, which must exit 0 and print nothing.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_block_dev_null_hook.py --basetemp=tmp/pytest_block_dev_null

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".claude" / "hooks" / "block-dev-null.py"


def _hook(payload) -> str:
    r = subprocess.run(["python3", str(HOOK)],
                       input=payload if isinstance(payload, str) else json.dumps(payload),
                       capture_output=True, text=True, timeout=30,
                       env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(REPO)})
    assert r.returncode == 0, r.stderr
    return r.stdout


def _decision(cmd: str):
    out = _hook({"tool_name": "Bash", "session_id": "t", "tool_input": {"command": cmd}})
    if not out.strip():
        return None
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"]


REFUSED = [
    "ls 2>/dev/null",
    "ls >/dev/null",
    "ls > /dev/null 2>&1",
    "ls &>/dev/null",
    "cmd < /dev/null",
    "grep -n x file 2>/dev/null | head",
    "sbatch --output=/dev/null job.sh",
    "cp report.txt /dev/null",
    "bash -c 'ls 2>/dev/null'",
    "python3 -c \"open('/dev/null','w')\"",
    "python3 - <<'EOF'\nimport subprocess\nsubprocess.run(['ls'], stdout=open('/dev/null', 'w'))\nEOF",
    "~/a2mc_env/bin/python - <<EOF\nimport os\nos.system('ls > /dev/null')\nEOF",
    "bash <<EOF\nls 2>/dev/null\nEOF",
    "DEVNULL_OVERRIDE=\"short\" ls 2>/dev/null",
]

ALLOWED = [
    "ls -l tmp",
    "ls > tmp/listing.txt 2>&1",
    "git commit -q -F - <<'EOF'\nNo more /dev/null redirects in ad-hoc commands\nEOF",
    "cat > tmp/note.md <<'EOF'\nthe launcher writes to /dev/null by default\nEOF",
    "DEVNULL_OVERRIDE=\"searching the hooks for the string\" git grep -n /dev/null -- .claude",
    "echo devnull is fine as a word",
]


@pytest.mark.parametrize("cmd", REFUSED)
def test_refuses_a_use_of_dev_null(cmd):
    assert _decision(cmd) == "deny", cmd


@pytest.mark.parametrize("cmd", ALLOWED)
def test_allows_a_command_that_does_not_use_it(cmd):
    assert _decision(cmd) is None, cmd


def test_the_reason_names_the_alternative_and_the_override():
    out = json.loads(_hook({"tool_name": "Bash", "session_id": "t", "tool_input": {"command": "ls 2>/dev/null"}}))
    reason = out["hookSpecificOutput"]["permissionDecisionReason"]
    assert "tmp/" in reason and "DEVNULL_OVERRIDE" in reason


def test_another_tool_is_never_refused():
    assert not _hook({"tool_name": "Write", "tool_input": {"file_path": "x", "content": "2>/dev/null"}}).strip()


def test_a_broken_payload_exits_zero_and_prints_nothing():
    assert _hook("not json") == ""
