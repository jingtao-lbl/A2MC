#!/usr/bin/env python
"""Diagnose one attempt of a surrogate build from its saved predictions on the VALIDATION partition.

visibility: public

The command half of `models/surrogate/diagnose.py` (`build-surrogate`, the build loop and Step 10;
`docs/49_Surrogate_Build_Loop_Plan.md`, Section 6.1). It writes `diagnosis.json` (every number),
`diagnosis.txt` (the same in words) and `diagnosis.png` (one standard figure) into `--out`, the
attempt's stem folder, and prints which signatures are present. It never prints a verdict: the
mechanism is decided by whoever reads the signatures.

Two subcommands:

  trajectory   a sequence emulator's predictions, `(n_cases, n_targets, n_steps)` in an `.npz` with
               `pred` and `targets`, plus `cases` and `dates` where the fit saved them, and `held`
               (the scored steps) or `actual` (the truth) when it saved those. Truth otherwise comes
               from `--truth`, an `.npz` with `traj`, `targets`, `cases` and `dates`.
  ranking      an offline_search surrogate's scored scalars, one CSV per arm with a `case` column
               and one column per target, against the truth CSV and `validation/targets.yaml`.

Each `--pred` is `LABEL=PATH`, or a PATH whose parent folder names the arm. Arms whose labels differ
only in a trailing `_seed<N>` are seed replicates of one arm (`--seed-pattern`).

Every arm also gets two mechanism ESTIMATES (`build-surrogate` Step 8), each a stated correction of
its own predictions and never a ceiling: removing each case's linear error trend (`trend_oracle`),
and, for an emulator whose windows start blind, removing that blind start
(`window_reset_sensitivity`). Whether the windows start blind is read from the artifact's
`tier.json`, which every class declares, so the estimate runs where it applies and says "not
applicable" or "UNKNOWN" where it does not. With `--drivers` and the reference and scored years,
`condition_coverage` measures how new each scored period is, jointly and in sequence, and each
arm's daily error is set against that novelty.

Refusals: given `--ledger` (a build's ledger, whose `partitions.final_test` declares the final test)
or `--final-test-cases` / `--final-test-years`, predictions whose scored cells touch the final test
are refused. The final test is read once, after the artifact is frozen, and never diagnosed on.

Usage:
    python scripts/diagnose_surrogate.py trajectory --pred <arm>/heldout.npz [--pred ...] \
        --truth <truth.npz> --out <stem> [--scored-years 2022 2023] [--reference-years 2016 2019] \
        [--blocks 2006-2010 2011-2015 2015-2019] [--events cut_dates.csv] [--event-window 30] \
        [--drivers weather.npz] [--derived Reco=RA+RH] [--scope "new conditions"] [--ledger <json>]
    python scripts/diagnose_surrogate.py ranking --pred <arm>=<pred.csv> [--pred ...] \
        --truth-csv <Y_valid.csv> --targets-yaml <targets.yaml> --out <stem>

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from models.surrogate import diagnose as dg                           # noqa: E402


# ------------------------------------------------------------------------------------------------
# loading
# ------------------------------------------------------------------------------------------------

def _label_path(spec: str) -> tuple[str, Path]:
    if "=" in spec:
        lab, p = spec.split("=", 1)
        return lab, Path(p)
    p = Path(spec)
    return p.parent.name, p


def _fit_info(arm_dir: Path) -> dict | None:
    """The fit record beside the predictions: fit_info.json, else the fit_info block of a score file."""
    f = arm_dir / "fit_info.json"
    if f.is_file():
        return json.loads(f.read_text())
    for name in ("score.json", "emulator_score.json"):
        f = arm_dir / name
        if f.is_file():
            fi = json.loads(f.read_text()).get("fit_info")
            if fi:
                return fi
    return None


def _declares_blind(cls: str) -> bool | None:
    """The class's own `STARTS_WINDOWS_BLIND`, for an artifact saved before `tier.json` recorded it."""
    import importlib
    from models.surrogate.base import SurrogateModel
    for mod in ("tiers", "multioutput", "sequence", "spatiotemporal", "graphs", "fields", "operators"):
        try:
            importlib.import_module(f"models.surrogate.{mod}")
        except ImportError:
            continue
    todo, seen = list(SurrogateModel.__subclasses__()), {}
    while todo:
        c = todo.pop()
        seen[c.__name__] = c
        todo.extend(c.__subclasses__())
    return seen[cls].STARTS_WINDOWS_BLIND if cls in seen else None


def _window_layout(arm_dir: Path, fi: dict | None, n_steps: int, a: argparse.Namespace) -> dict:
    """Where the arm's prediction cut the record into windows that start blind, read from the
    artifact (`tier.json`, written by `SurrogateModel.save`), else from the fit record and
    `--window-steps` for an artifact saved before the declaration existed. `applies` is True, False
    (the class carries its memory, or has no time axis) or None (unknown: the reason says what to pass)."""
    from models.surrogate.sequence import cut_windows
    tier = arm_dir / "tier.json"
    info = json.loads(tier.read_text()) if tier.is_file() else {}
    cls = info.get("class")
    blind = info.get("starts_windows_blind", _declares_blind(cls) if cls else None)
    if blind is False:
        return {"applies": False, "class": cls, "why": f"{cls} declares that its windows do not start blind"}
    lay = dict(info.get("window_layout") or {})
    if not lay.get("chunk_days"):
        steps = (fi or {}).get("chunk_days") or a.window_steps
        if blind is None and not a.window_steps:
            return {"applies": None, "class": cls,
                    "why": f"no tier.json in {arm_dir} declares the class; pass --fit-dir or --window-steps"}
        if not steps:
            return {"applies": None, "class": cls,
                    "why": f"{cls} starts its windows blind, and neither its artifact nor --window-steps "
                           f"gives the window length"}
        lay = {"chunk_days": int(steps), "chunk_rule": (fi or {}).get("chunk_rule", "legacy"),
               "warmup_days": (fi or {}).get("warmup_days", 0), "source": "fit record and --window-steps"}
    w = cut_windows(0, n_steps, lay["chunk_days"], lay.get("chunk_rule", "legacy"))
    return {"applies": True, "class": cls, **lay, "windows": w}


def _final_test(a: argparse.Namespace) -> dict | None:
    if a.ledger:
        # A build may have no final test yet (every held-out set already read, new runs pending): then
        # there is nothing to refuse, and the ledger is still recorded so `close-attempt` accepts this.
        led = json.loads(Path(a.ledger).read_text())
        return (led.get("partitions") or {}).get("final_test") or None
    if a.final_test_cases or a.final_test_years:
        return {"cases": a.final_test_cases or "all",
                "periods": ([[f"{a.final_test_years[0]}-01-01", f"{a.final_test_years[1]}-12-31"]]
                            if a.final_test_years else "all")}
    return None


def _derive(arr: np.ndarray, names: list[str], derived: list[str]) -> tuple[np.ndarray, list[str]]:
    """Append targets defined as sums of others, e.g. `Reco=RA+RH`, to a (cases, targets, steps) array."""
    for d in derived or []:
        new, rhs = d.split("=", 1)
        parts = [p.strip() for p in rhs.split("+")]
        if new in names or not all(p in names for p in parts):
            continue
        s = sum(arr[:, names.index(p)] for p in parts)
        arr = np.concatenate([arr, s[:, None]], axis=1)
        names = names + [new]
    return arr, names


# ------------------------------------------------------------------------------------------------
# trajectory
# ------------------------------------------------------------------------------------------------

def trajectory(a: argparse.Namespace) -> int:
    final_test = _final_test(a)
    truth_npz = np.load(a.truth, allow_pickle=True) if a.truth else None
    arms_in = [_label_path(s) for s in a.pred]
    fit_dirs = {lab: Path(d) for lab, d in (s.split("=", 1) for s in a.fit_dir)}
    report: dict = {"kind": "trajectory", "bar": a.bar, "scope": a.scope,
                    "inputs": {"pred": {lab: str(p) for lab, p in arms_in}, "truth": a.truth,
                               "events": a.events, "drivers": a.drivers, "ledger": a.ledger},
                    "rules": dg.SIGNATURE_RULES, "arms": {}}
    dates = years = doy = None
    T_all = T_names = T_cases = None
    if truth_npz is not None:
        T_names = [str(t) for t in truth_npz["targets"]]
        T_all, T_names = _derive(truth_npz["traj"].astype("f8"), T_names, a.derived)
        T_cases = truth_npz["cases"] if "cases" in truth_npz.files else None
        if "dates" in truth_npz.files:
            dates = dg.as_dates(truth_npz["dates"])
    events = []
    if a.events:
        events = dg.as_dates(r["date"] for r in csv.DictReader(open(a.events)))
        report["n_events"] = len(events)

    actuals: list = []
    arm_arrays: dict = {}
    for lab, path in arms_in:
        z = np.load(path, allow_pickle=True)
        names = [str(t) for t in z["targets"]]
        P, names_p = _derive(z["pred"].astype("f8"), names, a.derived)
        if "actual" in z.files:
            T, names_t = _derive(z["actual"].astype("f8"), names, a.derived)
            cases = z["cases"] if "cases" in z.files else np.arange(len(P))
            actuals.append((T, names_t))
        else:
            if T_all is None:
                raise SystemExit(f"{path} carries no `actual`; pass --truth")
            if "cases" in z.files and T_cases is not None and not np.array_equal(z["cases"], T_cases):
                raise SystemExit(f"{path}: its cases are not the truth file's, in the same order")
            T, names_t, cases = T_all, T_names, (T_cases if T_cases is not None else np.arange(len(P)))
        a_dates = dg.as_dates(z["dates"]) if "dates" in z.files else dates
        if dates is not None and a_dates is not None and [d.isoformat() for d in a_dates] != \
                [d.isoformat() for d in dates]:
            raise SystemExit(f"{path}: its dates are not the truth file's")
        n = P.shape[2]
        if a_dates is not None:
            dates = a_dates
            years, doy = dg.years_of(dates), dg.day_of_year(dates)
        if a.scored_years or a.scored_list:
            if years is None:
                raise SystemExit("--scored-years / --scored-list need dates in the predictions or the truth file")
            scored = (np.isin(years, a.scored_list) if a.scored_list else
                      (years >= a.scored_years[0]) & (years <= a.scored_years[1]))
        elif "held" in z.files:
            scored = np.asarray(z["held"], bool)
        else:
            scored = np.ones(n, bool)
        dg.assert_not_final_test(list(cases), dates, scored, final_test)
        ref = None
        if years is not None and (a.reference_years or a.reference_list):
            ref = (np.isin(years, a.reference_list) if a.reference_list else
                   (years >= a.reference_years[0]) & (years <= a.reference_years[1]))
        post = dg.post_event_mask(dates, events, a.event_window) if (events and dates is not None) else None
        fi = _fit_info(fit_dirs.get(lab, path.parent))
        lay = _window_layout(fit_dirs.get(lab, path.parent), fi, n, a)
        arm = {"path": str(path), "n_cases": int(P.shape[0]), "n_scored_steps": int(scored.sum()),
               "training_record": dg.training_record(fi, a.scope) if fi else None,
               "window_layout": {k: v for k, v in lay.items() if k != "windows"}, "targets": {}}
        arm_arrays[lab] = (P, names_p, T, names_t, scored, lay.get("windows"))
        if years is not None:
            arm["scored_years"] = sorted({int(y) for y in years[scored]})
        for t in (a.targets or names_p):
            if t not in names_p or t not in names_t:
                continue
            p, q = P[:, names_p.index(t)], T[:, names_t.index(t)]
            blk = {"within_case": dg.within_case_skill(q, p, scored, a.bar),
                   "level_bias": dg.level_bias(q, p, scored),
                   "trend_oracle": dg.trend_oracle(q, p, scored, a.bar)}
            if lay["applies"]:
                blk["window_reset"] = dg.window_reset_sensitivity(q, p, scored, lay["windows"], bar=a.bar)
            if doy is not None:
                blk["anomaly"] = dg.anomaly_skill(q, p, doy, scored)
            if ref is not None and doy is not None:
                blk["own_average_year"] = dg.own_average_year(q, doy, ref, scored, a.bar)
            if post is not None:
                blk["event_concentration"] = dg.event_concentration(q, p, scored, post)
            arm["targets"][t] = blk
        report["arms"][lab] = arm

    # ---- measurements of the truth and the drivers, shared by every arm -----------------------
    # Predictions that carry their own actuals are the truth for these too when no --truth is given,
    # provided every arm's actuals agree; otherwise the record-wide measurements are left out.
    if T_all is None and actuals:
        T0, n0 = actuals[0]
        if all(n == n0 and t.shape == T0.shape and np.array_equal(t, T0) for t, n in actuals[1:]):
            T_all, T_names = T0, n0
            report["truth_from"] = "the predictions' own actuals"
    first = next(iter(report["arms"].values()))
    scored_years = first.get("scored_years", [])
    report["scored_periods"] = scored_years
    if a.reference_list:
        report["reference_periods"] = sorted(a.reference_list)
    elif a.reference_years:
        report["reference_periods"] = list(range(a.reference_years[0], a.reference_years[1] + 1))
    if T_all is not None and years is not None:
        tg = [t for t in (a.targets or T_names) if t in T_names]
        report["record_trend"] = {t: dg.record_trend(T_all[:, T_names.index(t)], years) for t in tg}
        if a.blocks:
            blocks = {b: tuple(int(x) for x in b.split("-")) for b in a.blocks}
            sc = np.isin(years, scored_years) if scored_years else None
            if sc is not None:
                report["block_references"] = {t: dg.block_references(T_all[:, T_names.index(t)], years, doy,
                                                                     blocks, sc, a.bar) for t in tg}
    if a.drivers:
        dz = np.load(a.drivers, allow_pickle=True)
        M = dz[a.driver_key].astype("f8")
        dn = [str(x) for x in dz[a.driver_names_key]] if a.driver_names_key in dz.files else None
        d_dates = dg.as_dates(dz["dates"]) if "dates" in dz.files else dates
        d_years = dg.years_of(d_dates)
        report["repeated_periods"] = dg.repeated_periods(M, d_years, a.repeat_threshold, a.repeat_max_shift)
        if report.get("reference_periods") and scored_years:
            tr = np.isin(d_years, report["reference_periods"])
            sc = np.isin(d_years, scored_years)
            report["driver_envelope"] = dg.driver_envelope(M, tr, sc, dn)
            cols = ([dn.index(c) for c in a.coverage_drivers] if (a.coverage_drivers and dn)
                    else list(range(M.shape[1])))
            pos = dg.day_of_year(d_dates) - 1
            cov = dg.condition_coverage(M[:, cols], d_years, pos, report["reference_periods"], scored_years,
                                        cycle=365, copy_threshold=a.repeat_threshold,
                                        max_shift=a.repeat_max_shift)
            nov = cov.pop("_novelty_by_step")
            cov["drivers"] = [dn[c] for c in cols] if dn else cols
            report["condition_coverage"] = cov
            same = dates is not None and len(d_dates) == len(dates) and all(
                x == y for x, y in zip(d_dates, dates))
            for lab, (P_, np_, T_, nt_, sc_, win) in arm_arrays.items():
                if not same:
                    report["arms"][lab]["error_vs_novelty"] = {"why": "the drivers' dates are not the predictions'"}
                    continue
                excl = np.zeros(len(sc_), bool)
                if win:
                    excl = dg.window_positions(len(sc_), win) < a.window_early
                keep_ = (sc_ & ~excl)[sc_]
                per = {}
                errs = []
                for t in report["arms"][lab]["targets"]:
                    e = dg.daily_error(T_[:, nt_.index(t)], P_[:, np_.index(t)], sc_)
                    errs.append(e)
                    per[t] = dg.rank_correlation(e[keep_], nov[sc_][keep_])
                allr = dg.rank_correlation(np.nanmean(errs, axis=0)[keep_], nov[sc_][keep_]) if errs else float("nan")
                report["arms"][lab]["error_vs_novelty"] = {
                    "spearman_all_targets": allr, "spearman_by_target": per,
                    "excluded_window_start_steps": int(a.window_early) if win else 0,
                    "n_steps": int(keep_.sum())}

    # ---- seed replicates ------------------------------------------------------------------------
    pat = re.compile(a.seed_pattern)
    groups: dict = {}
    for lab in report["arms"]:
        m = pat.match(lab)
        groups.setdefault(m.group(1) if m else lab, []).append(lab)
    if any(len(v) > 1 for v in groups.values()):
        sg = {}
        for t in sorted({t for arm in report["arms"].values() for t in arm["targets"]}):
            vals = {g: {lab: report["arms"][lab]["targets"][t]["within_case"]["r2"] for lab in labs
                        if t in report["arms"][lab]["targets"]} for g, labs in groups.items()}
            sg[t] = dg.seed_gap(vals, order=list(groups))
        report["seed_gap"] = sg

    report["signatures"] = dg.signatures(report)
    return _write(report, Path(a.out), a)


# ------------------------------------------------------------------------------------------------
# ranking (offline_search)
# ------------------------------------------------------------------------------------------------

def _read_csv(path: str) -> tuple[np.ndarray, dict]:
    rows = list(csv.DictReader(open(path)))
    cases = np.array([str(r["case"]) for r in rows])
    cols = {c: np.array([float(r[c]) for r in rows]) for c in rows[0] if c not in ("case", "status")}
    return cases, cols


def ranking(a: argparse.Namespace) -> int:
    import yaml
    spec = yaml.safe_load(Path(a.targets_yaml).read_text())["targets"]
    scored = [n for n, v in spec.items() if v.get("scored", True) is not False and v.get("observed") is not None]
    obs = np.array([float(spec[n]["observed"]) for n in scored])
    unc = np.array([float(spec[n]["uncertainty"]) for n in scored])
    half = unc * np.abs(obs) if a.uncertainty == "relative" else unc
    tc, tcols = _read_csv(a.truth_csv)
    final_test = _final_test(a)
    dg.assert_not_final_test(list(tc), None, None, final_test)
    T = np.column_stack([tcols[n] for n in scored])
    report = {"kind": "ranking", "targets": scored, "k": a.k, "bar": a.bar, "rules": dg.SIGNATURE_RULES,
              "inputs": {"pred": a.pred, "truth_csv": a.truth_csv, "targets_yaml": a.targets_yaml,
                         "ledger": a.ledger},
              "ranking": {}}
    for spec_ in a.pred:
        lab, p = _label_path(spec_)
        pc, pcols = _read_csv(str(p))
        if not np.array_equal(pc, tc):
            raise SystemExit(f"{p}: its cases are not the truth CSV's, in the same order")
        P = np.column_stack([pcols[n] for n in scored])
        report["ranking"][lab] = dg.ranking_diagnosis(P, T, obs, half, names=scored, k=a.k, bar=a.bar,
                                                      draws=a.draws, seed=a.seed)
    report["signatures"] = dg.signatures(report)
    return _write(report, Path(a.out), a)


# ------------------------------------------------------------------------------------------------
# output
# ------------------------------------------------------------------------------------------------

def _f(x, fmt=".3f") -> str:
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else format(x, fmt)


def _text(r: dict) -> list[str]:
    L = [f"diagnosis ({r['kind']}); signatures are indicators, not a verdict"]
    if r["kind"] == "trajectory":
        L.append(f"bar {r['bar']}; scope {r.get('scope') or 'not declared'}; scored years "
                 f"{r.get('scored_periods') or 'all steps'}; reference years {r.get('reference_periods') or 'not given'}")
        for lab, arm in r["arms"].items():
            tr = arm.get("training_record")
            rec = (f"best epoch {tr.get('best_epoch')} of {tr.get('epochs_run')} run (counted from 0), patience "
                   f"stop {tr.get('stopped_by_patience')}, selected on {tr.get('selected_on') or 'n/a'}" if tr
                   else "no fit record found (pass --fit-dir LABEL=DIR)")
            L.append(f"\n{lab}: {arm['n_cases']} cases, {arm['n_scored_steps']} scored steps; {rec}")
            L.append("  target  within-R2  >=bar  pooled  anomaly  own-avg-yr  post-event x  bias")
            for t, b in arm["targets"].items():
                w = b["within_case"]
                L.append(f"  {t:6s}  {_f(w['r2']):>9s}  {_f(w['frac_cases_above_bar'], '.2f'):>5s}  "
                         f"{_f(w.get('r2_pooled')):>6s}  {_f(b.get('anomaly', {}).get('anomaly_r2_median')):>7s}  "
                         f"{_f(b.get('own_average_year', {}).get('r2')):>10s}  "
                         f"{_f(b.get('event_concentration', {}).get('concentration'), '.2f'):>12s}  "
                         f"{_f(b['level_bias'], '+.1%'):>6s}")
        L.append("\nmechanism estimates (what one stated correction would buy; not ceilings), within-case R2 before -> after:")
        for lab, arm in r["arms"].items():
            L.append(f"  {lab}: trend removed: " + ", ".join(
                f"{t} {_f(b['trend_oracle']['r2_before'])}->{_f(b['trend_oracle']['r2_after'])}"
                for t, b in arm["targets"].items() if "trend_oracle" in b))
            wl = arm.get("window_layout") or {}
            if wl.get("applies"):
                L.append(f"  {lab}: blind window start removed ({wl.get('class')}, {wl.get('chunk_days')}-step "
                         f"windows, history {wl.get('warmup_days', 0)}): " + ", ".join(
                             f"{t} {_f(b['window_reset']['r2_before'])}->{_f(b['window_reset']['r2_after'])} "
                             f"(early x{_f(b['window_reset']['early_ratio'], '.2f')})"
                             for t, b in arm["targets"].items() if "window_reset" in b))
            else:
                L.append(f"  {lab}: blind window start: " + ("not applicable, " if wl.get("applies") is False
                                                             else "UNKNOWN, ") + str(wl.get("why")))
            ev = arm.get("error_vs_novelty")
            if ev and "spearman_all_targets" in ev:
                L.append(f"  {lab}: daily error against condition novelty, Spearman {_f(ev['spearman_all_targets'], '+.2f')} "
                         f"over {ev['n_steps']} scored steps (" + ", ".join(
                             f"{t} {_f(v, '+.2f')}" for t, v in ev["spearman_by_target"].items()) + ")")
        cov = r.get("condition_coverage")
        if cov:
            L.append(f"condition coverage (drivers jointly and in sequence; {len(cov['drivers'])} drivers; copies held "
                     f"out together {cov['copy_groups'] or 'none'}):")
            for k, v in cov["feature_sets"].items():
                L.append(f"  {k}: " + "; ".join(
                    f"{p} median {_f(v['median'][p])}, rank {v['rank'][p]} of {v['n_ranked']} (1 = most novel), "
                    f"{_f(v['share_above_threshold'][p], '.1%')} of steps beyond the training {cov['quantile']:.0%} "
                    f"quantile {_f(v['threshold'])}" for p in cov["scored_periods"])
                         + f"; training periods {_f(min(v['median'][p] for p in cov['ranked_periods']))} to "
                           f"{_f(max(v['median'][p] for p in cov['ranked_periods']))}")
        for t, v in (r.get("record_trend") or {}).items():
            L.append(f"truth {t}: trend {_f(v['frac_of_mean_per_decade'], '+.1%')} of the mean per decade")
        for t, b in (r.get("block_references") or {}).items():
            L.append(f"own average year by block, {t}: " + ", ".join(f"{k} {_f(x)}" for k, x in b.items()))
        if r.get("driver_envelope"):
            L.append(f"drivers outside the training range on {_f(r['driver_envelope']['share_steps_outside_any'], '.1%')} "
                     "of scored steps")
        if r.get("repeated_periods"):
            rp = r["repeated_periods"]
            L.append(f"periods whose driver anomalies correlate above {rp['threshold']} at a shift of up to "
                     f"{rp.get('max_shift', 0)} steps: "
                     + (", ".join(f"{p['earlier']}->{p['later']} ({p['r']:.4f}, shift {p.get('shift', 0):+d})"
                                  for p in rp["pairs"]) or "none"))
        for t, sg in (r.get("seed_gap") or {}).items():
            for c in sg["comparisons"]:
                L.append(f"{t} {c['from']} -> {c['to']}: gain {c['gain']:+.3f}, seed noise {c['seed_noise']:.3f}, "
                         f"beyond noise {c['beyond_noise']}")
    else:
        for lab, rk in r["ranking"].items():
            V = rk["V"]
            L.append(f"\n{lab}: V recall {V['recall']:.1f} (ceiling {V['ceiling_mean']:.2f} at s {V['s']:.3f}, "
                     f"s* {_f(V['s_star'], '.4f')}), regret {V['regret']:.3f} half-widths; composite RMSRE "
                     f"recall {rk['composite_rmsre']['recall']:.1f}")
            for t, v in rk["targets"].items():
                L.append(f"  {t:10s} s {v['s']:.3f}  s* {_f(v['s_star'], '.4f')}  recall {v['recall']:.1f}  "
                         f"regret {v['regret']:.3f}")
    L.append("\nSIGNATURES PRESENT (provisional rules; the mechanism is the reader's decision):")
    for s in r["signatures"] or []:
        where = " ".join(f"{k} {s[k]}" for k in ("arm", "target") if k in s)
        L.append(f"  - {s['indicator']} [{s['mechanism']}] {where}: {json.dumps(s['numbers'], default=float)}")
    if not r["signatures"]:
        L.append("  none")
    return L


def _figure(r: dict, out: Path, a: argparse.Namespace) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(REPO / "tools"))
    from figure_provenance import save_figure
    plt.rcParams.update({
        "savefig.dpi": 200, "figure.constrained_layout.use": True,
        "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
        "legend.frameon": False,
    })
    pal = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#BBBBBB", "#000000"]
    arms = list(r["arms"])
    targets = sorted({t for v in r["arms"].values() for t in v["targets"]},
                     key=lambda t: list(next(iter(r["arms"].values()))["targets"]).index(t)
                     if t in next(iter(r["arms"].values()))["targets"] else 99)
    has_ev = any("event_concentration" in b for v in r["arms"].values() for b in v["targets"].values())
    has_tr = bool(r.get("record_trend"))
    fig, axs = plt.subplots(1, 2 + has_tr, figsize=(4.4 * (2 + has_tr), 3.8))
    w = 0.8 / max(len(arms), 1)
    x = np.arange(len(targets))
    for i, lab in enumerate(arms):
        tg = r["arms"][lab]["targets"]
        axs[0].bar(x + (i - (len(arms) - 1) / 2) * w, [tg[t]["within_case"]["r2"] if t in tg else np.nan
                                                       for t in targets], w, color=pal[i % len(pal)], label=lab)
        key = (lambda b: b.get("event_concentration", {}).get("concentration")) if has_ev else (lambda b: b["level_bias"])
        axs[1].bar(x + (i - (len(arms) - 1) / 2) * w, [key(tg[t]) if t in tg else np.nan for t in targets], w,
                   color=pal[i % len(pal)])
    ref = [next((v["targets"][t].get("own_average_year", {}).get("r2") for v in r["arms"].values()
                 if t in v["targets"]), None) for t in targets]
    if any(v is not None for v in ref):
        axs[0].plot(x, [np.nan if v is None else v for v in ref], "_", color="#000000", ms=18, mew=2,
                    label="each case's own average year over the reference years")
    axs[0].axhline(r["bar"], color="0.4", lw=0.8, ls="--")
    axs[0].set_xticks(x, targets)
    axs[0].set_ylabel("within-case median R$^2$ on the scored steps")
    axs[0].set_title("(a) skill against the bar and a no-network reference")
    lo = min(0.0, np.nanmin([r["arms"][l]["targets"][t]["within_case"]["r2"] for l in arms
                             for t in targets if t in r["arms"][l]["targets"]] + [0.0]))
    axs[0].set_ylim(max(lo - 0.05, -1.05), 1.0)        # a margin, so the lowest bar is not cut by the axis
    axs[1].axhline(1.0 if has_ev else 0.0, color="0.4", lw=0.8, ls=":")
    axs[1].set_xticks(x, targets)
    axs[1].set_ylabel("error share after events / their share of steps" if has_ev
                      else "median bias, (mean pred - mean truth) / |mean truth|")
    axs[1].set_title("(b) " + ("is the error concentrated after events?" if has_ev else "level bias"))
    if has_tr:
        sc, rf = set(r.get("scored_periods") or []), set(r.get("reference_periods") or [])
        for j, (t, v) in enumerate(r["record_trend"].items()):
            tot = np.array(v["median_total"])
            axs[2].plot(v["periods"], tot / np.mean(tot), color=pal[j % len(pal)], lw=1.2, marker="o", ms=3, label=t)
        for y in sorted(sc):
            axs[2].axvspan(y - 0.5, y + 0.5, color="#D55E00", alpha=0.12, lw=0)
        for y in sorted(rf):
            axs[2].axvspan(y - 0.5, y + 0.5, color="#0072B2", alpha=0.08, lw=0)
        from matplotlib.ticker import MaxNLocator
        axs[2].xaxis.set_major_locator(MaxNLocator(integer=True))
        axs[2].set_xlabel("year (blue: reference, orange: scored)")
        axs[2].set_ylabel("cases' median annual total / its mean")
        axs[2].set_title("(c) does the truth drift across the record?")
        axs[2].legend(loc="lower left", fontsize=7.5, ncol=2)
    h, l_ = axs[0].get_legend_handles_labels()
    fig.legend(h, l_, loc="outside lower center", ncol=min(len(h), 5), fontsize=7.8)
    sig = sorted({s["indicator"] for s in r["signatures"]})
    fig.suptitle("Diagnosis on the validation partition; signatures present: " + (", ".join(sig) or "none"),
                 fontsize=9.5)
    save_figure(fig, out / "diagnosis.png", args=vars(a),
                inputs=[p for p in r["inputs"].get("pred", {}).values()], data=[str(out / "diagnosis.json")])
    plt.close(fig)


def _write(report: dict, out: Path, a: argparse.Namespace) -> int:
    out.mkdir(parents=True, exist_ok=True)
    (out / "diagnosis.json").write_text(json.dumps(report, indent=1, default=float))
    text = _text(report)
    (out / "diagnosis.txt").write_text("\n".join(text) + "\n")
    print("\n".join(text))
    if report["kind"] == "trajectory" and not a.no_figure:
        _figure(report, out, a)
    print(f"wrote {out}/diagnosis.json, diagnosis.txt" + ("" if a.no_figure or report["kind"] != "trajectory"
                                                           else ", diagnosis.png"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("trajectory", "ranking"):
        s = sub.add_parser(name)
        s.add_argument("--pred", action="append", required=True, help="LABEL=PATH, or PATH (label: its folder)")
        s.add_argument("--out", required=True, help="the attempt's stem folder")
        s.add_argument("--ledger", help="a build ledger; its partitions.final_test is refused")
        s.add_argument("--final-test-cases", nargs="+")
        s.add_argument("--final-test-years", nargs=2, type=int)
        s.add_argument("--no-figure", action="store_true")
    t = sub.choices["trajectory"]
    t.add_argument("--truth", help=".npz with traj, targets, cases, dates (not needed when the "
                                   "predictions carry `actual`)")
    t.add_argument("--fit-dir", action="append", default=[],
                   help="LABEL=DIR: where an arm's fit record is, when its predictions were moved away from it")
    t.add_argument("--scored-years", nargs=2, type=int, help="default: the npz's `held` mask, else every step")
    t.add_argument("--reference-years", nargs=2, type=int, help="the training period, for the reference "
                                                                "climatology and the driver envelope")
    t.add_argument("--reference-list", nargs="+", type=int,
                   help="the training years as a list, when they are not contiguous (an interior test period)")
    t.add_argument("--scored-list", nargs="+", type=int, help="the scored years as a list")
    t.add_argument("--blocks", nargs="+", help="equal-length year blocks, e.g. 2006-2010 2011-2015")
    t.add_argument("--events", help="CSV with a `date` column: management or disturbance events")
    t.add_argument("--event-window", type=int, default=30)
    t.add_argument("--drivers", help=".npz with the daily drivers, (n_steps, n_drivers), and dates")
    t.add_argument("--driver-key", default="met")
    t.add_argument("--driver-names-key", default="features")
    t.add_argument("--repeat-threshold", type=float, default=0.9,
                   help="median per-driver anomaly correlation above which two periods are copies; on one "
                        "case's daily drivers the strongest distinct pair reached 0.26 and the weakest copy 0.984")
    t.add_argument("--repeat-max-shift", type=int, default=60,
                   help="also compare each pair of periods with one displaced by up to this many steps")
    t.add_argument("--coverage-drivers", nargs="+",
                   help="driver names the condition coverage uses (default: every driver column)")
    t.add_argument("--window-steps", type=int,
                   help="window length for an artifact saved before tier.json recorded its windows")
    t.add_argument("--window-early", type=int, default=30,
                   help="steps at each window's start left out of the error-against-novelty correlation")
    t.add_argument("--derived", nargs="+", default=[], help="targets defined as sums, e.g. Reco=RA+RH")
    t.add_argument("--targets", nargs="+")
    t.add_argument("--scope", choices=["new conditions", "training conditions"])
    t.add_argument("--seed-pattern", default=r"^(.*)_seed\d+$")
    t.add_argument("--bar", type=float, default=0.9)
    rk = sub.choices["ranking"]
    rk.add_argument("--truth-csv", required=True)
    rk.add_argument("--targets-yaml", required=True)
    rk.add_argument("--uncertainty", choices=["relative", "absolute"], default="relative",
                    help="whether targets.yaml's `uncertainty` is a fraction of the observation")
    rk.add_argument("--k", type=int, default=10)
    rk.add_argument("--bar", type=float, default=0.5)
    rk.add_argument("--draws", type=int, default=400)
    rk.add_argument("--seed", type=int, default=20261022)
    a = ap.parse_args(argv)
    return trajectory(a) if a.cmd == "trajectory" else ranking(a)


if __name__ == "__main__":
    raise SystemExit(main())
