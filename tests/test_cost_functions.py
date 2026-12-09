"""Tests for tools/cost_functions.py — metric correctness, aggregation, the
targets-satisfied logic, and a regression guarding the skill-score cost direction
(the `to_cost` inversion bug on main; see memory/TODO.md)."""
import math

import numpy as np
import pytest

from tools.cost_functions import (
    CostFunction, ObservationType, aggregate_costs, compute_snapshot_cost,
    within_tolerance, count_targets_satisfied,
)


def snap(method):
    return CostFunction(method=method, obs_type=ObservationType.SNAPSHOT)


def series(method):
    return CostFunction(method=method, obs_type=ObservationType.TIME_SERIES)


# --------------------------- per-metric correctness ---------------------------

def test_relative_error_perfect_is_zero():
    assert snap("relative_error").compute(10.0, 10.0).value == pytest.approx(0.0)


def test_relative_error_known_value():
    # |12 - 10| / 10 == 0.2
    assert snap("relative_error").compute(12.0, 10.0).value == pytest.approx(0.2)


def test_rmse_known_value():
    sim = np.array([1.0, 2.0, 3.0])
    obs = np.array([1.0, 2.0, 5.0])           # residuals 0,0,-2 -> rmse sqrt(4/3)
    assert series("rmse").compute(sim, obs).value == pytest.approx(math.sqrt(4.0 / 3.0))


def test_nse_is_skill_score_higher_is_better():
    obs = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    good = np.array([1.1, 2.0, 2.9, 4.1, 5.0])   # close fit
    poor = np.array([3.0, 3.0, 3.0, 3.0, 3.0])   # mean predictor -> nse ~ 0
    assert series("nse").compute(good, obs).value > series("nse").compute(poor, obs).value
    assert series("nse").compute(poor, obs).value == pytest.approx(0.0, abs=1e-9)


def test_correlation_perfect_positive():
    obs = np.array([1.0, 2.0, 3.0, 4.0])
    sim = 2.0 * obs + 5.0                         # perfectly correlated
    assert series("correlation").compute(sim, obs).value == pytest.approx(1.0)


# ------------------ kge_rescaled: (KGE + sqrt(2) - 1) / sqrt(2) ------------------

_OBS = np.array([1.0, 3.0, 2.0, 5.0, 4.0, 6.0])


def test_kge_rescaled_perfect_is_one():
    assert series("kge_rescaled").compute(_OBS.copy(), _OBS).value == pytest.approx(1.0)


def test_kge_rescaled_mean_predictor_is_zero():
    """Predicting the observed mean gives r=0, alpha=0, beta=1, so KGE = 1 - sqrt(2); the
    rescaling exists to map exactly that benchmark to 0, the anchor NSE already has."""
    mean_pred = np.full_like(_OBS, _OBS.mean())
    assert series("kge").compute(mean_pred, _OBS).value == pytest.approx(1.0 - math.sqrt(2.0))
    assert series("kge_rescaled").compute(mean_pred, _OBS).value == pytest.approx(0.0, abs=1e-12)


def test_kge_rescaled_is_the_affine_map_of_kge():
    sim = np.array([1.4, 2.5, 2.6, 4.1, 4.4, 5.2])
    kge = series("kge").compute(sim, _OBS).value
    got = series("kge_rescaled").compute(sim, _OBS).value
    assert got == pytest.approx((kge + math.sqrt(2.0) - 1.0) / math.sqrt(2.0))
    assert got != pytest.approx(kge)              # a rescaling, not an alias


def test_kge_rescaled_ranks_exactly_as_kge():
    """A monotone affine transform: it must never reorder candidates relative to 'kge'."""
    cands = [_OBS * 1.1, _OBS + 0.7, _OBS[::-1].copy(), np.sqrt(_OBS), _OBS * 0.5 + 1.0]
    by_kge = np.argsort([series("kge").compute(c, _OBS).value for c in cands])
    by_res = np.argsort([series("kge_rescaled").compute(c, _OBS).value for c in cands])
    assert list(by_kge) == list(by_res)


def test_kge_rescaled_is_registered_as_a_skill_score():
    from tools.cost_functions import SKILL_SCORE_METHODS, VALID_ERROR_METHODS, to_cost
    assert "kge_rescaled" in VALID_ERROR_METHODS
    assert "kge_rescaled" in SKILL_SCORE_METHODS
    assert to_cost(0.85, "kge_rescaled") == pytest.approx(0.15)


# ------------------------------- aggregation ----------------------------------

def test_aggregate_rmsre():
    assert aggregate_costs([0.1, 0.2, 0.3], method="rmsre") == pytest.approx(
        math.sqrt((0.01 + 0.04 + 0.09) / 3.0))


def test_aggregate_mean_and_max():
    assert aggregate_costs([1.0, 2.0, 3.0], method="mean") == pytest.approx(2.0)
    assert aggregate_costs([1.0, 2.0, 3.0], method="max") == pytest.approx(3.0)


def test_snapshot_cost_better_fit_is_lower():
    obs = {"a": 10.0, "b": 20.0}
    good = {"a": 10.5, "b": 19.0}
    bad = {"a": 15.0, "b": 30.0}
    cost_good, _ = compute_snapshot_cost(good, obs)
    cost_bad, _ = compute_snapshot_cost(bad, obs)
    assert cost_good < cost_bad


# --------------------------- targets-satisfied logic --------------------------

def test_within_tolerance_relative():
    assert within_tolerance(11.0, 10.0, tolerance=0.2) is True     # 10% <= 20%
    assert within_tolerance(13.0, 10.0, tolerance=0.2) is False    # 30% > 20%


def test_count_targets_satisfied():
    obs = {"a": 10.0, "b": 20.0, "c": 30.0}
    sim = {"a": 11.0, "b": 30.0}                  # a within, b out, c missing
    n_ok, n_total, satisfied = count_targets_satisfied(sim, obs, tolerance=0.2)
    assert (n_ok, n_total) == (1, 3)
    assert satisfied == {"a": True, "b": False, "c": False}


# ----------------- regression: skill-score cost direction ---------------------

def test_to_cost_inverts_skill_scores():
    """A correct framework must convert skill scores (nse/kge/correlation; higher=better)
    into costs (lower=better) before the optimizer minimizes — otherwise a better fit
    ranks WORSE. `cost_functions.to_cost()` (v2.102) does this; this is the live regression
    that guards against re-introducing the inversion. Signature is to_cost(value, method)."""
    from tools.cost_functions import to_cost
    # better fit (higher nse) must map to a LOWER cost
    assert to_cost(0.99, "nse") < to_cost(0.0, "nse")
    # proper costs (lower=better) must pass through unchanged
    assert to_cost(0.2, "relative_error") == pytest.approx(0.2)


# ------------------------------ log ratio -------------------------------------

def test_log_ratio_perfect_is_zero():
    assert snap("log_ratio").compute(10.0, 10.0).value == pytest.approx(0.0)


def test_log_ratio_is_symmetric_in_over_and_under():
    # a two-fold overshoot and a two-fold shortfall both score ln 2
    assert snap("log_ratio").compute(20.0, 10.0).value == pytest.approx(math.log(2.0))
    assert snap("log_ratio").compute(5.0, 10.0).value == pytest.approx(math.log(2.0))


def test_log_ratio_floors_a_zero_or_negative_simulation():
    from tools.cost_functions import LOG_RATIO_FLOOR
    floor_err = abs(math.log(LOG_RATIO_FLOOR))
    assert snap("log_ratio").compute(0.0, 10.0).value == pytest.approx(floor_err)
    assert snap("log_ratio").compute(-3.0, 10.0).value == pytest.approx(floor_err)
    # anything below the floor ties with zero; above it, the log is taken as is
    assert snap("log_ratio").compute(0.05, 10.0).value == pytest.approx(floor_err)
    assert snap("log_ratio").compute(0.5, 10.0).value == pytest.approx(math.log(20.0))
    custom = CostFunction(method="log_ratio", log_floor=0.001)
    assert custom.compute(0.0, 10.0).value == pytest.approx(math.log(1000.0))


def test_log_ratio_refuses_a_non_positive_observation_and_a_bad_floor():
    with pytest.raises(ValueError):
        snap("log_ratio").compute(1.0, 0.0)
    with pytest.raises(ValueError):
        CostFunction(method="log_ratio", log_floor=0.0)


def test_log_ratio_collapse_no_longer_outscores_overshoot():
    """The case that motivated the method (EcoSIM_Kougarok R1, board D13): under the relative
    error a column that grows nothing scores 1 per target, better than a column overshooting by
    four-fold (3); under the log ratio the collapse scores worse (ln 100 against ln 4)."""
    obs = {"a": 30.0, "b": 20.0}
    collapsed = {"a": 0.0, "b": 0.0}
    overshoot = {"a": 120.0, "b": 80.0}
    re_collapsed, _ = compute_snapshot_cost(collapsed, obs, method="relative_error")
    re_over, _ = compute_snapshot_cost(overshoot, obs, method="relative_error")
    assert re_collapsed < re_over
    lr_collapsed, _ = compute_snapshot_cost(collapsed, obs, method="log_ratio")
    lr_over, _ = compute_snapshot_cost(overshoot, obs, method="log_ratio")
    assert lr_collapsed > lr_over


def test_log_ratio_is_registered_and_relative():
    from tools.cost_functions import VALID_ERROR_METHODS, RELATIVE_METHODS, SKILL_SCORE_METHODS, to_cost
    assert "log_ratio" in VALID_ERROR_METHODS
    assert "log_ratio" in RELATIVE_METHODS        # the targets validator then refuses observed <= 0
    assert "log_ratio" not in SKILL_SCORE_METHODS
    assert to_cost(0.7, "log_ratio") == pytest.approx(0.7)
