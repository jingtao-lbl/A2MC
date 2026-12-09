#!/usr/bin/env python
"""Extract per-case daily series from an ATS ensemble's observation files, for every series target of a targets file.

visibility: public

The ATS member of the per-model trajectory extractors (`scripts/extract_ecosim_trajectories.py`,
`scripts/extract_pflotran_trajectories.py`). A surrogate that predicts a trajectory, or a
diagnosis of when in the record an ensemble goes wrong, needs the series each scored value was
reduced FROM, case by case. The scalar path (`scripts/extract_flat_ensemble_targets.py`) keeps
only the score.

WHAT IT WRITES. One `.npz` holding

    traj       (n_cases, n_targets, n_days) float32   the simulated series on the measured days
    observed   (n_targets, n_days)          float32   the measured series on the same days
    cases      (n_cases,)   int             case numbers, ascending
    targets    (n_targets,) str             the target names, in the file's order
    dates      (n_days,)    str             ISO dates, the measured days of the window
    units      (n_targets,) str             each target's measured unit per day (`obs_unit`)

THE SERIES IS THE SCORER'S. Each row comes from `models/ats/backend.py::discharge_series`, the
function the scored value is computed from: the same calendar (the target's `model_start_date`,
`time_integrated` and `window`), the same unit conversion, the same measured days. No alignment
is implemented here. `--check N` then proves it on the first N kept cases: the skill metric
computed from the row written must equal `discharge_series_metrics` for that case, or nothing is
written.

ONE CALENDAR PER FILE. The targets extracted together must share their measured days, which they
do when they share a window and a measured record. A target whose days differ is refused with its
name; extract it alone with `--targets`.

A CASE THAT CANNOT BE SCORED IS DROPPED AND COUNTED, never padded: a case with no observation
file, or whose run stops before the last measured day of the window, is refused by the backend,
and a short series is a different thing from a short record.

Usage (source the case's site config first, from the repository root):
    python scripts/extract_ats_trajectories.py --run-root "$A2MC_OUTPUT_DIR" --first 1 --last N \\
        --out <phase_results/{stem}/trajectories.npz> [--targets-file FILE] [--targets NAME ...]
        [--case-pattern P] [--check 3] [--workers 8]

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

from tools.ats_evaluate_case import targets_from_yaml  # noqa: E402

SERIES_REDUCE = "discharge_series"


def _variables(t):
    v = t["variable"]
    return list(v) if isinstance(v, (list, tuple)) else [v]


def read_case(job):
    """(case number, {target: (days, simulated, observed)}) or (case number, the reason it was dropped)."""
    case, case_dir, targets = job
    from models.ats.backend import ATSBackend
    be = ATSBackend()
    if not Path(case_dir).is_dir():
        return case, "no case directory"
    out = {}
    for t in targets:
        try:
            ex = be.extract_history_variables(Path(case_dir), _variables(t))
            al = be.discharge_series(ex, t)
        except Exception as e:                      # refused by the backend: say why, keep going
            return case, f"{t['name']}: {e}"
        out[t["name"]] = ([str(d) for d in al["days"]], np.asarray(al["simulated"], dtype=np.float64),
                          np.asarray(al["observed"], dtype=np.float64))
    return case, out


def check_against_scorer(case_dir: Path, targets, rows) -> list:
    """Problems found comparing the rows written for one case with the scorer's own metrics."""
    from models.ats.backend import ATSBackend
    from tools.cost_functions import CostFunction
    be = ATSBackend()
    problems = []
    for t in targets:
        _days, sim, obs = rows[t["name"]]
        ex = be.extract_history_variables(case_dir, _variables(t))
        want = be.discharge_series_metrics(ex, t)
        for metric in ("nse", "kge"):
            got = CostFunction(metric).compute(sim.astype(np.float32).astype(np.float64), obs).value
            if not np.isclose(got, want[metric], rtol=1e-4, atol=1e-6):
                problems.append(f"{case_dir.name} {t['name']}: {metric} from the written row is "
                                f"{got:.6f}, the scorer's is {want[metric]:.6f}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    env = os.environ.get
    ap.add_argument("--run-root", default=env("A2MC_OUTPUT_DIR"), type=Path)
    ap.add_argument("--case-pattern", default=env("A2MC_CASE_NAME_PATTERN"),
                    help="the case-name pattern with {N} (default $A2MC_CASE_NAME_PATTERN)")
    ap.add_argument("--first", type=int, required=True)
    ap.add_argument("--last", type=int, required=True)
    ap.add_argument("--targets-file", default=env("A2MC_VALIDATION_TARGETS"),
                    help="the case's targets.yaml (default $A2MC_VALIDATION_TARGETS)")
    ap.add_argument("--targets", nargs="+", default=None,
                    help="target names (default: every series target of the file)")
    ap.add_argument("--check", type=int, default=3,
                    help="compare the first N kept cases with the scorer before writing (0 = none)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    for label, val in (("--run-root", a.run_root), ("--case-pattern", a.case_pattern),
                       ("--targets-file", a.targets_file)):
        if not val:
            print(f"ERROR: {label} not set (source the site config first)", file=sys.stderr)
            return 2

    every = targets_from_yaml(a.targets_file)
    series = [t for t in every if t.get("reduce") == SERIES_REDUCE]
    if a.targets:
        unknown = sorted(set(a.targets) - {t["name"] for t in series})
        if unknown:
            print(f"ERROR: not a series target of {a.targets_file}: {unknown}", file=sys.stderr)
            return 2
        series = [t for t in series if t["name"] in a.targets]
    if not series:
        print(f"ERROR: no target with `reduce: {SERIES_REDUCE}` in {a.targets_file}", file=sys.stderr)
        return 2

    jobs = [(n, a.run_root / a.case_pattern.replace("{N}", str(n)), series)
            for n in range(a.first, a.last + 1)]
    print(f"reading {len(jobs)} cases, {len(series)} series target(s): {[t['name'] for t in series]}")
    kept, dropped = {}, {}
    if a.workers > 1:
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            results = list(ex.map(read_case, jobs, chunksize=4))
    else:
        results = [read_case(j) for j in jobs]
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
    dates = kept[cases[0]][series[0]["name"]][0]
    for case in cases:
        for t in series:
            if kept[case][t["name"]][0] != dates:
                print(f"ERROR: target {t['name']!r} (case {case}) is on other measured days than "
                      f"{series[0]['name']!r}; extract it alone with --targets", file=sys.stderr)
                return 1

    for case in cases[:max(0, a.check)]:
        problems = check_against_scorer(a.run_root / a.case_pattern.replace("{N}", str(case)),
                                        series, kept[case])
        if problems:
            print("ERROR: the series do not reproduce the scorer; nothing written:", file=sys.stderr)
            for p in problems:
                print(f"  {p}", file=sys.stderr)
            return 1

    traj = np.stack([np.stack([kept[c][t["name"]][1] for t in series]) for c in cases]).astype(np.float32)
    observed = np.stack([kept[cases[0]][t["name"]][2] for t in series]).astype(np.float32)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, traj=traj, observed=observed, cases=np.array(cases, dtype=np.int32),
                        targets=np.array([t["name"] for t in series]), dates=np.array(dates),
                        units=np.array([f"{t.get('obs_unit', '')}/day" for t in series]))
    print(f"\nwrote {a.out}")
    print(f"  traj {traj.shape}  (cases, targets, days)   kept {len(cases)}  dropped {len(dropped)}")
    print(f"  days {dates[0]} to {dates[-1]}, {len(dates)} measured day(s)")
    print(f"  checked against the scorer: {min(len(cases), max(0, a.check))} case(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
