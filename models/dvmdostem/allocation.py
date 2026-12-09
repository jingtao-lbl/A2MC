"""DVM-DOS-TEM's carbon allocation fractions and initial vegetation carbon, written together.

visibility: public

THE MODEL'S RULE (src/CohortLookup.cpp:371-391; the wiki's
03_vegetation_bgc/allocation_litterfall_and_pools.md, section 2.1). For each plant type:

  * the fractions `cpartl + cpartw + cpartr`, read from the file and added in that order in double
    precision, equal 1 (or 0) to within 2 machine epsilons (`temutil::AlmostEqualRelative`,
    src/TEMUtilityFunctions.cpp:34-48), about 4.4e-16;
  * each fraction times the summed initial vegetation carbon `initvegcl + initvegcw + initvegcr`
    matches its own pool to 0.1 percent of the sum.

Otherwise the run stops at start-up. So one fraction cannot be changed alone, and the stem share
cannot be computed in floating point and printed: the file holds 8 significant digits, and a sum
of three printed values that is off by 1e-9 fails a test at 4.4e-16.

WHAT IS SAMPLED AND WHAT FOLLOWS. A list samples `cpartr` of a plant type that has a stem share.
The leaf share keeps its base value: when GPP covers maintenance respiration, leaves are served by
their own demand and only the stem-to-root ratio splits the rest (src/Vegetation_Bgc.cpp:424-459).
The arithmetic is decimal, on the values as written:

  * the sampled root share is rounded to 8 decimal places (a change of at most 5e-9; relative to
    the sampled value that is under 1e-6, the shared validator's tolerance, for any share above
    0.005);
  * the stem share is the base sum minus the base leaf share minus that root share, exactly, so
    it also has at most 8 decimal places and the writer prints it without rounding;
  * the three initial carbon pools are their base total times each new fraction over the base
    sum, so the total initial vegetation carbon is unchanged.

The values are then put through the model's own start-up check, as the writer will print them,
and a design that would fail it is refused here rather than at the model's start-up.

Used by the backend's writer (`DvmdostemBackend.write_parameter_file`) and by the ensemble
validator (`scripts/validate_dvmdostem_ensemble.py`), so a case is written and checked against one
rule; the validator also runs `startup_errors` on each case's written files.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import math
import sys
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from .parameter_parser import format_like

ALLOCATION = ("cpartl", "cpartw", "cpartr")
INITIAL_CARBON = ("initvegcl", "initvegcw", "initvegcr")
ROOT_SHARE_STEP = Decimal("1e-8")
_MAX_REL_DIFF = 2 * sys.float_info.epsilon       # temutil::AlmostEqualRelative
_MAX_PERCENT_ERROR = 0.1                          # src/CohortLookup.cpp:387


def _almost_equal_relative(a: float, b: float) -> bool:
    return abs(a - b) <= max(abs(a), abs(b)) * _MAX_REL_DIFF


def _token(p, col: int) -> str:
    toks = getattr(p, "tokens", None)
    t = toks[col] if toks else repr(float(p.values[col]))
    return t.replace("d", "e").replace("D", "e")


def _as_written(p, col: int, value: float) -> float:
    """The value the model will read after the writer prints `value` in place of the token."""
    return float(format_like(_token(p, col), float(value)))


def startup_errors(fractions: Tuple[float, float, float], pools: Tuple[float, float, float]) -> List[str]:
    """The model's start-up check on one plant type, on the values as it reads them.

    `fractions` is (cpartl, cpartw, cpartr) and `pools` (initvegcl, initvegcw, initvegcr). Returns
    one message per failing test, none when the model would start.
    """
    bad = []
    s = fractions[0] + fractions[1] + fractions[2]
    if not (_almost_equal_relative(s, 1.0) or _almost_equal_relative(s, 0.0)):
        bad.append(f"cpart adds to {s!r}, not 1 (or 0) within {_MAX_REL_DIFF:.2g}")
    sum_c = pools[0] + pools[1] + pools[2]
    for name, f, c in zip(INITIAL_CARBON, fractions, pools):
        num = abs(f * sum_c - c)
        if sum_c == 0:
            if num != 0:                          # the model divides by zero: inf > 0.1
                bad.append(f"{name} is {c!r} while the plant type's initial carbon sums to 0")
        elif 100.0 * num / sum_c > _MAX_PERCENT_ERROR:
            bad.append(f"{name} {c:g} differs from cpart x total ({f * sum_c:g}) by "
                       f"{100.0 * num / sum_c:.3g} percent, over {_MAX_PERCENT_ERROR}")
    return bad


def block_startup_errors(params: Dict[str, object]) -> List[str]:
    """`startup_errors` for every plant type of a parsed block; [] when the block has no allocation lines."""
    if any(n not in params for n in ALLOCATION + INITIAL_CARBON):
        return []
    out = []
    for col in range(len(params["cpartl"].values)):
        fr = tuple(float(params[n].values[col]) for n in ALLOCATION)
        po = tuple(float(params[n].values[col]) for n in INITIAL_CARBON)
        out += [f"plant type {col + 1}: {m}" for m in startup_errors(fr, po)]
    return out


def coupled_allocation_changes(params: Dict[str, object],
                               changes: Dict[Tuple[str, Optional[int]], float]) -> Dict[Tuple[str, Optional[int]], float]:
    """`changes` plus the edits the model requires when a plant type's root allocation is sampled.

    `params` maps a name to its parameter record (with `.values` and, as parsed, `.tokens`, one
    per plant type) in the community type's block; `changes` maps (name, 0-based plant-type
    column) to a value. Returns a new dict in which a sampled `cpartr` carries its rounded value
    and brings `cpartw` and the three `initvegc*` of its plant type. Refused, with ValueError: an
    edit of `cpartl` or `cpartw` (the stem share is derived, the leaf share is held); an edit of an
    `initvegc*` of a plant type whose `cpartr` is sampled; `cpartr` of a plant type with no stem
    share (a graminoid, forb, moss or lichen, whose leaf share would have to move); a value of
    `cpartr` that leaves the stem share at or below zero; and a result the model's start-up check
    would refuse.
    """
    for name, _col in changes:
        if name in ("cpartl", "cpartw"):
            raise ValueError(f"{name} is not sampled: sample cpartr, and the writer sets cpartw so the "
                             f"three fractions keep their sum and holds cpartl")
    out = dict(changes)
    for (name, col), r_new in changes.items():
        if name != "cpartr":
            continue
        if col is None:
            raise ValueError("cpartr has one value per plant type; give the plant type")
        missing = [n for n in ALLOCATION + INITIAL_CARBON if n not in params]
        if missing:
            raise KeyError(f"cpartr is sampled but the community type's files hold no {missing}")
        clash = [n for n in INITIAL_CARBON if (n, col) in changes]
        if clash:
            raise ValueError(f"plant type {col + 1}: {clash} are set from cpartr and cannot be sampled with it")
        l_d, w_d, r_d = (Decimal(_token(params[n], col)) for n in ALLOCATION)
        if w_d <= 0:
            raise ValueError(f"cpartr of plant type {col + 1}: the type has no stem share (cpartw {w_d}), "
                             f"so changing its root share would move its leaf share")
        s_d = l_d + w_d + r_d
        r_new_d = Decimal(repr(float(r_new))).quantize(ROOT_SHARE_STEP)
        w_new_d = s_d - l_d - r_new_d
        if w_new_d <= 0:
            raise ValueError(f"cpartr {r_new_d} of plant type {col + 1} leaves a stem share of {w_new_d}; "
                             f"it must stay below {s_d - l_d}")
        total = sum(float(params[n].values[col]) for n in INITIAL_CARBON)
        fr = {"cpartl": l_d, "cpartw": w_new_d, "cpartr": r_new_d}
        out[("cpartr", col)] = float(r_new_d)
        out[("cpartw", col)] = float(w_new_d)
        for n, f in zip(INITIAL_CARBON, ALLOCATION):
            out[(n, col)] = total * float(fr[f]) / float(s_d)
        # The model's check, on the values exactly as the writer will print them.
        read_fr = tuple(_as_written(params[n], col, out[(n, col)]) if (n, col) in out else float(params[n].values[col])
                        for n in ALLOCATION)
        read_po = tuple(_as_written(params[n], col, out[(n, col)]) for n in INITIAL_CARBON)
        bad = startup_errors(read_fr, read_po)
        if bad:
            raise ValueError(f"cpartr {r_new_d} of plant type {col + 1}: the model would refuse the result: "
                             + "; ".join(bad))
        if not math.isclose(read_fr[1], float(w_new_d), rel_tol=0, abs_tol=0):
            raise ValueError(f"cpartw {w_new_d} of plant type {col + 1} would not be printed exactly "
                             f"(the base leaf share has more than 8 decimal places)")
    return out
