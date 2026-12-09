#!/usr/bin/env python
"""Build the ecosys knowledge base (vector index and knowledge graph) for a registered profile.

visibility: public

The ecosys member of the per-model builders (`scripts/build_ecosim_rag.py`,
`scripts/build_pflotran_rag.py`, `scripts/build_ats_rag.py`, `scripts/build_dvmdostem_rag.py`). It
reuses the shared building blocks (`rag.loader`, `rag.vector_store`, `rag.knowledge_graph`) and the
shared guards and staging (`tools/kb_build_guards.py`, `tools/kb_index_sync.py`), and reads this
model's own inputs, all committed in this repository, so a build needs no model checkout and no case:

  * THE WIKI, the milestone's `model_wiki_subdir` under `docs/ecosys-knowledge-base/`.
  * THE FIELD MAP, the milestone's `param_file`: every field of every input file, in reading order,
    with its variable, position, type, units, meaning and reading line. ecosys reads its inputs by
    position and its files carry no names, so the map is the model's parameter inventory. A
    parameter NODE is the Fortran variable a position fills (`VCMX`, `RSC(1,0)`), for the four
    files a calibration can perturb: plant type, soil, site and topography.
  * THE OUTPUT REGISTRY, the milestone's `output_cdl`: every column of every daily and hourly tape.
    An output NODE is a column header; a header written on several tapes is one node that records
    every tape it is on.
  * THE CURATED SEED, the milestone's `curated_yaml_path` (`models/ecosys/curated_seed.yaml`), with
    the field names the other adapters' seeds use: a mechanism's `parameters` and `affects`, a
    parameter's `controls`, `affects` and `related_to`, an output's `direct_drivers` and
    `indirect_drivers`, a category's `mechanisms` and `key_outputs`. Every one becomes edges; a
    parameter's `guard` and `inert` become attributes of its node.

Where it writes, and the guards it runs on itself: the seed-citation checker
(`tools/check_ecosys_seed_citations.py`) runs before anything is built. The build writes into
`tmp/kb_staging/<profile>/`; coverage, the golden queries and the nothing-lost check run against
that stage, and `rag/` is replaced only when all pass. The index is updated in proportion to the
change; `--rebuild` re-embeds every chunk.

What makes it FAIL: a seed citation that does not resolve (exit 5); a seed parameter that is not a
field of the four files, or a missing wiki, field map, output registry or seed (exit 2); a staged
index that fails coverage or a golden query (exit 4) or loses committed knowledge (exit 6). It
never writes an empty graph.

Usage:
    ~/a2mc_env/bin/python scripts/build_ecosys_rag.py [--profile P] [--rebuild --reason "..."]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import yaml  # noqa: E402

from rag.loader import load_markdown_files, chunk_documents          # noqa: E402
from rag.vector_store import FATESVectorStore                        # noqa: E402

from tools.kb_profile import NoMatch, kb_commit, resolve_or_default  # noqa: E402
from tools.kb_build_guards import (PARTS, after_build, before_build, promote,  # noqa: E402
                                   record_history, release_vector_store, stage)
from tools.kb_index_sync import sync_index  # noqa: E402

# Never written here: `main()` takes `--profile`, else the milestone tools/kb_profile.py resolves.
PROFILE: str | None = None
COLLECTION = "ecosys_knowledge"
MODEL = "ecosys"
SEED_CHECKER = "tools/check_ecosys_seed_citations.py"
KINDS = {"plant_type": "plant-type file", "soil": "soil file", "site": "site file", "topography": "topography file"}


def _rel(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def load_milestone() -> dict:
    ms = json.loads((REPO / "rag/milestones.json").read_text())["milestones"]
    if PROFILE not in ms:
        sys.exit(f"ERROR: milestone {PROFILE} not registered in rag/milestones.json")
    return ms[PROFILE]


def parameter_inventory(field_map: Path) -> dict:
    """{variable: {kind, record, position, type, units, meaning, read_at, constraint}} for every
    named field of the four files a calibration can perturb. The first field to fill a variable is
    its entry; a variable filled at several positions records how many."""
    fmap = yaml.safe_load(field_map.read_text())
    inv: dict = {}
    for kind in KINDS:
        for rec in fmap["file_kinds"][kind].get("records") or []:
            fields = rec.get("fields")
            for f in fields if isinstance(fields, list) else []:
                if not f.get("name"):
                    continue
                e = inv.setdefault(f["name"], {
                    "kind": kind, "record": rec.get("record"), "position": f.get("position"),
                    "type": f.get("type"), "units": f.get("units"), "meaning": f.get("meaning") or "",
                    "read_at": f.get("read_at") or "", "constraint": f.get("constraint"),
                    "per_layer": "layer" in str(f.get("count") or rec.get("read_mode") or ""), "n_positions": 0})
                e["n_positions"] += 1
    return inv


def output_inventory(registry: Path) -> dict:
    """{column: {tapes, units, semantics, area_basis, meaning, written_at}}, a column on several tapes once."""
    reg = yaml.safe_load(registry.read_text())
    out: dict = {}
    for tape, t in reg["tapes"].items():
        for c in t["columns"]:
            e = out.setdefault(c["name"], {"tapes": [], "units": c.get("units"), "semantics": c.get("semantics"),
                                           "area_basis": c.get("area_basis"), "meaning": c.get("meaning") or "",
                                           "written_at": c.get("written_at") or "", "kind": t["kind"]})
            e["tapes"].append(tape)
    return out


def unresolved_seed_parameters(seed: dict, inv: dict) -> list:
    return sorted(n for n in (seed.get("parameters") or {}) if n not in inv)


# ---------------------------------------------------------------------------
# Chunks: definitions (every field and output column) and the seed's prose.
# ---------------------------------------------------------------------------
def build_definition_chunks(inv: dict, outputs: dict, seed: dict) -> list:
    chunks = []
    seed_params = seed.get("parameters") or {}
    seed_outs = seed.get("outputs") or {}
    for name, e in inv.items():
        cur = seed_params.get(name, {}) or {}
        content = (
            f"ecosys input field {name} ({KINDS[e['kind']]}, record {e['record']}, position {e['position']}"
            + (", one value per soil layer" if e["per_layer"] else "") + f"). Type {e['type']}"
            + (f", units {e['units']}" if e["units"] else "") + f". {e['meaning']} Read at {e['read_at']}. "
            + (f"Constraint: {e['constraint'].get('rule')} ({e['constraint'].get('citation')}). "
               if isinstance(e["constraint"], dict) else "")
            + ("INERT at this model version: the model reads it and never uses it, so changing it changes "
               "nothing. " if cur.get("inert") else "")
            + (f"Constraint: {str(cur['guard']).strip()} " if cur.get("guard") else "")
            + (f"Calibration: {cur['calibration_notes'].strip()}" if cur.get("calibration_notes") else ""))
        chunks.append({
            "content": content, "source": f"param:{name}", "type": "parameter-definition",
            "title": name, "format": "definition", "entity_type": "parameter",
            "param_category": cur.get("category") or e["kind"], "is_pft_specific": e["kind"] == "plant_type",
            "chunk_id": f"ecosys/param/{name}",
        })
    for name, o in outputs.items():
        diag = ((seed_outs.get(name) or {}).get("diagnostic_value") or "").strip()
        content = (
            f"ecosys output column {name} ({o['kind']} output, on {', '.join(o['tapes'])}). {o['meaning']} "
            + (f"Units {o['units']}. " if o["units"] else "") + f"Temporal meaning: {o['semantics']}. "
            + f"Area basis: {o['area_basis']}"
            + (" (divided by the summed area of every cell of the grid). " if o["area_basis"] == "landscape" else ". ")
            + f"Written at {o['written_at']}, to the per-cell text file of its tape when the tape's "
              f"output-control file switches it on. " + (f"Diagnostic: {diag}" if diag else ""))
        chunks.append({
            "content": content, "source": f"output:{name}", "type": "output-definition",
            "title": name, "format": "definition", "entity_type": "output",
            "output_category": o["tapes"][0], "dimension_level": o["kind"],
            "chunk_id": f"ecosys/output/{name}",
        })
    return chunks


def build_curated_chunks(seed: dict) -> list:
    """One chunk per curated entity, so a query can reach the curated statement with its citations."""
    chunks = []
    for mname, m in (seed.get("mechanisms") or {}).items():
        chunks.append({
            "content": (f"Mechanism {mname}: {m.get('description', '')} Code: {m.get('code_reference', '')}. "
                        f"Parameters: {', '.join(m.get('parameters') or [])}. "
                        f"Affects: {', '.join(m.get('affects') or [])}. {(m.get('notes') or '').strip()}"),
            "source": f"curated:mechanism:{mname}", "type": "curated-mechanism", "title": mname,
            "format": "curated", "entity_type": "mechanism", "chunk_id": f"ecosys/mechanism/{mname}",
        })
    for cname, c in (seed.get("categories") or {}).items():
        chunks.append({
            "content": (f"Category {cname} ({c.get('full_name', '')}): {c.get('description', '')} "
                        f"Mechanisms: {', '.join(c.get('mechanisms') or [])}. "
                        f"Key outputs: {', '.join(c.get('key_outputs') or [])}."),
            "source": f"curated:category:{cname}", "type": "curated-category", "title": cname,
            "format": "curated", "entity_type": "category", "chunk_id": f"ecosys/category/{cname}",
        })
    for pname, par in (seed.get("parameters") or {}).items():
        par = par or {}
        chunks.append({
            "content": (f"Parameter {pname} (category {par.get('category', '')}): "
                        f"{(par.get('calibration_notes') or '').strip()} "
                        f"Controls: {', '.join(par.get('controls') or [])}. "
                        f"Affects: {', '.join(par.get('affects') or [])}. "
                        + (f"Constraint: {str(par['guard']).strip()} " if par.get("guard") else "")
                        + ("INERT: read and never used. " if par.get("inert") else "")
                        + f"Code: {par.get('code_location', '')}."),
            "source": f"curated:parameter:{pname}", "type": "curated-parameter", "title": pname,
            "format": "curated", "entity_type": "parameter", "chunk_id": f"ecosys/parameter/{pname}",
        })
    for oname, o in (seed.get("outputs") or {}).items():
        chunks.append({
            "content": (f"Output {oname}: {o.get('description', '')} {(o.get('diagnostic_value') or '').strip()} "
                        f"Direct drivers: {', '.join(o.get('direct_drivers') or [])}. "
                        f"Indirect drivers: {', '.join(o.get('indirect_drivers') or [])}. "
                        f"Code: {o.get('code_location', '')}."),
            "source": f"curated:output:{oname}", "type": "curated-output", "title": oname,
            "format": "curated", "entity_type": "output", "chunk_id": f"ecosys/curated_output/{oname}",
        })
    return chunks


# ---------------------------------------------------------------------------
# Knowledge graph: every field and output column, and the seed's relations.
# ---------------------------------------------------------------------------
def build_graph(seed: dict, inv: dict, outputs: dict):
    from rag.knowledge_graph import FATESKnowledgeGraph
    kg = FATESKnowledgeGraph()
    P, M, O, C = kg.PARAMETER, kg.MECHANISM, kg.OUTPUT, kg.CATEGORY
    pid = lambda n: f"{P.lower()}:{n}"          # noqa: E731
    mid = lambda n: f"{M.lower()}:{n}"          # noqa: E731
    oid = lambda n: f"{O.lower()}:{n}"          # noqa: E731
    cid = lambda n: f"{C.lower()}:{n}"          # noqa: E731

    seed_cats = seed.get("categories") or {}
    seed_mechs = seed.get("mechanisms") or {}
    seed_params = seed.get("parameters") or {}
    seed_outs = seed.get("outputs") or {}

    # A category node for every file kind, curated or not, so an uncurated file's fields are grouped.
    for cname in list(seed_cats) + [k for k in KINDS if k not in seed_cats]:
        kg.add_category(cname, description=(seed_cats.get(cname) or {}).get("full_name") or KINDS.get(cname))
    for mname, m in seed_mechs.items():
        kg.add_mechanism(mname, description=m.get("description"), code_location=m.get("code_reference"))

    for name, e in inv.items():
        cur = seed_params.get(name, {}) or {}
        cat = cur.get("category") or e["kind"]
        kg.add_parameter(name, category=cat, description=e["meaning"] or None, units=e["units"],
                         code_location=cur.get("code_location") or e["read_at"])
        node = kg.graph.nodes[pid(name)]
        node.update({"file_kind": e["kind"], "record": e["record"], "position": e["position"],
                     "type": e["type"], "per_layer": bool(e["per_layer"]), "curated": bool(cur),
                     # where a writer finds it: the file, the READ record and the position within it
                     "addresses": [f"{KINDS[e['kind']]}: record {e['record']}, position {e['position']}"]})
        if cur.get("guard"):
            node["guard"] = str(cur["guard"]).strip()
        if cur.get("inert"):
            node["inert"] = True
            node["inert_note"] = (cur.get("calibration_notes") or "").strip()
        if cat and cid(cat) in kg.graph:
            kg.add_relationship(cid(cat), pid(name), kg.CONTAINS)

    for name, o in outputs.items():
        kg.add_output(name, description=o["meaning"], units=o["units"], level=o["kind"])
        kg.graph.nodes[oid(name)].update({"tapes": o["tapes"], "semantics": o["semantics"],
                                           "area_basis": o["area_basis"]})

    def has_output(n):
        return oid(n) in kg.graph

    skipped = []
    for cname, c in seed_cats.items():
        for mname in c.get("mechanisms") or []:
            if mid(mname) in kg.graph:
                kg.add_relationship(cid(cname), mid(mname), kg.CONTAINS)
        for oname in c.get("key_outputs") or []:
            if has_output(oname):
                kg.add_relationship(cid(cname), oid(oname), kg.AFFECTS)
            else:
                skipped.append(f"category {cname} key_output {oname}")
    for mname, m in seed_mechs.items():
        for pname in m.get("parameters") or []:
            if pid(pname) in kg.graph:
                kg.add_relationship(pid(pname), mid(mname), kg.CONTROLS)
            else:
                skipped.append(f"mechanism {mname} parameter {pname}")
        for oname in m.get("affects") or []:
            if has_output(oname):
                kg.add_relationship(mid(mname), oid(oname), kg.AFFECTS)
            else:
                skipped.append(f"mechanism {mname} affects {oname}")
    for pname, p in seed_params.items():
        p = p or {}
        if pid(pname) not in kg.graph:
            continue
        for mname in p.get("controls") or []:
            if mid(mname) in kg.graph:
                kg.add_relationship(pid(pname), mid(mname), kg.CONTROLS)
            else:
                skipped.append(f"parameter {pname} controls {mname}")
        for oname in p.get("affects") or []:
            if has_output(oname):
                kg.add_relationship(pid(pname), oid(oname), kg.AFFECTS)
            else:
                skipped.append(f"parameter {pname} affects {oname}")
        for rel in p.get("related_to") or []:
            if pid(rel) in kg.graph:
                kg.add_relationship(pid(pname), pid(rel), kg.DEPENDS_ON)
            else:
                skipped.append(f"parameter {pname} related_to {rel}")
    # An output names what drives IT, which is the question a diagnosis asks; it is not symmetric
    # with a parameter's `affects`, so both sides are walked.
    for oname, o in seed_outs.items():
        if not has_output(oname):
            skipped.append(f"output {oname} (not in the output registry)")
            continue
        for kind, field in (("direct", "direct_drivers"), ("indirect", "indirect_drivers")):
            for pname in o.get(field) or []:
                if pid(pname) not in kg.graph:
                    skipped.append(f"output {oname} {field} {pname}")
                    continue
                if kg.graph.has_edge(pid(pname), oid(oname)):
                    kg.graph.edges[pid(pname), oid(oname)].setdefault("driver_kind", kind)
                    continue
                kg.add_relationship(pid(pname), oid(oname), kg.AFFECTS, driver_kind=kind)
    if skipped:
        print(f"  WARNING: {len(skipped)} seed relation(s) name something the model does not have "
              f"and were NOT built:")
        for s in skipped[:40]:
            print(f"    {s}")
    kg.skipped_relations = skipped
    return kg


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the ecosys knowledge base for a registered profile.")
    ap.add_argument("--profile", help="the milestone to build (default: the one tools/kb_profile.py "
                                      "resolves for the commit in use)")
    ap.add_argument("--rebuild", action="store_true",
                    help="delete the index and re-embed every chunk (the default updates only what "
                         "changed); a profile with patches also needs --reason")
    ap.add_argument("--reason", help="one line on why this build is run, recorded in the build history")
    ap.add_argument("--no-write-counts", action="store_true",
                    help="do not write expected_counts back to rag/milestones.json")
    args = ap.parse_args()

    global PROFILE
    try:
        res = resolve_or_default(MODEL) if not args.profile else None
    except NoMatch as e:
        sys.exit(f"ERROR: {e}\nPass --profile to build a registered profile explicitly.")
    PROFILE = args.profile or res.profile
    if res is not None:
        print(f"  profile {PROFILE} resolved ({res.via}{': ' + res.note if res.note else ''})")

    ms = load_milestone()
    if ms.get("adapter") != MODEL:
        sys.exit(f"ERROR: {PROFILE} is a {ms.get('adapter') or 'fates'} profile, not a {MODEL} one")
    if args.rebuild and (ms.get("patches") or []) and len((args.reason or "").strip()) < 10:
        sys.exit(f"ERROR: {PROFILE} carries {len(ms['patches'])} patch(es), so --rebuild (a full re-embed) "
                 f"needs --reason \"<why every chunk must change>\" (10 characters or more).")

    wiki_dir = _rel(ms["knowledge_base_dir"]) / ms["model_wiki_subdir"]
    field_map = _rel(ms.get("param_file") or "")
    registry = _rel(ms.get("output_cdl") or "")
    curated_path = ms.get("curated_yaml_path")
    missing = [f"{what}: {p}" for what, p, ok in (
        ("wiki", wiki_dir, wiki_dir.is_dir()),
        ("field map (param_file)", field_map, field_map.is_file()),
        ("output registry (output_cdl)", registry, registry.is_file()),
        ("curated seed (curated_yaml_path)", curated_path, bool(curated_path) and _rel(curated_path).is_file()),
    ) if not ok]
    if missing:
        print("ERROR: the profile's inputs are not all present, so nothing was built (an empty graph "
              "is never written):", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 2

    os.environ["A2MC_RAG_ACTIVE"] = PROFILE
    print("=" * 68)
    print(f"  Building ecosys knowledge base: {PROFILE}")
    print(f"  wiki:       {wiki_dir}")
    print(f"  field map:  {field_map}")
    print(f"  outputs:    {registry}")
    print(f"  curated:    {curated_path}")
    print("=" * 68)

    seed = yaml.safe_load(_rel(curated_path).read_text()) or {}
    inv = parameter_inventory(field_map)
    outputs = output_inventory(registry)
    unresolved = unresolved_seed_parameters(seed, inv)
    if unresolved:
        print(f"ERROR: {len(unresolved)} seed parameter(s) are not a field of the plant-type, soil, site or "
              f"topography file, so nothing was built: {', '.join(unresolved)}", file=sys.stderr)
        return 2
    print(f"  input fields: {len(inv)}   output columns: {len(outputs)}   "
          f"curated parameters: {len(seed.get('parameters') or {})}")

    before_build(SEED_CHECKER, PROFILE)          # a broken citation stops the build here

    # Everything below writes into the stage; rag/ is replaced only after every guard passes.
    stage_dir = stage(PROFILE)
    persist_dir = stage_dir / "chroma_db" / PROFILE
    meta_out = stage_dir / "metadata" / f"{PROFILE}.json"
    os.environ["A2MC_RAG_DIR"] = str(stage_dir)

    # ---- vector layer ----
    wiki_docs = load_markdown_files(str(wiki_dir))
    for d in wiki_docs:
        d["kb_source"] = MODEL
    wiki_chunks = chunk_documents(wiki_docs)
    def_chunks = build_definition_chunks(inv, outputs, seed)
    cur_chunks = build_curated_chunks(seed)
    chunks = wiki_chunks + def_chunks + cur_chunks
    print(f"\nwiki pages: {len(wiki_docs)}   wiki chunks: {len(wiki_chunks)}   "
          f"definition chunks: {len(def_chunks)}   curated chunks: {len(cur_chunks)}")

    if args.rebuild and persist_dir.exists():
        shutil.rmtree(persist_dir)               # the staged copy; rag/ is replaced only on a pass
    vs = FATESVectorStore(persist_dir=str(persist_dir), collection_name=COLLECTION)
    index_update = {"mode": "full re-embed" if args.rebuild else "proportional",
                    **sync_index(vs.collection, chunks)}
    if args.rebuild:
        index_update["reason"] = (args.reason or "").strip() or None
    chunk_count = vs.collection.count()
    print(f"vector store documents: {chunk_count}  -> {persist_dir}")
    del vs
    release_vector_store()

    # ---- graph layer ----
    kg = build_graph(seed, inv, outputs)
    graph_out = stage_dir / "graphs" / f"{PROFILE}.json"
    kg.save(str(graph_out))
    n_nodes, n_edges = kg.graph.number_of_nodes(), kg.graph.number_of_edges()
    print(f"\ngraph: {n_nodes} nodes, {n_edges} edges  -> {graph_out}")
    if not n_edges:
        print("ERROR: the graph has no edges, so the seed's relations did not reach it. Nothing in "
              "rag/ was changed.", file=sys.stderr)
        return 2

    meta = {
        "metadata_schema_version": 1,
        "profile_name": PROFILE,
        "adapter": MODEL,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "model_commit_built": ms["model_commit_built"],
        "kb_commit": kb_commit(ms),
        "patches": [p["commit"] for p in (ms.get("patches") or [])],
        "wiki_subdir": ms["model_wiki_subdir"],
        "param_file": ms.get("param_file"),
        "output_cdl": ms.get("output_cdl"),
        "curated_yaml": curated_path,
        "layers_built": ["vector", "graph"],
        "index_update": index_update,
        "seed_relations_not_built": kg.skipped_relations,
        "stats": {"chunk_count": chunk_count, "graph_nodes": n_nodes, "graph_edges": n_edges,
                  "input_fields": len(inv), "output_columns": len(outputs)},
    }
    meta_out.parent.mkdir(parents=True, exist_ok=True)
    meta_out.write_text(json.dumps(meta, indent=2) + "\n")
    print(f"metadata -> {meta_out}")

    after_build(PROFILE, ("tools/check_rag_coverage.py", "tools/check_model_rag_queries.py",
                          "tools/check_kb_preserved.py"), stage_dir)
    record_history(PROFILE, stage_dir, args.reason)
    promote(PROFILE, stage_dir, PARTS)

    if not args.no_write_counts:
        mp = REPO / "rag/milestones.json"
        allm = json.loads(mp.read_text())
        counts = allm["milestones"][PROFILE].setdefault("expected_counts", {})
        counts["documents"], counts["nodes"], counts["edges"] = chunk_count, n_nodes, n_edges
        mp.write_text(json.dumps(allm, indent=2) + "\n")
        print(f"armed count-regression guard: documents={chunk_count} nodes={n_nodes} edges={n_edges}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
