#!/usr/bin/env python
"""Write a sequence emulator's `acceptance.json` from its saved predictions, through the shared writer.

visibility: public

`models.surrogate.validate.trajectory_acceptance` builds the report: within-case R2 per target
(`summarise_per_case_r2`, so `require_r2_normalisation` passes by construction), verdicts that fail
closed, and the three things a verdict means nothing without (`docs/49_Surrogate_Build_Loop_Plan.md`,
Section 6.2; `build-surrogate` Step 12):

  --scope       what the emulator claims: "training conditions" (new parameters under the forcing it
                trained on) or "new conditions" (years, forcing records or sites it never saw)
  --protocol    what the verdict was measured on: "held-out cases" or "withheld conditions"
  --final-test  this IS the build's one read of its final test. The partition comes from the build's
                ledger (`--ledger`, its `partitions.final_test`) or from --final-test-cases and
                --final-test-years; the frozen weights' hashes are taken from the artifact itself.

Without --final-test the report is a VALIDATION read: it informs the build and cannot be promoted.

Refusals: a validation report whose predictions touch the final test; a final-test report whose
scored cells are not all inside the final test; a second final-test read on the same weights; and,
through the writer, an undeclared scope or protocol and an offline_search use mode.

Usage:
    python scripts/write_trajectory_acceptance.py --artifact <dir> --pred <heldout.npz> [--truth <truth.npz>] \
        --scope "new conditions" --protocol "withheld conditions" --protocol-detail "2022-2023 withheld" \
        [--scored-years 2022 2023] [--derived Reco=RA+RH] [--targets ...] [--diagnostic] \
        [--final-test --ledger <ledger.json>]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from models.surrogate import diagnose as dg                                 # noqa: E402
from models.surrogate.validate import SCOPE_PROTOCOL, trajectory_acceptance  # noqa: E402


def _derive(arr: np.ndarray, names: list[str], derived: list[str]) -> tuple[np.ndarray, list[str]]:
    for d in derived or []:
        new, rhs = d.split("=", 1)
        parts = [p.strip() for p in rhs.split("+")]
        if new not in names and all(p in names for p in parts):
            arr = np.concatenate([arr, sum(arr[:, names.index(p)] for p in parts)[:, None]], axis=1)
            names = names + [new]
    return arr, names


def _final_test(a: argparse.Namespace) -> dict | None:
    if a.ledger:
        # None when the build has no final test yet: a validation report is then unconstrained, and
        # --final-test is refused below for want of a partition.
        return (json.loads(Path(a.ledger).read_text()).get("partitions") or {}).get("final_test") or None
    if a.final_test_cases or a.final_test_years:
        return {"cases": a.final_test_cases or "all",
                "periods": ([[f"{a.final_test_years[0]}-01-01", f"{a.final_test_years[1]}-12-31"]]
                            if a.final_test_years else "all")}
    return None


def _inside(cases, dates, scored, ft) -> bool:
    """Every scored cell lies inside the final test."""
    fc, fp = ft.get("cases", "all"), ft.get("periods", "all")
    cases_ok = fc == "all" or set(map(str, cases)) <= set(map(str, fc))
    if fp == "all":
        return cases_ok
    if dates is None:
        return False
    in_p = dg._in_periods(dates, fp)
    return cases_ok and bool(np.all(in_p[scored]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--artifact", required=True, help="the saved emulator's folder; acceptance.json goes here")
    ap.add_argument("--pred", required=True, help=".npz with pred and targets (and cases, dates, held, actual)")
    ap.add_argument("--truth", help=".npz with traj, targets, cases, dates, when the predictions carry no `actual`")
    ap.add_argument("--scope", required=True, choices=sorted(SCOPE_PROTOCOL))
    ap.add_argument("--protocol", required=True, choices=sorted(set(SCOPE_PROTOCOL.values())))
    ap.add_argument("--protocol-detail", default="", help="which cases or conditions were held out")
    ap.add_argument("--use-mode", default="online_inference")
    ap.add_argument("--scored-years", nargs=2, type=int, help="default: the npz's `held` mask, else every step")
    ap.add_argument("--derived", nargs="+", default=[])
    ap.add_argument("--targets", nargs="+")
    ap.add_argument("--diagnostic", action="store_true",
                    help="the attempt supplied the emulator something only the process model has")
    ap.add_argument("--final-test", action="store_true", help="this is the build's one read of its final test")
    ap.add_argument("--ledger")
    ap.add_argument("--final-test-cases", nargs="+")
    ap.add_argument("--final-test-years", nargs=2, type=int)
    ap.add_argument("--note", action="append", default=[])
    a = ap.parse_args(argv)

    art = Path(a.artifact)
    z = np.load(a.pred, allow_pickle=True)
    names = [str(t) for t in z["targets"]]
    P, pn = _derive(z["pred"].astype("f8"), names, a.derived)
    if "actual" in z.files:
        T, tn = _derive(z["actual"].astype("f8"), names, a.derived)
        cases = z["cases"] if "cases" in z.files else np.arange(len(P))
        dates = dg.as_dates(z["dates"]) if "dates" in z.files else None
    else:
        if not a.truth:
            raise SystemExit(f"REFUSING: {a.pred} carries no `actual`; pass --truth")
        t = np.load(a.truth, allow_pickle=True)
        T, tn = _derive(t["traj"].astype("f8"), [str(x) for x in t["targets"]], a.derived)
        cases = t["cases"] if "cases" in t.files else np.arange(len(T))
        if "cases" in z.files and not np.array_equal(z["cases"], cases):
            raise SystemExit("REFUSING: the predictions' cases are not the truth's, in the same order")
        dates = dg.as_dates(t["dates"]) if "dates" in t.files else None
    n = P.shape[2]
    if a.scored_years:
        if dates is None:
            raise SystemExit("REFUSING: --scored-years needs dates")
        y = dg.years_of(dates)
        scored = (y >= a.scored_years[0]) & (y <= a.scored_years[1])
    elif "held" in z.files:
        scored = np.asarray(z["held"], bool)
    else:
        scored = np.ones(n, bool)

    ft_part = _final_test(a)
    final_block = None
    if a.final_test:
        if ft_part is None:
            raise SystemExit("REFUSING: --final-test needs the final test's partition (--ledger, or "
                             "--final-test-cases / --final-test-years)")
        if not _inside(list(cases), dates, scored, ft_part):
            raise SystemExit("REFUSING: --final-test, but the scored cells are not all inside the declared "
                             "final test; this would be a final-test verdict read partly on other data")
        from tools.promote_surrogate import artifact_digests
        weights = artifact_digests(art)
        prev = art / "acceptance.json"
        if prev.is_file():
            old = (json.loads(prev.read_text()).get("overall") or {}).get("final_test") or {}
            if old and old.get("weights_sha") == weights:
                raise SystemExit("REFUSING: this artifact's final test was already read on these weights "
                                 f"({old.get('read_at')}). It is read once; a failed final test becomes "
                                 "validation and another verdict needs a new final test.")
        final_block = {"partition": ft_part, "weights_sha": weights,
                       "read_at": datetime.now().isoformat(timespec="seconds")}
    else:
        dg.assert_not_final_test(list(cases), dates, scored, ft_part)

    targets = [t for t in (a.targets or pn) if t in pn and t in tn]
    truth = {t: T[:, tn.index(t)][:, scored] for t in targets}
    pred = {t: P[:, pn.index(t)][:, scored] for t in targets}
    rep = trajectory_acceptance(truth, pred, scope=a.scope, protocol=a.protocol,
                                protocol_detail=a.protocol_detail, use_mode=a.use_mode,
                                final_test=final_block, diagnostic=a.diagnostic,
                                notes=[f"predictions: {a.pred}", f"{int(scored.sum())} scored steps, "
                                       f"{len(cases)} cases"] + a.note)
    out = art / "acceptance.json"
    out.write_text(json.dumps(asdict(rep), indent=2, default=float) + "\n")
    print(rep.summary())
    print(f"wrote {out} (read on {rep.overall['read_on']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
