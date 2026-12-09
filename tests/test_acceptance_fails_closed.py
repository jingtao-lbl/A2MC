"""Negative controls for the surrogate acceptance battery: what was NOT measured must not pass.

visibility: public

Every verdict in `models.surrogate.validate.run_acceptance` used to start True and change only when
its metric was a finite number, so a metric that could not be computed counted as a pass. Each test
below names one way that happened and asserts the verdict now FAILS, with a positive control beside
it where one is needed to show the test is not passing vacuously. The account is
`memory/dev_logs_adapterkit/20261027f_Surrogate_Build_Workflow_Review.md`, finding A.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from models.surrogate.spec import SurrogateSpec, TargetSpec               # noqa: E402
from models.surrogate.tiers import S1Surrogate                            # noqa: E402
from models.surrogate.validate import (MAX_TOP_K_CHANCE_P,                # noqa: E402
                                       interval_coverage, run_acceptance,
                                       summarise_per_case_r2, top_k_chance)
from scripts.fit_ensemble_surrogate import (align_test_targets,           # noqa: E402
                                            classifier_on_all_test_rows)


def _spec(mode="offline_search"):
    return SurrogateSpec(name="t", use_mode=mode, tier="S1", input_names=("a", "b"),
                         input_lower=(0.0, 0.0), input_upper=(1.0, 1.0),
                         targets=(TargetSpec(name="y"),))


def _fitted(mode="offline_search", n_train=300, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.uniform(size=(n_train, 2))
    Y = (3 * X[:, 0] + X[:, 1]).reshape(-1, 1)
    return S1Surrogate(_spec(mode), learner="rf").fit(X, Y), X, Y


def _test_set(n, seed=1):
    rng = np.random.default_rng(seed)
    X = rng.uniform(size=(n, 2))
    return X, (3 * X[:, 0] + X[:, 1]).reshape(-1, 1)


# ------------------------------------------------------------------ the positive control

def test_a_good_surrogate_on_a_large_test_set_still_passes_ranking():
    """Without this, every test below could pass because the battery now fails everything."""
    m, _, Y = _fitted()
    Xt, Yt = _test_set(200)
    rep = run_acceptance(m, Xt, Yt, Y_train=Y)
    assert rep.verdicts["ranking_fidelity"] is True
    assert rep.per_target["y"]["n_pred_missing"] == 0
    assert rep.per_target["y"]["top_k_chance_p"] < MAX_TOP_K_CHANCE_P


# ------------------------------------------------------------------ missing predictions

@pytest.mark.parametrize("mode", ["offline_search", "online_inference"])
def test_all_NaN_predictions_fail_every_gated_verdict(mode):
    m, _, Y = _fitted(mode)
    Xt, Yt = _test_set(200)
    pred = m.predict_batch(Xt)
    pred.values[:] = np.nan
    rep = run_acceptance(m, Xt, Yt, Y_train=Y, pred=pred)
    assert rep.passed is False
    assert rep.verdicts["ranking_fidelity"] is False
    assert rep.verdicts["manifold_respect"] is False
    if mode == "online_inference":
        assert rep.verdicts["pointwise_accuracy"] is False


def test_SOME_missing_predictions_fail_and_are_counted():
    """Scoring only the rows that were answered would grade a half-answered test set on its half."""
    m, _, Y = _fitted("online_inference")
    Xt, Yt = _test_set(200)
    pred = m.predict_batch(Xt)
    pred.values[::2] = np.nan
    rep = run_acceptance(m, Xt, Yt, Y_train=Y, pred=pred)
    d = rep.per_target["y"]
    assert d["n_eligible"] == 200 and d["n_pred_missing"] == 100
    assert rep.verdicts["ranking_fidelity"] is False
    assert rep.verdicts["pointwise_accuracy"] is False
    assert any("100 of 200" in n for n in rep.notes)


# ------------------------------------------------------------------ undefined ranking

def test_a_constant_prediction_fails_ranking():
    """Spearman is undefined for a constant; undefined used to be skipped, i.e. passed."""
    m, _, Y = _fitted()
    Xt, Yt = _test_set(200)
    pred = m.predict_batch(Xt)
    pred.values[:] = 1.234
    rep = run_acceptance(m, Xt, Yt, Y_train=Y, pred=pred)
    assert np.isnan(rep.per_target["y"]["spearman"])
    assert rep.verdicts["ranking_fidelity"] is False


def test_two_test_rows_with_the_ranking_REVERSED_fail():
    m, _, Y = _fitted()
    Xt, Yt = _test_set(2)
    rep = run_acceptance(m, Xt, -Yt, Y_train=Y)
    assert rep.verdicts["ranking_fidelity"] is False


def test_a_top_k_recall_that_chance_alone_reaches_does_not_count():
    """With k = 10 and 15 rows, two top-10 sets overlap in at least 5: recall 0.5 is guaranteed."""
    assert top_k_chance(15, 10, 0.5) == pytest.approx(1.0)
    assert top_k_chance(512, 10, 0.5) < 1e-6
    m, _, Y = _fitted()
    Xt, Yt = _test_set(15)
    rep = run_acceptance(m, Xt, Yt, Y_train=Y)
    assert rep.per_target["y"]["top_k_recall"] >= 0.5, "the raw recall clears the bar..."
    assert rep.verdicts["ranking_fidelity"] is False, "...and the verdict must still refuse it"
    assert any("cannot tell skill from chance" in n for n in rep.notes)


# ------------------------------------------------------------------ intervals

def test_an_INFINITE_interval_covers_and_says_its_width_is_infinite():
    """What `tiers._conformal_quantile`'s docstring promises: coverage 1.0, width inf, not NaN."""
    d = interval_coverage(np.arange(5.0), np.full(5, -np.inf), np.full(5, np.inf), 0.95)
    assert d["coverage"] == 1.0 and np.isinf(d["mean_width"]) and d["n_bounds_missing"] == 0


def test_too_few_calibration_rows_give_infinite_intervals_that_are_NAMED():
    rng = np.random.default_rng(0)
    X = rng.uniform(size=(40, 2))
    Y = (3 * X[:, 0]).reshape(-1, 1)
    m = S1Surrogate(_spec(), learner="rf").fit(X, Y)        # 12 calibration rows < 19 for 95%
    Xt, Yt = _test_set(60)
    rep = run_acceptance(m, Xt, (3 * Xt[:, 0]).reshape(-1, 1), Y_train=Y)
    d = rep.per_target["y"]
    assert d["coverage"] == 1.0 and np.isinf(d["mean_width"])
    assert any("INFINITE" in n for n in rep.notes)


def test_a_MISSING_interval_fails_coverage():
    m, _, Y = _fitted()
    Xt, Yt = _test_set(200)
    pred = m.predict_batch(Xt)
    pred.lower[:5] = np.nan
    rep = run_acceptance(m, Xt, Yt, Y_train=Y, pred=pred)
    assert rep.per_target["y"]["n_bounds_missing"] == 5
    assert rep.verdicts["interval_coverage"] is False


# ------------------------------------------------------------------ trajectories

def test_a_missing_trajectory_counts_as_failing_not_as_absent():
    t = np.tile(np.sin(np.linspace(0, 6, 50)), (3, 1))
    p = t.copy()
    p[1:] = np.nan
    s = summarise_per_case_r2(t, p, 0.9)
    assert s["n_cases_eligible"] == 3 and s["n_cases_incomplete"] == 2
    assert s["n_cases_scored"] == 1
    assert s["frac_cases_above_bar"] == pytest.approx(1 / 3)


def test_a_partly_missing_trajectory_is_incomplete():
    t = np.tile(np.sin(np.linspace(0, 6, 50)), (2, 1))
    p = t.copy()
    p[0, 10:20] = np.nan
    s = summarise_per_case_r2(t, p, 0.9)
    assert s["n_cases_incomplete"] == 1 and s["frac_cases_above_bar"] == pytest.approx(0.5)


# ------------------------------------------------------------------ the command-line fitter

def test_a_reordered_test_file_is_realigned_by_name():
    Y = np.array([[1.0, 2.0], [3.0, 4.0]])
    out = align_test_targets(["t2", "t1"], ["t1", "t2"], Y)
    assert np.array_equal(out, Y[:, [1, 0]])


def test_a_test_file_with_different_targets_is_refused():
    with pytest.raises(SystemExit, match="disagree"):
        align_test_targets(["t1", "t3"], ["t1", "t2"], np.zeros((2, 2)))


def test_the_classifier_is_scored_on_failed_runs_too():
    """Scored on viable rows alone it measured one class and reported viable_fraction 1.0."""
    rng = np.random.default_rng(0)
    X = rng.uniform(size=(300, 2))
    viable = (X[:, 0] + rng.normal(0, 0.15, 300)) < 0.5
    Y = np.where(viable[:, None], 3 * X[:, :1], np.nan)
    m = S1Surrogate(_spec(), learner="rf").fit(X, Y, viable=viable)
    Xt = rng.uniform(size=(100, 2))
    vt = (Xt[:, 0] + rng.normal(0, 0.15, 100)) < 0.5
    rep = classifier_on_all_test_rows(m, Xt, vt)
    assert rep["n"] == 100
    assert rep["viable_fraction"] == pytest.approx(vt.mean())
    assert rep["viable_fraction"] < 1.0
