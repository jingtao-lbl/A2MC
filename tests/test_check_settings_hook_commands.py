"""check_settings_hook_commands: a hook command names its hook through the project-directory variable.

visibility: public

Each test runs the REAL tool as a subprocess, under the system python3 as well as this interpreter
where it matters, against settings files and a sandbox git repository under pytest's tmp_path, so
nothing here writes to the real repository. Each test that must catch something names what would
make it pass wrongly. Account:
`memory/dev_logs_adapterkit/20261023n_A_Hook_Command_Names_Its_Hook_Through_The_Project_Variable.md`.

Author: Jing Tao with Claude on Perlmutter.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "check_settings_hook_commands.py"
SYSTEM_PY = shutil.which("python3", path="/usr/bin:/bin")


def settings(*commands, event="PreToolUse", matcher="Bash"):
    return json.dumps({"hooks": {event: [{"matcher": matcher, "hooks": [
        {"type": "command", "command": c, "timeout": 10} for c in commands]}]}}, indent=2)


def run(*args, py=sys.executable):
    r = subprocess.run([py, str(TOOL)] + [str(a) for a in args], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


def check(tmp_path, text, repo=None):
    f = tmp_path / "settings.json"
    f.write_text(text)
    return run("--file", f, "--repo", repo or tmp_path)


def test_CONTROL_the_shipped_settings_file_is_clean():
    rc, out = run("--file", REPO / ".claude" / "settings.json")
    assert rc == 0, out


@pytest.mark.parametrize("cmd", [
    'python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/a.py"',
    'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/a.py"',
    '"$CLAUDE_PROJECT_DIR"/.claude/hooks/a.sh',
    'python3 "${CLAUDE_PROJECT_DIR}/MyProject/.claude/hooks/a.py"',
    "echo hi",
])
def test_the_accepted_forms_pass(tmp_path, cmd):
    rc, out = check(tmp_path, settings(cmd))
    assert rc == 0, out


@pytest.mark.parametrize("cmd", [
    'python3 ".claude/hooks/a.py"',
    'python3 "~/.claude/hooks/a.py"',
    'python3 "/elsewhere/clone/.claude/hooks/a.py"',
])
def test_a_hook_path_without_the_variable_is_refused(tmp_path, cmd):
    """Passes wrongly if ANCHORED accepts anything before .claude/hooks/."""
    rc, out = check(tmp_path, settings(cmd))
    assert rc == 1 and "HOOK-PATH" in out, out


def test_the_variable_filled_in_is_refused_by_both_rules(tmp_path):
    """The defect this exists for: a command copied from a skill whose variable the harness expanded."""
    rc, out = check(tmp_path, settings('python3 "%s/.claude/hooks/a.py"' % tmp_path))
    assert rc == 1 and "HOOK-PATH" in out and "MACHINE-PATH" in out, out


def test_another_spelling_of_the_clone_and_a_non_hook_script_are_machine_paths(tmp_path):
    """Passes wrongly if the clone path is compared as a string rather than resolved."""
    repo = tmp_path / "repo"
    repo.mkdir()
    link = tmp_path / "link"
    link.symlink_to(repo)
    rc, out = check(tmp_path, settings("python3 %s/tools/x.py" % link), repo=repo)
    assert rc == 1 and "MACHINE-PATH" in out and "HOOK-PATH" not in out, out


def test_a_file_that_does_not_parse_is_refused_not_passed(tmp_path):
    """Passes wrongly if a parse failure returns no findings: the check would read nothing and pass."""
    rc, out = check(tmp_path, settings('python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/a.py"')[:-3])
    assert rc == 1 and "JSON" in out, out


@pytest.mark.parametrize("text", [
    json.dumps({"hooks": [{"matcher": "Bash"}]}),
    json.dumps({"hooks": {"PreToolUse": {"matcher": "Bash"}}}),
    json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "command": "x"}]}}),
    json.dumps([1, 2]),
])
def test_wrong_nesting_is_refused(tmp_path, text):
    rc, out = check(tmp_path, text)
    assert rc == 1 and "SHAPE" in out, out


def test_staged_reads_the_index_not_the_working_tree(tmp_path):
    """Passes wrongly if --staged reads the working-tree file, which is what pre-commit must not do."""
    repo = tmp_path / "sandbox"
    (repo / ".claude").mkdir(parents=True)
    git = lambda *a: subprocess.run(["git", "-C", str(repo)] + list(a), check=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    git("init", "-q")
    rc, out = run("--staged", "--repo", repo)
    assert rc == 0 and "no .claude/settings.json in the index" in out, out
    f = repo / ".claude" / "settings.json"
    f.write_text(settings('python3 ".claude/hooks/a.py"'))
    git("add", ".claude/settings.json")
    f.write_text(settings('python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/a.py"'))
    rc, out = run("--staged", "--repo", repo)
    assert rc == 1 and "HOOK-PATH" in out, out
    git("add", ".claude/settings.json")
    f.write_text("not json")
    rc, out = run("--staged", "--repo", repo)
    assert rc == 0, out


@pytest.mark.skipif(SYSTEM_PY is None, reason="no system python3")
def test_it_runs_under_the_system_python(tmp_path):
    """A downstream clone's pre-commit may fall back to the system python3, which can be 3.6."""
    f = tmp_path / "settings.json"
    f.write_text(settings('python3 ".claude/hooks/a.py"'))
    rc, out = run("--file", f, "--repo", tmp_path, py=SYSTEM_PY)
    assert rc == 1 and "HOOK-PATH" in out, out
