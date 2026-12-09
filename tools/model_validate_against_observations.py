#!/usr/bin/env python3
"""Read an adapter model's run month by month for the validation comparison, and run the shared driver with that reader.
visibility: public

The shared part of the per-model validation scripts, `tools/<model>_validate_against_observations.py`
(listed in `tools/model_script_set.py`, capability `validation_comparison`). A model's script supplies one
function, `record_months(run_dir, extracted, n) -> [(year, month)] * n`, which places each of its backend's
records in a calendar month; this module does the rest and hands it to `tools/validate_against_observations.py`'s
`main(argv, simulate_run=...)`, so the spec checks, the diagnostic and validation modes, the metrics, the figures
and the outputs are the FATES tool's own.

A series of an adapter case declares what it reads in its `model:` block of `validation/validation_series.yaml`:

    model:
      variable: NAME | [NAME, ...]   # history variable(s), read with the backend's extract_history_variables
      index: N | [N, ...]            # 0-based position on the variable's second axis (a plant type, a soil
                                     # layer); omitted, the variable must be one value per record
      at_depth: {depth_m: Z, top: NAME, thickness: NAME}
                                     # instead of `index`, for ONE layered variable whose layer stack moves
                                     # (DVM-DOS-TEM's moss and organic layers change with the parameters):
                                     # each record reads the layer whose top (variable `top`, m) and thickness
                                     # (`thickness`, m) bracket depth Z, from the same run and tape; a record
                                     # with no such layer is NaN. A fixed index reads the depth only in the
                                     # run whose geometry it was taken from. The layers read in the compared
                                     # months are printed for each run
      combine: sum | mean            # across the listed variables and positions; default sum
      scale: X                       # multiplies the combined value (a unit conversion); default 1
      offset: X                      # then added to it (degC to K is 273.15); default 0
      accumulates: within_year       # the variable is a cumulative that resets each 1 January (EcoSIM's
                                     # ECO_GPP_col): each record becomes its increment over the previous
                                     # record of the same year, so a daily tape gives a daily rate
      per_day: noleap | gregorian    # each record is a total over its month (DVM-DOS-TEM's monthly GPP):
                                     # divide it by its own month's days on that calendar, giving a daily
                                     # rate, before the months are averaged
      tape: h0                       # which output the backend reads; default h0

Each month's simulated value is the mean of the records that fall in it; a month with no record is NaN, so
the driver compares only months the run covers. A block may not give both `offset` and `accumulates`: the
first record of each year is its own increment, which an offset would corrupt.

Run through a model's own script, never directly:
    python tools/<model>_validate_against_observations.py --case use_cases/<Model>_<Case> \\
        --run baseline=<case directory> --out <phase_results/{stem}>/validation --mode diagnostic ...

Author: Jing Tao with Claude on Perlmutter
"""
import importlib
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


def backend_for(model):
    """The registered backend of an onboarded model (backends register when their package is imported)."""
    importlib.import_module("models.%s" % model)
    from models import registry
    return registry.get_model(model)


def _as_list(x):
    return [x] if isinstance(x, (str, int)) else list(x)


def _layered(arr):
    """A (record, level) array: a trailing axis of one column (EcoSIM's layered column variables) dropped."""
    arr = np.asarray(arr, dtype=float)
    if arr.ndim > 2 and all(s == 1 for s in arr.shape[2:]):
        arr = arr.reshape(arr.shape[:2])
    return arr


def layer_at_depth(top, thickness, depth_m):
    """Per record, the index of the layer with top <= depth < top + thickness, or -1 where none holds it.

    Fill values (|x| >= 1e29) and non-finite tops or thicknesses mark layers below the stack, which hold nothing."""
    top, dz = _layered(top), _layered(thickness)
    if top.shape != dz.shape or top.ndim != 2:
        raise ValueError("layer tops %s and thicknesses %s must be one (record, layer) array each"
                         % (top.shape, dz.shape))
    real = np.isfinite(top) & np.isfinite(dz) & (np.abs(top) < 1e29) & (np.abs(dz) < 1e29)
    z = float(depth_m)
    with np.errstate(invalid="ignore"):
        held = real & (top <= z) & (top + dz > z)
    return np.where(held.any(axis=1), held.argmax(axis=1), -1)


def series_values(backend, run_dir, block):
    """(values per record, the backend's extracted dict) for a series' `model:` block.

    With `at_depth`, the dict also carries `_at_depth_layers`: the layer each record was read from (-1: none)."""
    names = _as_list(block["variable"])
    depth = block.get("at_depth")
    if depth is not None:
        if "index" in block:
            raise ValueError("a block may give `index` or `at_depth`, not both")
        if len(names) != 1:
            raise ValueError("`at_depth` reads one variable, got %d" % len(names))
        missing = [k for k in ("depth_m", "top", "thickness") if k not in (depth or {})]
        if missing:
            raise ValueError("`at_depth` needs %s" % ", ".join(missing))
    read = names + ([depth["top"], depth["thickness"]] if depth is not None else [])
    got = backend.extract_history_variables(Path(run_dir), read, tape=block.get("tape", "h0"))
    parts = []
    for name in names:
        arr = _layered(got[name])
        if depth is not None:
            if arr.ndim != 2:
                raise ValueError("%s has %d dimensions; `at_depth` needs one value per record and layer" % (name, arr.ndim))
            layers = layer_at_depth(got[depth["top"]], got[depth["thickness"]], depth["depth_m"])
            if len(layers) != arr.shape[0] or _layered(got[depth["top"]]).shape[1] != arr.shape[1]:
                raise ValueError("%s %s and its layer geometry %s do not match"
                                 % (name, arr.shape, _layered(got[depth["top"]]).shape))
            got = dict(got, _at_depth_layers=layers)
            parts.append(np.where(layers >= 0, arr[np.arange(arr.shape[0]), np.clip(layers, 0, None)], np.nan))
        elif "index" in block:
            if arr.ndim != 2:
                raise ValueError("%s has %d dimensions; `index` needs one value per record and position" % (name, arr.ndim))
            parts += [arr[:, i] for i in _as_list(block["index"])]
        else:
            if arr.ndim != 1:
                raise ValueError("%s has shape %s; give `index` to pick positions on its second axis" % (name, arr.shape))
            parts.append(arr)
    stack = np.vstack(parts)
    stack = np.where(np.abs(stack) >= 1e29, np.nan, stack)          # fill values
    combined = np.nansum(stack, axis=0) if block.get("combine", "sum") == "sum" else np.nanmean(stack, axis=0)
    combined = np.where(np.all(np.isnan(stack), axis=0), np.nan, combined)   # every part missing: missing, not 0
    if block.get("accumulates") not in (None, "within_year"):
        raise ValueError("`accumulates` must be `within_year`, got %r" % (block.get("accumulates"),))
    if block.get("accumulates") and block.get("offset"):
        raise ValueError("a block may not give both `offset` and `accumulates`")
    return combined * float(block.get("scale", 1.0)) + float(block.get("offset", 0.0)), got


def within_year_increments(values, months):
    """Each record's increment over the previous record of the same calendar year; a year's first record is
    its own value, since the cumulative restarts on 1 January."""
    v = np.asarray(values, dtype=float)
    out = v.copy()
    for i in range(1, len(v)):
        if months[i][0] == months[i - 1][0]:
            out[i] = v[i] - v[i - 1]
    return out


_DAYS_NOLEAP = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def per_day_of_month(values, months, calendar):
    """Each record divided by the days of its own month on `calendar` (`noleap` or `gregorian`)."""
    import calendar as _cal
    if calendar not in ("noleap", "gregorian"):
        raise ValueError("`per_day` must be `noleap` or `gregorian`, got %r" % (calendar,))
    days = [(_DAYS_NOLEAP[m - 1] if calendar == "noleap" else _cal.monthrange(y, m)[1]) for y, m in months]
    return np.asarray(values, dtype=float) / np.asarray(days, dtype=float)


def monthly_means(values, months):
    """{(year, month): mean of the records in that month}."""
    acc = {}
    for v, ym in zip(values, months):
        if np.isfinite(v):
            acc.setdefault(ym, []).append(v)
    return {ym: float(np.mean(vs)) for ym, vs in acc.items()}


def make_simulate_run(model, record_months):
    """The driver's `simulate_run` for one model: run directory, series key, series, points -> values or None."""
    backend = backend_for(model)

    def simulate_run(run_dir, key, series, points):
        block = series.get("model") or {}
        if not block.get("variable"):
            print("NOT READ  %s: the series declares no `model: {variable: ...}`" % key, file=sys.stderr)
            return None
        try:
            values, got = series_values(backend, run_dir, block)
            months = record_months(Path(run_dir), got, len(values))
        except (KeyError, FileNotFoundError, ValueError) as e:
            print("NOT READ  %s from %s: %s" % (key, run_dir, e), file=sys.stderr)
            return None
        if len(months) != len(values):
            print("NOT READ  %s: %d records but %d months placed" % (key, len(values), len(months)), file=sys.stderr)
            return None
        if "_at_depth_layers" in got:
            wanted = {(y, m) for y, m, _v, _u in points}
            used = {}
            for layer, ym in zip(got["_at_depth_layers"], months):
                if ym in wanted:
                    used[int(layer)] = used.get(int(layer), 0) + 1
            print("AT DEPTH  %s in %s: %s m read from %s over the compared months"
                  % (key, run_dir, block["at_depth"]["depth_m"],
                     ", ".join("layer %d in %d record(s)" % (k, n) if k >= 0 else "no layer in %d record(s)" % n
                               for k, n in sorted(used.items()))))
        if block.get("accumulates") == "within_year":
            values = within_year_increments(values, months)
        if block.get("per_day"):
            try:
                values = per_day_of_month(values, months, block["per_day"])
            except ValueError as e:
                print("NOT READ  %s: %s" % (key, e), file=sys.stderr)
                return None
        by = monthly_means(values, months)
        return np.array([by.get((y, m), np.nan) for y, m, _v, _u in points], dtype=float)

    return simulate_run


def months_from_offsets(offsets, seconds_per_unit, start):
    """[(year, month)] for records at `offsets` (in units of `seconds_per_unit`) after the date `start`."""
    from datetime import datetime, timedelta
    t0 = datetime.fromisoformat(str(start))
    out = []
    for o in np.asarray(offsets, dtype=float):
        d = t0 + timedelta(seconds=float(o) * seconds_per_unit)
        out.append((d.year, d.month))
    return out


def run(argv, model, record_months):
    """Run the shared driver for `model` with its `record_months`."""
    from tools.validate_against_observations import main
    return main(argv, simulate_run=make_simulate_run(model, record_months), run_label="case directory",
                reader="the %s backend's history extraction (`tools/model_validate_against_observations.py`, called by `tools/%s_validate_against_observations.py`)" % (model, model))
