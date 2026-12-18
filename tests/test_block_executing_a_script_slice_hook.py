"""The slice gate: a command that executes text cut out of a script is refused; reading it is not.

visibility: public

Each test runs the REAL hook as a subprocess under `python3` with PATH=/usr/bin:/bin, as the harness does,
against a sandbox under pytest's tmp_path, so nothing here touches the real repository. The sandbox is not
a git repository of its own, so an ad hoc script is one under its tmp/, as the hook's fallback reads it.
Account: `memory/dev_logs_adapterkit/reflection/20261218c_Reflection_A_Script_Slice_Was_Executed_And_Two_Legs_Were_Edited_Unread.md`.

What would make these FAIL: a construct that executes a slice let through; a read, an array fill, a whole
script sourced or run, or an `eval` of a non-reader refused; the ad hoc script a command runs not read;
a committed script read; the override not honoured, or honoured when too short; a broken payload
blocking or printing.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "block-executing-a-script-slice.py"


def sandbox(root):
    for d in ("scripts", "tools", "docs", "tmp"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "scripts" / "leg.sh").write_text("#!/bin/bash\nA=(\n  x\n)\nrm -rf \"$DEST/$X\"\n")
    (root / "docs" / "data.txt").write_text("X=1\n")
    return root


def run(root, command, tool="Bash"):
    """The hook's refusal reason, or '' when it lets the command through."""
    payload = {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(root), "session_id": "s"}
    r = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60,
                       env={"CLAUDE_PROJECT_DIR": str(root), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    if not r.stdout.strip():
        return ""
    out = json.loads(r.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    return out["permissionDecisionReason"]


REFUSED = (
    "eval \"$(sed -n '/^A=(/,/^)/p' scripts/leg.sh)\"",                 # the incident's shape
    "eval `awk 'NR<5' scripts/leg.sh`",
    "eval $(head -n 3 scripts/leg.sh | grep -v '^#')",
    "source <(head -n 40 scripts/leg.sh)",
    ". <(sed -n 1,9p scripts/leg.sh)",
    "bash <(grep -v '^#' scripts/leg.sh)",
    "bash -c \"$(sed -n 2,3p scripts/leg.sh)\"",
    "sed -n 5,9p scripts/leg.sh | bash",
    "cut -c1-80 scripts/leg.sh | sh -s",
    "R=/elsewhere; eval \"$(sed -n 1p \"$R/scripts/other.sh\")\"",         # a path in a variable, by its name
)


def test_each_way_of_executing_a_slice_is_refused(tmp_path):
    root = sandbox(tmp_path)
    for cmd in REFUSED:
        said = run(root, cmd)
        assert "executes a slice of a script" in said and "A2MC_SLICE_OVERRIDE" in said, (cmd, said)


def test_CONTROL_reading_a_slice_or_running_a_whole_script_passes(tmp_path):
    """Fails if the gate holds a read, data read into an array, a whole script sourced or run, or an
    `eval` whose text does not come from a reader cutting a script."""
    root = sandbox(tmp_path)
    for cmd in ("sed -n 5,9p scripts/leg.sh",
                "sed -n '/^A=(/,/^)/p' scripts/leg.sh > tmp/a.txt",
                "mapfile -t A < <(sed -n 2,3p scripts/leg.sh)",
                "source scripts/leg.sh",
                "bash scripts/leg.sh --dry-run",
                "eval \"$(ssh-agent -s)\"",
                "eval \"$(python3 tools/print_env.py)\"",
                "eval \"$(grep X docs/data.txt)\"",
                "grep -c x scripts/leg.sh | cat",
                "ls"):
        assert run(root, cmd) == "", cmd


def test_an_ad_hoc_script_the_command_runs_is_read(tmp_path):
    """Fails if the eval inside a script in tmp/ passes because the command line itself is clean: the
    incident's eval sat in tmp/check_destinations.sh, run as `bash tmp/... > out 2>&1`."""
    root = sandbox(tmp_path)
    (root / "tmp" / "helper.sh").write_text(
        "#!/bin/bash\neval \"$(sed -n '/^A=(/,/^)/p' scripts/leg.sh)\"\necho \"${A[@]}\"\n")
    for cmd in ("bash tmp/helper.sh > tmp/out.txt 2>&1", "sh tmp/helper.sh", "source tmp/helper.sh",
                "./tmp/helper.sh"):
        said = run(root, cmd)
        assert "the ad hoc script tmp/helper.sh" in said and "scripts/leg.sh" in said, (cmd, said)


def test_CONTROL_a_committed_script_is_not_read(tmp_path):
    """Committed code was reviewed: a script outside tmp/ (tracked, in a tree git cannot read) with the
    same line is a run, not an ad hoc program."""
    root = sandbox(tmp_path)
    (root / "scripts" / "committed.sh").write_text(
        "#!/bin/bash\neval \"$(sed -n '/^A=(/,/^)/p' scripts/leg.sh)\"\n")
    assert run(root, "bash scripts/committed.sh") == ""


def test_a_stated_reason_lets_it_through_and_a_short_one_does_not(tmp_path):
    root = sandbox(tmp_path)
    cmd = "eval \"$(sed -n 2,3p scripts/leg.sh)\""
    assert "executes a slice" in run(root, 'A2MC_SLICE_OVERRIDE="no" ' + cmd)
    assert run(root, 'A2MC_SLICE_OVERRIDE="these two lines are vetted assignments" ' + cmd) == ""


def test_another_tool_and_a_broken_payload_pass_silently(tmp_path):
    root = sandbox(tmp_path)
    assert run(root, REFUSED[0], tool="Read") == ""
    r = subprocess.run(["python3", str(HOOK)], input="not json", stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=30, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 0 and r.stdout.strip() == ""
