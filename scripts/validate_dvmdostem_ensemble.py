#!/usr/bin/env python3
"""Validate a materialized DVM-DOS-TEM ensemble before submission: parameter folders, run files, bounds, baseline, run scripts and output switches.

visibility: public

The DVM-DOS-TEM member of the per-model ensemble validators (`scripts/validate_ecosim_ensemble.py`,
`scripts/validate_pflotran_ensemble.py`, `scripts/validate_ats_ensemble.py`).
`scripts/validate_model_ensemble.py`, the check shared by every model, reads each sampled value
back through the backend; this adds what only a reader of the model's own files can check. A case
is a workspace: `parameters/` (eight `cmt_*.txt` files the model reads BY POSITION),
`config/config.js`, `config/output_spec.csv`, `run-mask.nc` and `submit.sh`.

WHAT IT CHECKS, per case
------------------------
  1. STRUCTURE    the case holds every parameter file the base folder holds, its `config/` files,
                  its run mask and `submit.sh`; every input file `config/config.js` names exists;
                  and the run mask enables exactly one pixel.
  2. VALUES       for every row of the parameter list, the case's value equals the matrix cell,
                  to a relative tolerance (`--rtol`, default 1e-7: the writer prints 8 digits). A
                  sampled root share `cpartr` also sets that plant type's `cpartw` and its three
                  `initvegc*` pools (`models/dvmdostem/allocation.py`, the rule the writer applies),
                  and those are expected at the values the same function derives.
  3. NOTHING ELSE every parameter file is compared with the base, block by block and line by line:
                  the same community types, the same lines in the same order with the same labels,
                  and a value that differs only where the list samples it, in the case's own
                  community type. A line added, removed or moved would shift what the model reads.
  4. BOUNDS       every sampled value lies inside its row's bounds (once, over the matrix).
  5. BASELINE     with `--expect-baseline`, the baseline case exists and holds the base's values.
  6. RUN          `submit.sh` runs the configured binary with the configured run arguments and
                  `--force-cmt` of the case's community type, and `config/config.js` points the
                  run's parameter and output folders at the case.
  7. OUTPUT       with `--targets-file`, every target's variable is switched on in the case's
                  `config/output_spec.csv` at its tape's time step, and its tape's run stage is
                  switched on in `config/config.js`, so the file the target reads will be written.
  8. START-UP     the model's own start-up check on the allocation fractions and the initial
                  vegetation carbon (src/CohortLookup.cpp:371-391) passes for every plant type of
                  the case's community type, on the values as the case's files hold them.

What makes each FAIL is the negation of its line above. Exit 0 all clean; 1 at least one case or
check failed; 2 an input is missing or the matrix does not fit the list.

Usage (source the case's site config first, from the repository root):
    python scripts/validate_dvmdostem_ensemble.py [--expect-baseline] [--targets-file FILE]
        [--start N --end M] [--case-pattern P] [--run-root DIR]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from models.dvmdostem.allocation import block_startup_errors, coupled_allocation_changes  # noqa: E402
from models.dvmdostem.backend import split_id  # noqa: E402
from models.dvmdostem.parameter_parser import DvmdostemParameterParser, parameter_files, read_blocks  # noqa: E402
from models.registry import concept_from_env  # noqa: E402
from scripts.create_adapter_parameter_sample import parse_pft_param_list  # noqa: E402

_INPUT_RE = re.compile(r'"[a-z_0-9]+_file"\s*:\s*"([^"]+)"')
_SETTING_RE = r'"%s"\s*:\s*"?([^",\s}]+)"?'
STEP_COLUMN = {"yearly": "Yearly", "monthly": "Monthly", "daily": "Daily"}


def _case_name(pattern: str, n) -> str:
    return pattern.replace("{N}", str(n)).replace("{n}", str(n))


def setting(config_text: str, key: str):
    m = re.search(_SETTING_RE % re.escape(key), config_text)
    return m.group(1) if m else None


def _close(a: float, b: float, rtol: float) -> bool:
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


def compare_parameters(base_dir: Path, case_dir: Path, cmt: int, expected: dict, rtol: float) -> list:
    """Checks 2 and 3 for one case: `expected` maps (file name, parameter name, column) -> value."""
    bad = []
    for bf in parameter_files(base_dir):
        cf = case_dir / "parameters" / bf.name
        if not cf.is_file():
            bad.append(f"parameters/{bf.name} is missing")
            continue
        b, c = read_blocks(bf), read_blocks(cf)
        if sorted(b) != sorted(c):
            bad.append(f"{bf.name}: community types differ from the base ({len(c)} against {len(b)})")
            continue
        for n in b:
            bp, cp = b[n]["params"], c[n]["params"]
            if [(p.name, len(p.values)) for p in bp] != [(p.name, len(p.values)) for p in cp]:
                bad.append(f"{bf.name} CMT{n}: the lines or their labels differ from the base; "
                           f"the model reads this block by position")
                continue
            for x, y in zip(bp, cp):
                for col, (vb, vc) in enumerate(zip(x.values, y.values)):
                    key = (bf.name, x.name, col if x.kind == "pft" else None)
                    if n == cmt and key in expected:
                        if not _close(vc, expected[key], rtol):
                            bad.append(f"{bf.name} {x.name}[{col}]: case holds {vc!r}, the design says {expected[key]!r}")
                    elif vb != vc:
                        bad.append(f"{bf.name} CMT{n} {x.name}[{col}]: {vc!r} differs from the base's {vb!r} "
                                   f"and the list does not sample it")
    return bad


def check_startup(case_dir: Path, cmt: int) -> list:
    """Check 8 for one case: the model would not stop at start-up on its allocation lines."""
    try:
        params = DvmdostemParameterParser().parse(case_dir / "parameters", cmt=cmt)
    except (FileNotFoundError, KeyError) as e:
        return [f"the case's parameters cannot be read: {e}"]
    return [f"start-up check: {m}" for m in block_startup_errors(params)]


def check_run_files(case_dir: Path, cmt: int, binary: str, run_args: str) -> list:
    """Checks 1 and 6 for one case."""
    import netCDF4 as nc
    bad = []
    for rel in ("config/config.js", "config/output_spec.csv", "run-mask.nc", "submit.sh"):
        if not (case_dir / rel).is_file():
            bad.append(f"{rel} is missing")
    if bad:
        return bad
    js = (case_dir / "config" / "config.js").read_text()
    for path in sorted(set(_INPUT_RE.findall(js))):
        if path and not (Path(path) if os.path.isabs(path) else case_dir / path).is_file():
            bad.append(f"config.js names an input file that does not exist: {path}")
    for key, want in (("parameter_dir", "parameters/"), ("output_dir", "output/")):
        if setting(js, key) != want:
            bad.append(f"config.js {key} is {setting(js, key)!r}, not {want!r}: the run would not use this case's folder")
    with nc.Dataset(case_dir / "run-mask.nc") as d:
        n_on = int((np.asarray(d.variables["run"][:]) > 0).sum())
    if n_on != 1:
        bad.append(f"the run mask enables {n_on} pixels; a calibration case is one")
    sh = (case_dir / "submit.sh").read_text()
    code = "\n".join(l for l in sh.split("\n") if not l.lstrip().startswith("#"))
    m = re.search(r'^EXE="?([^"\s#]+)"?', code, re.M)
    if not m:
        bad.append("submit.sh assigns no EXE")
    else:
        if not Path(m.group(1)).is_file():
            bad.append(f"submit.sh's binary does not exist: {m.group(1)}")
        if binary and Path(m.group(1)).resolve() != Path(binary).resolve():
            bad.append(f"submit.sh runs {m.group(1)}, not the configured binary {binary}")
    runs = [l for l in code.split("\n") if l.lstrip().startswith('"$EXE"')]
    if len(runs) != 1:
        bad.append(f"submit.sh has {len(runs)} lines that run the binary, expected one")
    else:
        m = re.search(r"--force-cmt\s+(\d+)", runs[0])
        if not m or int(m.group(1)) != cmt:
            bad.append(f"submit.sh does not run community type {cmt}: {runs[0].strip()[:90]}")
        if run_args and run_args not in runs[0]:
            bad.append(f"submit.sh does not carry the configured run arguments '{run_args}'")
    return bad


def check_outputs(case_dir: Path, targets: list) -> list:
    """Check 7: the file each target reads will be written."""
    bad = []
    js = (case_dir / "config" / "config.js").read_text()
    with open(case_dir / "config" / "output_spec.csv", newline="") as fh:
        spec = {r["Name"].strip(): r for r in csv.DictReader(fh) if r.get("Name")}
    for t in targets:
        m = re.fullmatch(r"(yearly|monthly|daily)_(pr|eq|sp|tr|sc)", str(t.get("tape", "")))
        if not m:
            bad.append(f"target {t['name']}: tape {t.get('tape')!r} is not <step>_<stage>")
            continue
        step, stage = m.groups()
        if setting(js, f"output_nc_{stage}") != "1":
            bad.append(f"target {t['name']}: config.js does not switch on output for stage '{stage}'")
        for var in (t["variable"] if isinstance(t["variable"], (list, tuple)) else [t["variable"]]):
            cell = (spec.get(var) or {}).get(STEP_COLUMN[step])
            if var not in spec:
                bad.append(f"target {t['name']}: {var} is not a variable of output_spec.csv")
            elif cell is None or cell.strip() in ("", "invalid"):
                bad.append(f"target {t['name']}: {var} is not switched on {step} in output_spec.csv")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    env = os.environ.get
    ap.add_argument("--param-list", default=env("A2MC_PARAM_LIST_FILE"))
    ap.add_argument("--matrix", default=env("A2MC_ENSEMBLE_MATRIX_FILE"))
    ap.add_argument("--run-root", default=env("A2MC_OUTPUT_DIR"))
    ap.add_argument("--base-param", default=env("A2MC_BASE_PARAM_FILE"), help="the base parameters/ folder")
    ap.add_argument("--case-pattern", default=env("A2MC_CASE_NAME_PATTERN"))
    ap.add_argument("--cmt", default=env("A2MC_DVMDOSTEM_CMT"), help="the case's community type")
    ap.add_argument("--targets-file", default=None, help="the case's targets.yaml, for check 7")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=0, help="0 = every row of the matrix")
    ap.add_argument("--baseline-index", default="0")
    ap.add_argument("--expect-baseline", action="store_true")
    ap.add_argument("--rtol", type=float, default=1e-7)
    ap.add_argument("--max-report", type=int, default=12)
    args = ap.parse_args(argv)

    for name, val in (("--param-list", args.param_list), ("--matrix", args.matrix), ("--run-root", args.run_root),
                      ("--base-param", args.base_param), ("--case-pattern", args.case_pattern), ("--cmt", args.cmt)):
        if not val:
            print(f"ERROR: {name} not set (source the site config first)", file=sys.stderr)
            return 2
    base, run_root, cmt = Path(args.base_param), Path(args.run_root), int(args.cmt)
    if not base.is_dir() or not parameter_files(base):
        print(f"ERROR: the base parameter folder holds no cmt_*.txt file: {base}", file=sys.stderr)
        return 2
    binary = concept_from_env("dvmdostem", "BINARY") or ""
    run_args = env("A2MC_DVMDOSTEM_RUN_ARGS") or ""

    names, lo, hi = parse_pft_param_list(args.param_list)[:3]
    X = np.loadtxt(args.matrix)
    X = X.reshape(1, -1) if X.ndim == 1 else X
    if X.shape[1] != len(names):
        print(f"ERROR: matrix has {X.shape[1]} columns, the list has {len(names)} rows", file=sys.stderr)
        return 2
    by_name = {}
    for f in parameter_files(base):
        blocks = read_blocks(f)
        if cmt not in blocks:
            print(f"ERROR: {f.name} has no block for community type {cmt}", file=sys.stderr)
            return 2
        for p in blocks[cmt]["params"]:
            by_name[p.name] = p
    keys, unknown = [], []
    for n in names:
        try:
            name, col = split_id(n, by_name)
            keys.append((by_name[name].file, name, col))
        except KeyError:
            unknown.append(n)
    if unknown:
        print(f"ERROR: {len(unknown)} list row(s) name no parameter of the base files: {unknown[:3]}", file=sys.stderr)
        return 2

    targets = []
    if args.targets_file:
        from tools.dvmdostem_evaluate_case import targets_from_yaml
        targets = targets_from_yaml(args.targets_file)

    start = max(1, args.start)
    end = min(args.end if args.end > 0 else X.shape[0], X.shape[0])
    print(f"Run root:    {run_root}")
    print(f"Base:        {base} ({len(parameter_files(base))} files, community type {cmt}, {len(by_name)} parameters)")
    print(f"Param list:  {len(names)} rows  |  matrix {X.shape[0]} x {X.shape[1]}")
    print(f"Validating:  cases {start}..{end}" + (f" + baseline (case {args.baseline_index})" if args.expect_baseline else "")
          + (f"  |  {len(targets)} target(s) checked against the output switches" if targets else ""))

    failures = {}
    for j, (n, a, b) in enumerate(zip(names, lo, hi)):                          # 4
        col = X[start - 1:end, j]
        if col.size and (col.min() < a - 1e-12 * max(1.0, abs(a)) or col.max() > b + 1e-12 * max(1.0, abs(b))):
            failures.setdefault("bounds", []).append(f"{n}: sampled [{col.min():.6g}, {col.max():.6g}] outside [{a}, {b}]")

    def one(case_dir: Path, expected: dict) -> list:
        if not case_dir.is_dir():
            return ["the case directory does not exist"]
        bad = check_run_files(case_dir, cmt, binary, run_args)                  # 1, 6
        bad += compare_parameters(base, case_dir, cmt, expected, args.rtol)     # 2, 3
        bad += check_startup(case_dir, cmt)                                     # 8
        if targets and (case_dir / "config" / "output_spec.csv").is_file():
            bad += check_outputs(case_dir, targets)                             # 7
        return bad

    if args.expect_baseline:                                                    # 5
        bl = run_root / _case_name(args.case_pattern, args.baseline_index)
        bad = one(bl, {})
        if bad:
            failures[bl.name] = bad
    for i in range(start, end + 1):
        case_dir = run_root / _case_name(args.case_pattern, i)
        try:                                                                    # 2: the coupled edits too
            changes = coupled_allocation_changes(
                by_name, {(name, col): float(X[i - 1, j]) for j, (_f, name, col) in enumerate(keys)})
        except (ValueError, KeyError) as e:
            failures[case_dir.name] = [f"the design cannot be written: {e}"]
            continue
        bad = one(case_dir, {(by_name[name].file, name, col): v for (name, col), v in changes.items()})
        if bad:
            failures[case_dir.name] = bad

    n_checked = (end - start + 1) + (1 if args.expect_baseline else 0)
    if not failures:
        print(f"OK: {n_checked} case(s) validated: parameter folders, run files, bounds and run scripts match the design.")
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
