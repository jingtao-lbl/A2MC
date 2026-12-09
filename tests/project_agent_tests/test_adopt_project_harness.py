"""A project agent adopts its own harness from templates/project_harness/, and each piece works.

visibility: public

A PROJECT-AGENT TEST, kept in `tests/project_agent_tests/`, which `pytest.ini` leaves out of a
default run in every repository: the harness it tests is adopted inside an A2MC project agent (a
repository with A2MC's capability and its own project folder, made with `create-project-agent`).
Run it there by naming the folder or the file (the Run line below).

WHAT IS UNDER TEST: tools/adopt_project_harness.py, the templates it copies, and the rows and board
rules scripts/_wrap_scaffold.sh generates for them (create-project-agent Step 9b). Each test builds a
real project with the scaffold in a throwaway git repository, adopts the templates, and runs the
adopted scripts under `python3` from PATH, which is the interpreter a git hook uses (3.6 on some
machines, which is why the templates are 3.6 compatible).

  adoption    every template lands, mapped and substituted; a second run changes nothing; an
              existing file is never overwritten; a hook without the chain line is refused
  log debt    the 3rd commit without a log warns, the 5th is refused, staging a log clears it,
              through the project's real pre-commit hook
  reminder    speaks after a git commit once the debt reaches the warn line, and only then
  identity    env, then .me, then git config against the roster, else exit 1
  memory      each checker rule refuses its own violation; wiring links, unlinks, and refuses a
              clone root that has a bucket of its own
  setup       the harness rows appear once adopted and turn ok when the clone is set up
  board       `set completed` refuses without a log, `--force` records the close, `check` errors on
              a completed task no log names

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/project_agent_tests/test_adopt_project_harness.py -p no:cacheprovider --basetemp=tmp/pytest_adopt_harness
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCAFFOLD = REPO / "scripts" / "_wrap_scaffold.sh"
ADOPT = REPO / "tools" / "adopt_project_harness.py"
TEMPLATES = REPO / "templates" / "project_harness"
P = "Demo"
PY = "python3"


def sh(args, cwd, env=None, check=True, stdin=None):
    e = dict(os.environ, **(env or {}))
    r = subprocess.run(args, cwd=str(cwd), env=e, input=stdin, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=120)
    if check and r.returncode != 0:
        raise AssertionError("%s exited %d\n%s\n%s" % (args, r.returncode, r.stdout, r.stderr))
    return r


class Clock:
    """Strictly increasing commit dates, so the commit-debt walk never depends on timing."""
    def __init__(self):
        self.n = 0

    def env(self):
        self.n += 1
        stamp = "2026-01-01T00:%02d:%02d+00:00" % divmod(self.n, 60)
        return {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}


def commit(repo, clock, msg, *paths):
    sh(["git", "add", "--"] + list(paths or ["-A"]), repo) if paths else sh(["git", "add", "-A"], repo)
    sh(["git", "commit", "-q", "--no-verify", "-m", msg], repo, env=clock.env())


@pytest.fixture
def project(tmp_path):
    if not SCAFFOLD.is_file() or not TEMPLATES.is_dir():
        pytest.skip("the scaffold or the templates are not in this clone")
    repo = tmp_path / "repo"
    repo.mkdir()
    sh(["bash", str(SCAFFOLD), str(repo), P, "ecosim", "no"], REPO)
    sh(["git", "init", "-q"], repo)
    sh(["git", "config", "user.name", "Tester"], repo)
    sh(["git", "config", "user.email", "tester@example.org"], repo)
    clock = Clock()
    commit(repo, clock, "scaffold")
    return repo, repo / P, clock


def adopt(repo, *extra):
    return sh([PY, str(ADOPT), "--repo", str(repo)] + list(extra), REPO, check=False)


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and ".git" not in p.parts}


def set_people(proj, people):
    b = proj / "PROJECT_STATE.json"
    d = json.loads(b.read_text())
    d["people"] = people
    b.write_text(json.dumps(d, indent=2) + "\n")


# ---- adoption --------------------------------------------------------------------------------------
def test_every_template_lands_mapped_and_substituted(project):
    repo, proj, _ = project
    r = adopt(repo)
    assert r.returncode == 0, r.stderr
    expected = [f for f in TEMPLATES.rglob("*") if f.is_file()
                and f.relative_to(TEMPLATES).as_posix() not in ("README.md", "githooks/pre-commit.blocks")]
    assert r.stdout.count("\n  added ") + r.stdout.startswith("  added ") >= len(expected) - 0
    for f in expected:
        rel = f.relative_to(TEMPLATES).as_posix()
        rel = rel.replace("claude_memory/", ".claude_memory/", 1) if rel.startswith("claude_memory/") \
            else rel.replace("claude/", ".claude/", 1) if rel.startswith("claude/") else rel
        rel = rel[:-5] if rel.endswith(".tmpl") else rel
        landed = proj / rel
        assert landed.is_file(), rel
        assert "__PROJECT__" not in landed.read_text(), rel
        if landed.suffix in (".py", ".sh"):
            assert os.access(str(landed), os.X_OK), rel
    hook = (proj / ".githooks" / "pre-commit").read_text()
    chain = hook.index("# --- the framework's own checks, chained")
    assert hook.index("# --- harness: log debt ---") < chain and hook.index("# --- harness: memory bucket ---") < chain
    settings = (repo / ".claude" / "settings.json").read_text()
    assert settings.count('/%s/.claude/hooks/remind-session-log.py' % P) == 1


def test_a_second_adoption_changes_nothing(project):
    repo, proj, _ = project
    adopt(repo)
    before = snapshot(repo)
    r = adopt(repo)
    assert r.returncode == 0 and "  added" not in r.stdout, r.stdout
    assert snapshot(repo) == before


def test_an_existing_file_is_kept_never_overwritten(project):
    repo, proj, _ = project
    adopt(repo)
    mine = proj / "scripts" / "whoami.py"
    mine.write_text("# this project's own version\n")
    r = adopt(repo)
    assert mine.read_text() == "# this project's own version\n"
    assert "kept, differs from the template" in r.stdout


def test_a_hook_without_the_chain_line_is_refused(project):
    repo, proj, _ = project
    hook = proj / ".githooks" / "pre-commit"
    hook.write_text(hook.read_text().replace("# --- the framework's own checks, chained", "# chained"))
    before = hook.read_text()
    r = adopt(repo)
    assert r.returncode == 2 and "refused" in r.stdout
    assert hook.read_text() == before


# ---- the commit-debt counter, through the project's real pre-commit hook ---------------------------
def test_log_debt_warns_on_the_third_and_refuses_the_fifth(project):
    repo, proj, clock = project
    adopt(repo)
    commit(repo, clock, "adopt the harness")                      # the rule starts here; this is 1
    hook = proj / ".githooks" / "pre-commit"
    results = []
    for i in range(2, 6):
        (proj / ("note%d.md" % i)).write_text("work %d\n" % i)
        sh(["git", "add", "--", "%s/note%d.md" % (P, i)], repo)
        r = sh(["bash", str(hook)], repo, env=clock.env(), check=False)
        results.append((i, r.returncode, r.stderr))
        if r.returncode == 0:
            sh(["git", "commit", "-q", "--no-verify", "-m", "work %d" % i], repo, env=clock.env())
    rc = {i: c for i, c, _ in results}
    assert rc[2] == 0 and "[warn]" not in results[0][2]
    assert rc[3] == 0 and "[warn]" in results[1][2]
    assert rc[4] == 0 and "[warn]" in results[2][2]
    assert rc[5] == 1 and "REFUSED" in results[3][2]
    log = proj / "logs" / "20260101a_What_The_Work_Was.md"
    log.write_text("# What the work was\n\n**Date:** January 1, 2026\n**Author:** Tester\n"
                   "**Status:** in progress\n**Task:** none\n\n---\n\n"
                   "Four notes were written to try the counter; this log explains them.\n")
    sh(["git", "add", "--", "%s/logs/%s" % (P, log.name)], repo)
    r = sh(["bash", str(hook)], repo, env=clock.env(), check=False)
    assert r.returncode == 0, r.stdout + r.stderr                 # staging a log clears the debt


def test_area_work_staged_without_a_log_is_refused(project):
    repo, proj, clock = project
    adopt(repo)
    commit(repo, clock, "adopt the harness")
    hook = proj / ".githooks" / "pre-commit"
    fig = proj / "area_a" / "figures" / "fit.png"
    fig.parent.mkdir(parents=True)
    fig.write_bytes(b"\x89PNG")
    sh(["git", "add", "--", "%s/area_a/figures/fit.png" % P], repo)
    r = sh(["bash", str(hook)], repo, env=clock.env(), check=False)
    assert r.returncode == 1 and "work staged with no log beside it" in r.stderr
    log = proj / "area_a" / "logs" / "20260101a_The_Fit.md"
    log.parent.mkdir(parents=True)
    log.write_text("# The fit\n\n**Date:** January 1, 2026\n**Author:** Tester\n**Status:** in progress\n"
                   "**Task:** none\n\n---\n\nThe figure shows the first fit, drawn to check the pipeline.\n")
    sh(["git", "add", "--", "%s/area_a/logs/%s" % (P, log.name)], repo)
    r = sh(["bash", str(hook)], repo, env=clock.env(), check=False)
    assert r.returncode == 0, r.stderr
    sh(["git", "reset", "-q"], repo)
    (proj / "notes.md").write_text("project-level, not area work\n")
    sh(["git", "add", "--", "%s/notes.md" % P], repo)
    assert sh(["bash", str(hook)], repo, env=clock.env(), check=False).returncode == 0


def test_the_reminder_speaks_after_a_commit_once_the_debt_reaches_the_warn_line(project):
    repo, proj, clock = project
    adopt(repo)
    commit(repo, clock, "adopt the harness")
    hook = proj / ".claude" / "hooks" / "remind-session-log.py"
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git commit -m x"}})
    assert sh([PY, str(hook)], repo, stdin=payload).stdout == ""             # debt 1: silent
    for i in (2, 3):
        (proj / ("n%d.md" % i)).write_text("x\n")
        commit(repo, clock, "work %d" % i, "%s/n%d.md" % (P, i))
    out = sh([PY, str(hook)], repo, stdin=payload).stdout
    assert "SESSION LOG IS BEHIND" in json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert sh([PY, str(hook)], repo, stdin=payload).stdout == ""             # once per HEAD
    other = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})
    assert sh([PY, str(hook)], repo, stdin=other).stdout == ""
    broken = sh([PY, str(hook)], repo, stdin="not json")
    assert broken.returncode == 0 and broken.stdout == ""


# ---- identity --------------------------------------------------------------------------------------
def test_identity_resolves_in_order_and_never_guesses(project):
    repo, proj, _ = project
    adopt(repo)
    who = proj / "scripts" / "whoami.py"
    set_people(proj, [{"id": "ana", "name": "Ana Ng"}])
    env = {"DEMO_USER": ""}
    assert sh([PY, str(who)], repo, env={"DEMO_USER": "ana"}).stdout.strip() == "ana"
    assert sh([PY, str(who)], repo, env={"DEMO_USER": "zed"}, check=False).returncode != 0
    (proj / ".me").write_text("ana\n")
    assert sh([PY, str(who)], repo, env=env).stdout.strip() == "ana"
    (proj / ".me").unlink()
    assert sh([PY, str(who)], repo, env=env, check=False).returncode == 1     # git user "Tester" is unknown
    sh(["git", "config", "user.name", "Ana Ng"], repo)
    assert sh([PY, str(who)], repo, env=env).stdout.strip() == "ana"


# ---- the memory bucket -----------------------------------------------------------------------------
GOOD_MEMORY = """---
name: reference_the_fact
description: A fact the project should recall.
author: ana
scope: project
type: reference
source: logs/20260101a_X.md
---

The fact.
"""


def memory_case(proj, text, name="reference_the_fact.md", index=True):
    bucket = proj / ".claude_memory"
    (bucket / name).write_text(text)
    idx = bucket / "MEMORY.md"
    base = idx.read_text().split("\n- [")[0]
    idx.write_text(base + ("\n- [The fact](%s) — hook\n" % name if index else "\n"))
    return sh([PY, str(proj / "scripts" / "check_memory.py")], proj.parent, check=False)


def test_each_memory_rule_refuses_its_own_violation(project):
    repo, proj, _ = project
    adopt(repo)
    set_people(proj, [{"id": "ana"}])
    assert sh([PY, str(proj / "scripts" / "check_memory.py")], repo).returncode == 0      # empty bucket
    assert memory_case(proj, GOOD_MEMORY).returncode == 0
    for code, text, kw in [
        ("M6", GOOD_MEMORY, {"index": False}),
        ("M2", GOOD_MEMORY.replace("name: reference_the_fact", "name: reference_other"), {}),
        ("M5", GOOD_MEMORY.replace("The fact.", "See /global/homes/a/ana/x."), {}),
        ("M7", GOOD_MEMORY.replace("source: logs/20260101a_X.md\n", ""), {}),
        ("M1", GOOD_MEMORY.replace("scope: project", "scope: nowhere"), {}),
        ("M3", GOOD_MEMORY.replace("author: ana", "author: zed"), {}),
    ]:
        r = memory_case(proj, text, **kw)
        assert r.returncode == 1 and "[%s]" % code in r.stdout, (code, r.stdout)
    d = json.loads((proj / "PROJECT_STATE.json").read_text())
    d["areas"] = [{"id": "nowhere"}]
    (proj / "PROJECT_STATE.json").write_text(json.dumps(d))
    assert memory_case(proj, GOOD_MEMORY.replace("scope: project", "scope: nowhere")).returncode == 0


def test_wiring_links_unlinks_and_refuses_a_contested_clone_root(project, tmp_path):
    repo, proj, _ = project
    adopt(repo)
    home = tmp_path / "home"
    home.mkdir()
    wire = proj / "scripts" / "setup_memory.sh"
    assert sh(["bash", str(wire)], repo, env={"HOME": str(home)}).returncode == 0          # dry run
    assert not (home / ".claude").exists()
    sh(["bash", str(wire), "--wire"], repo, env={"HOME": str(home)})
    links = list((home / ".claude" / "projects").glob("*/memory"))
    assert len(links) == 1 and links[0].is_symlink()
    assert os.path.realpath(str(links[0])) == os.path.realpath(str(proj / ".claude_memory"))
    sh(["bash", str(wire), "--unwire"], repo, env={"HOME": str(home)})
    assert not links[0].is_symlink()
    (repo / ".claude_memory").mkdir()
    assert sh(["bash", str(wire), "--wire"], repo, env={"HOME": str(home)}, check=False).returncode == 1


# ---- the setup checker -----------------------------------------------------------------------------
def setup_rows(repo, proj, home):
    out = sh([PY, str(proj / "scripts" / "check_setup.py")], repo, env={"HOME": str(home)}, check=False).stdout
    rows = {}
    for line in out.splitlines():
        if line.strip().startswith("["):
            ok = line.strip().startswith("[  ok  ]")
            name = line.split("]", 1)[1].strip().split("  ")[0]
            rows[name] = ok
    return rows


def test_the_harness_rows_appear_once_adopted_and_turn_ok_when_set_up(project, tmp_path):
    repo, proj, _ = project
    home = tmp_path / "home"
    home.mkdir()
    before = setup_rows(repo, proj, home)
    assert "Identity" not in before and "Memory bucket" not in before
    adopt(repo)
    rows = setup_rows(repo, proj, home)
    assert rows["Identity"] is False and rows["Memory bucket"] is False and rows["Registrations"] is True
    set_people(proj, [{"id": "ana"}])
    (proj / ".me").write_text("ana\n")
    sh(["bash", str(proj / "scripts" / "setup_memory.sh"), "--wire"], repo, env={"HOME": str(home)})
    rows = setup_rows(repo, proj, home)
    assert rows["Identity"] and rows["Memory bucket"] and rows["Memories"] and rows["Registrations"]
    (proj / "REGISTRATIONS.md").write_text("nothing listed\n")
    assert setup_rows(repo, proj, home)["Registrations"] is False


def test_the_inventory_template_names_every_hook_the_harness_ships(project):
    repo, proj, _ = project
    adopt(repo)
    text = (TEMPLATES / "REGISTRATIONS.md.tmpl").read_text()
    for hook in sorted((proj / ".claude" / "hooks").glob("*.py")):
        assert hook.name in text, hook.name


# ---- the board -------------------------------------------------------------------------------------
def test_a_task_closes_only_when_a_log_names_it(project):
    repo, proj, _ = project
    state = proj / "scripts" / "state.py"
    r = sh([PY, str(state), "set", "T1", "completed"], repo, check=False)
    assert r.returncode == 1 and "REFUSED" in r.stdout
    (proj / "logs" / "20260101a_Plan.md").write_text(
        "# Plan\n\n**Date:** January 1, 2026\n**Author:** A\n**Status:** complete\n**Task:** T1\n\n---\n")
    assert sh([PY, str(state), "set", "T1", "completed"], repo).returncode == 0
    d = json.loads((proj / "PROJECT_STATE.json").read_text())
    d["tasks"] += [{"id": "T2", "status": "pending", "blockedBy": [], "notes": []},
                   {"id": "T3", "status": "completed", "blockedBy": [], "notes": []}]
    (proj / "PROJECT_STATE.json").write_text(json.dumps(d))
    sh([PY, str(state), "set", "T2", "completed", "--force"], repo)
    r = sh([PY, str(state), "check"], repo, check=False)
    assert r.returncode == 1 and "task T3 is completed but no log names it" in r.stdout
    assert "T2" not in r.stdout                                    # the forced close is recorded
    sh([PY, str(state), "note", "T2", "handed over"], repo)
    assert "handed over" in json.dumps(json.loads((proj / "PROJECT_STATE.json").read_text()))
