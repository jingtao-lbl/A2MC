#!/usr/bin/env python
"""Generate a provisional parameter list, with bounds set around each baseline, for any onboarded model.

The curated seed carries relationships, not ranges, and it names each parameter once. A
parameter list needs one row per entry the model's writer can address (a plant type, a mineral,
a soil layer, a deck address), each with a baseline and a [lower, upper] range to sample. This
script writes that first list so a Phase 0 ensemble can be designed, in the columns the adapter
sampler reads.

Two columns hold a value, and they are different things:

  * ``baseline``: the value the case's calibration starts from, read from the case's own base
    parameter files. The bounds are set around it, so it lies inside them.
  * ``default``: the model's own value, from the model's default parameter file, the same for
    every site. It is for reference and may lie outside the bounds. It is filled only when the
    model's default file is given with ``--default-file``; a site's base file is not that file.

  * parameters: the ``parameters:`` block of ``models/<model>/curated_seed.yaml``.
  * rows and baselines: asked of the model's backend, one seed parameter at a time
    (``ModelBackend.list_rows_for_seed_parameter``). The backend knows how its parser keys the
    file and what its writer accepts; this script knows neither. Every parameter surface the
    model has is read when its base file is supplied.
  * bounds: baseline +/- ``--frac`` x |baseline|, clamped to [0, 1] for the names and categories
    the model's spec declares as fractions and to >= 0 unless the spec declares the name signed.
    A value the backend marks as a logarithm gets baseline +/- 1, a decade each way. A row in
    multiplier mode samples a factor whose baseline is 1, and gets 1 +/- ``--frac``.
  * a seed parameter with no row (not in the supplied files, not calibratable, no writer rule)
    and a row whose baseline is zero (so it anchors no range) are NOT written as rows. Each is
    listed, with the reason, in the file's comment header and on the terminal. No range is
    invented.

Before it exits, the script reads its own output back with the adapter sampler's list parser
(``scripts/create_adapter_parameter_sample.py``) and fails when the parser does not return every
row it wrote.

**These bounds are provisional**, anchored only to the baseline value, and each row's
``bound_source`` says so. Refine each from literature before a production ensemble (the
``literature-review`` skill, parameter-bounds mode), then check the list with
``tools/check_param_list_against_base.py``.

Usage:
    python scripts/model_generate_bounds.py --model <model> \\
        [--seed models/<model>/curated_seed.yaml] \\
        [--pft-file <primary base file>] [--secondary-param <file>] \\
        [--tertiary-base <file>] [--quaternary-base <file>] \\
        [--default-file <the model's default primary file>] \\
        [--groups 1,2] [--frac 0.5] [--out <list.csv>]

Each base file defaults to the variable a sourced site config sets (A2MC_BASE_PARAM_FILE,
A2MC_SECONDARY_PARAM_FILE, A2MC_BASE_PARAM_FILE_3, A2MC_BASE_PARAM_FILE_4); with none set, the
primary falls back to the model's registered dataset. ``--groups`` restricts the grouping axis
(plant types for EcoSIM, regions for ATS, sub-addresses for PFLOTRAN). ``--out`` defaults to
``models/<model>/reference_bounds/<model>_param_list.csv``.

Exit status: 0 when at least one row was written and read back, 1 otherwise, 2 when the model is
not onboarded.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import csv
import importlib
import os
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent

COLUMNS = ["name", "pft", "surface", "mode", "category", "description", "units", "default",
           "baseline", "lower_bound", "upper_bound", "scale", "bound_source"]
SURFACE_ENV = {"primary": "A2MC_BASE_PARAM_FILE", "tertiary": "A2MC_BASE_PARAM_FILE_3",
               "quaternary": "A2MC_BASE_PARAM_FILE_4"}


def _bounds(name, category, default, frac, frac_params, frac_categories, signed_params):
    """Provisional (lower, upper, no_range) around a value, the row's baseline.

    ``no_range`` is True when the value is absent or zero, which anchors no range.
    """
    if default is None:
        return (0.0, 1.0, True)
    d = float(default)
    if d == 0.0:
        return (0.0, 1.0, True)
    span = frac * abs(d)
    lo, hi = d - span, d + span
    is_fraction = name in frac_params or category in frac_categories
    if is_fraction:
        lo, hi = max(0.0, lo), min(1.0, hi) if d <= 1.0 else hi
    elif name not in signed_params and d > 0:
        lo = max(0.0, lo)
    return (lo, hi, False)


def _resolve_dataset(model: str, registry):
    """Return the model's canonical (or first) registered dataset, or None."""
    versions = registry.list_datasets(model).get(model, [])
    if not versions:
        return None
    canonical = None
    for v in versions:
        ds = registry.get_dataset(model, v)
        if getattr(ds, "canonical", False):
            canonical = ds
            break
    return canonical or registry.get_dataset(model, versions[0])


def _abs(path) -> Path:
    """Resolve a (possibly repo-relative) path against the repo root."""
    p = Path(path)
    return p if p.is_absolute() else (REPO / p)


def canonical_id(name: str, pft: str) -> str:
    """The id the sampler and the writers use for a row: ``name_pft``, or ``name`` with no group."""
    return f"{name}_{pft}" if str(pft).strip() else name


def build_rows(backend, seed_params, files, groups, frac, default_files=None):
    """(rows, omitted, no_range) for one model.

    ``rows`` are dicts keyed by ``COLUMNS``. ``omitted`` is [(seed name, reason)] for a seed
    parameter the backend offers no row for; ``no_range`` is [(canonical id, reason)] for a row
    whose baseline anchors no range. ``default_files`` maps a surface to the model's default
    file for it; where one is given and holds the row, the row's ``default`` is read from it.
    """
    default_files = default_files or {}
    spec = backend.spec
    frac_params = set(spec.fraction_param_names)
    frac_categories = set(spec.fraction_categories)
    signed_params = set(spec.signed_param_names)
    pct = int(round(frac * 100))
    rows, omitted, no_range = [], [], []
    for seed_name, meta in sorted(seed_params.items()):
        category = (meta or {}).get("category", "other")
        try:
            entries = backend.list_rows_for_seed_parameter(seed_name, meta, files, groups)
        except LookupError as e:
            omitted.append((seed_name, str(e)))
            continue
        for e in entries:
            cid = canonical_id(e["name"], e.get("pft", ""))
            baseline = e.get("value")
            surface = e.get("surface", "primary")
            mode = e.get("mode", "absolute")
            default = ""
            if mode != "multiplier" and surface in default_files:
                try:
                    default = f"{backend.read_list_value(default_files[surface], cid, surface):.10g}"
                except (KeyError, ValueError):
                    default = ""        # the model's default file does not hold this row
            if mode == "multiplier":
                lo, hi, how = 1.0 - frac, 1.0 + frac, f"a factor of 1 +/-{pct}%"
                baseline = 1.0
            elif baseline is None or float(baseline) == 0.0:
                no_range.append((cid, "its baseline is zero or absent, which anchors no range"))
                continue
            elif e.get("value_space") == "log10":
                lo, hi, how = float(baseline) - 1.0, float(baseline) + 1.0, "baseline +/-1 log10 unit"
            else:
                is_frac = bool({seed_name, e["name"]} & frac_params)
                is_signed = bool({seed_name, e["name"]} & signed_params)
                lo, hi, _ = _bounds(seed_name, category, baseline, frac,
                                    {seed_name} if is_frac else set(), frac_categories,
                                    {seed_name} if is_signed else set())
                how = f"baseline +/-{pct}%"
            if not lo < hi:
                no_range.append((cid, f"its provisional range is empty ({lo:g} to {hi:g})"))
                continue
            rows.append({
                "name": e["name"], "pft": e.get("pft", ""), "surface": surface,
                "mode": mode, "category": category,
                "description": e.get("description", ""), "units": e.get("units", ""),
                "default": default, "baseline": f"{float(baseline):.10g}",
                "lower_bound": f"{lo:.10g}", "upper_bound": f"{hi:.10g}", "scale": "linear",
                "bound_source": f"provisional: {how} by scripts/model_generate_bounds.py; "
                                "not literature-refined",
            })
    return rows, omitted, no_range


def write_list(out_path: Path, display_name: str, model: str, files, rows, omitted, no_range):
    """Write the list, its comment header naming the base files and everything left out."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="") as f:
        f.write(f"# PROVISIONAL {display_name} parameter list: bounds set around each baseline, "
                "not literature-refined.\n")
        f.write("# baseline = the value in the base file(s) below, where this case's calibration "
                "starts; default = the model's own value, for reference.\n")
        f.write(f"# Generated by scripts/model_generate_bounds.py --model {model}.\n")
        for surface, path in files.items():
            f.write(f"# {surface} base file: {path}\n")
        f.write(f"# {len(rows)} rows. {len(omitted)} seed parameter(s) have no row and "
                f"{len(no_range)} row(s) anchor no range; each is listed here.\n")
        for name, why in omitted:
            f.write(f"#   no row: {name}: {why}\n")
        for cid, why in no_range:
            f.write(f"#   no range: {cid}: {why}\n")
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def read_back(out_path: Path, rows) -> str:
    """'' when the adapter sampler's parser returns every row written, else what went wrong."""
    sys.path.insert(0, str(REPO / "scripts"))
    from create_adapter_parameter_sample import parse_pft_param_list
    try:
        ids, _, _ = parse_pft_param_list(out_path)
    except Exception as e:  # the parser's own refusal is the finding
        return f"the adapter sampler's parser refused the list: {e}"
    wrote = [canonical_id(r["name"], r["pft"]) for r in rows]
    if ids != wrote:
        return (f"the adapter sampler's parser returned {len(ids)} ids for {len(wrote)} rows "
                f"written; first difference: "
                f"{next(((a, b) for a, b in zip(ids, wrote) if a != b), (len(ids), len(wrote)))}")
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="onboarded model name (e.g. ecosim)")
    ap.add_argument("--seed", default=None, help="curated seed YAML (default: models/<model>/curated_seed.yaml)")
    ap.add_argument("--pft-file", "--base-param", dest="pft_file", default=None,
                    help="primary base file (default: $A2MC_BASE_PARAM_FILE, else the model's "
                         "registered dataset parameter_file)")
    ap.add_argument("--secondary-param", default=None,
                    help="secondary surface base file (default: $A2MC_SECONDARY_PARAM_FILE)")
    ap.add_argument("--tertiary-base", default=None,
                    help="tertiary surface base file (default: $A2MC_BASE_PARAM_FILE_3)")
    ap.add_argument("--quaternary-base", default=None,
                    help="quaternary surface base file (default: $A2MC_BASE_PARAM_FILE_4)")
    ap.add_argument("--default-file", default=None,
                    help="the MODEL's default primary parameter file; fills the `default` "
                         "column (default: the column is left blank)")
    ap.add_argument("--groups", default=None,
                    help="comma-separated values of the grouping axis to keep (default: all)")
    ap.add_argument("--frac", type=float, default=0.5, help="fractional half-width of the bound (default 0.5 = +/-50%%)")
    ap.add_argument("--out", default=None, help="output CSV (default: models/<model>/reference_bounds/<model>_param_list.csv)")
    args = ap.parse_args()

    sys.path.insert(0, str(REPO))
    try:
        from models import registry
    except Exception as e:  # pragma: no cover
        print(f"ERROR: cannot import model registry: {e}", file=sys.stderr)
        return 1
    # Importing the model package self-registers its backend + datasets.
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

    # ---- Resolve the base file of each surface ----
    files = {}
    primary = args.pft_file or os.environ.get(SURFACE_ENV["primary"])
    if not primary:
        ds = _resolve_dataset(args.model, registry)
        if ds is None or ds.parameter_file is None:
            print(f"ERROR: no primary base file: give --pft-file, or source a site config that "
                  f"sets A2MC_BASE_PARAM_FILE (model '{args.model}' has no dataset parameter_file "
                  f"to fall back on).", file=sys.stderr)
            return 1
        primary = ds.parameter_file
    files["primary"] = _abs(primary)
    secondary = args.secondary_param
    if not secondary:
        sys.path.insert(0, str(REPO / "scripts"))
        from create_adapter_parameter_sample import secondary_base_default
        secondary, _ = secondary_base_default()
    if secondary:
        files["secondary"] = _abs(secondary)
    for surface, given in (("tertiary", args.tertiary_base), ("quaternary", args.quaternary_base)):
        path = given or os.environ.get(SURFACE_ENV[surface])
        if path:
            files[surface] = _abs(path)
    for surface, path in files.items():
        if not path.exists():
            print(f"ERROR: {surface} base file not found: {path}", file=sys.stderr)
            return 1

    seed_path = _abs(args.seed) if args.seed else (REPO / "models" / args.model / "curated_seed.yaml")
    if not seed_path.exists():
        print(f"ERROR: seed not found: {seed_path}", file=sys.stderr)
        return 1
    seed_params = yaml.safe_load(open(seed_path)).get("parameters", {})
    if not seed_params:
        print(f"ERROR: seed has no 'parameters:' block: {seed_path}", file=sys.stderr)
        return 1
    out_path = _abs(args.out) if args.out else (
        REPO / "models" / args.model / "reference_bounds" / f"{args.model}_param_list.csv"
    )
    groups = [g.strip() for g in args.groups.split(",") if g.strip()] if args.groups else None

    default_files = {}
    if args.default_file:
        default_files["primary"] = _abs(args.default_file)
        if not default_files["primary"].exists():
            print(f"ERROR: model default file not found: {default_files['primary']}", file=sys.stderr)
            return 1
    rows, omitted, no_range = build_rows(backend, seed_params, files, groups, args.frac,
                                         default_files)
    for name, why in omitted:
        print(f"  no row: {name}: {why}")
    for cid, why in no_range:
        print(f"  no range: {cid}: {why}")
    if not rows:
        print(f"ERROR: no row could be written for model '{args.model}' from "
              f"{', '.join(str(p) for p in files.values())}; nothing written.", file=sys.stderr)
        return 1
    write_list(out_path, spec.display_name, args.model, files, rows, omitted, no_range)
    problem = read_back(out_path, rows)
    if problem:
        print(f"ERROR: {out_path}: {problem}", file=sys.stderr)
        return 1
    print(f"wrote {len(rows)} rows from {len(seed_params)} seed parameters -> {out_path}")
    print(f"  {len(omitted)} seed parameter(s) with no row, {len(no_range)} row(s) with no range; "
          f"each is listed above and in the file's header.")
    print("  every bound is provisional: refine from literature, then run "
          "tools/check_param_list_against_base.py on the list.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
