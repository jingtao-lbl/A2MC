#!/usr/bin/env python
"""The record of one surrogate build: its declarations, its attempts, its one final test and its exit.

visibility: public

A surrogate build repeats attempts until it ends at a named exit (`build-surrogate`, the build loop;
`docs/49_Surrogate_Build_Loop_Plan.md`, Section 5.5). Each attempt still writes its own case log and
stem folder; this ledger indexes them and holds the verdicts, so what was tried, against which bar,
and what it showed is in one place rather than spread across a dozen logs. It lives at
`use_cases/<Model>_<Case>/memory/surrogate_builds/<build_id>.json`, one file per build, and is saved
after every command, so an interrupted build resumes from `next`.

Commands:
  open            the use mode and scope; the training, validation and final-test partitions; every
                  input with its class; whether management or disturbance events apply; the bar
  attempt         one change, its bar (written BEFORE the fit), arms, seeds, stem, inputs added
  close-attempt   the diagnosis report, the mechanism, the verdict on validation, and the three
                  questions every attempt answers (a reusable script, an unnamed mechanism, a defect)
  final-test      the build's one read of its final test, from an acceptance report written with
                  `scripts/write_trajectory_acceptance.py --final-test --ledger <this file>`
  set-final-test  a new final test after a failed one, which has been read and is now validation
  exit            which of the five exits, with its evidence and the build's three answers
  reopen          withdraw an exit whose ground was taken away, so the build uses the attempts it has
                  left; the reason and who decided are recorded, and the withdrawn exit is kept
  next            what to do next

Refusals:
  * a model-generated state (soil carbon, standing biomass) as an input, except in an attempt marked
    diagnostic, whose artifact can never be promoted; a carried state is declared as carried;
  * a second open attempt, an attempt past the limit, or any change after the exit, unless the
    exit is withdrawn by `reopen`, which itself refuses an accepted build (exit 1 or 5), a build with
    no attempts left, and a reopening that names no reason or no decider;
  * a close-attempt with no pre-set bar, no diagnosis report, an unanswered question, or a diagnosis
    that read the final test, was not checked against this ledger, or does not say whether each
    arm's windows start blind (and, where they do, what that costs);
  * a final-test read with no frozen weights' hashes, on weights other than the artifact's, on a
    partition other than the declared one, or a second read of the same final test;
  * an exit its evidence does not support (exit 1 or 5 with no passed final test; exit 4 below the
    limit).

The limit is `A2MC_MAX_SURROGATE_ATTEMPTS`, from the environment or else the machine config, and is
recorded at `open`.

Usage:
    python tools/surrogate_build_ledger.py open <ledger.json> --use-mode online_inference \
        --scope "new conditions" --final-test-years 2024 2024 --validation "lattice, 2020-2021" \
        --training "8180 cases, 2006-2019" --input "theta:parameter:the 61 sampled parameters" \
        --input "weather:prescribed driver:climate file" --events management --bar "within-case R2 >= 0.9"
    python tools/surrogate_build_ledger.py attempt <ledger.json> --change "..." --bar "..." --stem <stem>
    python tools/surrogate_build_ledger.py close-attempt <ledger.json> --diagnosis <stem>/diagnosis.json \
        --mechanism "missing driver" --verdict failed --script none --skill none --defect none
    python tools/surrogate_build_ledger.py final-test <ledger.json> --artifact <dir>
    python tools/surrogate_build_ledger.py exit <ledger.json> --exit 1 --evidence "..." --script ... --skill ... --defect ...
    python tools/surrogate_build_ledger.py next <ledger.json>

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

INPUT_CLASSES = ("parameter", "prescribed driver", "known initial state", "observation",
                 "model-generated state")
MECHANISMS = ("training procedure", "missing driver", "a state the inputs do not carry",
              "extrapolation in conditions", "accuracy of the joint objective", "resolution of the bar")
EXITS = {1: "accepted", 2: "resolution-limited under the tested error model", 3: "the limit is in the ensemble",
         4: "attempt limit", 5: "scope narrowed"}
EVENTS = ("management", "disturbance", "none")
LIMIT_VAR = "A2MC_MAX_SURROGATE_ATTEMPTS"
_CONFIG_FILES = ("a2mc_noncime_config.sh", "a2mc_config.sh")


class Refused(SystemExit):
    def __init__(self, msg: str):
        super().__init__(f"REFUSING: {msg}")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def attempt_limit() -> Tuple[int, str]:
    """The attempt limit and where it came from: the environment, else the machine config."""
    v = os.environ.get(LIMIT_VAR)
    if v:
        return int(v), f"${LIMIT_VAR} in the environment"
    for name in _CONFIG_FILES:
        p = REPO / name
        if p.is_file():
            m = re.search(rf"^\s*export\s+{LIMIT_VAR}=(\d+)", p.read_text(), re.M)
            if m:
                return int(m.group(1)), f"{name}"
    raise Refused(f"{LIMIT_VAR} is set nowhere: export it, or source the machine config")


def load(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        raise Refused(f"no ledger at {path}; open the build first")
    return json.loads(path.read_text())


def save(path: Path, led: Dict[str, Any], command: str, summary: str) -> None:
    """Write atomically: a build killed mid-save keeps its previous ledger, never half of one."""
    led["updated"] = _now()
    led.setdefault("history", []).append({"at": led["updated"], "command": command, "summary": summary})
    tmp = path.with_name(path.name + ".partial")
    tmp.write_text(json.dumps(led, indent=1) + "\n")
    os.replace(tmp, path)


def _parse_input(spec: str) -> Dict[str, str]:
    parts = spec.split(":", 2)
    if len(parts) != 3 or parts[1] not in INPUT_CLASSES:
        raise Refused(f"--input {spec!r}: give NAME:CLASS:SOURCE with CLASS one of {list(INPUT_CLASSES)}")
    return {"name": parts[0], "class": parts[1], "source": parts[2]}


def _partition(cases: Optional[List[str]], years: Optional[List[int]]) -> Optional[Dict[str, Any]]:
    if not cases and not years:
        return None
    return {"cases": cases or "all",
            "periods": [[f"{years[0]}-01-01", f"{years[1]}-12-31"]] if years else "all"}


def _open_attempt(led: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return next((a for a in led["attempts"] if not a.get("closed")), None)


def _check_live(led: Dict[str, Any]) -> None:
    if led.get("exit"):
        raise Refused(f"the build already ended at exit {led['exit']['n']} ({led['exit']['name']}); "
                      "open a new build to continue")


def _answers(a: argparse.Namespace) -> Dict[str, str]:
    ans = {"script": a.script, "skill": a.skill, "defect": a.defect}
    missing = [k for k, v in ans.items() if not (v or "").strip()]
    if missing:
        raise Refused(f"unanswered question(s) {missing}. Every attempt and every exit answers all three: "
                      "did it write a script another build will need (--script), find a mechanism or trap "
                      "the skill does not name (--skill), find a defect in the module or tools (--defect)? "
                      "'none' is an answer")
    return {k: v.strip() for k, v in ans.items()}


# ------------------------------------------------------------------------------------------------
# commands
# ------------------------------------------------------------------------------------------------

def _viability_declaration(path: Path, a) -> Dict[str, Any]:
    """The case's viability declaration, recorded with its hash (`models/surrogate/viability.py`):
    which finished runs count as a collapse of the modelled system, and each output's physical
    limits. By default the case's own `config/viability.yaml`, the case being the folder above
    `memory/surrogate_builds/`. A build recorded after the fact may predate the rule."""
    import hashlib
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from models.surrogate.viability import (DeclarationError, case_dir_of, default_declaration,
                                            load_declaration, require_declaration)
    try:
        # a given path is checked here, outside --backfill's tolerance: a misspelled one is a mistake
        # in this command, not a build that predates the rule
        vpath = (default_declaration(a.viability) if a.viability
                 else path.resolve().parents[2] / "config" / "viability.yaml")
    except DeclarationError as exc:
        raise Refused(str(exc))
    try:
        decl = load_declaration(vpath)
        require_declaration(decl, (), case_dir_of(vpath))
    except DeclarationError as exc:
        if a.backfill:
            return {"declaration": None, "note": f"not declared: the build was recorded after the fact ({exc})"}
        raise Refused(str(exc))
    if decl.get("_default"):
        # No file: the default, no collapse rule and so no viability classifier (viability.py).
        return {"declaration": None, "default": f"no file at {vpath}: collapse rule none, no classifier",
                "collapse": {"rule": "none"}, "physical_limits": {}}
    return {"declaration": str(vpath), "sha256": hashlib.sha256(vpath.read_bytes()).hexdigest(),
            "collapse": dict(decl.get("collapse") or {}),
            "physical_limits": dict(decl.get("physical_limits") or {})}


def cmd_open(path: Path, a) -> str:
    if path.exists():
        raise Refused(f"{path} exists; a build is opened once")
    from models.surrogate.validate import SCOPE_PROTOCOL
    if a.use_mode == "online_inference" and a.scope not in SCOPE_PROTOCOL:
        raise Refused(f"an online_inference build declares its scope, one of {sorted(SCOPE_PROTOCOL)}")
    if a.use_mode == "offline_search" and not (a.objective or "").strip():
        raise Refused("an offline_search build names the consumer's own objective (--objective)")
    inputs = [_parse_input(s) for s in a.input]
    gen = [i["name"] for i in inputs if i["class"] == "model-generated state"]
    if gen:
        raise Refused(f"{gen} are model-generated states, which the emulator that ships cannot be given. "
                      "Declare a state the emulator predicts and carries with --carried-state; supply one "
                      "from the process model only in an attempt marked --diagnostic")
    ft = _partition(a.final_test_cases, a.final_test_years)
    if ft is None and not (a.no_final_test_yet or "").strip():
        raise Refused("declare the final test (--final-test-cases / --final-test-years), or say why none "
                      "exists yet (--no-final-test-yet REASON): without one no verdict can be promoted")
    if a.events not in EVENTS:
        raise Refused(f"--events is one of {list(EVENTS)}")
    viability = _viability_declaration(path, a)
    limit, src = (a.max_attempts, "--max-attempts at open") if a.max_attempts else attempt_limit()
    path.parent.mkdir(parents=True, exist_ok=True)
    led = {"build_id": path.stem, "created": _now(), "backfilled": bool(a.backfill),
           "use_mode": a.use_mode, "scope": a.scope, "objective": a.objective,
           "partitions": {"training": a.training, "validation": a.validation, "final_test": ft,
                          "final_test_note": a.no_final_test_yet or "", "final_tests_read": []},
           "inputs": inputs, "carried_states": list(a.carried_state or []),
           "events": {"kind": a.events, "note": a.events_note or ""},
           "viability": viability,
           "bar": a.bar, "max_attempts": limit, "max_attempts_from": src,
           "attempts": [], "final_test_read": None, "exit": None, "history": []}
    save(path, led, "open", f"{a.use_mode}, scope {a.scope or a.objective}, limit {limit} ({src})")
    return f"opened {path} ({a.use_mode}, {limit} attempts)"


def cmd_attempt(path: Path, a) -> str:
    led = load(path)
    _check_live(led)
    op = _open_attempt(led)
    if op:
        raise Refused(f"attempt {op['n']} is still open; close it (close-attempt) before starting another")
    if len(led["attempts"]) >= led["max_attempts"]:
        raise Refused(f"the limit of {led['max_attempts']} attempts is reached: take exit 4")
    bar = (a.bar or "").strip()
    if not bar and not led["backfilled"]:
        raise Refused("write the attempt's bar before the fit (--bar): the gain it needs beyond the seed "
                      "gap, what the diagnosis must show, the cost allowed on the control")
    added = [_parse_input(s) for s in a.input_added]
    gen = [i["name"] for i in added if i["class"] == "model-generated state"]
    if gen and not a.diagnostic:
        raise Refused(f"{gen} are model-generated states: an attempt that supplies one from the process "
                      "model must be marked --diagnostic, and its artifact can never be promoted")
    n = len(led["attempts"]) + 1
    led["attempts"].append({"n": n, "opened": _now(), "change": a.change, "bar": bar or None,
                            "bar_preset": bool(bar), "arms": a.arms, "seeds": a.seeds, "stem": a.stem,
                            "diagnostic": bool(a.diagnostic), "inputs_added": added,
                            "carried_states_added": list(a.carried_state or []), "closed": None})
    save(path, led, "attempt", f"attempt {n}: {a.change}")
    return f"attempt {n} opened"


def _diagnosis_touches_final_test(diag: Dict[str, Any], led: Dict[str, Any], path: Path) -> Optional[str]:
    """Why this diagnosis cannot stand, or None. It must have been checked against this ledger, and
    its scored periods must avoid a final test that holds every case."""
    ft = led["partitions"].get("final_test")
    if not ft:
        return None
    lp = (diag.get("inputs") or {}).get("ledger")
    if not lp or Path(lp).resolve() != path.resolve():
        return ("the diagnosis was not checked against this build's final test: rerun "
                f"scripts/diagnose_surrogate.py with --ledger {path}")
    if ft.get("cases") == "all" and ft.get("periods") not in (None, "all"):
        spans = [range(int(p[0][:4]), int(p[1][:4]) + 1) for p in ft["periods"]]
        scored = set(diag.get("scored_periods") or [])
        hit = sorted(y for y in scored if any(y in s for s in spans))
        if hit:
            return f"the diagnosis scored {hit}, which are in the final test"
    return None


def _diagnosis_window_gap(diag: Dict[str, Any]) -> Optional[str]:
    """Why a trajectory diagnosis does not say what a blind window start costs, or None. Each arm must
    report its window layout, read from the artifact; where the windows start blind, every target
    must carry the window-reset estimate; where the layout is unknown, the reason says what to pass."""
    if diag.get("kind") != "trajectory":
        return None
    for lab, arm in (diag.get("arms") or {}).items():
        wl = arm.get("window_layout")
        if wl is None:
            return (f"arm {lab}: the diagnosis does not report whether its windows start blind; rerun "
                    f"scripts/diagnose_surrogate.py, which now reads it from the artifact")
        if wl.get("applies") is None:
            return f"arm {lab}: whether its windows start blind is unknown ({wl.get('why')})"
        if wl.get("applies") and any("window_reset" not in b for b in (arm.get("targets") or {}).values()):
            return f"arm {lab}: its windows start blind, and a target has no window-reset estimate"
    return None


def cmd_close(path: Path, a) -> str:
    led = load(path)
    _check_live(led)
    op = _open_attempt(led)
    if not op:
        raise Refused("no attempt is open")
    if not op.get("bar_preset") and not led["backfilled"]:
        raise Refused(f"attempt {op['n']} has no bar written before its fit")
    dp = Path(a.diagnosis) if a.diagnosis else None
    if dp is None or not dp.is_file():
        raise Refused("close-attempt needs the attempt's diagnosis report (--diagnosis <stem>/diagnosis.json, "
                      "from scripts/diagnose_surrogate.py)")
    diag = json.loads(dp.read_text())
    why = _diagnosis_touches_final_test(diag, led, path) or (None if led["backfilled"]
                                                            else _diagnosis_window_gap(diag))
    if why:
        raise Refused(why)
    mech = a.mechanism.strip()
    if mech not in MECHANISMS and not mech.startswith("other:"):
        raise Refused(f"--mechanism is one of {list(MECHANISMS)}, or 'other: <what, with its evidence>'")
    if a.verdict not in ("passed on validation", "failed"):
        raise Refused("--verdict is 'passed on validation' or 'failed'")
    op.update({"closed": _now(), "diagnosis": str(dp), "mechanism": mech, "verdict": a.verdict,
               "questions": _answers(a), "note": a.note or ""})
    save(path, led, "close-attempt", f"attempt {op['n']}: {a.verdict}, {mech}")
    return f"attempt {op['n']} closed: {a.verdict} ({mech})"


def cmd_final_test(path: Path, a) -> str:
    led = load(path)
    _check_live(led)
    if _open_attempt(led):
        raise Refused("an attempt is open; the final test is read on a frozen artifact, after it closes")
    ft = led["partitions"].get("final_test")
    if not ft:
        raise Refused("no final test is declared; declare one with set-final-test")
    from tools.promote_surrogate import artifact_digests
    from models.surrogate.validate import report_passed
    art = Path(a.artifact)
    rep = json.loads((art / "acceptance.json").read_text())
    block = (rep.get("overall") or {}).get("final_test") or {}
    if not block.get("weights_sha"):
        raise Refused("the acceptance report records no frozen weights' hashes: write it with "
                      "scripts/write_trajectory_acceptance.py --final-test")
    if block["weights_sha"] != artifact_digests(art):
        raise Refused("the final test was read on weights other than the artifact's")
    if block.get("partition") != ft:
        raise Refused(f"the report read partition {block.get('partition')}, not the declared final test {ft}")
    if led.get("final_test_read") or ft in led["partitions"]["final_tests_read"]:
        raise Refused("this final test has already been read. It is read once; a failed one became "
                      "validation, and another verdict needs a new final test (set-final-test)")
    passed = bool(report_passed(rep))
    led["final_test_read"] = {"at": _now(), "artifact": str(art), "weights_sha": block["weights_sha"],
                              "partition": ft, "scope": (rep.get("overall") or {}).get("scope"),
                              "passed": passed}
    if not passed:
        led["partitions"]["final_tests_read"].append(ft)
        led["partitions"]["final_test"] = None
        led["final_test_read"] = None
        led.setdefault("failed_final_tests", []).append({"at": _now(), "artifact": str(art), "partition": ft})
        save(path, led, "final-test", "FAILED: the final test is now validation")
        return "final test FAILED; it is now validation, and another verdict needs a new final test"
    save(path, led, "final-test", "passed")
    return "final test passed"


def cmd_set_final_test(path: Path, a) -> str:
    led = load(path)
    _check_live(led)
    ft = _partition(a.final_test_cases, a.final_test_years)
    if ft is None:
        raise Refused("give the new final test (--final-test-cases / --final-test-years)")
    if ft in led["partitions"]["final_tests_read"]:
        raise Refused("that final test has been read already; it is validation now")
    if led["partitions"].get("final_test"):
        raise Refused("a final test is already declared and unread")
    led["partitions"]["final_test"] = ft
    led["partitions"]["final_test_note"] = a.note or ""
    save(path, led, "set-final-test", json.dumps(ft))
    return f"final test set: {ft}"


def cmd_exit(path: Path, a) -> str:
    led = load(path)
    _check_live(led)
    if _open_attempt(led):
        raise Refused("close the open attempt before ending the build")
    n = a.exit
    ftr = led.get("final_test_read") or {}
    if n in (1, 5) and not ftr.get("passed"):
        raise Refused(f"exit {n} needs a passed final-test read")
    if n == 1 and ftr.get("scope") != led.get("scope") and led["use_mode"] == "online_inference":
        raise Refused(f"the final test was read under scope {ftr.get('scope')!r}, not the declared "
                      f"{led.get('scope')!r}: that is exit 5, a narrowed scope")
    if n == 5 and ftr.get("scope") == led.get("scope"):
        raise Refused("the final test was read under the declared scope: that is exit 1")
    if n == 4 and len(led["attempts"]) < led["max_attempts"]:
        raise Refused(f"exit 4 is the attempt limit, {led['max_attempts']}; {len(led['attempts'])} were made")
    if n == 3 and not (a.handoff or "").strip():
        raise Refused("exit 3 writes what the next ensemble must vary or record, and why (--handoff)")
    if not (a.evidence or "").strip():
        raise Refused("an exit cites its evidence (--evidence)")
    last = led["attempts"][-1] if led["attempts"] else {}
    led["exit"] = {"n": n, "name": EXITS[n], "at": _now(), "evidence": a.evidence.strip(),
                   "handoff": a.handoff or "", "questions": _answers(a),
                   "last_mechanism": last.get("mechanism"), "narrowed_scope": ftr.get("scope") if n == 5 else None}
    msg = f"exit {n}: {EXITS[n]}"
    if n == 3 and a.state_round is not None:
        from tools.workflow_state_offline import WorkflowStateOffline
        case_dir = Path(a.case_dir) if a.case_dir else path.resolve().parents[2]   # <case>/memory/surrogate_builds/
        st = WorkflowStateOffline.load(calibration_round=a.state_round, site_dir=str(case_dir))
        st.add_thread(f"surrogate-{led['build_id']}-ensemble",
                      f"Surrogate build {led['build_id']} ended at exit 3, the limit is in the ensemble: "
                      f"{a.handoff.strip()}",
                      next_action="the next round's Phase 0 design answers it (round-housekeeping carries it "
                                  "into the open-questions list)", refs=[str(path)])
        st.save()
        led["exit"]["state_thread"] = f"surrogate-{led['build_id']}-ensemble (round {a.state_round})"
        msg += f"; open thread written to round {a.state_round}'s state"
    save(path, led, "exit", msg)
    return msg


def cmd_reopen(path: Path, a) -> str:
    """Withdraw the build's exit, so it can use the attempts left under its limit. Kept for an exit
    whose evidence a later measurement took away: the reopening names that evidence and who decided,
    and the withdrawn exit stays in the record. An accepted build (exit 1, or exit 5 for its narrowed
    scope) is not reopened: a further change to it is a new build."""
    led = load(path)
    ex = led.get("exit")
    if not ex:
        raise Refused("the build has not ended; there is no exit to withdraw")
    if ex["n"] in (1, 5):
        raise Refused(f"exit {ex['n']} accepted the artifact on its final test; a further change is a new build")
    if len(led["attempts"]) >= led["max_attempts"]:
        raise Refused(f"all {led['max_attempts']} attempts are used; a reopened build would have none left")
    if not (a.reason or "").strip() or not (a.decided_by or "").strip():
        raise Refused("a reopening names what took the exit's ground away (--reason) and who decided "
                      "(--decided-by)")
    led.setdefault("withdrawn_exits", []).append(
        dict(ex, withdrawn_at=_now(), reason=a.reason.strip(), decided_by=a.decided_by.strip()))
    led["exit"] = None
    left = led["max_attempts"] - len(led["attempts"])
    msg = f"exit {ex['n']} withdrawn ({a.decided_by.strip()}); {left} attempt(s) left"
    if ex.get("state_thread"):
        msg += f"; the exit's thread {ex['state_thread']} is still open and is updated by hand"
    save(path, led, "reopen", msg)
    return msg


def next_action(led: Dict[str, Any]) -> str:
    """What to do next, from the ledger alone, the way `resolve_next_action` reads the calibration state."""
    if led.get("exit"):
        return f"none: the build ended at exit {led['exit']['n']} ({led['exit']['name']})"
    op = _open_attempt(led)
    if op:
        return (f"close attempt {op['n']}: run scripts/diagnose_surrogate.py on its validation predictions "
                f"(--ledger), then close-attempt with the mechanism, the verdict and the three answers")
    ftr = led.get("final_test_read")
    if ftr and ftr.get("passed"):
        return ("exit 1 (accepted) and promote it (build-surrogate Step 12)" if ftr.get("scope") == led.get("scope")
                else "exit 5 (scope narrowed) and promote it for that scope only")
    if not led["attempts"]:
        return "attempt 1: write its bar first"
    last = led["attempts"][-1]
    n = len(led["attempts"])
    if last.get("verdict") == "passed on validation":
        if not led["partitions"].get("final_test"):
            return ("declare a final test none of this build has read (set-final-test), usually new "
                    "process-model runs; then freeze the artifact and read it once")
        return ("freeze the artifact, write its acceptance with scripts/write_trajectory_acceptance.py "
                "--final-test --ledger <this ledger>, then final-test")
    mech = last.get("mechanism") or ""
    if n >= led["max_attempts"]:
        # Exit 4 is the limit "with none of the other exits reached": a mechanism whose remedy lies
        # outside the build still routes to its own exit at the limit (docs/49, Section 5.3).
        own = {"extrapolation in conditions": "exit 3 or exit 5", "resolution of the bar": "exit 2",
               "a state the inputs do not carry": "exit 3"}.get(mech)
        return (f"the limit of {n} attempts is reached: "
                + (f"{own} if its condition holds (the last mechanism is {mech}), else " if own else "")
                + f"exit 4, recording the open mechanism ({mech})")
    route = {"extrapolation in conditions": "narrow the scope (toward exit 5) or vary the conditions in the "
                                            "ensemble (exit 3)",
             "resolution of the bar": "the closed loop (Step 11), or exit 2 when the bar decision is all "
                                      "that is left",
             "a state the inputs do not carry": "carry the state if the ensemble records it, else exit 3"}
    return (f"attempt {n + 1}: one change against the last mechanism ({mech})"
            + (f"; or {route[mech]}" if mech in route else "") + "; write its bar first")


def cmd_next(path: Path, a) -> str:
    return next_action(load(path))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("open")
    o.add_argument("--use-mode", required=True, choices=["online_inference", "offline_search"])
    o.add_argument("--scope")
    o.add_argument("--objective", help="offline_search: the consumer's own objective")
    o.add_argument("--training", required=True, help="the training partition: cases and periods")
    o.add_argument("--validation", required=True, help="the validation partition: cases and periods")
    o.add_argument("--final-test-cases", nargs="+")
    o.add_argument("--final-test-years", nargs=2, type=int)
    o.add_argument("--no-final-test-yet", help="why no final test exists yet")
    o.add_argument("--input", action="append", default=[], help="NAME:CLASS:SOURCE")
    o.add_argument("--carried-state", action="append", default=[], help="a state the emulator predicts and carries")
    o.add_argument("--events", required=True, help=f"one of {list(EVENTS)}")
    o.add_argument("--events-note")
    o.add_argument("--bar", required=True)
    o.add_argument("--max-attempts", type=int)
    o.add_argument("--backfill", action="store_true", help="the build is recorded after the fact")
    o.add_argument("--viability", help="the case's viability declaration (default: <case>/config/viability.yaml)")
    t = sub.add_parser("attempt")
    t.add_argument("--change", required=True)
    t.add_argument("--bar", default="")
    t.add_argument("--arms", default="")
    t.add_argument("--seeds", default="")
    t.add_argument("--stem", default="")
    t.add_argument("--diagnostic", action="store_true")
    t.add_argument("--input-added", action="append", default=[], help="NAME:CLASS:SOURCE")
    t.add_argument("--carried-state", action="append", default=[],
                   help="a state this attempt predicts and carries forward (not an input)")
    c = sub.add_parser("close-attempt")
    c.add_argument("--diagnosis")
    c.add_argument("--mechanism", required=True)
    c.add_argument("--verdict", required=True)
    c.add_argument("--note")
    f = sub.add_parser("final-test")
    f.add_argument("--artifact", required=True)
    s = sub.add_parser("set-final-test")
    s.add_argument("--final-test-cases", nargs="+")
    s.add_argument("--final-test-years", nargs=2, type=int)
    s.add_argument("--note")
    e = sub.add_parser("exit")
    e.add_argument("--exit", type=int, required=True, choices=sorted(EXITS))
    e.add_argument("--evidence", default="")
    e.add_argument("--handoff", default="")
    e.add_argument("--state-round", type=int, help="exit 3: write the hand-off as an open thread in this round's state")
    e.add_argument("--case-dir", help="exit 3 with --state-round: the case folder (default: from the ledger's path)")
    r = sub.add_parser("reopen")
    r.add_argument("--reason", default="", help="the measurement that took the exit's ground away")
    r.add_argument("--decided-by", default="", help="who decided to reopen (the PI)")
    sub.add_parser("next")
    for p in (c, e):
        p.add_argument("--script", default="")
        p.add_argument("--skill", default="")
        p.add_argument("--defect", default="")
    for p in sub.choices.values():
        p.add_argument("ledger")
    a = ap.parse_args(argv)
    path = Path(a.ledger)
    fn = {"open": cmd_open, "attempt": cmd_attempt, "close-attempt": cmd_close, "final-test": cmd_final_test,
          "set-final-test": cmd_set_final_test, "exit": cmd_exit, "reopen": cmd_reopen,
          "next": cmd_next}[a.cmd]
    print(fn(path, a))
    if a.cmd != "next":
        print("next: " + next_action(load(path)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
