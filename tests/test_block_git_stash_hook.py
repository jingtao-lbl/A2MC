"""Tests for .claude/hooks/block-git-stash.py, which refuses a `git stash` that changes the tree or deletes a stash.

visibility: public

The REAL hook is run as a subprocess under the system `python3` with a bare PATH, as the harness
runs it. Controls that must FAIL the command: every form that takes changes out of the tree or
deletes a stash, however it is wrapped. Controls that must pass: the forms that read or put work
back, commands that only mention the words, a declared override, and a broken payload, which must
exit 0 and print nothing.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_block_git_stash_hook.py --basetemp=tmp/pytest_block_git_stash

Author: Jing Tao with Claude
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".claude" / "hooks" / "block-git-stash.py"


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
        return None, ""
    h = json.loads(out)["hookSpecificOutput"]
    return h["permissionDecision"], h["permissionDecisionReason"]


REFUSED = [
    "git stash",
    "git stash push",
    "git stash push -m wip",
    "git stash save wip",
    "git stash -u",
    "git stash -q -- tools/check_setup_ready.py",
    "git stash -- use_cases/EcoSIM_template",
    "git -C /some/clone stash",
    "git stash drop",
    "git stash clear",
    "cd repo && git stash",
    "ls; git stash -q",
    "python check.py | tail -3; ( git stash -q -- tools/x.py 2>/dev/null; echo done ) > /dev/null 2>&1; true",
    "sudo git stash",
    "FOO=1 git stash",
    "echo start\ngit stash\necho end",
]

ALLOWED = [
    "git stash list",
    "git stash list | head -3",
    "git stash show --stat stash@{0}",
    "git stash pop",
    "git stash apply stash@{0}",
    "git stash branch rescue",
    "git status --short",
    'echo "never run git stash here"',
    "git grep -n 'git stash' -- .claude/hooks",
    "git log --grep stash --oneline",
    "cat > tmp/msg.txt <<'M'\nRestore the file\n\ngit stash was run by mistake\nM\ngit commit -F tmp/msg.txt",
    "python tools/script_effects.py scripts/x.py   # lists a stash call",
]


@pytest.mark.parametrize("cmd", REFUSED)
def test_a_stash_that_changes_the_tree_or_deletes_one_is_refused(cmd):
    decision, reason = _decision(cmd)
    assert decision == "deny", cmd
    assert "git worktree add" in reason and "STASH_OVERRIDE" in reason


@pytest.mark.parametrize("cmd", ALLOWED)
def test_reading_restoring_and_mentioning_are_allowed(cmd):
    assert _decision(cmd) == (None, ""), cmd


def test_a_declared_override_with_a_reason_is_allowed():
    assert _decision('STASH_OVERRIDE="the PI asked for this stash" git stash -- a.py') == (None, "")


def test_an_override_without_a_real_reason_is_still_refused():
    assert _decision('STASH_OVERRIDE="ok" git stash')[0] == "deny"
    assert _decision("STASH_OVERRIDE= git stash")[0] == "deny"


def test_an_override_on_another_command_does_not_cover_the_stash():
    assert _decision('STASH_OVERRIDE="a long enough reason" ls; git stash')[0] == "deny"


def test_the_reason_names_the_form_that_was_refused():
    assert "`git stash drop`" in _decision("git stash drop")[1]


def test_a_non_bash_payload_is_ignored():
    out = _hook({"tool_name": "Write", "tool_input": {"file_path": "a", "content": "git stash"}})
    assert out == ""


@pytest.mark.parametrize("payload", ["", "not json", "{}", '{"tool_name": "Bash"}',
                                     '{"tool_name": "Bash", "tool_input": null}'])
def test_a_broken_payload_never_breaks_the_command(payload):
    assert _hook(payload) == ""
