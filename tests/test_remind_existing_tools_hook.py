"""Before a NEW script is written, the hook names the indexed tools with a similar name or purpose.

visibility: public

Each test runs the REAL hook as a subprocess under `python3` with PATH=/usr/bin:/bin, as the harness
does, against a sandbox repository under pytest's tmp_path that holds only a small written index, so
nothing here touches the real repository. Each control names what must stay silent. Account:
`memory/dev_logs_adapterkit/20261114g_The_Tool_Index_Is_Kept_Current_And_Shown_Before_A_New_Script_Is_Written.md`.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_remind_existing_tools_hook.py -p no:cacheprovider --basetemp=tmp/pytest_existing_tools

Author: Jing Tao with Claude on Perlmutter.
"""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "remind-existing-tools.py"
INDEX = """# A2MC Tool Index (GENERATED; do not hand-edit)

| script | | summary | named by |
|---|---|---|---|
| `tools/plot_ensemble_cases.py` | CLI | Ensemble case visualization against validation targets | `skill:plotting` |
| `tools/check_figure_captions.py` | CLI | A phase figure has its own caption in git | **ORPHAN** |
| `scripts/extract_trajectories.sh` | CLI | Extract daily flux trajectories from an ensemble | `AGENTS.md` |
| `tools/config.py` | lib | Configuration management | `CLAUDE.md` +3 |
"""


def sandbox(tmp_path, index=INDEX):
    for d in ("tools", "scripts", "docs/a2mc_reference", "use_cases/M_C/memory/phase_results/s", "use_cases/M_C/scripts"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    if index is not None:
        (tmp_path / "docs" / "a2mc_reference" / "tools_index.md").write_text(index)
    return tmp_path


def hook(root, rel, tool="Write"):
    payload = {"tool_name": tool, "tool_input": {"file_path": str(root / rel), "content": "x"}, "session_id": "s"}
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                       env={"CLAUDE_PROJECT_DIR": str(root), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""


def test_a_new_script_is_shown_the_tools_that_share_its_words(tmp_path):
    root = sandbox(tmp_path)
    said = hook(root, "use_cases/M_C/memory/phase_results/s/plot_ensemble_spread.py")
    assert "EXISTING TOOLS" in said and "tools/plot_ensemble_cases.py -- Ensemble case visualization" in said, said
    assert "check_figure_captions" not in said and "--like" in said, said
    assert "scripts/extract_trajectories.sh" in hook(root, "tools/extract_flux_trajectories.py")
    assert "tools/check_figure_captions.py" in hook(root, "scripts/caption_every_figure.sh")


def test_CONTROL_an_existing_file_another_folder_and_another_tool_are_silent(tmp_path):
    """Fails if the hook speaks on an edit of an existing script, or outside the script folders."""
    root = sandbox(tmp_path)
    (root / "tools" / "plot_ensemble_spread.py").write_text("x\n")
    assert hook(root, "tools/plot_ensemble_spread.py") == ""
    assert hook(root, "docs/plot_ensemble_spread.py") == ""
    assert hook(root, "tools/plot_ensemble_notes.md") == ""
    assert hook(root, "tools/plot_ensemble_more.py", tool="Edit") == ""


def test_CONTROL_a_name_that_matches_nothing_and_a_missing_index_are_silent(tmp_path):
    root = sandbox(tmp_path)
    assert hook(root, "tools/zebra_quux.py") == ""
    assert hook(root, "tools/check_run_file.py") == "", "only common words are shared"
    bare = sandbox(tmp_path / "bare", index=None)
    assert hook(bare, "tools/plot_ensemble_spread.py") == ""


def bash(root, command):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "session_id": "s", "cwd": str(root)}
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                       env={"CLAUDE_PROJECT_DIR": str(root), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""


def test_a_new_script_made_by_a_heredoc_is_shown_the_tools_too(tmp_path):
    """Fails if a Bash heredoc or `tee` that creates a new script in a script folder draws nothing, where the
    Write tool creating the same file would."""
    root = sandbox(tmp_path)
    said = bash(root, "cat > use_cases/M_C/memory/phase_results/s/plot_ensemble_spread.py <<'EOF'\nprint(1)\nEOF")
    assert "EXISTING TOOLS" in said and "tools/plot_ensemble_cases.py" in said, said
    said = bash(root, "echo start && tee scripts/extract_flux_trajectories.sh <<EOF > /dev/null\necho x\nEOF")
    assert "scripts/extract_trajectories.sh" in said, said


def test_CONTROL_appends_existing_files_variables_and_other_commands_are_silent(tmp_path):
    """Fails if the Bash reading speaks on an append, an existing script, a target it cannot resolve, a file
    outside the script folders, or a command that writes no heredoc."""
    root = sandbox(tmp_path)
    (root / "tools" / "plot_ensemble_spread.py").write_text("x\n")
    for cmd in ("cat >> tools/plot_ensemble_more.py <<'EOF'\nx\nEOF",
                "cat > tools/plot_ensemble_spread.py <<'EOF'\nx\nEOF",
                "cat > \"$D/plot_ensemble_spread.py\" <<'EOF'\nx\nEOF",
                "cat > docs/plot_ensemble_spread.py <<'EOF'\nx\nEOF",
                "python3 tools/plot_ensemble_cases.py --help"):
        assert bash(root, cmd) == "", cmd


def test_a_broken_payload_never_breaks_the_tool_call():
    r = subprocess.run(["python3", str(HOOK)], input="not json", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout.strip() == ""
