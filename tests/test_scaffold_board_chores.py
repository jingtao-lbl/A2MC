"""A generated project board carries chores, and says when it has fallen behind the work.

visibility: public

WHAT IS UNDER TEST: the board that scripts/_wrap_scaffold.sh generates (create-project-agent Step 6).
Nothing updates a board on its own, so a board left behind is trusted anyway. The generated board
therefore carries recurring CHORES (seeded: C1 reconcile the board with the work, every 3 days; C2
the housekeeping sweep, every 7), and `state.py check` WARNS, without failing, on the signs that it
has fallen behind:

  W1  a log says complete for a task that is not completed
  W2  a task is in progress and no log names it
  W3  a task is in progress and its newest log is older than STALE_DAYS
  W4  the board was committed later than its own `updated` stamp
  W5  a chore is overdue or has never run

and the same signs reach the session-start hook and, when a log is staged, the pre-commit hook. Each
test runs the real scaffold in a throwaway git repository under `python3` from PATH (the interpreter
a git hook uses). Every rule has a case that must FAIL beside the one that passes
(feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_scaffold_board_chores.py -p no:cacheprovider --basetemp=tmp/pytest_board_chores
"""
from __future__ import annotations

import json
import os
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCAFFOLD = REPO / "scripts" / "_wrap_scaffold.sh"
P = "Demo"
PY = "python3"


def sh(args, cwd, env=None, check=True, stdin=None):
    r = subprocess.run(args, cwd=str(cwd), env=dict(os.environ, **(env or {})), input=stdin,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)
    if check and r.returncode != 0:
        raise AssertionError("%s exited %d\n%s\n%s" % (args, r.returncode, r.stdout, r.stderr))
    return r


@pytest.fixture
def board(tmp_path):
    if not SCAFFOLD.is_file():
        pytest.skip("the scaffold is not in this clone")
    repo = tmp_path / "repo"
    repo.mkdir()
    sh(["bash", str(SCAFFOLD), str(repo), P, "none", "no"], REPO)
    sh(["git", "init", "-q"], repo)
    sh(["git", "config", "user.name", "Tester"], repo)
    sh(["git", "config", "user.email", "tester@example.org"], repo)
    sh(["git", "add", "-A"], repo)
    sh(["git", "commit", "-q", "--no-verify", "-m", "scaffold"], repo)
    return repo, repo / P


def state(proj, *args, check=False):
    return sh([PY, str(proj / "scripts" / "state.py")] + list(args), proj.parent, check=check)


def edit(proj, fn):
    f = proj / "PROJECT_STATE.json"
    d = json.loads(f.read_text())
    fn(d)
    f.write_text(json.dumps(d, indent=2) + "\n")


def write_log(proj, name, task, status, body="A body long enough to pass the log checker's floor."):
    (proj / "logs" / name).write_text("# T\n\n**Date:** January 1, 2026\n**Author:** A\n**Status:** %s\n"
                                      "**Task:** %s\n\n---\n\n%s\n" % (status, task, body))


def warns(proj):
    return [l for l in state(proj, "check").stdout.splitlines() if l.strip().startswith("[warn]")]


def ran_all(proj):
    state(proj, "ran", "C1", check=True)
    state(proj, "ran", "C2", check=True)


# ---- chores ----------------------------------------------------------------------------------------
def test_the_board_is_seeded_with_two_chores_that_start_due(board):
    repo, proj = board
    d = json.loads((proj / "PROJECT_STATE.json").read_text())
    assert [c["id"] for c in d["chores"]] == ["C1", "C2"]
    r = state(proj, "check")
    assert r.returncode == 0 and "2 chore(s)" in r.stdout
    assert sum("chore C" in w and "never run" in w for w in warns(proj)) == 2


def test_running_a_chore_stamps_it_and_it_stops_being_due(board):
    repo, proj = board
    state(proj, "ran", "C1", check=True)
    d = json.loads((proj / "PROJECT_STATE.json").read_text())
    assert d["chores"][0]["last_run"] == date.today().strftime("%Y-%m-%d")
    out = state(proj, "chores").stdout
    assert "ok  C1" in out and "DUE C2" in out
    assert not any("chore C1" in w for w in warns(proj)) and any("chore C2" in w for w in warns(proj))


def test_a_chore_falls_due_again_after_its_cadence(board):
    repo, proj = board
    old = (date.today() - timedelta(days=4)).strftime("%Y-%m-%d")
    fresh = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
    edit(proj, lambda d: d["chores"][0].update(last_run=old))           # C1 every 3 days
    edit(proj, lambda d: d["chores"][1].update(last_run=fresh))         # C2 every 7 days
    w = warns(proj)
    assert any("chore C1 is due (4 day(s)" in x for x in w) and not any("chore C2" in x for x in w)


@pytest.mark.parametrize("change,message", [
    (lambda d: d["chores"][0].update(cadence_days=0), "cadence_days 0"),
    (lambda d: d["chores"][1].update(id="C1"), "chore id 'C1' is used twice"),
    (lambda d: d["chores"][0].update(last_run="last week"), "last_run 'last week'"),
])
def test_a_malformed_chore_fails_the_check(board, change, message):
    repo, proj = board
    edit(proj, change)
    r = state(proj, "check")
    assert r.returncode == 1 and message in r.stdout, r.stdout


# ---- the board falling behind the work -------------------------------------------------------------
def test_W1_a_log_that_says_complete_for_an_open_task(board):
    repo, proj = board
    ran_all(proj)
    write_log(proj, "20260101a_Plan.md", "T1", "in progress")
    assert not any("says complete" in w for w in warns(proj))
    write_log(proj, "20260101a_Plan.md", "T1", "complete")
    assert any("logs/20260101a_Plan.md says complete, but task T1 is pending" in w for w in warns(proj))
    state(proj, "set", "T1", "completed", check=True)
    assert not any("says complete" in w for w in warns(proj))


def test_W2_W3_a_task_in_progress_with_no_log_or_an_old_one(board):
    repo, proj = board
    ran_all(proj)
    state(proj, "set", "T1", "in_progress", check=True)
    assert any("task T1 is in progress and no log names it" in w for w in warns(proj))
    write_log(proj, "20200101a_Old.md", "T1", "in progress")
    assert any("task T1 is in progress, but its newest log is" in w for w in warns(proj))
    write_log(proj, date.today().strftime("%Y%m%d") + "a_Now.md", "T1", "in progress")
    assert not any("task T1" in w for w in warns(proj))


def test_W4_a_board_committed_after_its_own_stamp(board):
    repo, proj = board
    ran_all(proj)
    sh(["git", "add", "-A"], repo)
    sh(["git", "commit", "-q", "--no-verify", "-m", "chores run"], repo)
    assert not any("committed on" in w for w in warns(proj))
    edit(proj, lambda d: d.update(updated="2020-01-01"))                 # a hand edit leaves an old stamp
    sh(["git", "add", "-A"], repo)
    sh(["git", "commit", "-q", "--no-verify", "-m", "hand edit"], repo)
    assert any("was committed on" in w and "says 2020-01-01" in w for w in warns(proj))
    state(proj, "note", "T1", "touched through state.py", check=True)    # save() restamps
    assert not any("committed on" in w for w in warns(proj))


# ---- where the signs are seen ----------------------------------------------------------------------
def test_the_view_lists_chores_without_saying_which_are_due(board):
    repo, proj = board
    sh([PY, str(proj / "scripts" / "todo.py")], repo)
    text = (proj / "TODO.md").read_text()
    assert "## Chores (recurring)" in text and "**C1** every 3 day(s), last run never" in text
    assert "due" not in text.lower().replace("due course", "")          # date-free: --check stays stable
    assert sh([PY, str(proj / "scripts" / "todo.py"), "--check"], repo).returncode == 0


def test_session_start_names_due_chores_and_counts_the_rest(board):
    repo, proj = board
    hook = proj / ".claude" / "hooks" / "session-start.py"
    out = sh([PY, str(hook)], repo, stdin="{}").stdout
    assert "CHORES DUE: C1 (never run), C2 (never run)" in out
    ran_all(proj)
    state(proj, "set", "T1", "in_progress", check=True)
    out = sh([PY, str(hook)], repo, stdin="{}").stdout
    assert "CHORES DUE" not in out and "BOARD BEHIND THE WORK: 1 sign(s)" in out
    (proj / "PROJECT_STATE.json").write_text("not json")
    r = sh([PY, str(hook)], repo, stdin="{}", check=False)
    assert r.returncode == 0 and r.stdout == ""


def test_a_staged_log_shows_the_drift_at_commit_and_never_blocks(board):
    repo, proj = board
    ran_all(proj)
    write_log(proj, "20260101a_Plan.md", "T1", "complete")
    sh(["git", "add", "--", "%s/logs/20260101a_Plan.md" % P], repo)
    r = sh(["bash", str(proj / ".githooks" / "pre-commit")], repo, check=False)
    assert r.returncode == 0, r.stderr
    assert "[warn]" in r.stderr and "says complete, but task T1 is pending" in r.stderr
