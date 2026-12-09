"""The closed loop on the physics model -- docs/42 stage S4.

visibility: public

WHAT THIS DOES. It drives the dry propose step of stage S3 (`bo_loop.py`) round after round, with
the physics model in between: propose a batch on everything known so far, run it, read back what
the model did, refit, and decide whether to stop. Each step is a subcommand, and the whole loop is
a state file beside the round's `workflow_state_offline_r{RR}.json`, so it survives a session
boundary and resumes where it stopped:

    init     record the base ensemble, the loop's settings and the three stopping thresholds
    propose  fit on the base ensemble plus every ingested batch and propose the next batch
             (`bo_loop.main --dry-run`); batch 1 also carries the V0 control row
    stage    materialise the batch into a fresh run root and validate it, with the model's own
             tools (`scripts/materialize_adapter_ensemble.py`, `scripts/validate_ecosim_ensemble.py`)
    submit   print, and record, the one command that submits the batch through
             `tools/submit_run.py` with the case's own array launcher. It does not run it: the agent
             runs it as it stands, so the submission passes the run gate, which reads the command line
    watch    start `tools/watch_slurm_array.sh` on the job id that command printed, with the ledger's
             settle command as its end hook
    ingest   once the batch's ledger record is settled, extract its targets with
             `scripts/extract_flat_ensemble_targets.py`, check the V0 control and the binary,
             score V, and decide
    decide   evaluate the stopping rules on the current state (ingest calls it)
    status   print the loop

Nothing here writes a submitter: `docs/42` stage S4 says to reuse the existing path, and the
existing path is `submit_run.py` plus a case's launcher plus the watcher.

THE STOPPING RULES (docs/42 stage S4, section 7), evaluated after every ingested batch:

    SUCCESS  a batch case is viable with V <= 1 ON THE PHYSICS MODEL. Never on the surrogate.
    BUDGET   the runs spent reach --budget-runs. Reported as inconclusive, not as exhaustion.
    PLATEAU  over the last --plateau-k batches the best V improved by less than --plateau-delta,
             AND the latest proposal's largest predicted P(V <= 1) over its admissible candidates
             is below --plateau-eps. Both, never one: a flat best V with feasibility still
             predicted is a search that has not finished, and a low predicted feasibility with
             V still falling is a surrogate that is wrong. PLATEAU writes the evidence pack of
             docs/42 section 7 (`evidence_pack.json`, `evidence_pack.md`).

The three thresholds and the budget have no defaults. They are the decisions docs/42 section 8
leaves to the PI ("budget per Phase-6 pass"), so a loop cannot start without someone making them.

WHICH ROWS COUNT. Every row is labelled by the case's viability declaration
(`models/surrogate/viability.py`; `init --viability`, by default the case's `config/viability.yaml`),
as in `bo_loop.py`: a finished run that did not collapse is valid, one whose declared collapse rule
holds is collapsed and can never be a SUCCESS, and a run that did not finish, crashed, failed to
score or produced an impossible value is unresolved. `init` refuses a base ensemble with an
unresolved row, and `ingest` refuses a batch with an unresolved pick, naming each run's route: it
is fixed and rerun, then the batch is ingested again with `--y-batch`. A refused batch is not
counted against the budget.

THE V0 CONTROL. Batch 1 re-runs the incumbent's own design row (`--v0-case`). Before batch 1 is
ingested, that row's scored targets must reproduce the base Y matrix's row for the same case to
`--v0-rtol`. If they do not, the staging path or the extraction is not the one the training data
came from, nothing it produced can be compared with the training data, and the loop halts. The
V0 row is never added to the training data; it duplicates a case that is already there.

THE BINARY. Every batch must run on the binary the training data came from (`--training-binary`),
because a refit mixes the two. `stage` checks that every staged case's `submit.sh` names that
binary's archived path; `ingest` checks that the batch's ledger record names it too.

CASE NUMBERS. Base case `i` is design row `X[i - 1]`, as in `bo_loop.py`. Ingested batch rows are
appended in order as cases N + 1, N + 2, ... of a cumulative design and Y matrix written beside
each proposal, so the S3 code reads them exactly as it reads the base ensemble.

EXIT CODES: 0 done, 1 REFUSING (an input, a check or the step order failed, and the message says
which), 2 usage error, 10 the loop has a verdict (decide/ingest: SUCCESS, PLATEAU, BUDGET or HALTED).

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.bayesian_optimization import bo_loop  # noqa: E402
from tools.bayesian_optimization.objective import load_targets, violation_matrix  # noqa: E402
from models.surrogate import viability as vb  # noqa: E402

SCHEMA = "bo_closed_loop/1"
STATE_FILE = "bo_loop_state_r{round:02d}.json"
VERDICT_EXIT = 10
OPEN = ("submitted", "running", "pending")
RUN_FILE = re.compile(r"\.(nml|in|xml)$")   # the run gate's namelist-or-deck pattern


# =============================================================================
# State
# =============================================================================

def _refuse(msg: str) -> SystemExit:
    print(f"REFUSING: {msg}", file=sys.stderr)
    return SystemExit(1)


def state_path(case_dir, round_: int) -> pathlib.Path:
    return pathlib.Path(case_dir) / "memory" / STATE_FILE.format(round=round_)


def load_state(path) -> Dict[str, Any]:
    p = pathlib.Path(path)
    if not p.is_file():
        raise _refuse(f"no loop state at {p}; start one with `init`")
    s = json.loads(p.read_text())
    if s.get("schema") != SCHEMA:
        raise _refuse(f"{p} is not a {SCHEMA} state (schema {s.get('schema')!r})")
    return s


def save_state(s: Dict[str, Any]) -> None:
    s["updated_at"] = datetime.now().isoformat(timespec="seconds")
    p = pathlib.Path(s["state_path"])
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(s, indent=1) + "\n")
    os.replace(tmp, p)                       # never a half-written state


def _log(s: Dict[str, Any], what: str) -> None:
    s.setdefault("history", []).append({"at": datetime.now().isoformat(timespec="seconds"),
                                        "what": what})


def _batch(s: Dict[str, Any], k: Optional[int] = None) -> Dict[str, Any]:
    if not s["batches"]:
        raise _refuse("no batch yet; run `propose`")
    if k is None:
        return s["batches"][-1]
    for b in s["batches"]:
        if b["k"] == k:
            return b
    raise _refuse(f"no batch {k}")


def _require(b: Dict[str, Any], status: str, step: str) -> None:
    if b["status"] != status:
        raise _refuse(f"batch {b['k']} is {b['status']!r}; `{step}` needs it {status!r}")


def _rel(p) -> str:
    p = pathlib.Path(p).resolve()
    return str(p.relative_to(REPO)) if p.is_relative_to(REPO) else str(p)


# =============================================================================
# Pure parts: rules, the cumulative training set, V, the V0 gate, the stopping rules
# =============================================================================

def read_csv(path) -> List[Dict[str, str]]:
    with open(path, newline="") as fh:
        return [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]


def load_decl(path) -> Dict[str, Any]:
    try:
        return vb.load_declaration(path)
    except vb.DeclarationError as exc:
        raise _refuse(str(exc)) from None


def score_rows(rows: List[Dict[str, str]], only: Sequence[str], targets, decl) -> List[Dict[str, Any]]:
    """V, the binding target and the label per row, by the case's viability declaration. `viable`
    is True for a VALID row only: a collapsed or unresolved row never sets the best V."""
    Y = np.array([[_num(r.get(n)) for n in only] for r in rows], dtype=float).reshape(len(rows), len(only))
    V, _, bidx = violation_matrix(Y, list(only), targets) if len(rows) else (np.empty(0), None, np.empty(0))
    st = vb.state_column(decl)
    try:
        lab = vb.label_table(rows, list(only), decl, cases=[r.get("case") for r in rows])
    except vb.DeclarationError as exc:
        raise _refuse(str(exc)) from None
    out = []
    for i, r in enumerate(rows):
        out.append({"status": r.get("status"), "V": float(V[i]) if np.isfinite(V[i]) else None,
                    "binding": (only[int(bidx[i])] if np.isfinite(V[i]) and bidx[i] >= 0 else None),
                    "label": str(lab["labels"][i]), "unresolved_class": str(lab["class"][i]) or None,
                    "viable": lab["labels"][i] == "valid", "values": {n: _num(r.get(n)) for n in only},
                    **({"state": _num(r.get(st))} if st else {})})
    return out


def refuse_unresolved(scored: List[Dict[str, Any]], cases: Sequence[Any], what: str) -> None:
    """Refuse when any of `scored` is unresolved, naming each run's class and route."""
    labels = np.array([q["label"] for q in scored], dtype=object)
    cls = np.array([q["unresolved_class"] or "" for q in scored], dtype=object)
    lab = {"counts": {k: int((labels == k).sum()) for k in vb.LABELS},
           "class": cls, "unresolved_by_class": {k: int((cls == k).sum()) for k in vb.ROUTES if (cls == k).any()}}
    try:
        vb.refuse_unresolved(lab, list(cases), what)
    except vb.DeclarationError as exc:
        raise _refuse(str(exc)) from None


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def v0_gate(v0_row: Dict[str, Any], base_row: Dict[str, str], only: Sequence[str],
            rtol: float) -> Dict[str, Any]:
    """Does the re-run incumbent reproduce the training data's row for the same case?"""
    if v0_row["status"] != "COMPLETED":
        return {"passed": False, "reason": f"the V0 row is {v0_row['status']}, not COMPLETED"}
    diffs = {}
    for n in only:
        a, b = v0_row["values"][n], _num(base_row.get(n))
        if not (np.isfinite(a) and np.isfinite(b)):
            return {"passed": False, "reason": f"{n} is not finite in the V0 row or the base row"}
        diffs[n] = abs(a - b) / max(abs(b), 1e-300)
    worst = max(diffs, key=diffs.get)
    ok = diffs[worst] <= rtol
    return {"passed": ok, "max_rel_diff": diffs[worst], "worst_target": worst, "rtol": rtol,
            "reason": None if ok else f"{worst} differs from the training row by {diffs[worst]:.3g} "
                                      f"relative, above the tolerance {rtol:g}"}


def best_so_far(s: Dict[str, Any], upto: Optional[int] = None) -> Dict[str, Any]:
    """The best viable physics V: the base incumbent, then every ingested batch up to `upto`."""
    best = {"V": s["base"]["V_star"], "source": f"base case {s['base']['V_star_case']}",
            "case": s["base"]["V_star_case"], "batch": 0, "binding": s["base"].get("V_star_binding")}
    for b in s["batches"]:
        if upto is not None and b["k"] > upto:
            break
        if b["status"] != "ingested":
            continue
        for r in b["rows"]:
            if r["role"] == "pick" and r["viable"] and r["V"] is not None and r["V"] < best["V"]:
                best = {"V": r["V"], "source": f"batch {b['k']} row {r['row']}", "case": r["case"],
                        "batch": b["k"], "binding": r["binding"]}
    return best


def decide(s: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The stopping rules on the current state; returns the verdict or None to continue."""
    c = s["config"]
    if s.get("verdict"):
        return s["verdict"]
    ingested = [b for b in s["batches"] if b["status"] == "ingested"]
    halted = [b for b in s["batches"] if b["status"] in ("v0_failed", "no_proposal")]
    now = datetime.now().isoformat(timespec="seconds")
    if halted:
        b = halted[-1]
        return {"rule": "HALTED", "at": now, "batch": b["k"],
                "detail": b.get("halt_reason") or b["status"]}
    for b in ingested:
        for r in b["rows"]:
            if r["role"] == "pick" and r["viable"] and r["V"] is not None and r["V"] <= 1.0:
                return {"rule": "SUCCESS", "at": now, "batch": b["k"], "case": r["case"], "V": r["V"],
                        "detail": f"V {r['V']:.4f} <= 1 on the physics model, batch {b['k']} row {r['row']}"}
    if s["runs_used"] >= c["budget_runs"]:
        return {"rule": "BUDGET", "at": now, "runs_used": s["runs_used"],
                "detail": f"{s['runs_used']} runs spent of {c['budget_runs']}; inconclusive, not exhaustion"}
    K = c["plateau_k"]
    if len(ingested) >= K:
        last = ingested[-1]["k"]
        first_of_window = ingested[-K]["k"]
        before = best_so_far(s, upto=first_of_window - 1)["V"]
        after = best_so_far(s, upto=last)["V"]
        gain = before - after
        pf = ingested[-1].get("p_feasible_max_admissible")
        if gain < c["plateau_delta"] and pf is not None and pf < c["plateau_eps"]:
            return {"rule": "PLATEAU", "at": now, "best_V_before_window": before, "best_V": after,
                    "gain_over_window": gain, "window_batches": [b["k"] for b in ingested[-K:]],
                    "p_feasible_max_admissible": pf,
                    "detail": (f"best V improved by {gain:.4g} over the last {K} batches (< "
                               f"{c['plateau_delta']:g}) and the largest predicted P(V <= 1) is "
                               f"{pf:.3g} (< {c['plateau_eps']:g})")}
    return None


def training_set(s: Dict[str, Any], upto: Optional[int] = None):
    """The cumulative (X, Y rows): the base ensemble, then every ingested batch's pick rows."""
    c = s["config"]
    X = np.loadtxt(c["x_matrix"], ndmin=2)
    st = vb.state_column(load_decl(c["viability"]))
    keep = ["case", "status"] + list(c["only"]) + ([st] if st else [])
    rows = [{k: r.get(k, "") for k in keep} for r in read_csv(c["y_matrix"])]
    n = len(X)
    for b in s["batches"]:
        if upto is not None and b["k"] > upto:
            break
        if b["status"] != "ingested":
            continue
        Xb = np.loadtxt(b["matrix"], ndmin=2)
        for r in b["rows"]:
            if r["role"] != "pick":
                continue
            n += 1
            X = np.vstack([X, Xb[r["row"] - 1]])
            rows.append({"case": str(n), "status": r["status"],
                         **{t: ("" if not np.isfinite(r["values"][t]) else repr(r["values"][t]))
                            for t in c["only"]},
                         **({st: ("" if not np.isfinite(r["state"]) else repr(r["state"]))} if st else {})})
            r["case"] = n
    return X, rows


# =============================================================================
# Steps
# =============================================================================

def cmd_init(a) -> int:
    case_dir = pathlib.Path(a.case_dir)
    sp = state_path(case_dir, a.round)
    if sp.exists() and not a.force:
        raise _refuse(f"{sp} exists; a loop is already recorded for round {a.round} (--force replaces it)")
    for f in (a.x_matrix, a.y_matrix, a.param_list, a.targets, a.round_config, a.binary_manifest, a.launcher):
        if not pathlib.Path(f).is_file():
            raise _refuse(f"{f} does not exist")
    for name, v in (("--plateau-delta", a.plateau_delta), ("--plateau-eps", a.plateau_eps)):
        if not v > 0:
            raise _refuse(f"{name} must be positive")
    if a.plateau_k < 1 or a.budget_runs < 1 or a.q < 1:
        raise _refuse("--plateau-k, --budget-runs and --q must be at least 1")
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    targets = load_targets(a.targets, names=only)
    try:
        vpath = (vb.default_declaration(a.viability, a.targets) if a.viability
                 else case_dir / "config" / "viability.yaml")
        decl = vb.load_declaration(vpath)
        vb.require_declaration(decl, vb.scored_targets(a.targets), vb.case_dir_of(vpath))
    except vb.DeclarationError as exc:
        raise _refuse(str(exc)) from None
    binary = bo_loop.resolve_binary(a.training_binary, a.binary_manifest)
    # the incumbent of the base data, as bo_loop will see it
    X = np.loadtxt(a.x_matrix, ndmin=2)
    rows = read_csv(a.y_matrix)
    sc = score_rows(rows, only, targets, decl)
    in_design = [i for i, r in enumerate(rows) if 1 <= int(r["case"]) <= len(X)]
    refuse_unresolved([sc[i] for i in in_design], [rows[i]["case"] for i in in_design],
                      "the loop starts")
    best = None
    for r, q in zip(rows, sc):
        c = int(r["case"])
        if 1 <= c <= len(X) and q["viable"] and q["V"] is not None and (best is None or q["V"] < best[1]):
            best = (c, q["V"], q["binding"])
    if best is None:
        raise _refuse(f"{a.y_matrix} has no viable row with a design row; nothing to start from")
    v0 = a.v0_case if a.v0_case is not None else best[0]
    base_v0 = next((r for r in rows if int(r["case"]) == v0), None)
    if base_v0 is None or not 1 <= v0 <= len(X):
        raise _refuse(f"--v0-case {v0} has no row in both the design and the Y matrix")
    loop_dir = pathlib.Path(a.loop_dir)
    if loop_dir.resolve().parent != (case_dir / "memory" / "phase_results").resolve():
        raise _refuse(f"--loop-dir must be a stem directly under {case_dir}/memory/phase_results/: the run "
                      f"gate looks for the batch's archived run files in <that stem>/submit_scripts/")
    loop_dir.mkdir(parents=True, exist_ok=True)
    s = {"schema": SCHEMA, "stage": "docs/42 S4", "state_path": str(sp.resolve()),
         "case_dir": str(case_dir.resolve()), "round": a.round, "cycle": a.cycle,
         "loop_dir": str(loop_dir.resolve()),
         "config": {"x_matrix": str(pathlib.Path(a.x_matrix).resolve()),
                    "y_matrix": str(pathlib.Path(a.y_matrix).resolve()),
                    "param_list": str(pathlib.Path(a.param_list).resolve()),
                    "targets": str(pathlib.Path(a.targets).resolve()), "only": only,
                    "viability": str(pathlib.Path(vpath).resolve()),
                    "round_config": str(pathlib.Path(a.round_config).resolve()),
                    "training_binary": a.training_binary, "binary_archived_path": binary["archived_path"],
                    "binary_manifest": str(pathlib.Path(a.binary_manifest).resolve()),
                    "salib_problem": str(pathlib.Path(a.salib_problem).resolve()) if a.salib_problem else None,
                    "launcher": str(pathlib.Path(a.launcher).resolve()),
                    "q": a.q, "n_cand": a.n_cand, "max_points": a.max_points, "keep_best": a.keep_best,
                    "seed0": a.seed0, "budget_runs": a.budget_runs, "plateau_delta": a.plateau_delta,
                    "plateau_k": a.plateau_k, "plateau_eps": a.plateau_eps,
                    "v0_case": v0, "v0_rtol": a.v0_rtol},
         # A case with no declaration file runs on the default (viability.py): recorded, not hashed.
         "inputs_sha256": {k: (bo_loop.sha256_file(v) if v is not None else "absent: collapse rule none (default)")
                           for k, v in (("x_matrix", a.x_matrix), ("y_matrix", a.y_matrix),
                                        ("param_list", a.param_list), ("targets", a.targets),
                                        ("launcher", a.launcher),
                                        ("viability", None if decl.get("_default") else vpath))},
         "base": {"n_design_rows": int(len(X)), "V_star": float(best[1]), "V_star_case": int(best[0]),
                  "V_star_binding": best[2]},
         "batches": [], "runs_used": 0, "verdict": None, "history": []}
    _log(s, f"init: base incumbent case {best[0]} at V {best[1]:.4f}; V0 control case {v0}")
    save_state(s)
    print(f"loop state: {_rel(sp)}; base incumbent case {best[0]}, V {best[1]:.4f} ({best[2]}); "
          f"budget {a.budget_runs} runs; next: `propose`, a heavy step (the GP fit) best run as a batch job")
    return 0


def cmd_propose(a) -> int:
    s = load_state(a.state)
    if s.get("verdict"):
        raise _refuse(f"the loop has a verdict ({s['verdict']['rule']}): {s['verdict']['detail']}")
    if s["batches"] and s["batches"][-1]["status"] != "ingested":
        b = s["batches"][-1]
        raise _refuse(f"batch {b['k']} is {b['status']!r}; ingest it before proposing the next")
    c = s["config"]
    k = len(s["batches"]) + 1
    want_v0 = k == 1
    room = c["budget_runs"] - s["runs_used"] - (1 if want_v0 else 0)
    if room < 1:
        s["verdict"] = {"rule": "BUDGET", "at": datetime.now().isoformat(timespec="seconds"),
                        "runs_used": s["runs_used"],
                        "detail": f"no room for another batch within {c['budget_runs']} runs"}
        save_state(s)
        print(f"VERDICT BUDGET: {s['verdict']['detail']}")
        return VERDICT_EXIT
    q = min(c["q"], room)
    bdir = pathlib.Path(s["loop_dir"]) / f"batch_{k:02d}"
    if bdir.exists() and any(bdir.iterdir()) and not a.force:
        raise _refuse(f"{bdir} exists and is not empty (--force reuses it)")
    bdir.mkdir(parents=True, exist_ok=True)
    X, rows = training_set(s)
    np.savetxt(bdir / "train_x.txt", X)
    st = vb.state_column(load_decl(c["viability"]))
    with open(bdir / "train_y.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["case", "status"] + list(c["only"]) + ([st] if st else []))
        w.writeheader()
        w.writerows(rows)
    out = bdir / "proposal"
    argv = ["--x-matrix", str(bdir / "train_x.txt"), "--y-matrix", str(bdir / "train_y.csv"),
            "--param-list", c["param_list"], "--targets", c["targets"], "--only", ",".join(c["only"]),
            "--round-config", c["round_config"], "--training-binary", c["training_binary"],
            "--binary-manifest", c["binary_manifest"], "--q", str(q), "--n-cand", str(c["n_cand"]),
            "--keep-best", str(c["keep_best"]), "--seed", str(c["seed0"] + k), "--out", str(out),
            "--viability", c["viability"], "--dry-run"] + (["--force"] if a.force else [])
    if c["max_points"]:
        argv += ["--max-points", str(c["max_points"])]
    if c["salib_problem"]:
        argv += ["--salib-problem", c["salib_problem"]]
    code = bo_loop.main(argv)
    b = {"k": k, "dir": str(bdir), "proposal_dir": str(out), "bo_loop_exit": code, "has_v0": want_v0,
         "seed": c["seed0"] + k, "n_train_rows": len(rows), "proposed_at": datetime.now().isoformat(timespec="seconds")}
    meta_p = out / bo_loop.META_FILE
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    pf = (meta.get("diagnostics") or {}).get("p_feasible") or {}
    b["p_feasible_max_admissible"] = pf.get("max_admissible")
    b["p_feasible_max_any"] = pf.get("max_any")
    b["proposal_status"] = meta.get("outcome") or meta.get("proposal_status")
    mpath = out / bo_loop.MATRIX_FILE
    # Exits 3 (cold start), 4 (degenerate acquisition) and 7 (shortfall) still write picks, from the
    # BO's own maximin fallback where the acquisition carried no ranking: those are run, and the
    # outcome is recorded with the batch. 5 and 6 write none, and a loop with nothing to run halts.
    if not mpath.exists() or np.loadtxt(mpath, ndmin=2).size == 0:
        b["status"] = "no_proposal"
        b["halt_reason"] = (f"bo_loop exit {code} ({b['proposal_status']}): no batch to run; see "
                            f"{_rel(out / bo_loop.NOTES_FILE)}")
        s["batches"].append(b)
        _log(s, f"batch {k}: {b['halt_reason']}")
        s["verdict"] = decide(s)
        save_state(s)
        print(f"VERDICT HALTED: {b['halt_reason']}")
        return VERDICT_EXIT
    P = np.loadtxt(mpath, ndmin=2)
    if want_v0:
        X0 = np.loadtxt(c["x_matrix"], ndmin=2)
        P = np.vstack([P, X0[c["v0_case"] - 1]])
    np.savetxt(bdir / "batch_matrix.txt", P)
    b.update(matrix=str(bdir / "batch_matrix.txt"), n_rows=int(len(P)), n_picks=int(len(P) - want_v0),
             status="proposed")
    s["batches"].append(b)
    _log(s, f"batch {k}: proposed {b['n_picks']} picks{' + V0' if want_v0 else ''} (bo_loop exit {code}); "
            f"largest predicted P(V<=1) {b['p_feasible_max_admissible']}")
    save_state(s)
    print(f"batch {k}: {b['n_picks']} picks{' + the V0 control' if want_v0 else ''} in {_rel(bdir / 'batch_matrix.txt')}; "
          f"next: `stage` (R2 config sourced)")
    return 0


def _run(cmd: List[str], log: List[str]) -> None:
    log.append("$ " + " ".join(shlex.quote(x) for x in cmd))
    p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    log.append((p.stdout + p.stderr).strip()[-4000:])
    if p.returncode != 0:
        raise _refuse(f"{cmd[1] if len(cmd) > 1 else cmd[0]} failed ({p.returncode}):\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}")


def cmd_stage(a) -> int:
    s = load_state(a.state)
    b = _batch(s)
    _require(b, "proposed", "stage")
    c = s["config"]
    out_dir = os.environ.get("A2MC_OUTPUT_DIR")
    pattern = os.environ.get("A2MC_CASE_NAME_PATTERN")
    if not out_dir or not pattern:
        raise _refuse("source the round config first: A2MC_OUTPUT_DIR and A2MC_CASE_NAME_PATTERN are not set")
    run_root = pathlib.Path(a.run_root or f"{out_dir}_BOloop_r{s['round']:02d}_b{b['k']:02d}")
    if run_root.exists():
        raise _refuse(f"{run_root} exists; a batch needs a fresh run root, since the materialiser "
                      f"overwrites an existing case directory")
    log: List[str] = []
    py = sys.executable
    _run([py, "scripts/materialize_adapter_ensemble.py", "--param-list", c["param_list"],
          "--matrix", b["matrix"], "--run-root", str(run_root), "--case-pattern", pattern,
          "--start", "1", "--end", str(b["n_rows"])], log)
    _run([py, "scripts/validate_ecosim_ensemble.py", "--param-list", c["param_list"],
          "--matrix", b["matrix"], "--run-root", str(run_root), "--case-pattern", pattern,
          "--no-submit-check"], log)
    cases = [run_root / pattern.replace("{N}", str(i)) for i in range(1, b["n_rows"] + 1)]
    missing = [str(d) for d in cases if not (d / "submit.sh").is_file()]
    if missing:
        raise _refuse(f"{len(missing)} staged case(s) have no submit.sh, e.g. {missing[0]}")
    wrong = [str(d) for d in cases if c["binary_archived_path"] not in (d / "submit.sh").read_text()]
    if wrong:
        raise _refuse(f"{len(wrong)} staged case(s) do not bind the training binary "
                      f"{c['binary_archived_path']} (e.g. {wrong[0]}); point the model's binary "
                      f"setting at it and stage again into a fresh run root")
    run_files = sorted(f for f in cases[0].iterdir() if f.is_file() and RUN_FILE.search(f.name))
    if not run_files:
        raise _refuse(f"{cases[0]} holds no namelist or deck (*.nml, *.in, *.xml); the run gate needs one "
                      f"archived for a run-root submission")
    (run_root / "logs").mkdir(exist_ok=True)
    sub = pathlib.Path(s["loop_dir"]) / "submit_scripts"
    sub.mkdir(exist_ok=True)
    # The run gate's archive: the launcher byte-identical, plus case 1's submit script and run files.
    shutil.copy2(c["launcher"], sub / pathlib.Path(c["launcher"]).name)
    shutil.copy2(cases[0] / "submit.sh", sub / f"b{b['k']:02d}_case1.submit.sh")
    for f in run_files:
        shutil.copy2(f, sub / f"b{b['k']:02d}_case1.{f.name}")
    pathlib.Path(b["dir"], "stage_output.txt").write_text("\n".join(log) + "\n")
    b.update(status="staged", run_root=str(run_root), case_pattern=pattern,
             staged_at=datetime.now().isoformat(timespec="seconds"))
    _log(s, f"batch {b['k']}: staged {b['n_rows']} cases in {run_root}")
    save_state(s)
    print(f"batch {b['k']}: {b['n_rows']} cases staged and validated in {run_root}; every submit.sh binds "
          f"{c['training_binary']}; next: `submit`")
    return 0


def cmd_submit(a) -> int:
    s = load_state(a.state)
    b = _batch(s)
    _require(b, "staged", "submit")
    c = s["config"]
    rec = f"BOloop_r{s['round']:02d}_b{b['k']:02d}"
    loop_dir = pathlib.Path(s["loop_dir"])
    stem = loop_dir.name
    case_dir = _rel(s["case_dir"])
    settle = (f"{shlex.quote(sys.executable)} {REPO}/tools/record_run_status.py settle --case-dir "
              f"{s['case_dir']} --round {s['round']}")
    kk = f"{b['k']:02d}"
    purpose = (f"BO closed loop (docs/42 S4), batch {b['k']}: {b['n_picks']} proposed parameter sets"
               + (" and the V0 control" if b["has_v0"] else ""))
    differences = "the round base EXCEPT the sampled parameters = the rows of " + _rel(b["matrix"])
    override = "BO closed loop: runs on the binary its training data came from, " + c["training_binary"]
    q = shlex.quote
    # ONE command line with tools/submit_run.py on it, for the agent to run as it stands. Wrapped in
    # a script (`bash file.sh`) it would go around the run gate, which reads the command line.
    cmd = (f"source {q(c['round_config'])} && A2MC_OUTPUT_DIR={q(b['run_root'])} {q(sys.executable)} "
           f"tools/submit_run.py --case-dir {case_dir} --round {s['round']} --cycle {s['cycle']} "
           f"--case {rec} --stem {stem} --purpose {q(purpose)} --differences {q(differences)} "
           f"--binary {q(c['binary_archived_path'])} --binary-override {q(override)} "
           f"--run-root {q(b['run_root'])} --field case_prefix={q(b['case_pattern'].split('{N}')[0])} "
           f"-- --array=1-{b['n_rows']} --job-name=bo_loop_b{kk} "
           f"--output={q(b['run_root'] + '/logs/%x_%A_%a.out')} {q(_rel(c['launcher']))}")
    path = pathlib.Path(b["dir"]) / "submit_command.txt"
    path.write_text(cmd + "\n")
    b.update(status="submit_ready", record=rec, submit_command=str(path), settle_command=settle)
    _log(s, f"batch {b['k']}: submit command written to {path}")
    save_state(s)
    print(f"batch {b['k']}: run this from the repo root, as one command (it submits {b['n_rows']} array "
          f"tasks as ledger record {rec} and prints the job id):\n\n{cmd}\n\n"
          f"then: bo_closed_loop.py watch --state {_rel(s['state_path'])} --job-id <that id>")
    return 0


def cmd_watch(a) -> int:
    """Start the array watcher on a submitted batch, with the ledger's settle command as its end hook."""
    s = load_state(a.state)
    b = _batch(s)
    _require(b, "submit_ready", "watch")
    if not re.fullmatch(r"\d+", a.job_id):
        raise _refuse(f"--job-id {a.job_id!r} is not a SLURM job id")
    kk = f"{b['k']:02d}"
    watch = pathlib.Path(s["loop_dir"]) / "watch"
    watch.mkdir(exist_ok=True)
    state_file, log_file = watch / f"state_b{kk}.json", watch / f"watch_b{kk}.log"
    argv = [str(REPO / "tools" / "watch_slurm_array.sh"), "-j", a.job_id, "-n", str(b["n_rows"]),
            "-s", str(state_file), "-i", str(a.interval), "-l", str(pathlib.Path(b["run_root"]) / "logs"),
            "-X", f"{b['settle_command']} --job-id {a.job_id}"]
    with open(log_file, "a") as out:
        proc = subprocess.Popen(argv, cwd=REPO, stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, start_new_session=True)
    b.update(status="watching", job_id=a.job_id, watcher_pid=proc.pid, watch_state=str(state_file),
             watch_log=str(log_file))
    _log(s, f"batch {b['k']}: job {a.job_id} watched by pid {proc.pid}")
    save_state(s)
    print(f"batch {b['k']}: job {a.job_id} watched (pid {proc.pid}); arm a Monitor on {_rel(log_file)} and "
          f"check the heartbeat with tools/check_watcher_state.py {_rel(state_file)}. "
          f"Then `ingest` once the record is settled.")
    return 0


def _ledger_record(s: Dict[str, Any], name: str) -> Dict[str, Any]:
    from tools import record_run_status as rrs
    data = rrs.load(s["case_dir"], s["round"])
    r = next((x for x in data["records"] if x.get("case") == name), None)
    if r is None:
        raise _refuse(f"no ledger record {name} in round {s['round']}; was the batch submitted with "
                      f"the command in its submit_command.txt?")
    return r


def cmd_ingest(a) -> int:
    s = load_state(a.state)
    b = _batch(s)
    _require(b, "watching", "ingest")
    c = s["config"]
    if not a.y_batch:
        r = _ledger_record(s, b["record"])
        if str(r.get("job_id")) != str(b["job_id"]):
            raise _refuse(f"ledger record {b['record']} carries job {r.get('job_id')}, but `watch` was given "
                          f"job {b['job_id']}; the watcher and its settle hook are on the wrong job")
        if r.get("status") in OPEN:
            raise _refuse(f"ledger record {b['record']} (job {r.get('job_id')}) is {r.get('status')!r}; "
                          f"settle it first (tools/record_run_status.py settle)")
        if c["training_binary"] not in str(r.get("binary", "")):
            raise _refuse(f"ledger record {b['record']} ran on {r.get('binary')!r}, not the training "
                          f"binary {c['training_binary']}; its results cannot join the training data")
        y_path = pathlib.Path(b["dir"]) / "y_batch.csv"
        log: List[str] = []
        _run([sys.executable, "scripts/extract_flat_ensemble_targets.py", "--run-root", b["run_root"],
              "--case-pattern", b["case_pattern"], "--targets", c["targets"], "--first", "1",
              "--last", str(b["n_rows"]), "--out", str(y_path)], log)
        pathlib.Path(b["dir"], "extract_output.txt").write_text("\n".join(log) + "\n")
    else:
        y_path = pathlib.Path(a.y_batch)
    rows = read_csv(y_path)
    byc = {int(r["case"]): r for r in rows}
    if sorted(byc) != list(range(1, b["n_rows"] + 1)):
        raise _refuse(f"{y_path} must carry cases 1..{b['n_rows']} exactly once; it has {sorted(byc)[:8]}...")
    rows = [byc[i] for i in range(1, b["n_rows"] + 1)]
    targets = load_targets(c["targets"], names=c["only"])
    scored = score_rows(rows, c["only"], targets, load_decl(c["viability"]))
    out_rows = []
    for i, (r, q) in enumerate(zip(rows, scored), start=1):
        role = "v0" if (b["has_v0"] and i == b["n_rows"]) else "pick"
        out_rows.append({"row": i, "role": role, "case": None, **q})
    # An unresolved pick is fixed and rerun, then the batch is ingested again; the V0 row has its own
    # gate below. Nothing is recorded and no run is counted until then.
    picks_i = [i for i, r in enumerate(out_rows) if r["role"] == "pick"]
    refuse_unresolved([scored[i] for i in picks_i], [f"batch row {i + 1}" for i in picks_i],
                      f"batch {b['k']} is ingested (pass the re-extracted Y matrix with --y-batch)")
    if b["has_v0"]:
        base = next(r for r in read_csv(c["y_matrix"]) if int(r["case"]) == c["v0_case"])
        g = v0_gate(out_rows[-1], base, c["only"], c["v0_rtol"])
        b["v0_gate"] = g
        if not g["passed"]:
            b.update(status="v0_failed", rows=out_rows,
                     halt_reason=f"V0 gate failed on batch {b['k']}: {g['reason']}")
            s["runs_used"] += b["n_rows"]
            s["verdict"] = decide(s)
            _log(s, b["halt_reason"])
            save_state(s)
            print(f"VERDICT HALTED: {b['halt_reason']}")
            return VERDICT_EXIT
    b.update(status="ingested", rows=out_rows, y_batch=str(y_path),
             ingested_at=datetime.now().isoformat(timespec="seconds"))
    picks = [r for r in out_rows if r["role"] == "pick" and r["viable"] and r["V"] is not None]
    b["best_V"] = min((r["V"] for r in picks), default=None)
    s["runs_used"] += b["n_rows"]
    training_set(s)                       # assigns each ingested pick its cumulative case number
    best = best_so_far(s)
    _log(s, f"batch {b['k']}: ingested; best V in batch {b['best_V']}; best so far {best['V']:.4f} ({best['source']})")
    verdict = decide(s)
    if verdict:
        s["verdict"] = verdict
        if verdict["rule"] == "PLATEAU":
            write_evidence_pack(s, verdict)
    save_state(s)
    print(f"batch {b['k']}: ingested {len(out_rows)} rows ({len(picks)} viable picks"
          f"{', V0 reproduced' if b['has_v0'] else ''}); best V in the batch {b['best_V']}, best so far "
          f"{best['V']:.4f} ({best['source']})")
    if verdict:
        print(f"VERDICT {verdict['rule']}: {verdict['detail']}")
        return VERDICT_EXIT
    print("no stopping rule fired; next: `propose`")
    return 0


def write_evidence_pack(s: Dict[str, Any], verdict: Dict[str, Any]) -> None:
    """docs/42 section 7: what a PLATEAU claims, and everything a reader needs to challenge it."""
    c = s["config"]
    names, lower, upper = bo_loop.read_param_list(c["param_list"])
    best = best_so_far(s)
    X, rows = training_set(s)
    targets = load_targets(c["targets"], names=c["only"])
    row = next(r for r in rows if int(r["case"]) == best["case"])
    v = {t.name: abs(_num(row[t.name]) - t.observed) / (t.uncertainty * t.observed) for t in targets}
    x_best = X[best["case"] - 1]
    pack = {"verdict": verdict, "runs_spent": s["runs_used"], "batches": len(s["batches"]),
            "subspace": [{"name": n, "lower": float(lo), "upper": float(hi)} for n, lo, hi in zip(names, lower, upper)],
            "best": {"V": best["V"], "source": best["source"], "binding": best["binding"], "v_by_target": v,
                     "parameters": {n: float(x) for n, x in zip(names, x_best)}},
            "nearest_miss": {"distance_beyond_the_box_in_band_units": best["V"] - 1.0,
                             "targets_outside_their_band": {k: val for k, val in v.items() if val > 1.0}},
            "predicted_feasibility": {"max_admissible_latest": verdict.get("p_feasible_max_admissible"),
                                      "max_any_latest": s["batches"][-1].get("p_feasible_max_any"),
                                      "note": ("a point estimate from independent per-target posteriors; "
                                               "independence ignores correlation between targets")},
            "best_V_by_batch": [{"batch": b["k"], "best_V": b.get("best_V"),
                                 "p_feasible_max_admissible": b.get("p_feasible_max_admissible")}
                                for b in s["batches"]]}
    d = pathlib.Path(s["loop_dir"])
    (d / "evidence_pack.json").write_text(json.dumps(pack, indent=1) + "\n")
    md = [f"# Evidence pack: the BO closed loop plateaued (round {s['round']})", "",
          f"**Verdict:** {verdict['detail']}.", "",
          f"**Runs spent:** {s['runs_used']} over {len(s['batches'])} batches.", "",
          f"**Best V on the physics model:** {best['V']:.4f} ({best['source']}), binding {best['binding']}.", "",
          "| target | v (band units) |", "|---|---|"] + [f"| {k} | {val:.3f} |" for k, val in v.items()] + [
          "", f"**Subspace searched:** {len(names)} parameters, bounds in `{_rel(c['param_list'])}`.",
          "", "This pack is the empirical basis for a redesign or a move to model development, not a "
          "self-declared exhaustion: a reader can challenge the subspace, the thresholds or the surrogate."]
    (d / "evidence_pack.md").write_text("\n".join(md) + "\n")


def cmd_decide(a) -> int:
    s = load_state(a.state)
    v = decide(s)
    if v and not s.get("verdict"):
        s["verdict"] = v
        if v["rule"] == "PLATEAU":
            write_evidence_pack(s, v)
        save_state(s)
    if v:
        print(f"VERDICT {v['rule']}: {v['detail']}")
        return VERDICT_EXIT
    best = best_so_far(s)
    print(f"continue: best V {best['V']:.4f} ({best['source']}), {s['runs_used']} of "
          f"{s['config']['budget_runs']} runs spent")
    return 0


def cmd_status(a) -> int:
    s = load_state(a.state)
    best = best_so_far(s)
    print(f"BO closed loop, round {s['round']}: {len(s['batches'])} batch(es), {s['runs_used']} of "
          f"{s['config']['budget_runs']} runs; best V {best['V']:.4f} ({best['source']})")
    for b in s["batches"]:
        print(f"  batch {b['k']:2d}  {b['status']:13s} picks {b.get('n_picks', '-')}  best V {b.get('best_V')}  "
              f"P(V<=1) max {b.get('p_feasible_max_admissible')}")
    if s.get("verdict"):
        print(f"verdict: {s['verdict']['rule']}: {s['verdict']['detail']}")
    return 0


# =============================================================================
# CLI
# =============================================================================

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="record the base ensemble, settings and stopping thresholds")
    i.add_argument("--case-dir", required=True)
    i.add_argument("--round", type=int, required=True)
    i.add_argument("--cycle", type=int, default=0)
    i.add_argument("--loop-dir", required=True, help="a phase_results stem that holds every batch")
    for f in ("--x-matrix", "--y-matrix", "--param-list", "--targets", "--round-config",
              "--training-binary", "--binary-manifest", "--launcher"):
        i.add_argument(f, required=True)
    i.add_argument("--only", required=True, help="comma-separated scored targets")
    i.add_argument("--viability", default=None,
                   help="the case's viability declaration (default: <case-dir>/config/viability.yaml)")
    i.add_argument("--salib-problem")
    i.add_argument("--q", type=int, default=16)
    i.add_argument("--n-cand", type=int, default=4096)
    i.add_argument("--max-points", type=int, default=None)
    i.add_argument("--keep-best", type=int, default=50)
    i.add_argument("--seed0", type=int, default=1000, help="batch k proposes with seed seed0 + k")
    i.add_argument("--budget-runs", type=int, required=True)
    i.add_argument("--plateau-delta", type=float, required=True)
    i.add_argument("--plateau-k", type=int, required=True)
    i.add_argument("--plateau-eps", type=float, required=True)
    i.add_argument("--v0-case", type=int, default=None, help="default: the base incumbent")
    i.add_argument("--v0-rtol", type=float, default=1e-9)
    i.add_argument("--force", action="store_true")
    for name in ("propose", "stage", "submit", "watch", "ingest", "decide", "status"):
        p = sub.add_parser(name)
        p.add_argument("--state", required=True)
        if name in ("propose",):
            p.add_argument("--force", action="store_true")
        if name == "stage":
            p.add_argument("--run-root", default=None)
        if name == "watch":
            p.add_argument("--job-id", required=True, help="the id the submit command printed")
            p.add_argument("--interval", type=int, default=300, help="watcher poll seconds")
        if name == "ingest":
            p.add_argument("--y-batch", default=None,
                           help="an already-extracted Y matrix for the batch, cases 1..n (skips extraction)")
    a = ap.parse_args(argv)
    return {"init": cmd_init, "propose": cmd_propose, "stage": cmd_stage, "submit": cmd_submit, "watch": cmd_watch,
            "ingest": cmd_ingest, "decide": cmd_decide, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
