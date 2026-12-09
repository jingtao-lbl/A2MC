"""Tests for the censored form of the shared cost layer, `tools.cost_functions.censored_cost`.

visibility: public

On a censored day the observation is the instrument's limit and the true value lies beyond it.
Each test states a behaviour whose opposite it would catch: a censored day on which the model is
beyond the limit adding error; one on which it falls short adding anything but its distance from
the limit; the direction ignored; an uncensored day changed; a series with no censored day scoring
differently from the plain metric; a malformed call accepted.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_cost_functions_censored.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from tools.cost_functions import (CostFunction, censor_simulated, censored_cost,  # noqa: E402
                                  censored_matches)

LIMIT = -3.4                                   # a water table as an elevation, negative downward


def test_a_model_beyond_the_limit_on_a_censored_day_adds_no_error():
    obs = np.array([-1.0, LIMIT, LIMIT])
    cen = np.array([False, True, True])
    sim = np.array([-1.0, -4.0, -5.5])         # both censored days below the sensor, as the well says
    assert censored_cost(sim, obs, cen, "below", "rmse").value == 0.0
    assert censored_cost(sim, obs, cen, "below", "rmse").details["n_censored_matched"] == 2


def test_a_model_short_of_the_limit_is_penalised_by_its_distance_only():
    obs = np.array([-1.0, LIMIT])
    cen = np.array([False, True])
    sim = np.array([-1.0, -2.4])               # 1.0 m above the sensor on the censored day
    assert censored_cost(sim, obs, cen, "below", "mae").value == pytest.approx(0.5)     # (0 + 1.0) / 2
    assert list(censor_simulated(sim, obs, cen, "below")) == [-1.0, -2.4]


def test_the_direction_decides_which_side_matches():
    obs, cen, sim = np.array([3.4]), np.array([True]), np.array([4.0])
    assert censored_cost(sim, obs, cen, "above", "rmse").value == 0.0     # a depth beyond 3.4 m: matched
    assert censored_cost(sim, obs, cen, "below", "rmse").value == pytest.approx(0.6)
    with pytest.raises(ValueError, match="beyond"):
        censored_cost(sim, obs, cen, "sideways", "rmse")


def test_an_uncensored_day_is_never_changed():
    obs = np.array([-3.4, -3.4])
    sim = np.array([-4.0, -4.0])
    out = censor_simulated(sim, obs, np.array([False, True]), "below")
    assert out[0] == -4.0 and out[1] == -3.4                              # only the censored day matched
    assert not censored_matches(sim, obs, np.array([False, False]), "below").any()


@pytest.mark.parametrize("method", ["rmse", "nrmse", "mae", "kge", "nse"])
def test_no_censored_day_scores_as_the_plain_metric(method):
    rng = np.random.default_rng(3)
    obs = 2.0 + rng.random(40)
    sim = obs + 0.1 * rng.standard_normal(40)
    plain = CostFunction(method=method).compute(sim, obs).value
    assert censored_cost(sim, obs, np.zeros(40, bool), "below", method).value == pytest.approx(plain)


def test_a_shape_mismatch_is_refused():
    with pytest.raises(ValueError, match="shape mismatch"):
        censored_matches([1.0, 2.0], [1.0, 2.0], [True], "below")
