"""Pre-commit check 45 runs the watcher heartbeat check on a STAGED watcher state file, and only advises.

visibility: public

WHAT IS UNDER TEST: block (45) of .githooks/pre-commit, cut from the hook and run under the hook's own
`set -euo pipefail` with stand-ins (the method of tests/test_pre_commit_tested_params_block.py):
`git diff` reports the staged paths, `git show :<path>` returns the INDEX copy from a fixture folder,
`pick_py` returns this interpreter, and `run_tool` runs the REAL tools/check_watcher_state.py, so a
change to what that checker prints or returns fails here.

  which files   a staged JSON under use_cases/ whose index copy carries `epoch` and `interval_s`
  index copy    the staged content is checked; the paths here exist nowhere on disk
  advisory      STALE and DIED are printed with the file's path; the commit proceeds (Decision 4)

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_watcher_state_block.py -p no:cacheprovider --basetemp=tmp/pytest_precommit_45
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".githooks" / "pre-commit"
END = "__REACHED_END__"
STEM = "use_cases/Fixture_Case/memory/phase_results/20261029a_phase0_design_r01_x"


def block45() -> str:
    lines = HOOK.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^# \(45\)", l))
    body = lines[start:]
    nxt = next((i for i, l in enumerate(body[1:], 1) if re.match(r"^# \(\d+\)", l)), len(body))
    body = body[:nxt]
    while body and body[-1].strip() in ("", "exit 0"):     # the last block runs to the hook's own exit
        body.pop()
    return "\n".join(body)


def state(status, age_s, interval=60):
    return {"status": status, "epoch": time.time() - age_s, "interval_s": interval,
            "complete": 3, "failed": 0, "total": 10, "job": "123"}


def run(tmp, staged: dict):
    """`staged` maps a staged path to its INDEX content (a dict is written as JSON)."""
    fix = tmp / "index"
    fix.mkdir(exist_ok=True)
    for i, (path, content) in enumerate(staged.items()):
        (fix / str(i)).write_text(json.dumps(content) if isinstance(content, dict) else content)
    lookup = "\n".join(f'    {shlex.quote(":" + p)}) cat {shlex.quote(str(fix / str(i)))} ;;'
                       for i, p in enumerate(staged))
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(REPO))}",
        f"STAGED={shlex.quote(chr(10).join(staged))}",
        'git() {',
        '  if [[ "$1" == diff ]]; then printf "%s\\n" "$STAGED"',
        '  elif [[ "$1" == show ]]; then case "$2" in',
        lookup,
        '    *) return 128 ;; esac',
        '  else command git "$@"; fi; }',
        f"pick_py() {{ echo {shlex.quote(sys.executable)}; }}",
        'run_tool() { "$1" "$2" "${@:3}"; }',
    ])
    return subprocess.run(["bash", "-c", prelude + "\n" + block45() + f"\necho {END}"], cwd=str(REPO),
                          capture_output=True, text=True, timeout=120)


def test_a_stale_watcher_is_reported_and_the_commit_proceeds(tmp_path):
    r = run(tmp_path, {f"{STEM}/watch_state.json": state("RUNNING", age_s=3600)})
    assert r.returncode == 0 and END in r.stdout, r.stderr
    assert f"ADVISORY -- watcher state {STEM}/watch_state.json" in r.stderr and "STALE" in r.stderr


def test_a_watcher_that_reported_its_own_death_is_reported(tmp_path):
    r = run(tmp_path, {f"{STEM}/run_tracking/state_wave1.json": state("DIED", age_s=10)})
    assert r.returncode == 0 and END in r.stdout
    assert "WATCHER DIED" in r.stderr


def test_a_live_watcher_is_silent(tmp_path):
    r = run(tmp_path, {f"{STEM}/watch_state.json": state("RUNNING", age_s=5)})
    assert r.returncode == 0 and END in r.stdout and "ADVISORY" not in r.stderr, r.stderr


def test_a_json_without_a_heartbeat_is_not_checked(tmp_path):
    """The real checker would call a run record MALFORMED (exit 2); silence proves it was never run."""
    r = run(tmp_path, {"use_cases/Fixture_Case/memory/run_records_r01.json": {"records": []}})
    assert r.returncode == 0 and END in r.stdout and "ADVISORY" not in r.stderr, r.stderr


def test_the_gate_ignores_json_outside_use_cases(tmp_path):
    r = run(tmp_path, {"rag/milestones.json": state("RUNNING", age_s=3600)})
    assert r.returncode == 0 and END in r.stdout and "ADVISORY" not in r.stderr, r.stderr
