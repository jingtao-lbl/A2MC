# visibility: public
"""tools/check_no_devnull.py: an added script line that sends output to the null device is refused, and
a line already there, a line outside a script, and a line that names the device with a stated reason
are not. Each test would fail if the checker judged whole files, ignored a spelling, or accepted a
marker with no reason.
"""
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import check_no_devnull as C  # noqa: E402

DEV = "/dev/" + "null"


def diff(path, added, removed=(), start=10):
    body = ["-" + r for r in removed] + ["+" + a for a in added]
    return "\n".join(["diff --git a/%s b/%s" % (path, path), "index 111..222 100644", "--- a/%s" % path,
                      "+++ b/%s" % path, "@@ -%d,%d +%d,%d @@" % (start, len(removed), start, len(added))] + body) + "\n"


def test_an_added_redirect_in_a_shell_script_is_refused_with_its_line_number():
    found = C.violations(diff("tools/x.sh", ["echo ok", "squeue > %s 2>&1" % DEV], start=40))
    assert found == [("tools/x.sh", 41, "squeue > %s 2>&1" % DEV)]


def test_each_python_spelling_is_refused():
    lines = ["subprocess.run(c, stderr=subprocess.DEVNULL)", "run(c, stdout=DEVNULL)", "open(os.devnull, 'w')"]
    assert len(C.violations(diff("tools/x.py", lines))) == 3


def test_a_removed_line_and_an_untouched_file_are_not_judged():
    """The rule is for new code: a line this commit deletes, or does not touch, is not a finding."""
    assert C.violations(diff("tools/x.sh", ["echo ok"], removed=["ls > %s" % DEV])) == []


def test_a_file_that_is_not_a_script_may_quote_the_device():
    assert C.violations(diff("memory/dev_logs/20260101a_X.md", ["never use %s" % DEV])) == []
    assert C.violations(diff("docs/notes.yaml", ["path: %s" % DEV])) == []
    assert len(C.violations(diff(".githooks/pre-commit", ["git status > %s" % DEV]))) == 1


def test_a_real_case_is_not_checked_and_a_case_template_is():
    """A real case can hold scripts generated for a model's own tooling; a template is the framework's own."""
    line = ["./case.submit > %s 2>&1" % DEV]
    assert C.violations(diff("use_cases/M_Case/memory/phase_results/20260101a_x/run_case.sh", line)) == []
    assert C.violations(diff("use_cases/M_Case/scripts/wait_runs.sh", line)) == []
    for tpl in ("use_cases/M_template/scripts/wait_runs.sh", "use_cases/M_template/case_template/run.sh",
                "use_cases/M_template/config/m_template_config.sh", "use_cases/TEMPLATE/config/x_config.sh"):
        assert len(C.violations(diff(tpl, line))) == 1, tpl
    assert C.violations(diff("use_cases/M_template_notes/scripts/x.sh", line)) == []


def test_a_dev_logs_attachment_is_a_record_and_the_memory_package_is_code():
    line = ["subprocess.run(c, stderr=subprocess.DEVNULL)"]
    assert C.violations(diff("memory/dev_logs/20260101a_Audit_X/draft_tool.py", line)) == []
    assert C.violations(diff("memory/dev_logs_branch/reflection/20260101zb_Y/sub/helper.py", line)) == []
    assert len(C.violations(diff("memory/manager.py", line))) == 1
    assert len(C.violations(diff("memory/dev_logs/helper.py", line))) == 1


def test_the_templates_folder_and_a_models_job_script_template_are_checked():
    line = ["srun ./model > %s" % DEV]
    assert len(C.violations(diff("templates/project_harness/scripts/setup.sh", line))) == 1
    assert len(C.violations(diff("models/somemodel/runtemplates/job.sh.tmpl", line))) == 1
    assert C.violations(diff("docs/kb/job.sh.tmpl", line)) == []
    assert C.violations(diff("models/somemodel/README.md", line)) == []
    for own in ("tools/x.sh", "phases/phase0_design/x.py", ".claude/hooks/x.py", "orchestrator.py", "a2mc_config.sh"):
        assert len(C.violations(diff(own, line))) == 1, own


def test_a_marker_needs_a_reason():
    ok = 'PATTERN = "%s"  # devnull-ok: the pattern this checker looks for' % DEV
    bare = 'PATTERN = "%s"  # devnull-ok:' % DEV
    short = 'PATTERN = "%s"  # devnull-ok: fine' % DEV
    assert C.violations(diff("tools/x.py", [ok])) == []
    assert len(C.violations(diff("tools/x.py", [bare, short]))) == 2


def test_a_deleted_files_diff_is_skipped_and_a_word_containing_the_constant_is_not_matched():
    gone = "\n".join(["diff --git a/tools/x.sh b/tools/x.sh", "--- a/tools/x.sh", "+++ %s" % DEV, "@@ -1,1 +0,0 @@",
                      "-ls > %s" % DEV]) + "\n"
    assert C.violations(gone) == []
    assert C.violations(diff("tools/x.py", ["MY_DEVNULL_COUNT = 3  # a name that merely contains the word"])) == []


def test_the_checker_and_its_test_are_not_judged_and_another_checker_is():
    line = ["PATTERN = \"%s\"" % DEV]
    assert C.violations(diff("tools/check_no_devnull.py", line)) == []
    assert C.violations(diff("tests/test_check_no_devnull.py", line)) == []
    assert len(C.violations(diff("tools/check_something_else.py", line))) == 1


def test_the_staged_mode_reads_only_what_the_commit_adds(tmp_path):
    """End to end in a throwaway repository: an old line stays quiet, a new one is refused."""
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.org", GIT_CONFIG_NOSYSTEM="1", HOME=str(tmp_path))

    def git(*args):
        subprocess.run(["git"] + list(args), cwd=str(tmp_path), env=env, check=True, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)

    git("init", "-q")
    script = tmp_path / "run.sh"
    script.write_text("#!/bin/bash\nls > %s\n" % DEV)
    git("add", "run.sh")
    git("commit", "-q", "-m", "old code", "--no-verify")
    script.write_text("#!/bin/bash\nls > %s\necho added\n" % DEV)
    git("add", "run.sh")
    assert C.violations(C.staged_diff(str(tmp_path))) == []
    script.write_text("#!/bin/bash\nls > %s\necho added\ndu -s . 2> %s\n" % (DEV, DEV))
    git("add", "run.sh")
    found = C.violations(C.staged_diff(str(tmp_path)))
    assert [(p, n) for p, n, _t in found] == [("run.sh", 4)]


def test_the_command_line_exits_1_on_a_finding_and_0_without(tmp_path):
    bad, good = tmp_path / "bad.diff", tmp_path / "good.diff"
    bad.write_text(diff("tools/x.sh", ["ls > %s" % DEV]))
    good.write_text(diff("tools/x.sh", ["ls > tmp/ls.txt"]))
    assert C.main(["--diff", str(bad)]) == 1
    assert C.main(["--diff", str(good)]) == 0
    assert C.main(["--diff", str(tmp_path / "missing.diff")]) == 2
