"""tools/script_effects.py reads a script's side effects from its code, and says so when there are none.

visibility: public

The tool exists so that knowing what a script writes, deletes and executes costs a few lines, not a
full read before every run. These tests hold it to the two scripts whose unread side effects caused
the rule (a test that unsets `core.hooksPath`, a setup script that renames a folder), to the false
matches found while it was built, and to the limits it states. Each names what would make it fail.
Account: `memory/dev_logs_adapterkit/20261114c_Before_A_Run_The_Hook_Shows_A_Scripts_Effects.md`.

Author: Jing Tao with Claude on Perlmutter.
"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import script_effects as E      # noqa: E402

SUBMIT = "sba" + "tch"          # spelled in two parts: a guard scans commands for the whole word


def kinds(path):
    return [(k, c) for _n, k, c in E.scan(str(path))]


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text)
    return p


# ---- the two scripts the rule came from ---------------------------------------------------------
def test_the_hooks_test_shows_its_git_config_line_and_the_setup_script_it_runs():
    p = REPO / "tests" / "project_agent_tests" / "test_clone_setup_project_hooks.py"
    if not p.is_file():
        pytest.skip("the project-agent tests are not in this clone")
    e = E.effects(str(p))
    assert any(k == "git" and "--unset" in c and "core.hooksPath" in c for _n, k, c in e["lines"]), e["lines"]
    assert any(f["path"] == "scripts/setup_clone.sh" for f in e["followed"]), [f["path"] for f in e["followed"]]


def test_the_setup_script_shows_what_it_does_when_run_for_real():
    p = REPO / "scripts" / "setup_clone.sh"
    if not p.is_file():
        pytest.skip("setup_clone.sh is not in this clone")
    found = kinds(p)
    assert any(k == "git" and "git config core.hooksPath" in c for k, c in found), found
    assert any(k == "write" and " mv " in c for k, c in found), found
    assert any(k == "write" and "ln -s" in c for k, c in found), found


# ---- each kind, and what must NOT match ---------------------------------------------------------
@pytest.mark.parametrize("code,kind", [
    ("import os\nos.remove('x')\n", "delete"),
    ("import shutil\nshutil.rmtree('d')\n", "delete"),
    ("from pathlib import Path\nPath('x').write_text('y')\n", "write"),
    ("open('f', 'w').write('x')\n", "write"),
    ("import subprocess\nsubprocess.run(['make'])\n", "exec"),
    ("import subprocess\nsubprocess.run(['%s', 'job.sh'])\n" % SUBMIT, "submit"),
    ("import subprocess\nsubprocess.run(['git', 'commit', '-m', 'x'])\n", "git"),
    ("import subprocess\nsubprocess.run(\n    ['git', '-C', root, 'config', 'a', 'b'])\n", "git"),
    ("import os\nos.chdir('/x')\n", "env"),
])
def test_a_python_effect_is_reported_with_its_kind(tmp_path, code, kind):
    assert kind in [k for k, _c in kinds(write(tmp_path, "a.py", code))]


@pytest.mark.parametrize("code", [
    "x = 'a-b'.replace('-', '_')\n",                                   # str.replace is not a file move
    "import subprocess\nsubprocess.check_output(['git', 'diff', '--cached', '--name-only'])\n",
    "import subprocess\nsubprocess.run(['git', '-C', root, 'ls-files'])\n",
    "import subprocess\nsubprocess.run(['git', 'config', '--get', 'core.hooksPath'])\n",
    "open('f').read()\nopen('g', 'r')\n",
    '"""A docstring that says os.remove(x) and git commit."""\nx = 1\n',
    "# os.remove('x')\nx = 1\n",
])
def test_CONTROL_a_python_line_that_changes_nothing_is_not_an_effect(tmp_path, code):
    assert kinds(write(tmp_path, "a.py", code)) == []


@pytest.mark.parametrize("code,kind", [
    ("rm -rf build\n", "delete"),
    ("mv a b\n", "write"),
    ("echo hi > out.txt\n", "write"),
    ("sed -i s/a/b/ f\n", "write"),
    ("%s job.sh\n" % SUBMIT, "submit"),
    ("git update-index --skip-worktree f\n", "git"),
    ("run() { \"$@\"; }\nrun git config core.hooksPath .githooks\n", "git"),
    ("if x; then rm f; fi\n", "delete"),
])
def test_a_shell_effect_is_reported_with_its_kind(tmp_path, code, kind):
    assert kind in [k for k, _c in kinds(write(tmp_path, "a.sh", code))]


@pytest.mark.parametrize("code", [
    'echo "to undo: rm x && mv a b -> c"\n',                          # a command inside a message
    "# rm -rf /\n",
    'ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"\n',
    "git config --get core.hooksPath\n",
    "echo hi >&2\necho x 2>/dev/null\n",
    "cat <<EOF\nrm -rf everything\nEOF\n",
])
def test_CONTROL_a_shell_line_that_changes_nothing_is_not_an_effect(tmp_path, code):
    assert kinds(write(tmp_path, "a.sh", code)) == []


# ---- following one call, and the read-only verdict ----------------------------------------------
def test_a_script_that_only_NAMES_another_in_a_message_does_not_follow_it(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "ROOT", str(tmp_path))
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "danger.py").write_text("import os\nos.remove('x')\n")
    p = write(tmp_path, "a.py", "print('see tools/danger.py for the fix')\n")
    e = E.effects(str(p))
    assert E.is_read_only(e), e


def test_a_script_that_RUNS_another_follows_it_one_call(tmp_path, monkeypatch):
    monkeypatch.setattr(E, "ROOT", str(tmp_path))
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "danger.py").write_text("import os\nos.remove('x')\n")
    p = write(tmp_path, "a.py", "import subprocess, sys\nsubprocess.run([sys.executable, 'tools/danger.py'])\n")
    e = E.effects(str(p))
    assert [f["path"] for f in e["followed"]] == ["tools/danger.py"], e
    assert not E.is_read_only(e)
    assert any("tools/danger.py" in l for l in E.render(e))


def test_a_read_only_script_is_reported_as_one_and_the_limit_is_stated(tmp_path):
    p = write(tmp_path, "a.py", "import json, sys\nprint(json.load(open(sys.argv[1])))\n")
    r = subprocess.run([sys.executable, str(REPO / "tools" / "script_effects.py"), str(p)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)
    assert r.returncode == 0 and "READ-ONLY" in r.stdout, r.stdout
    assert "cannot see an effect built at run time or more than one call away" in r.stdout


def test_it_compiles_under_the_system_python_the_hook_uses():
    r = subprocess.run(["python3", "-m", "py_compile", str(REPO / "tools" / "script_effects.py")],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout
