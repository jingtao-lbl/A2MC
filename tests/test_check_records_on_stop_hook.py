"""The Stop hook answers only for THIS session's work, and keeps a session driving the loop to a gate.

visibility: public

Runs the REAL `.claude/hooks/check-records-on-stop.py` as a subprocess under the system `python3`
with `PATH=/usr/bin:/bin`, as the harness does, against a scratch repository root (the hook's
`CLAUDE_PROJECT_DIR`) whose `tools/` and `models/` link to this repository's. Each case is written
into a synthetic session transcript. Covers `session_writes` (which cases and phase-results folders
this session wrote to) and check 7, the drive guard, with the controls that must NOT block.

Author: Jing Tao with Claude on Perlmutter.
"""
import importlib.util
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "check-records-on-stop.py"
CASE = "Mod_Site"
STEM = "20261120a_phase4_hypothesis_r01_c01_x"


def root(tmp_path, phase="hypothesis", records=None, **state):
    r = tmp_path / "repo"
    mem = r / "use_cases" / CASE / "memory"
    (mem / "logs").mkdir(parents=True)
    (mem / "phase_results" / STEM).mkdir(parents=True)
    for name in ("tools", "models"):
        (r / name).symlink_to(REPO / name)
    d = {"schema": "a2mc.offline_workflow_state.v1", "calibration_round": 1, "current_phase": phase,
         "experiment_count": 1, "max_experiments": 10, "skip_testing_count": 0, "converged": False,
         "open_threads": [{"id": "t", "next_action": "PI: read the plan"}], "decisions": []}
    d.update(state)
    (mem / "workflow_state_offline_r01.json").write_text(json.dumps(d))
    if records is not None:
        (mem / "run_records_r01.json").write_text(json.dumps({"round": 1, "records": records}))
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    return r


def human(text="go on"):
    return {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": text}}


def tool(name, **inp):
    return {"type": "assistant", "message": {"role": "assistant",
                                             "content": [{"type": "tool_use", "name": name, "input": inp}]}}


def transcript(tmp_path, records):
    start = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    lines = [dict(records[0], timestamp=start)] + records[1:]
    p = tmp_path / "session.jsonl"
    p.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return p


def run(r, payload):
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", ""), "CLAUDE_PROJECT_DIR": str(r)}
    out = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), capture_output=True,
                         text=True, env=env, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)["reason"] if out.stdout.strip() else ""


def wrote(r, tmp_path, *more):
    return transcript(tmp_path, [human(), tool("Write", file_path=str(r / "use_cases" / CASE / "memory" / "logs" / "x.md"))] + list(more))


# ---------------------------------------------------------------------------- check 7, the drive guard
def test_a_mid_loop_turn_with_nothing_in_flight_is_blocked_once(tmp_path):
    r = root(tmp_path)
    reason = run(r, {"transcript_path": str(wrote(r, tmp_path)), "session_id": "s"})
    assert "run_phase hypothesis" in reason and f"{CASE} round 1" in reason and "calibration-goal" in reason


def test_a_person_addressed_first_thread_does_not_exempt_the_loop(tmp_path):
    """The case that motivated the guard: its first thread was a review owed to the PI."""
    r = root(tmp_path)
    assert "run_phase hypothesis" in run(r, {"transcript_path": str(wrote(r, tmp_path))})


def test_a_gate_does_not_block(tmp_path):
    r = root(tmp_path, phase="refinement")              # mid-round refinement, no decision: a gate
    assert run(r, {"transcript_path": str(wrote(r, tmp_path))}) == ""


def test_the_design_phase_does_not_block(tmp_path):
    r = root(tmp_path, phase="design")
    assert run(r, {"transcript_path": str(wrote(r, tmp_path))}) == ""


def test_a_run_still_in_flight_does_not_block(tmp_path):
    r = root(tmp_path, records=[{"case": "arm", "cycle": 1, "status": "submitted", "job_id": "999999999999"}])
    assert run(r, {"transcript_path": str(wrote(r, tmp_path))}) == ""


def test_a_case_written_before_the_persons_last_message_does_not_block(tmp_path):
    r = root(tmp_path)
    t = transcript(tmp_path, [human(), tool("Write", file_path=str(r / "use_cases" / CASE / "memory" / "logs" / "x.md")),
                              human("now something else")])
    assert run(r, {"transcript_path": str(t)}) == ""


def test_a_case_this_session_only_read_does_not_block(tmp_path):
    r = root(tmp_path)
    t = transcript(tmp_path, [human(), tool("Bash", command=f"cat use_cases/{CASE}/memory/workflow_state_offline_r01.json")])
    assert run(r, {"transcript_path": str(t)}) == ""


# ---------------------------------------------------------------------------- attribution of figures
def test_another_sessions_figure_is_not_this_sessions_and_its_own_is(tmp_path):
    r = root(tmp_path, phase="refinement")
    pr = r / "use_cases" / CASE / "memory" / "phase_results"
    (pr / "other_stem").mkdir()
    for p in (pr / "other_stem" / "theirs.png", pr / STEM / "mine.png"):
        p.write_bytes(b"\x89PNG\r\n\x1a\n")
    t = wrote(r, tmp_path, tool("Bash", command=f"S=use_cases/{CASE}/memory/phase_results/{STEM}; "
                                                f"~/a2mc_env/bin/python $S/plot_r01_c01.py"))
    reason = run(r, {"transcript_path": str(t)})
    assert f"{STEM}/mine.png" in reason and "theirs.png" not in reason


# ---------------------------------------------------------------------------- session_writes
def _hook_module():
    spec = importlib.util.spec_from_file_location("stop_hook_t", HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_session_writes_counts_writes_and_ignores_reads_and_templates(tmp_path, monkeypatch):
    r = root(tmp_path)
    (r / "use_cases" / "Mod_template" / "memory").mkdir(parents=True)
    hook = _hook_module()
    monkeypatch.setattr(hook, "ROOT", r)
    t = transcript(tmp_path, [human(),
                              tool("Bash", command=f"ls use_cases/{CASE}/memory/logs"),
                              tool("Bash", command="cp a use_cases/Mod_template/memory/x"),
                              tool("Bash", command=f"echo hi > use_cases/{CASE}/memory/logs/n.md")])
    cases, stems, turn = hook.session_writes(str(t))
    assert cases == {CASE} and turn == {CASE} and stems == set()
    t = transcript(tmp_path, [human(), tool("Bash", command=f"ls use_cases/{CASE}/memory/logs")])
    assert hook.session_writes(str(t)) == (set(), set(), set())


def _board_session(r, tmp_path, *more):
    cs = 'CS="python3 tools/case_state.py"; L=use_cases/%s/memory/logs/x.md; ' % CASE
    return transcript(tmp_path, [human(),
        tool("Bash", command=cs + "$CS add --case %s --owner PI --subject s --refs $L && "
                                  "$CS gate --case %s G1 passed_by_review --confirmed-by PI "
                                  "--where file:$L:3 --quote q" % (CASE, CASE)),
        tool("Bash", command="python3 tools/case_state.py excerpt --case %s --item G1 --quote q "
                             "--append-to use_cases/%s/memory/logs/x.md" % (CASE, CASE)),
        tool("Bash", command="git add use_cases/{0}/CASE_STATE.json use_cases/{0}/TODO.md && "
                             "git commit -F - <<'EOF'\nboard\nEOF".format(CASE)),
        tool("Write", file_path=str(r / "use_cases" / CASE / "TODO.md"))] + list(more))


def test_a_board_write_attributes_no_case_and_does_not_drive_its_loop(tmp_path, monkeypatch):
    """A session keeping another session's case board is not working that case's loop or records."""
    r = root(tmp_path)                                   # mid-loop: a real write here would block
    hook = _hook_module()
    monkeypatch.setattr(hook, "ROOT", r)
    t = _board_session(r, tmp_path)
    assert hook.session_writes(str(t)) == (set(), set(), set())
    assert run(r, {"transcript_path": str(t)}) == ""


def test_a_board_write_beside_a_real_write_still_attributes_the_case(tmp_path):
    r = root(tmp_path)
    t = _board_session(r, tmp_path, tool("Bash", command="python3 tools/case_state.py note --case %s T1 x; "
                                                         "cp a use_cases/%s/memory/logs/y.md" % (CASE, CASE)))
    assert "run_phase hypothesis" in run(r, {"transcript_path": str(t)})


# ---------------------------------------------------------------------------- never a trap
def test_stop_hook_active_and_a_broken_payload_are_silent(tmp_path):
    r = root(tmp_path)
    assert run(r, {"stop_hook_active": True, "transcript_path": str(wrote(r, tmp_path))}) == ""
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", ""), "CLAUDE_PROJECT_DIR": str(r)}
    out = subprocess.run(["python3", str(HOOK)], input="{not json", capture_output=True, text=True, env=env, timeout=60)
    assert out.returncode == 0 and out.stdout == ""
