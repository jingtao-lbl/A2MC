"""tests/project_agent_tests/ stays out of a default pytest run, and runs when it is named.

visibility: public

WHY. That folder holds the tests of an A2MC project agent's own machinery (a repository with A2MC's
capability and its own project folder, made with `create-project-agent`); one of them sets and
unsets `core.hooksPath` in a scratch clone. A bare `pytest`, run by an agent in A2MC or in a public
A2MC clone, must not collect them, and a project agent runs them by naming the folder. The
repository's `pytest.ini` does this with `norecursedirs`; this file holds it to that.

  config      the repository's pytest.ini lists pytest's own default patterns, read from pytest
              itself, plus the folder
  layout      the two project-agent test files live in the folder, not at the top of tests/
  behaviour   a throwaway tree with a copy of the repository's pytest.ini, one test at the top of
              tests/ and one in the folder, run by a pytest subprocess: a bare run collects only
              the top one, and naming the folder runs the folder's test
  CONTROL     the same tree with the folder taken out of norecursedirs collects both, so the
              exclusion comes from that entry and from nothing else

No test here runs git, so no scratch tree can reach an enclosing repository's configuration.

Author: Jing Tao with Claude on Perlmutter.
"""
from __future__ import annotations

import configparser
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOLDER = "project_agent_tests"
MOVED = ("test_clone_setup_project_hooks.py", "test_adopt_project_harness.py")


def _ini_norecursedirs(text: str) -> list:
    cp = configparser.ConfigParser(interpolation=None)
    cp.read_string(text)
    return cp.get("pytest", "norecursedirs", fallback="").split()


def _pytest(tree: Path, *args):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    return subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider"] + list(args),
                          cwd=str(tree), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True, timeout=120)


def _tree(tmp_path: Path, ini_text: str) -> Path:
    t = tmp_path / "tree"
    (t / "tests" / FOLDER).mkdir(parents=True)
    for d in (t / "tests", t / "tests" / FOLDER):
        (d / "__init__.py").write_text("")
    (t / "tests" / "test_top.py").write_text("def test_top():\n    pass\n")
    (t / "tests" / FOLDER / "test_agent.py").write_text("def test_agent():\n    pass\n")
    (t / "pytest.ini").write_text(ini_text)
    return t


def _pytest_defaults(tmp_path: Path) -> list:
    """pytest's own default norecursedirs, asked of pytest in a tree whose ini does not set it."""
    t = tmp_path / "defaults"
    (t / "tests").mkdir(parents=True)
    (t / "pytest.ini").write_text("[pytest]\ntestpaths = tests\n")
    (t / "tests" / "conftest.py").write_text(
        "def pytest_configure(config):\n"
        "    open('nrd.txt', 'w').write('\\n'.join(config.getini('norecursedirs')))\n")
    _pytest(t, "--collect-only", "-q")
    return (t / "nrd.txt").read_text().split("\n")


# ---- config ---------------------------------------------------------------------------------------
def test_the_ini_keeps_pytests_defaults_and_adds_the_folder(tmp_path):
    defaults = _pytest_defaults(tmp_path)
    assert defaults and FOLDER not in defaults
    assert _ini_norecursedirs((REPO / "pytest.ini").read_text()) == defaults + [FOLDER]


# ---- layout ---------------------------------------------------------------------------------------
def test_the_project_agent_tests_live_in_the_folder():
    for name in MOVED:
        assert (REPO / "tests" / FOLDER / name).is_file(), name
        assert not (REPO / "tests" / name).exists(), name


# ---- behaviour ------------------------------------------------------------------------------------
def test_a_bare_run_skips_the_folder(tmp_path):
    t = _tree(tmp_path, (REPO / "pytest.ini").read_text())
    r = _pytest(t, "--collect-only")                     # the copied ini's addopts supply -q
    assert "tests/test_top.py::test_top" in r.stdout, r.stdout
    assert "test_agent" not in r.stdout, r.stdout


def test_naming_the_folder_runs_it(tmp_path):
    t = _tree(tmp_path, (REPO / "pytest.ini").read_text())
    r = _pytest(t, "tests/" + FOLDER)
    assert r.returncode == 0 and "1 passed" in r.stdout, r.stdout
    collected = _pytest(t, "--collect-only", "tests/" + FOLDER).stdout
    assert "test_agent.py::test_agent" in collected and "test_top" not in collected, collected


def test_CONTROL_without_the_entry_a_bare_run_collects_the_folder(tmp_path):
    text = (REPO / "pytest.ini").read_text()
    without = text.replace(" " + FOLDER, "")
    assert without != text and FOLDER not in _ini_norecursedirs(without)
    r = _pytest(_tree(tmp_path, without), "--collect-only")
    assert "test_agent.py::test_agent" in r.stdout and "test_top.py::test_top" in r.stdout, r.stdout
