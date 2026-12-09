"""The offline log evidence checker checks EVERY path it is given, not only the first.

visibility: public

A checker that reads only its first argument passes a multi-file call however broken the later files are.
These tests give it a clean log followed by a log with a dead artifact pointer: the call must fail. The
account of the defect: memory/dev_logs_adapterkit/20261128b_The_Offline_Log_Evidence_Checker_Reads_Every_Path_It_Is_Given.md. NEGATIVE CONTROL: the same call with the clean log alone passes, so the failure comes from the
second log being read.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_offline_log_evidence_multiple_paths.py -v

Author: Jing Tao with Claude on Perlmutter
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import check_offline_log_evidence as cole  # noqa: E402


def _case(tmp_path):
    logs = tmp_path / "use_cases" / "Model_Case" / "memory" / "logs"
    logs.mkdir(parents=True)
    clean = logs / "20261128a_phase2_screening_r01_clean.md"
    clean.write_text("# A clean phase-2 log\n\nNo artifact cited.\n")
    broken = logs / "20261128b_phase2_screening_r01_broken.md"
    broken.write_text("# A phase-2 log with a dead pointer\n\nSee `phase_results/20261128b_phase2_screening_r01_gone/`.\n")
    return clean, broken


def test_every_path_is_checked(tmp_path, capsys):
    clean, broken = _case(tmp_path)
    assert cole.main([str(clean)]) == 0                       # negative control: the clean log alone passes
    assert cole.main([str(clean), str(broken)]) == 1          # the second path is read, and its dead pointer fails
    assert "dead artifact" in capsys.readouterr().out


def test_a_missing_path_anywhere_fails(tmp_path):
    clean, _ = _case(tmp_path)
    assert cole.main([str(clean), str(clean.parent / "no_such_log.md")]) == 1


def test_a_submission_row_registers_the_cases_under_its_prefix(tmp_path):
    """A Phase-5 submission recorded as ONE ledger row (`--run-root` with `case_prefix`) registers every case
    under that prefix. NEGATIVE CONTROL: the same cases with no covering row are reported missing."""
    stem = "20261128d_phase5_testing_r01_c00_arms"
    case = tmp_path / "use_cases" / "Model_Case"
    sub = case / "memory" / "phase_results" / stem / "submit_scripts"
    sub.mkdir(parents=True)
    for v in ("V0", "V1"):
        (sub / f"r01c00_{v}.submit.sh").write_text("#!/bin/bash\n")
    log = case / "memory" / "logs" / f"{stem}.md"
    log.parent.mkdir(parents=True)
    log.write_text("# phase 5\n")
    ledger = case / "memory" / "run_records_r01.json"
    ledger.write_text('{"records": [{"case": "other_row", "run_root": "/x"}]}\n')
    _, warn = cole.check_log(log, REPO)
    assert any("absent from memory/run_records_r01.json" in w for w in warn)        # negative control
    ledger.write_text('{"records": [{"case": "R1_c00_arms", "run_root": "/x", "case_prefix": "r01c00_V"}]}\n')
    _, warn = cole.check_log(log, REPO)
    assert not any("absent from memory/run_records_r01.json" in w for w in warn)
