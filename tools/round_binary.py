#!/usr/bin/env python3
"""Which binary a round's NEW runs must use, whether a run is bound to it, and which verified changes await a decision.

visibility: public

WHY. A Phase-5 experiment is staged by COPYING a base run directory, so every copy inherits the
base's submit script and with it the base's binary and its run-time hash check. That keeps a V0
gate exact, and it also means no copy ever moves a round onto a newer binary: a verified fix can
sit beside a running round, unadopted, for as long as nobody decides. This module makes the
decision a precondition of the next submission. The account is
`memory/dev_logs_adapterkit/20261020g_A_Verified_Fix_Sat_Unadopted_For_Six_Cycles.md`.

THE LEDGER this reads, `use_cases/<Model>_<Case>/config/calibration_rounds.yaml`:

    model_change_ledger:
      round_binaries:
        <round>:                      # the round's base binary
          commit, archived_build, sha256_prefix, runtime_switches: "a=.true. b=.true."
          adoptions:                  # optional: binaries the round moved to, in order
          - from_cycle: 6             # the first experiment cycle that runs it
            commit, archived_build, sha256_prefix, runtime_switches, record
      changes:
      - id, commit, affects_science, v0_at_equality, rounds_after, ...
        adoption:                     # the decision, once a verified change exists
          status: adopted | deferred | pending
          round, from_cycle           # adopted
          reason                      # deferred
          asked, question             # pending: the date the PI was ASKED, and the question as asked

THREE QUESTIONS, each a function:
  current_binary(case_dir, round, cycle)   the round's binary for a run of that cycle
  undecided_changes(case_dir, round, ...)  verified, science-affecting changes NOT contained in the
                                           round's newest binary (git ancestry in the model checkout)
                                           that carry no `adoption` decision; plus those still pending
  check_run(case_dir, round, cycle, ...)   problems with a run about to be submitted: its submit
                                           script bound to another archive, a runtime switch of the
                                           current binary missing from its namelist, an undecided change

`tools/submit_run.py` refuses a submission with problems unless `--binary-override "<why>"` names
the reason (a probe on an instrumented binary, a verification arm, a bridge run), and
`tools/check_model_change_ledger.py` (G10, G11) holds the ledger fields to the same contract.
A case with no `round_binaries` entry for the round is not checked.

    python tools/round_binary.py --case-dir use_cases/EcoSIM_Lusignan --round 2 [--cycle 6]

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path

import yaml

ARCHIVE = re.compile(r"build_archive/([^/\s'\"]+)/")
NML_ASSIGN = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^!,\s]+)")
STATUSES = ("adopted", "deferred", "pending")


def ledger(case_dir) -> dict:
    p = Path(case_dir) / "config" / "calibration_rounds.yaml"
    if not p.is_file():
        return {}
    return (yaml.safe_load(p.read_text()) or {}).get("model_change_ledger") or {}


def _round_entry(led: dict, rnd: int):
    rb = led.get("round_binaries") or {}
    return rb.get(rnd, rb.get(str(rnd)))


def current_binary(case_dir, rnd: int, cycle: int | None = None) -> dict | None:
    """The binary a run of `cycle` in round `rnd` must use: the round's base, or the newest adoption
    whose `from_cycle` is at or below `cycle` (the newest of all when `cycle` is None)."""
    entry = _round_entry(ledger(case_dir), rnd)
    if not isinstance(entry, dict):
        return None
    cur = {k: entry.get(k) for k in ("commit", "archived_build", "sha256_prefix", "runtime_switches")}
    cur["source"] = f"round_binaries[{rnd}]"
    for i, ad in enumerate(entry.get("adoptions") or []):
        if cycle is None or int(ad.get("from_cycle", 10 ** 9)) <= cycle:
            cur = {k: ad.get(k) for k in ("commit", "archived_build", "sha256_prefix", "runtime_switches")}
            cur["source"] = f"round_binaries[{rnd}].adoptions[{i}] (from cycle {ad.get('from_cycle')})"
    return cur


def archive_name(path) -> str | None:
    """The archive directory a binary path lives in (`build_archive/<name>/<exe>`)."""
    if not path:
        return None
    m = ARCHIVE.search(str(path))
    return m.group(1) if m else None


def switches(text) -> dict:
    """`a=.true. b=.false.` -> {'a': '.true.', 'b': '.false.'}, names lower-cased."""
    out = {}
    for tok in str(text or "").split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k.strip().lower()] = v.strip().lower()
    return out


def _norm(v: str) -> str:
    v = v.strip().lower().rstrip(",")
    return {"t": ".true.", "true": ".true.", "f": ".false.", "false": ".false."}.get(v.strip("."), v)


def namelist_values(run_dir) -> dict:
    """Every `name = value` in the run directory's namelists, names lower-cased."""
    vals = {}
    for nml in sorted(Path(run_dir).glob("*.nml")):
        for line in nml.read_text(errors="replace").splitlines():
            m = NML_ASSIGN.match(line)
            if m:
                vals[m.group(1).lower()] = m.group(2)
    return vals


def is_ancestor(model_path, older: str, newer: str):
    """True/False from git in the model checkout; None when it cannot be decided there."""
    if not (model_path and older and newer and Path(model_path, ".git").exists()):
        return None
    r = subprocess.run(["git", "-C", str(model_path), "merge-base", "--is-ancestor", str(older), str(newer)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {0: True, 1: False}.get(r.returncode)


def undecided_changes(case_dir, rnd: int, model_path=None, ancestry=None):
    """(undecided, pending): verified, science-affecting changes not in the round's newest binary.

    A change counts when `affects_science` is true and `v0_at_equality` starts with PASS. It is
    UNDECIDED when it carries no `adoption` mapping, and PENDING when its adoption status is
    pending. A change the round's newest binary already contains (by git ancestry) needs no
    decision; one whose ancestry cannot be read is left out rather than guessed."""
    led = ledger(case_dir)
    cur = current_binary(case_dir, rnd, None)
    if not cur or not cur.get("commit"):
        return [], []
    model_path = model_path or os.environ.get("A2MC_MODEL_PATH")
    ancestry = ancestry or is_ancestor
    undecided, pending = [], []
    for c in led.get("changes") or []:
        if not c.get("affects_science") or not str(c.get("v0_at_equality") or "").strip().upper().startswith("PASS"):
            continue
        commit = str(c.get("commit") or "").strip()
        if not commit or commit == str(cur["commit"]):
            continue
        inside = ancestry(model_path, commit, str(cur["commit"]))
        if inside is None or inside:
            continue
        ad = c.get("adoption")
        if not isinstance(ad, dict) or ad.get("status") not in STATUSES:
            undecided.append(c)
        elif ad.get("status") == "pending":
            pending.append(c)
    return undecided, pending


def check_run(case_dir, rnd: int, cycle: int, script=None, run_dir=None, binary=None,
              model_path=None, ancestry=None):
    """(problems, notes) for a run about to be submitted in round `rnd`, cycle `cycle`."""
    problems, notes = [], []
    cur = current_binary(case_dir, rnd, cycle)
    if not cur:
        notes.append(f"no round_binaries entry for round {rnd}; the binary is not checked")
        return problems, notes
    want = archive_name(cur.get("archived_build"))
    bound = set()
    if script and Path(script).is_file():
        bound = set(ARCHIVE.findall(Path(script).read_text(errors="replace")))
    if not bound and archive_name(binary):
        bound = {archive_name(binary)}
    if want and bound and bound != {want}:
        problems.append(f"the run is bound to {', '.join(sorted(bound))} but round {rnd} cycle {cycle} runs "
                        f"{want} ({cur['source']}, commit {cur.get('commit')})")
    elif want and not bound:
        notes.append(f"could not read which archive the run is bound to; round {rnd} cycle {cycle} runs {want}")
    need = switches(cur.get("runtime_switches"))
    if need and run_dir and Path(run_dir).is_dir():
        have = namelist_values(run_dir)
        for k, v in need.items():
            if k not in have:
                problems.append(f"the namelist does not set {k} (the current binary runs with {k}={v})")
            elif _norm(have[k]) != _norm(v):
                problems.append(f"the namelist sets {k}={have[k]}, the current binary runs with {k}={v}")
    elif need and not run_dir:
        notes.append("a --run-root submission: runtime switches are not checked per case")
    undecided, pending = undecided_changes(case_dir, rnd, model_path, ancestry)
    for c in undecided:
        problems.append(f"change `{c.get('id')}` ({c.get('commit')}) is verified and affects the science, the "
                        f"round's binary does not contain it, and it has no adoption decision: record "
                        f"`adoption:` (adopted / deferred / pending with the date it was asked) in "
                        f"config/calibration_rounds.yaml before submitting more runs")
    for c in pending:
        ad = c.get("adoption") or {}
        notes.append(f"change `{c.get('id')}` ({c.get('commit')}) awaits the PI's decision, asked "
                     f"{ad.get('asked')}: {ad.get('question')}")
    return problems, notes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case-dir", required=True)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--cycle", type=int, default=None)
    ap.add_argument("--script", default=None, help="a submit script to check against the current binary")
    ap.add_argument("--run-dir", default=None)
    a = ap.parse_args(argv)
    cur = current_binary(a.case_dir, a.round, a.cycle)
    print(f"round {a.round}" + (f" cycle {a.cycle}" if a.cycle is not None else " (newest)") + f": {cur}")
    undecided, pending = undecided_changes(a.case_dir, a.round)
    for c in undecided:
        print(f"UNDECIDED: {c.get('id')} ({c.get('commit')})")
    for c in pending:
        print(f"PENDING: {c.get('id')} ({c.get('commit')}), asked {(c.get('adoption') or {}).get('asked')}")
    if a.script or a.run_dir:
        problems, notes = check_run(a.case_dir, a.round, a.cycle if a.cycle is not None else 0,
                                    a.script, a.run_dir)
        for p in problems:
            print("PROBLEM:", p)
        for n in notes:
            print("note:", n)
        return 1 if problems else 0
    return 1 if undecided else 0


if __name__ == "__main__":
    raise SystemExit(main())
