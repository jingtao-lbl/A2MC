#!/usr/bin/env python
"""Validate a backend-dispatched calibration targets.yaml against a model's output registry.

The model-generic parallel of `tools/validate_targets_config.py` (which is FATES-shaped —
`PFT<id>_<var>` names + SZPF). An adapter model (EcoSIM, …) scores each case through its
ModelBackend and `tools/model_evaluate_case.py`, which is what builds the Phase 1 Y matrix
(`scripts/extract_flat_ensemble_targets.py`) its Phase 2 ranks from; each target names its history
`variable` + grouping-axis `pft` + a time `window`/`time`/`window_years` explicitly
(`tools/targets_loader.py` reads them onto `Target`). This validator catches the pitfalls BEFORE
an ensemble runs — every one of these silently drops, NaN-poisons or fails to score a target:

    G1  target has no `variable`                                        ERROR
    G2  `variable` not in the model's output registry (CDL)             ERROR (extraction KeyError)
    G3  `variable` is inactive-by-default AND not activated             ERROR (never on the tape)
        (activated = in spec.hist_activate, or, with --namelist, in that
        namelist's hist_fincl1, which the backend keeps when it stages a case)
    G4  no `pft` (grouping-axis slot) on a per-group variable           WARN  (collapses to col 0;
                                                                              not asked of a variable the
                                                                              registry says has no group axis)
    G5  no scalar `observed`, or one that is not a number (a template   ERROR (relative error needs it)
        placeholder such as `X.X`)
    G6  no `window`/`time`/`window_years`; or a malformed range         ERROR (empty/undefined reduce)
    G7  observed <= 0                                                   ERROR (relative metric ÷ ~0)
    G8  description flags a PLACEHOLDER observed value                  WARN  (not validated science)
    G9  `denominator` not in the model's output registry                ERROR (extraction KeyError,
                                                                                same class as G2)
    G10 `denominator` is inactive-by-default AND not activated          ERROR (never on the tape,
                                                                                same class as G3)
    G11 `reduce` needs a companion observed-series file                 ERROR (missing field, file
        (REDUCE_REQUIRES_SERIES_FILE) but it's absent/unreadable/                not found, or not a
        not a >=1-row two-column numeric table (or, for a `dated`               readable table)
        reduce in SERIES_FILE_FORMAT, has no `date,value` row)
    G12 `reduce` needs a companion series file AND uses the SENTINEL    ERROR (wrong `observed` value
        convention (REDUCE_SENTINEL_OBSERVED) but `observed` != the             silently mis-scores —
        required sentinel                                                       see backend docstring)
    G13 `reduce` is explicitly set but is none of: this model's         ERROR (the model-agnostic
        MODEL_REDUCES, the shared ECOSYSTEM_REDUCES, or the generic             time-reduce branch in
        {last,mean,max} — AND the target has no `window`                       reduce_target() only
                                                                                  applies `reduce`
                                                                                  INSIDE the window
                                                                                  branch; without a
                                                                                  window it is SILENTLY
                                                                                  IGNORED and the last
                                                                                  time step is returned
                                                                                  regardless)
    G14 a name appears in BOTH `prescribed_initialization:` and      ERROR (the run is BUILT FROM it,
        `targets:`                                                          so scoring it rewards
                                                                            the input, not the model)
    G15 `site:` disagrees with the case directory the file lives in  WARN  (the file was seeded
                                                                            from another case and
                                                                            never re-headed; inert
                                                                            to scoring, but it
                                                                            misdescribes the case
                                                                            to every reader)
    G16 a `subtract` variable not in the model's output registry        ERROR (extraction KeyError,
                                                                                same class as G2)
    G17 a `subtract` variable is inactive-by-default AND not activated  ERROR (never on the tape,
                                                                                same class as G3)
    G18 `pfts` or `subtract` on a target whose `reduce` does not sum    ERROR (only the reduces in
        plant-type slots (`PFT_SUM_REDUCES`: sum_pft_peak,                     PFT_SUM_REDUCES read
        sum_pft_season_mean)                                                    them; any other reduce
                                                                                ignores them SILENTLY
                                                                                and scores the
                                                                                unrestricted sum).
        Not raised for `pfts` when the model's backend lists it in TARGET_FIELDS: that backend
        reads it on every reduce (DVM-DOS-TEM's select_group_series).
    G19 `pfts` is not a non-empty list of distinct positive integers    ERROR (they are 1-based
                                                                                plant-type slots)
    G20 `reduce` is set, the target HAS a `window`, and the keyword is  ERROR (reduce_target() looks
        none of: this model's MODEL_REDUCES, the shared                         a windowed keyword up
        ECOSYSTEM_REDUCES, or the generic {last,mean,max}                       in {last,mean,max} and
                                                                                raises KeyError, so
                                                                                every case fails to
                                                                                score; the windowed
                                                                                twin of G13)
    G21 `reduce: sum_pft_season_mean` without `window_years`, or        ERROR (a target matched to
        without `season_months: [first, last]` (months 1-12, in order)          a dated observation
                                                                                has no default; the
                                                                                backend raises on
                                                                                every case, so the
                                                                                ensemble runs and
                                                                                nothing scores)

Exit: 0 clean · 1 warnings only · 2 any error.

Usage:
    python tools/validate_model_targets.py --model ecosim \
        --targets use_cases/EcoSIM_BioCON/validation/targets.yaml \
        [--namelist <the case's base namelist, A2MC_<MODEL>_BASE_NAMELIST>]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Table-driven, not per-model branching (CLAUDE.md "keep generic"): a derived reduce
# that scores against a full companion series (PFLOTRAN's `outflow_flux`, the only
# member today) needs `target[<field>]` to resolve to a readable numeric table. A
# future adapter's own full-series reduce adds itself here without touching the
# checks below.
REDUCE_REQUIRES_SERIES_FILE = {
    "outflow_flux": "observed_series_file",
    "daily_series": "observed_series_file",     # ecosys (models/ecosys/backend.py, EcosysBackend.daily_series)
}

# How G11 reads each reduce's series file, as the reduce itself reads it: `numeric`, a whitespace
# table of numbers (`np.loadtxt`, PFLOTRAN's `outflow_flux`); `dated`, CSV rows `date,value[,censored]`
# with ISO dates (ecosys's `daily_series`), where a header or a blank value is skipped. A reduce not
# listed is `numeric`. Reading a dated file as numeric would refuse every correct target.
SERIES_FILE_FORMAT = {
    "daily_series": "dated",
}

# The SENTINEL CONVENTION (see `PFLOTRANBackend._reduce_outflow_flux`'s docstring):
# a reduce that returns `sentinel + <normalized error>` so it can share the generic
# `relative_error` outer aggregation must declare `observed` as exactly this value —
# any other `observed` silently changes what the recovered metric means, with no
# crash to flag it.
REDUCE_SENTINEL_OBSERVED = {
    "outflow_flux": 1.0,
    "daily_series": 1.0,
}


def dated_series_rows(path: Path) -> int:
    """The rows of a `date,value[,censored]` CSV that hold an ISO date and a number, as
    `EcosysBackend.daily_series` reads them (a header or a blank value is skipped)."""
    import csv
    import datetime as _dt
    n = 0
    with open(path, newline="") as fh:
        for row in csv.reader(fh):
            try:
                _dt.date.fromisoformat(row[0].strip())
                float(row[1])
            except (ValueError, IndexError):
                continue
            n += 1
    return n


def _resolve_registry(model: str):
    """(var set, {var: 'active'|'inactive'}) from the model's output registry.

    The registry is normally a CDL. It is NOT always: a model with no NetCDF
    history tape has some other authoritative output surface, and for that model
    the CDL parser below silently yields an EMPTY var set — which then reports
    every target as a nonexistent variable, i.e. a false failure that looks
    exactly like a real one. (Found on the PFLOTRAN onboarding, where the
    registry is the fixed-width `*-mas.dat` mass-balance tape.)

    So: if the dataset's `output_cdl` is not a `.cdl`, dispatch through the
    model's own `spec.output_parser_class`, which is the object that already
    knows how to inventory that surface. Model-generic — no per-model branch.
    Status is 'active' for every column such a parser returns, because a column
    present on a real tape is by definition active.
    """
    sys.path.insert(0, str(REPO))
    import importlib
    importlib.import_module(f"models.{model}")
    from models import registry
    # Find the model's ModelDataset (carries output_cdl); take the canonical/first.
    datasets = registry._DATASETS.get(model, {})
    if not datasets:
        raise SystemExit(f"model '{model}' has no registered dataset (no output_cdl to validate against)")
    ds = next(iter(datasets.values()))
    cdl = Path(getattr(ds, "output_cdl"))
    if not cdl.is_absolute():
        cdl = REPO / cdl
    if not cdl.exists():
        raise SystemExit(f"output registry not found: {cdl}")

    if cdl.suffix.lower() != ".cdl":
        parser_cls = getattr(registry.get_model(model).spec, "output_parser_class", None)
        if parser_cls is None:
            raise SystemExit(
                f"output registry {cdl.name} is not a CDL and model '{model}' "
                f"declares no output_parser_class to read it with"
            )
        variables = parser_cls().parse(cdl)
        varset = set(variables.keys())
        return varset, {v: "active" for v in varset}, cdl

    # NOTE: do NOT "simplify" this by routing every .cdl through the adapter's own parser.
    # The branch above returns `{k: "active"}` for everything, which is right for a model
    # whose declaration format carries no activation concept — and WRONG for a real CDL.
    # EcoSIM's registry marks 117 fields `:status = "inactive"`, and G3 (the inactive-output
    # check) is the only thing standing between a target and a variable the run never writes.
    # Sending EcoSIM down that path would silently kill G3 — the exact failure class this
    # validator exists to catch.
    text = cdl.read_text()
    # A field name may carry a domain prefix and therefore a '-' (ATS `surface-water_flux`).
    # The old `[A-Za-z0-9_]+` class silently matched NOTHING for such a name, so every ATS
    # target came back G2 "not in registry" the moment its registry became a real CDL.
    _VAR = r"^\s+(?:float|double|int)\s+([A-Za-z][A-Za-z0-9_\-]*)\("
    varset = set(re.findall(_VAR, text, re.M))
    # per-var status (from the :status attr the --from-source CDL emits; default 'active')
    status = {}
    cur = None
    for line in text.splitlines():
        m = re.match(_VAR, line)
        if m:
            cur = m.group(1); status.setdefault(cur, "active")
        elif cur:
            s = re.match(r'^\s+:status\s*=\s*"([^"]+)"', line)
            if s:
                status[cur] = s.group(1)
    return varset, status, cdl


def _observed_number(obs):
    """`observed` as a float, or None when it is not a number.

    A case template ships `observed: X.X` until the user fills it in; that is reported as G5
    rather than raised. A bool is not a number here, although Python would convert it."""
    if isinstance(obs, bool):
        return None
    try:
        return float(obs)
    except (TypeError, ValueError):
        return None


def namelist_history_fields(path: Path) -> set:
    """The field names a namelist lists in `hist_fincl1`, the h0 tape the scorer reads.

    A case activates an inactive-by-default output by naming it there, and the backend keeps that
    list when it stages a case (it only adds the spec's own fields that are missing). Continuation
    lines, which start with whitespace and a quoted name, belong to the key above them; text after
    `!` is a comment. `hist_fincl2` and later feed other tapes and are not counted.
    """
    names, inside = set(), False
    for raw in Path(path).read_text().splitlines():
        line = raw.split("!", 1)[0]
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$", line)
        if m:
            inside = m.group(1).lower() == "hist_fincl1"
            rest = m.group(2)
        elif inside and re.match(r"^\s+'", line):
            rest = line
        else:
            inside = inside and not line.strip().startswith(("/", "&"))
            continue
        if inside:
            names.update(re.findall(r"'([^']+)'", rest))
    return names


def _vars_without_group_axis(model: str, registry_file: Path) -> set:
    """The variables the model's own output registry says have NO grouping axis.

    For a model whose registry is read by its `spec.output_parser_class` and whose parsed
    variables say whether they are written per group (an `is_pft_specific` attribute), a
    whole-site variable needs no `pft` slot, and G4 must not ask for one. Empty for a CDL
    registry and for a parser that does not say: G4 then behaves as before.
    """
    if registry_file.suffix.lower() == ".cdl":
        return set()
    from models import registry
    parser_cls = getattr(registry.get_model(model).spec, "output_parser_class", None)
    if parser_cls is None:
        return set()
    return {name for name, v in parser_cls().parse(registry_file).items()
            if getattr(v, "is_pft_specific", None) is False}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True, help="onboarded model name (e.g. ecosim)")
    ap.add_argument("--targets", required=True, help="path to the calibration targets.yaml")
    ap.add_argument("--namelist", help="the case's base namelist (A2MC_<MODEL>_BASE_NAMELIST); the fields "
                                       "its hist_fincl1 lists count as activated for G3, G10 and G17")
    args = ap.parse_args()

    import yaml
    sys.path.insert(0, str(REPO))
    import importlib
    importlib.import_module(f"models.{args.model}")
    from models import registry
    backend = registry.get_model(args.model)
    spec = backend.spec
    activate = set(getattr(spec, "hist_activate", ()) or ())
    from_namelist = set()
    if args.namelist:
        if not Path(args.namelist).is_file():
            raise SystemExit(f"--namelist {args.namelist} is not a file")
        from_namelist = namelist_history_fields(Path(args.namelist)) - activate
        activate |= from_namelist
    where = f"spec.hist_activate" + (f" nor in {Path(args.namelist).name}'s hist_fincl1" if args.namelist else "")
    model_reduces = getattr(backend, "MODEL_REDUCES", frozenset())
    from tools.model_evaluate_case import ECOSYSTEM_REDUCES, PFT_SUM_REDUCES  # single sources, not re-listed here
    # ECOSYSTEM_REDUCES/MODEL_REDUCES dispatch unconditionally (before the window
    # check) so they don't need a `window` to have effect. The three generic literal
    # keywords ("last"/"mean"/"max") do — reduce_target() only reads `reduce` INSIDE
    # the `if "window" in target` branch — so they belong on the "needs a window"
    # side of G13, not the exempt side.
    window_independent_reduces = ECOSYSTEM_REDUCES | model_reduces

    varset, status, cdl = _resolve_registry(args.model)
    group_free = _vars_without_group_axis(args.model, cdl)
    with open(args.targets) as fh:
        doc = yaml.safe_load(fh)
    targets = doc.get("targets", {})

    errors, warns = [], []
    # A backend that reads `pfts` itself, on every reduce, declares it in TARGET_FIELDS (G4, G18).
    backend_fields = set(getattr(backend, "TARGET_FIELDS", ()))

    # G14 -- an entry the run is BUILT FROM must not also be scored against.
    # `prescribed_initialization:` holds observations used to PRESCRIBE the model's initial
    # state (BioCON's four SOC_* depth stocks build the initial soil-carbon profile). Scoring
    # such an entry rewards the input: the model reproduces it because it was handed it, so a
    # good "score" measures the prescription, not the model. This check exists because the
    # opposite mistake was made and repeated -- the SOC stocks sat under `targets:` for weeks
    # and were still being reasoned about as unfinished targets on 2026-08-15.
    for name in sorted(set(doc.get("prescribed_initialization", {})) & set(targets)):
        errors.append(f"[G14] {name}: listed in BOTH `prescribed_initialization:` and `targets:`. "
                      f"It is an input the run is built from, so scoring it rewards the input. "
                      f"Keep it in `prescribed_initialization:` only.")
    # G15 -- the `site:` key must name the case directory this file lives in.
    # Nothing in the codebase READS this key, so a wrong value changes no scored number and no
    # test would ever catch it. That is exactly why it drifts: a new case's targets.yaml is
    # seeded by copying a neighbour's, and re-heading it is the step that gets skipped. Found
    # 2026-09-05 on a case whose file still declared another case's name and narrated that
    # case's round history as its own, months after the copy. A WARN rather than an ERROR
    # because it cannot corrupt a result -- it can only mislead the person reading it.
    _tp = Path(args.targets).resolve()
    _declared = doc.get("site")
    if _declared and len(_tp.parents) >= 2 and _tp.parents[0].name == "validation":
        _case = _tp.parents[1].name
        if _declared != _case:
            warns.append(f"[G15] site: '{_declared}' but this file lives in use_cases/{_case}/. "
                         f"Almost certainly seeded from another case and never re-headed -- check "
                         f"the whole header, not just this key, since the prose travels with it.")

    for name, t in targets.items():
        var = t.get("variable")
        if not var:
            errors.append(f"[G1] {name}: no `variable` (backend targets need an explicit history var)")
            continue
        # `variable` may be a LIST — a target summed over several history vars
        # (EcoSIM's plant_C is [SHOOT_C_pft, Root_C_pft]). The scalar-only form
        # crashed with `TypeError: unhashable type: 'list'` before any target
        # was reported, so a real config silently produced a stack trace instead
        # of a verdict. Check every member.
        for v in (var if isinstance(var, list) else [var]):
            if v not in varset:
                errors.append(f"[G2] {name}: variable '{v}' not in {cdl.name} (extraction would KeyError)")
            elif status.get(v, "active") == "inactive" and v not in activate:
                errors.append(f"[G3] {name}: '{v}' is inactive-by-default and NOT in "
                              f"{args.model} {where} — it will never be on the tape "
                              f"(add it to the case namelist's hist_fincl1 and pass --namelist, "
                              f"or to <MODEL>_SPEC.hist_activate)")
        # G4 only applies to models that HAVE a grouping axis: for a model whose spec declares
        # none, a missing `pft` is correct, not a warning. The same holds for a variable the
        # model's own registry says is written for the whole site, with no group axis.
        # Nor for a reduce in PFT_SUM_REDUCES, which SUMS plant-type slots (all of them, or the
        # `pfts` it names) rather than selecting one, so a single `pft` slot is not what it needs;
        # nor for a target naming `pfts` to a backend that reads them itself (TARGET_FIELDS).
        members = var if isinstance(var, list) else [var]
        if (t.get("pft") is None and getattr(spec, "grouping_axis", None)
                and t.get("reduce") not in PFT_SUM_REDUCES
                and not (t.get("pfts") is not None and "pfts" in backend_fields)
                and not all(v in group_free for v in members)):
            warns.append(f"[G4] {name}: no `pft` slot — a per-group var collapses to column 0")
        obs = t.get("observed")
        if obs is None:
            errors.append(f"[G5] {name}: no scalar `observed` (relative error needs it)")
        elif _observed_number(obs) is None:
            errors.append(f"[G5] {name}: observed={obs!r} is not a number; replace the template's "
                          f"placeholder with the observed value")
        elif _observed_number(obs) <= 0:
            errors.append(f"[G7] {name}: observed={obs} <= 0 (relative metric divides by ~0)")
        # `window_years` is a FIRST-CLASS time reduction, not an extra: the EcoSIM backend
        # PREFERS it over the legacy `window` (models/ecosim/backend.py::_select_years —
        # "prefer explicit `window_years` (absolute calendar years), else fall back to the
        # legacy timestep `window` reading"). It exists because `window` slices raw record
        # indices assuming 365-day years, which is wrong on EcoSIM's true Gregorian calendar.
        # Omitting it here produced 7 FALSE errors across the two live EcoSIM cases, and got
        # worse the more a targets file was modernised off the legacy field.
        if not ({"window", "time", "window_years"} & t.keys()):
            # A target carrying `track:` is explicitly off the scoring path, so "no time
            # reduction" is not a defect in a live target and must not inflate the ERROR count.
            # It is still REPORTED, because the signal must survive (handoff 20260815a item 2).
            #
            # But the warning deliberately does NOT say "this will be wired later". That framing
            # is what this rule got wrong on 2026-08-15: BioCON's four SOC_* entries were WARNed
            # as parked targets awaiting a time reduction, when in fact SOC is not a target at
            # all -- it is the PRESCRIBED INITIAL soil-carbon profile the run is built from
            # (use_cases/EcoSIM_BioCON/memory/logs/20260718a_SOC_Prescribed_Initialization_And_Extraction.md:
            # "Scoring it rewards the input"). Wiring it would have been the wrong repair, and a
            # warning that presumes the repair steers the reader straight at it.
            #
            # So the question this warning asks is the one whose wrong answer caused the error:
            # does this belong under `targets:` at all? An input the run CONSUMES belongs in
            # `prescribed_initialization:` (checked by G14 below); a genuine but unfinished
            # target needs both a time reduction and a supported `reduce`.
            #
            # Deliberately NOT fixed by giving such a target a window_years: that would make it
            # pass G6 while an unsupported `reduce` still raises (e.g. `depth_integral` ->
            # NotImplementedError, models/ecosim/backend.py:737), i.e. make an unscoreable target
            # look ready. Passing a check by editing the data it inspects is the wrong direction.
            track = t.get("track")
            if track:
                warns.append(f"[G6] {name}: no `window`/`time`/`window_years`, but `track: {track}` "
                             f"-- off the scoring path, so this is not a broken live target. "
                             f"Decide which it is: a model INPUT the run is built from belongs in "
                             f"`prescribed_initialization:`, not `targets:` (scoring an input "
                             f"rewards the input); a genuine unfinished target needs BOTH a time "
                             f"reduction and a supported `reduce`.")
            else:
                errors.append(f"[G6] {name}: no `window`, `time` or `window_years` "
                              f"(no time reduction defined)")
        else:
            # Shape-check whichever range fields are present. Both are [lo, hi] with
            # lo <= hi; only `window` accepts the hi == -1 "to the end" sentinel
            # (`window_years` names absolute calendar years, where -1 is meaningless).
            if "window" in t:
                w = t["window"]
                if not (isinstance(w, list) and len(w) == 2) or (w[1] != -1 and w[0] > w[1]):
                    errors.append(f"[G6] {name}: window {w} invalid ([lo,hi], lo<=hi, or hi==-1)")
            if "window_years" in t:
                wy = t["window_years"]
                if not (isinstance(wy, list) and len(wy) == 2) or wy[0] > wy[1]:
                    errors.append(f"[G6] {name}: window_years {wy} invalid "
                                  f"([first_year, last_year], first<=last)")
        desc = str(t.get("description", "")).upper()
        if "PLACEHOLDER" in desc:
            warns.append(f"[G8] {name}: observed value is a PLACEHOLDER — ranking is not validated science")

        # G9/G10 — `denominator` (a ratio reduce's second column, e.g. PFLOTRAN's
        # `outflow_concentration`) is extracted right alongside `variable`
        # (tools/model_evaluate_case.py::evaluate_model_case), so a bad name here
        # KeyErrors at extraction exactly like a bad `variable` — but G2/G3 never
        # looked at it. Same registry, same two failure modes.
        den = t.get("denominator")
        if den:
            if den not in varset:
                errors.append(f"[G9] {name}: denominator '{den}' not in {cdl.name} "
                              f"(extraction would KeyError)")
            elif status.get(den, "active") == "inactive" and den not in activate:
                errors.append(f"[G10] {name}: denominator '{den}' is inactive-by-default and NOT in "
                              f"{args.model} {where} — it will never be on the tape")

        # G16/G17 — `subtract` (variables sum_pft_peak sums over the same plant-type slots and
        # subtracts from `variable`, e.g. EcoSIM_Kougarok's Root_C_pft minus RootST_C_pft) is
        # extracted right alongside `variable` (tools/model_evaluate_case.py::evaluate_model_case),
        # so it fails in the same two ways G2/G3 catch for `variable`.
        sub = t.get("subtract")
        for s in ([] if sub is None else (sub if isinstance(sub, list) else [sub])):
            if not isinstance(s, str) or s not in varset:
                errors.append(f"[G16] {name}: subtract '{s}' not in {cdl.name} "
                              f"(extraction would KeyError)")
            elif status.get(s, "active") == "inactive" and s not in activate:
                errors.append(f"[G17] {name}: subtract '{s}' is inactive-by-default and NOT in "
                              f"{args.model} {where} — it will never be on the tape")
        # G18 — only the reduces in PFT_SUM_REDUCES read `pfts` and `subtract`. Every other reduce
        # ignores them without a word, so a target carrying either would score the unrestricted,
        # undifferenced sum and nothing downstream would say so.
        for key in ("pfts", "subtract"):
            if key in backend_fields:
                continue
            if t.get(key) is not None and t.get("reduce") not in PFT_SUM_REDUCES:
                errors.append(f"[G18] {name}: `{key}` is set but reduce is '{t.get('reduce')}' — "
                              f"only {', '.join(sorted(PFT_SUM_REDUCES))} read it, so it would be "
                              f"SILENTLY IGNORED")
        # G21 — sum_pft_season_mean matches a dated observation to the simulated months it was
        # taken in, so it has no default years or months; the backend raises without them, on
        # every case.
        if t.get("reduce") == "sum_pft_season_mean":
            sm = t.get("season_months")
            if not t.get("window_years"):
                errors.append(f"[G21] {name}: sum_pft_season_mean needs `window_years`, the "
                              f"observation's year or years")
            if not (isinstance(sm, list) and len(sm) == 2
                    and all(isinstance(m, int) and not isinstance(m, bool) and 1 <= m <= 12 for m in sm)
                    and sm[0] <= sm[1]):
                errors.append(f"[G21] {name}: sum_pft_season_mean needs `season_months: [first, "
                              f"last]`, months 1-12 in order, got {sm!r}")
        # G19 — `pfts` names 1-based plant-type slots: a non-empty list of distinct positive
        # integers. A slot beyond the variable's PFT axis is caught by the backend at reduce time,
        # since the axis length is a property of the tape, not of this registry.
        slots = t.get("pfts")
        if slots is not None and not (
                isinstance(slots, list) and slots
                and all(isinstance(s, int) and not isinstance(s, bool) and s >= 1 for s in slots)
                and len(set(slots)) == len(slots)):
            errors.append(f"[G19] {name}: pfts {slots!r} invalid (a non-empty list of distinct "
                          f"positive integers, the 1-based plant-type slots to sum)")

        how = t.get("reduce")
        series_field = REDUCE_REQUIRES_SERIES_FILE.get(how)
        if series_field:
            # G11 — the companion series file this reduce requires must actually
            # resolve to a readable, non-empty two-column numeric table (mirrors
            # exactly what the backend's own reduce does with it, e.g.
            # `PFLOTRANBackend._reduce_outflow_flux`'s `np.loadtxt`).
            series_val = t.get(series_field)
            if not series_val:
                errors.append(f"[G11] {name}: reduce '{how}' requires '{series_field}' "
                              f"(a path to a two-column observed series) but it is not set")
            else:
                series_path = Path(series_val)
                if not series_path.is_absolute():
                    series_path = REPO / series_path
                if not series_path.is_file():
                    errors.append(f"[G11] {name}: {series_field} {series_path} does not exist")
                elif SERIES_FILE_FORMAT.get(how) == "dated":
                    if dated_series_rows(series_path) < 1:
                        errors.append(f"[G11] {name}: {series_field} {series_path} holds no "
                                      f"`date,value` row with an ISO date and a number")
                else:
                    try:
                        import numpy as np
                        arr = np.loadtxt(series_path)
                        if arr.ndim != 2 or arr.shape[1] < 2 or arr.shape[0] < 1:
                            errors.append(f"[G11] {name}: {series_field} {series_path} is not a "
                                          f"readable >=1-row two-column numeric table (shape {arr.shape})")
                    except Exception as exc:
                        errors.append(f"[G11] {name}: {series_field} {series_path} failed to parse "
                                      f"as a numeric table ({exc})")
            # G12 — the SENTINEL CONVENTION: `observed` must be exactly the value
            # this reduce's `1.0 + <normalized error>` contract expects, or the
            # recovered metric silently means something else (no crash to flag it).
            want = REDUCE_SENTINEL_OBSERVED.get(how)
            got = _observed_number(t.get("observed"))
            if want is not None and got is not None and got != want:
                errors.append(f"[G12] {name}: reduce '{how}' requires the observed={want} SENTINEL "
                              f"(not a physical value) — got observed={t['observed']!r}, which "
                              f"silently changes what the recovered metric means")
        elif how is not None and how not in window_independent_reduces and "window" not in t:
            # G13 — reduce_target()'s model-agnostic time-reduce only applies `reduce`
            # INSIDE the `if "window" in target` branch; without a window this value
            # is silently ignored and the last time step is returned regardless,
            # whether `how` is a typo or a legitimate keyword just missing its window.
            errors.append(f"[G13] {name}: reduce='{how}' but no `window` — reduce_target() only "
                          f"applies `reduce` inside the window branch, so this is SILENTLY IGNORED "
                          f"and the target reduces to the last time step regardless")
        elif (how is not None and how not in window_independent_reduces
                and how not in ("last", "mean", "max")):
            # G20 — the windowed twin of G13. With a `window`, reduce_target() looks `reduce` up in
            # {"last", "mean", "max"}, so any other keyword that is not a model or ecosystem reduce
            # raises KeyError on EVERY case: the ensemble runs and nothing scores.
            errors.append(f"[G20] {name}: reduce='{how}' is implemented nowhere — not this model's "
                          f"MODEL_REDUCES, not the shared ECOSYSTEM_REDUCES, not the windowed "
                          f"last/mean/max — so reduce_target() raises KeyError on every case")

    print(f"validated {len(targets)} targets against {cdl.name} "
          f"({len(varset)} registry vars, {sum(1 for v in status.values() if v=='inactive')} inactive; "
          f"spec.hist_activate={len(activate) - len(from_namelist)}"
          + (f", {len(from_namelist)} more from {Path(args.namelist).name}'s hist_fincl1" if args.namelist else "")
          + ")")
    for w in warns:
        print("  WARN  " + w)
    for e in errors:
        print("  ERROR " + e)
    if errors:
        print(f"\n✗ {len(errors)} error(s), {len(warns)} warning(s)")
        return 2
    if warns:
        print(f"\n⚠ {len(warns)} warning(s), 0 errors")
        return 1
    print("\n✓ targets valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
