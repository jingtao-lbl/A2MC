#!/usr/bin/env python3
"""Compare an ecosys run with its case's validation data, month by month, through the shared validation driver.
visibility: public

ecosys writes daily text files, one per grid cell and plant slot per scene year, and its backend reads a
variable as `(year, day of year, cell, slot)`. A series' `model:` block in `validation/validation_series.yaml`
names what it reads in the backend's target terms:

    model:
      variable: NAME          # one column, as the registry names it
      tape: plant_daily_carbon  # the registry tape; required
      cell: [column, row]     # required when the deck has more than one cell
      pft: N | pfts: [N, ...] # a plant slot, or several summed; neither sums every slot of a plant tape
      scale: X                # multiplies each daily value (a unit conversion); default 1
      offset: X               # then added to it; default 0
      accumulates: within_year  # the column is a running total since 1 January (registry semantics
                                # `cumulative_year_resetting`): each day becomes its increment

Each day of every scene year is placed in its calendar month by the model's own leap rule (a year divisible
by 4 is a leap year, with no century rule) and each month's value is the mean of its days; a day with no
row (a plant type absent) is not counted, so the driver compares only months the run covers. The
mean-of-records, the within-year increments and the driver itself are the shared ones
(`tools/model_validate_against_observations.py`, `tools/validate_against_observations.py`); ecosys supplies
its own reader because its backend's arrays carry a cell and a plant-slot axis the shared reader does not.

Usage (the rest of the options are the shared driver's):
    python tools/ecosys_validate_against_observations.py --case use_cases/Ecosys_<Case> \\
        --run baseline=<case directory> [--run final=<case directory>] \\
        --out <phase_results/{stem}>/validation --mode diagnostic|validation [--round R] ...

Author: Jing Tao with Claude on Perlmutter
"""
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.model_validate_against_observations import backend_for, monthly_means, within_year_increments  # noqa: E402

MODEL = "ecosys"
_CUM = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365]


def day_month(year: int, doy: int) -> int:
    """The calendar month of a day of year, by ecosys's leap rule (divisible by 4, no century rule)."""
    leap = 1 if year % 4 == 0 else 0
    for m in range(1, 13):
        if doy <= _CUM[m] + (leap if m >= 2 else 0):
            return m
    raise ValueError("day %d is past the end of %d" % (doy, year))


def daily_records(backend, run_dir, block):
    """(values, [(year, month)]) for every day of every scene year the tape was written."""
    if not block.get("tape"):
        raise KeyError("the series' `model:` block names no `tape` (a registry tape such as plant_daily_carbon)")
    var = block["variable"]
    if isinstance(var, (list, tuple)):
        raise ValueError("an ecosys series reads one column; `variable` names %d" % len(var))
    got = backend.extract_history_variables(Path(run_dir), [var], tape=block["tape"])
    years = [int(y) for y in got["time"]]
    values, months = [], []
    for y in years:
        target = {k: block[k] for k in ("cell", "pft", "pfts") if k in block}
        target.update(variable=var, year=y)
        series = np.asarray(backend.select_group_series(got[var], target), dtype=float)
        for doy in range(1, (366 if y % 4 == 0 else 365) + 1):
            values.append(series[doy])
            months.append((y, day_month(y, doy)))
    return np.asarray(values, dtype=float), months


def make_simulate_run():
    """The driver's `simulate_run`: run directory, series key, series, points -> values or None."""
    backend = backend_for(MODEL)

    def simulate_run(run_dir, key, series, points):
        block = series.get("model") or {}
        if not block.get("variable"):
            print("NOT READ  %s: the series declares no `model: {variable: ...}`" % key, file=sys.stderr)
            return None
        if block.get("accumulates") not in (None, "within_year"):
            print("NOT READ  %s: `accumulates` must be `within_year`" % key, file=sys.stderr)
            return None
        if block.get("accumulates") and block.get("offset"):
            print("NOT READ  %s: a block may not give both `offset` and `accumulates`" % key, file=sys.stderr)
            return None
        try:
            values, months = daily_records(backend, run_dir, block)
        except (KeyError, FileNotFoundError, ValueError, IndexError) as e:
            print("NOT READ  %s from %s: %s" % (key, run_dir, e), file=sys.stderr)
            return None
        if block.get("accumulates") == "within_year":
            values = within_year_increments(values, months)
        values = values * float(block.get("scale", 1.0)) + float(block.get("offset", 0.0))
        by = monthly_means(values, months)
        return np.array([by.get((y, m), np.nan) for y, m, _v, _u in points], dtype=float)

    return simulate_run


def main(argv=None):
    from tools.validate_against_observations import main as driver
    return driver(sys.argv[1:] if argv is None else argv, simulate_run=make_simulate_run(), run_label="case directory",
                  reader="the ecosys backend's output reading (`tools/ecosys_validate_against_observations.py`)")


if __name__ == "__main__":
    sys.exit(main())
