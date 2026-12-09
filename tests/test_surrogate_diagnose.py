"""The shared surrogate diagnosis: every measurement shows its signature on a case planted to have it,
and does NOT show it on a control planted not to.

visibility: public

`models/surrogate/diagnose.py` replaces case scripts that each measured one quantity for one build
(docs/49_Surrogate_Build_Loop_Plan.md, Section 6.1). A wrong shared measurement is wrong for every
build, so each one is held to a pair: a synthetic case with the property, and one without it. The
reproduction of real published numbers is the module's other gate, recorded in the dev log that
added it, because it reads case data that does not ship.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from models.surrogate import diagnose as dg

REPO = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(7)


def _record(years=range(2000, 2010)):
    dates = []
    for y in years:
        d = dt.date(y, 1, 1)
        while d.year == y:
            dates.append(d)
            d += dt.timedelta(days=1)
    return dates


DATES = _record()
YEARS = dg.years_of(DATES)
DOY = dg.day_of_year(DATES)
N = 40
CYCLE = np.sin(2 * np.pi * DOY / 365.0)


def _truth(drift_per_year=0.0, noise=0.3, seed=1):
    r = np.random.default_rng(seed)
    level = r.uniform(5, 10, (N, 1))
    amp = r.uniform(1, 3, (N, 1))
    return level + amp * CYCLE + drift_per_year * (YEARS - YEARS[0]) + noise * r.standard_normal((N, len(DATES)))


# ------------------------------------------------------------------------- within-case and anomaly

def test_within_case_skill_sees_through_a_pooled_score_that_only_places_each_case():
    # a parameter sweep spreads the cases' LEVELS far wider than any one case varies in time
    t = _truth() + np.linspace(0, 400, N)[:, None]
    level_only = np.repeat(t.mean(axis=1, keepdims=True), t.shape[1], axis=1) + RNG.standard_normal(t.shape)
    s = dg.within_case_skill(t, level_only)
    assert s["r2_pooled"] > 0.5 and s["r2"] < 0.0           # the trap: pooled looks fine, within-case is not
    good = dg.within_case_skill(t, t + 0.01 * RNG.standard_normal(t.shape))
    assert good["r2"] > 0.99                                  # control


def test_anomaly_skill_is_near_zero_for_a_prediction_that_is_only_the_seasonal_cycle():
    t = _truth(noise=1.0)
    clim = np.zeros_like(t)
    for k in np.unique(DOY):
        m = DOY == k
        clim[:, m] = t[:, m].mean(axis=1, keepdims=True)
    within = dg.within_case_skill(t, clim)["r2"]
    an = dg.anomaly_skill(t, clim, DOY)["anomaly_r2_median"]
    assert within > 0.5 and abs(an) < 0.05                    # the cycle carries the within-case score
    assert dg.anomaly_skill(t, t, DOY)["anomaly_r2_median"] > 0.999   # control


def test_own_average_year_is_good_on_a_repeating_record_and_poor_on_one_that_changes():
    stationary = _truth(noise=0.05)
    ref, scored = YEARS <= 2007, YEARS >= 2008
    assert dg.own_average_year(stationary, DOY, ref, scored)["r2"] > 0.9
    changing = _truth(noise=2.0)
    assert dg.own_average_year(changing, DOY, ref, scored)["r2"] < 0.5    # control


def test_a_day_with_no_reference_step_counts_against_the_reference_not_for_it():
    t = _truth(noise=0.05)
    ref = (YEARS <= 2007) & (DOY != 100)                      # day 100 never in the reference
    out = dg.own_average_year(t, DOY, ref, YEARS >= 2008)
    assert out["n_cases_incomplete"] == N and out["frac_cases_above_bar"] == 0.0


# ------------------------------------------------------------------------- events

def test_event_concentration_is_high_when_the_error_follows_events_and_near_one_when_it_does_not():
    t = _truth()
    events = [dt.date(y, 6, 1) for y in range(2000, 2010)]
    post = dg.post_event_mask(DATES, events, 30)
    scored = YEARS >= 2008
    planted = t + np.where(post, 3.0, 0.1) * RNG.standard_normal(t.shape)
    assert dg.event_concentration(t, planted, scored, post)["concentration"] > 3.0
    uniform = t + RNG.standard_normal(t.shape)
    c = dg.event_concentration(t, uniform, scored, post)["concentration"]
    assert 0.8 < c < 1.2                                      # control


def test_event_concentration_says_so_when_there_is_no_contrast():
    t = _truth()
    out = dg.event_concentration(t, t + 1, YEARS >= 2008, np.zeros(len(DATES), bool))
    assert np.isnan(out["concentration"]) and "no contrast" in out["note"]


# ------------------------------------------------------------------------- a state the inputs do not carry

def test_record_trend_recovers_a_planted_drift_and_reports_none_on_a_stationary_record():
    drift = dg.record_trend(_truth(drift_per_year=-0.5), YEARS)
    stat = dg.record_trend(_truth(), YEARS)
    assert drift["frac_of_mean_per_decade"] < -0.5
    assert abs(stat["frac_of_mean_per_decade"]) < 0.02        # control


def test_older_blocks_score_worse_only_when_the_record_drifts():
    blocks = {"old": (2000, 2002), "new": (2005, 2007)}
    scored = YEARS >= 2008
    d = dg.block_references(_truth(drift_per_year=0.6, noise=0.2), YEARS, DOY, blocks, scored)
    s = dg.block_references(_truth(noise=0.2), YEARS, DOY, blocks, scored)
    assert d["new"] - d["old"] > 0.5
    assert abs(s["new"] - s["old"]) < 0.05                    # control


def test_level_bias_reads_a_planted_ten_percent_and_zero_when_unbiased():
    t = _truth()
    assert dg.level_bias(t, 1.1 * t) == pytest.approx(0.10, abs=1e-9)
    assert abs(dg.level_bias(t, t + 0.01 * RNG.standard_normal(t.shape))) < 0.005    # control


# ------------------------------------------------------------------------- conditions

def test_driver_envelope_counts_scored_steps_outside_the_training_range():
    M = RNG.standard_normal((len(DATES), 3))
    train, scored = YEARS <= 2007, YEARS >= 2008
    hot = M.copy()
    hot[scored, 0] += 10.0
    assert dg.driver_envelope(hot, train, scored)["share_steps_outside_any"] == 1.0
    inside = M.copy()
    inside[scored] = 0.0                                      # inside any standard-normal range
    assert dg.driver_envelope(inside, train, scored)["share_steps_outside_any"] == 0.0    # control


def test_repeated_periods_finds_a_planted_copy_and_no_pair_among_distinct_years():
    # a strong shared cycle: without the anomaly step, distinct years would correlate above 0.9
    M = np.column_stack([10 * CYCLE, 8 * CYCLE]) + RNG.standard_normal((len(DATES), 2))
    copy = M.copy()
    copy[YEARS == 2009] = M[YEARS == 2003][:int((YEARS == 2009).sum())] + 0.01
    found = dg.repeated_periods(copy, YEARS)
    assert [(p["earlier"], p["later"]) for p in found["pairs"]] == [(2003, 2009)]
    assert found["later_copies"] == [2009]
    assert dg.repeated_periods(M, YEARS)["pairs"] == []      # control: the shared cycle is removed


def test_repeated_periods_finds_a_copy_moved_in_time():
    # 2009 is 2003's weather eight steps later; an aligned comparison scores it near 0
    M = np.column_stack([10 * CYCLE, 8 * CYCLE]) + RNG.standard_normal((len(DATES), 2))
    copy = M.copy()
    src, dst = M[YEARS == 2003], np.where(YEARS == 2009)[0]
    copy[dst[8:]] = src[:len(dst) - 8] + 0.01
    found = dg.repeated_periods(copy, YEARS)
    assert [(p["earlier"], p["later"], p["shift"]) for p in found["pairs"]] == [(2003, 2009, 8)]
    assert dg.repeated_periods(copy, YEARS, max_shift=0)["pairs"] == []     # control: aligned only misses it
    assert dg.repeated_periods(M, YEARS)["pairs"] == []      # control: no distinct pair at any shift


def test_repeated_periods_reports_an_aligned_copy_at_shift_zero():
    M = np.column_stack([10 * CYCLE, 8 * CYCLE]) + RNG.standard_normal((len(DATES), 2))
    copy = M.copy()
    copy[YEARS == 2009] = M[YEARS == 2003][:int((YEARS == 2009).sum())] + 0.01
    assert [p["shift"] for p in dg.repeated_periods(copy, YEARS)["pairs"]] == [0]


def test_repeated_periods_sees_a_copy_past_columns_that_differ_by_design():
    # three weather-like columns copy 2003 into 2009; two management-like columns do not
    W = np.column_stack([10 * CYCLE, 8 * CYCLE, 6 * CYCLE]) + RNG.standard_normal((len(DATES), 3))
    W[YEARS == 2009] = W[YEARS == 2003][:int((YEARS == 2009).sum())] + 0.01
    M = np.column_stack([W, RNG.standard_normal((len(DATES), 2))])
    assert [(p["earlier"], p["later"]) for p in dg.repeated_periods(M, YEARS)["pairs"]] == [(2003, 2009)]
    assert dg.repeated_periods(M[:, 3:], YEARS)["pairs"] == []    # control: the differing columns alone


def test_repeated_periods_refuses_two_periods():
    with pytest.raises(ValueError, match="three periods"):
        dg.repeated_periods(np.ones((730, 1)), np.repeat([1, 2], 365))


# ------------------------------------------------------------------------- training procedure

def test_training_record_flags_a_fit_stopped_by_its_budget_and_a_selection_on_cases():
    budget = dg.training_record({"best_epoch": 29, "epochs_run": 30, "stopped_by_patience": False,
                                 "selected_on": "held-out cases over the training steps"}, "new conditions")
    assert budget["budget_stopped"] and budget["selected_on_cases_for_new_conditions"]
    ok = dg.training_record({"best_epoch": 49, "epochs_run": 65, "stopped_by_patience": True,
                             "selected_on": "held-out steps"}, "new conditions")
    assert not ok["budget_stopped"] and not ok["selected_on_cases_for_new_conditions"]    # control


def test_seed_gap_separates_a_real_gain_from_seed_noise():
    sg = dg.seed_gap({"a": {"s1": 0.60, "s2": 0.62}, "b": {"s1": 0.70, "s2": 0.71},
                      "c": {"s1": 0.69, "s2": 0.74}}, order=["a", "b", "c"])
    first, second = sg["comparisons"]
    assert first["beyond_noise"] and not second["beyond_noise"] and not second["drop_beyond_noise"]


# ------------------------------------------------------------------------- offline_search ranking

def _scalars(n=300, j=3, seed=3):
    r = np.random.default_rng(seed)
    T = r.uniform(50, 150, (n, j))
    return T, np.full(j, 100.0), np.full(j, 10.0)


def test_ranking_diagnosis_a_perfect_ranker_recalls_everything_with_no_regret():
    T, o, u = _scalars()
    out = dg.ranking_diagnosis(T, T, o, u, draws=20)
    assert out["V"]["recall"] == 1.0 and out["V"]["regret"] == 0.0
    assert all(v["recall"] == 1.0 and v["regret"] == 0.0 for v in out["targets"].values())


def test_ranking_diagnosis_a_noisy_ranker_fails_and_sits_far_above_its_s_star():
    T, o, u = _scalars()
    P = T + 40.0 * np.random.default_rng(4).standard_normal(T.shape)     # 4 half-widths of error
    out = dg.ranking_diagnosis(P, T, o, u, draws=20)
    assert out["V"]["recall"] < 0.5 and out["V"]["regret"] > 0
    assert np.isfinite(out["V"]["s_star"]) and out["V"]["s_over_needed"] > 3


def test_ranking_diagnosis_is_reproducible_from_its_seed():
    T, o, u = _scalars()
    P = T + 5.0 * np.random.default_rng(5).standard_normal(T.shape)
    a = dg.ranking_diagnosis(P, T, o, u, draws=20, seed=11)
    b = dg.ranking_diagnosis(P, T, o, u, draws=20, seed=11)
    assert a["V"]["s_star"] == b["V"]["s_star"]


# ------------------------------------------------------------------------- the final test

def test_predictions_on_the_final_test_are_refused_and_validation_beside_it_is_not():
    cases = list(range(10))
    scored_ft = YEARS == 2009
    ft = {"cases": [3, 4], "periods": [["2009-01-01", "2009-12-31"]]}
    with pytest.raises(ValueError, match="touch the final test"):
        dg.assert_not_final_test(cases, DATES, scored_ft, ft)
    dg.assert_not_final_test(cases, DATES, YEARS == 2008, ft)          # same cases, another period
    dg.assert_not_final_test([0, 1, 2], DATES, scored_ft, ft)         # same period, other cases
    with pytest.raises(ValueError, match="nothing to validate"):
        dg.assert_not_final_test(cases, DATES, scored_ft, {"cases": "all", "periods": "all"})
    with pytest.raises(ValueError, match="carry no dates"):
        dg.assert_not_final_test(cases, None, None, ft)


# ------------------------------------------------------------------------- signatures

def test_signatures_name_each_indicator_present_and_none_on_a_clean_report():
    dirty = {"arms": {"a": {"training_record": {"budget_stopped": True, "best_epoch": 9, "epochs_run": 10},
                            "targets": {"GPP": {"event_concentration": {"concentration": 2.4},
                                                "level_bias": 0.12}}},
                      "b": {"targets": {"GPP": {"level_bias": 0.08}}}},
             "record_trend": {"GPP": {"frac_of_mean_per_decade": -0.14}},
             "block_references": {"GPP": {"old": 0.05, "new": 0.39}},
             "repeated_periods": {"pairs": [{"earlier": 2017, "later": 2022, "r": 0.999}]},
             "scored_periods": [2022, 2023], "reference_periods": list(range(2006, 2020))}
    found = {s["indicator"] for s in dg.signatures(dirty)}
    assert found == {"budget_stopped", "post_event_concentration", "record_trend", "older_blocks_worse",
                     "shared_bias_sign", "scored_period_copies_reference"}
    clean = {"arms": {"a": {"training_record": {"budget_stopped": False},
                            "targets": {"GPP": {"event_concentration": {"concentration": 1.02},
                                                "level_bias": 0.01}}},
                      "b": {"targets": {"GPP": {"level_bias": -0.02}}}},
             "record_trend": {"GPP": {"frac_of_mean_per_decade": 0.01}},
             "block_references": {"GPP": {"old": 0.40, "new": 0.42}},
             "repeated_periods": {"pairs": [{"earlier": 2001, "later": 2003, "r": 0.999}]},
             "scored_periods": [2022, 2023], "reference_periods": list(range(2006, 2020))}
    assert dg.signatures(clean) == []                          # control
    one_arm = {"arms": {"a": {"targets": {"GPP": {"level_bias": 0.30}}}}}
    assert dg.signatures(one_arm) == []                        # one arm cannot share a sign with anything


# ------------------------------------------------------------------------- the command

def _write_case(tmp_path: Path):
    t = _truth()
    names = np.array(["GPP", "RA"])
    traj = np.stack([t, 0.4 * t], axis=1).astype("f4")
    pred = (traj + 0.3 * RNG.standard_normal(traj.shape)).astype("f4")
    dates = np.array([d.isoformat() for d in DATES])
    held = YEARS >= 2008
    np.savez(tmp_path / "truth.npz", traj=traj, targets=names, cases=np.arange(N), dates=dates)
    arm = tmp_path / "arm_x_seed1"
    arm.mkdir()
    np.savez(arm / "heldout.npz", pred=pred, targets=names, cases=np.arange(N), dates=dates, held=held)
    (arm / "fit_info.json").write_text(json.dumps({"best_epoch": 9, "epochs_run": 10,
                                                   "stopped_by_patience": False, "selected_on": "held-out steps"}))
    return arm


def test_the_command_writes_its_three_outputs_and_reports_the_planted_signature(tmp_path):
    arm = _write_case(tmp_path)
    out = tmp_path / "stem"
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "diagnose_surrogate.py"), "trajectory",
                        "--pred", str(arm / "heldout.npz"), "--truth", str(tmp_path / "truth.npz"),
                        "--out", str(out), "--reference-years", "2000", "2007", "--derived", "Reco=GPP+RA"],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr
    rep = json.loads((out / "diagnosis.json").read_text())
    assert set(rep["arms"]["arm_x_seed1"]["targets"]) == {"GPP", "RA", "Reco"}
    assert "budget_stopped" in {s["indicator"] for s in rep["signatures"]}
    assert (out / "diagnosis.txt").is_file() and (out / "diagnosis.png").is_file()
    assert "verdict" not in (out / "diagnosis.txt").read_text().lower().replace("not a verdict", "")


def test_a_ledger_with_no_final_test_yet_is_accepted_and_recorded(tmp_path):
    """A build whose held-out sets have all been read has no final test until new runs exist. Its
    attempts are still diagnosed, and the report names the ledger so `close-attempt` accepts it."""
    arm = _write_case(tmp_path)
    led = tmp_path / "ledger.json"
    led.write_text(json.dumps({"partitions": {"final_test": None}}))
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "diagnose_surrogate.py"), "trajectory",
                        "--pred", str(arm / "heldout.npz"), "--truth", str(tmp_path / "truth.npz"),
                        "--out", str(tmp_path / "stem"), "--ledger", str(led), "--no-figure"],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr
    assert json.loads((tmp_path / "stem" / "diagnosis.json").read_text())["inputs"]["ledger"] == str(led)


def test_the_command_refuses_to_diagnose_on_a_declared_final_test(tmp_path):
    arm = _write_case(tmp_path)
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "diagnose_surrogate.py"), "trajectory",
                        "--pred", str(arm / "heldout.npz"), "--truth", str(tmp_path / "truth.npz"),
                        "--out", str(tmp_path / "stem"), "--final-test-years", "2009", "2009", "--no-figure"],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode != 0 and "touch the final test" in r.stderr
    assert not (tmp_path / "stem" / "diagnosis.json").exists()


def test_predictions_carrying_their_actuals_get_the_record_trend_without_a_truth_file(tmp_path):
    """A fit can write its predictions with the actuals beside them and pass no --truth. The record-wide
    measurements (the record trend, the block references) must still be made on those actuals, or the
    state signature can never fire for such a fit."""
    t = _truth(drift_per_year=-0.5)
    names = np.array(["GPP"])
    traj = t[:, None, :].astype("f4")
    pred = (traj + 0.3 * RNG.standard_normal(traj.shape)).astype("f4")
    f = tmp_path / "pred.npz"
    np.savez(f, pred=pred, actual=traj, targets=names, cases=np.arange(N),
             dates=np.array([d.isoformat() for d in DATES]), held=YEARS >= 2008)
    out = tmp_path / "stem"
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "diagnose_surrogate.py"), "trajectory",
                        "--pred", f"arm={f}", "--out", str(out), "--reference-years", "2000", "2007",
                        "--no-figure"], capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr
    rep = json.loads((out / "diagnosis.json").read_text())
    assert rep.get("truth_from") == "the predictions' own actuals"
    assert "GPP" in rep.get("record_trend", {})
    assert "record_trend" in {s["indicator"] for s in rep["signatures"]}


# ------------------------------------------------------------------------- mechanism estimates

def _flux(n=N, seed=11):
    rng = np.random.default_rng(seed)
    return 2.0 + CYCLE[None, :] * rng.uniform(0.5, 1.5, (n, 1)) + 0.3 * rng.standard_normal((n, len(DATES)))


def test_trend_oracle_leaves_a_correct_prediction_alone_and_removes_a_planted_drift():
    T = _flux()
    same = dg.trend_oracle(T, T.copy())
    assert same["gain"] == 0.0 and same["r2_before"] == same["r2_after"]          # control
    t = np.arange(len(DATES)) / 365.0
    drifted = T + 0.25 * t[None, :] * np.random.default_rng(3).uniform(0.5, 1.5, (N, 1))
    est = dg.trend_oracle(T, drifted)
    assert est["r2_before"] < 0.9 and est["r2_after"] > 0.999                     # a straight line, removed


def test_trend_oracle_is_NOT_a_ceiling_a_better_model_can_gain_more():
    T = _flux()
    wobble = T + 0.6 * np.sin(2 * np.pi * np.arange(len(DATES)) / 90.0)[None, :]   # an error with no trend
    est = dg.trend_oracle(T, wobble)
    better = dg.within_case_skill(T, T + 0.05 * np.random.default_rng(4).standard_normal(T.shape))["r2"]
    assert abs(est["gain"]) < 0.01 and better > est["r2_after"] + 0.1


def test_trend_oracle_counts_a_case_with_a_nonfinite_value_and_leaves_it_failing():
    T = _flux()
    P = T + 0.1
    P[0, 5] = np.nan
    est = dg.trend_oracle(T, P)
    assert est["n_cases_nonfinite"] == 1


def _windows():
    from models.surrogate.sequence import cut_windows
    return cut_windows(0, len(DATES), 365, "merge_short_remainder")


def test_window_reset_sensitivity_finds_a_planted_blind_start_and_estimates_its_removal():
    T = _flux()
    pos = dg.window_positions(len(DATES), _windows())
    rng = np.random.default_rng(5)
    P = T + 0.1 * rng.standard_normal(T.shape)
    P[:, pos < 15] += 1.0 * rng.standard_normal((N, int((pos < 15).sum())))       # the first 15 steps blind
    w = dg.window_reset_sensitivity(T, P, None, _windows())
    assert w["early_ratio"] > 10 and w["gain"] > 0.0 and w["n_windows"] == len(_windows())
    flat = dg.window_reset_sensitivity(T, T + 0.1 * rng.standard_normal(T.shape), None, _windows())
    assert 0.7 < flat["early_ratio"] < 1.4 and abs(flat["gain"]) < 0.005          # control: no blind start


def test_window_reset_sensitivity_leaves_a_correct_prediction_unchanged():
    T = _flux()
    w = dg.window_reset_sensitivity(T, T.copy(), None, _windows())
    assert w["gain"] == 0.0


def test_window_positions_count_from_the_first_SCORED_step_of_a_window_with_history():
    pos = dg.window_positions(10, [(0, 2, 6), (4, 6, 10)])
    assert pos.tolist() == [-1, -1, 0, 1, 2, 3, 0, 1, 2, 3]


# ------------------------------------------------------------------------- condition coverage

def _weather(seed=21):
    rng = np.random.default_rng(seed)
    a = 10 * CYCLE + rng.standard_normal(len(DATES))
    b = a + 0.3 * rng.standard_normal(len(DATES))              # two drivers that move together
    c = rng.standard_normal(len(DATES))
    return np.column_stack([a, b, c])


def test_condition_coverage_flags_a_NEW_COMBINATION_inside_every_single_range():
    M = _weather()
    s = YEARS == 2009
    M[s, 1] = 10 * CYCLE[s][::-1] + 0.3 * np.random.default_rng(1).standard_normal(int(s.sum()))   # b no longer follows a
    train = [y for y in range(2000, 2009)]
    env = dg.driver_envelope(M, np.isin(YEARS, train), s)
    assert env["share_steps_outside_any"] < 0.05                                    # one driver at a time: fine
    cov = dg.condition_coverage(M, YEARS, DOY - 1, train, [2009], cycle=365)
    last = cov["feature_sets"][list(cov["feature_sets"])[-1]]
    assert last["rank"][2009] == 1 and last["share_above_threshold"][2009] > 0.3


def test_condition_coverage_ranks_an_ordinary_year_among_the_training_years():
    M = _weather()
    train = [y for y in range(2000, 2009)]
    cov = dg.condition_coverage(M, YEARS, DOY - 1, train, [2009], cycle=365)
    last = cov["feature_sets"][list(cov["feature_sets"])[-1]]
    assert last["rank"][2009] > 1 and last["share_above_threshold"][2009] < 0.15


def test_condition_coverage_holds_a_copy_out_with_its_original():
    M = _weather()
    src, dst = np.flatnonzero(YEARS == 2002), np.flatnonzero(YEARS == 2005)
    M[dst[5:]] = M[src[:len(dst) - 5]]                                             # 2005 is 2002 five steps later
    train = [y for y in range(2000, 2009)]
    cov = dg.condition_coverage(M, YEARS, DOY - 1, train, [2009], cycle=365)
    assert [2002, 2005] in cov["copy_groups"] and 2005 not in cov["ranked_periods"]
    med = cov["feature_sets"]["step"]["median"]
    others = np.median([med[p] for p in cov["ranked_periods"] if p != 2002])
    assert med[2002] > 0.5 * others                    # scored against its own copy it would be near 0


def test_rank_correlation_is_one_for_a_monotone_pair_and_ignores_nonfinite():
    a = np.array([1.0, 2.0, np.nan, 4.0, 5.0])
    assert dg.rank_correlation(a, a ** 3) == pytest.approx(1.0)


# ------------------------------------------------------------------------- the declaration

def _undeclared(classes):
    return sorted(c.__name__ for c in classes if c.STARTS_WINDOWS_BLIND is None)


def test_every_emulator_class_DECLARES_whether_its_windows_start_blind():
    import importlib
    from models.surrogate.base import SurrogateModel
    for mod in ("tiers", "multioutput", "sequence", "spatiotemporal", "graphs", "fields", "operators"):
        importlib.import_module(f"models.surrogate.{mod}")
    todo, found = list(SurrogateModel.__subclasses__()), []
    while todo:
        c = todo.pop()
        todo.extend(c.__subclasses__())
        if c.__module__.startswith("models.surrogate."):
            found.append(c)
    assert len(found) >= 10 and _undeclared(found) == []
    blind = {c.__name__ for c in found if c.STARTS_WINDOWS_BLIND}
    assert blind == {"KGMLEmulator"}

    class Forgotten(SurrogateModel):                                               # negative control
        def fit(self, X, Y, viable=None): return self
        def predict_batch(self, X): return None
        def _save_artifacts(self, directory): pass
    assert _undeclared([Forgotten]) == ["Forgotten"]
