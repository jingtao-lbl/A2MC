#!/usr/bin/env python3
"""derive_ats_deck.py -- derive one ATS input deck from another by a declared, recorded spec.

visibility: public

The ATS member of the per-model script family (`extract_ats_outputs.py`, `build_ats_rag.py`, this).
A published ATS case often ships a deck that does more than a calibration needs, for example a
coupled flow-and-reactive-transport run when only the hydrology is calibrated. This script keeps a
named branch of the deck's process-kernel (PK) tree and drops everything the spec names, so the
derivation is a reviewed file in the case rather than a hand edit nobody can replay.

The spec is YAML:

    pk_tree_root: water_balance          # this PK becomes the only top node of the cycle driver's
                                         # PK tree; every PK definition outside its subtree is dropped
    drop_evaluators: [dispersion_coefficient]          # state evaluators removed by name
    drop_evaluator_tags: [reactive_transport_next]     # evaluators named "<key>@<tag>" removed by tag
    drop_initial_conditions: [mineral_volume_fractions]
    keep_observations: [fluxes, surface flux]          # observation lists kept; all others dropped
    absolute_paths: true                 # rewrite relative input-file paths (mesh, forcing, restart)
                                         # to absolute ones resolved from the SOURCE deck's folder, so
                                         # the derived deck runs from any case directory
    set: {"cycle driver/end time": "2190.0"}           # optional: set a leaf by its ParameterList
                                                       # address (same addressing as the adapter)

Every key except `pk_tree_root` is optional. A name the spec lists that is not in the deck is an
ERROR, not a no-op: a misspelled name would otherwise leave the thing it meant to drop in place.

Check the result with `tools/check_ats_deck.py`.

usage: derive_ats_deck.py --deck SRC.xml --spec SPEC.yaml --out DST.xml [--report REPORT.json]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from models.ats.parameter_parser import set_parameter_values  # noqa: E402

# Parameters whose value is an INPUT file the run reads. Outputs (observation, checkpoint and
# visualization file names) are written relative to the run directory and are left alone.
INPUT_FILE_PARAMS = {"file", "restart file", "filename", "file name", "engine input file"}


class SpecError(ValueError):
    pass


def _child(pl, name):
    return pl.find(f"./ParameterList[@name='{name}']")


def _subtree_names(node) -> list[str]:
    names = []
    for c in node.findall("./ParameterList"):
        names.append(c.get("name"))
        names.extend(_subtree_names(c))
    return names


def _find_tree_node(node, name):
    for c in node.findall("./ParameterList"):
        if c.get("name") == name:
            return c
        hit = _find_tree_node(c, name)
        if hit is not None:
            return hit
    return None


def derive(src: Path, spec: dict) -> tuple[ET.ElementTree, dict]:
    tree = ET.parse(src)
    root = tree.getroot()
    report: dict = {"source": str(src), "dropped": {}, "paths_rewritten": []}

    # 1. PK tree: keep the named branch as the only top node.
    want = spec.get("pk_tree_root")
    if not want:
        raise SpecError("spec needs pk_tree_root")
    cd = _child(root, "cycle driver")
    pk_tree = _child(cd, "PK tree") if cd is not None else None
    if pk_tree is None:
        raise SpecError("deck has no 'cycle driver/PK tree'")
    node = _find_tree_node(pk_tree, want)
    if node is None:
        raise SpecError(f"pk_tree_root {want!r} is not in the deck's PK tree")
    kept = [want] + _subtree_names(node)
    dropped_tree = [n for n in _subtree_names(pk_tree) if n not in kept]
    node = copy.deepcopy(node)
    for c in list(pk_tree):
        if c.tag == "ParameterList":
            pk_tree.remove(c)
    pk_tree.append(node)
    report["pk_tree_kept"] = kept
    report["dropped"]["pk_tree_nodes"] = dropped_tree

    # 2. PK definitions outside the kept subtree.
    pks = _child(root, "PKs")
    gone = []
    for c in list(pks.findall("./ParameterList")):
        if c.get("name") not in kept:
            pks.remove(c)
            gone.append(c.get("name"))
    report["dropped"]["pk_definitions"] = gone

    # 3. Evaluators, initial conditions, observations.
    state = _child(root, "state")
    evs = _child(state, "evaluators")
    report["dropped"]["evaluators"] = _drop_named(evs, spec.get("drop_evaluators", []), "evaluator")
    tagged = []
    for tag in spec.get("drop_evaluator_tags", []):
        hits = [c for c in evs.findall("./ParameterList") if c.get("name", "").endswith("@" + tag)]
        if not hits:
            raise SpecError(f"no evaluator carries the tag @{tag}")
        for c in hits:
            evs.remove(c)
            tagged.append(c.get("name"))
    report["dropped"]["evaluators_by_tag"] = tagged
    report["dropped"]["initial_conditions"] = _drop_named(
        _child(state, "initial conditions"), spec.get("drop_initial_conditions", []),
        "initial condition")
    keep_obs = spec.get("keep_observations")
    if keep_obs is not None:
        obs = _child(root, "observations")
        have = [c.get("name") for c in obs.findall("./ParameterList")]
        missing = [n for n in keep_obs if n not in have]
        if missing:
            raise SpecError(f"keep_observations names lists the deck does not have: {missing}")
        report["dropped"]["observations"] = _drop_named(
            obs, [n for n in have if n not in keep_obs], "observation")
        report["observations_kept"] = list(keep_obs)

    # 4. Leaf edits by address.
    if spec.get("set"):
        missing = set_parameter_values(root, {k: str(v) for k, v in spec["set"].items()})
        if missing:
            raise SpecError(f"set names addresses the deck does not have: {missing}")
        report["set"] = spec["set"]

    # 5. Input paths made absolute against the SOURCE deck's folder.
    if spec.get("absolute_paths"):
        base = src.resolve().parent
        for p in root.iter("Parameter"):
            if p.get("name") in INPUT_FILE_PARAMS:
                v = p.get("value", "")
                if v and not v.startswith("/"):
                    a = (base / v).resolve()
                    if not a.exists():
                        raise SpecError(f"input file {v!r} does not resolve from {base}")
                    p.set("value", str(a))
                    report["paths_rewritten"].append([v, str(a)])
    return tree, report


def _drop_named(parent, names, what):
    if not names:
        return []
    if parent is None:
        raise SpecError(f"the deck has no list to drop {what}s from")
    out = []
    for n in names:
        c = _child(parent, n)
        if c is None:
            raise SpecError(f"{what} {n!r} is not in the deck")
        parent.remove(c)
        out.append(n)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--deck", required=True, type=Path)
    ap.add_argument("--spec", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--report", type=Path, help="write what was dropped and rewritten, as JSON")
    a = ap.parse_args(argv)
    spec = yaml.safe_load(a.spec.read_text()) or {}
    try:
        tree, report = derive(a.deck, spec)
    except SpecError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    if a.out.resolve() == a.deck.resolve():
        print("ERROR: --out must not overwrite the source deck", file=sys.stderr)
        return 2
    a.out.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(tree, space="  ")
    tree.write(a.out, encoding="utf-8", xml_declaration=False)
    report["out"] = str(a.out)
    report["spec"] = str(a.spec)
    if a.report:
        a.report.write_text(json.dumps(report, indent=2) + "\n")
    d = report["dropped"]
    print(f"derived {a.out}: kept PK tree {report['pk_tree_kept']}; dropped "
          f"{len(d['pk_definitions'])} PKs, {len(d['evaluators']) + len(d['evaluators_by_tag'])} "
          f"evaluators, {len(d['initial_conditions'])} initial conditions, "
          f"{len(d.get('observations', []))} observation lists; "
          f"{len(report['paths_rewritten'])} input paths made absolute")
    return 0


if __name__ == "__main__":
    sys.exit(main())
