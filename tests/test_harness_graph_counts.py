"""The harness overview's live counts come from the files git tracks, and a memory count is memories only.

visibility: public

`tools/generate_harness_graph.py --overview` writes counts into a committed page, so a count read from
the disk let one machine's untracked files change the page, and the memory count included the
bucket's own CLAUDE.md, which is not a memory (memory/dev_logs_adapterkit/20261106d_*). Each test
builds a scratch git repository under the pytest base temp and calls `counts(root)` on it.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_harness_graph_counts.py -p no:cacheprovider

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
GEN = REPO / "tools" / "generate_harness_graph.py"


def load():
    spec = importlib.util.spec_from_file_location("_hgen_counts", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


def put(root, rel, text="x\n"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return rel


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    git(r, "config", "user.email", "t@example.org")
    git(r, "config", "user.name", "t")
    tracked = [
        put(r, ".githooks/pre-commit", "# (1) tools/check_a.py\n# (2) tools/check_b.py\n"),
        put(r, ".claude/skills/one/SKILL.md", "uses tools/check_a.py\n"),
        put(r, ".claude/skills/two/SKILL.md", "no checker\n"),
        put(r, ".claude/hooks/h.py"),
        put(r, ".claude_memory/MEMORY.md"),
        put(r, ".claude_memory/CLAUDE.md"),
        put(r, ".claude_memory/feedback_a.md"),
        put(r, ".claude_memory/feedback_b.md"),
        put(r, "memory/dev_logs_adapterkit/20261106a_x.md"),
        put(r, "memory/dev_logs_adapterkit/reflection/20261106a_y.md"),
        put(r, "tools/check_a.py"),
        put(r, "tools/sub/nested.py"),
    ]
    git(r, "add", *tracked)
    git(r, "commit", "-qm", "init")
    # present on this disk only
    put(r, ".claude_memory/feedback_untracked.md")
    put(r, "tools/untracked.py")
    put(r, ".claude/skills/three/SKILL.md")
    put(r, ".claude/hooks/untracked.py")
    return r


def test_memories_are_tracked_memory_files_without_the_index_or_the_buckets_claude_md(repo):
    assert load().counts(repo)["memories"] == 2


def test_tools_skills_and_agent_hooks_count_tracked_top_level_files_only(repo):
    c = load().counts(repo)
    assert c["tools"] == 1 and c["skills"] == 2 and c["agenthooks"] == 1, c


def test_dev_logs_count_the_top_level_logs_not_the_reflection_folder(repo):
    assert load().counts(repo)["devlogs"] == 1


def test_counts_from_the_hook_text_are_unchanged(repo):
    c = load().counts(repo)
    assert c["checks"] == 2 and c["checkers"] == 2 and c["skills_with_checker"] == 1, c


def test_outside_a_git_checkout_it_stops_rather_than_counting_the_disk(tmp_path):
    plain = tmp_path / "plain"
    (plain / ".githooks").mkdir(parents=True)
    (plain / ".githooks" / "pre-commit").write_text("# (1) tools/check_a.py\n")
    with pytest.raises(SystemExit):
        load().counts(plain)
