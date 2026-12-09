"""Pre-commit check 51 says when a model template's MODEL_BUILDS page is behind its sources, and never regenerates or stages it.

visibility: public

WHAT IS UNDER TEST: block (51) of .githooks/pre-commit, cut from the hook and run under the hook's own
`set -euo pipefail` in a scratch git repository under pytest's tmp_path. The page moves at the end of a
round, when `round-housekeeping` regenerates it (dev log
`memory/dev_logs_adapterkit/20261128m_The_Build_Page_Publishes_Finished_Rounds_At_Their_Housekeeping.md`),
so the block only advises. Its job is
wiring (when it runs, what it prints, that it stages nothing and never blocks), so the generator is a
stand-in whose exit code says whether the page is stale; the real generator,
`tools/model_build_lineage.py`, has its own tests in tests/test_model_build_lineage.py.

  a round ledger staged, the page stale    an ADVISORY line; the page is not touched or staged
  a round ledger staged, the page current  nothing printed
  nothing staged that feeds the page       the block does not run
  the generator fails                      an ADVISORY line, and the commit proceeds
  no generator in this copy                nothing happens

Fails on a block that regenerates or stages the page (the first case), one that runs on every commit
(the third), and one that blocks when it cannot run (the fourth).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_model_builds_block.py --basetemp=tmp/pytest_precommit_51

Author: Jing Tao with Claude on Perlmutter.
"""
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".githooks" / "pre-commit"
PAGE = "use_cases/EcoSIM_template/memory/model_evolution/MODEL_BUILDS.md"
LEDGER = "use_cases/EcoSIM_Demo/config/calibration_rounds.yaml"
END = "__REACHED_END__"
STALE = ('import sys\nif "--staged" in sys.argv and "--write" not in sys.argv:\n'
         '    sys.stderr.write("model_build_lineage: behind its sources: %s\\n")\n    sys.exit(1)\n' % PAGE)


def block51():
    lines = HOOK.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^# \(51\)", l))
    end = next(i for i, l in enumerate(lines) if i > start and re.match(r"^# \(49\)", l))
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
    (r / "use_cases" / "EcoSIM_Demo" / "config").mkdir(parents=True)
    (r / "use_cases" / "EcoSIM_template" / "memory" / "model_evolution").mkdir(parents=True)
    git(r, "init", "-q")
    assert Path(git(r, "rev-parse", "--show-toplevel").strip()).resolve() == r.resolve()
    (r / "tools" / "model_build_lineage.py").write_text(STALE)
    (r / PAGE).write_text("page v1\n")
    (r / LEDGER).write_text("model_change_ledger: {}\n")
    git(r, "add", "-A")
    git(r, "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "start")
    return r


def run_block(repo):
    script = "\n".join(["set -euo pipefail", "ROOT=%s" % shlex.quote(str(repo)),
                        "pick_py() { echo %s; }" % shlex.quote(sys.executable), block51(), "echo %s" % END])
    r = subprocess.run(["bash", "-c", script], cwd=str(repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    assert r.returncode == 0 and END in r.stdout, r.stderr
    return r.stderr


def stage_ledger(repo, text):
    (repo / LEDGER).write_text(text)
    git(repo, "add", LEDGER)


def staged(repo):
    return git(repo, "diff", "--cached", "--name-only").split()


def test_a_stale_page_is_named_and_left_alone(repo):
    stage_ledger(repo, "model_change_ledger: {round_binaries: {}}\n")
    said = run_block(repo)
    assert "ADVISORY" in said and PAGE in said and "round-housekeeping" in said, said
    assert (repo / PAGE).read_text() == "page v1\n" and PAGE not in staged(repo)


def test_CONTROL_a_current_page_draws_nothing(repo):
    (repo / "tools" / "model_build_lineage.py").write_text("import sys\nsys.exit(0)\n")
    stage_ledger(repo, "model_change_ledger: {changes: []}\n")
    assert run_block(repo) == ""


def test_CONTROL_a_commit_that_feeds_no_page_does_not_run_it(repo):
    (repo / "use_cases" / "EcoSIM_Demo" / "config" / "demo_config.sh").write_text("export A=1\n")
    git(repo, "add", "use_cases/EcoSIM_Demo/config/demo_config.sh")
    assert run_block(repo) == ""


def test_a_failing_generator_only_advises(repo):
    (repo / "tools" / "model_build_lineage.py").write_text("import sys\nsys.exit(3)\n")
    stage_ledger(repo, "model_change_ledger: {changes: [1]}\n")
    said = run_block(repo)
    assert "ADVISORY" in said and "rc=3" in said, said


def test_CONTROL_a_copy_without_the_generator_is_left_alone(repo):
    (repo / "tools" / "model_build_lineage.py").unlink()
    stage_ledger(repo, "model_change_ledger: {changes: [2]}\n")
    assert run_block(repo) == ""
    assert PAGE not in staged(repo)
