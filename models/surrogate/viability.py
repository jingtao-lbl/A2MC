"""Which runs may train a surrogate, and which train its viability classifier.

THE RULE (set by the PI). A run that did not finish, or that failed because of a model bug or a
parameter bound set too wide, is fixed and rerun: it trains nothing. Every other finished run, its
outputs finite and inside their physical limits, trains the surrogate's target predictors. How good
a parameter set is, is judged from those predicted targets by the case's own cost, through the
search's expected improvement, so no classifier is needed for it
(memory/dev_logs_adapterkit/20261103g_The_Viability_Classifier_Is_Off_By_Default.md).

THE VIABILITY CLASSIFIER IS OFF BY DEFAULT. A case with no declaration file is read as
`collapse: {rule: none}`: every finished run is valid, no classifier is fitted, and P(viable) is 1.
A case declares a collapse rule only when its model can enter a separate regime whose outputs would
distort the predictors, a dead stand for instance. A run in that regime then trains the classifier,
as not viable, and nothing else; a run that finished outside it trains both, as viable.

    label        meaning                                                       trains
    valid        finished, the case's collapse rule does not hold, every       the regressor and the
                 output within its physical limits                             classifier (viable)
    collapsed    finished, and the case's declared collapse rule holds         the classifier only
    unresolved   did not finish, crashed, failed to score, or produced an      nothing: it is
                 output outside its physical limits                            resolved first

WHEN A CASE DOES DECLARE, the declaration is `use_cases/<Model>_<Case>/config/viability.yaml`, and
"none" is a valid and common answer, which is also what a missing file means (a path given with
`--viability` must exist, or name that place in an existing `config/` folder, so that a misspelled
one is refused rather than read as the default): a
discharge, a concentration or a soil temperature has no state in which the modelled system stops
existing, so every finished run is an outcome and an impossible value is a bug. The shared code
holds no threshold and invents none: a rule names a STATE of the modelled system (live plant
carbon, never a scored target, whose value against the observation measures fit, not collapse),
its condition and the process reason it marks another regime, the evidence that the collapsed
runs form a separate group in the case's own ensemble, the date the PI approved it, and the
minimum number of collapsed runs below which no classifier is fitted and the probability of a
usable result is reported as unknown. The declaration also carries each scored output's physical
limits; a finished run outside them is unresolved, as a probable bug, never collapsed.

    collapse:
      rule: none
    physical_limits:
      discharge: {min: 0.0}

    collapse:
      state: plant_C_end            # a column of the ensemble table, not a scored target
      condition: "<="
      value: 0.0
      meaning: live plant carbon at the end of the run is zero; the stand died and did not recover
      evidence: memory/phase_results/<stem>/plant_C_end_histogram.png
      approved: YYYY-MM-DD           # the date the PI approved the rule
      min_collapsed_runs: <count>   # the PI sets it; the code has no default
    physical_limits:
      GPP: {min: 0.0}

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import datetime as dt
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import numpy as np

LABELS = ("valid", "collapsed", "unresolved")

#: Statuses of a run that did not finish. Restarted until it completes.
INCOMPLETE = ("RUNNING", "PENDING", "UNKNOWN", "TIMEOUT", "NODE_FAIL", "CANCELLED", "PREEMPTED",
              "OUT_OF_MEMORY", "BOOT_FAIL", "DEADLINE", "REQUEUED", "SUSPENDED", "MISSING", "")
#: Statuses of a run that crashed: a model bug, or a parameter bound that triggers one.
CRASHED = ("FAILED",)
SCORE_ERROR_PREFIX = "SCORE_ERROR"

ROUTES = {
    "incomplete": "did not finish: restart it until it completes (the restart-adapter-ensemble skill)",
    "crash": ("crashed: fix the model and rerun (the model-evolution skill), or, when a parameter bound "
              "triggers it, re-quantify the bound from the literature (the literature-review skill, "
              "parameter-bounds mode) and redraw the run inside the corrected bound at Phase 0"),
    "scoring": "finished, but its scoring failed: fix the extraction or the scorer and re-extract",
    "outside_limits": ("finished with an output outside its physical limits, or not finite: a probable "
                       "model bug; fix the model and rerun (the model-evolution skill)"),
    "no_state": ("finished, but the collapse state was not extracted for it: extract the declared "
                 "state before fitting"),
}

OPS = {"<": np.less, "<=": np.less_equal, ">": np.greater, ">=": np.greater_equal, "==": np.equal}


class DeclarationError(ValueError):
    """A case's viability declaration is missing or does not state what the rule requires."""


def declaration_path(case_dir: Path) -> Path:
    return Path(case_dir) / "config" / "viability.yaml"


def default_declaration(explicit: Optional[Path] = None, targets: Optional[Path] = None) -> Path:
    """The declaration a tool reads: `explicit` when given; else the case's own under
    `$A2MC_USE_CASE_DIR`; else the case folder holding the targets file (`<case>/validation/`).

    A given path must exist, as a file or a case folder, or name a case's own declaration place,
    `config/viability.yaml` in a `config/` folder that exists: that file's absence is how a case
    declares no collapse. Any other missing path is refused, because `load_declaration` reads a
    missing file as the default, and a misspelled `--viability` would otherwise run a case that
    declares a collapse rule with no rule at all."""
    if explicit:
        p = Path(explicit)
        if p.is_file() or p.is_dir() or (p.name == "viability.yaml" and p.parent.name == "config"
                                          and p.parent.is_dir()):
            return p
        raise DeclarationError(f"the viability declaration {p} does not exist. Give an existing file, or "
                               f"leave --viability out to read the case's own config/viability.yaml "
                               f"(a case with none runs with no collapse rule)")
    if os.environ.get("A2MC_USE_CASE_DIR"):
        return declaration_path(Path(os.environ["A2MC_USE_CASE_DIR"]))
    if targets:
        return declaration_path(Path(targets).resolve().parents[1])
    raise DeclarationError("no viability declaration given, $A2MC_USE_CASE_DIR is unset, and there is no "
                           "targets file to find the case from")


def scored_targets(targets_yaml: Path) -> List[str]:
    """The names of the targets a case SCORES: every target in its `targets.yaml` not declared
    `scored: false`. A collapse state may be extracted as an unscored target, never a scored one."""
    import yaml
    d = yaml.safe_load(Path(targets_yaml).read_text()) or {}
    return [n for n, t in (d.get("targets") or {}).items() if (t or {}).get("scored", True) is not False]


def state_column(decl: Mapping[str, Any]) -> Optional[str]:
    """The column the collapse rule reads, or None for a case declaring `rule: none`."""
    col = decl.get("collapse") or {}
    return None if col.get("rule") == "none" else col.get("state")


def case_dir_of(declaration: Path) -> Path:
    """The case folder a declaration's relative paths (its evidence) are read against: the folder
    above `config/` for a case's own declaration, else the declaration's own folder."""
    p = Path(declaration).resolve()
    return p.parent.parent if p.parent.name == "config" else p.parent


def load_declaration(path_or_case: Path) -> Dict[str, Any]:
    """Read a case's declaration, from its file or its case folder.

    A missing file is the default, not an error: `collapse: {rule: none}` with no physical limits,
    so no classifier is fitted and every finished run with finite outputs trains the predictors.
    The returned mapping then carries `_default: True`, so a caller recording provenance can say
    that no file was read rather than hash one that does not exist."""
    import yaml
    p = Path(path_or_case)
    if p.is_dir():
        p = declaration_path(p)
    if not p.is_file():
        return {"collapse": {"rule": "none"}, "_path": str(p), "_default": True}
    decl = yaml.safe_load(p.read_text()) or {}
    decl["_path"] = str(p)
    return decl


def check_declaration(decl: Mapping[str, Any], scored_targets: Sequence[str] = (),
                      case_dir: Optional[Path] = None) -> List[str]:
    """Every way the declaration fails the rule; empty when it holds."""
    probs: List[str] = []
    col = decl.get("collapse")
    if not isinstance(col, Mapping):
        return ["no `collapse` block: declare `collapse: {rule: none}` or a rule"]
    flat = " ".join(f"{k} {v}" for k, v in col.items()).lower()
    if "observ" in flat:
        probs.append("the collapse rule refers to the observations; a collapse is a state of the modelled "
                     "system, and a distance to the observations measures fit, not collapse")
    if col.get("rule") == "none":
        if set(col) - {"rule", "meaning"}:
            probs.append(f"`rule: none` with other keys {sorted(set(col) - {'rule', 'meaning'})}: say one or "
                         f"the other")
    else:
        for k in ("state", "condition", "value", "meaning", "evidence", "approved", "min_collapsed_runs"):
            if col.get(k) in (None, ""):
                probs.append(f"the collapse rule has no `{k}`")
        st = col.get("state")
        if st and st in set(scored_targets):
            probs.append(f"the collapse state `{st}` is a scored target; a collapse is judged from a state of "
                         f"the modelled system (live plant carbon), not from a target scored against the "
                         f"observations")
        if col.get("condition") not in (None, "") and col.get("condition") not in OPS:
            probs.append(f"`condition` is one of {list(OPS)}, got {col.get('condition')!r}")
        v = col.get("value")
        if v not in (None, "") and not (isinstance(v, (int, float)) and math.isfinite(float(v))):
            probs.append(f"`value` must be a finite number, got {v!r}")
        n = col.get("min_collapsed_runs")
        if n not in (None, "") and not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
            probs.append(f"`min_collapsed_runs` must be a whole number of at least 1, got {n!r}")
        a = col.get("approved")
        if a not in (None, ""):
            try:
                dt.date.fromisoformat(str(a))
            except ValueError:
                probs.append(f"`approved` must be the date the PI approved the rule, YYYY-MM-DD, got {a!r}")
        ev = col.get("evidence")
        if ev and case_dir is not None and not (Path(case_dir) / ev).exists():
            probs.append(f"the evidence `{ev}` does not exist under {case_dir}")
    lim = decl.get("physical_limits") or {}
    if not isinstance(lim, Mapping):
        probs.append("`physical_limits` must map each output to {min, max}")
    else:
        for name, b in lim.items():
            if not isinstance(b, Mapping) or set(b) - {"min", "max"}:
                probs.append(f"physical_limits.{name} must be {{min: ..., max: ...}}")
                continue
            lo, hi = b.get("min"), b.get("max")
            if lo is not None and hi is not None and float(lo) >= float(hi):
                probs.append(f"physical_limits.{name}: min {lo} is not below max {hi}")
    return probs


def require_declaration(decl: Mapping[str, Any], scored_targets: Sequence[str] = (),
                        case_dir: Optional[Path] = None) -> None:
    probs = check_declaration(decl, scored_targets, case_dir)
    if probs:
        raise DeclarationError("the viability declaration " + str(decl.get("_path", "")) + " fails the rule:\n  - "
                               + "\n  - ".join(probs))


def label_runs(status: Sequence[str], outputs: Mapping[str, np.ndarray], decl: Mapping[str, Any],
               state: Optional[Mapping[str, np.ndarray]] = None,
               cases: Optional[Sequence[Any]] = None) -> Dict[str, Any]:
    """Each run's label and, for an unresolved run, its class.

    `status` is the run status per row (`COMPLETED` for a run that finished). `outputs` holds the
    scored outputs by name, each (N,), checked against `physical_limits` and for finiteness. `state`
    holds the collapse state column the rule names, when the rule is not "none". An unrecognised
    status is refused rather than guessed at, naming its row, or its case when `cases` is given."""
    status = [str(s).strip() for s in status]
    n = len(status)
    labels = np.empty(n, dtype=object)
    cls = np.full(n, "", dtype=object)
    col = decl.get("collapse") or {}
    rule = col.get("rule") != "none"
    lim = decl.get("physical_limits") or {}
    ok_out = np.ones(n, bool)
    for name, v in outputs.items():
        v = np.asarray(v, dtype=float)
        good = np.isfinite(v)
        b = lim.get(name) or {}
        if b.get("min") is not None:
            good &= v >= float(b["min"])
        if b.get("max") is not None:
            good &= v <= float(b["max"])
        ok_out &= good
    holds = np.zeros(n, bool)
    have_state = np.ones(n, bool)
    if rule:
        if state is None or col["state"] not in state:
            raise DeclarationError(f"the collapse rule names the state `{col['state']}`, which was not given; "
                                   f"extract it into the ensemble table")
        sv = np.asarray(state[col["state"]], dtype=float)
        have_state = np.isfinite(sv)
        holds = have_state & OPS[col["condition"]](np.where(have_state, sv, 0.0), float(col["value"]))
    unknown = []
    for i, s in enumerate(status):
        if s == "COMPLETED":
            if not ok_out[i]:
                labels[i], cls[i] = "unresolved", "outside_limits"
            elif rule and not have_state[i]:
                labels[i], cls[i] = "unresolved", "no_state"
            else:
                labels[i] = "collapsed" if holds[i] else "valid"
        elif s in CRASHED:
            labels[i], cls[i] = "unresolved", "crash"
        elif s.startswith(SCORE_ERROR_PREFIX):
            labels[i], cls[i] = "unresolved", "scoring"
        elif s in INCOMPLETE:
            labels[i], cls[i] = "unresolved", "incomplete"
        else:
            unknown.append((i if cases is None else cases[i], s))
    if unknown:
        raise DeclarationError(f"{len(unknown)} run(s) carry a status this rule does not know (first "
                               f"({'row' if cases is None else 'case'}, status): {unknown[:5]}); an "
                               f"unrecognised status is not guessed at")
    counts = {k: int((labels == k).sum()) for k in LABELS}
    by_class = {k: int((cls == k).sum()) for k in ROUTES if (cls == k).any()}
    return {"labels": labels, "class": cls, "counts": counts, "unresolved_by_class": by_class,
            "classifier": classifier_policy(counts["collapsed"], decl)}


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def label_table(rows: Sequence[Mapping[str, Any]], outputs: Sequence[str], decl: Mapping[str, Any],
                status_key: str = "status", cases: Optional[Sequence[Any]] = None) -> Dict[str, Any]:
    """`label_runs` on a table of rows (dicts), as an ensemble CSV is read: `outputs` are the scored
    columns checked against their limits, and the collapse state is read from its own column. A
    table without that column is refused, since every row would otherwise read as not collapsed."""
    st = state_column(decl)
    if st and rows and st not in rows[0]:
        raise DeclarationError(f"the collapse rule names the state `{st}`, which the table does not carry; "
                               f"extract it beside the targets")
    return label_runs([r.get(status_key, "") for r in rows],
                      {t: np.array([_num(r.get(t)) for r in rows]) for t in outputs}, decl,
                      {st: np.array([_num(r.get(st)) for r in rows])} if st else None, cases)


def refuse_unresolved(lab: Mapping[str, Any], cases: Sequence[Any], what: str) -> None:
    """Raise when any run is unresolved, naming each class and its route. `what` says what waits."""
    n = lab["counts"]["unresolved"]
    if n:
        raise DeclarationError(f"{n} run(s) are unresolved. They train nothing, and {what} once they are "
                               f"resolved:\n" + unresolved_report(lab, cases))


def classifier_policy(n_collapsed: int, decl: Mapping[str, Any]) -> Dict[str, Any]:
    """Whether a viability classifier is fitted: "none" when the case declares no collapse (the
    probability of a usable result is 1), "unknown" when the collapsed runs are fewer than the
    declared minimum (no classifier, the probability reported as unknown), "fit" otherwise."""
    col = decl.get("collapse") or {}
    if col.get("rule") == "none":
        return {"policy": "none", "n_collapsed": int(n_collapsed),
                "why": "the case declares that its modelled system cannot collapse"}
    need = int(col["min_collapsed_runs"])
    if n_collapsed < need:
        return {"policy": "unknown", "n_collapsed": int(n_collapsed), "min_collapsed_runs": need,
                "why": f"{n_collapsed} collapsed run(s), fewer than the declared minimum of {need}"}
    return {"policy": "fit", "n_collapsed": int(n_collapsed), "min_collapsed_runs": need,
            "why": f"{n_collapsed} collapsed run(s), at least the declared minimum of {need}"}


def unresolved_report(lab: Mapping[str, Any], cases: Sequence[Any], limit: int = 8) -> str:
    """The unresolved runs by class, with each class's route: what a refusal prints."""
    lines = []
    for k, n in lab["unresolved_by_class"].items():
        ids = [str(cases[i]) for i in np.flatnonzero(lab["class"] == k)[:limit]]
        more = f" and {n - len(ids)} more" if n > len(ids) else ""
        lines.append(f"  {n} {k} (cases {', '.join(ids)}{more}): {ROUTES[k]}")
    return "\n".join(lines)
