#!/usr/bin/env python
"""Score one finished ATS case against a case's targets.yaml, through the ATS backend's own reductions.

visibility: public

The ATS member of the per-model case evaluators (`tools/ecosim_evaluate_case.py`,
`tools/pflotran_evaluate_case.py`). It returns the same `(total_cost, per_target_errors,
simulated)` every model's evaluator returns, through the shared scorer
(`tools.model_evaluate_case.evaluate_model_case`) and cost layer.

WHAT IS ATS'S OWN, and lives on `models/ats/backend.py`, not here:

  * A target is an OBSERVATION the deck declares, read from the observation files ATS writes
    into the case directory. There is no history tape.
  * A discharge target is a whole daily SERIES scored by a skill metric (`reduce:
    discharge_series`): the reduction aligns the simulated series to the measured one by the
    calendar the target declares (`model_start_date`, `time_integrated`, `window`) and converts
    units with `area_m2` and the molar mass. So a target's spec is passed to the backend AS
    WRITTEN: every field of the targets file travels with it, where a converter that copied a
    fixed list of fields would drop the ones ATS needs.
  * The scored value of such a target is `1 + cost`, against the sentinel `observed: 1.0`, so the
    shared relative-error layer recovers the cost. The table printed here therefore also gives
    each series target's own metrics (NSE, KGE, the rescaled KGE) and the days they cover, which
    is what a person reads.

What makes it FAIL: a target whose observation the case did not write, a run that does not cover
the measured days of the window, or a target missing a calendar field. Each is refused by the
backend with the target named, never scored on a guess.

Usage (library):
    from tools.ats_evaluate_case import evaluate_ats_case, targets_from_yaml
    targets = targets_from_yaml("use_cases/ATS_<Case>/validation/targets.yaml")
    total, errors, simulated = evaluate_ats_case(case_dir, targets)

Usage (CLI):
    python tools/ats_evaluate_case.py <case_dir> --targets use_cases/ATS_<Case>/validation/targets.yaml

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.model_evaluate_case import evaluate_model_case, reduce_target  # noqa: E402


def _backend():
    from models.ats.backend import ATSBackend
    return ATSBackend()


def targets_from_yaml(yaml_file) -> List[Dict[str, Any]]:
    """A case's targets file as the target specs the evaluator takes, every field as written.

    A target with no `variable` is recorded in the file and not scorable from the case's
    observation files, and is left out.
    """
    import yaml
    doc = yaml.safe_load(Path(yaml_file).read_text()) or {}
    return [dict(spec, name=name) for name, spec in (doc.get("targets") or {}).items()
            if isinstance(spec, dict) and spec.get("variable")]


def _variables(target) -> List[str]:
    v = target["variable"]
    return list(v) if isinstance(v, (list, tuple)) else [v]


def reduce_ats_target(extracted: Dict[str, Any], target: Dict[str, Any]) -> float:
    """One target reduced to its scored value, by the ATS backend."""
    return reduce_target(_backend(), extracted, target)


def evaluate_ats_case(case_path: Path, targets: List[Dict[str, Any]], backend: Optional[Any] = None,
                      method: str = "relative_error", aggregation: str = "rmsre",
                      ) -> Tuple[float, Dict[str, float], Dict[str, float]]:
    """Evaluate a finished ATS case's observation files against targets.

    Returns `(total_cost, per_target_errors, simulated_values)`, the contract of
    `evaluate_model_case`.
    """
    return evaluate_model_case(Path(case_path), targets, backend=backend or _backend(),
                               method=method, aggregation=aggregation)


def series_metrics(case_path: Path, targets: List[Dict[str, Any]], backend: Optional[Any] = None
                   ) -> Dict[str, Dict[str, Any]]:
    """{target name: its metrics} for every `discharge_series` target: NSE, KGE, the rescaled KGE,
    the number of days and the first and last day, as `discharge_series_metrics` returns them."""
    be = backend or _backend()
    out = {}
    for t in targets:
        if t.get("reduce") != "discharge_series":
            continue
        extracted = be.extract_history_variables(Path(case_path), _variables(t))
        out[t["name"]] = be.discharge_series_metrics(extracted, t)
    return out


def _cli(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("case_path", help="a finished case directory, holding ATS's observation files")
    ap.add_argument("--targets", required=True, help="the case's targets.yaml")
    ap.add_argument("--method", default=None, help="per-target error (default: the file's cost_config)")
    ap.add_argument("--aggregation", default=None, help="aggregation (default: the file's cost_config)")
    args = ap.parse_args(argv)

    from tools.targets_loader import parse_cost_config
    cc = parse_cost_config(args.targets)
    method = args.method or cc["error_method"]
    aggregation = args.aggregation or cc["aggregation_method"]
    targets = targets_from_yaml(args.targets)
    if not targets:
        print(f"ERROR: no scorable target (one with a `variable`) in {args.targets}", file=sys.stderr)
        return 1
    case = Path(args.case_path)
    if not case.is_dir():
        print(f"ERROR: not a case directory: {case}", file=sys.stderr)
        return 1
    try:
        total, errors, sim = evaluate_ats_case(case, targets, method=method, aggregation=aggregation)
        metrics = series_metrics(case, targets)
    except (KeyError, ValueError, FileNotFoundError) as e:
        print(f"ERROR: the case could not be scored: {e}", file=sys.stderr)
        return 1

    print(f"case: {case}")
    print(f"targets: {len(targets)} from {args.targets}   cost: {method} / {aggregation}\n")
    print(f"{'target':24s} {'observed':>10s} {'scored':>10s} {'error':>9s}  units")
    for t in targets:
        n = t["name"]
        print(f"{n:24s} {float(t['observed']):10.5g} {sim[n]:10.5g} {errors[n]:9.4f}  {t.get('units', '')}")
    for name, m in metrics.items():
        print(f"\n{name}: the series over {m['n']} measured day(s), {m['first']} to {m['last']}")
        print(f"  NSE {m['nse']:.4f}   KGE {m['kge']:.4f}   rescaled KGE {m['kge_rescaled']:.4f}"
              f"   scored on {m['metric']}: cost {m['cost']:.4f}")
    print(f"\ntotal_cost ({aggregation}) = {total:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
