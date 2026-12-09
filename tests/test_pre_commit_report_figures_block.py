"""Pre-commit check 46 runs the report-figure provenance check on a staged report, and BLOCKS on exit 2.

visibility: public

WHAT IS UNDER TEST: block (46) of .githooks/pre-commit, cut from the hook and run under the hook's own
`set -euo pipefail` with stand-ins (the method of tests/test_pre_commit_watcher_state_block.py):
`git diff` reports the staged paths, `pick_py` returns this interpreter, and `run_tool` records the
command it was given to a marker file and returns a chosen exit code. The tool's own rules are
tests/test_check_report_figures.py; this file holds what only the block decides:

  which commits   one staging anything under use_cases/<case>/reports/; nothing else calls the tool
  what it runs    tools/check_report_figures.py --staged, so the report is read from the index
  blocks          exit 2 from the tool stops the commit with the reason; exit 0 lets it through

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_report_figures_block.py -p no:cacheprovider --basetemp=tmp/pytest_precommit_46
"""
from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".githooks" / "pre-commit"
END = "__REACHED_END__"
REPORT = "use_cases/Fixture_Case/reports/20261029a_R1_Report/report.md"


def block46() -> str:
    lines = HOOK.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^# \(46\)", l))
    body = lines[start:]
    nxt = next((i for i, l in enumerate(body[1:], 1) if re.match(r"^# \(\d+\)", l)), len(body))
    body = body[:nxt]
    while body and body[-1].strip() in ("", "exit 0"):     # the last block runs to the hook's own exit
        body.pop()
    return "\n".join(body)


def run(tmp, staged, tool_rc=0, tool_out="report figures -- 1 report document(s) checked"):
    marker = tmp / "called"
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(REPO))}",
        f"STAGED={shlex.quote(chr(10).join(staged))}",
        'git() { if [[ "$1" == diff ]]; then printf "%s\\n" "$STAGED"; else command git "$@"; fi; }',
        f"pick_py() {{ echo {shlex.quote(sys.executable)}; }}",
        f'run_tool() {{ printf "%s\\n" "$*" > {shlex.quote(str(marker))}; '
        f'echo {shlex.quote(tool_out)}; return {tool_rc}; }}',
    ])
    r = subprocess.run(["bash", "-c", prelude + "\n" + block46() + f"\necho {END}"], cwd=str(REPO),
                       capture_output=True, text=True, timeout=60)
    return r, (marker.read_text() if marker.exists() else None)


def test_a_staged_report_runs_the_tool_on_the_index(tmp_path):
    r, called = run(tmp_path, [REPORT])
    assert r.returncode == 0 and END in r.stdout, r.stderr
    assert called is not None and called.split()[1:] == [str(REPO / "tools/check_report_figures.py"), "--staged"]


def test_exit_2_blocks_the_commit_and_prints_why(tmp_path):
    r, _ = run(tmp_path, [REPORT], tool_rc=2, tool_out="  ERROR F3 x: its caption names no script")
    assert r.returncode == 1 and END not in r.stdout
    assert "ERROR F3" in r.stderr and "does not cite the script that produced it" in r.stderr


def test_a_report_folder_readme_opens_the_gate_but_exit_0_passes(tmp_path):
    """reports/README.md is under the gate; the tool finds no report document in it and exits 0."""
    r, called = run(tmp_path, ["use_cases/Fixture_Case/reports/README.md"])
    assert called is not None and r.returncode == 0 and END in r.stdout, r.stderr


def test_a_commit_with_no_report_never_calls_the_tool(tmp_path):
    r, called = run(tmp_path, ["tools/check_report_figures.py",
                               "use_cases/Fixture_Case/memory/phase_results/20261029a_x/fig.png"], tool_rc=2)
    assert called is None and r.returncode == 0 and END in r.stdout, r.stderr
