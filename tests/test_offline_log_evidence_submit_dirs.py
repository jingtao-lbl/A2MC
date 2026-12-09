"""The offline log evidence checker reads a Phase 5 stem's job scripts wherever the submission gate accepts them.

visibility: public

The submission gate (`.claude/hooks/require-run-skill-before-submit.py`) accepts a stem's job scripts in
`submit_scripts/` or in `run_tracking/submit_scripts/`, and three layouts are in use inside them:
`<case>_submit.sh`, `<case>.submit.sh`, and one folder per case holding `submit.sh`. The checker read only
`submit_scripts/` and only the two file layouts, so:
  - a stem archiving under `run_tracking/submit_scripts/` was warned that its scripts were absent;
  - a stem archiving one folder per case yielded no case names, so the run-ledger cross-check, which reports
    a submitted case missing from `memory/run_records_r{RR}.json`, passed without reading anything.
Each test below names a way the check must fire or must not ([[feedback_a_check_that_cannot_fail]]); the
ones marked FIX fail on the checker before this change. NEGATIVE CONTROL in each ledger test: the same
archive with the case missing from the ledger is reported.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_offline_log_evidence_submit_dirs.py -v

Author: Jing Tao with Claude on Perlmutter
"""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import check_offline_log_evidence as cole  # noqa: E402

STEM = "20261205k_phase5_testing_r01_c06_x"
ABSENT = "phase 5 ran hand-designed variants"
MISSING = "absent from memory/run_records_r01.json"


def _case(tmp_path):
    case = tmp_path / "use_cases" / "Model_Case"
    log = case / "memory" / "logs" / f"{STEM}.md"
    log.parent.mkdir(parents=True)
    log.write_text("# phase 5\n")
    return case, log


def _archive(case, where, layout, names=("J0", "J1")):
    """Write one job script per case name into `where` (a path under the stem folder) in `layout`."""
    d = case / "memory" / "phase_results" / STEM / where
    d.mkdir(parents=True, exist_ok=True)
    for n in names:
        if layout == "folder":
            (d / n).mkdir()
            (d / n / "submit.sh").write_text("#!/bin/bash\n")
        else:
            (d / f"{n}{layout}").write_text("#!/bin/bash\n")


def _ledger(case, names):
    (case / "memory" / "run_records_r01.json").write_text(
        json.dumps({"records": [{"case": n, "run_root": "/x"} for n in names]}) + "\n")


def _warnings(log):
    return cole.check_log(log, REPO)[1]


def test_no_archive_anywhere_is_reported(tmp_path):
    """The rule itself still fires: nothing archived in either place."""
    case, log = _case(tmp_path)
    assert any(ABSENT in w for w in _warnings(log))


def test_an_archive_under_run_tracking_counts(tmp_path):
    """FIX. Scripts archived only under run_tracking/submit_scripts/ are not absent."""
    case, log = _case(tmp_path)
    _archive(case, "run_tracking/submit_scripts", "_submit.sh")
    _ledger(case, ["J0", "J1"])
    assert not any(ABSENT in w for w in _warnings(log))


def test_an_empty_run_tracking_archive_is_still_reported(tmp_path):
    """A folder created and never filled is not an archive, in either place."""
    case, log = _case(tmp_path)
    (case / "memory" / "phase_results" / STEM / "run_tracking" / "submit_scripts").mkdir(parents=True)
    assert any(ABSENT in w for w in _warnings(log))


@pytest.mark.parametrize("where", ["submit_scripts", "run_tracking/submit_scripts"])
def test_one_folder_per_case_is_read_against_the_ledger(tmp_path, where):
    """FIX. A `<case>/submit.sh` archive names its cases, so a case missing from the ledger is reported.
    Before the change it named none and the cross-check passed without reading anything."""
    case, log = _case(tmp_path)
    _archive(case, where, "folder")
    _ledger(case, ["J0"])                                      # J1 missing: negative control
    assert any(MISSING in w and "J1" in w for w in _warnings(log))
    _ledger(case, ["J0", "J1"])
    assert not any(MISSING in w for w in _warnings(log))


@pytest.mark.parametrize("layout", ["_submit.sh", ".submit.sh"])
def test_the_file_layouts_are_still_read(tmp_path, layout):
    """The two file layouts the checker always read keep working, in the original place."""
    case, log = _case(tmp_path)
    _archive(case, "submit_scripts", layout)
    _ledger(case, ["J0"])
    assert any(MISSING in w and "J1" in w for w in _warnings(log))
    _ledger(case, ["J0", "J1"])
    assert not any(MISSING in w for w in _warnings(log))


def test_both_archives_are_read_together(tmp_path):
    """FIX. A stem with cases in both places has every case checked, not only those of the first place."""
    case, log = _case(tmp_path)
    _archive(case, "submit_scripts", "_submit.sh", names=("J0",))
    _archive(case, "run_tracking/submit_scripts", "folder", names=("J1",))
    _ledger(case, ["J0"])
    assert any(MISSING in w and "J1" in w for w in _warnings(log))
    _ledger(case, ["J0", "J1"])
    assert not any(MISSING in w for w in _warnings(log))
