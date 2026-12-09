#!/usr/bin/env python
"""Generate A2MC's configuration knowledge graph: who sets and reads each `A2MC_*` variable, what it
means, which layer owns it, and how each model binds the shared concept names.

visibility: public

The graph merges four sources, none of them copied:
  * the hand-written data: `docs/a2mc_graph/config_data.yaml` (ships) and, when present,
    `docs/a2mc_graph_private/config_data_private.yaml` (on no sync leg): each variable's category and
    meaning, the concept variables, the retired names beyond the table below, and strings that are
    not configuration;
  * each model's `spec.py`: `config_bindings` and `config_not_applicable` (models/base.py);
  * `tools/retired_names.py`: the names that are refused, with their successors;
  * `tools/config_graph.py`: who sets and who reads each variable. The graph records the FILE, not
    the line: a line number moves with every edit above it, so a graph that recorded lines would be
    out of date after nearly any commit. `python tools/config_graph.py --var NAME` gives the lines.

It writes, for the public graph in `docs/a2mc_graph/` and (when the private data is present) the
private graph in `docs/a2mc_graph_private/`:
  * `config_graph.json` / `config_graph_private.json`: the graph as node-link JSON;
  * `A2MC_Config_Card.md` / `A2MC_Config_Card_Private.md`: the full picture, written for an agent;
  * `A2MC_Config_Network.html` / `A2MC_Config_Network_Private.html`: the graph drawn.

The public graph holds only variables in the public data whose code occurrences ship: what ships
is read from the public sync leg's own include and exclude lists (`scripts/sync_adapterkit_to_public.sh`)
and the `visibility: private` headers it derives exclusions from, never decided here.

    python tools/generate_config_graph.py            # write both graphs
    python tools/generate_config_graph.py --check    # exit 1 if a written file is out of date

Interpreter: the project environment (`~/a2mc_env/bin/python`); it imports the model packages.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import fnmatch
import html
import importlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import config_graph as cg  # noqa: E402
import retired_names as rn  # noqa: E402

PUBLIC_DIR = ROOT / "docs" / "a2mc_graph"
PRIVATE_DIR = ROOT / "docs" / "a2mc_graph_private"
PUBLIC_DATA, PRIVATE_DATA = cg.DATA_FILES
TEMPLATE = PUBLIC_DIR / "config_template.html"
UNLISTED_BASELINE = PUBLIC_DIR / "config_unlisted_baseline.json"
LEG = ROOT / "scripts" / "sync_adapterkit_to_public.sh"
MODELS = cg.MODELS
HOST_PATH = re.compile(r"(/global/|/pscratch/|/cfs/cdirs/|/Users/[A-Za-z])")


# ------------------------------------------------------------------------------------- inputs

def load_yaml(path: Path) -> dict:
    import yaml
    return yaml.safe_load(path.read_text()) or {}


def model_specs() -> dict:
    from models.registry import get_model
    out = {}
    for m in MODELS:
        importlib.import_module(f"models.{m}")
        out[m] = get_model(m).spec
    return out


def _leg_array(text: str, name: str) -> list:
    m = re.search(rf"^{name}=\(\n(.*?)^\)", text, re.M | re.S)
    return re.findall(r'^\s*"([^"]+)"', m.group(1), re.M) if m else []


class ShipRule:
    """Whether a tracked file ships on the public leg, from the leg's own lists."""

    def __init__(self, leg: Path = LEG):
        text = leg.read_text()
        self.include = _leg_array(text, "INCLUDE_FILES")
        self.exclude = _leg_array(text, "EXCLUDE_PATTERNS")
        self.private = set()                       # the leg's derived private scripts, by basename
        for d in ("tools", "tests"):
            for f in sorted((ROOT / d).glob("*.py")) + sorted((ROOT / d).glob("*.sh")):
                head = "\n".join(f.read_text(errors="ignore").splitlines()[:40])
                if re.search(r"^[\s#]*visibility:\s*private\s*$", head, re.M):
                    self.private.add(f.name)

    def ships(self, path: str) -> bool:
        if not any(path == e or (e.endswith("/") and fnmatch.fnmatch(path, e + "*")) or fnmatch.fnmatch(path, e)
                   for e in self.include):
            return False
        base = path.rsplit("/", 1)[-1]
        for p in self.exclude:
            core = p.rstrip("/")
            if "/" not in core:
                if fnmatch.fnmatch(base, core) or any(fnmatch.fnmatch(part, core) for part in path.split("/")[:-1]):
                    return False
            elif fnmatch.fnmatch(path, core + "*") or fnmatch.fnmatch(path, "*/" + core.lstrip("*/") + "*"):
                return False
        return not (path.startswith(("tools/", "tests/")) and base in self.private)






# ------------------------------------------------------------------------------------- the graph

def build(private: bool, data_pub: dict, data_priv: dict, specs: dict, g: dict, ship: ShipRule) -> dict:
    """The graph as a dict: variables, concepts, bindings, retired, layers, and the edges."""
    variables = dict(data_pub.get("variables") or {})
    categories = dict(data_pub.get("categories") or {})
    if private:
        variables.update(data_priv.get("variables") or {})
        categories.update(data_priv.get("categories") or {})
    concepts = data_pub.get("concepts") or {}
    bindings = {}                                   # own name -> (model, role)
    not_applicable = {}                             # (model, role) -> reason
    for m, spec in specs.items():
        for role, own in spec.config_bindings.items():
            bindings[own] = (m, role)
        for role, why in spec.config_not_applicable.items():
            not_applicable[(m, role)] = why
    retired = {old: {"successor": new, "how": "refused (tools/retired_names.py)"} for old, new in rn.RETIRED.items()}
    retired.update(data_pub.get("retired") or {})
    not_config = data_pub.get("not_configuration") or {}

    def all_occurrences(v):
        e = g.get(v) or {"set": [], "read": [], "record": []}
        return e["set"], e["read"]

    def occurrences(v):
        """Setters and readers; the public graph names only files that ship."""
        sets, reads = all_occurrences(v)
        if private:
            return sets, reads
        return [r for r in sets if ship.ships(r[0])], [r for r in reads if ship.ships(r[0])]

    def shippable(v):
        sets, reads = all_occurrences(v)
        locs = [r[0] for r in sets + reads]
        return not locs or any(ship.ships(p) for p in locs)

    if not private:
        variables = {v: e for v, e in variables.items() if shippable(v)}

    def files(rows):
        return sorted({p for p, _, _ in rows})

    nodes, links = [], []
    for v, e in sorted(variables.items()):
        sets, reads = occurrences(v)
        nodes.append({"id": v, "kind": "variable", "category": e.get("category"), "meaning": e.get("meaning"),
                      "required": e.get("required"), "asked_by": e.get("asked_by"), "default": e.get("default"),
                      "layers": sorted({cg.layer_of(p) for p, _, _ in sets}),
                      "models": sorted({cg.model_of(p) for p, _, _ in sets + reads}),
                      "set_by": files(sets), "read_by": files(reads)})
        for p in files(sets):
            links.append({"source": cg.layer_of(p), "target": v, "kind": "sets", "at": p})
        for p in files(reads):
            links.append({"source": p, "target": v, "kind": "reads"})
        for d in e.get("derived_from") or []:
            links.append({"source": v, "target": d, "kind": "derived_from"})
        if e.get("asked_by"):
            links.append({"source": e["asked_by"], "target": v, "kind": "asks_for"})
    for c, e in sorted(concepts.items()):
        sets, reads = occurrences(c)
        nodes.append({"id": c, "kind": "concept", "meaning": e.get("meaning"), "why_per_model": e.get("why_per_model"),
                      "every_model": e.get("every_model"), "read_by": files(reads)})
        for p in files(reads):
            links.append({"source": p, "target": c, "kind": "reads"})
    for own, (m, role) in sorted(bindings.items()):
        sets, _ = occurrences(own)
        nodes.append({"id": own, "kind": "binding", "model": m, "concept": f"A2MC_MODEL_{role}",
                      "set_by": files(sets)})
        links.append({"source": m, "target": own, "kind": "binds", "concept": f"A2MC_MODEL_{role}"})
        links.append({"source": f"A2MC_MODEL_{role}", "target": own, "kind": "derived_from"})
    for (m, role), why in sorted(not_applicable.items()):
        links.append({"source": m, "target": f"A2MC_MODEL_{role}", "kind": "not_applicable", "why": why})
    for old, e in sorted(retired.items()):
        nodes.append({"id": old, "kind": "retired", "successor": e["successor"], "how": e["how"]})
        links.append({"source": old, "target": e["successor"], "kind": "replaced_by", "how": e["how"]})
    for m in MODELS:
        nodes.append({"id": m, "kind": "model", "display_name": specs[m].display_name})

    listed = set(variables) | set(concepts) | set(bindings) | set(retired) | set(not_config)
    if not private:
        listed |= set((data_priv.get("variables") or {}))      # private names are listed, just not shown
    unlisted = sorted(v for v, e in g.items() if (e["set"] or e["read"]) and v not in listed
                      and (private or shippable(v)))
    return {"schema": 1, "graph": "private" if private else "public", "categories": categories,
            "nodes": nodes, "links": links, "unlisted": unlisted,
            "limits": {k: len(v) for k, v in cg.limits(cg.grep_rows()).items()}}


# ------------------------------------------------------------------------------------- outputs

def card(graph: dict) -> str:
    """The full picture, written for an agent to read."""
    priv = graph["graph"] == "private"
    by_kind = defaultdict(list)
    for n in graph["nodes"]:
        by_kind[n["kind"]].append(n)
    na = [l for l in graph["links"] if l["kind"] == "not_applicable"]
    out = ["# A2MC configuration card" + (" (private)" if priv else ""), "",
           "GENERATED FILE. Do not edit. Regenerate: `python tools/generate_config_graph.py`. "
           "The hand-written meanings are in `docs/a2mc_graph/config_data.yaml`"
           + (" and `docs/a2mc_graph_private/config_data_private.yaml`" if priv else "") + "; who sets and reads each "
           "variable comes from `tools/config_graph.py`.", "",
           "## 1. The rule", "",
           "Every `A2MC_*` variable is one of three kinds, compared by what it means, never by how its name ends:",
           "", "- **shared**: one name for every model that has the quantity, set in the config files;",
           "- **concept**: a quantity every model has in its own form. A2MC code reads the shared name `A2MC_MODEL_<ROLE>`; "
           "each site config sets it from its model's own `A2MC_<MODEL>_<ROLE>` on the next line, and each model's `spec.py` "
           "declares the binding;",
           "- **model-only**: a quantity only one model has.", "",
           "## 2. Layers, in override order", "",
           "Machine config (`a2mc_noncime_config.sh`), then the site config (`use_cases/<Model>_<Case>/config/<case>_config.sh`), "
           "which overrides with a plain `export`, then a round wrapper (`<case>_config_r<N>.sh`), which sources the site config "
           "and overrides it again. Template site configs carry placeholders. Run templates and job scripts read values; a Python "
           "setter derives a value at run time.", "",
           "## 3. Shared variables, by category", ""]
    cats = graph["categories"]
    shared = [n for n in by_kind["variable"] if n.get("category") not in ("modelonly",)]
    for ck in cats:
        rows = sorted((n for n in shared if n.get("category") == ck), key=lambda n: n["id"])
        if not rows:
            continue
        out += [f"### {cats[ck]['title']}", "", cats[ck]["rule"], "",
                "| variable | meaning | set in | asked by |", "|---|---|---|---|"]
        for n in rows:
            ask = n.get("asked_by") or ""
            if n.get("required"):
                ask = (ask + "; required").lstrip("; ")
            out.append(f"| `{n['id']}` | {n['meaning']} | {', '.join(n['layers']) or 'nothing'} | {ask} |")
        out.append("")
    out += ["## 4. Concept variables", "", "| concept | meaning | " + " | ".join(MODELS) + " |",
            "|---|---|" + "---|" * len(MODELS)]
    binds = {(l["source"], l["concept"]): l["target"] for l in graph["links"] if l["kind"] == "binds"}
    nas = {(l["source"], l["target"]): l["why"] for l in na}
    for n in sorted(by_kind["concept"], key=lambda n: n["id"]):
        cells = []
        for m in MODELS:
            if (m, n["id"]) in binds:
                cells.append(f"`{binds[(m, n['id'])]}`")
            elif (m, n["id"]) in nas:
                cells.append("not bound")
            else:
                cells.append("**missing**")
        out.append(f"| `{n['id']}` | {n['meaning']} Per model because {n['why_per_model']}. | " + " | ".join(cells) + " |")
    out += [""] + [f"- **{m}** binds no `{c}`: {why}" for (m, c), why in sorted(nas.items())] + ["",
            "## 5. Model-only variables", "", "| variable | models | meaning |", "|---|---|---|"]
    for n in sorted((n for n in by_kind["variable"] if n.get("category") == "modelonly"), key=lambda n: n["id"]):
        out.append(f"| `{n['id']}` | {', '.join(m for m in n['models'] if m != 'A2MC') or ''} | {n['meaning']} |")
    out += ["", "## 6. Retired names", "", "| retired | successor | how |", "|---|---|---|"]
    for n in sorted(by_kind["retired"], key=lambda n: n["id"]):
        out.append(f"| `{n['id']}` | `{n['successor']}` | {n['how']} |")
    out += ["", "## 7. What this graph cannot see", "",
            f"- Code lines naming a variable no pattern in `tools/config_graph.py` classifies: "
            f"{graph['limits'].get('built at run time', 0)} built at run time and "
            f"{graph['limits'].get('named but not classified', 0)} named but not classified "
            "(a table, a tuple, a call split across lines). `python tools/config_graph.py --limits` lists them.",
            "- Variables set or read in code and in no data file: "
            + (", ".join(f"`{v}`" for v in graph["unlisted"]) if graph["unlisted"] else "none") + "."]
    if priv:
        out += ["", "The CIME-line variables (category `cime`) belong to the ELM-FATES line, which is maintained on `main`, "
                "not here; they are listed so the inventory is complete and modelled no further."]
    return "\n".join(out) + "\n"


GROUP = {"model": "meta", "concept": "knowledge", "binding": "calibration", "retired": "authoring"}


def page(graph: dict) -> str:
    """The graph drawn with the shared page template. Tool options and consumers are left out."""
    sys.path.insert(0, str(ROOT / "tools"))
    from generate_harness_graph import render
    nodes, edges = {}, []
    for n in graph["nodes"]:
        if n["kind"] == "variable":
            if n.get("category") == "toolopt":
                continue
            grp = "calibration" if n.get("category") == "modelonly" else "phase"
            nodes[n["id"]] = (grp, f"{n.get('meaning') or ''}")
        elif n["kind"] == "concept":
            nodes[n["id"]] = ("knowledge", f"{n['meaning']} Per model because {n['why_per_model']}.")
        elif n["kind"] == "binding":
            nodes[n["id"]] = ("calibration", f"{n['model']}'s binding of {n['concept']}.")
        elif n["kind"] == "retired":
            nodes[n["id"]] = ("authoring", f"Retired: replaced by {n['successor']}; {n['how']}.")
        elif n["kind"] == "model":
            nodes[n["id"]] = ("meta", f"The {n['display_name']} adapter (models/{n['id']}/).")
    seen = set()
    for l in graph["links"]:
        a, b, k = l["source"], l["target"], l["kind"]
        if k == "sets":
            if b not in nodes:
                continue
            nodes.setdefault(a, ("modeldev", f"A configuration layer: {a}."))
        elif k == "asks_for":
            nodes.setdefault(a, ("authoring", f"A setup step that asks the user for a value: {a}."))
        elif k == "reads":
            continue
        if a in nodes and b in nodes and (a, b, k) not in seen:
            seen.add((a, b, k))
            edges.append((a, b, k, k.replace("_", " ")))
    clean = {k: (g, s.replace("'", "’")) for k, (g, s) in nodes.items()}
    title = "A2MC configuration network" + (" (private)" if graph["graph"] == "private" else "")
    desc = (f"{len(clean)} nodes: the shared and model-only variables, the concept variables and each model's binding, "
            "the layers that set them, the setup steps that ask for them, and the retired names. Tool options and the "
            "files that read each variable are in config_graph.json and the card.")
    return render(clean, edges, template=TEMPLATE, heading=title, desc=desc)


def outputs(private: bool, graph: dict) -> dict:
    d, suffix = (PRIVATE_DIR, "_private") if private else (PUBLIC_DIR, "")
    return {d / f"config_graph{suffix}.json": json.dumps(graph, indent=1, sort_keys=False) + "\n",
            d / f"A2MC_Config_Card{'_Private' if private else ''}.md": card(graph),
            d / f"A2MC_Config_Network{'_Private' if private else ''}.html": page(graph)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="exit 1 if a written file is out of date")
    a = ap.parse_args(argv)
    data_pub = load_yaml(PUBLIC_DATA)
    data_priv = load_yaml(PRIVATE_DATA) if PRIVATE_DATA.is_file() else {}
    specs, g, ship = model_specs(), cg.scan_rows(cg.grep_rows()), ShipRule()
    files = outputs(False, build(False, data_pub, data_priv, specs, g, ship))
    if data_priv:
        files.update(outputs(True, build(True, data_pub, data_priv, specs, g, ship)))
    stale = [p for p, text in files.items() if not p.is_file() or p.read_text() != text]
    if a.check:
        for p in stale:
            print(f"  OUT OF DATE: {p.relative_to(ROOT)} -- run: python tools/generate_config_graph.py", file=sys.stderr)
        return 1 if stale else 0
    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        print(f"  wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
