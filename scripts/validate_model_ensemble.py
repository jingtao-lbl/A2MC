#!/usr/bin/env python3
"""Check a materialized ensemble against its sampled matrix, for any adapter model, before it is submitted.

visibility: public

`scripts/materialize_adapter_ensemble.py` writes one case directory per row of the matrix. This
reads every case back and compares, for each sampled parameter, the value in the case's own
parameter file with the value the matrix holds for that row. It reads through the backend
contract (`ModelBackend.read_list_value`), the counterpart of the writer the materializer used,
so it needs no knowledge of a model's file format and serves a model that has no validator of
its own. EcoSIM and PFLOTRAN each also have a deeper validator
(`scripts/validate_ecosim_ensemble.py`, `scripts/validate_pflotran_ensemble.py`).

WHAT MAKES IT FAIL:
  V1  the matrix's column count differs from the list's id count                    -> ERROR
  V2  a matrix row has no case directory                                            -> ERROR
  V3  a case holds no parameter file for a surface the list samples                 -> ERROR
  V4  a sampled value read from the case's file differs from the matrix value
      beyond `--rtol`, or cannot be read                                            -> ERROR
  V5  a case has no `submit.sh` (skipped with `--no-submit-script`)                 -> ERROR
  V6  two cases hold identical values for every sampled parameter while their
      matrix rows differ: the cases were written from one row                       -> ERROR
  V7  no case was checked                                                           -> ERROR
  V8  with `--expect-baseline`: the baseline case (index `--baseline-index`, 0 by
      default) is missing, or a sampled parameter in it differs from the base file   -> ERROR

A row in `multiplier` mode samples a factor on a whole array; the array it becomes is not one
number, so that column is not compared and the count of such columns is printed. Where a model
stages a second copy of the parameter file named after the case (ATS runs `<case>.xml`), that
copy is compared as well.

`--rtol` defaults to 1e-6: a NetCDF parameter stored in single precision, or a writer that
prints ten significant figures, returns a sampled value to about that. A parameter the writer
rounds to an integer needs a looser tolerance or the model's own validator.

Usage:
    source use_cases/<Model>_<Case>/config/<case>_config.sh     # the round's config
    python scripts/validate_model_ensemble.py [--expect-baseline] [--start 1] [--end 0] [--rtol 1e-6]
    python scripts/validate_model_ensemble.py --model <model> --param-list <list.csv> \\
        --matrix <matrix.txt> --run-root <dir> --case-pattern '<name>{N}' --base-param <file> \\
        [--secondary-param <file>] [--tertiary-base <file>] [--quaternary-base <file>]

Exit 0 when every checked case matches, 1 on any error, 2 when it could not run.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import importlib
import math
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))


def _matches(read: float, want: float, rtol: float) -> bool:
    return read == want or math.isclose(read, want, rel_tol=rtol, abs_tol=0.0)


def check(backend, ids, X, routing, modes, files, run_root: Path, case_pattern: str,
          start: int, end: int, rtol: float = 1e-6, need_submit: bool = True, max_report: int = 20):
    """(the first `max_report` errors, cases checked, values compared, multiplier columns,
    total error count)."""
    errors, n_cases, n_values = [], 0, 0
    skip = {cid for cid in ids if modes.get(cid, "absolute") == "multiplier"}
    surfaces = sorted({routing[cid] for cid in ids if cid not in skip})
    seen = {}                                   # tuple of read values -> (case, row index)
    for i in range(start, end + 1):
        name = case_pattern.replace("{N}", str(i))
        case_dir = run_root / name
        if not case_dir.is_dir():
            errors.append(f"V2 row {i}: no case directory {case_dir}")
            continue
        n_cases += 1
        if need_submit and not (case_dir / "submit.sh").is_file():
            errors.append(f"V5 {name}: no submit.sh")
        row = dict(zip(ids, X[i - 1]))
        read_values = []
        for surface in surfaces:
            base = files[surface]
            staged = [case_dir / base.name]
            by_case = case_dir / f"{name}{base.suffix}"
            if by_case.is_file() and by_case != staged[0]:
                staged.append(by_case)
            if not staged[0].is_file():
                errors.append(f"V3 {name}: no {surface} parameter file {staged[0].name}")
                continue
            for path in staged:
                for cid in ids:
                    if cid in skip or routing[cid] != surface:
                        continue
                    want = float(row[cid])
                    try:
                        got = backend.read_list_value(path, cid, surface)
                    except (KeyError, ValueError) as e:
                        errors.append(f"V4 {name}: {cid} is not readable in {path.name}: {e}")
                        continue
                    n_values += 1
                    if path is staged[0]:
                        read_values.append(got)
                    if not _matches(got, want, rtol):
                        errors.append(f"V4 {name}: {cid} is {got:.12g} in {path.name} and "
                                      f"{want:.12g} in the matrix")
        key = tuple(read_values)
        if key and key in seen:
            other, j = seen[key]
            if any(float(a) != float(b) for a, b in zip(X[i - 1], X[j - 1])):
                errors.append(f"V6 {name} and {other} hold identical sampled values, and their "
                              f"matrix rows {i} and {j} differ")
        elif key:
            seen[key] = (name, i)
    if n_cases == 0:
        errors.append("V7 no case was checked")
    return errors[:max_report] + (
        [f"... and {len(errors) - max_report} more"] if len(errors) > max_report else []
    ), n_cases, n_values, len(skip), len(errors)


def check_baseline(backend, ids, routing, modes, files, run_root: Path, case_pattern: str,
                   index: str = "0", rtol: float = 1e-6):
    """Errors for the baseline case: every sampled parameter must hold the base file's value."""
    name = case_pattern.replace("{N}", str(index))
    case_dir = run_root / name
    if not case_dir.is_dir():
        return [f"V8 the baseline case {case_dir} is missing"]
    errors = []
    for cid in ids:
        if modes.get(cid, "absolute") == "multiplier":
            continue
        surface = routing[cid]
        staged = case_dir / files[surface].name
        if not staged.is_file():
            # a surface no row of the baseline edits may be staged from the shared base
            continue
        try:
            want = backend.read_list_value(files[surface], cid, surface)
            got = backend.read_list_value(staged, cid, surface)
        except (KeyError, ValueError) as e:
            errors.append(f"V8 {name}: {cid} is not readable: {e}")
            continue
        if not _matches(got, want, rtol):
            errors.append(f"V8 {name}: {cid} is {got:.12g} in the baseline case and "
                          f"{want:.12g} in the base file")
    return errors


def main(argv=None) -> int:
    import numpy as np
    from create_adapter_parameter_sample import (is_netcdf, nc_varnames, parse_param_modes,
                                                 parse_pft_param_list, route_surfaces,
                                                 secondary_base_default)
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=os.environ.get("A2MC_MODEL"))
    ap.add_argument("--param-list", default=os.environ.get("A2MC_PARAM_LIST_FILE"))
    ap.add_argument("--matrix", default=os.environ.get("A2MC_ENSEMBLE_MATRIX_FILE"))
    ap.add_argument("--run-root", default=os.environ.get("A2MC_OUTPUT_DIR"))
    ap.add_argument("--case-pattern", default=os.environ.get("A2MC_CASE_NAME_PATTERN"))
    ap.add_argument("--base-param", default=os.environ.get("A2MC_BASE_PARAM_FILE"))
    ap.add_argument("--secondary-param", default=None, help="default: $A2MC_SECONDARY_PARAM_FILE")
    ap.add_argument("--tertiary-base", default=os.environ.get("A2MC_BASE_PARAM_FILE_3"))
    ap.add_argument("--quaternary-base", default=os.environ.get("A2MC_BASE_PARAM_FILE_4"))
    ap.add_argument("--start", type=int, default=1, help="1-based first matrix row to check")
    ap.add_argument("--end", type=int, default=0, help="1-based last row (0 = all)")
    ap.add_argument("--rtol", type=float, default=1e-6)
    ap.add_argument("--no-submit-script", action="store_true", help="skip V5")
    ap.add_argument("--expect-baseline", action="store_true",
                    help="also require the baseline case and check it against the base file")
    ap.add_argument("--baseline-index", default="0", help="the {N} of the baseline case")
    args = ap.parse_args(argv)

    need = {"--model": args.model, "--param-list": args.param_list, "--matrix": args.matrix,
            "--run-root": args.run_root, "--case-pattern": args.case_pattern,
            "--base-param": args.base_param}
    missing = [k for k, v in need.items() if not v]
    if missing:
        print(f"NOT CHECKED: need {', '.join(missing)}: pass them or source the round's config",
              file=sys.stderr)
        return 2
    if "{N}" not in args.case_pattern:
        print(f"NOT CHECKED: the case pattern '{args.case_pattern}' has no {{N}}", file=sys.stderr)
        return 2
    try:
        importlib.import_module(f"models.{args.model}")
        from models import registry
        backend = registry.get_model(args.model)
    except Exception as e:
        print(f"NOT CHECKED: model '{args.model}' is not onboarded: {e}", file=sys.stderr)
        return 2
    secondary = args.secondary_param or secondary_base_default()[0]
    files = {"primary": Path(args.base_param)}
    for surface, path in (("secondary", secondary), ("tertiary", args.tertiary_base),
                          ("quaternary", args.quaternary_base)):
        if path:
            files[surface] = Path(path)
    for what, p in list(files.items()) + [("list", Path(args.param_list)),
                                          ("matrix", Path(args.matrix)),
                                          ("run root", Path(args.run_root))]:
        if not p.exists():
            print(f"NOT CHECKED: {what} not found: {p}", file=sys.stderr)
            return 2

    ids, _, _ = parse_pft_param_list(args.param_list)
    modes = parse_param_modes(args.param_list)
    X = np.loadtxt(args.matrix)
    X = X.reshape(1, 1) if X.ndim == 0 else (X.reshape(1, -1) if X.ndim == 1 else X)
    if X.shape[1] != len(ids):
        print(f"  ERROR V1 the matrix has {X.shape[1]} columns and the list has {len(ids)} ids")
        return 1
    if is_netcdf(files["primary"]):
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
            print(f"NOT CHECKED: {e}", file=sys.stderr)
            return 2
    else:
        routing = {cid: "primary" for cid in ids}
    end = min(args.end if args.end > 0 else X.shape[0], X.shape[0])
    start = max(1, args.start)

    errors, n_cases, n_values, n_mult, n_err = check(
        backend, ids, X, routing, modes, files, Path(args.run_root), args.case_pattern,
        start, end, args.rtol, need_submit=not args.no_submit_script)
    base_errors = []
    if args.expect_baseline:
        base_errors = check_baseline(backend, ids, routing, modes, files, Path(args.run_root),
                                     args.case_pattern, args.baseline_index, args.rtol)
        n_err += len(base_errors)
    for e in errors + base_errors:
        print(f"  ERROR {e}")
    print(f"{args.model} ensemble under {args.run_root}: rows {start}..{end}, {n_cases} case(s) "
          f"checked, {n_values} value(s) compared with the matrix at rtol {args.rtol:g}, "
          f"{n_mult} multiplier column(s) not compared"
          + (", baseline case checked" if args.expect_baseline else "") + ": "
          + ("every case matches" if not n_err else f"{n_err} error(s)"))
    return 1 if n_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
