"""`record_run_status.py settle` writes the ledger only when a record changed.

visibility: public

A watcher's end hook runs `settle` when its job ends, often after the run was already settled by
hand. Rewriting the file then changes nothing but `_last_updated`, which leaves the case's ledger
dirty in git after every such run. The tests run the real `cmd_settle` with the scheduler query
stubbed, and assert both directions: a settle with nothing to settle leaves the file byte-identical,
and a settle whose only change is the silent submitted -> running promotion (no report line) still
writes it, so the guard is on the content rather than on the report.
"""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools import record_run_status as rrs  # noqa: E402


def _ledger(tmp_path, status):
    case = tmp_path / "use_cases" / "Model_Case"
    (case / "memory").mkdir(parents=True)
    data = rrs.load(str(case), 3)
    rrs.upsert(data, 3, "run_a", status=status, job_id="42")
    rrs.save(str(case), 3, data)
    # Backdate the stamp: `_last_updated` has one-second resolution, so a rewrite in the same second
    # as this save would leave the bytes identical and let the always-save code pass the first test.
    path = rrs.store_path(str(case), 3)
    path.write_text(path.read_text().replace(data["_last_updated"], "2000-01-01T00:00:00"))
    return case, path


def _settle(case, monkeypatch, state):
    monkeypatch.setattr(rrs, "_job_states", lambda ids: {str(i): state for i in ids})
    return rrs.cmd_settle(argparse.Namespace(case_dir=str(case), round=3, model="ecosim", job_id=None))


def test_a_settle_with_nothing_to_settle_leaves_the_file_alone(tmp_path, monkeypatch):
    case, path = _ledger(tmp_path, "completed")          # already settled: settle has nothing to do
    before = path.read_bytes()
    assert _settle(case, monkeypatch, "COMPLETED") == 0
    assert path.read_bytes() == before


def test_a_silent_promotion_is_still_written(tmp_path, monkeypatch):
    case, path = _ledger(tmp_path, "submitted")          # ACTIVE in the scheduler: submitted -> running
    assert _settle(case, monkeypatch, "ACTIVE") == 0
    rec = next(r for r in rrs.load(str(case), 3)["records"] if r["case"] == "run_a")
    assert rec["status"] == "running"
