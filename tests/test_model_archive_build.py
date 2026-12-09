"""`tools/model_archive_build.sh` accepts a `git worktree` and refuses anything that is not a checkout's top level.

visibility: public

The tool used to test `[ -d "$TREE/.git" ]`. In a worktree, which is how a build is kept off another
checkout's shared build tree, `.git` is a FILE pointing at the main clone, so the tool refused the
one layout the model-evolution workflow recommends. The fix asks git instead, and requires `--tree`
to be the top level of its own checkout: a directory nested in some other repository also answers
`git rev-parse`, and its binary would be filed under that repository's branch and commit.

Written failure-first (`feedback_a_check_that_cannot_fail`): the worktree case fails on the old
directory test, and the nested-directory case fails on a bare `rev-parse --git-dir` test.
"""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "model_archive_build.sh"


def git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin", "HOME": str(cwd)})


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "model"
    r.mkdir()
    git("init", "-q", "-b", "main", cwd=r)
    (r / "src.F90").write_text("program p\nend program p\n")
    git("add", "src.F90", cwd=r)
    git("commit", "-q", "-m", "init", cwd=r)
    return r


def run(tree, binary, archive):
    return subprocess.run(["bash", str(TOOL), "--tree", str(tree), "--binary", str(binary),
                           "--archive", str(archive)], capture_output=True, text=True)


def test_worktree_is_accepted_and_filed_under_its_branch(repo, tmp_path):
    wt = tmp_path / "wt"
    git("worktree", "add", "-q", "-b", "test/wt-branch", str(wt), cwd=repo)
    assert (wt / ".git").is_file()          # the layout the old directory test refused
    (wt / "model.x").write_bytes(b"binary")
    p = run(wt, "model.x", tmp_path / "archive")
    assert p.returncode == 0, p.stderr
    dest = next((tmp_path / "archive").iterdir())
    assert dest.name.startswith("test-wt-branch_")
    prov = (dest / "PROVENANCE.txt").read_text()
    assert "label:   test/wt-branch" in prov and "SHA256:" in prov
    assert (dest / "model.x").read_bytes() == b"binary"


def test_plain_directory_is_refused(tmp_path):
    d = tmp_path / "plain"
    d.mkdir()
    (d / "model.x").write_bytes(b"binary")
    p = run(d, "model.x", tmp_path / "archive")
    assert p.returncode == 2 and "not the top level of a git checkout" in p.stderr
    assert not (tmp_path / "archive").exists()


def test_directory_nested_in_another_repo_is_refused(repo, tmp_path):
    nested = repo / "build"
    nested.mkdir()
    (nested / "model.x").write_bytes(b"binary")
    p = run(nested, "model.x", tmp_path / "archive")
    assert p.returncode == 2 and "sits inside" in p.stderr
    assert not (tmp_path / "archive").exists()


# ------------------------------------------------- the archive root (plan 20261112e, step 4)

def _run_without_archive(repo, env_extra):
    import os
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update(env_extra)
    (repo / "model.x").write_bytes(b"binary")
    return subprocess.run(["bash", str(TOOL), "--tree", str(repo), "--binary", "model.x"],
                          capture_output=True, text=True, env=env)


def test_archive_defaults_to_the_models_folder_under_the_root(repo, tmp_path):
    import os
    venv = os.path.dirname(os.path.dirname(__import__("sys").executable))
    p = _run_without_archive(repo, {"A2MC_MODEL": "pflotran", "A2MC_BINARY_ARCHIVE_ROOT": str(tmp_path / "root"),
                                    "A2MC_VENV": venv})
    assert p.returncode == 0, p.stderr
    dest = next((tmp_path / "root" / "PFLOTRAN" / "build_archive").iterdir())
    assert dest.name.startswith("main_") and (dest / "model.x").read_bytes() == b"binary"


@pytest.mark.parametrize("root", ["", "<PATH_TO_BINARY_ARCHIVE_ROOT>"])
def test_without_archive_an_unset_or_placeholder_root_is_refused(repo, tmp_path, root):
    import os
    venv = os.path.dirname(os.path.dirname(__import__("sys").executable))
    p = _run_without_archive(repo, {"A2MC_MODEL": "pflotran", "A2MC_BINARY_ARCHIVE_ROOT": root,
                                    "A2MC_VENV": venv})
    assert p.returncode == 2 and "A2MC_BINARY_ARCHIVE_ROOT" in p.stderr, p.stderr


def test_without_archive_or_a_sourced_case_it_is_refused(repo):
    p = _run_without_archive(repo, {})
    assert p.returncode == 2 and "--archive unless a case's site config is sourced" in p.stderr, p.stderr
