"""Two writers of a run ledger whose read-modify-write windows overlap must not lose an update.

visibility: public

`record_run_status.save()` rewrites the whole ledger from what `load()` read, so without a lock the
second of two overlapping writers silently drops the first one's change. Each test starts two
processes that read the ledger, pause, add a record and write it back, with their windows forced to
overlap; the locked pair must keep both records, and the unlocked pair (the negative control) shows
the race the lock exists for.
"""
import json
import subprocess
import sys
import textwrap
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

WRITER = textwrap.dedent("""
    import sys, time
    sys.path.insert(0, {repo!r})
    from tools import record_run_status as rrs
    case, name, lock = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
    if lock:
        rrs.lock_ledger(case, 3)
    data = rrs.load(case, 3)
    time.sleep(1.0)                       # hold the read-modify-write window open
    rrs.upsert(data, 3, name, status="submitted", job_id="1")
    rrs.save(case, 3, data)
""")


def _case(tmp_path):
    case = tmp_path / "use_cases" / "Model_Case"
    (case / "memory").mkdir(parents=True)
    return case


def _run_pair(case, lock):
    code = WRITER.format(repo=str(REPO))
    procs = [subprocess.Popen([sys.executable, "-c", code, str(case), name, "1" if lock else "0"])
             for name in ("first", "second")]
    assert all(p.wait(timeout=60) == 0 for p in procs)
    data = json.loads((case / "memory" / "run_records_r03.json").read_text())
    return sorted(r["case"] for r in data["records"])


def test_locked_writers_keep_both_records(tmp_path):
    assert _run_pair(_case(tmp_path), lock=True) == ["first", "second"]


def test_unlocked_writers_lose_one_record(tmp_path):
    """The negative control: without the lock the overlapping windows drop one update."""
    assert len(_run_pair(_case(tmp_path), lock=False)) == 1
