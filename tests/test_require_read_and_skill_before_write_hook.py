"""The write gate: an edit of an unread script is refused, and a write into a governed path before its skill.

visibility: public

Each test runs the REAL hook as a subprocess under `python3` with PATH=/usr/bin:/bin, as the harness
does, against a sandbox repository and a synthetic session transcript under pytest's tmp_path, so
nothing here touches the real repository. Each control names what must still be refused or allowed.
Account: `memory/dev_logs_adapterkit/20261114d_A_Write_Is_Refused_Until_The_Script_Is_Read_And_The_Skill_Loaded.md`.

Author: Jing Tao with Claude on Perlmutter.
"""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "require-read-and-skill-before-write.py"
SKILLS = ("log", "calibration-log", "phase3-diagnosis", "write-report", "refine-skill", "add-skill",
          "update-harness-config", "manage-auto-memory", "wire-knowledge-graph")


class Session:
    def __init__(self, root, skills=SKILLS):
        self.root, self.lines, self.n = root, [], 0
        for d in ("tools", "memory/dev_logs_x", "use_cases/M_C/memory/logs", "use_cases/M_C/reports/r",
                  ".claude/hooks", ".claude_memory", "models/m", "docs"):
            (root / d).mkdir(parents=True, exist_ok=True)
        for s in skills:
            (root / ".claude" / "skills" / s).mkdir(parents=True, exist_ok=True)
            (root / ".claude" / "skills" / s / "SKILL.md").write_text("---\nname: %s\n---\n" % s)
        self.tool = root / "tools" / "a_tool.py"
        self.tool.write_text("".join("line %d\n" % i for i in range(1, 41)))
        self.transcript = root / "t.jsonl"

    def call(self, name, inp, error=False):
        self.n += 1
        tid = "id%d" % self.n
        self.lines.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": tid, "name": name, "input": inp}]}})
        self.lines.append({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": tid, "is_error": error, "content": "ok"}]}})

    def skill(self, name):
        self.call("Skill", {"skill": name})

    def compact(self):
        self.lines.append({"type": "system", "subtype": "compact_boundary"})

    def write(self, rel, tool="Write", transcript=True, env=None):
        """The hook's refusal reason for a write to `rel`, or '' when it lets the write through."""
        self.transcript.write_text("".join(json.dumps(l) + "\n" for l in self.lines))
        payload = {"tool_name": tool, "tool_input": {"file_path": str(self.root / rel), "content": "x"},
                   "session_id": "s1", "tool_use_id": "now", "cwd": str(self.root)}
        if transcript:
            payload["transcript_path"] = str(self.transcript)
        e = {"CLAUDE_PROJECT_DIR": str(self.root), "PATH": "/usr/bin:/bin"}
        e.update(env or {})
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=60, env=e)
        assert r.returncode == 0, r.stderr
        if not r.stdout.strip():
            return ""
        out = json.loads(r.stdout)["hookSpecificOutput"]
        assert out["permissionDecision"] == "deny"
        return out["permissionDecisionReason"]

    def bash(self, command):
        """The hook's refusal reason for a Bash command, or '' when it lets the command through."""
        self.transcript.write_text("".join(json.dumps(l) + "\n" for l in self.lines))
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "session_id": "s1",
                   "tool_use_id": "now", "cwd": str(self.root), "transcript_path": str(self.transcript)}
        r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                           env={"CLAUDE_PROJECT_DIR": str(self.root), "PATH": "/usr/bin:/bin"})
        assert r.returncode == 0, r.stderr
        if not r.stdout.strip():
            return ""
        out = json.loads(r.stdout)["hookSpecificOutput"]
        assert out["permissionDecision"] == "deny"
        return out["permissionDecisionReason"]


# ---- A. a script is read in full before it is edited ---------------------------------------------
def test_an_edit_of_an_unread_script_is_refused_with_its_unread_lines(tmp_path):
    s = Session(tmp_path)
    said = s.write("tools/a_tool.py", tool="Edit")
    assert "READ IT FIRST" in said and "tools/a_tool.py" in said and "lines 1-40 of 40" in said, said


def test_a_full_read_since_the_compaction_lets_the_edit_through(tmp_path):
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)})
    assert s.write("tools/a_tool.py", tool="Edit") == ""


def test_a_partial_read_is_refused_for_exactly_the_rest(tmp_path):
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool), "offset": 1, "limit": 30})
    assert "lines 31-40 of 40" in s.write("tools/a_tool.py", tool="Edit")


def test_a_read_from_before_the_compaction_does_not_count(tmp_path):
    """Fails if the gate ignores the compaction boundary, which drops the file's text from context."""
    s = Session(tmp_path)
    s.call("Read", {"file_path": str(s.tool)})
    s.compact()
    assert "READ IT FIRST" in s.write("tools/a_tool.py", tool="Edit")


def test_CONTROL_a_new_file_and_a_non_script_are_not_held_on_reading(tmp_path):
    s = Session(tmp_path)
    assert s.write("tools/brand_new.py") == ""
    (tmp_path / "docs" / "note.md").write_text("text\n")
    assert s.write("docs/note.md", tool="Edit") == ""


def test_CONTROL_a_script_this_session_wrote_whole_counts_as_read(tmp_path):
    s = Session(tmp_path)
    s.call("Write", {"file_path": str(s.tool), "content": "x"})
    assert s.write("tools/a_tool.py", tool="Edit") == ""


# ---- B. a governed path needs its skill loaded since the compaction ------------------------------
CASES = [
    ("memory/dev_logs_x/20260101a_Topic.md", "log"),
    ("use_cases/M_C/memory/logs/20260101a_Topic.md", "calibration-log"),
    ("use_cases/M_C/reports/r/report.md", "write-report"),
    (".claude/skills/log/SKILL.md", "refine-skill"),
    (".claude/hooks/some-hook.py", "update-harness-config"),
    (".claude/settings.json", "update-harness-config"),
    (".claude_memory/feedback_x.md", "manage-auto-memory"),
    ("models/m/curated_seed.yaml", "wire-knowledge-graph"),
]


def test_each_governed_path_is_refused_until_its_skill_is_loaded(tmp_path):
    for i, (rel, skill) in enumerate(CASES):
        s = Session(tmp_path / str(i))
        said = s.write(rel)
        assert "LOAD THE SKILL FIRST" in said and "`%s`" % skill in said, (rel, said)
        s.skill(skill)
        assert s.write(rel) == "", rel


def test_a_skill_loaded_before_the_compaction_does_not_count(tmp_path):
    """Fails if a skill whose text the compaction discarded still opens the gate."""
    s = Session(tmp_path)
    s.skill("log")
    assert s.write("memory/dev_logs_x/20260101a_Topic.md") == ""
    s.compact()
    assert "LOAD THE SKILL FIRST" in s.write("memory/dev_logs_x/20260101a_Topic.md")


def test_any_one_of_the_governing_skills_opens_the_gate(tmp_path):
    s = Session(tmp_path)
    s.skill("phase3-diagnosis")
    assert s.write("use_cases/M_C/memory/logs/20260101a_phase3_x.md") == ""
    s2 = Session(tmp_path / "b")
    s2.skill("add-skill")
    assert s2.write(".claude/skills/log/SKILL.md") == ""


def test_CONTROL_the_wrong_skill_does_not_open_it(tmp_path):
    s = Session(tmp_path)
    s.skill("write-report")
    assert "LOAD THE SKILL FIRST" in s.write("memory/dev_logs_x/20260101a_Topic.md")


def test_CONTROL_an_ungoverned_path_is_never_held(tmp_path):
    s = Session(tmp_path)
    for rel in ("docs/note.md", "use_cases/M_C/config/x.sh", "tools/new_tool.py", "README.md"):
        assert s.write(rel) == "", rel


def test_a_governing_skill_absent_from_the_tree_is_not_required(tmp_path):
    """A released copy ships without the private `log` skill: its dev-log path must not be held."""
    s = Session(tmp_path, skills=("calibration-log",))
    assert s.write("memory/dev_logs_x/20260101a_Topic.md") == ""
    assert "LOAD THE SKILL FIRST" in s.write("use_cases/M_C/memory/logs/20260101a_Topic.md")


def test_a_new_script_under_tools_or_scripts_needs_add_tool_and_an_edit_of_one_does_not(tmp_path):
    """The row governs CREATING the file. Fails if it also holds an edit of an existing script (that
    is the full-read rule's job), or reaches a new file outside tools/, scripts/ and a case's reports/
    (a case's scripts/ and results folders have their own commit checks)."""
    s = Session(tmp_path, skills=SKILLS + ("add-tool",))
    (tmp_path / "scripts").mkdir()
    for rel in ("tools/new_tool.py", "scripts/new_pipeline.sh", "tools/sub/new_helper.py",
                "use_cases/M_C/reports/build_pdfs.sh", "use_cases/M_C/reports/r/make_figures.py"):
        said = s.write(rel)
        assert "LOAD THE SKILL FIRST" in said and "a new script" in said and "`add-tool`" in said, (rel, said)
    assert "`add-tool`" in s.bash("cat > tools/new_tool.py <<'EOF'\nprint(1)\nEOF")
    s.call("Read", {"file_path": str(s.tool)})
    assert s.write("tools/a_tool.py", tool="Edit") == ""                  # exists: not this row
    for rel in ("tests/test_new.py", "use_cases/M_C/scripts/new_plot.py", "tools/notes.md"):
        assert s.write(rel) == "", rel
    s.skill("add-tool")
    assert s.write("tools/new_tool.py") == "" and s.write("scripts/new_pipeline.sh") == ""


def test_both_problems_are_named_together(tmp_path):
    s = Session(tmp_path)
    (tmp_path / ".claude" / "hooks" / "some-hook.py").write_text("print(1)\nprint(2)\n")
    said = s.write(".claude/hooks/some-hook.py", tool="Edit")
    assert "READ IT FIRST" in said and "LOAD THE SKILL FIRST" in said, said


# ---- C. a Bash command that writes a file in one of the plain forms ------------------------------
LOG = "memory/dev_logs_x/20260101a_Topic.md"


def test_a_redirection_tee_and_sed_onto_a_governed_path_are_refused(tmp_path):
    s = Session(tmp_path)
    (tmp_path / LOG).write_text("old\n")
    for cmd in ("cat > %s <<'EOF'\nbody > not/a/target.md\nEOF" % LOG,
                "echo more >> %s" % LOG,
                "echo x >%s" % LOG,
                "echo x | tee -a %s" % LOG,
                "sed -i 's/old/new/' %s" % LOG,
                "cd memory/dev_logs_x && echo x > 20260101a_Topic.md",
                "X=1 sed -i.bak -e 's/a/b/' %s && echo done" % LOG):
        said = s.bash(cmd)
        assert "LOAD THE SKILL FIRST" in said and "`log`" in said and "A2MC_WRITE_GATE_OVERRIDE" in said, (cmd, said)
    s.skill("log")
    assert s.bash("echo more >> %s" % LOG) == ""


def test_a_bash_write_onto_an_unread_script_is_refused_until_it_is_read(tmp_path):
    s = Session(tmp_path)
    for cmd in ("sed -i 's/line 3/x/' tools/a_tool.py", "echo 'print(1)' >> tools/a_tool.py"):
        said = s.bash(cmd)
        assert "READ IT FIRST" in said and "lines 1-40 of 40" in said, (cmd, said)
    s.call("Read", {"file_path": str(s.tool)})
    assert s.bash("sed -i 's/line 3/x/' tools/a_tool.py") == ""


def test_CONTROL_bash_commands_that_do_not_write_there_pass(tmp_path):
    """Fails if the Bash reading refuses a read, a quoted `>`, a heredoc body or an ungoverned write."""
    s = Session(tmp_path)
    (tmp_path / LOG).write_text("old\n")
    for cmd in ("cat %s" % LOG,
                "sed -n 1,5p tools/a_tool.py",
                "grep -c x %s > docs/count.txt 2>&1" % LOG,
                'echo "see > %s"' % LOG,
                "git commit -F - <<'EOF'\nfix > %s\nEOF" % LOG,
                "python3 tools/a_tool.py 2>/dev/null >/dev/null",
                "echo x > tools/brand_new.py",
                "echo x > \"$OUT\"",
                "ls"):
        assert s.bash(cmd) == "", cmd


def test_a_variable_assigned_in_the_command_is_expanded_before_the_target_is_read(tmp_path):
    """Fails if `sed -i` on `$D/<script>` passes when D is assigned earlier in the same command, by a plain
    value or by `$(ls -d <pattern>)` matching one path: how unread scripts were edited past the gate."""
    s = Session(tmp_path)
    for cmd in ("D=tools && sed -i 's/line 3/x/' $D/a_tool.py",
                'C=tools; D="$C" && sed -i "s/a/b/" "${D}/a_tool.py"',
                "D=$(ls -d too*) && sed -i 's/line 3/x/' \"$D/a_tool.py\"",
                "D=tools && cd $D && sed -i 's/x/y/' a_tool.py"):
        said = s.bash(cmd)
        assert "READ IT FIRST" in said and "tools/a_tool.py" in said, (cmd, said)
    s.call("Read", {"file_path": str(s.tool)})
    assert s.bash("D=tools && sed -i 's/line 3/x/' $D/a_tool.py") == ""


def test_a_python_heredoc_or_dash_c_that_writes_a_named_script_is_refused(tmp_path):
    """Fails if a Python program that writes a file is let through while it names an unread script among
    its arguments or as a string literal."""
    s = Session(tmp_path)
    prog = "from pathlib import Path\nimport sys\np = Path(sys.argv[1])\np.write_text(p.read_text())\n"
    for cmd in ("~/a2mc_env/bin/python - tools/a_tool.py <<'PYEOF'\n%sPYEOF" % prog,
                "D=tools && python3 - \"$D/a_tool.py\" > out.txt 2>&1 <<'EOF'\n%sEOF" % prog,
                "python3 -c \"open('tools/a_tool.py', 'w').write('x')\"",
                "python3 - <<'EOF'\nimport shutil\nshutil.copy('docs/x.py', 'tools/a_tool.py')\nEOF"):
        said = s.bash(cmd)
        assert "READ IT FIRST" in said and "tools/a_tool.py" in said, (cmd, said)
    s.call("Read", {"file_path": str(s.tool)})
    assert s.bash("~/a2mc_env/bin/python - tools/a_tool.py <<'PYEOF'\n%sPYEOF" % prog) == ""


def test_CONTROL_a_python_program_that_writes_nothing_or_names_no_script_passes(tmp_path):
    """Fails if the Python reading holds a program that only reads a script, one that writes but names only
    data, a script run from a file, or a variable the command never assigns."""
    s = Session(tmp_path)
    (tmp_path / "docs" / "data.csv").write_text("a,b\n")
    for cmd in ("python3 - tools/a_tool.py <<'EOF'\nprint(open('tools/a_tool.py').read())\nEOF",
                "python3 - docs/data.csv <<'EOF'\nimport sys\nopen('docs/out.txt', 'w').write(open(sys.argv[1]).read())\nEOF",
                "python3 tools/a_tool.py docs/data.csv",
                "sed -i 's/x/y/' $UNSET/a_tool.py",
                "D=$(ls -d nothing_matches_*) && sed -i 's/x/y/' $D/a_tool.py"):
        assert s.bash(cmd) == "", cmd


def test_a_phase_log_written_by_the_tool_is_held_until_its_phase_skill_is_loaded(tmp_path):
    """Fails if `tools/write_phase_log.py --phase N --site-dir <case>` passes while phase N's skill has not
    been invoked since the compaction (calibration-log alone does not open it when that skill is in the
    tree), or still holds once it has. A phase whose skill is not in the tree keeps the case-log row,
    so a released copy without it is never held on it."""
    s = Session(tmp_path)
    p3 = "C=use_cases/M_C && python3 tools/write_phase_log.py --phase 3 --payload p.py --site-dir=$C > out.txt 2>&1"
    p5 = "~/a2mc_env/bin/python tools/write_phase_log.py --phase 5 --payload x/payload_phase5.py --site-dir use_cases/M_C"
    said = s.bash(p3)
    assert "LOAD THE SKILL FIRST" in said and "use_cases/M_C/memory/logs/" in said and "`phase3-diagnosis`" in said, said
    said = s.bash(p5)                       # phase5-testing is not in this sandbox: the case-log row governs
    assert "LOAD THE SKILL FIRST" in said and "`calibration-log`" in said, said
    assert s.bash("python3 tools/write_phase_log.py --help") == ""          # names no case: nothing to hold
    s.skill("calibration-log")
    assert s.bash(p5) == ""
    assert "`phase3-diagnosis`" in s.bash(p3)                               # not opened by calibration-log
    s.skill("phase3-diagnosis")
    assert s.bash(p3) == ""
    s.compact()
    assert "LOAD THE SKILL FIRST" in s.bash(p5) and "LOAD THE SKILL FIRST" in s.bash(p3)


def test_a_phase_log_by_its_stem_needs_its_own_phase_skill(tmp_path):
    """Fails if a log whose name is a phase stem opens on calibration-log alone, while a free-form case
    log still opens on it."""
    s = Session(tmp_path)
    s.skill("calibration-log")
    assert s.write("use_cases/M_C/memory/logs/20260101a_Topic.md") == ""
    stem = "use_cases/M_C/memory/logs/20260101b_phase3_diagnosis_r01_c01_iter01_x.md"
    said = s.write(stem)
    assert "LOAD THE SKILL FIRST" in said and "`phase3-diagnosis`" in said and "a Phase 3 log" in said, said
    s.skill("phase3-diagnosis")
    assert s.write(stem) == ""


def test_a_stated_reason_on_the_command_lets_a_misread_command_through(tmp_path):
    s = Session(tmp_path)
    cmd = "echo more >> %s" % LOG
    assert "LOAD THE SKILL FIRST" in s.bash(cmd)
    assert "LOAD THE SKILL FIRST" in s.bash('A2MC_WRITE_GATE_OVERRIDE="no" ' + cmd)      # too short
    assert s.bash('A2MC_WRITE_GATE_OVERRIDE="the target is a scratch copy" ' + cmd) == ""


# ---- D. a shell write of a skill, a case log or a case report is refused outright -----------------
SKILL = ".claude/skills/log/SKILL.md"
CLOG = "use_cases/M_C/memory/logs/20260101a_Topic.md"
REPORT = "use_cases/M_C/reports/r/report.md"
ARGV_PROG = "import sys\nfrom pathlib import Path\np = Path(sys.argv[1])\np.write_text(p.read_text())\n"
SHELL_WRITES = (
    "sed -i 's/a/b/' %s" % SKILL,
    "echo x >> %s" % CLOG,
    "cat > %s <<'EOF'\nbody\nEOF" % REPORT,
    "python3 - <<'EOF'\nfrom pathlib import Path\np = Path('%s')\np.write_text(p.read_text())\nEOF" % SKILL,
    "~/a2mc_env/bin/python - %s <<'PY'\n%sPY" % (SKILL, ARGV_PROG),
    "F=%s && python3 - \"$F\" > out.txt 2>&1 <<'EOF'\n%sEOF" % (CLOG, ARGV_PROG),
    "python3 - <<'EOF'\nfrom pathlib import Path\nfor s in ['log', 'add-skill']:\n"
    "    q = Path(f'.claude/skills/{s}/SKILL.md')\n    q.write_text('x')\nEOF",
    "python3 - <<'EOF'\nfrom pathlib import Path\nfor q in Path('.claude/skills').glob('*/SKILL.md'):\n"
    "    q.write_text(q.read_text())\nEOF",
    "python3 -c \"open('%s', 'w').write('x')\"" % REPORT,
    "cp docs/x.md %s" % SKILL,
    "mv docs/x.md use_cases/M_C/reports/r/",
    "for s in log add-skill; do sed -i 's/a/b/' .claude/skills/$s/SKILL.md; done",
    "perl -pi -e 's/a/b/' %s" % SKILL,
    "git apply docs/change.patch",
)


def test_a_shell_write_of_a_skill_a_case_log_or_a_report_is_refused_whatever_skill_is_loaded(tmp_path):
    """Fails on the gate before rule D: with the governing skill loaded, it let each of these through, and
    did not read the Python, cp, mv, perl, loop or patch forms at all. The Python forms are the shapes of
    the shell edits of skills on 2026-11-28 (a literal path, a path passed in sys.argv, a loop)."""
    s = Session(tmp_path)
    for k in ("refine-skill", "calibration-log", "write-report"):
        s.skill(k)
    (tmp_path / "docs" / "x.md").write_text("x\n")
    (tmp_path / "docs" / "change.patch").write_text("--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n-a\n+b\n" % (SKILL, SKILL))
    for cmd in SHELL_WRITES:
        said = s.bash(cmd)
        assert "WRITE IT WITH THE EDIT TOOL" in said and "A2MC_WRITE_GATE_OVERRIDE" in said, (cmd, said)
    assert s.write(SKILL, tool="Edit") == "" and s.write(CLOG, tool="Edit") == ""   # the Edit tool passes


def test_CONTROL_a_read_a_write_elsewhere_git_and_a_writing_tool_pass(tmp_path):
    """Fails if rule D judges by a path the command mentions rather than where the write lands, or holds
    git's own writes of committed content, or a tool run by path whose job is to write the file."""
    s = Session(tmp_path)
    for k in ("refine-skill", "calibration-log", "write-report", "log"):
        s.skill(k)
    for cmd in ("cat %s" % SKILL, "sed -n 1,5p %s" % SKILL, "grep -c name %s > docs/n.txt 2>&1" % CLOG,
                "cp %s docs/copy.md" % SKILL,
                "sed -n '/^## Changelog/q;p' %s > docs/body.md" % SKILL,
                "python3 - <<'EOF'\nfrom pathlib import Path\n"
                "n = len([q.read_text() for q in Path('.claude/skills').glob('*/SKILL.md')])\n"
                "Path('docs/audit.csv').write_text(str(n))\nEOF",
                "python3 - %s docs/out.md <<'EOF'\nimport sys\nfrom pathlib import Path\n"
                "Path(sys.argv[2]).write_text(Path(sys.argv[1]).read_text())\nEOF" % SKILL,
                "git checkout -- %s" % SKILL, "git restore %s" % SKILL, "git cherry-pick abc1234",
                "git merge origin/main",
                "python3 tools/case_state.py excerpt --case M_C --item D1 --append-to %s" % CLOG,
                "python3 tools/self_eval_score.py %s --write" % CLOG):
        assert s.bash(cmd) == "", cmd


def test_a_python_write_the_parse_cannot_follow_is_held_when_the_program_names_a_skill(tmp_path):
    """Fails if a write to sys.argv[1] with no argument given passes while the program names a skill, or if
    the same program is still held once its argument resolves the target."""
    s = Session(tmp_path)
    s.skill("refine-skill")
    prog = "import sys\nfrom pathlib import Path\nt = Path('%s').read_text()\nPath(sys.argv[1]).write_text(t)\n" % SKILL
    assert "WRITE IT WITH THE EDIT TOOL" in s.bash("python3 - <<'EOF'\n%sEOF" % prog)
    assert s.bash("python3 - docs/out.md <<'EOF'\n%sEOF" % prog) == ""


def test_a_stated_reason_lets_a_shell_write_of_a_skill_through(tmp_path):
    s = Session(tmp_path)
    cmd = "cp docs/x.md %s" % SKILL
    assert "WRITE IT WITH THE EDIT TOOL" in s.bash(cmd)
    assert s.bash('A2MC_WRITE_GATE_OVERRIDE="restoring a skill from a backup copy" ' + cmd) == ""


def test_a_python_program_creating_a_new_script_needs_add_tool(tmp_path):
    """Fails on the gate before rule D, whose Python reading saw only existing scripts, so a program that
    created a new tool passed without `add-tool`."""
    s = Session(tmp_path, skills=SKILLS + ("add-tool",))
    cmd = "python3 - <<'EOF'\nfrom pathlib import Path\nPath('tools/made_by_python.py').write_text('print(1)')\nEOF"
    said = s.bash(cmd)
    assert "LOAD THE SKILL FIRST" in said and "`add-tool`" in said, said
    s.skill("add-tool")
    assert s.bash(cmd) == ""


# ---- an ad hoc program the command runs from a file is read like an inline one -------------------
# Both sync legs were once edited unread through generated programs in tmp/ (reflection 20261218c), which
# the gate did not read. These fail against the gate before that change: every command below passed it.
GEN = ("from pathlib import Path\nR = Path(__file__).resolve().parents[1]\n"
       "for rel in ('tools/a_tool.py',):\n    p = R / rel\n    p.write_text(p.read_text().replace('line 3', 'x'))\n")


def test_an_ad_hoc_python_program_that_writes_a_named_script_is_refused_until_it_is_read(tmp_path):
    s = Session(tmp_path)
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tmp" / "gen.py").write_text(GEN)
    for cmd in ("python3 tmp/gen.py", "~/a2mc_env/bin/python tmp/gen.py > tmp/out.txt 2>&1",
                "timeout 60 python3 -u tmp/gen.py", "./tmp/gen.py"):
        said = s.bash(cmd)
        assert "READ IT FIRST" in said and "tools/a_tool.py" in said, (cmd, said)
    s.call("Read", {"file_path": str(s.tool)})
    assert s.bash("python3 tmp/gen.py") == ""


def test_an_ad_hoc_shell_script_that_edits_a_script_is_refused(tmp_path):
    s = Session(tmp_path)
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tmp" / "edit.sh").write_text("#!/bin/bash\nsed -i 's/line 3/x/' tools/a_tool.py\n")
    for cmd in ("bash tmp/edit.sh", "sh tmp/edit.sh > tmp/o.txt 2>&1", "source tmp/edit.sh"):
        said = s.bash(cmd)
        assert "READ IT FIRST" in said and "tools/a_tool.py" in said, (cmd, said)


def test_an_ad_hoc_program_writing_a_skill_is_refused_outright(tmp_path):
    s = Session(tmp_path)
    s.skill("refine-skill")
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tmp" / "skill_gen.py").write_text(
        "from pathlib import Path\nPath('.claude/skills/log/SKILL.md').write_text('x')\n")
    said = s.bash("python3 tmp/skill_gen.py")
    assert "WRITE IT WITH THE EDIT TOOL" in said and "the ad hoc program tmp/skill_gen.py" in said, said


def test_CONTROL_a_tracked_tool_and_a_harmless_ad_hoc_program_pass(tmp_path):
    """Fails if running a committed tool is held (in a tree git cannot read, a program outside tmp/ counts
    as committed), or an ad hoc program that writes only data, or names a script and writes nothing."""
    s = Session(tmp_path)
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tools" / "gen_committed.py").write_text(GEN)
    (tmp_path / "tmp" / "data_gen.py").write_text("open('docs/out.txt', 'w').write('x')\n")
    (tmp_path / "tmp" / "reader.py").write_text("print(open('tools/a_tool.py').read())\n")
    for cmd in ("python3 tools/gen_committed.py", "python3 tmp/data_gen.py", "python3 tmp/reader.py",
                "python3 -m py_compile tmp/gen.py"):
        assert s.bash(cmd) == "", cmd


def test_in_a_git_tree_an_untracked_program_is_ad_hoc_and_a_committed_one_is_not(tmp_path):
    """Fails if `tracked` reads the disk instead of git: the same program outside tmp/ is held while it is
    untracked and passes once committed."""
    s = Session(tmp_path)
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(tmp_path)}
    git = lambda *a: subprocess.run(["git", "-C", str(tmp_path)] + list(a), stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, env=env, check=True)
    git("init", "-q")
    (tmp_path / "tools" / "gen_new.py").write_text(GEN)
    assert "READ IT FIRST" in s.bash("python3 tools/gen_new.py")
    git("add", "tools/gen_new.py", "tools/a_tool.py")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "x")
    assert s.bash("python3 tools/gen_new.py") == ""


# ---- the routing table in AGENTS.md is the hook's map ---------------------------------------------
def test_the_agents_md_routing_table_agrees_with_the_hooks_map():
    """Fails if a governed path has no row in AGENTS.md rule 13, or the rule names a skill the hook
    does not treat as governing anything."""
    import importlib.util
    import re
    spec = importlib.util.spec_from_file_location("_gate", str(HOOK))
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    text = (REPO / "AGENTS.md").read_text()
    start = text.index("13. **Load the governing skill before you write into its path.**")
    rule = text[start:text.index("\n## ", start)]
    named = {t for t in re.findall(r"`([a-z0-9-]+)`", rule)
             if (REPO / ".claude" / "skills" / t / "SKILL.md").is_file()}
    governing = set()
    for row in gate.GOVERNED:
        skills, what = row[1], row[2]
        governing.update(skills)
        assert named & set(skills), "AGENTS.md rule 13 has no row for %s" % what
    assert named <= governing, "rule 13 names %s, which govern no path in the hook" % sorted(named - governing)


# ---- it degrades open, never shut -----------------------------------------------------------------
def test_with_no_transcript_nothing_is_held(tmp_path):
    s = Session(tmp_path)
    assert s.write("tools/a_tool.py", tool="Edit", transcript=False) == ""
    assert s.write("memory/dev_logs_x/20260101a_Topic.md", transcript=False) == ""


def test_the_gate_can_be_switched_off_for_a_session(tmp_path):
    s = Session(tmp_path)
    assert s.write("tools/a_tool.py", tool="Edit", env={"A2MC_WRITE_GATE": "off"}) == ""


def test_a_path_outside_the_repository_and_another_tool_pass(tmp_path):
    s = Session(tmp_path / "repo")
    assert s.write("../elsewhere.py", tool="Edit") == ""
    assert s.write("tools/a_tool.py", tool="Read") == ""


def test_a_broken_payload_never_blocks_a_write():
    r = subprocess.run(["python3", str(HOOK)], input="not json", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout.strip() == ""
