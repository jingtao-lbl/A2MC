"""`tools/check_tool_routed.py`: a new command-line script must be named by a skill, at commit.

visibility: public

Runs against a small git repository under pytest's tmp_path, with the checker and the tools it
imports copied in. It must FAIL a commit that adds a command-line script no skill names, and pass
one that stages the skill naming it, declares `Not routed:` with a reason, or adds a library. A
changelog mention, an unstaged skill edit and a too-short reason do not count.

Run:  ~/a2mc_env/bin/python3 -m pytest tests/test_check_tool_routed.py -p no:cacheprovider

Author: Jing Tao with Claude on Perlmutter.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
NEEDED = ("check_tool_routed.py", "generate_tool_index.py", "downstream.py", "capability_lookup.py")
CLI = '"""%s\n\nvisibility: public\n"""\nimport argparse\n\nif __name__ == "__main__":\n    argparse.ArgumentParser().parse_args()\n'
SKILL = "---\nname: run-thing\nvisibility: public\ndescription: Run the thing.\n---\n\n## Step 1\n\nRun `tools/old_tool.py`.\n%s\n## Changelog\n\n- once ran tools/in_changelog_only.py\n"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "tools").mkdir()
    for name in NEEDED:
        shutil.copy(str(REPO / "tools" / name), str(tmp_path / "tools" / name))
    write(tmp_path, "tools/old_tool.py", CLI % "An old tool.")
    write(tmp_path, ".claude/skills/run-thing/SKILL.md", SKILL % "")
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"],
                ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base", "--no-verify"]):
        subprocess.run(cmd, cwd=str(tmp_path), check=True)
    return tmp_path


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def add(root, *rels):
    subprocess.run(["git", "add", "--"] + list(rels), cwd=str(root), check=True)


def run(root, *args):
    r = subprocess.run([sys.executable, str(root / "tools" / "check_tool_routed.py")] + list(args), cwd=str(root),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=120)
    return r.returncode, r.stdout


def test_a_new_command_line_script_no_skill_names_FAILS_the_commit(repo):
    write(repo, "tools/new_tool.py", CLI % "Count the widgets in a run.")
    add(repo, "tools/new_tool.py")
    rc, said = run(repo, "--staged")
    assert rc == 1 and "tools/new_tool.py" in said and "named by no skill" in said, said
    assert "refine-skill" in said and "add-skill" in said and "Not routed:" in said


def test_naming_it_in_a_staged_skills_steps_passes_and_an_unstaged_edit_does_not(repo):
    write(repo, "tools/new_tool.py", CLI % "Count the widgets in a run.")
    add(repo, "tools/new_tool.py")
    write(repo, ".claude/skills/run-thing/SKILL.md", SKILL % "\n## Step 2\n\nThen `tools/new_tool.py`.\n")
    assert run(repo, "--staged")[0] == 1, "the skill edit is not staged"
    add(repo, ".claude/skills/run-thing/SKILL.md")
    rc, said = run(repo, "--staged")
    assert rc == 0, said


def test_CONTROL_a_changelog_mention_is_not_a_route(repo):
    """Fails if a tool named only in a skill's changelog counts as named by that skill."""
    write(repo, "tools/in_changelog_only.py", CLI % "A tool a changelog mentions.")
    add(repo, "tools/in_changelog_only.py")
    assert run(repo, "--staged")[0] == 1


def test_a_declared_reason_passes_and_is_printed_and_a_short_one_does_not(repo):
    write(repo, "scripts/helper.sh", "#!/bin/bash\n# visibility: public\n# helper.sh -- stage inputs\n# Not routed: run only by tools/old_tool.py, never by hand\n")
    add(repo, "scripts/helper.sh")
    rc, said = run(repo, "--staged")
    assert rc == 0 and "run only by tools/old_tool.py" in said, said
    write(repo, "scripts/helper.sh", "#!/bin/bash\n# helper.sh -- stage inputs\n# Not routed: one-off\n")
    add(repo, "scripts/helper.sh")
    rc, said = run(repo, "--staged")
    assert rc == 1 and "shorter than" in said, said


def test_a_library_a_test_and_a_file_elsewhere_are_not_judged(repo):
    write(repo, "tools/a_library.py", '"""Helpers other tools import."""\n\ndef f():\n    return 1\n')
    write(repo, "tests/test_x.py", CLI % "A test.")
    write(repo, "docs/x.py", CLI % "Not a tool.")
    write(repo, "phases/phase9_demo/deep/too_deep.py", CLI % "Not a phase script.")
    add(repo, "tools/a_library.py", "tests/test_x.py", "docs/x.py", "phases/phase9_demo/deep/too_deep.py")
    rc, said = run(repo, "--staged")
    assert rc == 0, said


def test_an_existing_unrouted_script_does_not_block_and_the_report_lists_it(repo):
    write(repo, "tools/legacy.py", CLI % "A tool from before the rule.")
    add(repo, "tools/legacy.py")
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "legacy", "--no-verify"],
                   cwd=str(repo), check=True)
    write(repo, "tools/legacy.py", CLI % "A tool from before the rule, edited.")
    add(repo, "tools/legacy.py")
    assert run(repo, "--staged")[0] == 0, "a modified file is not an added one"
    rc, said = run(repo, "--unrouted")
    assert rc == 0 and "tools/legacy.py" in said and "tools/old_tool.py" not in said, said
    rc, said = run(repo)
    assert "routed    tools/old_tool.py" in said and "run-thing" in said, said


def test_a_shipped_copy_is_skipped(repo):
    (repo / ".a2mc-downstream").write_text("shipped\n")
    write(repo, "tools/new_tool.py", CLI % "Count the widgets in a run.")
    add(repo, "tools/new_tool.py")
    rc, said = run(repo, "--staged")
    assert rc == 0 and "skip" in said, said
