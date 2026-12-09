#!/usr/bin/env python
"""Fit, validate and save a surrogate from a completed A2MC ensemble.

**CHECK THE GATE FIRST.** An objective emulator is worth fitting only when the completed ensemble
contains configurations inside the observational bands; decide that with
`scripts/check_surrogate_gate.py`, never by impression. Fitting is legitimate for a constraint or
sensitivity model, which the gate does not block; fitting an OBJECTIVE emulator to interpolate
toward an unsampled target region is exactly what it does block.

The input layout is `scripts/extract_flat_ensemble_targets.py`'s Y CSV beside the round's X matrix.

It closes the middle of the Phase-1 chain for a space-filling round:

    extract_flat_ensemble_targets.py  ->  THIS  ->  surrogate_sobol_indices.py
        Y matrix from model output        fit +        indices from a Saltelli
                                        validate        design through it

THE JOIN IS ASSERTED, NOT ASSUMED. Case `i` carries matrix row `i-1`, which is the materializer's
convention and the one the pre-submit validator re-derives. That is a one-line assumption capable of
silently permuting every index downstream, so this script joins on the Y CSV's own `case` column and
refuses a row whose case number falls outside the matrix, rather than zipping two files positionally
and trusting they line up.

VIABILITY COMES FROM THE CASE'S DECLARATION, NOT FROM RUN STATUS ALONE (`models/surrogate/viability.py`,
`--viability`, by default the case's `config/viability.yaml`; a case with no such file is read as
`collapse: {rule: none}`, so no classifier is fitted; a given `--viability` path that does not exist
is refused, not read as that default). A run that finished and did not
collapse is valid and trains the regressor and the classifier; a run that finished and collapsed by
the case's declared rule trains the classifier only; a run that did not finish, crashed, failed to
score or produced an output outside its physical limits is UNRESOLVED and trains nothing, so the fit
refuses until it is resolved, naming each one's route. The state column a collapse rule names is
carried in the Y CSV beside the targets and is not itself a target.

WHAT THE DEFAULT SPLIT IS AND IS NOT. Without `--test-matrix`, this holds out a random subset of the
SAME ensemble. That measures interpolation within one low-discrepancy point set, and it is **not**
an independent validation ensemble: the held-out points come from the same scrambled Sobol' lattice
as the training points, so they are more predictable than genuinely new draws and the resulting R2
is optimistic. The honest number comes from an independently scrambled ensemble passed via
`--test-matrix`/`--test-y`. The report records which was used, so a later reader cannot mistake one
for the other.

VALIDATION OR THE FINAL TEST. Every report says which it was read on (`overall.read_on`). By default
it is a validation read, which informs the build and cannot be promoted. `--final-test` makes it the
build's ONE read of its final test, the independent lattice: it records the partition (from the
build's `--ledger`, else the lattice's cases) and the saved model's file hashes, and refuses a second
read on the same weights (`docs/49_Surrogate_Build_Loop_Plan.md`, Sections 5.1 and 6.2). With
`--ledger` and no `--final-test`, a lattice that touches the build's final test is refused.

Usage::

    source use_cases/<Model>_<Case>/config/<case>_config.sh
    python scripts/fit_ensemble_surrogate.py \\
        --y-matrix <Y csv from extract_flat_ensemble_targets.py> \\
        --out <dir> [--learner rf] [--bakeoff] \\
        [--test-matrix <X> --test-y <Y> [--final-test] [--ledger <build ledger>]]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))


# =============================================================================
# Loading
# =============================================================================

def _f(x) -> float:
    return float(x) if x not in ("", "nan", "None", None) else np.nan


def load_y_csv(path: Path, decl: Dict[str, Any]) -> Tuple[List[int], List[str], np.ndarray, np.ndarray,
                                                           Dict[str, Any]]:
    """Read the extractor's Y CSV and label its runs by the case's viability declaration ->
    (case numbers, target names, Y, valid, labelling). Refuses while any run is unresolved."""
    from models.surrogate.viability import DeclarationError, label_table, refuse_unresolved, state_column
    with Path(path).open() as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise SystemExit(f"{path} has no rows")
    targets = [c for c in rows[0] if c not in ("case", "status", state_column(decl))]
    cases = [int(r["case"]) for r in rows]
    Y = np.array([[_f(r[t]) for t in targets] for r in rows], dtype=float)
    try:
        lab = label_table(rows, targets, decl, cases=cases)
        refuse_unresolved(lab, cases, f"a surrogate is fitted on {path}")
    except DeclarationError as exc:
        raise SystemExit(f"REFUSING: {exc}")
    return cases, targets, Y, lab["labels"] == "valid", lab


def align_test_targets(test_targets: List[str], targets: List[str], Y: np.ndarray) -> np.ndarray:
    """Reorder an independent test file's Y columns into the training target order, by NAME.

    The training Y file is refused when its columns disagree with targets.yaml, because column
    order IS target order. The test file needs the same protection: a validation ensemble
    extracted under a different targets.yaml would otherwise be scored column by column against
    the wrong targets, silently. A different SET of names is refused; the same names in another
    order are realigned.
    """
    if list(test_targets) == list(targets):
        return Y
    if set(test_targets) != set(targets) or len(test_targets) != len(targets):
        raise SystemExit(
            f"REFUSING: the test Y file's columns and the training targets disagree (symmetric "
            f"difference: {sorted(set(test_targets) ^ set(targets))}). Scoring by position "
            f"would compare each target with another target's values.")
    print("note      : the test Y file lists the targets in another order; realigned by name")
    return Y[:, [list(test_targets).index(t) for t in targets]]


def classifier_on_all_test_rows(model, X_test: np.ndarray, viable_test: np.ndarray) -> Dict[str, Any]:
    """The viability classifier's report on EVERY test row, failed runs included.

    The regressors are scored on viable rows only, which is right for them. The classifier's job is
    to tell the two classes apart, so scoring it on the viable rows alone measures one class: a
    classifier that calls everything viable then reports accuracy 1.0.
    """
    from models.surrogate.validate import boundary_classifier_report           # noqa: E402
    return boundary_classifier_report(model.viability(X_test), np.asarray(viable_test, dtype=bool))


def align_to_matrix(cases: List[int], X_all: np.ndarray) -> np.ndarray:
    """Rows of X for the given case numbers, under case i <-> row i-1.

    Refuses rather than clipping. A case number past the end of the matrix means the Y file and
    the matrix describe different rounds, and silently dropping those rows would train a surrogate
    on a subset nobody chose.
    """
    idx = np.array(cases, dtype=int) - 1
    bad = [c for c, i in zip(cases, idx) if i < 0 or i >= len(X_all)]
    if bad:
        raise SystemExit(
            f"REFUSING: {len(bad)} case number(s) fall outside the {len(X_all)}-row design matrix "
            f"(first few: {bad[:5]}).\n"
            "  The Y file and the X matrix probably describe different rounds. Check\n"
            "  $A2MC_ENSEMBLE_MATRIX_FILE against the run root the Y file was extracted from.")
    return X_all[idx]


def _sha256(path: Optional[str], n: int = 16) -> str:
    """Short content hash of a file, or "" when it is absent.

    Empty means "not recorded" to ``Provenance.mismatches``, which treats it as unknown rather
    than as a mismatch -- so a missing input weakens the guard instead of blocking the fit.
    """
    import hashlib
    if not path or not Path(path).is_file():
        return ""
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:n]


def _a2mc_version() -> str:
    try:
        for line in (REPO / "CLAUDE.md").read_text().splitlines()[:20]:
            if line.startswith("**Status:**") and "v2." in line:
                return line.split("(")[-1].rstrip(")").strip()
    except Exception:                                            # noqa: BLE001
        pass
    return ""


def _model_commit(model_path: Optional[str]) -> str:
    if not model_path or not Path(model_path).is_dir():
        return ""
    import subprocess
    r = subprocess.run(["git", "-C", model_path, "rev-parse", "--short", "HEAD"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def build_spec(param_list: Path, targets_yaml: Path, name: str, model: str,
               created: str, base_param_file: Optional[str],
               model_path: Optional[str]):
    """A SurrogateSpec whose input order IS the design-matrix column order.

    PROVENANCE IS STAMPED HERE, and it is not decoration. `Provenance.mismatches` only compares
    fields populated on BOTH sides, so an unstamped artifact is silently unprotected -- loading it
    later cannot detect that the parameter list, the base parameter file, the scoring convention or
    the model source changed underneath it. `tiers.load` warns about exactly that, which is how this
    gap was found. The scoring convention is bound as the CONTENT HASH of `targets.yaml` rather than
    a label, because redefining a target (moving its reduction window, re-anchoring it to a different
    period) changes the objective without touching the model, so a surrogate trained under one
    target definition scores against a different objective than one trained under the other.
    """
    from models.surrogate.spec import (Provenance, SurrogateSpec, TargetSpec,   # noqa: E402
                                       hash_param_list)
    from scripts.create_adapter_parameter_sample import parse_pft_param_list
    from tools.pflotran_evaluate_case import targets_from_yaml

    names, lo, hi = parse_pft_param_list(param_list)
    lo = [float(v) for v in lo]
    hi = [float(v) for v in hi]
    tgts = targets_from_yaml(targets_yaml)
    tspecs = tuple(TargetSpec(name=t["name"], observed=t.get("observed")) for t in tgts)
    prov = Provenance(
        model=model,
        model_commit=_model_commit(model_path),
        param_list_hash=hash_param_list(list(names), lo, hi),
        base_param_file_hash=_sha256(base_param_file),
        scoring_convention=f"targets-sha256:{_sha256(str(targets_yaml))}",
        training_ensemble_id=name,
        a2mc_version=_a2mc_version(),
        created=created)
    return SurrogateSpec(
        name=name, use_mode="offline_search", tier="S1",
        input_names=tuple(names),
        input_lower=tuple(lo), input_upper=tuple(hi),
        targets=tspecs,
        provenance=prov,
        notes=f"fitted from {param_list.name} + {targets_yaml.name}")


# =============================================================================
# Main
# =============================================================================

def resolve_bakeoff_learners(arg: str, registered) -> Tuple[str, ...]:
    """Resolve `--bakeoff-learners` to an explicit, validated, de-duplicated tuple.

    `all` means every REGISTERED family and is the default: a bake-off that silently omits families
    leaves the tier-level rule -- a failure counts only if it reproduces across every available
    family -- quantified over a set the reader cannot see. Measured 2026-09-24, a run reported as
    covering six families had fitted four, because the count was read off the registry while
    `validate.compare_learners` was called with its own narrower default.

    REGISTERED is not AVAILABLE. `xgb` defers its `xgboost` import to `fit`, so an absent package
    surfaces as a recorded per-family error after the run rather than a refusal here, and the
    caller reports the fitted-versus-failed split instead of guessing at it beforehand.
    """
    want = str(arg).strip()
    fams = (tuple(registered) if want.lower() == "all"
            else tuple(s.strip() for s in want.split(",") if s.strip()))
    if not fams:
        raise SystemExit("REFUSING: --bakeoff-learners resolved to an empty set of families")
    unknown = [f for f in fams if f not in registered]
    if unknown:
        raise SystemExit(f"REFUSING: unknown learner families {unknown}; "
                         f"registered are {sorted(registered)}")
    seen, out = set(), []
    for f in fams:
        if f not in seen:
            seen.add(f)
            out.append(f)
    return tuple(out)


def final_test_partition(ledger: Optional[str], test_cases: List[int]) -> Dict[str, Any]:
    """The final test this read belongs to: the build ledger's declared one, or else the independent
    lattice's own cases. `docs/49_Surrogate_Build_Loop_Plan.md`, Section 5.1 (b)."""
    if ledger:
        ft = (json.loads(Path(ledger).read_text()).get("partitions") or {}).get("final_test")
        if not ft:
            raise SystemExit(f"REFUSING: --final-test, but {ledger} declares no final test")
        return ft
    return {"cases": [str(c) for c in test_cases], "periods": "all"}


def final_test_block(out: Path, partition: Dict[str, Any], previous: Optional[Dict[str, Any]],
                     when: str) -> Dict[str, Any]:
    """The record of the build's ONE read of its final test, for the artifact saved in `out`: the
    partition, the saved model's file hashes (as `tools/promote_surrogate.artifact_digests` takes
    them) and when. Refuses a second read on the same weights: a final test is read once, and one
    that failed is validation from then on. `previous` is the acceptance report already in `out`."""
    from tools.promote_surrogate import artifact_digests
    weights = artifact_digests(out)
    old = ((previous or {}).get("overall") or {}).get("final_test") or {}
    if old and old.get("weights_sha") == weights:
        raise SystemExit(f"REFUSING: this artifact's final test was already read on these weights "
                         f"({old.get('read_at')}). It is read once; another verdict needs a new final test.")
    return {"partition": partition, "weights_sha": weights, "read_at": when}


def main() -> int:
    # LINE-BUFFER STDOUT so a redirected log is LIVE. Python block-buffers stdout when it is not a
    # terminal, so under `nohup ... > run.log` every print sits in a 4-8 KB buffer until the process
    # exits while stderr, being unbuffered, streams throughout. A watcher tailing the log then sees
    # warnings and no progress, and silence is indistinguishable from a hang. The episode that
    # prompted this, and the negative control that proves the fix, are in
    # memory/dev_logs_adapterkit/20260925j_A_Watched_Log_Is_Live_And_A_Scorer_Finds_Its_Dumps.md
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):                 # pragma: no cover - not a text stream
        pass
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    env = os.environ.get
    ap.add_argument("--y-matrix", required=True, help="Y CSV from extract_flat_ensemble_targets.py")
    ap.add_argument("--x-matrix", default=env("A2MC_ENSEMBLE_MATRIX_FILE"))
    ap.add_argument("--param-list", default=env("A2MC_PARAM_LIST_FILE"))
    ap.add_argument("--targets", default=env("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--model", default=env("A2MC_MODEL", "pflotran"))
    ap.add_argument("--name", default=env("A2MC_ENSEMBLE_NAME", "ensemble"))
    ap.add_argument("--learner", default="rf")
    ap.add_argument("--bakeoff", action="store_true",
                    help="compare learner families before fitting and report the ranking")
    ap.add_argument("--bakeoff-learners", default="all",
                    help="comma-separated learner families for --bakeoff, or `all` (the default) "
                         "for every family in models.surrogate.learners.LEARNERS. `all` is the "
                         "default because a bake-off that silently omits families makes the "
                         "tier-level rule -- a failure counts only if it reproduces across every "
                         "AVAILABLE family -- quantified over a set the reader cannot see. "
                         "`validate.compare_learners` has its own narrower default and is "
                         "unchanged, so other callers are unaffected")
    ap.add_argument("--test-fraction", type=float, default=0.2)
    ap.add_argument("--split", default="random",
                    choices=["random", "block", "axis", "shell"],
                    help="how the hold-out is CHOSEN. `random` is the historical default and the "
                         "weakest: it measures interpolation inside the sampled lattice. `axis` "
                         "withholds the tail of one named parameter and is the honest "
                         "extrapolation test in high dimensions. See models/surrogate/splits.py")
    ap.add_argument("--split-axis", default=None,
                    help="parameter NAME for --split axis (must be in the param list)")
    ap.add_argument("--split-side", default="upper", choices=["upper", "lower"],
                    help="which tail --split axis withholds")
    # Defaulted from the config so a case that HAS an independent validation design uses it
    # automatically. Left at None it was opt-in, which meant the weaker random split was the
    # default even where the stronger test had been designed, drawn and RUN.
    ap.add_argument("--test-matrix", default=env("A2MC_VALID_MATRIX_FILE"),
                    help="X of an INDEPENDENT validation ensemble (the honest test)")
    ap.add_argument("--test-y", default=None, help="its Y CSV")
    ap.add_argument("--final-test", action="store_true",
                    help="this is the build's ONE read of its final test, the independent lattice of "
                         "--test-matrix/--test-y; without it the report is a validation read, which "
                         "cannot be promoted (build-surrogate Step 12)")
    ap.add_argument("--ledger", default=None,
                    help="the build's ledger (tools/surrogate_build_ledger.py): its final test is the "
                         "partition recorded, and a validation read may not touch it")
    ap.add_argument("--seed", type=int, default=123)
    ap.add_argument("--n-boot", type=int, default=200,
                    help="test-set resamples used to ask whether the verdict is stable "
                         "(0 disables, which leaves the reviewer unable to tell a comfortable "
                         "pass from a lucky one)")
    ap.add_argument("--perturb-eps", type=float, default=0.10,
                    help="relative input jitter for the top-k shortlist stability check")
    # Provenance.created is caller-supplied on purpose, so that rebuilding the same artifact from
    # the same inputs is reproducible; stamping it from the clock would make every rebuild differ.
    # Pass the original date to reproduce an earlier artifact byte-for-byte.
    ap.add_argument("--created", default=None,
                    help="ISO date stamped into provenance (default: today). Pass the ORIGINAL "
                         "date to reproduce an earlier artifact.")
    ap.add_argument("--viability", default=None,
                    help="the case's viability declaration (default: <case>/config/viability.yaml)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.created is None:
        import datetime
        a.created = datetime.date.today().isoformat()

    for flag, val in (("--x-matrix", a.x_matrix), ("--param-list", a.param_list),
                      ("--targets", a.targets)):
        if not val:
            raise SystemExit(f"{flag} unset (source the site config)")

    from models.surrogate.tiers import S1Surrogate                       # noqa: E402
    from models.surrogate.validate import run_acceptance                 # noqa: E402

    from models.surrogate.viability import (DeclarationError, case_dir_of,  # noqa: E402
                                            default_declaration, load_declaration,
                                            require_declaration, scored_targets)
    try:
        vpath = default_declaration(a.viability, a.targets)
        decl = load_declaration(vpath)
        require_declaration(decl, scored_targets(Path(a.targets)), case_dir_of(vpath))
    except DeclarationError as exc:
        raise SystemExit(f"REFUSING: {exc}")

    X_all = np.loadtxt(a.x_matrix)
    cases, targets, Y, viable, lab = load_y_csv(Path(a.y_matrix), decl)
    policy = lab["classifier"]
    X = align_to_matrix(cases, X_all)

    spec = build_spec(Path(a.param_list), Path(a.targets), a.name, a.model,
                      created=a.created,
                      base_param_file=env("A2MC_BASE_PARAM_FILE"),
                      model_path=env("A2MC_MODEL_PATH"))
    unstamped = spec.provenance.unstamped_fields()
    if unstamped:
        print(f"WARNING: provenance fields not recorded: {unstamped} -- the artifact is "
              f"UNPROTECTED against a change in them, not verified against it")
    if list(spec.target_names) != targets:
        missing = set(spec.target_names) ^ set(targets)
        raise SystemExit(
            f"REFUSING: the Y file's columns and targets.yaml disagree (symmetric difference: "
            f"{sorted(missing)}).\n"
            "  Y column order IS the target order; a mismatch would train each target's model on\n"
            "  another target's values.")
    if X.shape[1] != spec.n_inputs:
        raise SystemExit(f"REFUSING: matrix has {X.shape[1]} columns, param list has "
                         f"{spec.n_inputs} parameters")

    print(f"ensemble  : {len(cases)} cases, {lab['counts']['valid']} valid, {lab['counts']['collapsed']} "
          f"collapsed, {spec.n_inputs} inputs, {len(targets)} targets")
    print(f"viability : {policy['policy']} ({policy['why']}; declaration {vpath})")

    # Split. Only valid rows train a regressor; the classifier learns from valid and collapsed rows.
    rng = np.random.default_rng(a.seed)
    if a.test_matrix and a.test_y:
        Xtr, Ytr, vtr = X, Y, viable
        tc, tt, Yte, vte, _ = load_y_csv(Path(a.test_y), decl)
        Yte = align_test_targets(tt, targets, Yte)
        Xte = align_to_matrix(tc, np.loadtxt(a.test_matrix))
        split_kind = "INDEPENDENT validation ensemble"
        if not a.final_test and a.ledger:
            from models.surrogate.diagnose import assert_not_final_test
            ft = (json.loads(Path(a.ledger).read_text()).get("partitions") or {}).get("final_test")
            try:
                assert_not_final_test([str(c) for c in tc], None, None, ft)
            except ValueError as exc:
                raise SystemExit(f"REFUSING a validation read: {exc}")
    else:
        # The split is CHOSEN by a named strategy that carries its own description, so what was
        # measured can no longer be a hand-typed string that drifts from what the code did.
        from models.surrogate.splits import (axis_split, block_split,      # noqa: E402
                                             random_split, shell_split)
        if a.split == "random":
            sp = random_split(len(X), test_fraction=a.test_fraction, seed=a.seed)
        elif a.split == "block":
            sp = block_split(len(X), test_fraction=a.test_fraction)
        elif a.split == "shell":
            sp = shell_split(X, test_fraction=a.test_fraction,
                             lower=spec.input_lower, upper=spec.input_upper)
        else:
            if not a.split_axis:
                raise SystemExit("REFUSING: --split axis needs --split-axis <parameter name>")
            if a.split_axis not in spec.input_names:
                raise SystemExit(
                    f"REFUSING: --split-axis {a.split_axis!r} is not in the parameter list. "
                    f"Available, first 10: {list(spec.input_names)[:10]}")
            sp = axis_split(X, axis=list(spec.input_names).index(a.split_axis),
                            test_fraction=a.test_fraction, side=a.split_side,
                            axis_name=a.split_axis)
        tr, te = sp.train, sp.test
        Xtr, Ytr, vtr = X[tr], Y[tr], viable[tr]
        Xte, Yte, vte = X[te], Y[te], viable[te]
        split_kind = f"{sp.kind}: {sp.description}. OPTIMISTIC ABOUT: {sp.optimistic_about}"
    print(f"split     : {len(Xtr)} train / {len(Xte)} test  [{split_kind}]")

    bakeoff = None
    if a.bakeoff:
        from models.surrogate.validate import bakeoff_summary, compare_learners
        from models.surrogate.learners import LEARNERS
        fams = resolve_bakeoff_learners(a.bakeoff_learners, LEARNERS)
        # WHAT THE VERDICT IS QUANTIFIED OVER MUST BE VISIBLE, NOT INFERRED FROM A REGISTRY.
        # A family can be registered and still not fit -- `xgb` defers its import to `fit`, so an
        # absent `xgboost` shows up as a recorded error rather than a crash. Printing the requested
        # roster BEFORE the run, and the fitted-versus-failed split after it, is what stops a reader
        # reading "no family succeeded" off a table that never tried two of them.
        print(f"bakeoff   : {len(fams)} learner families requested: {', '.join(fams)}")
        m = vtr
        bakeoff = compare_learners(spec, Xtr[m], Ytr[m], learners=fams)
        res = bakeoff.get("results", {})
        fitted = sorted(k for k, v in res.items() if "error" not in v)
        failed = {k: v["error"] for k, v in res.items() if "error" in v}
        bakeoff["requested_learners"] = list(fams)
        bakeoff["fitted_learners"] = fitted
        bakeoff["failed_learners"] = failed
        print(bakeoff_summary(bakeoff))
        print(f"bakeoff   : fitted {len(fitted)} of {len(fams)} requested "
              f"({', '.join(fitted) or 'none'})")
        for name, err in sorted(failed.items()):
            print(f"  NOT FITTED  {name}: {err}")

    model = S1Surrogate(spec, learner=a.learner).fit(Xtr, Ytr, viable=vtr,
                                                     viability_unknown=policy["policy"] == "unknown")

    m = vte
    if m.sum() < 2:
        raise SystemExit("REFUSING: fewer than 2 viable test rows; acceptance would be vacuous")
    rep = run_acceptance(model, Xte[m], Yte[m], Y_train=Ytr[vtr], viable_test=vte[m])
    rep.overall["classifier"] = classifier_on_all_test_rows(model, Xte, vte)
    print("\n" + rep.summary())

    # ROBUSTNESS, computed once here so the human gate can read it without refitting.
    # `passed` is a hard threshold on ONE split, which cannot distinguish a comfortable
    # surrogate from one that cleared the bar by luck. Resampling the test set costs no refit.
    from models.surrogate.validate import (bootstrap_acceptance,          # noqa: E402
                                           perturbation_stability)
    boot = bootstrap_acceptance(model, Xte[m], Yte[m], Y_train=Ytr[vtr],
                                n_boot=a.n_boot, seed=a.seed)
    pert = perturbation_stability(model, Xte[m], eps=a.perturb_eps, seed=a.seed)
    rate = (boot.get("pass_rate") or {}).get("ALL")
    if rate is not None:
        print(f"\nrobustness: the verdict holds on {100*rate:.0f}% of {boot['n_boot']} "
              f"test-set resamples")
        if rep.passed and rate < 0.9:
            print("  WARNING: the headline says PASS but the verdict is NOT stable under "
                  "resampling.\n  Treat this as a marginal result; the promotion reviewer "
                  "should see this line.")

    if a.final_test and not (a.test_matrix and a.test_y):
        raise SystemExit("REFUSING: --final-test reads an independent lattice; give --test-matrix and --test-y")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    model.save(out)
    prev_path = out / "acceptance.json"
    previous = json.loads(prev_path.read_text()) if prev_path.is_file() else None
    if a.final_test:
        from datetime import datetime as _now     # main() binds `datetime` only when --created is absent
        rep.overall["final_test"] = final_test_block(out, final_test_partition(a.ledger, tc), previous,
                                                     _now.now().isoformat(timespec="seconds"))
        rep.overall["read_on"] = "final test"
    else:
        rep.overall["final_test"] = None
        rep.overall["read_on"] = "validation"
        rep.notes.append("Read on VALIDATION. A verdict for promotion needs the final test, read once "
                         "after the weights are frozen (--final-test).")
    payload = {"passed": bool(rep.passed),
               "robustness": {"bootstrap": boot, "perturbation": pert},
               "summary": rep.summary(),
               "verdicts": rep.verdicts,
               "per_target": rep.per_target,
               "overall": rep.overall,
               "notes": rep.notes,
               "split_kind": split_kind,
               "n_train": int(len(Xtr)), "n_test": int(len(Xte)),
               "n_viable_train": int(vtr.sum()),
               "viability": {"declaration": str(vpath), "counts": lab["counts"], **policy},
               "learner": a.learner, "seed": a.seed,
               "y_matrix": str(a.y_matrix), "x_matrix": str(a.x_matrix)}
    (out / "acceptance.json").write_text(json.dumps(payload, indent=2, default=str))
    if bakeoff is not None:
        (out / "bakeoff.json").write_text(json.dumps(bakeoff, indent=2, default=str))
    print(f"\nsaved surrogate + acceptance.json to {out}")
    print("NOTE: acceptance.json is what scripts/surrogate_sobol_indices.py --accuracy-report reads.")
    return 0 if rep.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
