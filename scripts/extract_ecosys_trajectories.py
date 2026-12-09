#!/usr/bin/env python
"""Extract per-case daily series from an ecosys ensemble's output files, for every target of a targets file.

visibility: public

The ecosys member of the per-model trajectory extractors (`scripts/extract_ecosim_trajectories.py`,
`scripts/extract_pflotran_trajectories.py`, `scripts/extract_ats_trajectories.py`,
`scripts/extract_dvmdostem_trajectories.py`). A surrogate that predicts a trajectory, or a look at
how a case's season unfolds, needs the series each scored value was reduced FROM, case by case. The
scalar path (`scripts/extract_flat_ensemble_targets.py`) keeps only the score.

WHAT IT WRITES. One `.npz` holding

    traj     (n_cases, n_targets, 367) float32   each target's year, by day of year (position 0
                                                 unused; NaN on a day the file has no row, as a
                                                 plant file on days its plant type is absent)
    cases    (n_cases,)   int      case numbers, ascending
    targets  (n_targets,) str      the target names, in the file's order
    tapes    (n_targets,) str      each target's registry tape (`plant_daily_carbon`)
    cells    (n_targets,) str      each target's cell, `column,row` ('' on a one-cell deck)
    years    (n_targets,) int      each target's year
    units    (n_targets,) str      each target's `units`

THE SERIES IS THE SCORER'S. A row is `backend.select_group_series` applied to
`backend.extract_history_variables`: the target's own variable, tape, cell, plant slot or slots and
year, and no other reading of the files. `--check N` proves it on the first N kept cases: the
target's scored value recomputed from the row written must equal `reduce_target` on the case, or
nothing is written.

A CASE THAT IS NOT COMPLETE IS DROPPED AND COUNTED, never padded: the backend's verdict
(`backend.check_case_status`, which counts the last scene's daily rows) must be COMPLETED.

Usage (source the case's site config first, from the repository root):
    python scripts/extract_ecosys_trajectories.py --first 1 --last N --out <phase_results/{stem}/trajectories.npz>
        [--run-root DIR] [--case-pattern P] [--targets-file FILE] [--targets NAME ...] [--check 3] [--workers 8]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools.ecosys_evaluate_case import targets_from_yaml  # noqa: E402

DAYS = 367


def _backend():
    import importlib
    importlib.import_module("models.ecosys")
    from models import registry
    return registry.get_model("ecosys")


def read_case(job):
    """(case number, {target: series}) or (case number, the reason it was dropped)."""
    case, case_dir, targets = job
    be = _backend()
    if not Path(case_dir).is_dir():
        return case, "no case directory"
    status = be.check_case_status(Path(case_dir))
    if status != "COMPLETED":
        return case, f"status {status}"
    out = {}
    for t in targets:
        try:
            ex = be.extract_history_variables(Path(case_dir), [t["variable"]], tape=t.get("tape", "h0"))
            out[t["name"]] = np.asarray(be.select_group_series(ex[t["variable"]], t), dtype=np.float64)
        except Exception as e:                       # refused by the backend: say why, keep going
            return case, f"{t['name']}: {e}"
    return case, out


def reduce_row(row: np.ndarray, target: dict) -> float:
    """A target's scored value from its series: the shared scorer's time reduction, restated so
    that a row can be checked against it."""
    if "window" in target:
        lo, hi = target["window"]
        seg = row[lo:(None if hi == -1 else hi + 1)]
        return float({"last": seg[-1], "mean": np.mean(seg), "max": np.max(seg)}[target.get("reduce", "mean")])
    return float(row[int(target.get("time", -1))])


def check_against_scorer(case_dir: Path, targets, rows) -> list:
    from tools.model_evaluate_case import reduce_target
    be = _backend()
    problems = []
    for t in targets:
        ex = be.extract_history_variables(case_dir, [t["variable"]], tape=t.get("tape", "h0"))
        want = reduce_target(be, ex, t)
        got = reduce_row(rows[t["name"]].astype(np.float32).astype(np.float64), t)
        if not (np.isclose(got, want, rtol=1e-5, atol=1e-9) or (np.isnan(got) and np.isnan(want))):
            problems.append(f"{case_dir.name} {t['name']}: the written row gives {got:.8g}, the scorer {want:.8g}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    env = os.environ.get
    ap.add_argument("--run-root", default=env("A2MC_OUTPUT_DIR"), type=Path)
    ap.add_argument("--case-pattern", default=env("A2MC_CASE_NAME_PATTERN"))
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--last", type=int, required=True)
    ap.add_argument("--targets-file", default=env("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--targets", nargs="+", default=None, help="target names (default: every target of the file)")
    ap.add_argument("--check", type=int, default=3, help="compare the first N kept cases with the scorer (0 = none)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    for label, val in (("--run-root", a.run_root), ("--case-pattern", a.case_pattern), ("--targets-file", a.targets_file)):
        if not val:
            print(f"ERROR: {label} not set (source the site config first)", file=sys.stderr)
            return 2

    targets = targets_from_yaml(a.targets_file)
    if a.targets:
        unknown = sorted(set(a.targets) - {t["name"] for t in targets})
        if unknown:
            print(f"ERROR: not a target of {a.targets_file}: {unknown}", file=sys.stderr)
            return 2
        targets = [t for t in targets if t["name"] in a.targets]
    if not targets:
        print(f"ERROR: no scorable target (one with a `variable`) in {a.targets_file}", file=sys.stderr)
        return 2
    multi = [t["name"] for t in targets if isinstance(t["variable"], (list, tuple))]
    if multi:
        print(f"ERROR: an ecosys target reads one column; these name several: {multi}", file=sys.stderr)
        return 2

    jobs = [(n, a.run_root / a.case_pattern.replace("{N}", str(n)), targets) for n in range(a.first, a.last + 1)]
    print(f"reading {len(jobs)} cases, {len(targets)} target(s): {[t['name'] for t in targets]}")
    if a.workers > 1 and len(jobs) > 1:
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            results = list(ex.map(read_case, jobs, chunksize=4))
    else:
        results = [read_case(j) for j in jobs]
    kept, dropped = {}, {}
    for case, got in results:
        (dropped if isinstance(got, str) else kept)[case] = got
    for case, why in sorted(dropped.items())[:8]:
        print(f"  dropped case {case}: {why[:160]}")
    if len(dropped) > 8:
        print(f"  ... and {len(dropped) - 8} more dropped")
    if not kept:
        print("ERROR: no case could be read", file=sys.stderr)
        return 1
    cases = sorted(kept)
    bad_len = [t["name"] for t in targets if len(kept[cases[0]][t["name"]]) != DAYS]
    if bad_len:
        print(f"ERROR: series of {bad_len} are not {DAYS} days long; the backend's day axis changed", file=sys.stderr)
        return 1

    for case in cases[:max(0, a.check)]:
        problems = check_against_scorer(a.run_root / a.case_pattern.replace("{N}", str(case)), targets, kept[case])
        if problems:
            print("ERROR: the series do not reproduce the scorer; nothing written:", file=sys.stderr)
            for p in problems:
                print(f"  {p}", file=sys.stderr)
            return 1

    traj = np.stack([np.stack([kept[c][t["name"]] for t in targets]) for c in cases]).astype(np.float32)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, traj=traj, cases=np.array(cases, dtype=np.int32),
                        targets=np.array([t["name"] for t in targets]),
                        tapes=np.array([str(t.get("tape", "")) for t in targets]),
                        cells=np.array([",".join(str(x) for x in t["cell"]) if t.get("cell") else "" for t in targets]),
                        years=np.array([int(t.get("year") or 0) for t in targets], dtype=np.int32),
                        units=np.array([str(t.get("units", "")) for t in targets]))
    print(f"\nwrote {a.out}")
    print(f"  traj {traj.shape}  (cases, targets, days of year)   kept {len(cases)}  dropped {len(dropped)}")
    print(f"  checked against the scorer: {min(len(cases), max(0, a.check))} case(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
