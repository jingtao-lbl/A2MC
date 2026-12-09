""".claude/hooks/require-run-skill-before-submit.py: the run skill, the template run files and an archived copy come before a submission.

visibility: public

Each test builds a throwaway case tree and transcript and runs the hook under the system python3, as
the harness does. The denials come first: if a submission with nothing done passes, every pass below
is vacuous.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / ".claude" / "hooks" / "require-run-skill-before-submit.py"
CASE, STEM = "EcoSIM_Test", "20261016z_phase5_testing_r01_c01_t"


def tree(tmp):
    c = tmp / "use_cases" / CASE
    (c / "case_template").mkdir(parents=True)
    (c / "case_template" / "README.md").write_text("index")
    (c / "memory" / "phase_results" / STEM / "submit_scripts").mkdir(parents=True)
    run = tmp / "run" / "case1"
    run.mkdir(parents=True)
    (run / "submit.sh").write_text("#!/bin/bash\nsrun x\n")
    (run / "runfile.nml").write_text("&ecosim\n/\n")
    return c, run


def setup_run(case, out, uid="u1", case_in_command=True):
    """A Bash call that ran tools/check_setup_ready.py, and its result, as two transcript records."""
    cmd = ("source use_cases/%s/config/c.sh && " % case if case_in_command else "") + "python tools/check_setup_ready.py"
    return [{"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": uid, "name": "Bash", "input": {"command": cmd}}]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": uid, "content": out}]}}]


READY_OUT = "A2MC setup readiness \u2014 site '%s' (ecosim)\n\n\u2713 setup is ready for Phase 0 (all applicable checks pass)."
# A failed run's result carries the tool's name, as an echoed exit code often does, so that its line
# reaches the hook's parser and the "is ready" test itself, not only the cheap pre-filter, decides.
FAILED_OUT = ("A2MC setup readiness \u2014 site '%s' (ecosim)\n\n\u2717 1 check(s) FAILED \u2014 not ready for "
              "Phase 0.\ncheck_setup_ready exit 1")


def transcript(tmp, events):
    lines = []
    for ev in events:
        if ev == "setup":
            lines += setup_run(CASE, READY_OUT % CASE)
        elif ev == "setup_failed":
            lines += setup_run(CASE, FAILED_OUT % CASE)
        elif ev == "setup_other_case":
            lines += setup_run("EcoSIM_Other", READY_OUT % "EcoSIM_Other")
        elif ev == "setup_named_in_report_only":
            lines += setup_run(CASE, READY_OUT % CASE, case_in_command=False)
        if ev == "compact":
            lines.append({"type": "system", "subtype": "compact_boundary"})
        elif ev == "skill":
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "s1", "name": "Skill", "input": {"skill": "ecosim-run-workflow"}}]}})
        elif ev == "readme":
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "r1", "name": "Read",
                 "input": {"file_path": str(tmp / "use_cases" / CASE / "case_template" / "README.md")}}]}})
    p = tmp / "t.jsonl"
    p.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    return str(p)


def run_hook(tmp, cmd, tpath=None):
    payload = {"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": "now"}
    if tpath:
        payload["transcript_path"] = tpath
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                       env=dict(os.environ, CLAUDE_PROJECT_DIR=str(tmp)))
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ""


def submit_cmd(run):
    return ("python tools/submit_run.py --case-dir use_cases/%s --round 1 --cycle 1 --case c1 --stem %s "
            "--purpose p --differences d --binary b --run-dir %s -- %s/submit.sh" % (CASE, STEM, run, run))


def archive(c, run):
    for f in ("submit.sh", "runfile.nml"):
        shutil.copy(run / f, c / "memory" / "phase_results" / STEM / "submit_scripts" / ("c1." + f))


def test_nothing_done_is_denied_on_all_three(tmp_path):
    c, run = tree(tmp_path)
    why = run_hook(tmp_path, submit_cmd(run), transcript(tmp_path, []))
    assert "ecosim-run-workflow" in why and "case_template/README.md" in why and "archive" in why


def test_skill_and_readme_before_the_compaction_do_not_count(tmp_path):
    c, run = tree(tmp_path)
    archive(c, run)
    why = run_hook(tmp_path, submit_cmd(run), transcript(tmp_path, ["skill", "readme", "compact"]))
    assert "1." in why and "2." in why and "3." not in why


def test_a_changed_archive_copy_is_denied(tmp_path):
    c, run = tree(tmp_path)
    archive(c, run)
    (c / "memory" / "phase_results" / STEM / "submit_scripts" / "c1.runfile.nml").write_text("&ecosim\n x=1\n/\n")
    why = run_hook(tmp_path, submit_cmd(run), transcript(tmp_path, ["compact", "skill", "readme"]))
    assert "runfile.nml" in why and "1." not in why


def test_everything_done_passes(tmp_path):
    c, run = tree(tmp_path)
    archive(c, run)
    assert run_hook(tmp_path, submit_cmd(run), transcript(tmp_path, ["compact", "skill", "readme"])) == ""


def test_variable_paths_in_the_command_are_resolved(tmp_path):
    c, run = tree(tmp_path)
    archive(c, run)
    cmd = "R=%s && " % run + submit_cmd("$R").replace("--run-dir $R", "--run-dir $R")
    assert run_hook(tmp_path, cmd, transcript(tmp_path, ["compact", "skill", "readme"])) == ""


def test_override_and_unrelated_commands_pass(tmp_path):
    c, run = tree(tmp_path)
    assert run_hook(tmp_path, 'A2MC_RUN_GATE_OVERRIDE="no run skill for this model yet" ' + submit_cmd(run),
                    transcript(tmp_path, [])) == ""
    assert run_hook(tmp_path, "git grep submit_run", transcript(tmp_path, [])) == ""


def test_no_transcript_still_checks_the_archive(tmp_path):
    c, run = tree(tmp_path)
    why = run_hook(tmp_path, submit_cmd(run))
    assert "archive" in why and "ecosim-run-workflow" not in why


def test_full_ensemble_launcher_must_be_in_run_tracking(tmp_path):
    c, run = tree(tmp_path)
    p0 = c / "memory" / "phase_results" / "20261016a_phase0_design_r02_x"
    (p0 / "run_tracking" / "submit_scripts").mkdir(parents=True)
    launcher = c / "case_template" / "submit_ensemble_array.sh"
    launcher.write_text("#!/bin/bash\n#SBATCH --array=0-9\n")
    cmd = 'A2MC_UNTRACKED_JOB="full Phase-0 ensemble; its record is run_tracking" sbatch use_cases/%s/case_template/submit_ensemble_array.sh' % CASE
    events = ["compact", "skill", "readme", "setup"]
    assert "run_tracking/submit_scripts" in run_hook(tmp_path, cmd, transcript(tmp_path, events))
    shutil.copy(launcher, p0 / "run_tracking" / "submit_scripts" / "submit_ensemble_array.sh")
    assert run_hook(tmp_path, cmd, transcript(tmp_path, events)) == ""


# ------------------------------------------------ a model's run skill is found BY NAME (docs/47)
def new_model(tmp, with_skill):
    """A registered adapter the hook's fallback table has never heard of, with a case of its own."""
    m = tmp / "models" / "newmod"
    m.mkdir(parents=True)
    (m / "__init__.py").write_text("register_model(object())\n")
    (m / "spec.py").write_text('display_name="Newmod"\n')
    if with_skill:
        s = tmp / ".claude" / "skills" / "newmod-run-workflow"
        s.mkdir(parents=True)
        (s / "SKILL.md").write_text("---\nname: newmod-run-workflow\n---\n")
    c = tmp / "use_cases" / "Newmod_Site"
    (c / "case_template").mkdir(parents=True)
    (c / "case_template" / "README.md").write_text("index")
    (c / "case_template" / "launch.sh").write_text("#!/bin/bash\n")
    p0 = c / "memory" / "phase_results" / "20261020a_phase0_design_r01_x" / "run_tracking" / "submit_scripts"
    p0.mkdir(parents=True)
    shutil.copy(c / "case_template" / "launch.sh", p0 / "launch.sh")
    return c


def newmod_transcript(tmp, skill):
    lines = [{"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "r1", "name": "Read",
         "input": {"file_path": str(tmp / "use_cases" / "Newmod_Site" / "case_template" / "README.md")}}]}}]
    if skill:
        lines.append({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "s1", "name": "Skill", "input": {"skill": skill}}]}})
    lines += setup_run("Newmod_Site", READY_OUT % "Newmod_Site")
    p = tmp / "t.jsonl"
    p.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    return str(p)


ENSEMBLE = 'A2MC_UNTRACKED_JOB="full Phase-0 ensemble" sbatch use_cases/Newmod_Site/case_template/launch.sh'


def test_a_new_models_run_skill_is_required_by_name(tmp_path):
    """The old four-entry table never gated a fifth model; the name is derived from the model key."""
    new_model(tmp_path, with_skill=True)
    why = run_hook(tmp_path, ENSEMBLE, newmod_transcript(tmp_path, None))
    assert "newmod-run-workflow" in why, why
    assert run_hook(tmp_path, ENSEMBLE, newmod_transcript(tmp_path, "newmod-run-workflow")) == ""


def test_a_full_ensemble_waits_for_the_run_skill(tmp_path):
    """A registered adapter with no run skill yet: its full ensemble is refused, naming step 15."""
    new_model(tmp_path, with_skill=False)
    why = run_hook(tmp_path, ENSEMBLE, newmod_transcript(tmp_path, None))
    assert "no run skill yet" in why and "step 15" in why, why


def test_a_test_run_of_a_model_with_no_run_skill_is_not_held_for_it(tmp_path):
    """The first case's test run is how the run skill gets written, so it cannot require one."""
    c = new_model(tmp_path, with_skill=False)
    run = tmp_path / "run" / "n1"
    run.mkdir(parents=True)
    (run / "submit.sh").write_text("#!/bin/bash\nsrun x\n")
    stem = c / "memory" / "phase_results" / STEM / "submit_scripts"
    stem.mkdir(parents=True)
    shutil.copy(run / "submit.sh", stem / "n1.submit.sh")
    cmd = ("python tools/submit_run.py --case-dir use_cases/Newmod_Site --round 1 --cycle 0 --case n1 --stem %s "
           "--purpose p --differences d --binary b --run-dir %s -- %s/submit.sh" % (STEM, run, run))
    assert run_hook(tmp_path, cmd, newmod_transcript(tmp_path, None)) == ""


# ------------------------------------------------ requirement 4: a full ensemble passed the setup gate
def ensemble_tree(tmp):
    c, run = tree(tmp)
    p0 = c / "memory" / "phase_results" / "20261016a_phase0_design_r02_x" / "run_tracking" / "submit_scripts"
    p0.mkdir(parents=True)
    launcher = c / "case_template" / "submit_ensemble_array.sh"
    launcher.write_text("#!/bin/bash\n#SBATCH --array=0-9\n")
    shutil.copy(launcher, p0 / "submit_ensemble_array.sh")
    return 'A2MC_UNTRACKED_JOB="full Phase-0 ensemble" sbatch use_cases/%s/case_template/submit_ensemble_array.sh' % CASE


def test_a_full_ensemble_needs_a_passing_setup_gate(tmp_path):
    cmd = ensemble_tree(tmp_path)
    why = run_hook(tmp_path, cmd, transcript(tmp_path, ["compact", "skill", "readme"]))
    assert "4. pass the setup gate first" in why and "1." not in why and "3." not in why, why
    assert run_hook(tmp_path, cmd, transcript(tmp_path, ["compact", "skill", "readme", "setup"])) == ""


def test_a_failed_setup_run_or_one_before_the_compaction_does_not_count(tmp_path):
    cmd = ensemble_tree(tmp_path)
    assert "4." in run_hook(tmp_path, cmd, transcript(tmp_path, ["compact", "skill", "readme", "setup_failed"]))
    assert "4." in run_hook(tmp_path, cmd, transcript(tmp_path, ["setup", "compact", "skill", "readme"]))


def test_a_setup_run_for_another_case_does_not_count(tmp_path):
    cmd = ensemble_tree(tmp_path)
    assert "4." in run_hook(tmp_path, cmd, transcript(tmp_path, ["compact", "skill", "readme", "setup_other_case"]))
    # the report's own header naming the case is enough when the command did not name its folder
    assert run_hook(tmp_path, cmd, transcript(tmp_path, ["compact", "skill", "readme",
                                                         "setup_named_in_report_only"])) == ""


def test_a_test_run_does_not_need_the_setup_gate(tmp_path):
    c, run = tree(tmp_path)
    archive(c, run)
    assert run_hook(tmp_path, submit_cmd(run), transcript(tmp_path, ["compact", "skill", "readme"])) == ""


def test_the_override_still_passes_a_full_ensemble_without_the_setup_gate(tmp_path):
    cmd = ensemble_tree(tmp_path)
    cmd = 'A2MC_RUN_GATE_OVERRIDE="setup checked by hand on the login node" ' + cmd
    assert run_hook(tmp_path, cmd, transcript(tmp_path, ["compact"])) == ""
