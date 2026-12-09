"""A target's `weight` reaches the aggregate cost on the adapter-model scoring path, and nothing else changes.

visibility: public

The path is `tools.model_evaluate_case.evaluate_model_case` (every adapter model's evaluator calls
it), `tools.screen_model_ensemble.score` (Phase 2 ranking from the Y matrix), the shared
`tools.cost_functions.compute_snapshot_cost` both of them call, and the PFLOTRAN converter
`tools.pflotran_evaluate_case.targets_from_yaml`, the one evaluator that rebuilds each target from
named fields instead of passing it on as written. Each test states the way the behaviour could be
wrong and fails if it is.
"""
from pathlib import Path

import numpy as np
import pytest
import yaml

from tools.cost_functions import aggregate_costs, compute_snapshot_cost, target_weight
from tools.model_evaluate_case import evaluate_model_case
from tools.screen_model_ensemble import load_targets, score


class _FakeBackend:
    """One column per variable; `mean` reduce over it. Enough to exercise the cost layer only."""

    def __init__(self, values):
        self.values = values

    def extract_history_variables(self, case, names, tape="h0"):
        return {n: np.full(4, self.values[n], dtype=float) for n in names}

    def select_group_series(self, data, target):
        return data


class _NoReadBackend(_FakeBackend):
    """Fails the test if any history is read."""

    def extract_history_variables(self, case, names, tape="h0"):
        raise AssertionError("history was read before the targets were checked")


# a is 10 % off and b 30 % off; the guard g is 50 % off, so including it changes any total visibly
BE = _FakeBackend({"a": 110.0, "b": 70.0, "g": 150.0})
E_A, E_B = 0.1, 0.3


_UNSET = object()          # "no weight key", distinct from a `weight: null` written in the file


def _targets(wa=_UNSET, wb=_UNSET):
    t = [dict(name="a", variable="a", observed=100.0),
         dict(name="b", variable="b", observed=100.0)]
    if wa is not _UNSET:
        t[0]["weight"] = wa
    if wb is not _UNSET:
        t[1]["weight"] = wb
    return t


# (a) ------------------------------------------------------------------------------------------
def test_a_weight_changes_the_rmsre_total_to_the_weighted_value():
    total, _, _ = evaluate_model_case(Path("."), _targets(wa=3.0), backend=BE)
    expected = np.sqrt((3.0 * E_A ** 2 + 1.0 * E_B ** 2) / 4.0)          # sqrt(0.03)
    assert total == pytest.approx(expected)          # fails if the weight is dropped on the way
    assert total != pytest.approx(np.sqrt((E_A ** 2 + E_B ** 2) / 2.0))  # ... or ignored by rmsre


# (b) ------------------------------------------------------------------------------------------
def test_weighted_mean_aggregates_with_the_targets_weights():
    total, _, _ = evaluate_model_case(Path("."), _targets(wa=3.0, wb=1.0), backend=BE,
                                      aggregation="weighted_mean")
    assert total == pytest.approx((3.0 * E_A + 1.0 * E_B) / 4.0)         # 0.15; fails if it raises
                                                                         # "requires weights"


def test_weighted_mean_without_declared_weights_is_the_plain_mean():
    total, _, _ = evaluate_model_case(Path("."), _targets(), backend=BE, aggregation="weighted_mean")
    assert total == pytest.approx((E_A + E_B) / 2.0)  # fails if an undeclared weight is not 1.0


# (c) ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("aggregation", ["rmsre", "rms", "mean", "sum", "max"])
def test_targets_without_weight_give_exactly_the_unweighted_total(aggregation):
    # irregular values, so a summation-order or rounding change would show in the last bit
    be = _FakeBackend({"a": 123.456789, "b": 0.0731, "c": 98765.4321})
    t = [dict(name="a", variable="a", observed=98.7654321),
         dict(name="b", variable="b", observed=0.1234567),
         dict(name="c", variable="c", observed=12345.6789)]
    total, errors, _ = evaluate_model_case(Path("."), t, backend=be, aggregation=aggregation)
    # exact equality, not approx: a file with no `weight` must score byte-for-byte as before
    assert total == aggregate_costs(errors, method=aggregation)
    assert total == compute_snapshot_cost({"a": 123.456789, "b": 0.0731, "c": 98765.4321},
                                          {"a": 98.7654321, "b": 0.1234567, "c": 12345.6789},
                                          aggregation=aggregation)[0]


# (d) ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", [0, 0.0, -1.0, "2", "heavy", True, None, float("nan"), float("inf")])
def test_a_weight_that_is_not_a_finite_positive_number_is_refused_naming_the_target(bad):
    with pytest.raises(ValueError, match=r"target 'b'"):   # fails if it is accepted or unnamed
        evaluate_model_case(Path("."), _targets(wb=bad), backend=_NoReadBackend({}))


def test_a_bad_weight_is_refused_before_any_history_is_read():
    # _NoReadBackend raises AssertionError on a read, so getting ValueError proves the order
    with pytest.raises(ValueError):
        evaluate_model_case(Path("."), _targets(wa=-2.0), backend=_NoReadBackend({}))


# (e) ------------------------------------------------------------------------------------------
def test_a_weighted_guard_stays_out_of_the_total():
    t = _targets(wa=3.0) + [dict(name="g", variable="g", observed=100.0, scored=False, weight=5.0)]
    total, errors, _ = evaluate_model_case(Path("."), t, backend=BE)
    assert total == pytest.approx(np.sqrt((3.0 * E_A ** 2 + E_B ** 2) / 4.0))  # fails if g enters
    assert errors["g"] == pytest.approx(0.5)                                   # still reported


# (f) ------------------------------------------------------------------------------------------
CC = {"error_method": "relative_error", "aggregation_method": "rmsre"}
BAND = {"a": 0.2, "b": 0.2}


def _score(targets, cc=CC, in_cost=("a", "b")):
    row = {"case": "7", "status": "COMPLETED", "a": "110", "b": "70"}   # as csv.DictReader gives it
    return score(row, ["a", "b"], targets, BAND, cc, list(in_cost))


def test_screen_score_uses_the_targets_weights():
    s = _score({"a": {"observed": 100.0, "weight": 3.0}, "b": {"observed": 100.0}})
    assert s["cost"] == pytest.approx(np.sqrt((3.0 * E_A ** 2 + E_B ** 2) / 4.0))  # fails if dropped


def test_screen_score_weighted_mean_works():
    s = _score({"a": {"observed": 100.0, "weight": 3.0}, "b": {"observed": 100.0, "weight": 1.0}},
               cc={"error_method": "relative_error", "aggregation_method": "weighted_mean"})
    assert s["cost"] == pytest.approx(0.15)          # fails if weighted_mean raises for want of weights


def test_screen_score_without_weights_is_exactly_unchanged_and_distance_is_unweighted():
    plain = _score({"a": {"observed": 100.0}, "b": {"observed": 100.0}})
    assert plain["cost"] == compute_snapshot_cost({"a": 110.0, "b": 70.0},
                                                  {"a": 100.0, "b": 100.0})[0]   # exact
    heavy = _score({"a": {"observed": 100.0, "weight": 3.0}, "b": {"observed": 100.0}})
    assert heavy["distance"] == plain["distance"]    # the band distance does not take weights
    assert heavy["n_in_band"] == plain["n_in_band"]


def test_screen_score_cost_excluded_target_weight_does_not_matter():
    s = _score({"a": {"observed": 100.0, "weight": 9.0}, "b": {"observed": 100.0}}, in_cost=("b",))
    assert s["cost"] == pytest.approx(E_B)           # fails if an excluded target's weight leaks in


def test_screen_load_targets_refuses_a_bad_weight(tmp_path):
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"targets": {"a": {"observed": 100.0, "uncertainty": 0.2, "weight": 0}},
                                 "cost_config": CC}))
    with pytest.raises(SystemExit, match=r"target 'a'"):   # fails if the run starts with weight 0
        load_targets(p)


# (g) ------------------------------------------------------------------------------------------
def test_compute_snapshot_cost_without_weights_is_unchanged():
    sim, obs = {"a": 110.0, "b": 70.0}, {"a": 100.0, "b": 100.0}
    for agg in ("rmsre", "rms", "mean", "sum", "max"):
        total, errors = compute_snapshot_cost(sim, obs, aggregation=agg)
        assert total == aggregate_costs(errors, method=agg)                     # exact
        assert compute_snapshot_cost(sim, obs, aggregation=agg, weights=None)[0] == total
    with pytest.raises(ValueError, match="requires weights"):                  # still documented
        compute_snapshot_cost(sim, obs, aggregation="weighted_mean")


def test_compute_snapshot_cost_passes_weights_and_a_missing_name_weighs_one():
    sim, obs = {"a": 110.0, "b": 70.0}, {"a": 100.0, "b": 100.0}
    total, _ = compute_snapshot_cost(sim, obs, weights={"a": 3.0})            # b absent -> 1.0
    assert total == pytest.approx(np.sqrt((3.0 * E_A ** 2 + E_B ** 2) / 4.0))


def test_target_weight_defaults_and_accepts_numbers():
    assert target_weight("x", {}) == 1.0
    assert target_weight("x", {"weight": 2}) == 2.0                            # an int is a number
    assert target_weight("x", {"weight": np.float32(0.5)}) == 0.5


# PFLOTRAN converter --------------------------------------------------------------------------
def test_pflotran_targets_from_yaml_carries_weight(tmp_path):
    from tools.pflotran_evaluate_case import targets_from_yaml
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"targets": {
        "heavy": {"variable": "X", "observed": 1.0, "weight": 4.0},
        "plain": {"variable": "Y", "observed": 2.0}}}))
    specs = {s["name"]: s for s in targets_from_yaml(p)}
    assert specs["heavy"]["weight"] == 4.0          # fails if the converter drops the weight
    assert "weight" not in specs["plain"]           # an undeclared weight stays undeclared
