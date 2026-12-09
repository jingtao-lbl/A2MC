"""The setup gate's scoring-calendar row (EcoSIM) and its knowledge-base coverage row (EcoSIM, PFLOTRAN and ATS).

visibility: public

WHAT IS UNDER TEST: `check_ecosim_calendar_and_kb` in tools/check_setup_ready.py, which turns two
checkers' output into rows of the Phase-0 readiness report:

  Scoring calendar  use_cases/EcoSIM_template/scripts/check_ecosim_validation_years.py   exit 0 PASS, 1 WARN (warnings do not
                                                              block), 2 FAIL (errors, or unreadable)
  Knowledge base    tools/check_ecosim_tested_params_in_kb.py exit 0 PASS; anything else FAIL
                                                              (Decision 5), naming each failing
                                                              parameter and its checks

The rows PARSE the checkers' text, so that text is a contract (feedback_exact_strings_are_contracts).
The first group feeds canned output; the last two tests run the REAL checkers and parse what they
print, so a change to either checker's wording fails here rather than emptying a row silently.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_setup_ready_ecosim_rows.py -p no:cacheprovider --basetemp=tmp/pytest_setup_ecosim_rows
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools.check_setup_ready import (  # noqa: E402
    CALENDAR_CHECK_TEMPLATE, FAIL, NA, PASS, WARN, calendar_check_path, check_ecosim_calendar_and_kb)

CAL, KB = "check_ecosim_validation_years.py", "check_ecosim_tested_params_in_kb.py"


def rows(outputs, model="ecosim"):
    """Run the row function with a fake runner: `outputs` maps a checker's file name to (rc, text)."""
    got = []

    def run(argv):
        return outputs[Path(argv[1]).name]
    check_ecosim_calendar_and_kb(lambda g, s, l, d="": got.append((g, s, d)), run, "py", model, "list.csv")
    return {g: (s, d) for g, s, d in got}


KB_CLEAN = (0, "EcoSIM KB coverage of 2 tested parameters, profile p at abc, checks S1: 2 clean, 0 failure(s)\n")


def test_a_clean_calendar_and_a_covered_list_pass():
    r = rows({CAL: (0, "scoring calendar matches the run.\n"), KB: KB_CLEAN})
    assert r["Scoring calendar"][0] == PASS and r["Knowledge base"][0] == PASS
    assert "2 clean" in r["Knowledge base"][1]


def test_calendar_warnings_do_not_block():
    r = rows({CAL: (1, "WARN   target `GPP` has no `start_year`\nWARN   another\n"), KB: KB_CLEAN})
    assert r["Scoring calendar"] == (WARN, "2 warning(s) — do not block Phase 0; run it directly to review")


def test_calendar_errors_and_an_unreadable_calendar_fail_with_the_reason():
    r = rows({CAL: (2, "ERROR  target `GPP` window_years starts 1995, which is inside the SPIN-UP\n"), KB: KB_CLEAN})
    assert r["Scoring calendar"][0] == FAIL and "inside the SPIN-UP" in r["Scoring calendar"][1]
    r = rows({CAL: (2, "ERROR  could not read `start_date` from any of: [...]\n"), KB: KB_CLEAN})
    assert r["Scoring calendar"][0] == FAIL and "could not read" in r["Scoring calendar"][1]


def test_a_failing_parameter_fails_the_row_and_is_named_with_its_checks():
    out = ("EcoSIM KB coverage of 3 tested parameters, profile p at abc, checks S1,G2,G3: 2 clean, 2 failure(s)\n"
           "  CNLF     G2 no `controls` edge to a Mechanism\n"
           "  CNLF     G3 no Output reachable within 3 directed hops (Category nodes excluded)\n")
    r = rows({CAL: (0, ""), KB: (1, out)})
    assert r["Knowledge base"] == (FAIL, "failing: CNLF (G2 G3)")


def test_a_coverage_check_that_could_not_run_fails_and_says_why():
    r = rows({CAL: (0, ""), KB: (2, "NOT CHECKED: no clone holds 32f5f8c9, the commit profile p describes.\n")})
    assert r["Knowledge base"][0] == FAIL and r["Knowledge base"][1].startswith("NOT CHECKED: no clone holds")


def test_a_model_with_no_coverage_tool_gets_not_applicable_rows():
    r = rows({}, model="fates")
    assert r["Scoring calendar"][0] == NA and r["Knowledge base"][0] == NA


@pytest.mark.parametrize("model,display", [("pflotran", "PFLOTRAN"), ("ats", "ATS")])
def test_a_deck_model_gets_its_own_coverage_row_and_no_calendar_row(model, display):
    tool = f"check_{model}_tested_params_in_kb.py"
    clean = (0, f"{display} KB coverage of 2 tested parameters, profile p, checks S1: 2 clean, 0 failure(s)\n")
    r = rows({tool: clean}, model=model)
    assert r["Scoring calendar"][0] == NA
    assert r["Knowledge base"][0] == PASS and "2 clean" in r["Knowledge base"][1]
    # a parameter whose name holds spaces is named whole, with its checks
    out = (f"{display} KB coverage of 2 tested parameters, profile p, checks S1,W1: 1 clean, 2 failure(s)\n"
           "  leaf on time W1 named on none of the 48 tracked wiki pages\n"
           "  surface_area S1 its graph node carries no deck address\n")
    r = rows({tool: (1, out)}, model=model)
    assert r["Knowledge base"] == (FAIL, "failing: leaf on time (W1), surface_area (S1)")
    r = rows({tool: (2, "NOT CHECKED: no parameter list at <unset>\n")}, model=model)
    assert r["Knowledge base"][0] == FAIL and r["Knowledge base"][1].startswith("NOT CHECKED")


def test_the_coverage_row_names_the_models_own_tool():
    seen = []

    def run(argv):
        seen.append(Path(argv[1]).name)
        return 0, "X KB coverage of 1 tested parameters ...: 1 clean, 0 failure(s)\n"
    for model in ("ecosim", "pflotran", "ats"):
        check_ecosim_calendar_and_kb(lambda g, s, l, d="": None, run, "py", model, "list.csv")
    assert [s for s in seen if "tested_params" in s] == [
        "check_ecosim_tested_params_in_kb.py", "check_pflotran_tested_params_in_kb.py",
        "check_ats_tested_params_in_kb.py"]


# ------------------------------------------------------------------------------ the real checkers' text

def real_run(env):
    def run(argv):
        p = subprocess.run([sys.executable, *argv[1:]], cwd=REPO, env=env, capture_output=True, text=True,
                           timeout=600)
        return p.returncode, p.stdout + p.stderr
    return run


def test_the_calendar_row_reads_the_real_checkers_errors(tmp_path):
    nml, tgt = tmp_path / "runfile.nml", tmp_path / "targets.yaml"
    nml.write_text("&ecosim\n start_date = '19900101000000'\n forc_periods = 2000, 2004, 2, 2000, 2009, 1\n/\n")
    tgt.write_text(yaml.safe_dump({"targets": {"GPP": {"start_year": 1990, "window_years": [1995, 2001]}}}))
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update(A2MC_ECOSIM_BASE_NAMELIST=str(nml), A2MC_VALIDATION_TARGETS=str(tgt), A2MC_VALIDATION_START_YEAR="1990")
    got = []
    check_ecosim_calendar_and_kb(lambda g, s, l, d="": got.append((g, s, d)),
                                 lambda argv: real_run(env)(argv) if CAL in argv[1] else (0, ""),
                                 "py", "ecosim", "")
    cal = next(r for r in got if r[0] == "Scoring calendar")
    assert cal[1] == FAIL and "inside the SPIN-UP" in cal[2], cal


def _ecosim_clone():
    from tools.kb_profile import find_checkout
    from tools.ecosim_param_source_map import active_ecosim_profile
    try:
        _prof, ms = active_ecosim_profile(REPO)
    except SystemExit:
        return None
    return find_checkout(ms)[0]


@pytest.mark.skipif(not _ecosim_clone(), reason="no clone holds the live EcoSIM profile's commit")
def test_the_coverage_row_reads_the_real_checkers_per_parameter_lines(tmp_path):
    pl = tmp_path / "params.csv"
    pl.write_text("name,lower,upper\nCHL4,0,1\n")        # in the plant file, read by no routine
    env = {k: v for k, v in os.environ.items() if k != "A2MC_MODEL_PATH"}
    got = []

    def run(argv):
        if KB in argv[1]:
            return real_run(env)([argv[0], argv[1], "--param-list", str(pl), "--only", "S1,G1"])
        return 0, ""
    check_ecosim_calendar_and_kb(lambda g, s, l, d="": got.append((g, s, d)), run, "py", "ecosim", str(pl))
    kb = next(r for r in got if r[0] == "Knowledge base")
    assert kb[1] == FAIL and kb[2].startswith("failing: CHL4 (S1"), kb


# ---- where the calendar checker is found: the case's own copy, else the EcoSIM template's ----

def test_the_template_checker_exists_where_the_setup_check_looks():
    assert (REPO / CALENDAR_CHECK_TEMPLATE).is_file()


def test_a_case_without_its_own_copy_runs_the_templates(tmp_path):
    (tmp_path / "scripts").mkdir()
    assert calendar_check_path(str(tmp_path)) == CALENDAR_CHECK_TEMPLATE
    assert calendar_check_path("") == CALENDAR_CHECK_TEMPLATE


def test_a_case_with_its_own_copy_runs_that_copy(tmp_path):
    own = tmp_path / "scripts" / "check_ecosim_validation_years.py"
    own.parent.mkdir()
    own.write_text("# the case's copy\n")
    assert calendar_check_path(str(tmp_path)) == str(own)
