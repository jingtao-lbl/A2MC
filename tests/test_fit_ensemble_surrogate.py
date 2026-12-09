"""Tests for ``scripts/fit_ensemble_surrogate.py`` — ensemble to fitted surrogate.

This script is the join between two files that nothing else cross-checks: the design matrix and
the extracted Y matrix. Getting that join wrong does not raise anywhere downstream — it trains
each target on another case's inputs and every later index is confidently wrong — so the tests
here are mostly about the ways it must REFUSE ([[feedback_a_check_that_cannot_fail]]).
"""
import csv
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.fit_ensemble_surrogate import (align_to_matrix,  # noqa: E402
                                            load_y_csv,
                                            resolve_bakeoff_learners)


def _write_y(path: Path, rows, targets=("t1", "t2")):
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["case", "status", *targets])
        w.writeheader()
        w.writerows(rows)
    return path


NONE = {"collapse": {"rule": "none"}}
RULE = {"collapse": {"state": "plant_C_end", "condition": "<=", "value": 0.0, "meaning": "the stand died",
                     "evidence": "x.png", "approved": "2026-10-30", "min_collapsed_runs": 1}}


def test_a_crashed_run_is_refused_with_its_route_and_trains_nothing(tmp_path):
    """The PI's rule (2026-10-30): a crash is fixed and rerun; it is not a 'not viable' example."""
    p = _write_y(tmp_path / "y.csv", [
        {"case": 1, "status": "COMPLETED", "t1": "1.0", "t2": "2.0"},
        {"case": 2, "status": "FAILED", "t1": "nan", "t2": "nan"},
        {"case": 3, "status": "TIMEOUT", "t1": "nan", "t2": "nan"},
    ])
    with pytest.raises(SystemExit) as e:
        load_y_csv(p, NONE)
    msg = str(e.value)
    assert "2 run(s)" in msg and "1 crash (cases 2)" in msg and "1 incomplete (cases 3)" in msg
    assert "model-evolution" in msg and "restart-adapter-ensemble" in msg


def test_a_completed_run_that_collapsed_is_labelled_collapsed_and_its_state_is_not_a_target(tmp_path):
    p = _write_y(tmp_path / "y.csv", [
        {"case": 1, "status": "COMPLETED", "t1": "1.0", "t2": "2.0", "plant_C_end": "120.5"},
        {"case": 2, "status": "COMPLETED", "t1": "0.1", "t2": "0.0", "plant_C_end": "0.0"},
        {"case": 3, "status": "COMPLETED", "t1": "3.0", "t2": "4.0", "plant_C_end": "88.0"},
    ], targets=("t1", "t2", "plant_C_end"))
    cases, targets, Y, valid, lab = load_y_csv(p, RULE)
    assert targets == ["t1", "t2"] and valid.tolist() == [True, False, True]
    assert lab["counts"] == {"valid": 2, "collapsed": 1, "unresolved": 0}


def test_a_case_declaring_none_labels_every_finished_run_valid(tmp_path):
    p = _write_y(tmp_path / "y.csv", [
        {"case": 1, "status": "COMPLETED", "t1": "1.0", "t2": "2.0"},
        {"case": 2, "status": "COMPLETED", "t1": "0.001", "t2": "0.0"},
    ])
    cases, targets, Y, valid, lab = load_y_csv(p, NONE)
    assert valid.tolist() == [True, True] and lab["classifier"]["policy"] == "none"


def test_case_i_maps_to_row_i_minus_one(tmp_path):
    """The convention the materializer writes and the validator re-derives."""
    X = np.arange(50, dtype=float).reshape(10, 5)
    got = align_to_matrix([1, 4, 10], X)
    assert got.shape == (3, 5)
    assert np.array_equal(got[0], X[0])
    assert np.array_equal(got[1], X[3])
    assert np.array_equal(got[2], X[9])


def test_non_contiguous_and_out_of_order_cases_still_map_correctly(tmp_path):
    """The join is BY CASE NUMBER, not positional.

    A partially-complete ensemble yields gaps, so the Y file's rows are not a prefix of the
    matrix. Zipping the two files positionally would appear to work and be wrong on every row
    after the first gap.
    """
    X = np.arange(100, dtype=float).reshape(20, 5)
    got = align_to_matrix([7, 2, 19], X)
    assert np.array_equal(got[0], X[6])
    assert np.array_equal(got[1], X[1])
    assert np.array_equal(got[2], X[18])


def test_refuses_a_case_beyond_the_matrix(tmp_path):
    """The check must be able to FAIL.

    A case number past the end means the Y file and the matrix describe different rounds.
    Clipping or dropping those rows would train on a subset nobody chose.
    """
    X = np.zeros((10, 3))
    with pytest.raises(SystemExit) as e:
        align_to_matrix([1, 11], X)
    assert "REFUSING" in str(e.value)
    assert "outside" in str(e.value)


def test_refuses_case_zero(tmp_path):
    """Case 0 is the V0 baseline and carries NO matrix row.

    Under case i <-> row i-1 it would index row -1, which in numpy is the LAST row -- silently
    pairing the baseline's outputs with the final design point's inputs.
    """
    X = np.zeros((10, 3))
    with pytest.raises(SystemExit) as e:
        align_to_matrix([0, 1], X)
    assert "REFUSING" in str(e.value)


def test_empty_y_file_is_refused(tmp_path):
    p = _write_y(tmp_path / "y.csv", [])
    with pytest.raises(SystemExit):
        load_y_csv(p, NONE)


# =============================================================================
# --bakeoff-learners — what the bake-off's verdict is quantified over
# =============================================================================
#
# The failure these guard against is not a crash. On 2026-09-24 a bake-off was reported as covering
# six learner families and had fitted four: the count was read off `learners.LEARNERS`, which
# registers six, while `validate.compare_learners` was called with its own default of
# ("rf", "gbm", "gp", "mlp"). Nothing errored, and the tier-level rule -- a failure counts only if
# it reproduces across every available family -- was silently quantified over a smaller set than
# the report claimed. ([[feedback_a_check_that_cannot_fail]], [[feedback_exact_strings_are_contracts]])


def test_all_means_every_registered_family_including_the_optional_one():
    """`all` must not quietly drop a family, and xgb is the one that was unreachable."""
    from models.surrogate.learners import LEARNERS
    fams = resolve_bakeoff_learners("all", LEARNERS)
    assert set(fams) == set(LEARNERS)
    assert "xgb" in fams, "xgb is registered; `all` that omits it reintroduces the 2026-09-24 gap"
    assert "ridge" in fams


def test_an_explicit_list_is_honoured_and_keeps_its_order():
    fams = resolve_bakeoff_learners(" ridge , xgb ", {"ridge": 1, "xgb": 2, "rf": 3})
    assert fams == ("ridge", "xgb")


def test_duplicates_are_collapsed_so_a_family_is_not_scored_twice():
    fams = resolve_bakeoff_learners("rf,rf,gbm", {"rf": 1, "gbm": 2})
    assert fams == ("rf", "gbm")


def test_refuses_an_unknown_family_and_names_it():
    """Silently dropping an unknown name is how a roster shrinks without anyone noticing."""
    with pytest.raises(SystemExit) as e:
        resolve_bakeoff_learners("rf,nope", {"rf": 1})
    assert "nope" in str(e.value)


def test_refuses_an_empty_roster():
    with pytest.raises(SystemExit):
        resolve_bakeoff_learners("  ,  ", {"rf": 1})
    with pytest.raises(SystemExit):
        resolve_bakeoff_learners("", {"rf": 1})


def test_compare_learners_still_accepts_the_learners_keyword():
    """A CONTRACT test: the driver threads the roster through this keyword.

    If `compare_learners` ever renames or drops it, the driver would fall back to that function's
    own narrower default and the roster it printed would stop matching what it fitted, which is
    exactly the 2026-09-24 failure with the report and the code swapped.
    """
    import inspect

    from models.surrogate.validate import compare_learners
    sig = inspect.signature(compare_learners)
    assert "learners" in sig.parameters
    assert sig.parameters["learners"].default == ("rf", "gbm", "gp", "mlp"), (
        "compare_learners' own default changed; the driver overrides it, but the tests and the "
        "docstrings that describe the difference need updating with it")


# ---------------------------------------------------------------- the final-test read (docs/49, 6.2)

def _saved_s1(d: Path) -> Path:
    from models.surrogate.spec import Provenance, SurrogateSpec, TargetSpec
    from models.surrogate.tiers import S1Surrogate
    rng = np.random.default_rng(2)
    X = rng.random((60, 2))
    spec = SurrogateSpec(name="ft", use_mode="offline_search", tier="S1", input_names=("a", "b"),
                         input_lower=(0.0, 0.0), input_upper=(1.0, 1.0), targets=(TargetSpec(name="y"),),
                         provenance=Provenance(model="m"))
    S1Surrogate(spec, learner="ridge").fit(X, X[:, :1]).save(d)
    return d


def test_a_final_test_block_records_the_weights_and_refuses_a_second_read(tmp_path):
    from scripts.fit_ensemble_surrogate import final_test_block
    from tools.promote_surrogate import artifact_digests
    d = _saved_s1(tmp_path / "art")
    part = {"cases": ["1", "2"], "periods": "all"}
    block = final_test_block(d, part, None, "2026-10-28T12:00:00")
    assert block["weights_sha"] == artifact_digests(d) and block["partition"] == part
    with pytest.raises(SystemExit, match="already read"):
        final_test_block(d, part, {"overall": {"final_test": block}}, "later")


def test_the_final_test_partition_comes_from_the_ledger_or_the_lattice(tmp_path):
    import json
    from scripts.fit_ensemble_surrogate import final_test_partition
    assert final_test_partition(None, [3, 7]) == {"cases": ["3", "7"], "periods": "all"}
    led = tmp_path / "ledger.json"
    led.write_text(json.dumps({"partitions": {"final_test": {"cases": "all", "periods": "all"}}}))
    assert final_test_partition(str(led), [3]) == {"cases": "all", "periods": "all"}
    led.write_text(json.dumps({"partitions": {"final_test": None}}))
    with pytest.raises(SystemExit, match="declares no final test"):
        final_test_partition(str(led), [3])


def test_a_ranking_report_read_only_on_validation_cannot_be_promoted(tmp_path):
    """The rule of a final test read once applies to ranking surrogates too, not only emulators."""
    from models.surrogate.validate import promotion_refusals
    validation = {"overall": {"use_mode": "offline_search", "read_on": "validation", "final_test": None}}
    final = {"overall": {"use_mode": "offline_search", "read_on": "final test",
                         "final_test": {"partition": {"cases": "all"}, "weights_sha": {"x": "y"}}}}
    assert any("validation only" in r for r in promotion_refusals(validation))
    assert promotion_refusals(final) == []
