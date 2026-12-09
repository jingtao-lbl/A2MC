"""A skill's `gates:` frontmatter, validated against the wiring that really runs each checker.

visibility: public

WHAT IS UNDER TEST. `tools/check_skill_registry.py` class 6, GATES (plan
memory/dev_logs_adapterkit/20261023o_*, section 7; built in
memory/dev_logs_adapterkit/20261027d_A_Skill_Declares_The_Checkers_That_Judge_Its_Steps.md):

  schema   a `gates:` entry has exactly `tool`, `when`, `blocks` and an optional `args`, with the
           right types; a malformed one is a FRONTMATTER problem
  forward  a declared gate's tool exists (GATES-TOOL, advisory only in a downstream copy) and
           something runs it at the declared moment (GATES): a numbered pre-commit block, a
           `scripts/build_*` script, or an agent hook registered for the moment's event
  reverse  a tool the harness runs that no skill declares is reported, against the committed
           baseline, only when it is NEW

Every rule has a case that must FAIL beside the one that passes (`feedback_a_check_that_cannot_fail`).
The fixtures are small trees under tmp_path; two tests read the real repository, to show the scan
sees the real hook and that the committed baseline is current.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_skill_gates.py -p no:cacheprovider --basetemp=tmp/pytest_gates
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import check_skill_registry as R  # noqa: E402


def tree(tmp_path, hook="", build=None, hooks=None, settings=None, tools=("check_x.py",)):
    """A minimal repository: a pre-commit hook, tools, build scripts, agent hooks and settings."""
    root = tmp_path / "repo"
    (root / ".githooks").mkdir(parents=True)
    (root / ".githooks" / "pre-commit").write_text("#!/usr/bin/env bash\n" + hook)
    (root / "tools").mkdir()
    for t in tools:
        (root / "tools" / t).write_text("#!/usr/bin/env python3\n")
    (root / "scripts").mkdir()
    for name, body in (build or {}).items():
        (root / "scripts" / name).write_text(body)
    (root / ".claude" / "hooks").mkdir(parents=True)
    for name, body in (hooks or {}).items():
        (root / ".claude" / "hooks" / name).write_text(body)
    if settings is not None:
        (root / ".claude" / "settings.json").write_text(json.dumps(settings))
    return root


def gate(tool="tools/check_x.py", when="commit", blocks=False, **extra):
    return dict(tool=tool, when=when, blocks=blocks, **extra)


def fm(*gates):
    return {"name": "s", "gates": list(gates)}


WIRED_HOOK = '# (9) tools/check_x.py -- what it checks\nX_OUT="$(run_tool "$PY" "$ROOT/tools/check_x.py" 2>&1)"\n'


def registered(hook_file, event, matcher=None):
    group = {"hooks": [{"type": "command",
                        "command": 'python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/%s"' % hook_file}]}
    if matcher:
        group["matcher"] = matcher
    return {"hooks": {event: [group]}}


# ------------------------------------------------------------------------------------- schema

def test_a_well_formed_gate_passes_the_schema():
    assert R.gates_schema_problems("s", fm(gate(), gate(when="edit", blocks=True, args="--staged"))) == []


def test_a_skill_without_gates_is_fine():
    assert R.gates_schema_problems("s", {"name": "s"}) == []


@pytest.mark.parametrize("bad,word", [
    ({"name": "s", "gates": "tools/check_x.py"}, "non-empty list"),
    ({"name": "s", "gates": []}, "non-empty list"),
    (fm("tools/check_x.py"), "not a mapping"),
    (fm(gate(why="extra")), "unknown key"),
    (fm(gate(tool="check_x.py")), "`tool`"),
    (fm(gate(tool="tools/check x.py")), "`tool`"),
    (fm(gate(when="push")), "`when`"),
    (fm(gate(blocks="maybe")), "`blocks`"),
    (fm(gate(args=["--staged"])), "`args`"),
    (fm(gate(), gate()), "a second time"),
])
def test_a_malformed_gate_is_a_frontmatter_problem(bad, word):
    probs = R.gates_schema_problems("s", bad)
    assert probs and all(p.startswith("FRONTMATTER: 's' gates") for p in probs), probs
    assert any(word in p for p in probs), probs


def test_the_field_is_read_by_the_same_strict_yaml_parse_as_the_rest():
    text = ("---\nname: s\nvisibility: public\ncategory: meta\ngates:\n"
            "  - tool: tools/check_x.py\n    when: commit\n    blocks: false\n---\nbody\n")
    fms = R.parsed_frontmatter({"s": text})
    assert fms["s"]["gates"] == [gate()]
    assert R.gates_schema_problems("s", fms["s"]) == []


# ------------------------------------------------------------------------------------ forward

def test_a_gate_wired_in_a_pre_commit_block_passes(tmp_path):
    root = tree(tmp_path, hook=WIRED_HOOK)
    assert R.gates_check({"s": fm(gate())}, root) == []


def test_a_gate_only_mentioned_in_a_hook_comment_is_not_wired(tmp_path):
    """The hook's header comments name every checker; naming is not running."""
    commented = '# (9) tools/check_x.py\n# X_OUT="$(run_tool "$PY" "$ROOT/tools/check_x.py")"\n'
    root = tree(tmp_path, hook=commented)
    # The raw text DOES carry the invocation form, so it is the stripping that decides this.
    assert R._HOOK_CALL.findall(commented)
    probs = R.gates_check({"s": fm(gate())}, root)
    assert len(probs) == 1 and probs[0].startswith("GATES:") and "nothing runs it" in probs[0], probs


def test_a_gate_declared_at_the_wrong_moment_names_where_it_does_run(tmp_path):
    root = tree(tmp_path, hook=WIRED_HOOK)
    probs = R.gates_check({"s": fm(gate(when="build"))}, root)
    assert len(probs) == 1 and probs[0].startswith("GATES:") and "it runs at: commit" in probs[0], probs


def test_a_missing_tool_is_gates_tool_and_advisory_only_downstream(tmp_path):
    root = tree(tmp_path, hook=WIRED_HOOK, tools=())
    probs = R.gates_check({"s": fm(gate())}, root)
    assert len(probs) == 1 and probs[0].startswith("GATES-TOOL:"), probs
    hard_dev, soft_dev = R.partition(probs, filtered=False)
    hard_down, soft_down = R.partition(probs, filtered=True)
    assert hard_dev == probs and soft_dev == []
    assert hard_down == [] and soft_down == probs


def test_an_unwired_gate_still_blocks_downstream(tmp_path):
    root = tree(tmp_path, hook="")
    probs = R.gates_check({"s": fm(gate())}, root)
    assert probs and probs[0].startswith("GATES:"), probs
    assert R.partition(probs, filtered=True)[0] == probs, "GATES must block in every tree"


def test_a_build_script_that_runs_the_tool_wires_build(tmp_path):
    body = ('"""Build the index; afterwards tools/check_y.py is worth running by hand."""\n'
            "import subprocess, sys\n"
            'subprocess.run([sys.executable, "tools/check_x.py"])  # the gate\n')
    root = tree(tmp_path, build={"build_thing.py": body}, tools=("check_x.py", "check_y.py"))
    assert R.gates_check({"s": fm(gate(when="build"))}, root) == []
    # check_y.py is named only in the docstring, so it is not wired at build.
    probs = R.gates_check({"s": fm(gate(tool="tools/check_y.py", when="build"))}, root)
    assert len(probs) == 1 and probs[0].startswith("GATES:"), probs


@pytest.mark.parametrize("event,matcher,moment", [
    ("Stop", None, "turn-end"),
    ("PreToolUse", "Write|Edit|NotebookEdit", "edit"),
    ("PostToolUse", "Bash|Write|Edit|NotebookEdit", "edit"),
    ("PreToolUse", "Read", "source-read"),
    ("PreToolUse", "Bash", "submit"),
])
def test_a_registered_agent_hook_wires_its_events_moment(tmp_path, event, matcher, moment):
    hook = 'import subprocess, sys\nsubprocess.run([sys.executable, "tools/check_x.py"])\n'
    root = tree(tmp_path, hooks={"remind-x.py": hook}, settings=registered("remind-x.py", event, matcher))
    assert R.gates_check({"s": fm(gate(when=moment))}, root) == []
    other = "turn-end" if moment != "turn-end" else "edit"
    assert R.gates_check({"s": fm(gate(when=other))}, root), f"{other} reported wired after {event}"


def test_an_agent_hook_that_is_not_registered_wires_nothing(tmp_path):
    hook = 'import subprocess, sys\nsubprocess.run([sys.executable, "tools/check_x.py"])\n'
    root = tree(tmp_path, hooks={"remind-x.py": hook}, settings={"hooks": {}})
    assert R.wired_gates(root) == set()


def test_an_agent_hook_naming_the_tool_only_in_its_docstring_wires_nothing(tmp_path):
    hook = '"""Pairs with tools/check_x.py, which runs at commit."""\nimport sys\n'
    root = tree(tmp_path, hooks={"remind-x.py": hook}, settings=registered("remind-x.py", "Stop"))
    assert R.wired_gates(root) == set()


def test_code_lines_drops_comments_and_docstrings_but_keeps_code_strings(tmp_path):
    p = tmp_path / "x.py"
    p.write_text('"""module doc tools/a.py"""\n'
                 "def f():\n    '''func doc tools/b.py'''\n    return 'tools/c.py'  # tools/d.py\n")
    code = "\n".join(R._code_lines(p))
    assert "tools/c.py" in code
    assert not any(t in code for t in ("tools/a.py", "tools/b.py", "tools/d.py")), code


# ------------------------------------------------------------------------------------ reverse

def test_a_wired_tool_no_skill_declares_is_undeclared(tmp_path):
    root = tree(tmp_path, hook=WIRED_HOOK)
    assert R.undeclared_gates({}, root) == ["tools/check_x.py@commit"]
    assert R.undeclared_gates({"s": fm(gate())}, root) == []


def test_the_reverse_rule_reports_only_what_moved_against_the_baseline(tmp_path):
    root = tree(tmp_path, hook=WIRED_HOOK)
    base = tmp_path / "audit_baseline.json"

    base.write_text(json.dumps({"undeclared_gates": []}))
    assert R.undeclared_gates_report({}, root, base) == (["tools/check_x.py@commit"], [], None)

    base.write_text(json.dumps({"undeclared_gates": ["tools/check_x.py@commit"]}))
    assert R.undeclared_gates_report({}, root, base) == ([], [], None)

    # declared now: it leaves the undeclared set, and the baseline is reported as stale
    assert R.undeclared_gates_report({"s": fm(gate())}, root, base) == ([], ["tools/check_x.py@commit"], None)


def test_a_baseline_without_the_key_says_so_rather_than_reporting_everything(tmp_path):
    root = tree(tmp_path, hook=WIRED_HOOK)
    base = tmp_path / "audit_baseline.json"
    base.write_text(json.dumps({"orphan_checks": []}))
    new, gone, note = R.undeclared_gates_report({}, root, base)
    assert new == [] and gone == [] and "--baseline update" in note


# ------------------------------------------------------------------------------- the real tree

def test_the_scan_sees_the_real_hooks_wiring():
    """ANTI-SILENT-PASS: a scan that finds nothing makes every declared gate fail and every
    reverse report empty. Require gates the hook is known to run."""
    w = R.wired_gates()
    for want in [("tools/check_cycle_reports.py", "commit"), ("tools/check_figure_captions.py", "commit"),
                 ("tools/check_report_figure_freshness.py", "commit"),
                 ("tools/check_workflow_state_offline.py", "commit")]:
        assert want in w, f"{want} missing from the wired set"


def test_the_committed_baseline_matches_the_tree():
    """The committed `undeclared_gates` is today's set; a change that wires a tool or declares a
    gate refreshes it (python3 tools/harness_query.py --audit --baseline update)."""
    new, gone, note = R.undeclared_gates_report(R.parsed_frontmatter(R.skills_on_disk()))
    if note:
        pytest.skip(note)
    assert (new, gone) == ([], []), f"new={new} resolved={gone}"
