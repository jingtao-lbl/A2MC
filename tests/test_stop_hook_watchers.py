"""The Stop hook blocks once on a watcher THIS session launched that is now dead (check 6).

visibility: public

WHAT IS UNDER TEST: `check_watchers` in .claude/hooks/check-records-on-stop.py, loaded as a module with
its ROOT pointed at a scratch tree, as tests/test_check_self_eval_report.py drives the same hook. The
watchers are the `tools/watch_slurm_array.sh ... -s <state>` launches in the session's transcript; each
state file is judged by heartbeat and arithmetic only (Decision 4 of the checker-wiring plan):

  blocks   DIED; STALE (not terminal, heartbeat older than two poll intervals); a terminal claim whose
           counts do not add up
  passes   a live heartbeat; a finish whose counts add up; a watcher not launched in this session; a
           state path that does not resolve
  once     per state file per session

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_stop_hook_watchers.py -p no:cacheprovider --basetemp=tmp/pytest_stop_watchers
"""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STATE = "use_cases/Model_Case/memory/phase_results/20261029a_phase0_design_r01_x/watch_state.json"


def hook():
    spec = importlib.util.spec_from_file_location("stop_hook_w", REPO / ".claude/hooks/check-records-on-stop.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def transcript(tmp, *commands):
    lines = [{"type": "assistant", "timestamp": "2026-10-29T00:00:00Z", "message": {"content": [
        {"type": "tool_use", "id": "b%d" % i, "name": "Bash", "input": {"command": c}}]}}
        for i, c in enumerate(commands)]
    t = tmp / "t.jsonl"
    t.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    return t


def write_state(tmp, status, age_s, done=3, failed=0, total=10, rel=STATE):
    p = tmp / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"status": status, "epoch": time.time() - age_s, "interval_s": 60,
                             "complete": done, "failed": failed, "total": total, "job": "123"}))
    return p


LAUNCH = "nohup tools/watch_slurm_array.sh -j 123 -n 10 -s %s -i 60 > w.log 2>&1 &" % STATE


def stop(mod, monkeypatch, capsys, t, session):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(t), "session_id": session})))
    mod.main()
    out = capsys.readouterr().out
    return json.loads(out)["reason"] if out.strip() else ""


def setup(tmp_path, monkeypatch):
    mod = hook()
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    return mod


def test_a_stale_watcher_this_session_launched_blocks_once(tmp_path, monkeypatch, capsys):
    mod = setup(tmp_path, monkeypatch)
    write_state(tmp_path, "RUNNING", age_s=3600)
    t, s = transcript(tmp_path, LAUNCH), "sess-" + uuid.uuid4().hex
    why = stop(mod, monkeypatch, capsys, t, s)
    assert "STALE" in why and STATE in why and "check_watcher_state.py" in why, why
    assert stop(mod, monkeypatch, capsys, t, s) == ""          # once per state file per session


def test_a_live_watcher_and_a_counted_finish_pass(tmp_path, monkeypatch, capsys):
    mod = setup(tmp_path, monkeypatch)
    t = transcript(tmp_path, LAUNCH)
    write_state(tmp_path, "RUNNING", age_s=5)
    assert stop(mod, monkeypatch, capsys, t, "s1") == ""
    write_state(tmp_path, "ENDED", age_s=99999, done=9, failed=1, total=10)
    assert stop(mod, monkeypatch, capsys, t, "s2") == ""


def test_a_died_watcher_and_a_finish_that_does_not_add_up_block(tmp_path, monkeypatch, capsys):
    mod = setup(tmp_path, monkeypatch)
    t = transcript(tmp_path, LAUNCH)
    write_state(tmp_path, "DIED", age_s=5)
    assert "reported its own death" in stop(mod, monkeypatch, capsys, t, "s3")
    write_state(tmp_path, "ENDED_UNACCOUNTED", age_s=5, done=233, failed=0, total=4097)
    assert "do not add up" in stop(mod, monkeypatch, capsys, t, "s4")


def test_a_watcher_this_session_did_not_launch_is_not_this_sessions_to_answer(tmp_path, monkeypatch, capsys):
    mod = setup(tmp_path, monkeypatch)
    write_state(tmp_path, "RUNNING", age_s=3600)
    t = transcript(tmp_path, "ls use_cases")                  # no launch in this session
    assert stop(mod, monkeypatch, capsys, t, "s5") == ""


def test_a_state_path_given_through_a_variable_is_resolved_or_skipped(tmp_path, monkeypatch, capsys):
    mod = setup(tmp_path, monkeypatch)
    write_state(tmp_path, "RUNNING", age_s=3600)
    resolved = transcript(tmp_path, 'S=%s; nohup tools/watch_slurm_array.sh -j 1 -n 10 -s "$S" &' % STATE)
    assert "STALE" in stop(mod, monkeypatch, capsys, resolved, "s6")
    unresolved = transcript(tmp_path, 'nohup tools/watch_slurm_array.sh -j 1 -n 10 -s "$NOWHERE/x.json" &')
    assert stop(mod, monkeypatch, capsys, unresolved, "s7") == ""
