#!/usr/bin/env python
"""Generic model-dispatched smoke-ensemble runner.

A MODEL WITH ITS OWN SMOKE SCRIPT IS RUN THROUGH IT. `--model pflotran` runs
`scripts/run_pflotran_smoke_ensemble.py` and `--model ats` runs `scripts/run_ats_smoke_ensemble.py`,
with the remaining arguments handed over as given (see `own_smoke_script`, which finds such a
script by its file, so a new model's needs no table entry). Those two address a
parameter by a name or a deck path, which the corner step below cannot write, and each shortens
the run with its own deck card. They share this file's `run_corner_smoke`. Any other model,
EcoSIM included, takes the generic path described next; `scripts/run_ecosim_smoke_ensemble.py`
is EcoSIM's original, with its own fixed inputs, and is not run from here.

The model-agnostic distillation of `scripts/run_ecosim_smoke_ensemble.py` (the
EcoSIM exemplar, left UNTOUCHED). Stages + submits a tiny 2-case ensemble at the
provisional-bounds corners (lo / hi) for ANY onboarded model, dispatching every
model-specific action through the active `ModelBackend`/`ModelSpec` — never
through hardcoded EcoSIM paths or the EcoSIM namelist edit. Additive per
docs/38 §3 (roadmap L3): a NEW file beside the FATES-shaped originals; nothing
FATES-shaped is rewritten.

The generic path: the input↔binary compat gate on the base file, then `run_corner_smoke`, the
path a model's own smoke script takes: the corners of every row, at the row's own grouping-axis
slot and surface, written by `scripts/materialize_adapter_ensemble.py` into cases
`smoke_case1` (every lower bound) and `smoke_case2` (every upper bound), read back by
`scripts/validate_model_ensemble.py`, then submitted by the backend.

What is NOT hardcoded here (read from config/env — the merged sourced environment
dict — or dispatched through the spec):
  * the model binary + base namelist absolute paths      -> the backend reads its
    own model-specific `config` keys (A2MC_<MODEL>_BINARY, …) out of the env dict.
  * the base parameter file                              -> `A2MC_BASE_PARAM_FILE`.
  * the model source checkout (for the compat scan)      -> `A2MC_MODEL_PATH`.
  * the input↔binary compat contract                     -> `spec.input_reader_sources`
    + `spec.input_read_pattern` (empty => the gate is a graceful no-op).
  * the run-length control                               -> MODEL-SPECIFIC. `spec.
    run_length_control_label` only NAMES it (e.g. EcoSIM "forc_periods"); the actual
    edit belongs in the backend/config, NOT in this generic runner, so this runner
    performs no run-length surgery.

Config contract (the merged machine+site sourced environment, plus CLI overrides):
    A2MC_BASE_PARAM_FILE   base parameter file to perturb + stage        (required)
    A2MC_MODEL_PATH        model source-tree root, for the compat scan   (optional)
    A2MC_OUTPUT_DIR        ensemble run root                             (set from --run-root)
    A2MC_DRY_RUN           truthy => stage but do not sbatch             (set from --dry-run)
    <all other A2MC_* keys> passed through to the backend untouched

Usage (from repo root, a2mc_env python):
    python scripts/run_smoke_ensemble.py --model ecosim \
        --run-root /path/to/smoke_runs \
        --param-list models/ecosim/reference_bounds/ecosim_biocon_param_list.csv \
        [--dry-run] [--force]

Exit 0 on success (submitted, or dry-run staged + compat OK); 2 if the pre-submit
compat gate fires without --force (nothing staged or submitted); 1 on usage/IO, or when the
materializer or the read-back fails.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: Models whose smoke run is their own script. `--model <name>` hands the other arguments to it.
def own_smoke_script(model: str):
    """The module name of a model's own smoke script built on `run_corner_smoke`, or None.

    Derived from the files, so a newly onboarded model's script is found without a table to edit.
    EcoSIM's original (`run_ecosim_smoke_ensemble.py`) does not call `run_corner_smoke` and is not
    run from here."""
    name = f"run_{model}_smoke_ensemble"
    f = REPO / "scripts" / f"{name}.py"
    return name if model and re.fullmatch(r"[a-z0-9_]+", model) and f.is_file() \
        and "run_corner_smoke(" in f.read_text(errors="replace") else None


def model_scripts() -> dict:
    """{model: module name} for every model with its own smoke script, read from scripts/."""
    out = {}
    for f in sorted((REPO / "scripts").glob("run_*_smoke_ensemble.py")):
        model = f.name[len("run_"):-len("_smoke_ensemble.py")]
        if own_smoke_script(model):
            out[model] = f.stem
    return out
SMOKE_PATTERN = "smoke_case{N}"


def _truthy(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def _is_netcdf(path: Path) -> bool:
    """Sniff the CONTENT, not the suffix.

    Same check as `scripts/materialize_adapter_ensemble.py`. Suffix dispatch is the recurring
    first-model assumption in this kit: it was written when every model's input was NetCDF or
    JSON, and it treats the file NAME as the format. NetCDF classic and 64-bit start `CDF`,
    HDF5-backed NetCDF-4 starts with the HDF5 signature.
    """
    try:
        with Path(path).open("rb") as fh:
            head = fh.read(8)
    except OSError:
        return False
    return head[:3] == b"CDF" or head[:8] == b"\x89HDF\r\n\x1a\n"


def _input_file_vars(param_file: Path):
    """Variables PRESENT in the input parameter file, or None if the format has no flat var set.

    RETURNS None RATHER THAN RAISING for a format this cannot enumerate. A text input deck
    (PFLOTRAN's `pflotran.in`) has no flat variable namespace at all -- its parameters are cards
    addressed by block path -- so "which variables does this file provide" is not a question with
    an answer, and the honest result is "the gate does not apply here", not a crash.

    This was the 4th instance of the same first-model assumption already fixed in the materializer
    (NetCDF-only surface routing), the pre-submit validator (integer-PFT canonical-id regex), the
    Phase-2 CLI (Kougarok targets default) and the Y-matrix writer (`%.2f`). It had not bitten only
    because nothing had yet run this script for a text-deck model.
    """
    pf = Path(param_file)
    if _is_netcdf(pf):
        import netCDF4 as nc
        ds = nc.Dataset(pf)
        try:
            return set(ds.variables)
        finally:
            ds.close()
    try:
        import json
        obj = json.loads(pf.read_text())
    except (ValueError, OSError, UnicodeDecodeError):
        return None                     # not NetCDF, not JSON -> no flat variable set
    return set(obj) if isinstance(obj, dict) else set()


def _compat_missing(spec, checkout: Path | None, param_file: Path):
    """Generic pre-submit input↔binary compat gate, dispatched through the spec.

    Returns a sorted list of variables the built binary reads but the input file
    lacks, or None if the model declares no compat contract / no checkout given.
    """
    readers = getattr(spec, "input_reader_sources", ()) or ()
    pattern = getattr(spec, "input_read_pattern", "") or ""
    if not readers or not pattern:
        return None  # no source-read contract -> graceful no-op
    if checkout is None or not Path(checkout).is_dir():
        return None  # no checkout to scan; caller warns
    pat = re.compile(pattern)
    required: set[str] = set()
    for rel in readers:
        src = Path(checkout) / rel
        if src.exists():
            required |= set(pat.findall(src.read_text()))
    provided = _input_file_vars(param_file)
    if provided is None:
        return None                     # unenumerable format -> gate not applicable, see below
    return sorted(required - provided)


# =============================================================================================
# The corner ensemble a model's own smoke script runs (PFLOTRAN, ATS)
# =============================================================================================

def corner_matrix(param_list: Path):
    """(canonical ids, a 2 x P matrix): row 1 every parameter at its lower bound, row 2 at its upper."""
    import numpy as np
    sys.path.insert(0, str(REPO))
    from scripts.create_adapter_parameter_sample import parse_pft_param_list
    names, lower, upper = parse_pft_param_list(param_list)
    return list(names), np.vstack([np.asarray(lower, dtype=float), np.asarray(upper, dtype=float)])


def _script(name: str, argv: list, env: dict) -> int:
    import subprocess
    r = subprocess.run([sys.executable, str(REPO / "scripts" / name), *argv], env=env, cwd=str(REPO))
    return r.returncode


def run_corner_smoke(model: str, shorten=None, shorten_help: str = "", argv=None,
                     validator: str = "validate_model_ensemble.py", validator_argv=None) -> int:
    """Stage, check and submit a two-case ensemble at the corners of a parameter list.

    Through the scripts a round uses, so a smoke run tests them and not a copy: the corner matrix
    is written to `<run root>/smoke_matrix.txt`, `scripts/materialize_adapter_ensemble.py` writes
    the two cases, `scripts/validate_model_ensemble.py` reads every value back, and the model's
    backend submits. `shorten(case_dir, deck_name, value)` is the model's own edit of the run
    length, applied when `--run-length` is given; it returns the deck it edited and what it did,
    and that deck must be the one the case's submit script names, or nothing is submitted (a run
    length written to a file the model does not read leaves a full-length run that looks
    shortened). Without `--run-length` the deck's own length is kept, and the script says so.
    `--dry-run` stops before the submission.

    `validator` is the script under scripts/ that reads the cases back; the default is the one the
    file-based models share. A model whose case holds a FOLDER of parameter files has its own
    (DVM-DOS-TEM), and gives its arguments with `validator_argv(param_list, matrix, run_root, base,
    case_pattern)`.

    Exit 0 submitted or staged; 1 a missing input, or the materializer or validator failed.
    """
    import numpy as np
    ap = argparse.ArgumentParser(
        description=f"Submit a two-case {model} ensemble at the low and high corners of a "
                    f"parameter list, to test the backend against a live scheduler. Source the "
                    f"case's site config first.")
    env = os.environ.get
    ap.add_argument("--run-root", required=True, help="where the two case directories are written")
    ap.add_argument("--param-list", default=env("A2MC_PARAM_LIST_FILE"),
                    help="the parameter list whose bounds give the corners (default $A2MC_PARAM_LIST_FILE)")
    ap.add_argument("--base-param", default=env("A2MC_BASE_PARAM_FILE"),
                    help="the base deck (default $A2MC_BASE_PARAM_FILE)")
    ap.add_argument("--run-length", default=None, help=shorten_help or "not available for this model")
    ap.add_argument("--dry-run", action="store_true", help="stage and check the cases; submit nothing")
    a = ap.parse_args(argv)

    # The base is a file for most models and a FOLDER of parameter files for one (DVM-DOS-TEM).
    for label, val, ok in (("--param-list", a.param_list, lambda p: p.is_file()),
                           ("--base-param", a.base_param, lambda p: p.is_file() or p.is_dir())):
        if not val or not ok(Path(val)):
            print(f"ERROR: {label} is unset or does not exist: {val!r} (source the site config first)",
                  file=sys.stderr)
            return 1
    if a.run_length and shorten is None:
        print("ERROR: --run-length is not available for this model", file=sys.stderr)
        return 1
    run_root, base = Path(a.run_root), Path(a.base_param)
    run_root.mkdir(parents=True, exist_ok=True)
    names, X = corner_matrix(Path(a.param_list))
    matrix = run_root / "smoke_matrix.txt"
    np.savetxt(matrix, X)
    print(f"Model:       {model}")
    print(f"Corners:     {len(names)} parameters, case 1 = every lower bound, case 2 = every upper bound")
    print(f"Run root:    {run_root}")

    child = dict(os.environ)
    # The backends read these from the environment, whatever the options say: PFLOTRAN's
    # create_case finds the deck's static inputs beside $A2MC_BASE_PARAM_FILE.
    child.update(A2MC_MODEL=model, A2MC_OUTPUT_DIR=str(run_root), A2MC_CASE_NAME_PATTERN=SMOKE_PATTERN,
                 A2MC_BASE_PARAM_FILE=str(base), A2MC_PARAM_LIST_FILE=str(a.param_list),
                 A2MC_ENSEMBLE_MATRIX_FILE=str(matrix))
    common = ["--model", model, "--param-list", str(a.param_list), "--matrix", str(matrix),
              "--run-root", str(run_root), "--base-param", str(base), "--case-pattern", SMOKE_PATTERN]
    if _script("materialize_adapter_ensemble.py", common, child) != 0:
        print("ERROR: the materializer failed; nothing was submitted", file=sys.stderr)
        return 1
    check_argv = (validator_argv(str(a.param_list), str(matrix), str(run_root), str(base), SMOKE_PATTERN)
                  if validator_argv else common)
    if _script(validator, check_argv, child) != 0:
        print("ERROR: the cases do not match the corner matrix; nothing was submitted", file=sys.stderr)
        return 1

    case_dirs = [run_root / SMOKE_PATTERN.replace("{N}", str(i)) for i in (1, 2)]
    if a.run_length:
        for cd in case_dirs:
            deck, did = shorten(cd, base.name, a.run_length)
            submit = cd / "submit.sh"
            if Path(deck).name not in (submit.read_text() if submit.is_file() else ""):
                print(f"ERROR: {cd.name}: the run length was written to {Path(deck).name}, which "
                      f"submit.sh does not name; nothing was submitted", file=sys.stderr)
                return 1
            print(f"  {cd.name}: {Path(deck).name}: {did}")
    else:
        print("Run length:  the deck's own (no --run-length given): this is a full-length run")

    if a.dry_run:
        print(f"\ndry run: {len(case_dirs)} cases staged and checked, nothing submitted")
        return 0
    import importlib
    from models import registry
    importlib.import_module(f"models.{model}")
    ids = registry.get_model(model).submit_ensemble(case_dirs, child)
    print(f"\nsubmitted {len(ids)} cases: {ids}")
    print(f"monitor: python tools/model_ensemble_status.py --model {model} --run-root {run_root} "
          f"[--watch 60] [--failed]")
    return 0


def _own_script(argv: list):
    """(module name, the other arguments) when `--model` names a model with its own smoke script."""
    for i, tok in enumerate(argv):
        name = argv[i + 1] if tok == "--model" and i + 1 < len(argv) else (
            tok.split("=", 1)[1] if tok.startswith("--model=") else None)
        own = own_smoke_script(name) if name else None
        if own:
            rest = argv[:i] + argv[i + (2 if tok == "--model" else 1):]
            return own, rest
    return None, argv


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    own, rest = _own_script(argv)
    if own:
        sys.path.insert(0, str(REPO))
        import importlib
        return importlib.import_module(f"scripts.{own}").main(rest)

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="onboarded model name (e.g. ecosim)")
    ap.add_argument("--run-root", required=True, help="ensemble run root (per-case subdirs land here)")
    ap.add_argument("--param-list", required=True, help="param-list / bounds CSV (names + lo/hi columns)")
    ap.add_argument("--dry-run", action="store_true", help="stage cases but do not sbatch")
    ap.add_argument("--force", action="store_true", help="submit even if the input↔binary compat gate fires")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(REPO))
    import importlib
    from models import registry

    # --- Dispatch: resolve the backend + spec for --model (mirror model_preflight/model_ensemble_status)
    try:
        importlib.import_module(f"models.{args.model}")
    except ModuleNotFoundError:
        print(f"ERROR: model '{args.model}' is not onboarded (no models/{args.model}/ package).", file=sys.stderr)
        print("       A brand-new model needs the `onboard-model` skill first.", file=sys.stderr)
        return 2
    try:
        backend = registry.get_model(args.model)
    except Exception as e:
        print(f"ERROR: model '{args.model}' not onboarded: {e}", file=sys.stderr)
        return 2
    spec = backend.spec

    # --- Config: the merged sourced environment dict + CLI overrides (nothing hardcoded)
    cfg = dict(os.environ)
    run_root = Path(args.run_root)
    cfg["A2MC_OUTPUT_DIR"] = str(run_root)
    cfg["A2MC_DRY_RUN"] = "1" if args.dry_run else cfg.get("A2MC_DRY_RUN", "")

    base_param_file = cfg.get("A2MC_BASE_PARAM_FILE", "")
    if not base_param_file:
        print("ERROR: A2MC_BASE_PARAM_FILE is unset — source the machine+site config first "
              "(the base parameter file this runner perturbs).", file=sys.stderr)
        return 1
    base_param_file = Path(base_param_file)
    if not base_param_file.exists():
        print(f"ERROR: base parameter file not found: {base_param_file}", file=sys.stderr)
        return 1

    param_list = Path(args.param_list)
    if not param_list.exists():
        print(f"ERROR: param list not found: {param_list}", file=sys.stderr)
        return 1

    print(f"Model:        {spec.name} ({spec.display_name})")
    print(f"Run root:     {run_root}")
    print(f"Base params:  {base_param_file}")
    print(f"Param list:   {param_list}")
    if spec.run_length_control_label:
        print(f"Run length:   controlled by '{spec.run_length_control_label}' — MODEL-SPECIFIC; "
              f"applied by the backend/config, NOT by this generic runner.")

    # --- Pre-submit input↔binary compat gate (generic, spec-dispatched), on the base file the
    # corners are written from: a variable the binary reads and the base lacks is lacking in both.
    checkout = cfg.get("A2MC_MODEL_PATH") or None
    missing = _compat_missing(spec, Path(checkout) if checkout else None, base_param_file)
    if missing is None:
        # Three DIFFERENT reasons the gate can be inapplicable. Report the real one: until the
        # third branch existed, a text-deck model fell through to the checkout message and would
        # have been reported as "A2MC_MODEL_PATH not set" even with a perfectly good checkout.
        if not getattr(spec, "input_reader_sources", ()):
            print("  compat gate: n/a (model declares no input↔binary source-read contract)")
        elif checkout is None or not Path(checkout).is_dir():
            print("  compat gate: SKIPPED (A2MC_MODEL_PATH not set / not a directory — no checkout to scan)")
        else:
            print("  compat gate: n/a (the input file has no flat variable namespace — a text deck's "
                  "parameters are cards addressed by block path, so 'which variables does this file "
                  "provide' has no answer to compare against the binary's reads)")
    elif missing:
        print(f"  compat gate: FIRED — input file is missing {len(missing)} var(s) the binary reads "
              f"(older-input/newer-binary mismatch):")
        print(f"      {', '.join(missing)}")
        if not args.force:
            print("ABORT: nothing staged or submitted. Rebuild the binary at the input's commit, regenerate "
                  "the input with these vars, or re-run with --force to submit anyway.")
            return 2
        print("  --force set: submitting despite the compat mismatch.")
    else:
        print("  compat gate: OK — input file has every variable the binary reads.")

    # --- The two corners, through the scripts a round uses. Each row of the list is written at its
    # own grouping-axis slot and on its own surface (the materializer routes both), and every value
    # is read back before anything is submitted.
    corner_argv = ["--run-root", str(run_root), "--param-list", str(param_list),
                   "--base-param", str(base_param_file)] + (["--dry-run"] if args.dry_run else [])
    return run_corner_smoke(args.model, argv=corner_argv)


if __name__ == "__main__":
    raise SystemExit(main())
