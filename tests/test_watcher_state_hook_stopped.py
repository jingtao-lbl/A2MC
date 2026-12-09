"""A finished watcher that carried a refresh hook says the hook stopped with it.

visibility: public

Measured on 2026-12-02 (EcoSIM_Kougarok round 2): the case census rode as the refresh hook of the watcher on
the ensemble's first packed node. That node reached its wall clock, its watcher wrote ENDED, and
tools/check_watcher_state.py reported FINISHED -- true, and silent about the census, which stopped with the
watcher while eight more nodes ran on. The state file recorded hook_status beside status, so the information
was on disk and nothing read it. Reflection: memory/dev_logs_adapterkit/reflection/
20261202o_Reflection_An_Event_Stream_Read_As_The_Record.md.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CHECKER = REPO / "tools" / "check_watcher_state.py"


def _check(state: dict, tmp_path: Path):
    p = tmp_path / "state.json"
    p.write_text(json.dumps(state))
    r = subprocess.run([sys.executable, str(CHECKER), str(p)], capture_output=True, text=True)
    return r.returncode, r.stdout


def _ended(**kw) -> dict:
    base = dict(ts="x", epoch=time.time(), status="ENDED", job="", pending=0, running=0,
                complete=0, failed=1, total=1, interval_s=300)
    base.update(kw)
    return base


def test_a_finished_watcher_says_its_refresh_hook_stopped_with_it(tmp_path):
    rc, out = _check(_ended(hook_status="OK", hook_epoch=time.time()), tmp_path)
    assert rc == 0 and "FINISHED" in out, out
    assert "stopped with the watcher" in out, out


def test_a_finished_watcher_with_a_failing_hook_says_so_too(tmp_path):
    rc, out = _check(_ended(hook_status="FAIL", hook_fail_streak=3), tmp_path)
    assert rc == 0 and "last status FAIL" in out and "stopped with the watcher" in out, out


def test_a_finished_watcher_with_no_hook_says_nothing_about_one(tmp_path):
    rc, out = _check(_ended(complete=1, failed=0, hook_status="NONE"), tmp_path)
    assert rc == 0 and "refresh hook" not in out, out


def test_an_old_state_file_without_the_field_says_nothing_about_one(tmp_path):
    rc, out = _check(_ended(complete=1, failed=0), tmp_path)
    assert rc == 0 and "refresh hook" not in out, out
