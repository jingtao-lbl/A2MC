""".claude/hooks/require-setup-report-before-ensemble-design.py: no ensemble design for a case without its model setup report.

visibility: public

Each test builds a throwaway case tree and runs the hook under the system python3 with a bare PATH, as
the harness does. The denials come first: if a design command on a case with no report passes, every
pass below is vacuous.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / ".claude" / "hooks" / "require-setup-report-before-ensemble-design.py"
TEMPLATE = ROOT / "templates" / "reports" / "model_setup_report_template.md"
CASE = "EcoSIM_Test"


def tree(tmp, with_report=False, text=None):
    c = tmp / "use_cases" / CASE
    (c / "reports").mkdir(parents=True)
    if with_report:
        d = c / "reports" / "20261201a_Model_Setup_Of_The_Test"
        d.mkdir()
        (d / "setup_report.md").write_text(text if text is not None else TEMPLATE.read_text())
        (d / "setup_fingerprint.json").write_text("{}")
    return c


def stub(tmp, code):
    """An interpreter standing for `tools/setup_fingerprint.py --check`: exit 0 unchanged, 1 changed."""
    p = tmp / ("stub%d.sh" % code)
    p.write_text("#!/bin/bash\necho '%s'\nexit %d\n" % ("the setup changed: A2MC_ECOSYS_BASE_DIR" if code else
                                                         "setup unchanged", code))
    p.chmod(0o755)
    return str(p)


def run_hook(tmp, cmd, changed=False):
    payload = {"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": "now"}
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(tmp),
                            "A2MC_PYTHON": stub(tmp, 1 if changed else 0)})
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if r.stdout.strip() else ""


SAMPLE = "source use_cases/%s/config/c.sh && python scripts/create_adapter_parameter_sample.py --method morris" % CASE
MATERIALIZE = "source use_cases/%s/config/c.sh && python scripts/materialize_adapter_ensemble.py --dry-run" % CASE
FATES = "source use_cases/%s/config/c.sh && python phases/phase0_design/create_parameter_sample.py --method morris" % CASE
STAGE = "python3 tools/case_state.py stage --case use_cases/%s calibration" % CASE


def test_each_design_command_is_denied_without_a_report(tmp_path):
    tree(tmp_path)
    for cmd in (SAMPLE, MATERIALIZE, FATES, STAGE):
        why = run_hook(tmp_path, cmd)
        assert "Ensemble design held for %s" % CASE in why and "model_setup_report_template.md" in why, cmd


def test_a_report_missing_a_section_is_denied(tmp_path):
    tree(tmp_path, True, TEMPLATE.read_text().replace("## 6. Forcing", "## 6. Weather"))
    assert "6. Forcing" in run_hook(tmp_path, SAMPLE)


def test_a_complete_report_passes(tmp_path):
    tree(tmp_path, True)
    for cmd in (SAMPLE, MATERIALIZE, FATES, STAGE):
        assert run_hook(tmp_path, cmd) == "", cmd


def test_a_changed_setup_is_denied(tmp_path):
    tree(tmp_path, True)
    why = run_hook(tmp_path, SAMPLE, changed=True)
    assert "the setup changed" in why and "round-housekeeping" in why


def test_a_new_round_without_its_row_is_denied(tmp_path):
    c = tree(tmp_path, True)
    (c / "memory").mkdir()
    (c / "memory" / "workflow_state_offline_r02.json").write_text("{}")
    assert "no row for round 2" in run_hook(tmp_path, SAMPLE)


def test_override_other_stages_and_unrelated_commands_pass(tmp_path):
    tree(tmp_path)
    assert run_hook(tmp_path, 'A2MC_SETUP_REPORT_OVERRIDE="a recorded exception here" ' + SAMPLE) == ""
    assert run_hook(tmp_path, 'A2MC_SETUP_REPORT_OVERRIDE="short" ' + SAMPLE) != ""
    assert run_hook(tmp_path, "python3 tools/case_state.py stage --case use_cases/%s setup" % CASE) == ""
    assert run_hook(tmp_path, "git grep create_adapter_parameter_sample") == ""
    assert run_hook(tmp_path, "python scripts/create_adapter_parameter_sample.py --help") == ""
    # naming a design script is not running it
    assert run_hook(tmp_path, "echo scripts/create_adapter_parameter_sample.py use_cases/%s/" % CASE) == ""
    assert run_hook(tmp_path, "git grep -n materialize_adapter_ensemble.py -- use_cases/%s" % CASE) == ""
    # a run through a versioned or absolute interpreter, with options, still counts
    assert run_hook(tmp_path, "~/a2mc_env/bin/python3.11 -u scripts/materialize_adapter_ensemble.py use_cases/%s" % CASE) != ""


def test_a_command_naming_no_case_passes(tmp_path):
    tree(tmp_path)
    assert run_hook(tmp_path, "python scripts/create_adapter_parameter_sample.py --method morris") == ""


def test_a_broken_payload_exits_quietly():
    r = subprocess.run(["python3", str(HOOK)], input="{broken", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=60, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout == ""
