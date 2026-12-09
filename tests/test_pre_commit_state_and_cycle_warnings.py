"""Pre-commit checks 9 and 18 show EVERY warning their checker reports, and still block what they did.

visibility: public

WHY. Each block captures a checker's output and prints a filtered part of it, and on 2026-10-27 both
filters were found showing less than the checker reported (memory/dev_logs_adapterkit/20261027c_*).
Check 18 keyed on a phrase the checker's count line had stopped carrying, so it printed nothing at
all. Check 9 printed only the lines matching two phrases of one rule. Assertion 6 of
tests/test_pre_commit_hook_wiring.py catches the first kind, a literal the checker no longer prints;
it cannot catch the second, a filter that still matches and is too narrow. These tests run each
block as written in the hook against the real checker's output on a fixture case, and require every
warning the checker printed to reach the committer.

HOW. A block is cut from the hook by its header and run under `set -euo pipefail`, the hook's own
mode, with three stand-ins: `git diff` reports one staged case file, which opens the block's gate;
`pick_py` returns this interpreter; `run_tool` runs the real checker on the fixture instead of on
every case in the repo. Because the checker is the real one, a change to what it prints fails these
tests rather than passing them. Two tests use canned output instead, for the silent branch, where
the real state checker always finds something to say about a minimal fixture.

NEGATIVE CONTROL. With PRE_COMMIT_HOOK pointing at the hook as of 43c67355, the two
`..._reaches_the_committer` tests fail and the other four pass.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_state_and_cycle_warnings.py -q
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = Path(os.environ.get("PRE_COMMIT_HOOK") or REPO / ".githooks" / "pre-commit")
STATE_TOOL = REPO / "tools" / "check_workflow_state_offline.py"
CYCLE_TOOL = REPO / "tools" / "check_cycle_reports.py"
END = "__REACHED_END__"


def _block(number: int) -> str:
    """Check `number` as the hook writes it, from its header to the next check's header.

    A header STARTS a comment block; `# (16) ...` continuing another check's prose is a
    cross-reference, the same rule as `_headers` in tests/test_pre_commit_hook_wiring.py.
    """
    lines = HOOK.read_text().splitlines()
    heads = []
    for i, l in enumerate(lines):
        m = re.match(r"^# \((\d+)\)", l)
        prev = lines[i - 1].strip() if i else ""
        if m and not (prev.startswith("#") and prev != "#"):
            heads.append((i, int(m.group(1))))
    starts = [i for i, n in heads if n == number]
    assert len(starts) == 1, f"{HOOK} has {len(starts)} headers for check ({number})"
    nxt = [i for i, _ in heads if i > starts[0]]
    return "\n".join(lines[starts[0]:nxt[0] if nxt else len(lines)])


def _run(block: str, tool_args=None, canned=None, canned_rc=0) -> subprocess.CompletedProcess:
    """Run one block with the stand-ins. `tool_args` go to the real checker; `canned` replaces it."""
    if canned is not None:
        tool = f"run_tool() {{ printf '%s' {shlex.quote(canned)}; return {int(canned_rc)}; }}"
    else:
        tool = ("ARGS=(" + " ".join(shlex.quote(a) for a in tool_args) + ")\n"
                'run_tool() { "$1" "$2" "${ARGS[@]}"; }')
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(REPO))}",
        'git() { if [[ "$1" == diff ]]; then echo "use_cases/Fixture/README.md"; '
        'else command git "$@"; fi; }',
        f"pick_py() {{ echo {shlex.quote(sys.executable)}; }}",
        tool,
    ])
    return subprocess.run(["bash", "-c", prelude + "\n" + block + f"\necho {END}"], cwd=str(REPO),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)


def _direct(tool: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(tool), *args], cwd=str(REPO),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)


# ---------------------------------------------------------------- check 9, the offline state

def _state(tmp_path, **over) -> Path:
    """A state file that is VALID and draws several different warnings from the checker."""
    schema = re.search(r'^SCHEMA = "([^"]+)"',
                       (REPO / "tools" / "workflow_state_offline.py").read_text(), re.M).group(1)
    d = {"schema": schema, "current_phase": "refinement", "calibration_round": 1,
         "experiment_count": 0, "max_experiments": 10, "skip_testing_count": 0,
         "converged": False, "decisions": [],
         "open_threads": [{"id": "t1", "next_action": ""}],
         "evidence": {"diagnoses": [{"stem": "gone",
                                     "log_path": "use_cases/Fixture/memory/logs/gone.md"}]}}
    d.update(over)
    p = tmp_path / "use_cases" / "Fixture" / "memory" / "workflow_state_offline_r01.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(d))
    return p


def test_check9_every_state_warning_reaches_the_committer(tmp_path):
    state = _state(tmp_path)
    out = _direct(STATE_TOOL, "--file", str(state)).stdout.splitlines()
    warns = [l for l in out if l.startswith("    warn ")]
    notes = [l for l in out if l.startswith("  NOTE ")]
    # The fixture exists to warn; one that stopped warning would pass any filter.
    assert len(warns) >= 3 and notes, out

    r = _run(_block(9), ["--file", str(state)])
    assert END in r.stdout, f"check 9 blocked on warnings alone:\n{r.stderr}"
    err = r.stderr.splitlines()
    missing = [l for l in warns + notes if l not in err]
    assert not missing, f"check 9 dropped {len(missing)} of {len(warns + notes)}: {missing}"
    header = next(l for l in out if not l.startswith(" ") and l.strip())
    assert header in err and err.index(header) < err.index(warns[0]), (
        "the warnings are printed without the state file they belong to; two of the live ones "
        "name no case")
    assert f"{len(warns)} offline-state warning(s)" in r.stderr


def test_check9_still_blocks_an_invalid_state(tmp_path):
    state = _state(tmp_path, schema="not-a-schema")
    r = _run(_block(9), ["--file", str(state)])
    assert r.returncode == 1 and END not in r.stdout, r.stderr
    assert "offline workflow state is INVALID" in r.stderr
    assert "    ERROR   " in r.stderr, "the checker's own errors are not shown"


def test_check9_is_silent_when_the_checker_reports_nothing():
    clean = ("✔ use_cases/Fixture/memory/workflow_state_offline_r01.json\n\n"
             "✔ offline state invariants clean — schema, phase, counters, threads, phase6 gate all valid.\n")
    r = _run(_block(9), canned=clean)
    assert END in r.stdout and r.stderr == "", r.stderr


# ---------------------------------------------------------------- check 18, cycle reports

def _case(tmp_path, phase6, reports) -> Path:
    case = tmp_path / "use_cases" / "Fixture"
    (case / "memory" / "logs").mkdir(parents=True)
    for stem in phase6:
        (case / "memory" / "logs" / stem).write_text("# log\n")
    for d in reports:
        (case / "reports" / d).mkdir(parents=True)
    return case


def test_check18_every_cycle_warning_reaches_the_committer(tmp_path):
    """Both kinds of warning the checker prints: a closed cycle with no report, and a report from
    the mechanism-graph cutoff on that lacks that section. The second is what renamed the count
    line, which is how the old filter went blind."""
    case = _case(tmp_path,
                 ["20260901a_phase6_refinement_r01_c00_x.md", "20261019a_phase6_refinement_r01_c01_x.md"],
                 ["20261020a_R1_c01_topic"])
    out = _direct(CYCLE_TOOL, str(case)).stdout.splitlines()
    warns = [l for l in out if l.startswith("  warn ")]
    count = [l for l in out if re.match(r"^\d+ cycle-report warning\(s\)", l)]
    assert len(warns) == 3 and len(count) == 1, out

    r = _run(_block(18), [str(case)])
    assert END in r.stdout, f"check 18 blocked on warnings alone:\n{r.stderr}"
    err = r.stderr.splitlines()
    missing = [l for l in warns + count if l not in err]
    assert not missing, f"check 18 dropped {len(missing)} of {len(warns + count)}: {missing}"


def test_check18_still_blocks_a_blind_checker(tmp_path):
    """Phase-6 logs exist and no report folder yields a cycle token: the checker's anti-silent-pass
    guard exits 2, and the hook must refuse rather than print."""
    case = _case(tmp_path, ["20260901a_phase6_refinement_r01_c00_x.md"], ["20260905a_some_topic"])
    assert _direct(CYCLE_TOOL, str(case)).returncode == 2
    r = _run(_block(18), [str(case)])
    assert r.returncode == 1 and END not in r.stdout, r.stderr
    assert "went BLIND" in r.stderr


def test_check18_is_silent_when_every_cycle_has_a_report(tmp_path):
    case = _case(tmp_path, ["20260901a_phase6_refinement_r01_c00_x.md"], ["20260905b_R1_c00_topic"])
    assert "every closed experiment cycle has a cycle report" in _direct(CYCLE_TOOL, str(case)).stdout
    r = _run(_block(18), [str(case)])
    assert END in r.stdout and r.stderr == "", r.stderr
