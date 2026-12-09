"""Pre-commit check 44 runs each model's tested-parameters check on a STAGED parameter list of that model, and only advises.

visibility: public

WHAT IS UNDER TEST: block (44) of .githooks/pre-commit, cut from the hook and run under the hook's
own `set -euo pipefail` with stand-ins (the method of tests/test_pre_commit_state_and_cycle_warnings.py):
`git diff` reports the staged paths, `git show :<path>` returns the INDEX copy, `pick_py` returns this
interpreter, and `run_tool` either prints canned output or records what it was given.

  gate        opens for use_cases/<EcoSIM|PFLOTRAN|ATS>_<case>/parameters/*param_list*.csv and
              nothing else, and runs that model's own tool
  index copy  the tool is given the staged content, not the file on disk, with A2MC_MODEL_PATH empty
  advisory    failing parameters (rc 1) and NOT CHECKED (rc 2) are printed; the commit proceeds

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pre_commit_tested_params_block.py -p no:cacheprovider --basetemp=tmp/pytest_precommit_44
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
STAGED_CSV = "name,pft,lower_bound,upper_bound\nCNLF,1,0.02,0.2\n"
LIST = "use_cases/EcoSIM_Fixture/parameters/ecosim_fixture_param_list_r01.csv"


def block44() -> str:
    lines = HOOK.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if re.match(r"^# \(44\)", l))
    body = lines[start:]
    nxt = next((i for i, l in enumerate(body[1:], 1) if re.match(r"^# \(\d+\)", l)), len(body))
    body = body[:nxt]
    while body and body[-1].strip() in ("", "exit 0"):     # the last block runs to the hook's own exit
        body.pop()
    return "\n".join(body)


MARK = REPO / "tmp" / ".test_precommit_44_called"


def called() -> bool:
    return MARK.exists()


def run(staged, canned=None, canned_rc=0, record=None):
    MARK.unlink(missing_ok=True)
    MARK.parent.mkdir(exist_ok=True)
    if record is not None:   # record the tool's arguments, its list's content and A2MC_MODEL_PATH
        tool = ('run_tool() { shift 2; echo "MODEL_PATH=[${A2MC_MODEL_PATH-unset}]" > %s; '
                'echo "ARGS=$*" >> %s; while [[ $# -gt 0 ]]; do if [[ $1 == --param-list ]]; then '
                'cat "$2" >> %s; fi; shift; done; return 0; }') % ((shlex.quote(str(record)),) * 3)
    else:
        tool = (f"run_tool() {{ touch {shlex.quote(str(MARK))}; printf '%s' {shlex.quote(canned or '')}; "
                f"return {int(canned_rc)}; }}")
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(REPO))}",
        f"STAGED={shlex.quote(chr(10).join(staged))}",
        'git() { if [[ "$1" == diff ]]; then printf "%s\\n" "$STAGED"; '
        f'elif [[ "$1" == show ]]; then printf %s {shlex.quote(STAGED_CSV)}; else command git "$@"; fi; }}',
        f"pick_py() {{ echo {shlex.quote(sys.executable)}; }}",
        "export A2MC_MODEL_PATH=/some/other/checkout",
        tool,
    ])
    return subprocess.run(["bash", "-c", prelude + "\n" + block44() + f"\necho {END}"], cwd=str(REPO),
                          capture_output=True, text=True)


def test_failing_parameters_are_printed_and_the_commit_proceeds():
    out = "EcoSIM KB coverage of 1 tested parameters ...: 0 clean, 1 failure(s)\n  CNLF     G2 no `controls` edge\n"
    r = run([LIST], canned=out, canned_rc=1)
    assert r.returncode == 0 and END in r.stdout, r.stderr
    assert "ADVISORY --   CNLF     G2" in r.stderr and "Not blocking" in r.stderr


def test_a_check_that_could_not_run_says_why_and_the_commit_proceeds():
    r = run([LIST], canned="NOT CHECKED: no clone holds 32f5f8c9\n", canned_rc=2)
    assert r.returncode == 0 and END in r.stdout
    assert "could not run (rc=2)" in r.stderr and "NOT CHECKED: no clone holds" in r.stderr


def test_a_clean_list_is_silent():
    r = run([LIST], canned="EcoSIM KB coverage ...: 1 clean, 0 failure(s)\n", canned_rc=0)
    assert r.returncode == 0 and END in r.stdout
    assert called() and "ADVISORY" not in r.stderr


def test_the_gate_opens_only_for_an_adapter_case_parameter_list():
    for other in ("use_cases/EcoSIM_Fixture/parameters/parameter_list_template.csv",
                  "use_cases/ELM-FATES_Fixture/parameters/fates_fixture_param_list.csv",
                  "use_cases/PFLOTRAN_Fixture/validation/targets.yaml",
                  "models/ats/reference_bounds/ats_fixture_param_list.csv",
                  "use_cases/EcoSIM_Fixture/validation/targets.yaml"):
        r = run([other], canned="x", canned_rc=1)
        assert r.returncode == 0 and END in r.stdout and not called(), other
    r = run(["README.md", LIST], canned="x", canned_rc=0)
    assert called()


def test_each_models_list_runs_that_models_own_tool(tmp_path):
    for prefix, model in (("EcoSIM", "ecosim"), ("PFLOTRAN", "pflotran"), ("ATS", "ats")):
        rec = tmp_path / f"{model}.txt"
        staged = f"use_cases/{prefix}_Fixture/parameters/{model}_fixture_param_list_r01.csv"
        r = run([staged], record=rec)
        assert r.returncode == 0 and END in r.stdout, r.stderr
        got = rec.read_text()
        assert "--only S1,G1,G2,G3,K1,W1" in got and "MODEL_PATH=[]" in got, got
    # the tool's own path is an argument the hook hands run_tool and record() drops, so read
    # it from the hook text: one tool per model, each path written out
    for model in ("ecosim", "pflotran", "ats"):
        assert f'{model})' in block44() and f'tools/check_{model}_tested_params_in_kb.py' in block44(), model
        assert (REPO / "tools" / f"check_{model}_tested_params_in_kb.py").is_file(), model


def test_a_deck_models_failing_parameter_is_printed_and_the_commit_proceeds():
    out = ("ATS KB coverage of 2 tested parameters, profile p, checks S1,G1: 1 clean, 1 failure(s)\n"
           "  leaf on time W1 named on none of the 48 tracked wiki pages\n")
    r = run(["use_cases/ATS_Fixture/parameters/ats_fixture_param_list.csv"], canned=out, canned_rc=1)
    assert r.returncode == 0 and END in r.stdout, r.stderr
    assert "ADVISORY --   leaf on time W1" in r.stderr and "Not blocking" in r.stderr


def test_the_tool_gets_the_staged_copy_and_no_model_path(tmp_path):
    rec = tmp_path / "record.txt"
    r = run([LIST], record=rec)
    assert r.returncode == 0 and END in r.stdout, r.stderr
    got = rec.read_text()
    assert "MODEL_PATH=[]" in got, got                      # cleared, not the sourced case's checkout
    assert "--only S1,G1,G2,G3,K1,W1" in got and "tmp/.precommit_param_lists/" in got
    assert STAGED_CSV in got                                 # the index copy, written for the tool
