#!/usr/bin/env python3
"""Validate a materialized ATS ensemble before submission: decks, input files, bounds, baseline and submit scripts.

visibility: public

The ATS member of the per-model ensemble validators (`scripts/validate_ecosim_ensemble.py`,
`scripts/validate_pflotran_ensemble.py`). `scripts/validate_model_ensemble.py`, the check shared
by every model, reads each sampled value back through the backend; this adds what only a reader
of ATS's own files can check. An ATS case is an XML deck of nested ParameterLists; a parameter is
addressed by its path; and the deck a case RUNS is `<case name>.xml`, which the backend's
`create_case` writes and `submit.sh` names. The copy under the base deck's name beside it is not
run.

WHAT IT CHECKS, per case
------------------------
  1. STRUCTURE    the case directory holds its run deck `<case>.xml` and `submit.sh`, and every
                  input file the run deck names exists (a string parameter named `file` or ending
                  ` file`: the mesh, the restart checkpoint, the forcing; a relative path is read
                  from the case directory, where ATS runs).
  2. DECK VALUES  for every row of the parameter list, the run deck's value at that address
                  equals the matrix cell, to a relative tolerance (`--rtol`, default 1e-9: the
                  writer prints a full-precision number).
  3. NOTHING ELSE the run deck and the base deck are compared parameter by parameter, in document
                  order: the same parameters in the same lists, and a value that differs only at
                  an address the list samples. Every parameter of the deck is compared, not a
                  sample, so an edit made after the case was written is found wherever it is.
  4. BOUNDS       every sampled value lies inside its row's bounds (once, over the matrix).
  5. BASELINE     with `--expect-baseline`, the baseline case exists and its run deck holds
                  exactly the base deck's values.
  6. SUBMIT       `submit.sh` assigns `DECK` to this case's run deck and `WORK` to this case's
                  directory, and `EXE` to an existing file, which is the configured binary when
                  the model's binary is set. The assignments are parsed, never searched for as
                  text: a script can mention a deck's name in a comment and run another.
                  A script with none of the three, the plain one the backend writes when
                  the site config names no run template, must run this case's deck as the
                  argument of a command.

What makes each FAIL is the negation of its line above. Exit 0 all clean; 1 at least one case or
check failed; 2 an input is missing or the matrix does not fit the list.

A case shortened by `scripts/run_ats_smoke_ensemble.py --run-length` fails check 3 at `end time`,
by design: that deck is no longer the designed one. Validate before shortening.

Usage (source the case's site config first; it supplies every default):
    python scripts/validate_ats_ensemble.py [--expect-baseline] [--start N] [--end M]
        [--run-root DIR] [--base-param DECK] [--param-list LIST] [--matrix FILE] [--case-pattern P]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.create_adapter_parameter_sample import parse_pft_param_list  # noqa: E402
from models.ats.parameter_parser import format_address, iter_parameters  # noqa: E402
from models.registry import concept_from_env  # noqa: E402


def _case_name(pattern: str, n) -> str:
    return pattern.replace("{N}", str(n))


def deck_parameters(deck: Path):
    """Every `<Parameter>` of a deck in document order: [(address, type, value text)]."""
    root = ET.parse(str(deck)).getroot()
    return [(format_address(path, el.get("name", "")), el.get("type", ""), el.get("value", ""))
            for path, el in iter_parameters(root)]


def input_files(params) -> list:
    """The input files a deck names: a string parameter called `file` or ending ` file`."""
    out = []
    for address, typ, value in params:
        leaf = address.rsplit("/", 1)[-1]
        if typ == "string" and value and (leaf == "file" or leaf.endswith(" file")):
            out.append((address, value))
    return out


def _same_number(a: str, b: float, rtol: float) -> bool:
    try:
        x = float(a)
    except ValueError:
        return False
    return x == b or math.isclose(x, b, rel_tol=rtol, abs_tol=0.0)


def parse_assignments(submit: Path) -> dict:
    """The first `EXE=`, `DECK=` and `WORK=` assignments of a submit script."""
    out = {}
    for line in submit.read_text(errors="replace").splitlines():
        t = line.strip()
        if t.startswith("#") or "=" not in t:
            continue
        k, _, v = t.partition("=")
        if k.strip() in ("EXE", "DECK", "WORK") and k.strip() not in out:
            out[k.strip()] = v.split("#")[0].strip().strip('"').strip("'")
    return out


def check_case(case_dir: Path, base_params, expected: dict, binary: str, rtol: float) -> list:
    """Failure strings for one case; empty when it is clean. `expected` is {address: value}."""
    if not case_dir.is_dir():
        return [f"case dir missing: {case_dir}"]
    bad = []
    deck = case_dir / f"{case_dir.name}.xml"
    submit = case_dir / "submit.sh"
    if not submit.is_file():
        bad.append("submit.sh missing")
    if not deck.is_file():
        return bad + [f"run deck missing: {deck.name}"]
    try:
        params = deck_parameters(deck)
    except ET.ParseError as e:
        return bad + [f"run deck is not well-formed XML: {e}"]

    # 1. STRUCTURE: the files the deck reads
    for address, value in dict(input_files(params)).items():
        p = Path(value)
        if not (p if p.is_absolute() else case_dir / p).is_file():
            bad.append(f"input file not found: {value} (at {address})")

    # 2. DECK VALUES
    have = {}
    for address, _typ, value in params:
        have.setdefault(address, value)
    for address, want in expected.items():
        if address not in have:
            bad.append(f"{address}: absent from the run deck")
        elif not _same_number(have[address], want, rtol):
            bad.append(f"{address}: run deck has {have[address]!r}, expected {want!r}")

    # 3. NOTHING ELSE: every parameter, in document order, against the base deck
    if len(params) != len(base_params):
        bad.append(f"run deck has {len(params)} parameters, the base has {len(base_params)}: "
                   "one was added or removed, not just edited")
    else:
        stray = []
        for (addr, typ, val), (b_addr, b_typ, b_val) in zip(params, base_params):
            if addr != b_addr or typ != b_typ:
                stray.append(f"{b_addr} became {addr} ({typ})")
            elif val != b_val and addr not in expected:
                stray.append(f"{addr}: {b_val!r} -> {val!r}")
        if stray:
            bad.append(f"{len(stray)} parameter(s) differ from the base that the list does not "
                       f"sample: " + "; ".join(stray[:4]))

    # 6. SUBMIT
    if submit.is_file():
        a = parse_assignments(submit)
        if not a:
            # The plain script the backend writes when the site config names no run template:
            # it changes to its own directory and runs `ats <case>.xml`. Its deck is the
            # argument of a command line, so read the commands, not the comments.
            commands = [ln.split("#")[0].split() for ln in submit.read_text(errors="replace").splitlines()
                        if ln.strip() and not ln.strip().startswith("#")]
            if not any(deck.name in tokens[1:] for tokens in commands if tokens):
                bad.append(f"submit.sh assigns no DECK and no command runs {deck.name}")
            return bad
        for key in ("EXE", "DECK", "WORK"):
            if key not in a:
                bad.append(f"submit.sh has no {key}= assignment")
        if "DECK" in a and Path(a["DECK"]).resolve() != deck.resolve():
            bad.append(f"submit.sh DECK={a['DECK']} is not this case's run deck ({deck.name})")
        if "WORK" in a and Path(a["WORK"]).resolve() != case_dir.resolve():
            bad.append(f"submit.sh WORK={a['WORK']} is not this case dir")
        if "EXE" in a:
            exe = Path(a["EXE"])
            if not exe.is_file():
                bad.append(f"submit.sh EXE={exe} does not exist")
            elif binary and exe.resolve() != Path(binary).resolve():
                bad.append(f"submit.sh EXE={exe} is not the configured binary ({binary})")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    env = os.environ.get
    ap.add_argument("--param-list", default=env("A2MC_PARAM_LIST_FILE"))
    ap.add_argument("--matrix", default=env("A2MC_ENSEMBLE_MATRIX_FILE"))
    ap.add_argument("--run-root", default=env("A2MC_OUTPUT_DIR"))
    ap.add_argument("--base-param", default=env("A2MC_BASE_PARAM_FILE"))
    ap.add_argument("--case-pattern", default=env("A2MC_CASE_NAME_PATTERN"))
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=0, help="0 = every row of the matrix")
    ap.add_argument("--baseline-index", default="0")
    ap.add_argument("--expect-baseline", action="store_true",
                    help="require the baseline case, with exactly the base deck's values")
    ap.add_argument("--rtol", type=float, default=1e-9)
    ap.add_argument("--max-report", type=int, default=12)
    args = ap.parse_args(argv)

    for name, val in (("--param-list", args.param_list), ("--matrix", args.matrix),
                      ("--run-root", args.run_root), ("--base-param", args.base_param),
                      ("--case-pattern", args.case_pattern)):
        if not val:
            print(f"ERROR: {name} not set (source the site config first)", file=sys.stderr)
            return 2
    base, run_root = Path(args.base_param), Path(args.run_root)
    if not base.is_file():
        print(f"ERROR: base deck not found: {base}", file=sys.stderr)
        return 2
    base_params = deck_parameters(base)
    binary = concept_from_env("ats", "BINARY") or ""

    names, lo, hi = parse_pft_param_list(args.param_list)[:3]
    X = np.loadtxt(args.matrix)
    X = X.reshape(1, -1) if X.ndim == 1 else X
    if X.shape[1] != len(names):
        print(f"ERROR: matrix has {X.shape[1]} columns, the list has {len(names)} rows",
              file=sys.stderr)
        return 2
    base_addresses = {a for a, _t, _v in base_params}
    unknown = [n for n in names if n not in base_addresses]
    if unknown:
        print(f"ERROR: {len(unknown)} list row(s) name an address the base deck does not have: "
              f"{unknown[:3]}", file=sys.stderr)
        return 2

    start = max(1, args.start)
    end = min(args.end if args.end > 0 else X.shape[0], X.shape[0])
    print(f"Run root:    {run_root}")
    print(f"Base deck:   {base} ({len(base_params)} parameters, {len(set(input_files(base_params)))} "
          f"input file reference(s))")
    print(f"Param list:  {len(names)} rows  |  matrix {X.shape[0]} x {X.shape[1]}")
    print(f"Validating:  cases {start}..{end}"
          + (f" + baseline (case {args.baseline_index})" if args.expect_baseline else ""))

    failures = {}
    for j, (n, a, b) in enumerate(zip(names, lo, hi)):      # 4. BOUNDS
        col = X[start - 1:end, j]
        if col.size and (col.min() < a - 1e-12 * max(1.0, abs(a)) or col.max() > b + 1e-12 * max(1.0, abs(b))):
            failures.setdefault("bounds", []).append(
                f"{n}: sampled [{col.min():.6g}, {col.max():.6g}] outside [{a}, {b}]")

    if args.expect_baseline:                                 # 5. BASELINE
        bl = run_root / _case_name(args.case_pattern, args.baseline_index)
        bad = check_case(bl, base_params, {}, binary, args.rtol)
        if bad:
            failures[bl.name] = bad

    for i in range(start, end + 1):                          # 1, 2, 3, 6
        case_dir = run_root / _case_name(args.case_pattern, i)
        expected = {n: float(X[i - 1, j]) for j, n in enumerate(names)}
        bad = check_case(case_dir, base_params, expected, binary, args.rtol)
        if bad:
            failures[case_dir.name] = bad

    n_checked = (end - start + 1) + (1 if args.expect_baseline else 0)
    if not failures:
        print(f"OK: {n_checked} case(s) validated: run decks, input files, bounds and submit "
              f"scripts match the design.")
        return 0
    print(f"FAILED: {len(failures)} case(s) or check(s) of {n_checked} checked:")
    for name in list(failures)[:args.max_report]:
        print(f"  {name}:")
        for b in failures[name][:6]:
            print(f"      {b}")
    if len(failures) > args.max_report:
        print(f"  ... and {len(failures) - args.max_report} more")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
