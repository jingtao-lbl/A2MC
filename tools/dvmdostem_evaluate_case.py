#!/usr/bin/env python
"""Score one finished DVM-DOS-TEM case against a case's targets.yaml, through the DVM-DOS-TEM backend's own reductions.

visibility: public

The DVM-DOS-TEM member of the per-model case evaluators (`tools/ecosim_evaluate_case.py`,
`tools/pflotran_evaluate_case.py`, `tools/ats_evaluate_case.py`). It returns the same
`(total_cost, per_target_errors, simulated)` every model's evaluator returns, through the shared
scorer (`tools.model_evaluate_case.evaluate_model_case`) and cost layer. How a target is read from
the model's output and reduced is the backend's (`models/dvmdostem/backend.py`), not this file's.

A target's spec is passed to the backend AS WRITTEN: every field of the targets file travels with
it, so a field the backend's reduction needs is never dropped on the way.

What makes it FAIL: a target whose variable the case did not write, or a run that does not cover
the target's window. Each is refused by the backend with the target named.

Usage (CLI):
    python tools/dvmdostem_evaluate_case.py <case_dir> --targets use_cases/DVM-DOS-TEM_<Case>/validation/targets.yaml

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.model_evaluate_case import evaluate_model_case  # noqa: E402


def _backend():
    import importlib
    from models import registry
    importlib.import_module("models.dvmdostem")
    return registry.get_model("dvmdostem")


def targets_from_yaml(yaml_file) -> List[Dict[str, Any]]:
    """A case's targets file as target specs, every field as written. A target with no
    `variable` is recorded in the file and not scorable, and is left out."""
    import yaml
    doc = yaml.safe_load(Path(yaml_file).read_text()) or {}
    return [dict(spec, name=name) for name, spec in (doc.get("targets") or {}).items()
            if isinstance(spec, dict) and spec.get("variable")]


def evaluate_dvmdostem_case(case_path: Path, targets: List[Dict[str, Any]], backend: Optional[Any] = None,
                  method: str = "relative_error", aggregation: str = "rmsre",
                  ) -> Tuple[float, Dict[str, float], Dict[str, float]]:
    """`(total_cost, per_target_errors, simulated_values)`, the contract of `evaluate_model_case`."""
    return evaluate_model_case(Path(case_path), targets, backend=backend or _backend(),
                               method=method, aggregation=aggregation)


def _cli(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("case_path", help="a finished case directory")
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
        total, errors, sim = evaluate_dvmdostem_case(case, targets, method=method, aggregation=aggregation)
    except (KeyError, ValueError, FileNotFoundError) as e:
        print(f"ERROR: the case could not be scored: {e}", file=sys.stderr)
        return 1

    print(f"case: {case}")
    print(f"targets: {len(targets)} from {args.targets}   cost: {method} / {aggregation}\n")
    print(f"{'target':24s} {'observed':>12s} {'simulated':>12s} {'sim/obs':>9s} {'error':>9s}  units")
    for t in targets:
        n, obs = t["name"], float(t["observed"])
        ratio = (sim[n] / obs) if obs else float("nan")
        print(f"{n:24s} {obs:12.5g} {sim[n]:12.5g} {ratio:9.3f} {errors[n]:9.4f}  {t.get('units', '')}")
    print(f"\ntotal_cost ({aggregation}) = {total:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
