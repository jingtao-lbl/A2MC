"""Tests for .claude/hooks/require-preflight-before-new-stem.py, which refuses the first write into a new phase or report folder until the step preflight has run for it.

visibility: public

The REAL hook is run as a subprocess under the system `python3` with a bare PATH, as the harness
runs it, against this repository's git index. Controls that must FAIL the write: a new phase folder
and a new report folder with no preflight in the transcript, a preflight that names another folder,
and a preflight run before the newest compaction. Controls that must pass: a preflight run for the
folder, a folder git already holds, a path outside both folder kinds, another tool, no transcript,
and a broken payload, which must exit 0 and print nothing.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_require_preflight_before_new_stem_hook.py --basetemp=tmp/pytest_require_preflight

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".claude" / "hooks" / "require-preflight-before-new-stem.py"
NEW_STEM = "29991231a_phase3_diagnosis_r01_c00_iter01_a_stem_git_does_not_hold"
NEW_PHASE = f"use_cases/DVM-DOS-TEM_Kougarok/memory/phase_results/{NEW_STEM}/payload_phase3.py"
NEW_REPORT = "use_cases/DVM-DOS-TEM_Kougarok/reports/29991231b_A_Report_Git_Does_Not_Hold/report.md"


def _tracked_stem() -> str:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "use_cases/DVM-DOS-TEM_Kougarok/memory/phase_results"],
                         capture_output=True, text=True).stdout.splitlines()
    return out[0]


def _transcript(tmp_path, records) -> str:
    p = tmp_path / "transcript.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in records))
    return str(p)


def _bash(cmd, id_="a"):
    return {"message": {"role": "assistant", "content": [{"type": "tool_use", "id": id_, "name": "Bash",
                                                          "input": {"command": cmd}}]}}


def _decision(path, transcript):
    payload = {"tool_name": "Write", "session_id": "t", "tool_use_id": "w",
               "tool_input": {"file_path": str(REPO / path), "content": "x"}, "transcript_path": transcript}
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                       timeout=30, env={"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(REPO)})
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return None
    return json.loads(r.stdout)["hookSpecificOutput"]


def test_refuses_a_new_phase_folder_with_no_preflight(tmp_path):
    h = _decision(NEW_PHASE, _transcript(tmp_path, [_bash("ls")]))
    assert h and h["permissionDecision"] == "deny"
    assert f"--stem {NEW_STEM}" in h["permissionDecisionReason"] and "--kind log" in h["permissionDecisionReason"]


def test_refuses_a_new_report_folder_with_no_preflight(tmp_path):
    h = _decision(NEW_REPORT, _transcript(tmp_path, [_bash("ls")]))
    assert h and h["permissionDecision"] == "deny" and "--kind report" in h["permissionDecisionReason"]


def test_refuses_when_the_preflight_named_another_folder(tmp_path):
    t = _transcript(tmp_path, [_bash("python tools/step_preflight.py --kind log --stem 20261128z_other_stem")])
    assert _decision(NEW_PHASE, t)["permissionDecision"] == "deny"


def test_refuses_a_preflight_run_before_the_newest_compaction(tmp_path):
    t = _transcript(tmp_path, [_bash(f"python tools/step_preflight.py --kind log --stem {NEW_STEM}"),
                               {"type": "system", "subtype": "compact_boundary"}])
    assert _decision(NEW_PHASE, t)["permissionDecision"] == "deny"


def test_allows_once_the_preflight_ran_for_the_folder(tmp_path):
    t = _transcript(tmp_path, [{"type": "system", "subtype": "compact_boundary"},
                               _bash(f"~/a2mc_env/bin/python tools/step_preflight.py --kind log --stem {NEW_STEM}")])
    assert _decision(NEW_PHASE, t) is None


def test_allows_a_folder_git_already_holds(tmp_path):
    assert _decision(_tracked_stem(), _transcript(tmp_path, [_bash("ls")])) is None


def test_allows_a_path_outside_both_folder_kinds(tmp_path):
    assert _decision("tools/new_tool.py", _transcript(tmp_path, [_bash("ls")])) is None


def test_allows_with_no_transcript():
    assert _decision(NEW_PHASE, "/nonexistent/transcript.jsonl") is None


def test_another_tool_is_never_refused():
    payload = {"tool_name": "Bash", "tool_input": {"command": f"cat > {NEW_PHASE}"}}
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                       timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and not r.stdout.strip()


def test_a_broken_payload_exits_zero_and_prints_nothing():
    r = subprocess.run(["python3", str(HOOK)], input="not json", capture_output=True, text=True,
                       timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout == ""
