"""The shared-core check passes identical cores and fails on drift, a private block, bad markers or an over-budget core.

visibility: public

Runs with no case and no second branch: both copies are files the test writes.

What would make these FAIL:
  * two cores that differ outside a slot passing as identical;
  * a difference inside a branch slot failing;
  * a private block inside the core passing;
  * a core over the budget passing, or an unreadable other copy reported as a pass.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools import check_shared_core as csc  # noqa: E402

CORE = "## Rules\n\n1. Verify, don't assume.\n\n<!-- branch: where the model stores are -->\n{slot}\n\n2. Drive the workflow.\n"


def _doc(tmp_path: Path, name: str, slot: str, core: str = CORE, extra: str = "") -> Path:
    p = tmp_path / name
    p.write_text("# Contract\n\nMine alone, before.\n\n<!-- core:begin -->\n" + core.format(slot=slot)
                 + extra + "<!-- core:end -->\n\nMine alone, after: " + name + "\n")
    return p


def _run(a: Path, b: Path | None = None, *more) -> int:
    args = ["--file", str(a)] + (["--against-file", str(b)] if b else []) + list(more)
    return csc.main(args)


def test_identical_cores_pass_though_the_slots_and_the_rest_differ(tmp_path):
    a = _doc(tmp_path, "a.md", "memory/alpha/ holds them here.\nA second slot line.")
    b = _doc(tmp_path, "b.md", "memory/beta/ on this branch.")
    assert _run(a, b) == 0


def test_a_difference_outside_a_slot_fails(tmp_path):
    a = _doc(tmp_path, "a.md", "x")
    b = _doc(tmp_path, "b.md", "x", core=CORE.replace("Drive the workflow", "Drive the loop"))
    assert _run(a, b) == 1


def test_a_private_block_inside_the_core_fails(tmp_path):
    a = _doc(tmp_path, "a.md", "x", extra="<!-- private -->\nsecret\n<!-- /private -->\n")
    assert _run(a) == 1


def test_bad_markers_fail_and_no_markers_pass(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text("<!-- core:begin -->\nnever ends\n")
    assert _run(bad) == 1
    plain = tmp_path / "plain.md"
    plain.write_text("# No core here\n")
    assert _run(plain) == 0


def test_the_budget_and_an_unreadable_copy(tmp_path):
    a = _doc(tmp_path, "a.md", "x")
    assert _run(a, None, "--max-bytes", "10000") == 0
    assert _run(a, None, "--max-bytes", "20") == 1
    assert _run(a, tmp_path / "missing.md") == 2
    assert csc.main(["--file", str(a), "--against", "no-such-ref-anywhere"]) == 2


def test_the_other_copy_without_markers_is_a_failure(tmp_path):
    a = _doc(tmp_path, "a.md", "x")
    plain = tmp_path / "plain.md"
    plain.write_text("# No core here\n")
    assert _run(a, plain) == 1


def test_an_unreadable_copy_is_never_a_pass_even_with_no_core_here(tmp_path):
    plain = tmp_path / "plain.md"
    plain.write_text("# No core here\n")
    assert csc.main(["--file", str(plain), "--against", "no-such-ref-anywhere"]) == 2
    assert _run(plain, tmp_path / "missing.md") == 2
    a = _doc(tmp_path, "a.md", "x")
    assert _run(plain, a) == 1          # the other branch has the core and this file lost it


def test_staged_judges_what_the_commit_holds_not_the_working_tree(tmp_path, monkeypatch):
    import subprocess
    env = dict(__import__("os").environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, env=env)
    a = _doc(tmp_path, "a.md", "x")
    subprocess.run(["git", "-C", str(tmp_path), "add", "a.md"], check=True, env=env)
    # staged: a good core. Then the working tree is broken without staging it.
    a.write_text(a.read_text().replace("<!-- core:end -->", ""))
    monkeypatch.chdir(tmp_path)
    assert csc.main(["--file", "a.md"]) == 1                 # the working tree: a begin with no end
    assert csc.main(["--file", "a.md", "--staged"]) == 0     # what the commit holds
    assert csc.main(["--file", "never_staged.md", "--staged"]) == 2
