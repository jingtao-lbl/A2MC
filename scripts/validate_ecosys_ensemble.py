#!/usr/bin/env python3
"""Validate a materialized ecosys ensemble before submission: decks, sampled values, untouched files, bounds, baseline, run scripts and output switches.

visibility: public

The ecosys member of the per-model ensemble validators (`scripts/validate_ecosim_ensemble.py`,
`scripts/validate_pflotran_ensemble.py`, `scripts/validate_ats_ensemble.py`,
`scripts/validate_dvmdostem_ensemble.py`). `scripts/validate_model_ensemble.py`, the check shared by
every model, reads each sampled value back through the backend; this adds what only a reader of
the model's own files can check. A case is a DECK: the runscript and every file it names, which
the model reads BY POSITION, with each sampled value written into the file its id addresses: a
plant-type file (`<name>_<slot>`), the site file (`<name>`) or soil files (`<name>_<file>_L<a>[-<b>][_x]`,
a trailing `_x` a factor on the base value), resolved by the backend's own `resolve_address`, the
parser its writer uses (`models/ecosys/backend.py`); and a `submit.sh`.

WHAT IT CHECKS
--------------
Once, on the base deck:
  0. ADDRESSES    every sampled id resolves in the base deck, the way the writer resolves it; no two
                  ids write one value; a factor scales no negative base value (the soil file's
                  "unknown" sentinel); and, for a plant id, no later scene's plant-management file
                  gives that slot another plant-type file, where the value would not hold.
  4. BOUNDS       every sampled value lies inside its row's bounds.
Per case:
  1. STRUCTURE    the case holds every file of the base deck, the runscript, every file the
                  runscript names and every plant-type and planting file its plant-management
                  files name, and `submit.sh`.
  2. VALUES       every sampled value in the case's file equals the matrix cell, or for a factor the
                  base value times the cell, to a relative tolerance (`--rtol`, default 1e-6: the
                  writer prints 7 significant digits).
  3. NOTHING ELSE every other file is byte-identical to the base; a sampled file has the base's number
                  of lines, every line that holds no sampled value unchanged, and every value that is
                  not sampled holding the base's text. A value added or moved would shift what the
                  model reads.
  5. BASELINE     with `--expect-baseline`, the baseline case exists and holds the base's values.
  6. RUN          `submit.sh` runs the configured binary, with the runscript on standard input and
                  the stack unlimited (the binary dies at start without it).
  7. OUTPUT       with `--targets-file`, every target's tape is switched on in the last scene's
                  output control and its column's slot is YES in the control file it names, its cell
                  is in the grid, and its year is a scene year.

What makes each FAIL is the negation of its line above. Exit 0 all clean; 1 at least one case or
check failed; 2 an input is missing or the matrix does not fit the list.

Usage (source the case's site config first, from the repository root):
    python scripts/validate_ecosys_ensemble.py [--expect-baseline] [--targets-file FILE]
        [--start N --end M] [--case-pattern P] [--run-root DIR]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from models.ecosys.backend import address_values, resolve_address  # noqa: E402
from models.ecosys.deck import parse_runscript, plant_slots  # noqa: E402
from models.ecosys.output_parser import registry, tape_name  # noqa: E402
from models.ecosys.parameter_parser import EcosysParameterParser  # noqa: E402
from scripts.create_adapter_parameter_sample import parse_pft_param_list  # noqa: E402

SKIP = re.compile(r"(^outputs$|\.log$|^slurm_|^job_id\.txt$|^A2MC_(STARTED|COMPLETED|FAILED)$)")


def _case_name(pattern: str, n) -> str:
    return pattern.replace("{N}", str(n)).replace("{n}", str(n))


def _close(a: float, b: float, rtol: float) -> bool:
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


def deck_files(deck: Path) -> list:
    """The files of a deck, as names relative to it, without outputs and run records."""
    return sorted(str(p.relative_to(deck)) for p in deck.rglob("*")
                  if p.is_file() and not any(SKIP.search(part) for part in p.relative_to(deck).parts))


def named_files(deck: Path, runscript: str) -> list:
    """Every file the runscript names, and the plant-type and planting files of its plant-management files."""
    rs = parse_runscript(deck, runscript)
    names = [rs.site, rs.topography]
    for s in rs.scenes:
        names += [s.weather, s.options, s.soil_management, s.plant_management] + list(s.outputs)
        if s.plant_management.upper() != "NO" and (deck / s.plant_management).is_file():
            lines = [ln for ln in (deck / s.plant_management).read_text().replace("\r", "").split("\n") if ln.strip()]
            i = 0
            while i < len(lines):
                ns = int(lines[i].replace(",", " ").split()[4])
                if ns > 0:
                    names += lines[i + 1].replace(",", " ").split()[:2 * ns]
                i += 2 if ns > 0 else 1
    return sorted({n for n in names if n and n.upper() != "NO"})


def slot_files(base: Path, runscript: str, ids: list) -> tuple:
    """({id: Address}, [problems]) for check 0: every id resolved the way the writer resolves it
    (`models.ecosys.backend.resolve_address`), and a plant id's slot reading one file in every scene.
    An id that does not resolve is missing from the dict; a later-scene conflict keeps it."""
    rs = parse_runscript(base, runscript)
    out, bad = {}, []
    for cid in ids:
        try:
            a = resolve_address(base, cid, runscript)
        except (KeyError, ValueError) as e:
            bad.append(f"{cid}: {e}")
            continue
        if a.kind == "plant_type":
            slot, f = int(cid.rsplit("_", 1)[1]), a.targets[0].file
            for k, s in enumerate(rs.scenes[1:], start=2):
                other = {cell: files[slot - 1] for cell, files in plant_slots(base, s.plant_management).items()
                         if len(files) >= slot}
                if other and set(other.values()) != {f}:
                    bad.append(f"{cid}: scene {k} ({s.plant_management}) gives slot {slot} {sorted(set(other.values()))}, "
                               f"not {f}, so the sampled value would not hold there")
                    break
        out[cid] = a
    return out, bad


def owner_problems(addresses: dict, base_vals: dict) -> list:
    """Check 0's other two refusals: two ids writing one value, and a factor over a negative base value."""
    owner, bad = {}, []
    for cid, a in addresses.items():
        for t, bv in zip(a.targets, base_vals[cid]):
            key = (t.file, t.field, t.layer)
            if key in owner:
                bad.append(f"{cid} and {owner[key]} both write {t.key} of {t.file}")
            owner[key] = cid
            if a.multiplier and bv < 0:
                bad.append(f"{cid}: a factor over {t.key} of {t.file}, which holds {bv:g}, the 'unknown' sentinel")
    return bad


def expected_values(names: list, addresses: dict, base_vals: dict, row=None) -> dict:
    """{(file, field, layer): value} a case must hold: the matrix row's cell, or for a factor the base
    value times it; with no row, the base values (the baseline case)."""
    out = {}
    for j, cid in enumerate(names):
        a = addresses[cid]
        for t, bv in zip(a.targets, base_vals[cid]):
            if row is None:
                v = bv
            else:
                v = float(row[j]) * bv if a.multiplier else float(row[j])
            out[(t.file, t.field, t.layer)] = v
    return out


def compare_case(base: Path, case: Path, runscript: str, expected: dict, sampled_kinds: dict, rtol: float) -> list:
    """Checks 1 to 3 for one case: `expected` maps (file, field, layer) to the value the design gives,
    and `sampled_kinds` maps each file holding a sampled value to its kind (plant_type, site, soil)."""
    bad = []
    for rel in named_files(base, runscript) + [runscript, "submit.sh"]:
        if not (case / rel).is_file():
            bad.append(f"{rel} is missing")
    for rel in deck_files(base):
        cf, bf = case / rel, base / rel
        if not cf.is_file():
            if f"{rel} is missing" not in bad:
                bad.append(f"{rel} is missing")
            continue
        if rel not in sampled_kinds:
            if cf.read_bytes() != bf.read_bytes():
                bad.append(f"{rel} differs from the base and the list samples nothing in it")
            continue
        kind = sampled_kinds[rel]
        b = EcosysParameterParser().parse(bf, kind=kind)
        c = EcosysParameterParser().parse(cf, kind=kind)
        if [(p.name, len(p.tokens)) for p in b.values()] != [(p.name, len(p.tokens)) for p in c.values()]:
            bad.append(f"{rel}: its fields or their value counts differ from the base; the model reads it by position")
            continue
        bl = bf.read_text().replace("\r", "").split("\n")
        cl = cf.read_text().replace("\r", "").split("\n")
        if len(bl) != len(cl):
            bad.append(f"{rel}: {len(cl)} lines against the base's {len(bl)}")
            continue
        sampled_lines = {c[name].tokens[(layer or 1) - 1].line for (f, name, layer) in expected if f == rel}
        for i, (x, y) in enumerate(zip(bl, cl)):
            if i not in sampled_lines and x != y:
                bad.append(f"{rel} line {i + 1} differs from the base and holds no sampled value")
                break
        for name, p in c.items():
            unsampled_differs = False
            for j, tok in enumerate(p.tokens):
                layer = j + 1 if p.per_layer else None
                key = (rel, name, layer)
                if key in expected:
                    lab = "" if layer is None else f" layer {layer}"
                    if not _close(p.values[j], expected[key], rtol):
                        bad.append(f"{rel} {name}{lab}: case holds {p.values[j]!r}, the design says {expected[key]!r}")
                elif tok.text != b[name].tokens[j].text:
                    unsampled_differs = True
            if unsampled_differs:
                bad.append(f"{rel} {name}: {[t.text for t in p.tokens]} differs from the base's "
                           f"{[t.text for t in b[name].tokens]} where the list does not sample it")
    return bad


def check_submit(case: Path, binary: str, runscript: str) -> list:
    """Check 6 for one case."""
    sh = case / "submit.sh"
    if not sh.is_file():
        return []
    code = "\n".join(l for l in sh.read_text().split("\n") if not l.lstrip().startswith("#"))
    bad = []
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
    elif not re.search(r"<\s*" + re.escape(runscript) + r"(\s|$)", runs[0]):
        bad.append(f"submit.sh does not give the binary the runscript {runscript} on standard input")
    if not re.search(r"^\s*ulimit -s unlimited", code, re.M):
        bad.append("submit.sh does not set ulimit -s unlimited; the binary dies at start without it")
    return bad


def check_outputs(case: Path, runscript: str, targets: list) -> list:
    """Check 7: the column each target reads will be written for its cell and year."""
    reg = registry()
    rs = parse_runscript(case, runscript)
    years = {s.year for s in rs.scenes if s.year is not None}
    last = rs.scenes[-1]
    bad = []
    for t in targets:
        tape = t.get("tape")
        if tape not in reg["tapes"]:
            bad.append(f"target {t['name']}: tape {tape!r} is not in the output registry")
            continue
        tp = reg["tapes"][tape]
        entry = int(tp["runscript_output_control_entry"])
        ctl = last.outputs[entry - 1]
        if ctl.upper() == "NO":
            bad.append(f"target {t['name']}: the last scene switches off output-control entry {entry} ({tape})")
            continue
        flags = (case / ctl).read_text().replace("\r", "").split("\n")[2:102] if (case / ctl).is_file() else []
        by_name = {c["name"]: int(c["slot"]) for c in tp["columns"]}
        for var in (t["variable"] if isinstance(t["variable"], (list, tuple)) else [t["variable"]]):
            if var not in by_name:
                bad.append(f"target {t['name']}: {var} is not a column of {tape}")
            elif len(flags) < by_name[var] or not flags[by_name[var] - 1].strip().upper().startswith("YES"):
                bad.append(f"target {t['name']}: {var} (slot {by_name[var]}) is not switched on in control file '{ctl}'")
        cell = t.get("cell")
        if cell is not None and tuple(int(x) for x in cell) not in rs.cells:
            bad.append(f"target {t['name']}: cell {list(cell)} is not in the grid {[list(c) for c in rs.cells]}")
        if t.get("year") is not None and int(t["year"]) not in years:
            bad.append(f"target {t['name']}: year {t['year']} is not a scene year of the runscript")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    env = os.environ.get
    ap.add_argument("--param-list", default=env("A2MC_PARAM_LIST_FILE"))
    ap.add_argument("--matrix", default=env("A2MC_ENSEMBLE_MATRIX_FILE"))
    ap.add_argument("--run-root", default=env("A2MC_OUTPUT_DIR"))
    ap.add_argument("--base-param", default=env("A2MC_BASE_PARAM_FILE"), help="the base deck directory")
    ap.add_argument("--case-pattern", default=env("A2MC_CASE_NAME_PATTERN"))
    ap.add_argument("--runscript", default=env("A2MC_ECOSYS_RUNSCRIPT"), help="the runscript's name in the deck")
    ap.add_argument("--binary", default=None, help="default: the site config's binary (A2MC_MODEL_BINARY)")
    ap.add_argument("--targets-file", default=None, help="the case's targets.yaml, for check 7")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=0, help="0 = every row of the matrix")
    ap.add_argument("--baseline-index", default="0")
    ap.add_argument("--expect-baseline", action="store_true")
    ap.add_argument("--rtol", type=float, default=1e-6)
    ap.add_argument("--max-report", type=int, default=12)
    args = ap.parse_args(argv)

    for name, val in (("--param-list", args.param_list), ("--matrix", args.matrix), ("--run-root", args.run_root),
                      ("--base-param", args.base_param), ("--case-pattern", args.case_pattern),
                      ("--runscript", args.runscript)):
        if not val:
            print(f"ERROR: {name} not set (source the site config first)", file=sys.stderr)
            return 2
    base, run_root = Path(args.base_param), Path(args.run_root)
    if not (base / args.runscript).is_file():
        print(f"ERROR: the base deck {base} holds no runscript {args.runscript}", file=sys.stderr)
        return 2
    binary = args.binary
    if binary is None:
        from models.registry import concept_from_env
        binary = concept_from_env("ecosys", "BINARY") or ""

    names, lo, hi = parse_pft_param_list(args.param_list)[:3]
    X = np.loadtxt(args.matrix)
    X = X.reshape(1, -1) if X.ndim == 1 else X
    if X.shape[1] != len(names):
        print(f"ERROR: matrix has {X.shape[1]} columns, the list has {len(names)} rows", file=sys.stderr)
        return 2
    addresses, slot_bad = slot_files(base, args.runscript, names)                # 0
    if slot_bad and len(addresses) < len(names):
        print(f"ERROR: {len(names) - len(addresses)} list row(s) address nothing in the base deck: "
              f"{slot_bad[:3]}", file=sys.stderr)
        return 2
    base_vals = {cid: address_values(base, a) for cid, a in addresses.items()}
    owners = owner_problems(addresses, base_vals)
    if owners:
        print(f"ERROR: the list's rows cannot be written as designed: {owners[:3]}", file=sys.stderr)
        return 2
    sampled_kinds = {t.file: t.kind for a in addresses.values() for t in a.targets}

    targets = []
    if args.targets_file:
        from tools.ecosys_evaluate_case import targets_from_yaml
        targets = targets_from_yaml(args.targets_file)

    start = max(1, args.start)
    end = min(args.end if args.end > 0 else X.shape[0], X.shape[0])
    print(f"Run root:    {run_root}")
    print(f"Base deck:   {base} ({len(deck_files(base))} files, runscript {args.runscript})")
    kinds = sorted(set(sampled_kinds.values()))
    print(f"Param list:  {len(names)} rows in {len(sampled_kinds)} file(s) ({', '.join(kinds)})  |  matrix {X.shape[0]} x {X.shape[1]}")
    print(f"Validating:  cases {start}..{end}" + (f" + baseline (case {args.baseline_index})" if args.expect_baseline else "")
          + (f"  |  {len(targets)} target(s) checked against the output switches" if targets else ""))

    failures = {}
    if slot_bad:
        failures["slots"] = slot_bad
    for j, (n, a, b) in enumerate(zip(names, lo, hi)):                          # 4
        col = X[start - 1:end, j]
        if col.size and (col.min() < a - 1e-12 * max(1.0, abs(a)) or col.max() > b + 1e-12 * max(1.0, abs(b))):
            failures.setdefault("bounds", []).append(f"{n}: sampled [{col.min():.6g}, {col.max():.6g}] outside [{a}, {b}]")

    def one(case_dir: Path, expected: dict) -> list:
        if not case_dir.is_dir():
            return ["the case directory does not exist"]
        bad = compare_case(base, case_dir, args.runscript, expected, sampled_kinds, args.rtol)   # 1, 2, 3
        bad += check_submit(case_dir, binary, args.runscript)                                     # 6
        if targets:
            bad += check_outputs(case_dir, args.runscript, targets)                               # 7
        return bad

    if args.expect_baseline:                                                    # 5
        bl = run_root / _case_name(args.case_pattern, args.baseline_index)
        bad = one(bl, expected_values(names, addresses, base_vals))
        if bad:
            failures[bl.name] = bad
    for i in range(start, end + 1):
        case_dir = run_root / _case_name(args.case_pattern, i)
        bad = one(case_dir, expected_values(names, addresses, base_vals, X[i - 1]))
        if bad:
            failures[case_dir.name] = bad

    n_checked = (end - start + 1) + (1 if args.expect_baseline else 0)
    if not failures:
        print(f"OK: {n_checked} case(s) validated: decks, sampled values, untouched files, bounds and run scripts match the design.")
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
