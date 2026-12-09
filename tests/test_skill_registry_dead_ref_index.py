"""The skill registry's dead-reference check reads git's index, not only the disk.

visibility: public

A skill citing a file that exists on disk but is neither committed nor staged must be refused: the
commit would otherwise carry a skill citing a file the branch lacks. A staged file and a file git
ignores (untracked by design, such as `tmp/`) must pass. Against the disk-only check this file's
first test fails, which is what it exists to show.

Run: ~/a2mc_env/bin/python -m pytest tests/test_skill_registry_dead_ref_index.py
Author: Jing Tao with Claude
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_skill_registry as csr  # noqa: E402

SKILL = "# demo\n\nRun `tools/demo_new_tool.py` before the step.\n"


def _repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "demo_new_tool.py").write_text("print('demo')\n")
    return tmp_path


def _dead_refs(root):
    return [p for p in csr.contract_check({"demo-skill": SKILL}, root=root) if p.startswith("DEAD-REF")]


def test_untracked_cited_file_is_a_dead_ref(tmp_path):
    root = _repo(tmp_path)
    found = _dead_refs(root)
    assert len(found) == 1 and "neither committed nor staged" in found[0]


def test_staged_cited_file_passes(tmp_path):
    root = _repo(tmp_path)
    subprocess.run(["git", "-C", str(root), "add", "tools/demo_new_tool.py"], check=True)
    assert _dead_refs(root) == []


def test_ignored_cited_file_passes(tmp_path):
    root = _repo(tmp_path)
    (root / ".gitignore").write_text("tools/demo_new_tool.py\n")
    assert _dead_refs(root) == []


def test_missing_cited_file_is_still_a_dead_ref(tmp_path):
    root = _repo(tmp_path)
    (root / "tools" / "demo_new_tool.py").unlink()
    found = _dead_refs(root)
    assert len(found) == 1 and "does not exist in the repo" in found[0]
