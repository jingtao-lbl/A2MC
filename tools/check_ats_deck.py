#!/usr/bin/env python3
"""check_ats_deck.py -- check an ATS input deck A2MC built or derived, before a run is spent on it.

visibility: public

ATS reads a deck at start-up and stops on the first inconsistency it meets, which on a batch queue
is after the wait. These are the inconsistencies a derived or perturbed deck can carry, each checked
here without a binary:

  D1  the top-level lists ATS needs are present (mesh, regions, cycle driver, PKs, state)
  D2  every node of the cycle driver's PK tree has a PK definition of the same PK type, and every
      PK definition is in the tree (an orphan means a branch was dropped but its definition was not)
  D3  every input file the deck names (mesh, forcing, restart, ...) exists, resolved from the
      deck's own folder when relative
  D4  every observation names a variable and an output file, and no two observation lists write
      the same file (the second would overwrite the first)
  D5  every observed variable is a field this deck can produce: a state evaluator, a PK's primary
      variable, or a field in the ATS output registry (WARN, since the registry is a source scrape)
  D6  with --hydrology-only: no PK is chemistry or transport, and no evaluator is a transport one
  D7  no evaluator is keyed to a tag ("<key>@<tag>") of a PK the deck no longer defines

Exit: 0 clean, 1 warnings only, 2 errors.

usage: check_ats_deck.py DECK.xml [--registry CDL] [--hydrology-only] [--json]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

REQUIRED_TOP = ("mesh", "regions", "cycle driver", "PKs", "state")
INPUT_FILE_PARAMS = {"file", "restart file", "filename", "file name", "engine input file"}
CHEM_TRANSPORT_WORDS = ("chemistry", "transport", "alquimia")
TRANSPORT_EVALUATOR_TYPES = ("dispersion tensor",)


def _child(pl, name):
    return pl.find(f"./ParameterList[@name='{name}']") if pl is not None else None


def _param(pl, name):
    p = pl.find(f"./Parameter[@name='{name}']")
    return p.get("value") if p is not None else None


def _tree_nodes(node):
    for c in node.findall("./ParameterList"):
        yield c
        yield from _tree_nodes(c)


def _bare(name: str) -> str:
    """`canopy-throughfall_drainage_rain` -> `throughfall_drainage_rain`: the registry's source
    tier holds field keys without the domain prefix a PK adds."""
    head, sep, rest = name.partition("-")
    return rest if sep and head in ("surface", "snow", "subsurface", "canopy", "litter") else name


def default_registry() -> Path | None:
    try:
        from models.ats.datasets import ATS_DATASETS
    except Exception:
        return None
    for ds in ATS_DATASETS.values():
        p = REPO / ds.output_cdl
        if p.exists():
            return p
    return None


def registry_fields(cdl: Path | None) -> set[str]:
    if cdl is None:
        return set()
    from models.ats.output_parser import ATSOutputParser
    return set(ATSOutputParser().parse(cdl))


def observations(root):
    """Yield (list name, output file, [variables]) for both observation-list forms."""
    obs = _child(root, "observations")
    if obs is None:
        return
    for o in obs.findall("./ParameterList"):
        fn = _param(o, "observation output filename")
        oq = _child(o, "observed quantities")
        if oq is not None:
            vs = [_param(q, "variable") for q in oq.findall("./ParameterList")]
        else:
            vs = [_param(o, "variable")]
        yield o.get("name"), fn, vs


def check(deck: Path, registry: Path | None, hydrology_only: bool) -> list[dict]:
    out: list[dict] = []

    def add(code, level, msg):
        out.append({"check": code, "level": level, "message": msg})

    try:
        root = ET.parse(deck).getroot()
    except ET.ParseError as e:
        add("D0", "ERROR", f"not parseable XML: {e}")
        return out

    for name in REQUIRED_TOP:
        if _child(root, name) is None:
            add("D1", "ERROR", f"missing top-level list {name!r}")

    pks = _child(root, "PKs")
    defs = {c.get("name"): _param(c, "PK type") for c in pks.findall("./ParameterList")} if pks is not None else {}
    tree = _child(_child(root, "cycle driver"), "PK tree")
    in_tree = {}
    if tree is None:
        add("D2", "ERROR", "no 'cycle driver/PK tree'")
    else:
        for n in _tree_nodes(tree):
            in_tree[n.get("name")] = _param(n, "PK type")
        for name, typ in in_tree.items():
            if name not in defs:
                add("D2", "ERROR", f"PK tree node {name!r} has no definition in PKs")
            elif typ and defs[name] and typ != defs[name]:
                add("D2", "ERROR", f"PK {name!r}: tree says type {typ!r}, definition says {defs[name]!r}")
        for name in defs:
            if name not in in_tree:
                add("D2", "ERROR", f"PK definition {name!r} is not in the PK tree (orphan)")

    base = deck.resolve().parent
    for p in root.iter("Parameter"):
        if p.get("name") in INPUT_FILE_PARAMS and p.get("value"):
            v = p.get("value")
            path = Path(v) if v.startswith("/") else base / v
            if not path.exists():
                add("D3", "ERROR", f"input file {v!r} (parameter {p.get('name')!r}) does not exist")

    known = registry_fields(registry)
    state = _child(root, "state")
    evs = _child(state, "evaluators")
    ev_names = {c.get("name") for c in evs.findall("./ParameterList")} if evs is not None else set()
    primaries = {p.get("value") for p in root.iter("Parameter")
                 if p.get("name") in ("primary variable key", "primary variable")}
    producible = known | {n.split("@")[0] for n in ev_names} | primaries
    seen_files: dict[str, str] = {}
    for name, fn, vs in observations(root):
        if not fn:
            add("D4", "ERROR", f"observation {name!r} names no output file")
        elif fn in seen_files:
            add("D4", "ERROR", f"observations {seen_files[fn]!r} and {name!r} both write {fn!r}")
        else:
            seen_files[fn] = name
        for v in vs:
            if not v:
                add("D4", "ERROR", f"observation {name!r} has an entry with no variable")
            elif producible and v not in producible and _bare(v) not in producible:
                add("D5", "WARN", f"observation {name!r}: variable {v!r} is not a state evaluator, "
                                  f"a PK primary variable or a registry field")

    if hydrology_only:
        for name, typ in defs.items():
            if typ and any(w in typ.lower() for w in CHEM_TRANSPORT_WORDS):
                add("D6", "ERROR", f"PK {name!r} is of type {typ!r} in a hydrology-only deck")
        if evs is not None:
            for c in evs.findall("./ParameterList"):
                t = _param(c, "evaluator type") or ""
                if t in TRANSPORT_EVALUATOR_TYPES:
                    add("D6", "ERROR", f"evaluator {c.get('name')!r} ({t}) is a transport evaluator")

    pk_tags = {n.replace(" ", "_") for n in defs}
    for n in ev_names:
        if "@" in n:
            tag = n.split("@", 1)[1]
            stem = tag.rsplit("_", 1)[0] if tag.endswith(("_next", "_current")) else tag
            if stem not in pk_tags:
                add("D7", "ERROR", f"evaluator {n!r} is keyed to tag {tag!r}, but no PK {stem!r} is defined")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--registry", type=Path, help="ATS output registry CDL (default: the dataset's)")
    ap.add_argument("--hydrology-only", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    reg = a.registry or default_registry()
    findings = check(a.deck, reg, a.hydrology_only)
    if a.json:
        print(json.dumps({"deck": str(a.deck), "registry": str(reg), "findings": findings}, indent=2))
    else:
        for f in findings:
            print(f"{f['level']:5s} [{f['check']}] {f['message']}")
        n_e = sum(f["level"] == "ERROR" for f in findings)
        n_w = sum(f["level"] == "WARN" for f in findings)
        print(f"check_ats_deck: {a.deck.name}: {n_e} error(s), {n_w} warning(s)")
    if any(f["level"] == "ERROR" for f in findings):
        return 2
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
