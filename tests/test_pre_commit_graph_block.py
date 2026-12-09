"""Pre-commit check 27 tells a graph that cannot be BUILT apart from one that is merely stale.

visibility: public

WHAT IS UNDER TEST: block (27) of .githooks/pre-commit, cut from the hook and run under the hook's own
`set -euo pipefail` with stand-ins: `git diff` reports a staged SKILL.md, `pick_py` returns this
interpreter, and ROOT points at a scratch folder whose tools/ holds stand-ins for the two graph
generators and tools/harness_query.py, each printing a chosen text and exiting with a chosen code.

  exit 0   the graphs are current: the block prints nothing
  exit 1   a graph is stale: the block says "out of date" and how to regenerate
  exit 2   a graph cannot be built (two kinds of node share a name): the block prints the
           generator's own reason, and the audit's NAME COLLISION line survives its output filter

The block's second half runs tools/generate_config_graph.py --check when a configuration-graph input
is staged, or a staged code line names A2MC_; a stand-in prints a chosen text and code here too:

  exit 0                          current: nothing printed
  exit 1 with "OUT OF DATE"       stale: "the configuration graph is out of date" and how to regenerate
  exit 1 without it (a crash)     "could not build the configuration graph", never "out of date"

The block is advisory, so the commit proceeds in every case. Every rule has a case that must FAIL
beside the one that passes (feedback_a_check_that_cannot_fail): the exit-2 case fails on a block
that hides the generator's output and always says "out of date".

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_graph_block.py -p no:cacheprovider --basetemp=tmp/pytest_precommit_27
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
CLASH = "  'x' is an artifact (harness_data.yaml artifacts) and also a skill (.claude/skills/x/SKILL.md)"


def block27() -> str:
    lines = HOOK.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^# \(27\)", l))
    end = next(i for i, l in enumerate(lines[start + 1:], start + 1) if re.match(r"^# \(\d+\)", l))
    return "\n".join(lines[start:end])


def stand_in(path: Path, out: str, rc: int, overview: tuple | None = None):
    body = f"import sys\nout, rc = {out!r}, {rc}\n"
    if overview:
        body += f"if '--overview' in sys.argv:\n    out, rc = {overview[0]!r}, {overview[1]}\n"
    path.write_text(body + "print(out)\nsys.exit(rc)\n")


def run(tmp: Path, harness=("up to date", 0), audit=("  harness audit: no new structural gap", 0),
        names=".claude/skills/x/SKILL.md", content="", config=("", 0)):
    """`names` is what `git diff --name-only` reports, `content` what `git diff -U0` reports."""
    (tmp / "tools").mkdir(exist_ok=True)
    (tmp / "docs" / "a2mc_graph").mkdir(parents=True, exist_ok=True)
    (tmp / "docs" / "a2mc_graph" / "audit_baseline.json").write_text("{}")
    stand_in(tmp / "tools" / "generate_skill_graph.py", "up to date", 0)
    stand_in(tmp / "tools" / "generate_harness_graph.py", harness[0], harness[1], overview=("up to date", 0))
    stand_in(tmp / "tools" / "harness_query.py", audit[0], audit[1])
    stand_in(tmp / "tools" / "generate_config_graph.py", config[0], config[1])
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(tmp))}",
        f"NAMES={shlex.quote(names)}; CONTENT={shlex.quote(content)}",
        'git() { if [[ "$*" == *-U0* ]]; then printf \'%s\\n\' "$CONTENT"; else printf \'%s\\n\' "$NAMES"; fi; }',
        f"pick_py() {{ echo {shlex.quote(sys.executable)}; }}",
        'run_tool() { "$1" "$2" "${@:3}"; }',
    ])
    return subprocess.run(["bash", "-c", prelude + "\n" + block27() + f"\necho {END}"],
                          capture_output=True, text=True, timeout=60)


def test_current_graphs_print_nothing(tmp_path):
    r = run(tmp_path)
    assert r.returncode == 0 and END in r.stdout and "ADVISORY" not in r.stderr, r.stderr


def test_a_stale_graph_says_out_of_date(tmp_path):
    r = run(tmp_path, harness=("  OUT OF DATE", 1))
    assert r.returncode == 0 and END in r.stdout
    assert "generate_harness_graph  is out of date with this change" in r.stderr


def test_a_graph_that_cannot_be_built_prints_the_generators_reason(tmp_path):
    r = run(tmp_path,
            harness=("NAME COLLISION -- two kinds of node share a name:\n" + CLASH, 2),
            audit=("harness_query: NAME COLLISION -- no answer is given\n" + CLASH, 2))
    assert r.returncode == 0 and END in r.stdout
    assert "ADVISORY -- NAME COLLISION" in r.stderr and CLASH.strip() in r.stderr
    assert "out of date" not in r.stderr                     # not mistaken for a stale graph
    assert "ADVISORY -- harness_query: NAME COLLISION" in r.stderr   # survives the audit's filter


# ------------------------------------------------------------ the configuration graphs (second half)

STALE = "  OUT OF DATE: docs/a2mc_graph/config_graph.json -- run: python tools/generate_config_graph.py"


def test_a_skill_change_alone_does_not_run_the_configuration_graph(tmp_path):
    """CONTROL: the stand-in would report stale; neither trigger fires, so nothing is said."""
    r = run(tmp_path, config=(STALE, 1))
    assert r.returncode == 0 and END in r.stdout and "configuration graph" not in r.stderr, r.stderr


def test_a_staged_input_with_a_current_graph_prints_nothing(tmp_path):
    r = run(tmp_path, names="models/ats/spec.py", config=("", 0))
    assert r.returncode == 0 and END in r.stdout and "configuration graph" not in r.stderr, r.stderr


def test_a_staged_input_with_a_stale_graph_says_so(tmp_path):
    r = run(tmp_path, names="docs/a2mc_graph/config_data.yaml", config=(STALE, 1))
    assert r.returncode == 0 and END in r.stdout
    assert "the configuration graph is out of date with this change" in r.stderr
    assert "tools/generate_config_graph.py" in r.stderr and "could not build" not in r.stderr


def test_a_code_line_naming_a2mc_triggers_it(tmp_path):
    """The content trigger: a staged code line that sets or reads a variable, at no listed path."""
    r = run(tmp_path, names="models/ats/backend.py", content='+    x = config.get("A2MC_ATS_NEW")', config=(STALE, 1))
    assert "the configuration graph is out of date with this change" in r.stderr
    r = run(tmp_path, names="models/ats/backend.py", content="+    x = 1", config=(STALE, 1))
    assert "configuration graph" not in r.stderr, r.stderr      # CONTROL: no A2MC_ on the line


def test_a_crash_is_not_reported_as_out_of_date(tmp_path):
    r = run(tmp_path, names="models/ats/spec.py", config=("SyntaxError: future feature annotations is not defined", 1))
    assert r.returncode == 0 and END in r.stdout
    assert "could not build the configuration graph (rc=1)" in r.stderr and "SyntaxError" in r.stderr
    assert "out of date" not in r.stderr
