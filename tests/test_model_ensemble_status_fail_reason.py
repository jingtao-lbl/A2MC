"""`tools/model_ensemble_status._fail_reason` returns the run's own stop message, not an echoed comment.

visibility: public

EcoSIM echoes its namelist near the top of the job log, and a namelist comment can name the very
abort it guards against (`! ... abort (C_BALANCE_ENDRUN) ...`). The first-match scan returned that
comment as the failure reason, and `tools/record_run_status.py settle` wrote it into the run ledger.

Written failure-first (`feedback_a_check_that_cannot_fail`): both tests fail against the
first-match version.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("_mes", ROOT / "tools" / "model_ensemble_status.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MES = _mod()


def test_echoed_namelist_comment_is_not_the_reason(tmp_path):
    (tmp_path / "slurm_1.err").write_text("CHECK_VAR: variable DRYDEPOC is not on initial dataset\n")
    (tmp_path / "slurm_1.out").write_text(
        "&ecosys\n"
        "    ! that kill the stand. Without it those cases abort (C_BALANCE_ENDRUN) rather than\n"
        "    guard_floor_dying_stand = .true.\n"
        "/\n"
        "CONVERGENCE FOR WATER UPTAKE NOT ACHIEVED ON   1998 174   3   1\n"
        " ENDRUN:C balance error test failure in PlantBalMod.F90 at line 815\n")
    assert MES._fail_reason(tmp_path).startswith("ENDRUN:C balance error test failure")


def test_last_match_wins_within_a_file(tmp_path):
    (tmp_path / "slurm_1.out").write_text(
        "Variable not found: optional_input (read continues)\n"
        "... many timesteps ...\n"
        "srun: error: nid001: task 0: Killed\n")
    assert MES._fail_reason(tmp_path) == "srun: error: nid001: task 0: Killed"


def test_a_variable_name_containing_oom_is_not_a_failure(tmp_path):
    (tmp_path / "slurm_1.out").write_text(
        "          20  CumDryDepoOM_col                                                           1  I\n"
        "slurmstepd: error: Detected 1 oom_kill event; some of the step tasks have been OOM Killed.\n")
    assert MES._fail_reason(tmp_path).startswith("slurmstepd: error: Detected 1 oom_kill event")
    (tmp_path / "slurm_1.out").write_text("          20  CumDryDepoOM_col        1  I\n")
    assert MES._fail_reason(tmp_path) == ""


def test_no_match_is_empty(tmp_path):
    (tmp_path / "slurm_1.out").write_text("all good\n")
    assert MES._fail_reason(tmp_path) == ""
