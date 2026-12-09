"""The shared diagnosis of a surrogate's predictions: measurements that show SIGNATURES, never a verdict.

A surrogate build repeats attempts, and each attempt is measured on its VALIDATION partition before
its decision (`build-surrogate`, the build loop and Step 10; `docs/49_Surrogate_Build_Loop_Plan.md`,
Section 6.1). Every measurement here was first written as a case script, once per case, so two
builds computed the same quantity two ways. This module is the one derivation.

Arrays in, plain dicts out; nothing here reads or writes a file. `scripts/diagnose_surrogate.py` is
the command that loads saved predictions and writes `diagnosis.json`, `diagnosis.txt` and a figure.

Shapes. A trajectory target is `(n_cases, n_steps)` for both truth and prediction, over the WHOLE
record the arrays hold; `scored` is a boolean mask over the steps that the measurement reads (the
validation steps). Drivers are `(n_steps, n_drivers)`, shared by every case, as `KGMLEmulator` takes
them. Day of year is `min(tm_yday, 365)`, so 31 December of a leap year shares day 365.

What each measurement detects, and the mechanism it bears on (Step 10's table):

  within_case_skill    the online_inference bar, and the pooled score beside it
  anomaly_skill        skill carried only by a shared seasonal cycle
  own_average_year     how much of the skill a no-network climatology already gives
  event_concentration  a missing driver: error piled into the steps after management or disturbance
  record_trend         a state the inputs do not carry: a trend in the truth across the record
  block_references     the same: an average year from older blocks predicting worse than newer ones
  level_bias           the same: a bias of one sign shared by every arm
  driver_envelope      extrapolation in conditions: scored drivers outside the training range
  repeated_periods     a withheld period that copies a training one, aligned or shifted in time, which the envelope cannot see
  condition_coverage   extrapolation in conditions, jointly and in sequence: how far each scored period's
                       days lie from the training periods' same-season days, against how far each
                       training period lies from the others
  trend_oracle         ESTIMATE: what removing each case's linear error trend would buy (a slow state)
  window_reset_sensitivity  ESTIMATE: what removing a window's blind start would buy, for an emulator
                       whose windows start without the record's past (`STARTS_WINDOWS_BLIND`)
  daily_error, rank_correlation  where the error lands, set against a per-step quantity (novelty)
  training_record      training procedure: a fit stopped by its budget, or selected on cases
  seed_gap             whether a difference between arms is larger than the seeds' own spread
  ranking_diagnosis    offline_search: recall, the Gaussian-error ceiling and s*, regret

The two ESTIMATES are mechanism diagnostics, not ceilings (`build-surrogate` Step 8): each applies
one stated correction to existing predictions, using the truth, and a retrained network can gain
more than the correction reaches, or less. Both leave a correct prediction unchanged.

`signatures` reads a report and says which indicators are present, each with its numbers and the
rule that fired. The rules are PROVISIONAL (two real builds, `SIGNATURE_RULES`), and the mechanism
is the agent's decision: two signatures can show at once, and one outside the table is "other".

`assert_not_final_test` refuses predictions that touch a declared final test, which is read once,
after the artifact is frozen, and never diagnosed on.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from .validate import per_case_r2, summarise_per_case_r2

# The indicator rules `signatures` applies. Each number is what separated the two builds the loop
# was drawn from, not a validated cut-off; a third build is what tests them (docs/49, Section 11).
SIGNATURE_RULES: Dict[str, Dict[str, Any]] = {
    "budget_stopped": {"rule": "not stopped by patience and best epoch at or next to the last"},
    "selected_on_cases": {"rule": "checkpoint selected on cases while the scope is new conditions"},
    "arms_within_seed_noise": {"rule": "a comparison between arms whose gain is not above the larger seed gap"},
    "post_event_concentration": {"min_ratio": 1.5,
                                 "rule": "error share after events / their share of steps >= 1.5 on some target"},
    "record_trend": {"min_frac_per_decade": 0.05,
                     "rule": "|linear trend| >= 5% of the mean per decade on some target"},
    "older_blocks_worse": {"min_gap": 0.10,
                           "rule": "newest block's average year beats the oldest by >= 0.10 R2 on some target"},
    "shared_bias_sign": {"min_abs": 0.05, "min_arms": 2,
                         "rule": "two or more arms, every arm's bias of one sign, |median bias| >= 5% on some target"},
    "drivers_outside_envelope": {"min_share": 0.05,
                                 "rule": ">= 5% of scored steps have a driver outside the training range"},
    "scored_period_copies_reference": {"rule": "a scored period's drivers correlate above the threshold with a reference period's"},
    "window_reset": {"min_ratio": 1.5,
                     "rule": "error in a window's first steps / error a month in >= 1.5 on some target"},
    "scored_period_novel": {"min_share": 0.15,
                            "rule": "a scored period has >= 15% of its steps beyond the training periods' 95th-percentile novelty"},
    "scored_period_ordinary": {"rule": "every scored period's share of novel steps is at or below the training periods' median share"},
    "ranking_resolution": {"min_s_over_needed": 3.0,
                           "rule": "median error / s* >= 3 over the targets, and observed recall below the bar on V"},
}


# ------------------------------------------------------------------------------------------------
# small helpers
# ------------------------------------------------------------------------------------------------

def as_dates(values: Iterable[Any]) -> List[dt.date]:
    """ISO strings, numpy strings or dates -> a list of `datetime.date`."""
    out = []
    for v in values:
        out.append(v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v)[:10]))
    return out


def day_of_year(dates: Sequence[dt.date], fold_leap_day: bool = True) -> np.ndarray:
    """(T,) day of year. By default 31 December of a leap year is folded onto day 365, so every day
    of year has a value in every year; `fold_leap_day=False` keeps day 366, which only leap years have."""
    return np.array([min(d.timetuple().tm_yday, 365) if fold_leap_day else d.timetuple().tm_yday
                     for d in dates])


def years_of(dates: Sequence[dt.date]) -> np.ndarray:
    return np.array([d.year for d in dates])


def post_event_mask(dates: Sequence[dt.date], events: Iterable[dt.date], window: int) -> np.ndarray:
    """(T,) True on each step within `window` days after an event, the event's own day included."""
    ev = sorted(set(events))
    return np.array([any(0 <= (d - e).days < window for e in ev) for d in dates])


def _check_pair(truth: np.ndarray, pred: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    truth = np.asarray(truth, dtype="f8")
    pred = np.asarray(pred, dtype="f8")
    if truth.ndim != 2 or truth.shape != pred.shape:
        raise ValueError(f"truth and prediction must be (n_cases, n_steps) of one shape; got "
                         f"{truth.shape} and {pred.shape}")
    return truth, pred


def _mask(m: Optional[np.ndarray], n: int, what: str) -> np.ndarray:
    if m is None:
        return np.ones(n, bool)
    m = np.asarray(m)
    if m.dtype != bool or m.shape != (n,):
        raise ValueError(f"{what} must be a boolean mask of shape ({n},); got {m.dtype} {m.shape}")
    return m


# ------------------------------------------------------------------------------------------------
# the measurements
# ------------------------------------------------------------------------------------------------

def within_case_skill(truth: np.ndarray, pred: np.ndarray, scored: Optional[np.ndarray] = None,
                      bar: float = 0.9) -> Dict[str, Any]:
    """`summarise_per_case_r2` on the scored steps: the online_inference bar, with the pooled R2 beside it."""
    truth, pred = _check_pair(truth, pred)
    s = _mask(scored, truth.shape[1], "scored")
    return summarise_per_case_r2(truth[:, s], pred[:, s], bar)


def anomaly_skill(truth: np.ndarray, pred: np.ndarray, doy: np.ndarray,
                  scored: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """Within-case R2 after removing each case's own mean day-of-year cycle, taken from the TRUTH over
    the whole record held. A shared seasonal cycle inflates within-case skill; this score cannot be
    carried by the cycle alone."""
    truth, pred = _check_pair(truth, pred)
    s = _mask(scored, truth.shape[1], "scored")
    doy = np.asarray(doy)
    clim = np.zeros_like(truth)
    for k in np.unique(doy):
        m = doy == k
        clim[:, m] = truth[:, m].mean(axis=1, keepdims=True)
    pc = per_case_r2((truth - clim)[:, s], (pred - clim)[:, s])
    return {"anomaly_r2_median": float(np.nanmedian(pc)) if np.isfinite(pc).any() else float("nan"),
            "n_cases_scored": int(np.isfinite(pc).sum())}


def own_average_year(truth: np.ndarray, doy: np.ndarray, reference: np.ndarray,
                     scored: np.ndarray, bar: float = 0.9) -> Dict[str, Any]:
    """A reference with no network in it: each case's own truth averaged by day of year over the
    `reference` steps (usually the training period), scored on the `scored` steps like a prediction.
    A day of year with no reference step leaves that step unpredicted, which counts against it."""
    truth = np.asarray(truth, dtype="f8")
    n = truth.shape[1]
    ref, s = _mask(reference, n, "reference"), _mask(scored, n, "scored")
    doy = np.asarray(doy)
    clim = np.full((truth.shape[0], int(s.sum())), np.nan)
    sd = doy[s]
    for k in np.unique(sd):
        m = ref & (doy == k)
        if m.any():
            clim[:, sd == k] = truth[:, m].mean(axis=1, keepdims=True)
    out = summarise_per_case_r2(truth[:, s], clim, bar)
    out["n_reference_steps"] = int(ref.sum())
    return out


def event_concentration(truth: np.ndarray, pred: np.ndarray, scored: np.ndarray,
                        post: np.ndarray) -> Dict[str, Any]:
    """The share of squared error (summed over cases) in the post-event steps of the scored steps,
    over those steps' share. Near 1 is no concentration; well above 1 on withheld conditions, and
    near 1 on seen ones, is the missing-driver signature."""
    truth, pred = _check_pair(truth, pred)
    n = truth.shape[1]
    s, p = _mask(scored, n, "scored"), _mask(post, n, "post")
    e2 = ((pred - truth) ** 2).sum(axis=0)[s]
    pw = p[s]
    if not pw.any() or pw.all():
        return {"concentration": float("nan"), "share_of_steps_post_event": float(pw.mean()),
                "n_post_event_steps": int(pw.sum()), "n_scored_steps": int(s.sum()),
                "note": "no contrast: every scored step is post-event, or none is"}
    share_err, share_steps = e2[pw].sum() / e2.sum(), pw.mean()
    return {"concentration": float(share_err / share_steps),
            "share_of_steps_post_event": float(share_steps),
            "share_of_sq_error_post_event": float(share_err),
            "rmse_post_event": float(np.sqrt(e2[pw].mean() / truth.shape[0])),
            "rmse_other_steps": float(np.sqrt(e2[~pw].mean() / truth.shape[0])),
            "n_post_event_steps": int(pw.sum()), "n_scored_steps": int(s.sum())}


def record_trend(truth: np.ndarray, periods: np.ndarray) -> Dict[str, Any]:
    """The cases' median total per period (a year, usually) over the whole record, and its linear trend.

    A trend that is a sizeable share of the mean per decade means the system drifts across the
    record, which an emulator whose windows restart from a fresh state can follow only through an
    input that carries it."""
    truth = np.asarray(truth, dtype="f8")
    periods = np.asarray(periods)
    labels = np.unique(periods)
    tot = np.array([float(np.median(truth[:, periods == p].sum(axis=1))) for p in labels])
    x = labels.astype(float)
    slope = float(np.polyfit(x, tot, 1)[0]) if len(labels) >= 3 else float("nan")
    mean = float(tot.mean())
    return {"periods": [int(p) if float(p).is_integer() else float(p) for p in labels],
            "median_total": [float(t) for t in tot], "slope_per_period": slope, "mean_total": mean,
            "frac_of_mean_per_decade": (10 * slope / abs(mean)) if mean else float("nan")}


def block_references(truth: np.ndarray, years: np.ndarray, doy: np.ndarray,
                     blocks: Mapping[str, Tuple[int, int]], scored: np.ndarray,
                     bar: float = 0.9) -> Dict[str, float]:
    """`own_average_year` built from each block of years in turn, scored on the same steps. Blocks of
    EQUAL length isolate age from count: an oldest block that scores well below the newest says the
    older years differ from the scored ones in a way the drivers do not explain."""
    years = np.asarray(years)
    return {label: own_average_year(truth, doy, (years >= y0) & (years <= y1), scored, bar)["r2"]
            for label, (y0, y1) in blocks.items()}


def level_bias(truth: np.ndarray, pred: np.ndarray, scored: Optional[np.ndarray] = None) -> float:
    """The median over cases of (mean prediction - mean truth) / |mean truth| on the scored steps."""
    truth, pred = _check_pair(truth, pred)
    s = _mask(scored, truth.shape[1], "scored")
    t, p = truth[:, s].mean(axis=1), pred[:, s].mean(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = (p - t) / np.abs(t)
    return float(np.nanmedian(r[np.isfinite(r)])) if np.isfinite(r).any() else float("nan")


def driver_envelope(drivers: np.ndarray, train: np.ndarray, scored: np.ndarray,
                    names: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """The share of scored steps with at least one driver outside its range over the training steps,
    and the share per driver. A period that copies a training one lies INSIDE this envelope, which
    is why `repeated_periods` exists beside it."""
    M = np.asarray(drivers, dtype="f8")
    if M.ndim != 2:
        raise ValueError(f"drivers must be (n_steps, n_drivers), shared by every case; got {M.shape}")
    tr, s = _mask(train, len(M), "train"), _mask(scored, len(M), "scored")
    lo, hi = np.nanmin(M[tr], axis=0), np.nanmax(M[tr], axis=0)
    out = (M[s] < lo) | (M[s] > hi)
    names = list(names) if names is not None else [f"d{j}" for j in range(M.shape[1])]
    return {"share_steps_outside_any": float(out.any(axis=1).mean()) if s.any() else float("nan"),
            "share_by_driver": {n: float(out[:, j].mean()) for j, n in enumerate(names)},
            "n_scored_steps": int(s.sum())}


def repeated_periods(series: np.ndarray, labels: np.ndarray, threshold: float = 0.9,
                     max_shift: int = 60) -> Dict[str, Any]:
    """Pairs of periods whose driver ANOMALIES correlate above `threshold`, at any shift up to
    `max_shift` steps.

    Each period (a year, usually) is cut to the shortest period's length; each driver is reduced to
    its anomaly from the mean over periods at the same position, so the seasonal cycle, which every
    year shares, cannot make two distinct years look alike. The pair's correlation is the MEDIAN of
    its per-driver correlations, so a period counts as a copy when most of its drivers copy, and a few
    columns that differ by design (a management schedule) cannot hide it. A forcing record that
    repeats a year under another label shows as a pair near 1. A copy can also
    be MOVED in time, so each pair is compared with the later period displaced by every shift in
    `[-max_shift, max_shift]` over their overlap, and the best shift is reported with the pair. A
    copy of only part of a period still scores below the threshold.
    """
    X = np.asarray(series, dtype="f8")
    if X.ndim == 1:
        X = X[:, None]
    labels = np.asarray(labels)
    periods = list(dict.fromkeys(labels.tolist()))
    if len(periods) < 3:
        raise ValueError("repeated_periods needs at least three periods: with two, each anomaly is "
                         "the other's negative and the correlation says nothing")
    L = min(int((labels == p).sum()) for p in periods)
    R = np.stack([X[labels == p][:L] for p in periods])            # (P, L, D)
    clim = R.mean(axis=0)                                           # (L, D), the shared seasonal cycle
    smax = max(0, min(int(max_shift), L // 2))

    def corr(a, b):
        # one correlation per driver, then their median: a minority of columns that differ by design
        # (a management schedule beside the weather) cannot hide a copy, as one pooled value lets them
        a, b = a - a.mean(axis=0), b - b.mean(axis=0)
        den = np.sqrt((a * a).sum(axis=0) * (b * b).sum(axis=0))
        ok = den > 0
        return float(np.median((a * b).sum(axis=0)[ok] / den[ok])) if ok.any() else 0.0

    pairs = []
    for i in range(len(periods)):
        for j in range(i + 1, len(periods)):
            best_r, best_s = -1.0, 0
            for s in range(-smax, smax + 1):        # the later period's step t + s pairs with step t
                # both sides lose the SAME cycle, the one at the earlier period's positions, so a moved
                # copy is compared like for like; at s = 0 this is the aligned anomaly comparison
                a0, a1 = (0, L - s) if s >= 0 else (-s, L)
                c = clim[a0:a1]
                r = corr(R[i, a0:a1] - c, R[j, a0 + s:a1 + s] - c)
                if r > best_r:
                    best_r, best_s = r, s
            if best_r > threshold:
                pairs.append({"earlier": periods[i], "later": periods[j], "r": best_r, "shift": best_s})
    copies = sorted({p["later"] for p in pairs})
    return {"threshold": threshold, "max_shift": smax, "steps_compared": L, "pairs": pairs,
            "later_copies": copies,
            "distinct": [p for p in periods if p not in copies]}


def _trailing_within(Z: np.ndarray, labels: np.ndarray, n: int) -> np.ndarray:
    """Each row's mean over the previous `n` rows of the same period, itself included; a period's
    first rows average what the period has so far, so no period reads another's values."""
    out = np.empty_like(Z)
    for p in dict.fromkeys(labels.tolist()):
        idx = np.flatnonzero(labels == p)
        c = np.cumsum(Z[idx], axis=0)
        s = c.copy()
        s[n:] = c[n:] - c[:-n]
        out[idx] = s / np.minimum(np.arange(1, len(idx) + 1), n)[:, None]
    return out


def _nearest(Q: np.ndarray, qpos: np.ndarray, R: np.ndarray, rpos: np.ndarray, window: int,
             cycle: int) -> np.ndarray:
    """Each query row's distance, per feature, to the nearest reference row within `window`
    positions of its own (circular over `cycle`)."""
    out = np.empty(len(Q))
    for i in range(len(Q)):
        gap = np.abs(rpos - qpos[i])
        gap = np.minimum(gap, cycle - gap)
        r = R[gap <= window]
        out[i] = np.sqrt(((r - Q[i]) ** 2).sum(axis=1).min() / Q.shape[1]) if len(r) else np.nan
    return out


def condition_coverage(drivers: np.ndarray, periods: np.ndarray, positions: np.ndarray,
                       train_periods: Sequence[Any], scored_periods: Sequence[Any],
                       horizons: Sequence[int] = (30, 90), season_window: int = 30,
                       cycle: Optional[int] = None, quantile: float = 0.95,
                       copy_threshold: float = 0.9, max_shift: int = 60) -> Dict[str, Any]:
    """How far each scored period's conditions lie from the training periods', jointly and in
    sequence, measured against how far each training period lies from the others.

    `driver_envelope` asks whether any driver leaves its range; a period can stay inside every
    range and still be a new combination or a new order. Here each step is the vector of all
    drivers, z-scored on the training steps, then with each driver's trailing mean over each of
    `horizons` steps appended (within the period, so no period reads another's): the feature sets
    are the step alone, then the step with each horizon in turn. A step's NOVELTY is its distance,
    per feature, to the nearest training step within `season_window` positions of its own position
    in the period (circular over `cycle`, default the largest position plus one).

    The yardstick is each training period scored against the other training periods. Periods that
    copy each other (`repeated_periods`, at every shift up to `max_shift`) are held out together,
    and a later copy is left out of the ranking, so no period is scored against its own copy. A
    scored period is scored against every subset that leaves out one group of training periods, and
    the distances are averaged, so a larger reference never favours it.

    Returns, per feature set: each ranked period's median novelty and share of steps above the
    training periods' `quantile`, and each scored period's rank among the ranked training periods
    (1 = the most novel). `_novelty_by_step` holds the fullest set's novelty on the scored periods'
    steps (NaN elsewhere), for setting error against it; it is an array, not for a JSON report."""
    D = np.asarray(drivers, dtype="f8")
    if D.ndim == 1:
        D = D[:, None]
    periods = np.asarray(periods)
    positions = np.asarray(positions).astype(int)
    train = [p for p in dict.fromkeys(train_periods) if np.any(periods == p)]
    scored = [p for p in dict.fromkeys(scored_periods) if np.any(periods == p) and p not in train]
    if len(train) < 3 or not scored:
        raise ValueError("condition_coverage needs three or more training periods and a scored period "
                         "outside them")
    keep = np.isin(periods, train + scored)
    tr = np.isin(periods, train)
    mu, sd = D[tr].mean(axis=0), D[tr].std(axis=0)
    ok = sd > 0
    Z = np.zeros_like(D)
    Z[:, ok] = (D[:, ok] - mu[ok]) / sd[ok]
    Z = Z[:, ok]
    cyc = int(cycle) if cycle else int(positions.max()) + 1
    feats = [Z]
    for h in horizons:
        feats.append(np.hstack([feats[-1], _trailing_within(Z, periods, int(h))]))
    names = ["step"] + ["step+" + "+".join(str(h) for h in horizons[:k + 1]) for k in range(len(horizons))]
    rp = repeated_periods(D[keep], periods[keep], copy_threshold, max_shift)
    parent = {p: p for p in train}

    def root(p):
        while parent[p] != p:
            p = parent[p]
        return p
    for q in rp["pairs"]:
        if q["earlier"] in parent and q["later"] in parent:
            parent[root(q["later"])] = root(q["earlier"])
    groups: Dict[Any, List[Any]] = {}
    for p in train:
        groups.setdefault(root(p), []).append(p)
    groups_l = list(groups.values())
    later = {q["later"] for q in rp["pairs"] if q["earlier"] in parent and q["later"] in parent}
    ranked = [p for p in train if p not in later]
    sets: Dict[str, Any] = {}
    novelty_by_step = np.full(len(periods), np.nan)
    for name, F in zip(names, feats):
        per: Dict[Any, np.ndarray] = {}
        for g in groups_l:
            ref = np.isin(periods, [p for p in train if p not in g])
            for p in g:
                q = periods == p
                per[p] = _nearest(F[q], positions[q], F[ref], positions[ref], season_window, cyc)
        thr = float(np.nanquantile(np.concatenate([per[p] for p in ranked]), quantile))
        for p in scored:
            q = periods == p
            per[p] = np.nanmean([_nearest(F[q], positions[q], F[np.isin(periods, [x for x in train if x not in g])],
                                          positions[np.isin(periods, [x for x in train if x not in g])],
                                          season_window, cyc) for g in groups_l], axis=0)
            if name == names[-1]:
                novelty_by_step[q] = per[p]
        med = {p: float(np.nanmedian(per[p])) for p in ranked + scored}
        share = {p: float(np.nanmean(per[p] > thr)) for p in ranked + scored}
        sets[name] = {"threshold": thr, "median": med, "share_above_threshold": share,
                      "rank": {p: 1 + sum(med[r] > med[p] for r in ranked) for p in scored},
                      "n_ranked": len(ranked) + 1}
    return {"feature_sets": sets, "horizons": list(horizons), "season_window": season_window, "cycle": cyc,
            "quantile": quantile, "train_periods": train, "scored_periods": scored, "ranked_periods": ranked,
            "copy_pairs": rp["pairs"], "copy_groups": [g for g in groups_l if len(g) > 1],
            "n_drivers": int(Z.shape[1]), "_novelty_by_step": novelty_by_step}


def trend_oracle(truth: np.ndarray, pred: np.ndarray, scored: Optional[np.ndarray] = None,
                 bar: float = 0.9) -> Dict[str, Any]:
    """ESTIMATE of what carrying a slow state could explain: each case's error over the scored steps
    loses its own least-squares linear trend in time, and the within-case skill is scored before and
    after. A correct prediction has no error trend and is left unchanged. A case with a non-finite
    value on a scored step is left as it is and counted, so it still fails the bar afterwards."""
    truth, pred = _check_pair(truth, pred)
    s = _mask(scored, truth.shape[1], "scored")
    t = np.flatnonzero(s).astype("f8")
    T, P = truth[:, s], pred[:, s]
    e = P - T
    ok = np.isfinite(e).all(axis=1)
    C = P.copy()
    if ok.any() and len(t) >= 2:
        A = np.vstack([t, np.ones_like(t)]).T
        coef = np.linalg.lstsq(A, e[ok].T, rcond=None)[0]
        C[ok] = P[ok] - (A @ coef).T
    before, after = summarise_per_case_r2(T, P, bar)["r2"], summarise_per_case_r2(T, C, bar)["r2"]
    return {"r2_before": before, "r2_after": after, "gain": after - before,
            "n_cases_nonfinite": int((~ok).sum()),
            "correction": "each case's linear trend in its error over the scored steps, removed",
            "assumption": "a slow state the inputs do not carry shows as a straight-line drift in the "
                          "error; a retrained network can gain more or less than this"}


def window_positions(n_steps: int, windows: Sequence[Sequence[int]]) -> np.ndarray:
    """(T,) each step's position in its window, counted from the window's first scored step; -1 for
    a step in no window. `windows` are (start, end) or (history start, start, end), as
    `sequence.cut_windows` and `KGMLEmulator` give them."""
    pos = np.full(int(n_steps), -1)
    for w in windows:
        s, e = (w[0], w[1]) if len(w) == 2 else (w[1], w[2])
        pos[s:e] = np.arange(e - s)
    return pos


def window_reset_sensitivity(truth: np.ndarray, pred: np.ndarray, scored: Optional[np.ndarray],
                             windows: Sequence[Sequence[int]],
                             early_bins: Sequence[Tuple[int, int]] = ((0, 15), (15, 30)),
                             reference: Tuple[int, int] = (30, 60), bar: float = 0.9,
                             profile_bins: Sequence[Tuple[int, int]] = ((0, 15), (15, 30), (30, 60),
                                                                         (60, 180), (180, 100000))
                             ) -> Dict[str, Any]:
    """For an emulator whose windows start blind: how much worse a window's first steps are than
    steps a month in, and an ESTIMATE of what removing that would buy.

    The error profile is the mean squared error over the scored steps in each position bin, over
    the cases' mean variance (the share of variance left unexplained if the bin were the record).
    The estimate scales each early bin's residuals down to the `reference` bin's mean squared error
    (never up) and re-scores the within-case skill. The early positions of a window share a season
    with the reference positions only when windows start at the same point in the year; a window
    started elsewhere compares unlike seasons, which the profile shows. A prediction with no early
    excess is left unchanged."""
    truth, pred = _check_pair(truth, pred)
    s = _mask(scored, truth.shape[1], "scored")
    pos = window_positions(truth.shape[1], windows)
    r = pred - truth

    def mse(m: np.ndarray) -> float:
        v = r[:, m]
        v = v[np.isfinite(v)]
        return float(np.mean(v ** 2)) if v.size else float("nan")
    var = float(np.nanmean(np.nanvar(truth[:, s], axis=1)))
    profile = [{"positions": [a, b], "n_steps": int((s & (pos >= a) & (pos < b)).sum()),
                "mse_over_variance": mse(s & (pos >= a) & (pos < b)) / var if var > 0 else float("nan")}
               for a, b in profile_bins]
    ref = mse(s & (pos >= reference[0]) & (pos < reference[1]))
    q = r.copy()
    early = []
    for a, b in early_bins:
        m = s & (pos >= a) & (pos < b)
        e = mse(m)
        scale = float(np.sqrt(min(1.0, ref / e))) if (np.isfinite(e) and e > 0 and np.isfinite(ref)) else 1.0
        q[:, m] *= scale
        early.append({"positions": [a, b], "n_steps": int(m.sum()), "mse_over_reference": e / ref
                      if np.isfinite(ref) and ref > 0 else float("nan"), "scale": scale})
    before = summarise_per_case_r2(truth[:, s], pred[:, s], bar)["r2"]
    after = summarise_per_case_r2(truth[:, s], (truth + q)[:, s], bar)["r2"]
    return {"early_ratio": early[0]["mse_over_reference"] if early else float("nan"),
            "early_bins": early, "reference": list(reference), "profile": profile,
            "r2_before": before, "r2_after": after, "gain": after - before, "n_windows": len(windows),
            "correction": "each early bin's residuals scaled down to the reference bin's mean squared error",
            "assumption": "removing the blind start helps the early steps only, and only down to the error "
                          "a month in; a real fix can also help later steps"}


def daily_error(truth: np.ndarray, pred: np.ndarray, scored: Optional[np.ndarray] = None) -> np.ndarray:
    """(n_scored,) the median over cases of each case's absolute error, in units of that case's own
    standard deviation over the scored steps."""
    truth, pred = _check_pair(truth, pred)
    s = _mask(scored, truth.shape[1], "scored")
    T, P = truth[:, s], pred[:, s]
    sd = np.nanstd(T, axis=1, keepdims=True)
    sd[sd == 0] = np.nan
    return np.nanmedian(np.abs(P - T) / sd, axis=0)


def rank_correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman's rank correlation over the positions where both are finite."""
    a, b = np.asarray(a, dtype="f8"), np.asarray(b, dtype="f8")
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 3:
        return float("nan")
    ra = np.argsort(np.argsort(a[m])).astype("f8")
    rb = np.argsort(np.argsort(b[m])).astype("f8")
    return float(np.corrcoef(ra, rb)[0, 1])


def training_record(fit_info: Mapping[str, Any], scope: Optional[str] = None) -> Dict[str, Any]:
    """What `fit_info.json` says about the training procedure.

    `best_epoch` counts from 0 and `epochs_run` is the number run, so the last epoch is
    `epochs_run - 1`. A fit whose best epoch is at or next to the last, and which patience did not
    stop, was stopped by its budget: it has not converged (Step 6). For a scope of new conditions a
    checkpoint selected on CASES is the selection fault of `memory/dev_logs_adapterkit/20260923j_*`."""
    best, run = fit_info.get("best_epoch"), fit_info.get("epochs_run")
    patience = bool(fit_info.get("stopped_by_patience", False))
    sel = str(fit_info.get("selected_on", ""))
    out = {"best_epoch": best, "epochs_run": run, "stopped_by_patience": patience, "selected_on": sel}
    if best is not None and run is not None:
        out["budget_stopped"] = bool((not patience) and best >= run - 2)
    if scope is not None:
        out["selected_on_cases_for_new_conditions"] = bool(scope == "new conditions"
                                                           and "case" in sel.lower())
    return out


def seed_gap(values: Mapping[str, Mapping[str, float]],
             order: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """`values[arm][seed]` -> each arm's mean and seed gap (max - min over its seeds), and for each
    consecutive pair of arms in `order`, the gain beside the larger seed gap of the two. A gain not
    above that gap cannot be told from seed noise."""
    order = list(order) if order is not None else list(values)
    arms = {}
    for a in order:
        v = [float(x) for x in values[a].values()]
        arms[a] = {"mean": float(np.mean(v)), "seed_gap": float(max(v) - min(v)) if len(v) > 1 else float("nan"),
                   "n_seeds": len(v)}
    comps = []
    for lo, hi in zip(order[:-1], order[1:]):
        gain = arms[hi]["mean"] - arms[lo]["mean"]
        noise = max(arms[lo]["seed_gap"], arms[hi]["seed_gap"])
        comps.append({"from": lo, "to": hi, "gain": gain, "seed_noise": noise,
                      "beyond_noise": bool(np.isfinite(noise) and gain > noise),
                      "drop_beyond_noise": bool(np.isfinite(noise) and -gain > noise)})
    return {"arms": arms, "comparisons": comps}


# ------------------------------------------------------------------------------------------------
# offline_search: ranking, its Gaussian-error ceiling, and regret
# ------------------------------------------------------------------------------------------------

def _recall(a: np.ndarray, b: np.ndarray, k: int) -> float:
    return len(set(np.argsort(a)[:k]) & set(np.argsort(b)[:k])) / k


def _ceiling(signed: np.ndarray, s_grid: np.ndarray, rng: np.random.Generator, draws: int,
             k: int) -> np.ndarray:
    """Top-k recall of |signed + s eps| against |signed| (the max over targets when 2-D): mean, p10, p90."""
    truth = np.abs(signed) if signed.ndim == 1 else np.abs(signed).max(axis=1)
    out = []
    for s in s_grid:
        r = []
        for _ in range(draws):
            noisy = np.abs(signed + s * rng.standard_normal(signed.shape))
            r.append(_recall(noisy if noisy.ndim == 1 else noisy.max(axis=1), truth, k))
        out.append((np.mean(r), np.percentile(r, 10), np.percentile(r, 90)))
    return np.array(out)


def _s_at(curve: np.ndarray, s_grid: np.ndarray, level: float) -> float:
    """The largest s at which the mean ceiling is still >= level, interpolated in log s."""
    m = curve[:, 0]
    above = np.where(m >= level)[0]
    if len(above) == 0:
        return float("nan")
    i = above[-1]
    if i == len(s_grid) - 1:
        return float(s_grid[-1])
    x0, x1 = np.log(s_grid[i]), np.log(s_grid[i + 1])
    return float(np.exp(x0 + (level - m[i]) * (x1 - x0) / (m[i + 1] - m[i])))


def _at(curve: np.ndarray, s_grid: np.ndarray, s: float) -> List[float]:
    return [float(np.interp(np.log(s), np.log(s_grid), curve[:, c])) for c in range(3)]


def ranking_diagnosis(pred: np.ndarray, truth: np.ndarray, observed: Sequence[float],
                      half_width: Sequence[float], names: Optional[Sequence[str]] = None,
                      k: int = 10, bar: float = 0.5, n_best: int = 50,
                      s_grid: Optional[np.ndarray] = None, draws: int = 400,
                      seed: int = 20261022) -> Dict[str, Any]:
    """For an offline_search surrogate: how well it ranks, what an unbiased surrogate of its error
    would reach, and what its failure costs.

    `pred`, `truth` are (n_cases, n_targets) scored scalars; `observed` and `half_width` are each
    target's observation and its band half-width in the same units. Per target and on V, the worst
    target's distance (the max over targets of |y - o| / half-width):
      s            the error in half-widths, RMS over cases; `s_on_best` the same on the n_best cases
                   nearest the observation; `bias` the mean signed error
      recall       the observed top-k recall
      ceiling      the expected top-k recall of a surrogate with independent Gaussian error s on these
                   truths (mean, p10, p90 over `draws`); `s_star` the error at which it reaches `bar`
      regret       how far the surrogate's first pick is from the best case, in half-widths
    and the composite misfit RMSRE (root mean square of y / o - 1 over targets): its recall.

    s* EXPLAINS a ranking failure and does not prove one: errors that track the truth can rank
    better than the independent-error model predicts (build-surrogate Step 4).
    The ceiling curves are drawn in target order then V from one generator seeded `seed`, so a
    caller with the same inputs gets the same s* as an earlier script that did the same.
    """
    P, T = np.asarray(pred, dtype="f8"), np.asarray(truth, dtype="f8")
    if P.ndim != 2 or P.shape != T.shape:
        raise ValueError(f"pred and truth must be (n_cases, n_targets) of one shape; got {P.shape}, {T.shape}")
    o, u = np.asarray(observed, dtype="f8"), np.asarray(half_width, dtype="f8")
    if o.shape != (T.shape[1],) or u.shape != o.shape or np.any(u <= 0):
        raise ValueError("observed and half_width need one positive half-width per target")
    names = list(names) if names is not None else [f"t{j}" for j in range(T.shape[1])]
    s_grid = np.logspace(-2.5, 0.8, 45) if s_grid is None else np.asarray(s_grid, dtype="f8")
    signed = (T - o) / u
    vtrue, Vtrue = np.abs(signed), np.abs(signed).max(axis=1)
    err = (P - T) / u
    vhat, Vhat = np.abs(P - o) / u, (np.abs(P - o) / u).max(axis=1)
    rng = np.random.default_rng(seed)
    curves = {n: _ceiling(signed[:, j], s_grid, rng, draws, k) for j, n in enumerate(names)}
    curves["V"] = _ceiling(signed, s_grid, rng, draws, k)
    s_star = {n: _s_at(c, s_grid, bar) for n, c in curves.items()}

    def regret(vh: np.ndarray, vt: np.ndarray) -> Dict[str, Any]:
        pick = int(np.argmin(vh))
        return {"best_true": float(vt.min()), "pick_true": float(vt[pick]),
                "regret": float(vt[pick] - vt.min()), "pick_true_rank": int((vt < vt[pick]).sum()) + 1,
                "pick_inside_band": bool(vt[pick] <= 1.0)}

    per = {}
    for j, n in enumerate(names):
        s = float(np.sqrt(np.mean(err[:, j] ** 2)))
        edge = np.argsort(vtrue[:, j])[:n_best]
        c = _at(curves[n], s_grid, s)
        per[n] = {"s": s, "s_on_best": float(np.sqrt(np.mean(err[edge, j] ** 2))),
                  "bias": float(np.mean(err[:, j])), "recall": _recall(vhat[:, j], vtrue[:, j], k),
                  "ceiling_mean": c[0], "ceiling_p10": c[1], "ceiling_p90": c[2],
                  "s_star": s_star[n], "s_over_needed": s / s_star[n] if s_star[n] > 0 else float("nan"),
                  **regret(vhat[:, j], vtrue[:, j])}
    sV = float(np.sqrt(np.mean(err ** 2)))
    cV = _at(curves["V"], s_grid, sV)
    rm_p = np.sqrt(np.mean((P / o - 1) ** 2, axis=1))
    rm_t = np.sqrt(np.mean((T / o - 1) ** 2, axis=1))
    return {"k": k, "bar": bar, "n_cases": int(len(T)), "targets": per,
            "V": {"s": sV, "recall": _recall(Vhat, Vtrue, k), "ceiling_mean": cV[0],
                  "ceiling_p10": cV[1], "ceiling_p90": cV[2], "s_star": s_star["V"],
                  "s_over_needed": sV / s_star["V"] if s_star["V"] > 0 else float("nan"),
                  **regret(Vhat, Vtrue)},
            "composite_rmsre": {"recall": _recall(rm_p, rm_t, k), **regret(rm_p, rm_t)}}


# ------------------------------------------------------------------------------------------------
# the final test, and the signatures
# ------------------------------------------------------------------------------------------------

def _in_periods(dates: Sequence[dt.date], periods: Any) -> np.ndarray:
    if periods == "all":
        return np.ones(len(dates), bool)
    m = np.zeros(len(dates), bool)
    for a, b in periods or []:
        a, b = as_dates([a])[0], as_dates([b])[0]
        m |= np.array([a <= d <= b for d in dates])
    return m


def assert_not_final_test(cases: Sequence[Any], dates: Optional[Sequence[dt.date]],
                          scored: Optional[np.ndarray], final_test: Optional[Mapping[str, Any]]) -> None:
    """Refuse predictions whose scored cells touch the declared final test.

    `final_test` is `{"cases": [...] or "all", "periods": [[start, end], ...] or "all"}`, as a build's
    ledger declares it. A cell (case, step) is in the final test when its case is among the final
    test's cases AND its step is in one of its periods. A validation period on the same cases, or the
    same period on other cases, is allowed; the final test itself is read once, for the verdict, and
    never diagnosed on (build-surrogate, the build loop)."""
    if not final_test:
        return
    fc = final_test.get("cases", "all")
    fp = final_test.get("periods", "all")
    if fc == "all" and fp == "all":
        raise ValueError("a final test of every case over every period leaves nothing to validate on")
    case_hit = np.ones(len(cases), bool) if fc == "all" else np.isin(np.asarray(cases).astype(str),
                                                                       np.asarray(fc).astype(str))
    if dates is None:
        if fp != "all" and case_hit.any():
            raise ValueError("the final test names periods but these predictions carry no dates, so "
                             "it cannot be shown that they avoid it")
        step_hit = np.ones(1, bool)
    else:
        s = _mask(scored, len(dates), "scored")
        step_hit = _in_periods(dates, fp) & s
    if case_hit.any() and step_hit.any():
        raise ValueError(f"these predictions touch the final test: {int(case_hit.sum())} of its cases "
                         f"over {int(step_hit.sum())} of its scored steps. The final test is read once, "
                         "after the artifact is frozen, and never diagnosed on; diagnose on validation")


def signatures(report: Mapping[str, Any], rules: Mapping[str, Mapping[str, Any]] = SIGNATURE_RULES
               ) -> List[Dict[str, Any]]:
    """Which indicators a diagnosis report shows, each with the numbers behind it and the rule.

    `report` is what `scripts/diagnose_surrogate.py` assembles: per arm and target the measurements
    above. Never a verdict: the list says what is present, and the mechanism is the agent's call."""
    found: List[Dict[str, Any]] = []
    arms = report.get("arms", {})
    for arm, a in arms.items():
        tr = a.get("training_record") or {}
        if tr.get("budget_stopped"):
            found.append({"indicator": "budget_stopped", "mechanism": "training procedure", "arm": arm,
                          "numbers": {k: tr.get(k) for k in ("best_epoch", "epochs_run")},
                          "rule": rules["budget_stopped"]["rule"]})
        if tr.get("selected_on_cases_for_new_conditions"):
            found.append({"indicator": "selected_on_cases", "mechanism": "training procedure", "arm": arm,
                          "numbers": {"selected_on": tr.get("selected_on")},
                          "rule": rules["selected_on_cases"]["rule"]})
        conc = {t: v.get("event_concentration", {}).get("concentration")
                for t, v in a.get("targets", {}).items()}
        hits = {t: c for t, c in conc.items() if c is not None and np.isfinite(c)
                and c >= rules["post_event_concentration"]["min_ratio"]}
        if hits:
            found.append({"indicator": "post_event_concentration", "mechanism": "missing driver",
                          "arm": arm, "numbers": hits, "rule": rules["post_event_concentration"]["rule"]})
        env = a.get("driver_envelope") or report.get("driver_envelope")
        if env and env.get("share_steps_outside_any", 0) >= rules["drivers_outside_envelope"]["min_share"]:
            found.append({"indicator": "drivers_outside_envelope", "mechanism": "extrapolation in conditions",
                          "arm": arm, "numbers": {"share_steps_outside_any": env["share_steps_outside_any"]},
                          "rule": rules["drivers_outside_envelope"]["rule"]})
    for t, sg in (report.get("seed_gap") or {}).items():
        for comp in sg.get("comparisons", []):
            if not comp["beyond_noise"] and not comp["drop_beyond_noise"]:
                found.append({"indicator": "arms_within_seed_noise", "mechanism": "training procedure",
                              "target": t, "numbers": comp, "rule": rules["arms_within_seed_noise"]["rule"]})
    tr_ = report.get("record_trend", {})
    hits = {t: v["frac_of_mean_per_decade"] for t, v in tr_.items()
            if np.isfinite(v.get("frac_of_mean_per_decade", np.nan))
            and abs(v["frac_of_mean_per_decade"]) >= rules["record_trend"]["min_frac_per_decade"]}
    if hits:
        found.append({"indicator": "record_trend", "mechanism": "a state the inputs do not carry",
                      "numbers": hits, "rule": rules["record_trend"]["rule"]})
    blocks = report.get("block_references", {})
    hits = {}
    for t, b in blocks.items():
        vals = list(b.values())
        if len(vals) >= 2 and np.isfinite(vals[0]) and np.isfinite(vals[-1]) \
                and vals[-1] - vals[0] >= rules["older_blocks_worse"]["min_gap"]:
            hits[t] = {"oldest": vals[0], "newest": vals[-1]}
    if hits:
        found.append({"indicator": "older_blocks_worse", "mechanism": "a state the inputs do not carry",
                      "numbers": hits, "rule": rules["older_blocks_worse"]["rule"]})
    if len(arms) >= 1:
        targets = sorted({t for a in arms.values() for t in a.get("targets", {})})
        hits = {}
        for t in targets:
            b = [a["targets"][t].get("level_bias") for a in arms.values() if t in a.get("targets", {})]
            b = [x for x in b if x is not None and np.isfinite(x)]
            if len(b) >= rules["shared_bias_sign"]["min_arms"] and (all(x > 0 for x in b) or all(x < 0 for x in b)) \
                    and abs(float(np.median(b))) >= rules["shared_bias_sign"]["min_abs"]:
                hits[t] = {"median": float(np.median(b)), "n_arms": len(b)}
        if hits:
            found.append({"indicator": "shared_bias_sign", "mechanism": "a state the inputs do not carry",
                          "numbers": hits, "rule": rules["shared_bias_sign"]["rule"]})
    rep = report.get("repeated_periods") or {}
    scored_p = {str(p) for p in report.get("scored_periods", [])}
    ref_p = {str(p) for p in report.get("reference_periods", [])}
    hits = [p for p in rep.get("pairs", [])
            if ({str(p["earlier"]), str(p["later"])} & scored_p) and ({str(p["earlier"]), str(p["later"])} & ref_p)]
    if hits:
        found.append({"indicator": "scored_period_copies_reference", "mechanism": "partition (not a failure mechanism)",
                      "numbers": hits, "rule": rules["scored_period_copies_reference"]["rule"]})
    for arm, a in arms.items():
        hits = {t: v["window_reset"]["early_ratio"] for t, v in a.get("targets", {}).items()
                if isinstance(v.get("window_reset"), dict) and np.isfinite(v["window_reset"].get("early_ratio", np.nan))
                and v["window_reset"]["early_ratio"] >= rules["window_reset"]["min_ratio"]}
        if hits:
            found.append({"indicator": "window_reset", "mechanism": "a state the inputs do not carry",
                          "arm": arm, "numbers": hits, "rule": rules["window_reset"]["rule"]})
    cov = report.get("condition_coverage") or {}
    if cov.get("feature_sets"):
        last = cov["feature_sets"][list(cov["feature_sets"])[-1]]
        sh = last["share_above_threshold"]
        novel = {str(p): sh[p] for p in cov["scored_periods"] if sh[p] >= rules["scored_period_novel"]["min_share"]}
        if novel:
            found.append({"indicator": "scored_period_novel", "mechanism": "extrapolation in conditions",
                          "numbers": novel, "rule": rules["scored_period_novel"]["rule"]})
        med_train = float(np.median([sh[p] for p in cov["ranked_periods"]]))
        if all(sh[p] <= med_train for p in cov["scored_periods"]):
            found.append({"indicator": "scored_period_ordinary",
                          "mechanism": "argues against extrapolation in conditions",
                          "numbers": {"scored": {str(p): sh[p] for p in cov["scored_periods"]},
                                      "training_median": med_train},
                          "rule": rules["scored_period_ordinary"]["rule"]})
    rk = report.get("ranking") or {}
    for arm, r in rk.items():
        so = [v["s_over_needed"] for v in r["targets"].values() if np.isfinite(v["s_over_needed"])]
        if so and float(np.median(so)) >= rules["ranking_resolution"]["min_s_over_needed"] \
                and r["V"]["recall"] < r["bar"]:
            found.append({"indicator": "ranking_resolution", "mechanism": "resolution of the bar",
                          "arm": arm, "numbers": {"median_s_over_needed": float(np.median(so)),
                                                  "V_recall": r["V"]["recall"], "V_regret": r["V"]["regret"]},
                          "rule": rules["ranking_resolution"]["rule"]})
    return found
