#!/usr/bin/env python3
"""Check a parameter list against the base parameter files its rows will be written into.

visibility: public

For any adapter model (EcoSIM, PFLOTRAN, ATS, or one onboarded later). It answers, before any
case is materialized, the questions a sampled ensemble otherwise answers too late: does every row
address something in the base file, does the base file hold the list's baseline inside the row's
bounds, and does the model's own writer put a value where the list says it goes.

The base files are the case's baseline: the parameter files its calibration starts from. A list's
`baseline` column states the same values, and the bounds are set around them. Its `default`
column is the model's own value, the same for every site and for reference only; it may differ
from the baseline and may lie outside the bounds, so this script never checks it. It reaches the files only through
the backend contract (`ModelBackend.read_list_value`, `ModelBackend.write_parameter_file`), so one
script serves every model and each model's file format stays in its backend.

WHAT MAKES IT FAIL:
  P1  a row's id resolves to nothing in the base file of its surface, or to several
      values that differ                                                            -> ERROR
  P2  the list has a `baseline` column and a row's baseline differs from the value
      the base file holds, or is blank: the baseline run would not start where the
      list says                                                                     -> ERROR
  P3  the value the base file holds, the baseline, lies outside the row's own
      [lower_bound, upper_bound]. An ERROR when the list has a `baseline` column,
      whose bounds are set around it; a WARN for a list without one               -> ERROR/WARN
  P4  writing every row's base value back through the model's writer, then reading
      it again, does not return that value                                           -> ERROR
  P5  the adapter sampler's list parser refuses the list, or returns a different
      number of ids than the list has rows (it drops a row whose bound is not a
      number without saying so)                                                     -> ERROR
  P6  the list has no rows                                                           -> ERROR
  P7  a row needs a surface whose base file was not supplied                         -> ERROR

A row in `multiplier` mode samples a factor on a whole array, so its baseline is the factor 1 and
not a file value: for it P1 checks that the array exists, P3 that 1 lies inside the bounds, and
P2 and P4 do not apply.

P4 writes a copy of each base file under a scratch folder (`--scratch`, default the repository's
`tmp/`), never the base file itself, and removes the copy afterwards. `--no-write-back` skips it.

Usage:
    source use_cases/<Model>_<Case>/config/<case>_config.sh
    python tools/check_param_list_against_base.py            # the list and files the config names
    python tools/check_param_list_against_base.py <list.csv> --model <model> \\
        --base-param <file> [--secondary-param <file>] [--tertiary-base <file>] \\
        [--quaternary-base <file>] [--no-write-back] [--scratch <dir>]

Exit 0 clean / 1 warnings only / 2 any error.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import importlib
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

SURFACES = ("primary", "secondary", "tertiary", "quaternary")
#: A list prints its baseline at a few significant figures, and a NetCDF parameter may be stored
#: in single precision, so P2 and P3 compare at this relative tolerance.
DEFAULT_RTOL = 1e-5
#: A writer may print a value at ten significant figures; P4 allows that and no more.
WRITE_BACK_RTOL = 1e-9


def _close(a: float, b: float, rtol: float) -> bool:
    return math.isclose(a, b, rel_tol=rtol, abs_tol=0.0) or a == b


def _number(cell):
    """A cell as a float, or None when it is blank or not a number."""
    try:
        return float(str(cell).strip())
    except (TypeError, ValueError):
        return None


def route(ids, backend, files):
    """{id: surface} as the materializer routes them, and the problems found doing it."""
    from create_adapter_parameter_sample import is_netcdf, nc_varnames, route_surfaces
    if not is_netcdf(files["primary"]):
        return {cid: "primary" for cid in ids}, []
    try:
        routing = route_surfaces(
            ids, nc_varnames(files["primary"]),
            nc_varnames(files["tertiary"]) if "tertiary" in files else set(),
            "tertiary" in files,
            quaternary_vars=nc_varnames(files["quaternary"]) if "quaternary" in files else set(),
            quaternary_given="quaternary" in files,
            secondary_names=backend.secondary_param_names(),
            secondary_given="secondary" in files)
    except ValueError as e:
        return {}, [str(e)]
    return routing, []


def check(list_path: Path, backend, files: dict, write_back: bool = True,
          scratch: Path = None):
    """(errors, warnings, n_rows) for one list against its base files."""
    from create_adapter_parameter_sample import (canonical_pft_id, parse_param_modes,
                                                 parse_pft_param_list)
    from tools.check_bound_source import read_rows

    errors, warnings = [], []
    rows, cols, _ = read_rows(list_path)
    if not rows:
        return [f"P6 {list_path}: no data rows"], [], 0
    if "name" not in cols or "pft" not in cols:
        return [f"P5 {list_path}: an adapter list needs both a `name` and a `pft` column; "
                f"got {cols}"], [], len(rows)
    try:
        ids, lower, upper = parse_pft_param_list(list_path)
    except Exception as e:
        return [f"P5 the adapter sampler's parser refuses the list: {e}"], [], len(rows)
    by_row = [canonical_pft_id(r.get("name", ""), r.get("pft", "")) for r in rows]
    if len(ids) != len(rows):
        dropped = [c for c in by_row if c not in set(ids)]
        errors.append(f"P5 the list has {len(rows)} rows and the adapter sampler's parser returns "
                      f"{len(ids)} ids; it drops a row whose bound is not a number. Not returned: "
                      f"{dropped[:10]}")
    bounds = {cid: (float(lo), float(hi)) for cid, lo, hi in zip(ids, lower, upper)}
    modes = parse_param_modes(list_path)
    has_baseline = "baseline" in cols

    routing, problems = route(ids, backend, files)
    if problems:
        return errors + [f"P1/P7 {p}" for p in problems], warnings, len(rows)

    base_values = {}                    # id -> the value read from the base file (absolute rows)
    for row, cid in zip(rows, by_row):
        if cid not in bounds:
            continue                    # already reported under P5
        surface = routing[cid]
        if surface not in files:
            errors.append(f"P7 {cid}: needs the {surface} surface, and no {surface} base file "
                          f"was supplied")
            continue
        lo, hi = bounds[cid]
        outside = errors if has_baseline else warnings
        if modes.get(cid, "absolute") == "multiplier":
            if not lo <= 1.0 <= hi:
                outside.append(f"P3 {cid}: a multiplier's baseline is the factor 1, outside its "
                               f"bounds [{lo:g}, {hi:g}]")
            continue                    # the array's existence was established by the routing
        try:
            value = backend.read_list_value(files[surface], cid, surface)
        except (KeyError, ValueError) as e:
            errors.append(f"P1 {cid}: does not resolve to one value in {files[surface].name} "
                          f"({surface}): {e}")
            continue
        base_values[cid] = value
        if has_baseline:
            baseline = _number(row.get("baseline"))
            if baseline is None:
                errors.append(f"P2 {cid}: no baseline in a list that has the column; "
                              f"{files[surface].name} holds {value:.10g}")
            elif not _close(baseline, value, DEFAULT_RTOL):
                errors.append(f"P2 {cid}: the list's baseline is {baseline:g} and "
                              f"{files[surface].name} holds {value:.10g}")
        if not (lo <= value <= hi or _close(value, lo, DEFAULT_RTOL)
                or _close(value, hi, DEFAULT_RTOL)):
            outside.append(f"P3 {cid}: the baseline in {files[surface].name} is {value:.10g}, "
                           f"outside the row's bounds [{lo:g}, {hi:g}]")

    if write_back and base_values:
        scratch = Path(scratch) if scratch else REPO / "tmp"
        scratch.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="check_param_list_", dir=str(scratch)))
        try:
            for surface in SURFACES:
                mods = {cid: v for cid, v in base_values.items() if routing[cid] == surface}
                if not mods:
                    continue
                out = work / f"{surface}_{files[surface].name}"
                try:
                    backend.write_parameter_file(files[surface], mods, out, surface=surface)
                except Exception as e:
                    errors.append(f"P4 the {surface} writer refused the list's own base values: "
                                  f"{type(e).__name__}: {e}")
                    continue
                for cid, value in mods.items():
                    try:
                        again = backend.read_list_value(out, cid, surface)
                    except (KeyError, ValueError) as e:
                        errors.append(f"P4 {cid}: not readable after the write-back: {e}")
                        continue
                    if not _close(again, value, WRITE_BACK_RTOL):
                        errors.append(f"P4 {cid}: wrote {value:.12g} and read back {again:.12g}")
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return errors, warnings, len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("param_list", nargs="?", default=os.environ.get("A2MC_PARAM_LIST_FILE"),
                    help="the parameter list (default: $A2MC_PARAM_LIST_FILE)")
    ap.add_argument("--model", default=os.environ.get("A2MC_MODEL"))
    ap.add_argument("--base-param", default=os.environ.get("A2MC_BASE_PARAM_FILE"))
    ap.add_argument("--secondary-param", default=None,
                    help="default: $A2MC_SECONDARY_PARAM_FILE")
    ap.add_argument("--tertiary-base", default=os.environ.get("A2MC_BASE_PARAM_FILE_3"))
    ap.add_argument("--quaternary-base", default=os.environ.get("A2MC_BASE_PARAM_FILE_4"))
    ap.add_argument("--no-write-back", action="store_true", help="skip P4")
    ap.add_argument("--scratch", default=None,
                    help="folder for P4's temporary copies (default: the repository's tmp/)")
    args = ap.parse_args(argv)

    missing = [n for n, v in (("a parameter list", args.param_list), ("--model", args.model),
                              ("--base-param", args.base_param)) if not v]
    if missing:
        print(f"ERROR: need {', '.join(missing)}: pass them, or source the case's site config "
              f"first.", file=sys.stderr)
        return 2
    try:
        importlib.import_module(f"models.{args.model}")
        from models import registry
        backend = registry.get_model(args.model)
    except Exception as e:
        print(f"ERROR: model '{args.model}' is not onboarded: {e}", file=sys.stderr)
        return 2
    secondary = args.secondary_param
    if not secondary:
        from create_adapter_parameter_sample import secondary_base_default
        secondary, _ = secondary_base_default()
    files = {"primary": Path(args.base_param)}
    for surface, path in (("secondary", secondary), ("tertiary", args.tertiary_base),
                          ("quaternary", args.quaternary_base)):
        if path:
            files[surface] = Path(path)
    for surface, path in list(files.items()) + [("list", Path(args.param_list))]:
        if not path.exists():
            print(f"ERROR: {surface} file not found: {path}", file=sys.stderr)
            return 2

    errors, warnings, n = check(Path(args.param_list), backend, files,
                                write_back=not args.no_write_back, scratch=args.scratch)
    for w in warnings:
        print(f"  WARN  {w}")
    for e in errors:
        print(f"  ERROR {e}")
    surfaces = ", ".join(f"{s}={p.name}" for s, p in files.items())
    verdict = "FAILED" if errors else ("passed with warnings" if warnings else "passed")
    print(f"{args.param_list}: {n} rows against {surfaces} ({args.model}): {verdict}; "
          f"{len(errors)} error(s), {len(warnings)} warning(s)"
          + ("" if not args.no_write_back else "; write-back (P4) skipped"))
    return 2 if errors else (1 if warnings else 0)


if __name__ == "__main__":
    raise SystemExit(main())
