"""The acceptance battery — five tests that replace R2 as the gate.

R2 per output does not say what to do next, and it is the wrong gate for this
use in both directions: ranking and ruling out are
WEAKER requirements than accurate point prediction, while honesty about
uncertainty is a much STRONGER one, and R2 measures neither.

  1 ranking fidelity    Spearman rho + top-K recall. The screening requirement.
  2 interval coverage   empirical vs nominal. Licenses any exclusion claim.
  3 boundary behaviour  error profiled against distance to training data.
  4 manifold respect    are predicted target COMBINATIONS producible at all?
  5 confirmation rate   measured in use, not offline. See record_confirmation.

Thresholds are supplied by the caller and should be fixed BEFORE seeing the
result, per docs/41 step C4. The battery reports; it does not silently pass.

Author: Jing Tao with Claude
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

from .base import BatchPrediction, HullGate, SurrogateModel


# =============================================================================
# Test 1 — ranking fidelity
# =============================================================================

def ranking_fidelity(y_true: np.ndarray, y_pred: np.ndarray,
                     k: int = 10, lower_is_better: bool = True) -> Dict[str, float]:
    """Spearman rho and top-k recall between true and predicted orderings.

    Top-k recall is the operationally meaningful one: of the k genuinely best
    configurations, how many appear in the surrogate's own top k? That is what
    decides whether spending HPC on the surrogate's shortlist beats spending it
    at random, and it can be high even when pointwise error is poor.
    """
    from scipy.stats import spearmanr

    y_true = np.asarray(y_true, dtype=float).ravel()
    y_pred = np.asarray(y_pred, dtype=float).ravel()
    m = np.isfinite(y_true) & np.isfinite(y_pred)
    y_true, y_pred = y_true[m], y_pred[m]
    n = len(y_true)
    if n < 3:
        return {"spearman": float("nan"), "top_k_recall": float("nan"), "n": n, "k": k}

    rho = float(spearmanr(y_true, y_pred).statistic)

    k = max(1, min(k, n))
    sign = 1 if lower_is_better else -1
    best_true = set(np.argsort(sign * y_true)[:k].tolist())
    best_pred = set(np.argsort(sign * y_pred)[:k].tolist())
    return {"spearman": rho,
            "top_k_recall": len(best_true & best_pred) / k,
            "n": n, "k": k}


#: A top-k recall verdict counts only when a RANDOM ranking would reach the bar with at most this
#: probability. `ranking_fidelity` shrinks k to n, and two k-subsets of n rows overlap in at least
#: 2k - n rows, so on a small test set any ranking at all clears the bar: with k = 10, 15 rows
#: guarantee recall 0.5 and 10 rows guarantee 1.0. At 0.05 the `offline_search` bar (0.5) needs about
#: 40 scored rows and the `online_inference` bar (0.3) about 105.
MAX_TOP_K_CHANCE_P = 0.05


def top_k_chance(n: int, k: int, min_recall: Optional[float]) -> float:
    """P(a random ranking of n rows reaches top-k recall >= min_recall).

    The overlap of a random k-subset with the true top k is hypergeometric (population n, k
    successes, k draws), so this is an exact tail probability. NaN when it is not defined.
    """
    if min_recall is None or not n or not k:
        return float("nan")
    from scipy.stats import hypergeom
    need = int(math.ceil(min_recall * k - 1e-9))
    if need <= 0:
        return 1.0
    return float(hypergeom.sf(need - 1, int(n), int(k), int(k)))


# =============================================================================
# Test 2 — interval coverage
# =============================================================================

def interval_coverage(y_true: np.ndarray, lower: np.ndarray, upper: np.ndarray,
                      nominal: float) -> Dict[str, float]:
    """Empirical coverage and mean interval width.

    Width is reported alongside coverage because coverage alone is trivially
    gamed: an infinitely wide interval covers everything and excludes nothing.
    A surrogate that passes coverage with enormous widths is honest and useless,
    which is a real and acceptable outcome, but it must be visible as such.

    An INFINITE bound is a bound: it covers, and the width says inf, so a conformal radius of inf
    (too few calibration rows for the level) reads as coverage 1.0 with infinite width. A NaN bound
    is different -- no interval was produced for a row whose truth is known -- and it is counted in
    `n_bounds_missing` rather than dropped. Why this matters: `memory/dev_logs_adapterkit/
    20261027f_Surrogate_Build_Workflow_Review.md`, finding A5.
    """
    y_true = np.asarray(y_true, dtype=float).ravel()
    lower = np.asarray(lower, dtype=float).ravel()
    upper = np.asarray(upper, dtype=float).ravel()
    truth = np.isfinite(y_true)
    has_bounds = ~np.isnan(lower) & ~np.isnan(upper)
    n_missing = int((truth & ~has_bounds).sum())
    m = truth & has_bounds
    if m.sum() == 0:
        return {"coverage": float("nan"), "nominal": nominal,
                "mean_width": float("nan"), "n": 0, "n_bounds_missing": n_missing}
    inside = (y_true[m] >= lower[m]) & (y_true[m] <= upper[m])
    return {"coverage": float(inside.mean()),
            "nominal": nominal,
            "mean_width": float(np.mean(upper[m] - lower[m])),
            "n": int(m.sum()),
            "n_bounds_missing": n_missing}


# =============================================================================
# Test 3 — boundary behaviour
# =============================================================================

def boundary_profile(distance: np.ndarray, abs_error: np.ndarray,
                     n_bins: int = 4) -> List[Dict[str, float]]:
    """Absolute error binned by distance to the training set.

    Calibration drives to the box edges, so the number that matters is not mean
    error but how error behaves as a query leaves the data. A rising profile is
    expected and is fine PROVIDED the gate refuses out there; a rising profile
    with a permissive gate is the failure mode this test exists to expose.
    """
    distance = np.asarray(distance, dtype=float).ravel()
    abs_error = np.asarray(abs_error, dtype=float).ravel()
    m = np.isfinite(distance) & np.isfinite(abs_error)
    distance, abs_error = distance[m], abs_error[m]
    if len(distance) == 0:
        return []
    n_bins = max(1, min(n_bins, len(distance)))
    edges = np.quantile(distance, np.linspace(0, 1, n_bins + 1))
    out: List[Dict[str, float]] = []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        sel = (distance >= lo) & (distance <= hi) if i == n_bins - 1 else \
              (distance >= lo) & (distance < hi)
        if sel.sum() == 0:
            continue
        out.append({"bin": i, "d_lo": float(lo), "d_hi": float(hi),
                    "n": int(sel.sum()),
                    "mean_abs_error": float(abs_error[sel].mean()),
                    "median_abs_error": float(np.median(abs_error[sel]))})
    return out


# =============================================================================
# Test 4 — manifold respect
# =============================================================================

def manifold_respect(Y_train: np.ndarray, Y_pred: np.ndarray,
                     k: int = 5, quantile: float = 0.99) -> Dict[str, float]:
    """Fraction of predicted target VECTORS that the model could actually produce.

    Independent per-target regressors will happily emit a pair of target values
    that lies off the model's reachable manifold, because nothing in their loss
    couples the outputs. A surrogate violating that manifold does not merely lose
    accuracy, it invents a physically unreachable configuration and then
    recommends it.

    Measured with the same k-NN support test the input gate uses, applied in
    standardised OUTPUT space.
    """
    Y_train = np.atleast_2d(np.asarray(Y_train, dtype=float))
    Y_pred = np.atleast_2d(np.asarray(Y_pred, dtype=float))
    mt = np.all(np.isfinite(Y_train), axis=1)
    mp = np.all(np.isfinite(Y_pred), axis=1)
    if mt.sum() < 2 or mp.sum() == 0:
        return {"on_manifold": float("nan"), "n": int(mp.sum())}
    gate = HullGate(k=k, quantile=quantile).fit(Y_train[mt])
    inside = gate.inside(Y_pred[mp])
    return {"on_manifold": float(inside.mean()),
            "n": int(mp.sum()),
            "threshold": float(gate.threshold)}


# =============================================================================
# Classifier performance near the viability boundary
# =============================================================================

def boundary_classifier_report(viab_prob: np.ndarray, viable_true: np.ndarray,
                               band: float = 0.25) -> Dict[str, float]:
    """Classifier accuracy overall AND restricted to the uncertain band.

    A global accuracy figure is dominated by easy interior points and will look
    excellent while the boundary, the only region that decides anything, is
    unresolved. In a process model with knife-edge structure (a run that
    collapses beyond a parameter threshold) that gap is the normal case rather
    than a corner case.
    """
    p = np.asarray(viab_prob, dtype=float).ravel()
    t = np.asarray(viable_true, dtype=bool).ravel()
    if len(p) == 0:
        return {"accuracy": float("nan"), "boundary_accuracy": float("nan"), "n": 0}
    pred = p >= 0.5
    near = np.abs(p - 0.5) <= band
    return {"accuracy": float((pred == t).mean()),
            "n": int(len(p)),
            "boundary_accuracy": float((pred[near] == t[near]).mean())
            if near.sum() else float("nan"),
            "n_boundary": int(near.sum()),
            "viable_fraction": float(t.mean())}


# =============================================================================
# The battery
# =============================================================================

@dataclass
class AcceptanceReport:
    """Per-target and overall results, plus an explicit verdict per test."""

    per_target: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    overall: Dict[str, Any] = field(default_factory=dict)
    verdicts: Dict[str, bool] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.verdicts) and all(self.verdicts.values())

    def summary(self) -> str:
        lines = [f"acceptance: {'PASS' if self.passed else 'FAIL'}"]
        # (see `report_passed` below for reading this verdict back out of a SERIALIZED report)
        for name, ok in self.verdicts.items():
            lines.append(f"  [{'ok ' if ok else 'FAIL'}] {name}")
        for t, d in self.per_target.items():
            bits = []
            if "spearman" in d:
                bits.append(f"rho={d['spearman']:.3f}")
            if "top_k_recall" in d:
                bits.append(f"top{d.get('k', '')}={d['top_k_recall']:.2f}")
            if "coverage" in d:
                bits.append(f"cov={d['coverage']:.3f}/{d['nominal']:.2f}")
            if "mean_width" in d:
                bits.append(f"width={d['mean_width']:.4g}")
            lines.append(f"    {t:24s} " + "  ".join(bits))
        for n in self.notes:
            lines.append(f"  note: {n}")
        return "\n".join(lines)


def report_passed(report: Mapping[str, Any]) -> Optional[bool]:
    """The verdict a SERIALIZED acceptance report records: True, False, or None for none at all.

    ONE derivation, because two gates read this and they disagreed. `passed` is a *property* of
    `AcceptanceReport`, not a field, so a report written straight from the dataclass carries
    `verdicts` and no `passed` key: measured 2026-09-22, 8 of 21 tracked `acceptance.json` files
    have no `passed`, and `scripts/surrogate_sobol_indices.py` refused only on `passed is False`,
    so every one of those cleared its accuracy gate with no verdict ever being read. Three of the
    eight do carry `verdicts`, and all three record a FAIL.

    Returns None when the file records no verdict in either form -- an emulator fit script writing
    its own ad-hoc summary, for instance. **None means "no verdict", never "fine"**, and a caller
    deciding whether to proceed must fail closed on it; that is the whole reason this returns three
    values rather than a bool.
    """
    if "passed" in report:
        return bool(report["passed"])
    verdicts = report.get("verdicts")
    if isinstance(verdicts, Mapping) and verdicts:
        # The dataclass's own rule, kept identical to `AcceptanceReport.passed` above.
        return all(bool(v) for v in verdicts.values())
    return None


def r2_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Coefficient of determination, for the ONLINE-INFERENCE bar only.

    Deliberately absent from the offline_search battery: a calibration surrogate needs to RANK, and a
    good R2 with a bad ranking is useless to the loop.
    An online-inference surrogate has the opposite requirement: it substitutes for the physics model
    inside a coupled runtime, so its pointwise value IS the product.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    if ss_tot == 0.0:
        return float("nan")          # constant truth: R2 undefined, not 1.0
    return 1.0 - ss_res / ss_tot


# Which battery each use_mode gets, and where the bars sit.
#
# THIS TABLE IS THE THING `use_mode` PROMISED AND DID NOT DELIVER. `spec.py` says "the acceptance
# battery keys off it" and `docs/41` says it "selects the acceptance battery and its thresholds",
# but until 2026-08-27 nothing read the field: `git grep use_mode` found it in no acceptance, tier,
# base or learner code, and every threshold was a caller-supplied default. An `online_inference`
# surrogate would have been judged by the CALIBRATION bar in silence -- which docs/41 states is
# deliberately LOWER on accuracy and HIGHER on coverage, so the mismatch runs in the unsafe
# direction for a model that substitutes for physics at runtime.
#
# The asymmetry, stated in docs/41 and encoded here:
#   offline_search    lower accuracy bar (ranking suffices), HIGHER honesty bar (coverage gates)
#   online_inference  higher accuracy bar (pointwise R2 gates), coverage reported not gated
def per_case_r2(y_true: np.ndarray, y_pred: np.ndarray) -> np.ndarray:
    """(n_cases,) coefficient of determination WITHIN each case, against that case's own mean.

    For TRAJECTORY targets, where each case contributes a series rather than a scalar. `r2_score`
    above pools whatever it is given, which is correct for the scalar battery -- there each case
    contributes one number and the across-case variance IS the signal -- and wrong for a sequence
    artifact, where it divides by the between-case spread. On a parameter sweep that spread is
    large, so predicting each case's LEVEL captures nearly all of it while the trajectory stays
    free, and the pooled score approaches 1 on a model with no within-case skill at all. The gap
    between the two scores widens further when whole driver periods are withheld, because a model
    can place each case's level without having learned the response to the drivers.

    Both arrays are (n_cases, n_steps). A case with fewer than 8 finite pairs, or with zero
    variance of its own, yields NaN rather than a number that would be read as a score.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    if y_true.ndim != 2 or y_true.shape != y_pred.shape:
        raise ValueError(f"per_case_r2 needs two (n_cases, n_steps) arrays of equal shape; "
                         f"got {y_true.shape} and {y_pred.shape}")
    out = np.full(len(y_true), np.nan)
    for c in range(len(y_true)):
        ok = np.isfinite(y_true[c]) & np.isfinite(y_pred[c])
        if ok.sum() < 8:
            continue
        yt, yp = y_true[c][ok], y_pred[c][ok]
        ss_tot = float(np.sum((yt - yt.mean()) ** 2))
        if ss_tot <= 0:
            continue
        out[c] = 1.0 - float(np.sum((yt - yp) ** 2)) / ss_tot
    return out


def summarise_per_case_r2(y_true: np.ndarray, y_pred: np.ndarray,
                          min_r2: float) -> Dict[str, Any]:
    """The per-target block a TRAJECTORY acceptance report must carry.

    `r2` is set to the MEDIAN per-case value so a reader or checker reaching for the usual key gets
    the metric that matches the claim, and the pooled value is carried beside it as `r2_pooled`
    rather than dropped, so the gap between the two stays visible.

    A case is ELIGIBLE when its own truth can be scored (at least 8 finite steps and non-zero
    variance) and COMPLETE when every one of those steps has a finite prediction. An eligible case
    that is incomplete counts as FAILING the bar in `frac_cases_above_bar`, and the two counts are
    reported, so a missing trajectory cannot leave the denominator (`memory/dev_logs_adapterkit/
    20261027f_Surrogate_Build_Workflow_Review.md`, finding A6).
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    pc = per_case_r2(y_true, y_pred)
    truth = np.isfinite(y_true)
    with np.errstate(invalid="ignore"):
        var = np.nanvar(np.where(truth, y_true, np.nan), axis=1)
    eligible = (truth.sum(axis=1) >= 8) & (var > 0)
    complete = ~np.any(truth & ~np.isfinite(y_pred), axis=1)
    scored = eligible & complete & np.isfinite(pc)
    n_eligible, n_incomplete = int(eligible.sum()), int((eligible & ~complete).sum())
    good = pc[scored]
    if not len(good):
        return {"r2": float("nan"), "r2_normalisation": "within_case", "n_cases_scored": 0,
                "n_cases_eligible": n_eligible, "n_cases_incomplete": n_incomplete,
                "frac_cases_above_bar": 0.0 if n_eligible else float("nan")}
    both = truth & np.isfinite(y_pred)
    return {
        "r2": float(np.median(good)),
        "r2_normalisation": "within_case",
        "r2_percase_median": float(np.median(good)),
        "r2_percase_q25": float(np.percentile(good, 25)),
        "r2_percase_q75": float(np.percentile(good, 75)),
        "r2_percase_min": float(np.min(good)),
        "frac_cases_above_bar": float(np.sum(good >= min_r2) / n_eligible),
        "r2_pooled": r2_score(y_true[both], y_pred[both]),
        "n_cases_scored": int(len(good)),
        "n_cases_eligible": n_eligible,
        "n_cases_incomplete": n_incomplete,
    }


def require_r2_normalisation(per_target: Dict[str, Dict[str, Any]], target_kind: str) -> None:
    """Refuse a TRAJECTORY report whose per-target blocks do not say how their R2 was normalised.

    The contract used to live only in prose, so a report could carry a pooled R2 under the key
    `r2` and read as though it had met the pointwise bar. Any writer of a trajectory acceptance
    report goes through `summarise_per_case_r2`, which stamps `r2_normalisation`; this refuses one
    that did not.
    """
    if target_kind != "trajectory":
        return
    bad = [t for t, d in per_target.items() if d.get("r2_normalisation") != "within_case"]
    if bad:
        raise ValueError(
            f"trajectory acceptance report: {len(bad)} target(s) carry no "
            f"`r2_normalisation: within_case` -- {sorted(bad)[:5]}. A pooled R2 divides by the "
            f"between-case variance and is not the pointwise bar. Build the per-target block with "
            f"`summarise_per_case_r2`.")


MODE_CRITERIA: Dict[str, Dict[str, Any]] = {
    "offline_search": {
        # Exactly the previous signature defaults, so this change is a no-op for every existing
        # caller. Verified by test: an offline_search report is byte-equal to the pre-change one.
        "min_spearman": 0.7,
        "min_top_k_recall": 0.5,
        "coverage_tolerance": 0.05,
        "min_on_manifold": 0.9,
        "min_r2": None,              # not gated: ranking is the requirement
        "r2_normalisation": "across_cases",   # scalar battery: one value per case
        "gate_coverage": True,
    },
    "online_inference": {
        # Ranking still measured, and still gated but loosely -- a runtime emulator that inverts the
        # ordering is broken however good its R2. The binding constraint is pointwise accuracy.
        "min_spearman": 0.5,
        "min_top_k_recall": 0.3,
        "coverage_tolerance": 0.05,
        "min_on_manifold": 0.9,
        "min_r2": 0.9,               # docs/41: the runtime-emulator bar is R2 >= 0.9
        # WHICH R2. For a SCALAR target the battery below pools one value per case and
        # that is correct. For a TRAJECTORY target it must be normalised WITHIN each
        # case: see `per_case_r2` and `require_r2_normalisation` above.
        "r2_normalisation": "within_case_for_trajectories",
        "gate_coverage": False,      # reported, not a verdict (docs/41's stated asymmetry)
    },
}


def criteria_for(use_mode: str) -> Dict[str, Any]:
    """The acceptance criteria for a use_mode. Refuses an unknown one rather than defaulting.

    Silently falling back to the calibration battery is the exact failure this table fixes.
    """
    if use_mode not in MODE_CRITERIA:
        raise ValueError(
            f"no acceptance criteria for use_mode {use_mode!r}; known: {sorted(MODE_CRITERIA)}. "
            "Add a MODE_CRITERIA entry rather than letting it fall back to another mode's bar.")
    return dict(MODE_CRITERIA[use_mode])


# =============================================================================
# Trajectory acceptance: the declared scope, the protocol, and the final test
# =============================================================================
#
# `run_acceptance` below scores SCALAR targets across cases, so a sequence emulator's report had to
# be built by hand (docs/49_Surrogate_Build_Loop_Plan.md, Section 6.2). `trajectory_acceptance`
# builds it through `summarise_per_case_r2`, and records three things a verdict means nothing
# without: the SCOPE the emulator claims, the PROTOCOL the verdict was measured on, and whether it
# was read on the build's FINAL TEST, once, after the weights were frozen. `promotion_refusals` is
# the one derivation of what stops a report being promoted, read by both the promotion and the
# packaging tool.

#: The scope an `online_inference` emulator declares, and the only protocol that tests it.
SCOPE_PROTOCOL: Dict[str, str] = {
    "training conditions": "held-out cases",        # new parameters under the forcing it trained on
    "new conditions": "withheld conditions",        # years, forcing records or sites it never saw
}


def trajectory_acceptance(truth: Mapping[str, np.ndarray], pred: Mapping[str, np.ndarray], *,
                          scope: str, protocol: str, protocol_detail: str = "",
                          use_mode: str = "online_inference",
                          final_test: Optional[Mapping[str, Any]] = None,
                          diagnostic: bool = False,
                          notes: Sequence[str] = ()) -> AcceptanceReport:
    """The acceptance report of a TRAJECTORY surrogate, from its predictions.

    `truth[t]` and `pred[t]` are `(n_cases, n_steps)` per target, on the steps scored. Each target's
    block comes from `summarise_per_case_r2` at the use mode's `min_r2`, so `r2` is the within-case
    median and `require_r2_normalisation` passes by construction. Verdicts fail closed:
    `min_r2_percase` needs every target's median at the bar, and `complete_predictions` needs no
    scorable case left without a prediction.

    `final_test`, when given, says this report IS the build's one read of its final test:
    `{"partition": {...}, "weights_sha": {file: sha}, "read_at": "..."}`, the weights hashed as
    `tools/promote_surrogate.artifact_digests` hashes them. Without it the report is a validation
    read, which can inform the build but cannot be promoted. `diagnostic=True` marks an attempt that
    supplied the emulator something only the process model has; its report is never promotable.
    """
    if scope not in SCOPE_PROTOCOL:
        raise ValueError(f"scope {scope!r}: declare one of {sorted(SCOPE_PROTOCOL)}")
    if protocol not in SCOPE_PROTOCOL.values():
        raise ValueError(f"protocol {protocol!r}: one of {sorted(set(SCOPE_PROTOCOL.values()))}")
    crit = criteria_for(use_mode)
    bar = crit["min_r2"]
    if bar is None:
        raise ValueError(f"use_mode {use_mode!r} has no pointwise R2 bar; a ranking surrogate is "
                         "accepted by run_acceptance, not by this writer")
    if set(truth) != set(pred) or not truth:
        raise ValueError(f"truth and prediction must name the same targets; got {sorted(truth)} "
                         f"and {sorted(pred)}")
    if final_test is not None:
        if not isinstance(final_test.get("weights_sha"), Mapping) or not final_test["weights_sha"]:
            raise ValueError("a final-test read must record the frozen weights' hashes (weights_sha)")
        if not final_test.get("partition"):
            raise ValueError("a final-test read must record the partition it read")
    per_target = {t: summarise_per_case_r2(truth[t], pred[t], bar) for t in truth}
    require_r2_normalisation(per_target, "trajectory")
    meet = [t for t, b in per_target.items() if np.isfinite(b["r2"]) and b["r2"] >= bar]
    complete = all(b["n_cases_scored"] > 0 and b["n_cases_incomplete"] == 0 for b in per_target.values())
    rep = AcceptanceReport(
        per_target=per_target,
        overall={"use_mode": use_mode, "min_r2": bar, "target_kind": "trajectory",
                 "scope": scope, "protocol": protocol, "protocol_detail": protocol_detail,
                 "read_on": "final test" if final_test is not None else "validation",
                 "final_test": dict(final_test) if final_test is not None else None,
                 "diagnostic": bool(diagnostic),
                 "n_targets": len(per_target), "n_meeting_bar_percase": len(meet),
                 "mean_frac_cases_above_bar": float(np.mean([b["frac_cases_above_bar"]
                                                             for b in per_target.values()]))},
        verdicts={"min_r2_percase": len(meet) == len(per_target), "complete_predictions": complete},
        notes=list(notes))
    if diagnostic:
        rep.notes.append("DIAGNOSTIC attempt: the emulator was given something only the process model "
                         "has. Its scores test a mechanism; this report can never be promoted.")
    if final_test is None:
        rep.notes.append("Read on VALIDATION. A verdict for promotion needs the final test, read once "
                         "after the weights are frozen.")
    return rep


def mark_superseded(report: Dict[str, Any], by: str, reason: str, when: str = "") -> Dict[str, Any]:
    """Record on a SERIALIZED report that a later, harder test now decides what its artifact may be
    believed to do. The artifact and the report are unchanged otherwise, which is exactly why nothing
    could see it before: a promotion bound to the old bytes stays bound unless the report says so."""
    if not (by or "").strip() or not (reason or "").strip():
        raise ValueError("a supersession names what supersedes the report and why")
    report.setdefault("overall", {})["superseded_by"] = {"by": by.strip(), "reason": reason.strip(),
                                                         "at": when}
    return report


def promotion_refusals(report: Mapping[str, Any]) -> List[str]:
    """What stops a SERIALIZED acceptance report being promoted, beyond its verdict. Empty: nothing.

    For every report: a supersession, or a diagnostic attempt. For every report that declares a use
    mode, as both shared writers do (`run_acceptance` via `scripts/fit_ensemble_surrogate.py`, and
    `trajectory_acceptance`): a verdict read only on validation, with no final-test block. For an
    `online_inference` report also: a missing scope, or a protocol that does not test the declared
    scope. A report that declares no use mode was written by neither writer and is judged on its
    verdict alone. The verdict itself is `report_passed`'s, read separately.
    """
    ov = report.get("overall") or {}
    out: List[str] = []
    sup = ov.get("superseded_by")
    if sup:
        out.append(f"the report is SUPERSEDED by {sup.get('by')}: {sup.get('reason')}")
    if ov.get("diagnostic"):
        out.append("the report is from a DIAGNOSTIC attempt, which supplied the emulator something only "
                   "the process model has")
    if ov.get("use_mode") == "online_inference":
        scope = ov.get("scope")
        if not scope:
            out.append("it declares no scope ('training conditions' or 'new conditions')")
        elif SCOPE_PROTOCOL.get(scope) != ov.get("protocol"):
            out.append(f"its protocol {ov.get('protocol')!r} does not test its scope {scope!r}, which "
                       f"needs {SCOPE_PROTOCOL.get(scope)!r}")
    if ov.get("use_mode") in MODE_CRITERIA and not ov.get("final_test"):
        out.append("it records no final-test read: the verdict was read on validation only")
    return out


def run_acceptance(model: SurrogateModel,
                   X_test: np.ndarray,
                   Y_test: np.ndarray,
                   Y_train: Optional[np.ndarray] = None,
                   viable_test: Optional[np.ndarray] = None,
                   min_spearman: Optional[float] = None,
                   min_top_k_recall: Optional[float] = None,
                   coverage_tolerance: Optional[float] = None,
                   min_on_manifold: Optional[float] = None,
                   min_r2: Optional[float] = None,
                   top_k: int = 10,
                   pred: Optional[BatchPrediction] = None) -> AcceptanceReport:
    """MEASURE a fitted surrogate against a held-out set. Tests 1-4; test 5 is measured in use.

    **This function measures; it does not authorise.** `AcceptanceReport.passed` means the automated
    thresholds for this surrogate's `use_mode` were met, which is NECESSARY AND NOT SUFFICIENT for
    using the surrogate. Promotion into calibration is a human gate -- `tools/promote_surrogate.py`
    -- because the checks that decide it (does the response look physically plausible, is the
    training region the one we care about) are not thresholds.

    Thresholds default to the `MODE_CRITERIA` entry for `model.spec.use_mode`; any explicitly
    passed value overrides. `Y_train` is needed for the manifold test and may be omitted, in which
    case that test is skipped and said so.
    """
    crit = criteria_for(model.spec.use_mode)
    if min_spearman is None:
        min_spearman = crit["min_spearman"]
    if min_top_k_recall is None:
        min_top_k_recall = crit["min_top_k_recall"]
    if coverage_tolerance is None:
        coverage_tolerance = crit["coverage_tolerance"]
    if min_on_manifold is None:
        min_on_manifold = crit["min_on_manifold"]
    if min_r2 is None:
        min_r2 = crit["min_r2"]

    rep = AcceptanceReport()
    rep.overall["use_mode"] = model.spec.use_mode
    rep.overall["criteria"] = {"min_spearman": min_spearman,
                               "min_top_k_recall": min_top_k_recall,
                               "coverage_tolerance": coverage_tolerance,
                               "min_on_manifold": min_on_manifold,
                               "min_r2": min_r2,
                               # this battery scores SCALARS, one per case
                               "r2_normalisation": "across_cases",
                               "gate_coverage": crit["gate_coverage"]}
    X_test = np.atleast_2d(np.asarray(X_test, dtype=float))
    Y_test = np.atleast_2d(np.asarray(Y_test, dtype=float))

    # `pred` lets a caller supply a PRECOMPUTED prediction. The model is row-independent,
    # so predict(X[idx]) == predict(X)[idx] exactly; the bootstrap below exploits that to
    # avoid re-predicting 200 times, which is the difference between a 4-minute diagnostic
    # and a 2-second one. It is an identity, not an approximation.
    if pred is None:
        pred = model.predict_batch(X_test)
    has_intervals = pred.lower is not None and pred.upper is not None
    nominal = 1.0 - getattr(model, "alpha", float("nan"))

    # EVERY VERDICT FAILS CLOSED. A required metric that cannot be computed -- missing predictions,
    # a constant prediction or truth, too few rows, a top-k recall that chance alone would reach --
    # FAILS its verdict and says why in `notes`. Skipping it would count "nothing was measured" as
    # a pass, which is what each of these did before (`memory/dev_logs_adapterkit/
    # 20261027f_Surrogate_Build_Workflow_Review.md`, finding A).
    rank_ok, cov_ok, acc_ok = True, True, True
    for j, t in enumerate(model.spec.targets):
        d: Dict[str, Any] = {}
        yt, yp = Y_test[:, j], pred.values[:, j]

        # COMPLETENESS FIRST. A row whose truth is known and whose prediction is not is a missing
        # answer, not a row to drop: `ranking_fidelity` and `interval_coverage` keep only finite
        # pairs, so without this count a surrogate that returned NaN for half the test set would
        # be scored on the half it answered.
        truth = np.isfinite(yt)
        d["n_eligible"] = int(truth.sum())
        d["n_pred_missing"] = int((truth & ~np.isfinite(yp)).sum())
        why_not: List[str] = []
        if d["n_pred_missing"]:
            why_not.append(f"{d['n_pred_missing']} of {d['n_eligible']} test rows with a known "
                           f"truth have no finite prediction")

        # Ranking is on |error| against the observed value when one is declared,
        # which is the quantity the loop actually orders candidates by. Without
        # an observed value, rank on the predicted level itself.
        if t.observed is not None:
            d.update(ranking_fidelity(np.abs(yt - t.observed),
                                      np.abs(yp - t.observed),
                                      k=top_k, lower_is_better=True))
        else:
            d.update(ranking_fidelity(yt, yp, k=top_k, lower_is_better=True))
        d["top_k_chance_p"] = top_k_chance(d["n"], d["k"], min_top_k_recall)

        # Pointwise accuracy is always MEASURED and reported; whether it GATES depends on the mode.
        # Scored on the rows whose truth is known; a missing prediction among them makes it NaN.
        d["r2"] = r2_score(yt[truth], yp[truth]) if d["n_eligible"] else float("nan")
        if min_r2 is not None:
            if np.isfinite(d["r2"]):
                acc_ok &= d["r2"] >= min_r2
            else:
                acc_ok = False
                rep.notes.append(
                    f"{t.name}: R2 could not be computed ("
                    + ("; ".join(why_not) or "the truth is constant, so R2 is undefined")
                    + "), so pointwise accuracy is not met")

        if has_intervals:
            d.update(interval_coverage(yt, pred.lower[:, j], pred.upper[:, j], nominal))
            cov = d.get("coverage", np.nan)
            if np.isinf(d.get("mean_width", 0.0)):
                rep.notes.append(
                    f"{t.name}: some intervals are INFINITE (too few calibration rows for the "
                    f"level), so coverage is met trivially and those intervals exclude nothing")
            if np.isfinite(cov) and not d.get("n_bounds_missing"):
                cov_ok &= cov >= nominal - coverage_tolerance
            else:
                cov_ok = False
                rep.notes.append(
                    f"{t.name}: interval coverage could not be computed on every test row "
                    f"({d.get('n_bounds_missing', 0)} rows with a known truth have no interval), "
                    f"so coverage is not met")

        if pred.hull_distance is not None:
            d["boundary"] = boundary_profile(pred.hull_distance, np.abs(yt - yp))

        rho, rec = d.get("spearman", np.nan), d.get("top_k_recall", np.nan)
        if not np.isfinite(rho):
            why_not.append(f"Spearman is undefined on {d['n']} scored rows (fewer than 3, or a "
                           f"constant prediction or truth)")
        if not np.isfinite(rec):
            why_not.append("top-k recall is undefined")
        elif d["top_k_chance_p"] > MAX_TOP_K_CHANCE_P:
            why_not.append(
                f"with {d['n']} scored rows a RANDOM ranking reaches top-{d['k']} recall "
                f">= {min_top_k_recall} with probability {d['top_k_chance_p']:.2f}, so the recall "
                f"cannot tell skill from chance (needs <= {MAX_TOP_K_CHANCE_P})")
        if why_not:
            rank_ok = False
            rep.notes.append(f"{t.name}: ranking fidelity not evaluable -- " + "; ".join(why_not))
        else:
            rank_ok &= (rho >= min_spearman and rec >= min_top_k_recall)
        rep.per_target[t.name] = d

    rep.verdicts["ranking_fidelity"] = bool(rank_ok)

    if min_r2 is not None:
        rep.verdicts["pointwise_accuracy"] = bool(acc_ok)
    else:
        rep.notes.append(
            "pointwise R2 measured and reported but NOT gated: this is an offline_search "
            "surrogate, whose requirement is to rank. A good R2 with a bad ranking is useless "
            "to the loop, which is why R2 is not the gate here.")

    if has_intervals:
        if crit["gate_coverage"]:
            rep.verdicts["interval_coverage"] = bool(cov_ok)
        else:
            rep.notes.append(
                "interval coverage measured but NOT gated for online_inference: the accuracy bar "
                "is the binding one for a runtime emulator. Coverage remains in per_target and a "
                "reader should still look at it.")
    else:
        from .tiers import S1Surrogate
        if isinstance(model, S1Surrogate) and not model.calibrated:
            if model.believed:
                # A believer copy of a calibrated model has calibration_fraction > 0, so the
                # note below would misstate how it was fitted.
                rep.notes.append(
                    "S1 Kriging-believer copy: its regressors condition on fake observations at "
                    "believed points, it claims no intervals, coverage was not evaluated, and it "
                    "may not be used to rule anything out")
            else:
                rep.notes.append(
                    "S1 model fitted without a calibration split (calibration_fraction=0): it "
                    "claims no intervals, coverage was not evaluated, and it may not be used to "
                    "rule anything out")
        else:
            rep.notes.append("tier produces no intervals; coverage not evaluated, "
                             "so this artifact may not be used to rule anything out")

    if Y_train is not None:
        man = manifold_respect(Y_train, pred.values)
        rep.overall["manifold"] = man
        if np.isfinite(man.get("on_manifold", np.nan)):
            rep.verdicts["manifold_respect"] = man["on_manifold"] >= min_on_manifold
        elif man.get("n", 0) == 0:
            # No test row has a finite predicted target vector: nothing was measured, so the
            # verdict fails rather than being left out (a missing verdict reads as "not gated").
            rep.verdicts["manifold_respect"] = False
            rep.notes.append("manifold respect: no test row has a finite predicted target "
                             "vector, so it is not met")
        else:
            rep.notes.append("manifold respect not evaluated: fewer than 2 training rows have a "
                             "finite target vector")
    else:
        rep.notes.append("Y_train not supplied; manifold respect not evaluated")

    if pred.viability is not None and viable_test is not None:
        rep.overall["classifier"] = boundary_classifier_report(
            pred.viability, viable_test)

    if pred.in_hull is not None:
        rep.overall["in_hull_fraction"] = float(np.mean(pred.in_hull))
        if rep.overall["in_hull_fraction"] < 1.0:
            rep.notes.append(
                f"{100 * (1 - rep.overall['in_hull_fraction']):.1f}% of the test set "
                "is outside the training hull; those rows are extrapolation and "
                "their errors are not evidence about in-hull performance")
    return rep


# =============================================================================
# Robustness — was the verdict ROBUST, or was it LUCKY?
# =============================================================================

def _slice_prediction(pred: BatchPrediction, idx: np.ndarray) -> BatchPrediction:
    """Row-subset a BatchPrediction. Exact because every field is per-row."""
    def take(a):
        return None if a is None else np.asarray(a)[idx]
    return BatchPrediction(spec=pred.spec,
                           values=np.asarray(pred.values)[idx],
                           lower=take(pred.lower), upper=take(pred.upper),
                           viability=take(pred.viability),
                           in_hull=take(pred.in_hull),
                           hull_distance=take(pred.hull_distance))


def bootstrap_acceptance(model: SurrogateModel,
                         X_test: np.ndarray,
                         Y_test: np.ndarray,
                         Y_train: Optional[np.ndarray] = None,
                         n_boot: int = 200,
                         seed: int = 0,
                         **accept_kw: Any) -> Dict[str, Any]:
    """How often does the verdict survive a resample of the test set?

    WHY THIS EXISTS. `run_acceptance` returns ONE number per test from ONE split, and
    `AcceptanceReport.passed` is a hard threshold on it. That makes a genuinely marginal
    surrogate -- rho 0.71 against a 0.70 bar -- indistinguishable from a comfortable one, and the
    promotion gate then asks a human to authorise a result whose stability nobody measured.

    Resampling the TEST set with replacement costs no refit: the model is already fitted, so this
    is a few hundred cheap re-scorings. It answers the question a reviewer actually has -- *would
    a different draw of the same size have said the same thing?* -- which is exactly the
    robustness diagnostic Jeong et al. (2026) run as a perturbation study and A2MC had no analogue
    of.

    WHAT IT DOES NOT DO. It resamples the test set, not the TRAINING set, so it measures the
    stability of the VERDICT rather than of the fitted model. A surrogate trained on an
    unrepresentative ensemble will look stable here and still be wrong; that is the standing
    ensemble gate's job (`scripts/check_surrogate_gate.py`), not this one.

    Returns per-verdict pass RATES and per-metric quantiles. A `pass_rate` well below 1.0 on a
    report whose headline says PASS is the signal this function exists to surface.
    """
    rng = np.random.default_rng(seed)
    X_test = np.atleast_2d(np.asarray(X_test, dtype=float))
    Y_test = np.atleast_2d(np.asarray(Y_test, dtype=float))
    n = len(X_test)
    if n < 5:
        return {"n_boot": 0, "note": f"only {n} test rows; a bootstrap here would be theatre"}

    full = model.predict_batch(X_test)          # ONCE, then sliced per replicate
    verdict_hits: Dict[str, int] = {}
    metric_draws: Dict[str, List[float]] = {}
    n_ok = 0
    for _ in range(max(1, n_boot)):
        idx = rng.integers(0, n, size=n)
        try:
            rep = run_acceptance(model, X_test[idx], Y_test[idx],
                                 Y_train=Y_train,
                                 pred=_slice_prediction(full, idx), **accept_kw)
        except Exception:                                        # noqa: BLE001
            continue
        n_ok += 1
        for k, v in rep.verdicts.items():
            verdict_hits[k] = verdict_hits.get(k, 0) + int(bool(v))
        verdict_hits["ALL"] = verdict_hits.get("ALL", 0) + int(rep.passed)
        for t, d in rep.per_target.items():
            for m in ("spearman", "top_k_recall", "r2", "coverage"):
                if isinstance(d.get(m), (int, float)) and np.isfinite(d[m]):
                    metric_draws.setdefault(f"{t}.{m}", []).append(float(d[m]))

    if n_ok == 0:
        return {"n_boot": 0, "note": "every bootstrap replicate raised; nothing measured"}

    out: Dict[str, Any] = {"n_boot": n_ok, "n_test": n,
                           "pass_rate": {k: v / n_ok for k, v in verdict_hits.items()},
                           "quantiles": {}}
    for k, draws in metric_draws.items():
        a = np.asarray(draws, dtype=float)
        out["quantiles"][k] = {"p05": float(np.quantile(a, 0.05)),
                               "p50": float(np.quantile(a, 0.50)),
                               "p95": float(np.quantile(a, 0.95))}
    return out


def perturbation_stability(model: SurrogateModel,
                           X: np.ndarray,
                           eps: float = 0.10,
                           k: int = 10,
                           n_rep: int = 20,
                           seed: int = 0) -> Dict[str, Any]:
    """Does the surrogate's SHORTLIST survive a small perturbation of its inputs?

    The loop uses a surrogate to pick candidates, so the operationally meaningful stability is not
    "does the prediction move" but "does the TOP-K SET move". A surrogate whose shortlist is
    reshuffled by a 10% input jitter is proposing an ordering it cannot defend, whatever its
    Spearman on a clean test set.

    `eps` is a RELATIVE perturbation applied per input, scaled by each input's own range from the
    spec box, so a parameter spanning six orders of magnitude is not perturbed in the same
    absolute units as one spanning 0-1.

    Reported per target as mean top-k overlap in [0, 1]. Jeong et al. (2026) run the analogous
    +/-10% study and read it as a robustness ranking; here it is read as a stability check on the
    thing A2MC actually consumes.
    """
    rng = np.random.default_rng(seed)
    X = np.atleast_2d(np.asarray(X, dtype=float))
    n = len(X)
    if n < 3:
        return {"note": f"only {n} rows; top-k stability is undefined"}
    k = max(1, min(k, n))

    lo = np.asarray(model.spec.input_lower, dtype=float)
    hi = np.asarray(model.spec.input_upper, dtype=float)
    scale = np.where(hi > lo, hi - lo, 1.0)

    base = model.predict_batch(X).values
    names = model.spec.target_names
    targets = list(model.spec.targets)

    # RANK THE SAME QUANTITY `run_acceptance` RANKS. Both this check and the acceptance battery
    # score a shortlist, and until 2026-09-22 they built different ones: acceptance orders by
    # `|value - observed|` when a target declares an observation (line ~460), while this ordered
    # by the predicted LEVEL. For a calibration target the interesting cases are the ones CLOSEST
    # to the observation, not the ones with the smallest value, so the stability reported to the
    # human in `promote_surrogate review` was the stability of a shortlist nothing else uses.
    def _key(values: np.ndarray, j: int) -> np.ndarray:
        obs = targets[j].observed
        return np.abs(values[:, j] - obs) if obs is not None else values[:, j]

    overlaps: Dict[str, List[float]] = {t: [] for t in names}
    for _ in range(max(1, n_rep)):
        Xp = X + rng.normal(0.0, eps, size=X.shape) * scale
        Xp = np.clip(Xp, lo, hi)                    # stay inside the declared box
        pert = model.predict_batch(Xp).values
        for j, t in enumerate(names):
            a = set(np.argsort(_key(base, j))[:k].tolist())
            b = set(np.argsort(_key(pert, j))[:k].tolist())
            overlaps[t].append(len(a & b) / k)
    return {"eps": eps, "k": k, "n_rep": n_rep, "n": n,
            "top_k_overlap": {t: float(np.mean(v)) for t, v in overlaps.items()},
            # Stated rather than implied, so a reader of the report knows WHICH shortlist was
            # measured without reading this function.
            "ranked_on": {t: ("abs_error_vs_observed" if targets[j].observed is not None
                              else "predicted_level")
                          for j, t in enumerate(names)}}


# =============================================================================
# Test 5 — confirmation rate, measured in use
# =============================================================================

def record_confirmation(predicted: BatchPrediction, observed: Sequence[Dict[str, float]]
                        ) -> Dict[str, Any]:
    """Compare physics-confirmed results against what the surrogate predicted.

    This is the only number that decides whether the loop is better off, and it
    cannot be computed offline. Call it after every physics confirmation batch
    (docs/41 step D4) and track it as the live health metric. A falling
    confirmation rate is the signal to refit or to retire the artifact for that
    region, and a single disagreement is not a failure but the most informative
    training point available.
    """
    names = predicted.spec.target_names
    n = min(predicted.n, len(observed))
    hit = {nm: 0 for nm in names}
    total = {nm: 0 for nm in names}
    for i in range(n):
        for j, nm in enumerate(names):
            if nm not in observed[i]:
                continue
            v = float(observed[i][nm])
            if not np.isfinite(v):
                continue
            total[nm] += 1
            if predicted.lower is None or predicted.upper is None:
                continue
            if predicted.lower[i, j] <= v <= predicted.upper[i, j]:
                hit[nm] += 1
    per = {nm: (hit[nm] / total[nm] if total[nm] else float("nan")) for nm in names}
    tot = sum(total.values())
    return {"per_target": per,
            "overall": (sum(hit.values()) / tot) if tot else float("nan"),
            "n_confirmed": n}


# =============================================================================
# Learner bake-off — pick the family on evidence, not taste
# =============================================================================

def compare_learners(spec, X, Y, viable=None, learners=("rf", "gbm", "gp", "mlp"),
                     classifiers=("rf",), tier: str = "S1",
                     rank_for: str = "screen", alpha: float = 0.05,
                     test_fraction: float = 0.25,
                     random_state: int = 0, learner_kw: Optional[Dict[str, Dict]] = None,
                     **acceptance_kw) -> Dict[str, Any]:
    """Fit each learner family on the same split and score them identically.

    Which model family suits a given site is an empirical question, not a
    matter of taste: tree families represent thresholds but not smooth trends,
    a GP does the reverse and additionally gives a variance that grows away from
    data, and an MLP ensemble is the only family that can carry a
    knowledge-guided loss. Rather than picking one on priors, fit them all and
    let the acceptance battery rank them.

    ``alpha`` is an explicit parameter rather than part of ``acceptance_kw``
    because it does double duty: it sets each model's conformal level AND the
    nominal the ranking measures coverage against. Those must be the same
    number, and threading it through ``**kwargs`` let them silently diverge.

    ``rank_for`` selects the ordering, because **which family wins depends on
    what you are doing** (see `RANK_KEYS`). Screening ranks on top-k recall and
    barely cares about interval width; ruling out gates on coverage and then
    prefers the TIGHTEST honest interval, because a band wide enough to overlap
    everything excludes nothing. Never R2 or RMSE: a family that wins on RMSE
    while under-covering licenses exclusions it has not earned.

    Returns a dict with per-learner reports plus a ``ranking`` list, best first.
    Learners that fail to fit are recorded with their error rather than
    silently dropped, since a missing row would otherwise read as "not tried".
    """
    from .tiers import S0Surrogate, S1Surrogate

    X = np.atleast_2d(np.asarray(X, dtype=float))
    Y = np.atleast_2d(np.asarray(Y, dtype=float))
    learner_kw = learner_kw or {}

    rng = np.random.default_rng(random_state)
    idx = rng.permutation(len(X))
    n_test = max(1, int(round(test_fraction * len(X))))
    te, tr = idx[:n_test], idx[n_test:]
    viable = None if viable is None else np.asarray(viable, dtype=bool)

    # S1 has TWO halves and both are the caller's choice, so a bake-off that
    # varied only the regressor would compare four half-approaches over one
    # fixed other half. Crossing the two lists makes the comparison honest;
    # `classifiers=("rf",)` keeps the common case to one column.
    combos = ([(lr, cl) for lr in learners for cl in classifiers]
              if tier == "S1" else [(lr, None) for lr in learners])

    results: Dict[str, Any] = {}
    for lr_name, cl_name in combos:
        name = lr_name if (cl_name is None or len(classifiers) == 1) \
            else f"{lr_name}/{cl_name}"
        try:
            kw = dict(learner_kw.get(lr_name, {}))
            if tier == "S1":
                model = S1Surrogate(spec, learner=lr_name, classifier=cl_name,
                                    alpha=alpha, random_state=random_state, **kw)
            else:
                model = S0Surrogate(spec, learner=lr_name, **kw)
            model.fit(X[tr], Y[tr], None if viable is None else viable[tr])
            rep = run_acceptance(
                model, X[te], Y[te],
                Y_train=Y[tr] if viable is None else Y[tr][viable[tr]],
                viable_test=None if viable is None else viable[te],
                **acceptance_kw)
            tgt = list(rep.per_target.values())
            results[name] = {
                "report": rep,
                "passed": rep.passed,
                "mean_top_k_recall": float(np.nanmean(
                    [d.get("top_k_recall", np.nan) for d in tgt])),
                "mean_spearman": float(np.nanmean(
                    [d.get("spearman", np.nan) for d in tgt])),
                "mean_coverage": float(np.nanmean(
                    [d.get("coverage", np.nan) for d in tgt])),
                "mean_width": float(np.nanmean(
                    [d.get("mean_width", np.nan) for d in tgt])),
                "normalized_intervals": getattr(model, "normalized", False),
                "learner": lr_name,
                "classifier": cl_name,
                "classifier_accuracy": (
                    rep.overall.get("classifier", {}).get("boundary_accuracy",
                                                          float("nan"))),
                "model": model,
            }
        except Exception as exc:                      # noqa: BLE001 — recorded, not hidden
            results[name] = {"error": f"{type(exc).__name__}: {exc}"}

    ranking = rank_results(results, rank_for=rank_for, alpha=alpha)
    return {"results": results, "ranking": ranking, "rank_for": rank_for,
            "best": ranking[0] if ranking else None}


# =============================================================================
# Ranking keys — which family wins DEPENDS ON WHAT YOU ARE DOING
# =============================================================================
#
# A single key cannot serve every use, and pretending otherwise misleads. Ranking
# on top-k recall with width only as a tiebreak can crown a family that wins on
# top-k while carrying several times another family's interval width and
# over-covering the nominal level. That is the "honest but useless" case this
# module warns about elsewhere -- and for SCREENING it is genuinely fine, because ranking is the
# product and width is irrelevant. For RULING OUT it is the opposite: an
# interval so wide it overlaps everything excludes nothing, so width IS the
# product once coverage is met.

def _cov_gap(r: Dict[str, Any], alpha: float) -> float:
    """How far short of nominal coverage, 0 when met or unmeasurable."""
    c = r.get("mean_coverage", float("nan"))
    return max(0.0, (1.0 - alpha) - c) if np.isfinite(c) else 0.0


RANK_KEYS = {
    # Ranking is the product; width is nearly irrelevant.
    "screen": lambda r, a: (-r["mean_top_k_recall"], -r["mean_spearman"],
                            _cov_gap(r, a), r["mean_width"]),
    "search": lambda r, a: (-r["mean_top_k_recall"], -r["mean_spearman"],
                            _cov_gap(r, a), r["mean_width"]),
    # Getting the response SHAPE right matters more than the top-k head.
    "sensitivity": lambda r, a: (-r["mean_spearman"], -r["mean_top_k_recall"],
                                 r["mean_width"]),
    # Coverage is a gate, not a score: miss it and nothing may be excluded.
    # Then a CONSTANT-width family is demoted, because one width everywhere
    # cannot localise where the reachable set approaches the target box. Only
    # then does tightness rank, since among honest intervals the narrow one
    # carries more information.
    "rule_out": lambda r, a: (_cov_gap(r, a), not r.get("normalized_intervals", False),
                              r["mean_width"], -r["mean_top_k_recall"]),
    # The original compromise, kept so old behaviour is reproducible.
    "balanced": lambda r, a: (-r["mean_top_k_recall"], _cov_gap(r, a),
                              r["mean_width"]),
}


def rank_results(results: Dict[str, Any], rank_for: str = "screen",
                 alpha: float = 0.05) -> List[str]:
    """Order bake-off entries for a stated use. Failed fits always sort last."""
    if rank_for not in RANK_KEYS:
        raise ValueError(
            f"unknown rank_for {rank_for!r}; choose from {sorted(RANK_KEYS)}")
    keyfn = RANK_KEYS[rank_for]

    def key(item):
        name, r = item
        if "error" in r:
            return (1,)                     # errors last, regardless of scheme
        return (0,) + tuple(float(v) for v in keyfn(r, alpha))

    return [n for n, _ in sorted(results.items(), key=key)]


def bakeoff_summary(cmp: Dict[str, Any]) -> str:
    """One line per combination, best first.

    `cliff` is the classifier's accuracy NEAR the alive/dead boundary, not
    overall: a global figure is dominated by easy interior points and would look
    excellent while the boundary that decides everything is unresolved.
    """
    lines = [f"(ranked for: {cmp.get('rank_for', 'screen')})",
             f"{'combo':14s} {'pass':5s} {'top-k':>6s} {'rho':>6s} "
             f"{'cover':>6s} {'width':>10s} {'cliff':>6s}  intervals"]
    for name in cmp["ranking"]:
        r = cmp["results"][name]
        if "error" in r:
            lines.append(f"{name:14s} ERROR  {r['error'][:56]}")
            continue
        cliff = r.get("classifier_accuracy", float("nan"))
        lines.append(
            f"{name:14s} {'yes' if r['passed'] else 'no':5s} "
            f"{r['mean_top_k_recall']:6.2f} {r['mean_spearman']:6.3f} "
            f"{r['mean_coverage']:6.3f} {r['mean_width']:10.4g} "
            f"{cliff:6.2f}  "
            f"{'normalized' if r['normalized_intervals'] else 'constant'}")
    return "\n".join(lines)
