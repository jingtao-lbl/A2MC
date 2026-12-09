#!/usr/bin/env python
"""Check that every source citation in the EcoSIM curated seed RESOLVES at the profile's commit.

visibility: public
Author: Jing Tao with Claude on Perlmutter

EcoSIM-SPECIFIC BY DESIGN, the sibling of `tools/check_pflotran_seed_citations.py` (same reason:
each model's seed has its own citation conventions, and a generic `--model` flag would promise a
portability nobody has tested).

WHY. `tools/validate_curated_yaml.py` checks that seed NAMES resolve; nothing checked that its
`file:line` POINTERS do. They drift silently: on 2026-10-15 the seed's citations were all written
against `2dea74d9` while the model had moved 323 commits, and several were pseudo-paths such as
`f90src/Plant_bgc/photosynthesis_and_respiration` that name no file at all. A citation that does
not resolve is a claim nobody can audit, and one that resolves to the wrong routine is worse.

WHAT IT CHECKS, at the knowledge-base commit of the EcoSIM profile covering the commit in use
(tools/kb_profile.py: the milestone's base, or its last in-place patch):
  E1  every citation `[path/]File.F90:NNN[-MMM] (Routine)` names a file that exists at the commit
      (a bare basename must be unique), and its lines are in range;
  E2  a NAMED routine encloses the cited line(s) (walking backwards to the routine header);
  E3  every `parameters.<P>.code_location`, `mechanisms.<M>.code_reference` and
      `outputs.<O>.code_location` has at least one citation WITH a routine name (a Fortran submodule
      `module procedure` body counts as a routine);
  W1  (warning) a parameter citation whose lines (+-2) mention none of that parameter's Fortran
      variables, `associate` aliases or one-hop derived variables (two hops, from
      tools/ecosim_param_source_map.py) -- it resolves, but may point at the wrong code.
E1 and E2 apply to a citation in ANY string field of the seed, not only the three fields E3 names:
a `file:line` in a mechanism's notes or an output's diagnostic value is a claim like any other.

THE CHECKOUT is any clone that holds the profile's knowledge-base commit (`find_checkout` in
tools/kb_profile.py: `--model-path`, `$A2MC_MODEL_PATH`, then the checkouts the tracked site
configs name), because every read is `git show <commit>:<path>`. Which clone `$A2MC_MODEL_PATH`
names depends on which site config was sourced last, so it is a candidate, not the answer.

Exit 0 clean; 1 on any error (E*); 2 when it could not run (no clone holds the commit, or bad
usage). Warnings never fail the run; print them with --verbose. `--skip-warnings` skips the W1
pass, which is most of the run time (the pre-commit check uses it).

Run:  python tools/check_ecosim_seed_citations.py [--profile <name>] [--model-path <checkout>] [-v]

The cb243228 re-anchor and the defects behind the dated notes above: `memory/dev_logs_adapterkit/20261015a_The_EcoSIM_Knowledge_Base_Moves_To_The_Binary_R2_Runs.md`.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from tools.kb_profile import find_checkout, kb_commit, model_of, registry  # noqa: E402
from tools.ecosim_param_source_map import (Source, assigned_lhs,  # noqa: E402
                                           file_reads,
                                           find_citations, resolve_citation, resolve_param,
                                           sites_of)

# The three fields E3 holds to "has a citation naming its routine"; every OTHER string field is
# still scanned for citations, which must resolve (E1/E2).
E3_FIELDS = {("parameters", "code_location"), ("parameters", "guard", "dispatch"),
             ("mechanisms", "code_reference"), ("outputs", "code_location")}


def other_strings(seed: dict):
    """(label, text) for every string in the seed outside the E3 fields, list items included."""
    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                yield from walk(v, path + (k,))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                yield from walk(v, path + (i,))
        elif isinstance(node, str) and path:
            key = (path[0],) + tuple(p for p in path[2:] if not isinstance(p, int))
            if key not in E3_FIELDS:
                yield ".".join(str(p) for p in path), node
    yield from walk(seed, ())


def expected_names(src: Source, reads: dict, name: str, cache: dict) -> set:
    if name not in cache:
        e = resolve_param(src, name, reads)
        names = set(e["vars"]) | set(e.get("derived", [])) | {name}
        names |= {s["var"] for s in e["sites"] if s.get("alias_of")}
        # one more hop: ZTYPI reaches every Arrhenius function through TempOffset_pft, which is
        # computed from a variable ZTYPI sets, so a correct citation of its physics names neither
        for d in e.get("derived", []):
            for s_ in sites_of(src, d):
                lhs = assigned_lhs(s_["text"])
                if lhs and s_["kind"] in ("use", "assign"):
                    names.add(lhs)
        cache[name] = names
    return cache[name]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", help="milestone name (default: the single non-legacy EcoSIM profile)")
    ap.add_argument("--model-path", help="a checkout to try first (default: find_checkout's search)")
    ap.add_argument("--seed", help="override the seed path from the milestone")
    ap.add_argument("--commit", help="check at this commit instead of the profile's knowledge-base commit")
    ap.add_argument("--skip-warnings", action="store_true",
                    help="skip the W1 pass (errors only, in seconds rather than minutes)")
    ap.add_argument("--staged", action="store_true",
                    help="check the seed as STAGED in the git index of the repository this runs in "
                         "(what pre-commit check 40 uses), not the file on disk")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    reg = registry(REPO)
    if a.profile:
        if a.profile not in reg:
            print(f"ERROR: profile {a.profile!r} is not in rag/milestones.json", file=sys.stderr)
            return 2
        prof = a.profile
    else:
        live = [k for k, v in reg.items() if model_of(v) == "ecosim" and not v.get("legacy")]
        if len(live) != 1:
            print(f"ERROR: {len(live)} non-legacy EcoSIM profiles ({', '.join(live) or 'none'}); "
                  f"pass --profile", file=sys.stderr)
            return 2
        prof = live[0]
    ms = reg[prof]
    staged_text = None
    if a.staged:
        rel = a.seed or ms["curated_yaml_path"]
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True).stdout.strip()
        r = subprocess.run(["git", "-C", top or ".", "show", f":{rel}"], capture_output=True, text=True)
        if not top or r.returncode != 0:
            print(f"nothing to check: {rel} is not in the git index")
            return 0
        staged_text = r.stdout
    want = {**ms, "patches": []} if a.commit else ms   # with --commit, the clone must hold THAT one
    if a.commit:
        want["model_commit_built"] = a.commit
    checkout, tried = find_checkout(want, a.model_path, REPO)
    if not checkout:
        print(f"NOT CHECKED: no clone holds {(a.commit or kb_commit(ms))[:8]}, the commit profile {prof} "
              f"describes. Tried: {', '.join(tried) or 'none'}. Pass --model-path to a clone that holds it.")
        return 2
    try:
        src = Source(checkout, a.commit or kb_commit(ms))
    except SystemExit as e:
        print(f"NOT CHECKED: {e}")
        return 2
    seed = yaml.safe_load(staged_text if staged_text is not None
                          else (REPO / (a.seed or ms["curated_yaml_path"])).read_text())
    reads = None if a.skip_warnings else file_reads(src)
    cache: dict = {}
    errors, warnings, n_cit = [], [], 0

    def check(where: str, text: str, need_routine: bool, expect: set | None):
        nonlocal n_cit
        cits = find_citations(text)
        if not cits:
            errors.append(f"E3 {where}: no `File.F90:NNN` citation in {text!r:.90}")
            return
        if need_routine and not any(c.get("routine") for c in cits):
            errors.append(f"E3 {where}: no citation names its routine, e.g. `File.F90:NNN (Routine)`")
        for c in cits:
            n_cit += 1
            r = resolve_citation(src, c, expect)
            errors.extend(f"E1/E2 {where}: {e}" for e in r["errors"])
            warnings.extend(f"W1 {where}: {w}" for w in r["warnings"])

    for name, p in (seed.get("parameters") or {}).items():
        if p.get("code_location"):
            check(f"parameters.{name}.code_location", str(p["code_location"]), True,
                  None if reads is None else expected_names(src, reads, name, cache))
        g = p.get("guard") or {}
        if isinstance(g, dict) and g.get("dispatch"):
            for c in find_citations(str(g["dispatch"])):
                n_cit += 1
                r = resolve_citation(src, c)
                errors.extend(f"E1/E2 parameters.{name}.guard.dispatch: {e}" for e in r["errors"])
    for name, m in (seed.get("mechanisms") or {}).items():
        if m.get("code_reference"):
            check(f"mechanisms.{name}.code_reference", str(m["code_reference"]), True, None)
        else:
            errors.append(f"E3 mechanisms.{name}: no code_reference")
    for name, o in (seed.get("outputs") or {}).items():
        if o.get("code_location"):
            # An output cites the code that PRODUCES it, whose lines name model variables rather than the
            # tape name, so the W1 "mentions the variable" test does not apply: E1/E2 still do.
            check(f"outputs.{name}.code_location", str(o["code_location"]), True, None)
    for where, text in other_strings(seed):
        for c in find_citations(text):
            n_cit += 1
            r = resolve_citation(src, c)
            errors.extend(f"E1/E2 {where}: {e}" for e in r["errors"])

    print(f"EcoSIM seed citations, profile {prof} at {src.full[:8]} (clone {checkout}): {n_cit} "
          f"citations checked, {len(errors)} error(s), "
          + ("W1 skipped" if reads is None else f"{len(warnings)} warning(s)"))
    for e in errors:
        print("  " + e)
    if a.verbose:
        for w in warnings:
            print("  " + w)
    elif warnings:
        print(f"  ({len(warnings)} warnings; -v to list)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
