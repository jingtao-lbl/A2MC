#!/usr/bin/env python3
"""Ecosystem-level (site-scalar) calibration-target extraction — the ECO_<var> path.

Kept SEPARATE from the per-PFT SZPF extractor (`tools/evaluate_case.extract_case_series`):
an ecosystem target is a gridcell/site scalar (GPP, LAI, ET) read as a 1-D `(time,)`
series with NO PFT/SZPF slicing. Same call signature as `extract_case_series`, so the
dispatcher (`evaluate_case.extract_all_series`) treats every level uniformly, and the
result feeds the same generic scoring (`tools/cost_functions`).

Target key grammar: `ECO_<var>` (e.g. `ECO_gpp`, `ECO_lai`, `ECO_eflx_lh_tot`, `ECO_nee`).
A leading `fates_` on `<var>` is stripped.

Which history variable is read (register N32):
1. the target's declared `variable:` in targets.yaml, when there is one;
2. otherwise the key's candidates, the FATES family's `site_var` first
   (`tools/fates_output_variables`: `ECO_gpp` -> `FATES_GPP`) and the ELM ecosystem registry
   second (`tools/elm_ecosystem_variables`: `ECO_gpp` -> `GPP`, `ECO_nee` -> `NEE`); the
   extractor reads the first one the file contains. So one key scores an ELM-FATES run and an
   ELM-only run alike, and a variable absent from the file is reported by name.

Units: when the target declares `units:` and the variable carries a `units` attribute, the value
is converted from the file's units to the target's (`unit_factor`), and a pair it cannot convert
is reported and not scored. Without both, the registry factor applies, as before. This replaced a
per-family factor of 1.0 that left GPP unconverted: ELM writes gC/m^2/s, FATES kg m-2 s-1, and
MODIS targets are gC/m^2/day.

Author: Jing Tao with Claude on Perlmutter.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

try:
    import netCDF4 as nc
    HAS_NETCDF = True
except ImportError:  # pragma: no cover
    HAS_NETCDF = False

from tools.fates_output_variables import resolve_target_name, get_variable_family
from tools.elm_ecosystem_variables import resolve_elm_eco_var

logger = logging.getLogger(__name__)

ECO_KEY = re.compile(r"ECO_(\w+)$")

# --- units ----------------------------------------------------------------------------
# A unit spelling -> (quantity, factor to that quantity's base unit). Base units: carbon flux
# gC/m^2/s, carbon stock gC/m^2, area index m^2/m^2, energy flux W/m^2, water flux mm/s,
# temperature K. The spellings are the ones real history files write (ELM `GPP` 'gC/m^2/s' and
# `TLAI` '1'; FATES `FATES_GPP` 'kg m-2 s-1' and `FATES_LAI` 'm2 m-2', read 2026-09-29) and the
# ones targets.yaml files use. `kg m-2 s-1` is read as carbon: a water flux declared in mm/s
# against it is refused, not converted.
_DAY = 86400.0
_UNITS = {
    "gc/m^2/s": ("cflux", 1.0), "g m-2 s-1": ("cflux", 1.0), "gc m-2 s-1": ("cflux", 1.0),
    "kg m-2 s-1": ("cflux", 1000.0), "kgc m-2 s-1": ("cflux", 1000.0), "kgc/m^2/s": ("cflux", 1000.0),
    "gc/m^2/day": ("cflux", 1.0 / _DAY), "gc/m^2/d": ("cflux", 1.0 / _DAY),
    "g m-2 d-1": ("cflux", 1.0 / _DAY), "gc m-2 d-1": ("cflux", 1.0 / _DAY),
    "gc m-2 day-1": ("cflux", 1.0 / _DAY),
    "gc/m^2": ("cstock", 1.0), "g m-2": ("cstock", 1.0), "gc m-2": ("cstock", 1.0),
    "kg m-2": ("cstock", 1000.0), "kgc m-2": ("cstock", 1000.0), "kgc/m^2": ("cstock", 1000.0),
    "1": ("index", 1.0), "m^2/m^2": ("index", 1.0), "m2 m-2": ("index", 1.0),
    "w/m^2": ("energy", 1.0), "w m-2": ("energy", 1.0),
    "mm/s": ("water", 1.0), "mm s-1": ("water", 1.0), "mm/day": ("water", 1.0 / _DAY),
    "mm d-1": ("water", 1.0 / _DAY),
    "k": ("temperature", 1.0),
}


def _norm_units(u: str) -> str:
    """One spelling per unit: lower case, `²` as `^2`, `m2` as `m^2`, `g c` as `gc`, one space."""
    s = " ".join(str(u).strip().lower().replace("²", "^2").split())
    s = re.sub(r"\b(k?g) c\b", r"\1c", s)          # 'g C/m^2' -> 'gc/m^2', 'kg C m-2' -> 'kgc m-2'
    s = re.sub(r"\s*/\s*", "/", s)                  # 'gC / m^2' -> 'gc/m^2'
    s = re.sub(r"m2(?=/|$)", "m^2", s)               # 'gC/m2/s', 'm2/m2' -> the ^2 form
    return s


def unit_factor(native: Optional[str], target: Optional[str]) -> Optional[float]:
    """Multiplier from `native` units to `target` units.

    None when either side is not declared (the caller keeps its registry factor). 1.0 when the
    two are the same unit. Raises ValueError when both are declared and cannot be converted,
    so a wrong unit is reported instead of scored.
    """
    if not native or not target:
        return None
    n, t = _norm_units(native), _norm_units(target)
    if n == t:
        return 1.0
    qn, qt = _UNITS.get(n), _UNITS.get(t)
    if qn is None or qt is None or qn[0] != qt[0]:
        raise ValueError(f"cannot convert units {native!r} to {target!r}")
    return qn[1] / qt[1]


def _target_attr(targets, name: str, attr: str):
    """A target's attribute (`Target` object or plain dict spec); None for a bare list of names."""
    if not isinstance(targets, Mapping):
        return None
    t = targets.get(name)
    if isinstance(t, Mapping):
        return t.get(attr)
    return getattr(t, attr, None)


def _eco_candidates(tname: str, targets) -> List[Tuple[str, float]]:
    """The history variables an `ECO_<var>` target may be read from, in order, with factors.

    The declared `variable:` alone when the case names one; otherwise the FATES family's
    `site_var`, then the ELM registry's variable. Empty for a non-ECO or unknown key.
    """
    m = ECO_KEY.match(tname)
    if not m:
        return []
    declared = _target_attr(targets, tname, "variable")
    if declared:
        return [(str(declared), 1.0)]
    var_type = m.group(1).lower()
    # An ECO_ target may be written with the FATES variable prefix (`ECO_fates_gpp`) as well as
    # the bare family name (`ECO_gpp`); strip a leading `fates_` so both resolve alike.
    if var_type.startswith("fates_"):
        var_type = var_type[len("fates_"):]
    cands: List[Tuple[str, float]] = []
    try:
        fam = get_variable_family(resolve_target_name(var_type))
        if fam.site_var:
            cands.append((fam.site_var, fam.validation_factor))
    except KeyError:
        pass
    try:
        nc_var, _units, factor = resolve_elm_eco_var(var_type)
        if all(nc_var != v for v, _ in cands):
            cands.append((nc_var, factor))
    except KeyError:
        pass
    if not cands:
        logger.debug(f"Unknown ecosystem variable '{var_type}' in target {tname}")
    return cands


def eco_candidate_variables(tname: str) -> List[str]:
    """The history variables an `ECO_<var>` key may be read from, with no case in hand: the FATES
    family's site variable, then the ELM registry's. Empty for a non-ECO or unknown key."""
    return [v for v, _factor in _eco_candidates(tname, [tname])]


def parse_ecosystem_specs(targets) -> Dict[str, Tuple[str, float]]:
    """Parse `ECO_<var>` target names into `{name: (site_nc_var, factor)}`, without a file.

    The first candidate per key (`_eco_candidates`): the declared `variable:`, else the FATES
    family's `site_var`, else the ELM registry's variable. The extractor, which has the file,
    reads the first candidate the file contains instead. Names that resolve to nothing are
    skipped (so a PFT/soil key is naturally ignored here).
    """
    specs: Dict[str, Tuple[str, float]] = {}
    for tname in targets:
        cands = _eco_candidates(tname, targets)
        if cands:
            specs[tname] = cands[0]
    return specs


def extract_ecosystem_series(
    nc_file: Path,
    targets: Dict,
    windows_by_target: Dict[str, List[List[int]]],
) -> Dict[str, np.ndarray]:
    """Per-observation-point simulated values for `ECO_<var>` targets (1-D site read).

    Mirrors `extract_case_series`: for each target, average the site variable over each
    window's monthly indices and convert to the target's units. Returns
    `{name: array(n_points,)}` in validation units. Non-`ECO_` targets are ignored. A target
    whose candidates are all absent from the file, or whose units cannot be converted, is
    reported and skipped; out-of-range indices are skipped (same semantics as the SZPF
    extractor).
    """
    if not HAS_NETCDF:
        raise ImportError("netCDF4 is required.  Install with: pip install netCDF4")

    nc_path = Path(nc_file)
    if not nc_path.exists():
        logger.warning(f"NC file not found: {nc_path}")
        return {}

    candidates = {t: c for t in targets for c in [_eco_candidates(t, targets)] if c}
    if not candidates:
        return {}

    simulated: Dict[str, np.ndarray] = {}
    loaded: Dict[str, np.ndarray] = {}
    try:
        with nc.Dataset(str(nc_path), "r") as ds:
            has_fates = any(v.startswith("FATES_") for v in ds.variables)
            for tname, cands in candidates.items():
                windows = windows_by_target.get(tname)
                if not windows:
                    logger.debug(f"No timestep window for target {tname}; skipping")
                    continue
                chosen = next(((v, f) for v, f in cands if v in ds.variables), None)
                if chosen is None:
                    logger.warning(
                        f"{tname}: none of {[v for v, _ in cands]} is in {nc_path.name}"
                        + ("" if has_fates else " (the file has no FATES_ variables: an ELM-only run)")
                        + "; not scored")
                    continue
                nc_var, factor = chosen
                try:
                    conv = unit_factor(getattr(ds.variables[nc_var], "units", None),
                                       _target_attr(targets, tname, "units"))
                except ValueError as e:
                    logger.error(f"{tname}: {e} (reading {nc_var} from {nc_path.name}); not scored")
                    continue
                if conv is not None:
                    factor = conv

                if nc_var not in loaded:
                    data = np.squeeze(np.asarray(ds.variables[nc_var][:], dtype=float))
                    if data.ndim == 2:
                        # A spatial axis survived squeeze (e.g. multiple gridcells); the
                        # site series is the long (time) axis — take gridcell 0.
                        logger.warning(f"{nc_var} shape {data.shape} after squeeze; "
                                       f"using gridcell 0 as the site series.")
                        data = data[:, 0] if data.shape[0] >= data.shape[1] else data[0, :]
                    elif data.ndim != 1:
                        logger.warning(f"Skipping {nc_var}: not a 1-D site series (ndim={data.ndim})")
                        continue
                    loaded[nc_var] = data

                data = loaded.get(nc_var)
                if data is None:
                    continue

                all_idxs = [int(k) for w in windows for k in w]
                if any(k < 0 or k >= len(data) for k in all_idxs):
                    logger.warning(f"obs index out of range for {nc_var} "
                                   f"(n_times={len(data)}, windows={windows})")
                    continue

                point_vals = []
                for window in windows:
                    per_t = [float(data[int(k)]) for k in window]
                    point_vals.append(float(np.nanmean(per_t)) * factor)
                simulated[tname] = np.array(point_vals, dtype=float)
    except Exception as e:  # pragma: no cover
        logger.error(f"Failed to read {nc_path}: {e}")

    return simulated
