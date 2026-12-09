"""The EcoSIM scoring-calendar check passes a matching calendar, refuses a wrong one, and exits 2 when it cannot run.

visibility: public

WHAT IS UNDER TEST: use_cases/EcoSIM_template/scripts/check_ecosim_validation_years.py, which compares a case's scoring calendar
(`$A2MC_VALIDATION_START_YEAR`, `start_year`, `window_years` in targets.yaml) with the calendar the
run namelist actually sets (`start_date`, `forc_periods`). Exit codes: 0 clean, 1 warnings only, 2
errors or the check could not run. The last is the point of this file's first test: a namelist with
no readable `start_date` used to exit 1, the warning code, so a gate reading the exit code would
have passed a calendar nobody could read.

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_ecosim_validation_years.py -p no:cacheprovider --basetemp=tmp/pytest_validation_years
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "use_cases/EcoSIM_template/scripts/check_ecosim_validation_years.py"
# One spin-up triplet then a production leg, from a 1990 start: 1990-1999 spin-up (2000-2004 x2),
# production 2000-2009.
NAMELIST = "&ecosim\n start_date = '19900101000000'\n forc_periods = 2000, 2004, 2, 2000, 2009, 1\n/\n"


def run(tmp, namelist=NAMELIST, targets=None, env_year="1990", write_targets=True):
    nml = tmp / "runfile.nml"
    if namelist is not None:
        nml.write_text(namelist)
    tgt = tmp / "targets.yaml"
    if write_targets:
        doc = {"targets": targets if targets is not None else
               {"GPP": {"start_year": 1990, "window_years": [2003, 2008]}}}
        tgt.write_text(yaml.safe_dump(doc))
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    if env_year is not None:
        env["A2MC_VALIDATION_START_YEAR"] = env_year
    args = [sys.executable, str(TOOL), "--namelist", str(nml)]
    if write_targets:
        args += ["--targets", str(tgt)]
    return subprocess.run(args, capture_output=True, text=True, env=env, timeout=60)


def test_a_calendar_that_matches_the_run_passes(tmp_path):
    r = run(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "PRODUCTION 2000-2009" in r.stdout


def test_an_unreadable_start_date_exits_2_not_the_warning_code(tmp_path):
    r = run(tmp_path, namelist="&ecosim\n forc_periods = 2000, 2009, 1\n/\n")
    assert r.returncode == 2, (r.returncode, r.stderr)
    assert "could not read `start_date`" in r.stderr


def test_no_namelist_at_all_exits_2(tmp_path):
    r = run(tmp_path, namelist=None)
    assert r.returncode == 2, (r.returncode, r.stderr)


def test_no_targets_file_exits_2(tmp_path):
    r = run(tmp_path, write_targets=False)
    assert r.returncode == 2, (r.returncode, r.stderr)
    assert "no targets file" in r.stderr


def test_the_env_year_naming_the_window_instead_of_the_run_is_an_error(tmp_path):
    r = run(tmp_path, env_year="2003")
    assert r.returncode == 2 and "is record 0's calendar year" in r.stdout


def test_a_window_inside_the_spin_up_is_an_error(tmp_path):
    r = run(tmp_path, targets={"GPP": {"start_year": 1990, "window_years": [1995, 2001]}})
    assert r.returncode == 2 and "inside the SPIN-UP" in r.stdout


def test_a_window_past_the_last_simulated_year_is_an_error(tmp_path):
    r = run(tmp_path, targets={"GPP": {"start_year": 1990, "window_years": [2005, 2012]}})
    assert r.returncode == 2 and "after the run's last" in r.stdout


def test_a_target_without_its_own_start_year_is_a_warning(tmp_path):
    r = run(tmp_path, targets={"GPP": {"window_years": [2003, 2008]}})
    assert r.returncode == 1 and "has no `start_year`" in r.stdout
