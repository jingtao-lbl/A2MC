"""Pre-commit check 48 regenerates a stale tool index and adds it to the commit being made.

visibility: public

WHAT IS UNDER TEST: block (48) of .githooks/pre-commit, cut from the hook and run under the hook's own
`set -euo pipefail` in a scratch git repository under pytest's tmp_path, with the REAL generator,
`tools/generate_tool_index.py`, copied into it. `pick_py` returns this interpreter and ROOT is the
scratch repository. Every git command runs with the scratch repository as its working directory, and
the fixture first asserts that git's top level there IS the scratch repository, so no command here
can reach the real one.

  a script added, the index stale     regenerated, staged, one line says so; the commit proceeds
  the index current                   nothing printed, nothing staged
  nothing staged that can move it     the block does not run, a stale index stays as it is
  no index file in this copy          none is created

Each case names what would make it fail (feedback_a_check_that_cannot_fail): the first fails on a
block that only reports, the third on a block that runs on every commit.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_tool_index_block.py -p no:cacheprovider --basetemp=tmp/pytest_precommit_48

Author: Jing Tao with Claude on Perlmutter.
"""
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".githooks" / "pre-commit"
INDEX = "docs/a2mc_reference/tools_index.md"
END = "__REACHED_END__"


def block48():
    lines = HOOK.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^# \(48\)", l))
    end = max(i for i, l in enumerate(lines) if l.strip() == "exit 0")
    assert end > start
    return "\n".join(lines[start:end])


def git(repo, *args):
    r = subprocess.run(["git"] + list(args), cwd=str(repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "tools").mkdir(parents=True)
    (r / "docs" / "a2mc_reference").mkdir(parents=True)
    git(r, "init", "-q")
    assert Path(git(r, "rev-parse", "--show-toplevel").strip()).resolve() == r.resolve()
    shutil.copy(str(REPO / "tools" / "generate_tool_index.py"), str(r / "tools" / "generate_tool_index.py"))
    (r / "tools" / "alpha.py").write_text('"""Alpha does one thing."""\n')
    (r / "AGENTS.md").write_text("Run tools/alpha.py.\n")
    git(r, "add", "-A")
    subprocess.run([sys.executable, "tools/generate_tool_index.py"], cwd=str(r), check=True,
                   stdout=subprocess.PIPE)
    git(r, "add", INDEX)
    git(r, "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "start")
    return r


def run_block(repo):
    script = "\n".join(["set -euo pipefail", "ROOT=%s" % shlex.quote(str(repo)),
                        "pick_py() { echo %s; }" % shlex.quote(sys.executable),
                        block48(), "echo %s" % END])
    r = subprocess.run(["bash", "-c", script], cwd=str(repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    assert r.returncode == 0 and END in r.stdout, r.stderr
    return r.stderr


def staged(repo):
    return git(repo, "diff", "--cached", "--name-only").split()


def test_a_stale_index_is_regenerated_and_added_to_the_commit(repo):
    (repo / "tools" / "beta.sh").write_text("#!/bin/bash\n# beta.sh -- a new script\n")
    git(repo, "add", "tools/beta.sh")
    assert "beta.sh" not in (repo / INDEX).read_text()
    said = run_block(repo)
    assert "regenerated and added to this commit" in said, said
    assert INDEX in staged(repo)
    assert "`tools/beta.sh`" in git(repo, "show", ":" + INDEX)


def test_a_removed_script_leaves_the_index_too(repo):
    git(repo, "rm", "-q", "tools/alpha.py")
    run_block(repo)
    assert "`tools/alpha.py`" not in git(repo, "show", ":" + INDEX)


def test_CONTROL_a_current_index_draws_nothing(repo):
    (repo / "docs" / "a2mc_reference" / "note.md").write_text("no script is named here\n")
    git(repo, "add", "docs/a2mc_reference/note.md")
    assert run_block(repo) == ""
    assert INDEX not in staged(repo)


def test_CONTROL_a_commit_that_cannot_move_the_index_does_not_run_it(repo):
    """Fails if the block runs on every commit: here the index is stale and must be left alone."""
    (repo / INDEX).write_text("stale\n")
    (repo / "notes.txt").write_text("x\n")
    git(repo, "add", "notes.txt")
    assert run_block(repo) == ""
    assert (repo / INDEX).read_text() == "stale\n" and INDEX not in staged(repo)


def test_CONTROL_a_copy_with_no_index_file_gets_none(repo):
    git(repo, "rm", "-q", "--cached", INDEX)
    (repo / INDEX).unlink()
    (repo / "tools" / "beta.py").write_text('"""Beta."""\n')
    git(repo, "add", "tools/beta.py")
    assert run_block(repo) == ""
    assert not (repo / INDEX).exists()
