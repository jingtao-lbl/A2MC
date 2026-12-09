"""Before an EDIT a repository script is read in full and its uses searched; before a RUN its effects are shown.

visibility: public

Each test runs the REAL hook as a subprocess under `python3` with PATH=/usr/bin:/bin, as the harness
does, against a sandbox repository and a synthetic session transcript under pytest's tmp_path, so
nothing here touches the real repository. Each test names what would make it fail. Accounts:
`memory/dev_logs_adapterkit/20261023m_A_Script_Is_Read_In_Full_Before_It_Is_Run_Or_Edited.md` and,
for the split between running and editing,
`memory/dev_logs_adapterkit/20261114c_Before_A_Run_The_Hook_Shows_A_Scripts_Effects.md`.

Author: Jing Tao with Claude on Perlmutter.
"""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "remind-read-script-before-run.py"


class Session:
    """A sandbox repository and a transcript that records tool calls as the harness writes them."""

    def __init__(self, root):
        self.root = root
        self.lines = []
        self.n = 0
        root.mkdir(parents=True, exist_ok=True)
        (root / "tools").mkdir()
        (root / "tests").mkdir()
        self.tool = root / "tools" / "a_tool.py"
        self.tool.write_text("".join("line %d\n" % i for i in range(1, 41)))
        (root / "README.md").write_text("not a script\n")
        self.transcript = root / "t.jsonl"

    def call(self, name, inp, error=False):
        self.n += 1
        tid = "id%d" % self.n
        self.lines.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": tid, "name": name, "input": inp}]}})
        self.lines.append({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": tid, "is_error": error, "content": "ok"}]}})

    def compact(self):
        self.lines.append({"type": "system", "subtype": "compact_boundary"})

    def hook(self, tool, inp, transcript=True, session="s1"):
        self.transcript.write_text("".join(json.dumps(l) + "\n" for l in self.lines))
        payload = {"tool_name": tool, "tool_input": inp, "session_id": session, "tool_use_id": "now",
                   "cwd": str(self.root)}
        if transcript:
            payload["transcript_path"] = str(self.transcript)
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                           env={"CLAUDE_PROJECT_DIR": str(self.root), "PATH": "/usr/bin:/bin"})
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""

    def run(self, command, **kw):
        return self.hook("Bash", {"command": command}, **kw)

    def edit(self, **kw):
        """An Edit of the sandbox tool: the action the full-read rule governs."""
        return self.hook("Edit", {"file_path": str(self.tool), "old_string": "a", "new_string": "b"}, **kw)


def test_a_script_never_read_is_named_with_its_unread_lines_and_the_missing_search(tmp_path):
    s = Session(tmp_path)
    said = s.edit()
    assert "READ IT FIRST" in said and "tools/a_tool.py: lines 1-40 of 40 not read; its uses not searched" in said


def test_a_full_read_and_a_search_since_the_compaction_silence_it(tmp_path):
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)})
    s.call("Bash", {"command": "git grep -n a_tool"})
    assert s.edit() == ""


def test_a_read_from_before_the_newest_compaction_does_not_count(tmp_path):
    """Fails if the hook ignores the compaction boundary: compaction drops the file text from context."""
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)})
    s.call("Bash", {"command": "git grep -n a_tool"})
    s.compact()
    assert "lines 1-40 of 40 not read; its uses not searched" in s.edit()


def test_partial_reads_leave_exactly_the_unread_ranges(tmp_path):
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool), "offset": 1, "limit": 10})
    s.call("Bash", {"command": "sed -n 21,30p tools/a_tool.py"})
    assert "lines 11-20, 31-40 of 40 not read" in s.edit()


def test_a_failed_read_does_not_count(tmp_path):
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)}, error=True)
    assert "lines 1-40 of 40 not read" in s.edit()


def test_output_not_seen_is_not_a_read(tmp_path):
    """Fails if an append, a filtered pipe or a redirect counts as reading the file."""
    s = Session(tmp_path)
    s.call("Bash", {"command": "cat >> tools/a_tool.py <<'EOF'\nmore\nEOF"})
    s.call("Bash", {"command": "cat tools/a_tool.py | head -5"})
    s.call("Bash", {"command": "cat tools/a_tool.py > copy.py"})
    assert "lines 1-40 of 40 not read" in s.edit()


def test_a_read_whose_result_is_not_recorded_yet_counts_and_a_failed_one_does_not(tmp_path):
    """The transcript records a batch's results after the whole batch: a call made in the same batch
    has run, so it counts. Fails if only resolved reads count, or if an error result is ignored."""
    s = Session(tmp_path)
    s.lines.append({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "batch", "name": "Read", "input": {"file_path": str(s.tool)}}]}})
    assert "not read" not in s.edit()
    s.lines.append({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "batch", "is_error": True, "content": "too large"}]}})
    assert "lines 1-40 of 40 not read" in s.edit()


def test_cat_and_a_whole_file_write_are_reads(tmp_path):
    s = Session(tmp_path)
    s.call("Bash", {"command": "cat tools/a_tool.py"})
    assert "not read" not in s.edit()
    s2 = Session(tmp_path / "w")
    s2.call("Write", {"file_path": str(s2.tool), "content": "x"})
    assert "not read" not in s2.edit()


def test_lines_this_sessions_own_edit_added_do_not_count_as_unread(tmp_path):
    """A file read in full and then grown by the session's own Edit is still read in full. Fails if
    each further edit of a growing file is held until the lines just written are read back."""
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)})
    s.call("Bash", {"command": "git grep -n a_tool"})
    s.call("Edit", {"file_path": str(s.tool), "old_string": "line 5\n", "new_string": "line 5\nnew a\nnew b\nnew c\n"})
    s.tool.write_text("".join("line %d\n" % i for i in range(1, 44)))        # the file as the edit left it
    assert s.edit() == ""


def test_CONTROL_an_edit_does_not_make_an_unread_or_half_read_file_read(tmp_path):
    """Fails if a session's edit counts as reading the file: only the lines it ADDED are credited."""
    s = Session(tmp_path)
    s.call("Edit", {"file_path": str(s.tool), "old_string": "line 5\n", "new_string": "line 5\nnew a\nnew b\nnew c\n"})
    s.tool.write_text("".join("line %d\n" % i for i in range(1, 44)))
    assert "lines 1-43 of 43 not read" in s.edit()
    s2 = Session(tmp_path / "half")
    s2.call("Read", {"file_path": str(s2.tool), "offset": 1, "limit": 10})
    s2.call("Edit", {"file_path": str(s2.tool), "old_string": "line 5\n", "new_string": "line 5\nnew a\nnew b\nnew c\n"})
    s2.tool.write_text("".join("line %d\n" % i for i in range(1, 44)))
    assert "lines 14-43 of 43 not read" in s2.edit()
    s3 = Session(tmp_path / "failed")
    s3.call("Read", {"file_path": str(s3.tool), "offset": 1, "limit": 40})
    s3.call("Edit", {"file_path": str(s3.tool), "old_string": "x\n", "new_string": "x\ny\nz\n"}, error=True)
    s3.tool.write_text("".join("line %d\n" % i for i in range(1, 43)))
    assert "lines 41-42 of 42 not read" in s3.edit()


def test_grepping_inside_the_file_is_not_searching_for_its_uses(tmp_path):
    """Fails if a search counts when the name is only the FILE being searched, not the pattern."""
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)})
    s.call("Bash", {"command": "grep -n line tools/a_tool.py"})
    assert "its uses not searched" in s.edit()


def test_pytest_shows_the_effects_of_the_test_file_and_its_conftest(tmp_path):
    """Fails if a pytest run resolves to no file, or if the conftest beside the test is not included."""
    s = Session(tmp_path)
    (tmp_path / "tests" / "test_x.py").write_text(
        "import subprocess\ndef test_x(tmp_path):\n    subprocess.run(['git', 'config', 'core.hooksPath', 'x'])\n")
    (tmp_path / "tests" / "conftest.py").write_text("import os\nos.makedirs('tmp/x')\n")
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    said = s.run("timeout 60 ~/a2mc_env/bin/python -m pytest tests/test_x.py -q --basetemp=tmp/p")
    assert "EFFECTS" in said and "[git]" in said and "core.hooksPath" in said, said
    assert "tests/conftest.py" in said and "[write] os.makedirs" in said, said
    assert "pytest.ini" not in said      # not a script: no .py/.sh suffix and no #! line


# ---- a RUN is shown its effects; a read-only script draws nothing -------------------------------
def test_a_run_of_a_script_with_effects_shows_them_and_asks_for_no_full_read(tmp_path):
    s = Session(tmp_path)
    s.tool.write_text("import os, shutil\nshutil.rmtree('build')\nos.rename('a', 'b')\n")
    said = s.run("python3 tools/a_tool.py")
    assert "EFFECTS" in said and "L2" in said and "[delete] shutil.rmtree('build')" in said, said
    assert "[write] os.rename('a', 'b')" in said
    assert "not read" not in said and "READ IT FIRST" not in said, said


def test_CONTROL_a_run_of_a_read_only_script_is_silent(tmp_path):
    """The sandbox tool is forty lines of plain text: nothing to show, so nothing is said. Fails if
    the hook still demands a read before every run."""
    s = Session(tmp_path)
    assert s.run("python3 tools/a_tool.py --check") == ""


def test_the_effects_are_shown_once_and_again_after_a_compaction_or_a_change(tmp_path):
    """Fails if the digest repeats on every run (wallpaper), or never returns after the conversation
    is compacted or the script changes."""
    s = Session(tmp_path)
    s.tool.write_text("import os\nos.remove('x')\n")
    assert "EFFECTS" in s.run("python3 tools/a_tool.py")
    assert s.run("python3 tools/a_tool.py") == ""
    s.compact()
    assert "EFFECTS" in s.run("python3 tools/a_tool.py")
    assert s.run("python3 tools/a_tool.py") == ""
    s.tool.write_text("import os\nos.remove('y')\n")
    assert "os.remove('y')" in s.run("python3 tools/a_tool.py")


def test_a_run_follows_one_call_into_a_script_it_executes(tmp_path):
    """The 2026-10-23 shape: the script run looks harmless and the effect sits in what it calls."""
    s = Session(tmp_path)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "setup.sh").write_text("#!/bin/bash\ngit config core.hooksPath .githooks\n")
    s.tool.write_text("import subprocess\nsubprocess.run(['bash', 'scripts/setup.sh'])\n")
    said = s.run("python3 tools/a_tool.py")
    assert "setup.sh" in said and "[git] git config core.hooksPath .githooks" in said, said


def test_an_edit_of_an_existing_script_is_checked_and_a_new_file_is_not(tmp_path):
    s = Session(tmp_path)
    said = s.edit()
    assert "READ IT FIRST" in said and "edits" in said and "Before EDITING a script" in said, said
    assert s.hook("Write", {"file_path": str(tmp_path / "tools" / "new_tool.py"), "content": "x"}) == ""


def test_an_agent_prompt_that_runs_things_is_reminded_and_one_that_reads_is_not(tmp_path):
    s = Session(tmp_path)
    assert "AGENT RUN" in s.hook("Agent", {"prompt": "audit the checkers; run pytest on each test", "description": "x"})
    assert s.hook("Agent", {"prompt": "read tools/a_tool.py and summarize it", "description": "x"}) == ""


def test_CONTROL_non_scripts_and_scripts_outside_the_repository_are_silent(tmp_path):
    s = Session(tmp_path / "repo")
    outside = tmp_path / "elsewhere.py"
    outside.write_text("print(1)\n")
    assert s.run("cat README.md; ls tools") == ""
    assert s.run("python3 %s" % outside) == ""
    assert s.run("python3 -c 'print(1)'") == ""


def test_with_no_transcript_it_reminds_once_per_session_per_script(tmp_path):
    s = Session(tmp_path)
    assert "cannot be checked here" in s.edit(transcript=False)
    assert s.edit(transcript=False) == ""
    assert "cannot be checked here" in s.edit(transcript=False, session="s2")


def test_a_whole_suite_gets_one_count_reminder(tmp_path):
    s = Session(tmp_path)
    for i in range(25):
        (tmp_path / "tests" / ("test_%02d.py" % i)).write_text("def test():\n    pass\n")
    said = s.run("python3 -m pytest")
    assert "25 repository scripts at once" in said or "26 repository scripts at once" in said, said


def test_a_broken_payload_never_breaks_the_tool_call():
    r = subprocess.run(["python3", str(HOOK)], input="not json", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout.strip() == ""
