#!/usr/bin/env python3
"""check_ats_seed_citations.py -- check the ATS curated seed against the source and the deck it cites.

visibility: public

ATS-specific by design, the sibling of tools/check_ecosim_seed_citations.py and
tools/check_pflotran_seed_citations.py: each seed has its own citation conventions. The ATS seed
(models/ats/curated_seed.yaml) cites source as `[src: <path>:NNN]` at the profile's commit and keys
every parameter by its NAME (the deck leaf, or for an evaluator's constant `value` the evaluator's
field: models/ats/parameter_parser.parameter_name), listing the full ParameterList ADDRESSES in the
profile's example deck that are instances of it under `instances`. Six checks:

  S1  every `[src: path:NNN]` resolves: the file exists in --source, NNN is in range, the line is
      not blank (in a mechanism's text, a parameter's calibration notes and its `code_location`)
  S2  a parameter name quoted next to a citation (`'snow melt rate [mm day^-1 C^-1]' at [src: ...]`)
      appears within three lines of the cited line, so a citation cannot drift onto the wrong code
  S3  every instance address exists in the deck and is an instance of the parameter it is listed
      under, no address is listed twice, every calibratable address of the deck is an instance of a
      seed parameter, and every parameter a mechanism or an output names is under `parameters:`
      (a parameter not named by a mechanism is declared `inert: true`)
  S4  every instance's recorded `default` equals the deck's value
  S5  every mechanism's `doc_reference` is a page of the profile's wiki
  S6  a cited source file that belongs to a registered factory family (the class a `*_reg.hh`
      registers under a factory key, and the files sharing its stem in that directory) is a
      family the deck USES: its factory key appears in the deck. A citation can resolve and quote
      the right key and still describe code the run never executes, such as the Leijnse porosity
      model when the deck builds "compressible porosity". Needs the source to be a git checkout;
      otherwise S6 is reported as not checked. Why it exists:
      memory/dev_logs_adapterkit/20261105h_ATS_Knowledge_Base_Built_And_A_Seed_Citation_Into_An_Unused_Model_Caught.md

Exit 0 when every check passes, 1 when one fails, 2 when the source checks cannot run (no ATS
checkout given and none in $A2MC_MODEL_PATH); S3 to S5 still run then, and a failure there is 1.
`--profile` resolves the seed, deck and wiki from that profile's entry in rag/milestones.json,
which is how scripts/build_ats_rag.py runs it before every build (tools/kb_build_guards.py).

usage: check_ats_seed_citations.py [--profile P] [--source ATS_CHECKOUT] [--yaml SEED] [--deck DECK]
                                   [--wiki DIR]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

DEFAULT_SEED = REPO / "models/ats/curated_seed.yaml"
DEFAULT_DECK = REPO / "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml"
DEFAULT_WIKI = REPO / "docs/ats-knowledge-base/ats-codebase-wiki-88356cde"
SRC = re.compile(r"\[src:\s*([A-Za-z0-9_./-]+):(\d+)\]")
AMZ = re.compile(r"\[amanzi:\s*([A-Za-z0-9_./-]+):(\d+)\]")
# A parameter's role. Only `calibratable` is judged by the deck parser; the others say what a
# parameter that is not calibrated is, so an agent can read or filter by it.
ROLES = ("calibratable", "model constant", "structural", "numerical",
         "initial or boundary condition", "run control")
QUOTED_BEFORE = re.compile(r"'([^']{4,})'\s*(?:\([^)]*\)\s*)?(?:at|in|,)?\s*$")
REGISTRATION = re.compile(r"(\w+)::(?:fac_|reg_)\(\"([^\"]+)\"\)")


def _git_grep(source: Path, *args: str) -> list[str] | None:
    """`git grep -n` in the checkout (index-based, so no filesystem walk); None if not a git tree."""
    r = subprocess.run(["git", "-C", str(source), "grep", "-n", *args],
                       capture_output=True, text=True)
    return r.stdout.splitlines() if r.returncode in (0, 1) else None


def factory_families(source: Path) -> dict[tuple[str, str], str] | None:
    """{(directory, family stem): factory key} for every class a `*_reg.hh` registers.

    The family stem is the stem of the header that declares the class, less a trailing
    `_evaluator`, so `compressible_porosity_evaluator.hh` gives `compressible_porosity` and its
    `compressible_porosity_model.hh` belongs to it.
    """
    lines = _git_grep(source, "-E", r'::(fac_|reg_)\("', "--", "src/*_reg.hh")
    if lines is None:
        return None
    keys = {}
    for ln in lines:
        m = REGISTRATION.search(ln)
        if m:
            keys[m.group(1)] = m.group(2)
    fam: dict[tuple[str, str], str] = {}
    if not keys:
        return fam
    pat = r"^\s*class\s+(" + "|".join(sorted(keys)) + r")\b"
    for ln in _git_grep(source, "-E", pat, "--", "src/*.hh") or []:
        path, _, text = ln.split(":", 2)
        m = re.search(r"class\s+(\w+)", text)
        if not m or text.rstrip().endswith(";"):          # a forward declaration
            continue
        stem = Path(path).stem
        stem = stem[: -len("_evaluator")] if stem.endswith("_evaluator") else stem
        fam[(str(Path(path).parent), stem)] = keys[m.group(1)]
    return fam


def family_of(rel: str, fam: dict[tuple[str, str], str]) -> tuple[str, str] | None:
    """(family stem, factory key) of the longest family stem the cited file belongs to."""
    p = Path(rel)
    best = None
    for (d, stem), key in fam.items():
        if d == str(p.parent) and (p.stem == stem or p.stem.startswith(stem + "_")):
            if best is None or len(stem) > len(best[0]):
                best = (stem, key)
    return best


def deck_strings(deck: Path) -> set[str]:
    """Every string value in the deck: the evaluator, PK and model factory keys it names."""
    return {e.get("value", "") for e in ET.parse(deck).iter("Parameter")
            if e.get("type") == "string"}


def _texts(seed: dict):
    """(where, text) for every free-text field that can carry a citation."""
    for name, m in (seed.get("mechanisms") or {}).items():
        for k in ("code_reference", "notes", "description"):
            if m.get(k):
                yield f"mechanism {name}.{k}", str(m[k])
    for name, p in (seed.get("parameters") or {}).items():
        for k in ("calibration_notes", "code_location"):
            if p.get(k):
                yield f"parameter {name}.{k}", str(p[k])


def check(seed_path: Path, source: Path | None, deck: Path, wiki: Path,
          amanzi: Path | None = None) -> list[str]:
    from models.ats.parameter_parser import ATSParameterParser
    seed = yaml.safe_load(seed_path.read_text()) or {}
    problems: list[str] = []
    cache: dict[str, list[str]] = {}

    def lines_of(rel: str, root: Path | None = None):
        root = root or source
        key = f"{root}:{rel}"
        if key not in cache:
            f = root / rel
            cache[key] = f.read_text(errors="replace").split("\n") if f.is_file() else None
        return cache[key]

    n_cites = 0
    fam = factory_families(source) if source is not None else None
    used = deck_strings(deck) if fam else set()
    for where, text in (_texts(seed) if source is not None else ()):
        for m in SRC.finditer(text):
            n_cites += 1
            rel, n = m.group(1), int(m.group(2))
            lines = lines_of(rel)
            if lines is None:
                problems.append(f"S1 {where}: {rel} does not exist in {source}")
                continue
            if not 1 <= n <= len(lines) or not lines[n - 1].strip():
                problems.append(f"S1 {where}: {rel}:{n} is out of range or blank")
                continue
            f = family_of(rel, fam) if fam else None
            if f and f[1] not in used:
                problems.append(f"S6 {where}: {rel} belongs to the '{f[1]}' family, which the deck "
                                f"does not use")
            q = QUOTED_BEFORE.search(text[:m.start()][-160:])
            if q:
                want = q.group(1).split(" [")[0][:24]
                window = "\n".join(lines[max(0, n - 4):n + 3])
                if want not in window:
                    problems.append(f"S2 {where}: '{want}' is not within 3 lines of {rel}:{n}")

    # The same checks for citations into Amanzi, the framework ATS is built in, where the solvers,
    # the timestep controllers, the functions and the observations are read. No S6 there: the
    # factory families are ATS's.
    n_amanzi, n_amanzi_unchecked = 0, 0
    for where, text in _texts(seed):
        for m in AMZ.finditer(text):
            if amanzi is None:
                n_amanzi_unchecked += 1
                continue
            n_amanzi += 1
            rel, n = m.group(1), int(m.group(2))
            lines = lines_of(rel, amanzi)
            if lines is None:
                problems.append(f"S1 {where}: amanzi {rel} does not exist in {amanzi}")
                continue
            if not 1 <= n <= len(lines) or not lines[n - 1].strip():
                problems.append(f"S1 {where}: amanzi {rel}:{n} is out of range or blank")
                continue
            q = QUOTED_BEFORE.search(text[:m.start()][-160:])
            if q:
                want = q.group(1).split(" [")[0][:24]
                if want not in "\n".join(lines[max(0, n - 4):n + 3]):
                    problems.append(f"S2 {where}: '{want}' is not within 3 lines of amanzi {rel}:{n}")

    deck_recs = ATSParameterParser().parse(deck)
    seed_params = seed.get("parameters") or {}
    named = {p for m in (seed.get("mechanisms") or {}).values() for p in (m.get("parameters") or [])}
    drivers = {p for o in (seed.get("outputs") or {}).values()
               for f in ("direct_drivers", "indirect_drivers") for p in (o.get(f) or [])}
    listed: dict[str, str] = {}
    for p, rec in seed_params.items():
        insts = rec.get("instances") or []
        if not insts:
            problems.append(f"S3 parameter {p!r} lists no `instances`")
        for inst in insts:
            addr = (inst or {}).get("address", "")
            if addr in listed:
                problems.append(f"S3 {addr} is listed under both {listed[addr]!r} and {p!r}")
                continue
            listed[addr] = p
            if addr not in deck_recs:
                problems.append(f"S3 {p!r}: instance address not in the deck: {addr}")
                continue
            if deck_recs[addr]["parameter"] != p:
                problems.append(f"S3 {addr} is an instance of {deck_recs[addr]['parameter']!r}, "
                                f"not of {p!r}, which lists it")
            if "default" in inst:
                a, b = inst["default"], deck_recs[addr]["default"]
                same = (a == b) or (isinstance(a, (int, float)) and isinstance(b, (int, float))
                                    and math.isclose(float(a), float(b), rel_tol=1e-12))
                if not same:
                    problems.append(f"S4 {addr}: seed default {a!r}, deck {b!r}")
        if p not in named and not rec.get("inert"):
            problems.append(f"S3 {p!r} is named by no mechanism and not declared `inert: true`")
        role = rec.get("role")
        if role not in ROLES:
            problems.append(f"S7 {p!r}: role {role!r} is not one of {', '.join(ROLES)}")
        else:
            cal = {deck_recs[i["address"]]["calibratable"] for i in insts
                   if (i or {}).get("address") in deck_recs}
            if cal and (role == "calibratable") != (cal == {True}):
                problems.append(f"S7 {p!r}: role {role!r}, but the deck parser judges its instances "
                                f"{'calibratable' if cal == {True} else 'not calibratable'}")
    for a in sorted(set(deck_recs) - set(listed)):
        problems.append(f"S3 deck address is an instance of no seed parameter: {a}")
    for p in sorted(named - set(seed_params)):
        problems.append(f"S3 a mechanism names {p!r}, which `parameters:` does not list")
    for p in sorted(drivers - set(seed_params)):
        problems.append(f"S3 an output names the driver {p!r}, which `parameters:` does not list")

    for name, m in (seed.get("mechanisms") or {}).items():
        doc = m.get("doc_reference")
        if doc and not (wiki / doc).is_file():
            problems.append(f"S5 mechanism {name}: doc_reference {doc} is not a page of {wiki.name}")

    if n_amanzi_unchecked:
        print(f"  {n_amanzi_unchecked} amanzi citation(s) NOT CHECKED: no Amanzi tree (--amanzi, "
              "$A2MC_AMANZI_PATH, or an ATS --source inside one)")
    print(f"check_ats_seed_citations: {len(problems)} problem(s); {n_cites} source citations, "
          f"{n_amanzi} amanzi citations, "
          f"{len(seed_params)} parameters ({len(listed)} deck addresses) against {deck.name}")
    if source is not None and fam is None:
        print(f"  S6 NOT CHECKED: {source} is not a git checkout, so the factory families are unknown")
    return problems


def _from_profile(profile: str):
    import json
    ms = json.loads((REPO / "rag/milestones.json").read_text())["milestones"][profile]
    kb = REPO / ms["knowledge_base_dir"]
    return REPO / ms["curated_yaml_path"], REPO / ms["param_file"], kb / ms["model_wiki_subdir"]


def amanzi_tree(given: Path | None, source: Path | None) -> Path | None:
    """The Amanzi tree: --amanzi, else $A2MC_AMANZI_PATH, else the tree an ATS --source sits in
    (Amanzi carries ATS at src/physics/ats)."""
    import os
    if given:
        return given
    if os.environ.get("A2MC_AMANZI_PATH"):
        return Path(os.environ["A2MC_AMANZI_PATH"])
    if source is not None:
        s = source.resolve()
        if s.parts[-3:] == ("src", "physics", "ats") and (s.parents[2] / "src" / "solvers").is_dir():
            return s.parents[2]
    return None


def _git_head(tree: Path) -> str:
    r = subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def main(argv=None) -> int:
    import os
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--profile", help="resolve the seed, deck and wiki from rag/milestones.json")
    ap.add_argument("--source", type=Path,
                    help="ATS checkout at the profile's commit (default $A2MC_MODEL_PATH)")
    ap.add_argument("--yaml", type=Path)
    ap.add_argument("--deck", type=Path)
    ap.add_argument("--wiki", type=Path)
    ap.add_argument("--amanzi", type=Path, help="the Amanzi tree for [amanzi: ...] citations "
                    "(default $A2MC_AMANZI_PATH, or the tree an ATS --source sits in)")
    a = ap.parse_args(argv)
    seed, deck, wiki = _from_profile(a.profile) if a.profile else (DEFAULT_SEED, DEFAULT_DECK, DEFAULT_WIKI)
    seed, deck, wiki = a.yaml or seed, a.deck or deck, a.wiki or wiki
    source = a.source or (Path(os.environ["A2MC_MODEL_PATH"]) if os.environ.get("A2MC_MODEL_PATH") else None)
    if source is not None and not (source / "src").is_dir():
        print(f"  {source} is not an ATS checkout (no src/); the source citations are NOT checked")
        source = None
    amanzi = amanzi_tree(a.amanzi, source)
    if amanzi is not None and a.profile:
        import json
        want = json.loads((REPO / "rag/milestones.json").read_text())["milestones"][a.profile].get("amanzi_commit")
        head = _git_head(amanzi)
        if want and not head.startswith(want):
            print(f"  {amanzi} is at {head[:9] or 'an unknown commit'}, not the profile's Amanzi "
                  f"{want}; the amanzi citations are NOT checked")
            amanzi = None
    problems = check(seed, source, deck, wiki, amanzi)
    for p in problems:
        print("  " + p)
    if problems:
        return 1
    if source is None:
        print("  NOT CHECKED: the [src: ...] citations need an ATS checkout (--source or "
              "$A2MC_MODEL_PATH); the deck and wiki checks passed")
        return 2
    if amanzi is None and AMZ.search(seed.read_text()):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
