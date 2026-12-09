"""`tools/round_binary.py` and its use in `tools/submit_run.py`: a run must be on the round's CURRENT binary.

visibility: public

A Phase-5 run is staged by copying its base, so it inherits the base's binary; without this check
a verified fix can sit beside a running round for as long as nobody decides. Each test below is a
shape the check must catch, plus positive controls it must pass
(`feedback_a_check_that_cannot_fail`). Account:
`memory/dev_logs_adapterkit/20261020g_A_Verified_Fix_Sat_Unadopted_For_Six_Cycles.md`.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import round_binary as rb  # noqa: E402
from tools import submit_run  # noqa: E402

OLD, NEW = "build_archive/fix-old_aaaa1111/model.x", "build_archive/fix-new_bbbb2222/model.x"


def _case(tmp_path, adoption=None, adopted_from=6):
    case = tmp_path / "use_cases" / "Model_Case"
    (case / "config").mkdir(parents=True)
    (case / "memory").mkdir()
    row = dict(id="the-fix", commit="bbbb2222", affects_science=True, v0_at_equality="PASS - identical")
    if adoption is not None:
        row["adoption"] = adoption
    rb2 = dict(commit="aaaa1111", archived_build=OLD, sha256_prefix="aa", runtime_switches="guard=.true.")
    if adopted_from is not None:
        rb2["adoptions"] = [dict(from_cycle=adopted_from, commit="bbbb2222", archived_build=NEW,
                                 sha256_prefix="bb", runtime_switches="guard=.true. to_nk=.true.")]
    doc = {"model_change_ledger": {"round_binaries": {2: rb2}, "changes": [row]}}
    (case / "config" / "calibration_rounds.yaml").write_text(yaml.safe_dump(doc))
    return case


def _run(tmp_path, archive, switches):
    d = tmp_path / "run"
    d.mkdir(exist_ok=True)
    (d / "submit.sh").write_text(f"#!/bin/bash\nEXE=/x/{archive}\n")
    (d / "runfile.nml").write_text("&ecosim\n" + "".join(f"    {k} = {v}\n" for k, v in switches.items()) + "/\n")
    return d


def test_the_current_binary_follows_the_adoptions_by_cycle(tmp_path):
    case = _case(tmp_path, adoption={"status": "adopted", "round": 2, "from_cycle": 6})
    assert rb.archive_name(rb.current_binary(case, 2, 5)["archived_build"]) == "fix-old_aaaa1111"
    assert rb.archive_name(rb.current_binary(case, 2, 6)["archived_build"]) == "fix-new_bbbb2222"


def test_a_run_bound_to_the_older_archive_after_adoption_is_refused(tmp_path):
    """The measured gap: a copy of the base carries the old binary into a cycle that runs the new one."""
    case = _case(tmp_path, adoption={"status": "adopted", "round": 2, "from_cycle": 6})
    d = _run(tmp_path, OLD, {"guard": ".true.", "to_nk": ".true."})
    problems, _ = rb.check_run(case, 2, 6, script=d / "submit.sh", run_dir=d, ancestry=lambda *a: True)
    assert any("bound to fix-old_aaaa1111" in p for p in problems)


def test_a_runtime_switch_missing_from_the_namelist_is_refused(tmp_path):
    case = _case(tmp_path, adoption={"status": "adopted", "round": 2, "from_cycle": 6})
    d = _run(tmp_path, NEW, {"guard": ".true."})
    problems, _ = rb.check_run(case, 2, 6, script=d / "submit.sh", run_dir=d, ancestry=lambda *a: True)
    assert any("does not set to_nk" in p for p in problems)


def test_a_run_on_the_current_binary_with_its_switches_passes(tmp_path):
    """The positive control: nothing wrong, nothing reported."""
    case = _case(tmp_path, adoption={"status": "adopted", "round": 2, "from_cycle": 6})
    d = _run(tmp_path, NEW, {"guard": ".true.", "to_nk": "T"})
    problems, _ = rb.check_run(case, 2, 6, script=d / "submit.sh", run_dir=d, ancestry=lambda *a: True)
    assert problems == []


def test_a_verified_change_the_binary_lacks_with_no_decision_is_refused(tmp_path):
    """The gap itself: the fix is verified, not in the round's binary, and nobody has decided."""
    case = _case(tmp_path, adoption=None, adopted_from=None)
    d = _run(tmp_path, OLD, {"guard": ".true."})
    problems, _ = rb.check_run(case, 2, 5, script=d / "submit.sh", run_dir=d, ancestry=lambda *a: False)
    assert any("no adoption decision" in p for p in problems)


def test_a_change_the_binary_already_contains_needs_no_decision(tmp_path):
    case = _case(tmp_path, adoption=None, adopted_from=None)
    d = _run(tmp_path, OLD, {"guard": ".true."})
    problems, _ = rb.check_run(case, 2, 5, script=d / "submit.sh", run_dir=d, ancestry=lambda *a: True)
    assert problems == []


def test_a_pending_decision_is_reported_and_does_not_block(tmp_path):
    case = _case(tmp_path, adoption={"status": "pending", "asked": "2026-10-20", "question": "adopt it?"},
                 adopted_from=None)
    d = _run(tmp_path, OLD, {"guard": ".true."})
    problems, notes = rb.check_run(case, 2, 5, script=d / "submit.sh", run_dir=d, ancestry=lambda *a: False)
    assert problems == [] and any("asked 2026-10-20" in n for n in notes)


def test_submit_run_refuses_the_old_binary_and_accepts_a_stated_override(tmp_path, monkeypatch):
    case = _case(tmp_path, adoption={"status": "adopted", "round": 2, "from_cycle": 6})
    d = _run(tmp_path, OLD, {"guard": ".true.", "to_nk": ".true."})
    monkeypatch.setattr(rb, "is_ancestor", lambda *a: True)
    base = ["--case-dir", str(case), "--round", "2", "--cycle", "6", "--case", "x", "--purpose", "p",
            "--differences", "d", "--binary", "/x/" + OLD, "--run-dir", str(d), "--dry-run"]
    assert submit_run.main(base + ["--", str(d / "submit.sh")]) == 2
    assert submit_run.main(base + ["--binary-override", "a probe on an instrumented binary",
                                   "--", str(d / "submit.sh")]) == 0
