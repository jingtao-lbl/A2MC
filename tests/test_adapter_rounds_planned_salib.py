"""The adapter round-record check and the SALib problem file Phase 0 writes.

visibility: public

A round whose status is `planned` has not been sampled, so its SALib problem file does not exist
yet: the check must report that and pass, or the readiness gate that runs before Phase 0 cannot
pass for a new case. Once the round is in progress the same absence must fail.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_adapter_rounds_planned_salib.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent


def _run(tmp_path, status, with_salib):
    case = tmp_path / "use_cases" / "Model_Case"
    (case / "config").mkdir(parents=True)
    plist = case / "list.csv"
    plist.write_text("name,pft,lower_bound,upper_bound\na,1,0,1\nb,,0,1\n")
    salib = case / "salib.txt"
    if with_salib:
        salib.write_text("x\n")
    targets = case / "targets.yaml"
    targets.write_text("targets: {}\n")
    rnd = {"parameters": 2, "trajectories": 3, "ensembles": 9, "sampling_scheme": "morris", "status": status,
           "paths": {"ensemble_name": "E", "case_name_pattern": "c{N}", "param_list": str(plist), "salib_problem": str(salib)},
           "validation_targets_file": str(targets)}
    (case / "config" / "calibration_rounds.yaml").write_text(yaml.safe_dump({"rounds": {1: rnd}}))
    env = dict(os.environ, A2MC_USE_CASE_DIR=str(case), A2MC_PARAM_LIST_FILE=str(plist), A2MC_SALIB_PROBLEM_FILE=str(salib),
               A2MC_N_TRAJECTORIES="3", A2MC_SAMPLING_SCHEME="morris", A2MC_ENSEMBLE_NAME="E", A2MC_CASE_NAME_PATTERN="c{N}")
    for k in ("A2MC_N_SAMPLES", "A2MC_CALIBRATION_ROUND"):
        env.pop(k, None)
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "check_adapter_calibration_rounds.py"), "--round", "1"],
                       env=env, capture_output=True, text=True, cwd=str(REPO))
    return r.returncode, r.stdout + r.stderr


def test_a_planned_round_passes_without_the_sampling_file_and_says_so(tmp_path):
    rc, out = _run(tmp_path, "planned", with_salib=False)
    assert rc == 0, out
    assert "salib_problem: not written yet" in out


@pytest.mark.parametrize("status", ["in_progress", "complete"])
def test_a_round_past_planning_fails_without_the_sampling_file(tmp_path, status):
    rc, out = _run(tmp_path, status, with_salib=False)
    assert rc == 1 and "[FAIL] salib_problem exists" in out


def test_a_round_with_the_file_passes_at_any_status(tmp_path):
    for status in ("planned", "in_progress"):
        rc, out = _run(tmp_path / status, status, with_salib=True)
        assert rc == 0 and "not written yet" not in out, out
