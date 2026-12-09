#!/usr/bin/env python
"""Build the DVM-DOS-TEM knowledge base (vector index and knowledge graph) for a registered profile.

visibility: public

The DVM-DOS-TEM member of the per-model builders (`scripts/build_ecosim_rag.py`,
`scripts/build_pflotran_rag.py`, `scripts/build_ats_rag.py`). It reuses the shared building blocks
(`rag.loader`, `rag.vector_store`, `rag.knowledge_graph`) and the shared guards and staging
(`tools/kb_build_guards.py`, `tools/kb_index_sync.py`), and reads this model's own three inputs,
all committed in this repository, so a build needs no model checkout and no case:

  * THE WIKI, the milestone's `model_wiki_subdir` under `docs/dvmdostem-knowledge-base/`.
  * THE PARAMETER FILES, the milestone's `param_file`: a folder holding a byte copy of the model's
    `parameters/cmt_*.txt` at the profile's commit. Each file holds one block per community type
    (CMT) and the model reads a block by position. A parameter NODE is the LABEL of a line
    (`cmax`, `cfall(0)`), not a label in one community type: what is known about a parameter is
    true wherever it is used. The node records its file, whether the line holds one value per
    plant functional type, and how many community types carry the label.
  * THE OUTPUT REGISTRY, the milestone's `output_cdl`: the JSON `scripts/extract_dvmdostem_outputs.py`
    writes from the model's `config/output_spec.csv`.
  * THE CURATED SEED, the milestone's `curated_yaml_path` (`models/dvmdostem/curated_seed.yaml`),
    which uses the EcoSIM seed's field names: a mechanism's `parameters` and `affects`, a
    parameter's `controls`, `affects` and `related_to`, an output's `direct_drivers` and
    `indirect_drivers`, a category's `mechanisms` and `key_outputs`. Every one of them becomes
    edges; a parameter's `guard` and `inert` become attributes of its node.

Where it writes, and the guards it runs on itself: the seed-citation checker
(`tools/check_dvmdostem_seed_citations.py`) runs before anything is built. The build writes into
`tmp/kb_staging/<profile>/`; coverage, the golden queries and the nothing-lost check run against
that stage, and `rag/` is replaced only when all pass. The index is updated in proportion to the
change; `--rebuild` re-embeds every chunk.

What makes it FAIL: a seed citation that does not resolve (exit 5); a seed parameter that is not
a label of the parameter files, or a missing wiki, parameter folder, output registry or seed
(exit 2); a staged index that fails coverage or a golden query (exit 4) or loses committed
knowledge (exit 6). It never writes an empty graph.

Usage:
    ~/a2mc_env/bin/python scripts/build_dvmdostem_rag.py [--profile P] [--rebuild --reason "..."]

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

from models.dvmdostem.output_parser import DvmdostemOutputParser     # noqa: E402
from models.dvmdostem.parameter_parser import FILE_CATEGORY, parameter_files, read_blocks  # noqa: E402
from tools.kb_profile import NoMatch, kb_commit, resolve_or_default  # noqa: E402
from tools.kb_build_guards import (PARTS, after_build, before_build, promote,  # noqa: E402
                                   record_history, release_vector_store, stage)
from tools.kb_index_sync import sync_index  # noqa: E402

# Never written here: `main()` takes `--profile`, else the milestone tools/kb_profile.py resolves.
PROFILE: str | None = None
COLLECTION = "dvmdostem_knowledge"
MODEL = "dvmdostem"
SEED_CHECKER = "tools/check_dvmdostem_seed_citations.py"


def _rel(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def load_milestone() -> dict:
    ms = json.loads((REPO / "rag/milestones.json").read_text())["milestones"]
    if PROFILE not in ms:
        sys.exit(f"ERROR: milestone {PROFILE} not registered in rag/milestones.json")
    return ms[PROFILE]


def parameter_inventory(folder: Path) -> dict:
    """{label: {file, category, per_pft, n_values, n_cmt, cmts, comment, position}} over every
    community-type block of every `cmt_*.txt` in the folder. The first block that carries a label
    supplies its comment and position; a label spelled differently in another community type is
    its own entry, as it is its own line to a user of that community type."""
    inv: dict = {}
    for f in parameter_files(folder):
        for cmt, block in sorted(read_blocks(f).items()):
            for p in block["params"]:
                if not p.name:
                    continue
                e = inv.setdefault(p.name, {
                    "file": f.name, "category": FILE_CATEGORY.get(f.stem, ""), "per_pft": p.is_pft_specific,
                    "n_values": len(p.values), "comment": p.comment, "position": p.position, "cmts": []})
                if e["file"] == f.name:
                    e["cmts"].append(cmt)
    for e in inv.values():
        e["n_cmt"] = len(e["cmts"])
    return inv


def unresolved_seed_parameters(seed: dict, inv: dict) -> list:
    return sorted(n for n in (seed.get("parameters") or {}) if n not in inv)


# ---------------------------------------------------------------------------
# Chunks: definitions (every parameter label and output variable) and the seed's prose.
# ---------------------------------------------------------------------------
def build_definition_chunks(inv: dict, outputs: dict, seed: dict) -> list:
    chunks = []
    seed_params = seed.get("parameters") or {}
    seed_outs = seed.get("outputs") or {}
    for name, e in inv.items():
        cur = seed_params.get(name, {})
        shape = ("one value per plant functional type (10 columns)" if e["per_pft"]
                 else "one value for the community type" if e["n_values"] == 1 else f"{e['n_values']} values")
        content = (
            f"DVM-DOS-TEM parameter {name} ({cur.get('category') or e['category']}). "
            f"File: parameters/{e['file']}, data line {e['position'] + 1} of each community-type block. "
            f"Shape: {shape}. Present in {e['n_cmt']} community type(s). "
            + (f"File comment: {e['comment']}. " if e["comment"] else "")
            + ("INERT at this model version: the model reads the line and never uses it, so changing "
               "it changes nothing. " if cur.get("inert") else "")
            + (f"Constraint: {str(cur['guard']).strip()} " if cur.get("guard") else "")
            + (f"Calibration: {cur['calibration_notes'].strip()}" if cur.get("calibration_notes") else ""))
        chunks.append({
            "content": content, "source": f"param:{name}", "type": "parameter-definition",
            "title": name, "format": "definition", "entity_type": "parameter",
            "param_category": cur.get("category") or e["category"], "is_pft_specific": bool(e["per_pft"]),
            "chunk_id": f"dvmdostem/param/{name}",
        })
    for name, ov in outputs.items():
        diag = (seed_outs.get(name, {}).get("diagnostic_value") or "").strip()
        content = (
            f"DVM-DOS-TEM output variable {name} ({ov.category or 'uncategorised'}, {ov.dimension_level}). "
            f"{ov.long_name}. Dimensions: {', '.join(ov.dimensions)}. "
            f"A run writes it to {name}_<yearly|monthly|daily>_<stage>.nc, one file per variable, "
            f"only when the case's output table switches it on. "
            + (f"Diagnostic: {diag}" if diag else ""))
        chunks.append({
            "content": content, "source": f"output:{name}", "type": "output-definition",
            "title": name, "format": "definition", "entity_type": "output",
            "output_category": ov.category, "dimension_level": ov.dimension_level,
            "chunk_id": f"dvmdostem/output/{name}",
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
            "format": "curated", "entity_type": "mechanism", "chunk_id": f"dvmdostem/mechanism/{mname}",
        })
    for cname, c in (seed.get("categories") or {}).items():
        chunks.append({
            "content": (f"Category {cname} ({c.get('full_name', '')}): {c.get('description', '')} "
                        f"Mechanisms: {', '.join(c.get('mechanisms') or [])}. "
                        f"Key outputs: {', '.join(c.get('key_outputs') or [])}."),
            "source": f"curated:category:{cname}", "type": "curated-category", "title": cname,
            "format": "curated", "entity_type": "category", "chunk_id": f"dvmdostem/category/{cname}",
        })
    for pname, par in (seed.get("parameters") or {}).items():
        chunks.append({
            "content": (f"Parameter {pname} (category {par.get('category', '')}): "
                        f"{(par.get('calibration_notes') or '').strip()} "
                        f"Controls: {', '.join(par.get('controls') or [])}. "
                        f"Affects: {', '.join(par.get('affects') or [])}. "
                        + (f"Constraint: {str(par['guard']).strip()} " if par.get("guard") else "")
                        + ("INERT: read and never used. " if par.get("inert") else "")
                        + f"Code: {par.get('code_location', '')}."),
            "source": f"curated:parameter:{pname}", "type": "curated-parameter", "title": pname,
            "format": "curated", "entity_type": "parameter", "chunk_id": f"dvmdostem/parameter/{pname}",
        })
    for oname, o in (seed.get("outputs") or {}).items():
        chunks.append({
            "content": (f"Output {oname}: {o.get('description', '')} {(o.get('diagnostic_value') or '').strip()} "
                        f"Direct drivers: {', '.join(o.get('direct_drivers') or [])}. "
                        f"Indirect drivers: {', '.join(o.get('indirect_drivers') or [])}. "
                        f"Code: {o.get('code_location', '')}."),
            "source": f"curated:output:{oname}", "type": "curated-output", "title": oname,
            "format": "curated", "entity_type": "output", "chunk_id": f"dvmdostem/curated_output/{oname}",
        })
    return chunks


# ---------------------------------------------------------------------------
# Knowledge graph: every parameter label and output variable, and the seed's relations.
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

    # A category node for every file category, curated or not, so an uncurated file's parameters
    # are still grouped under their file.
    for cname in list(seed_cats) + [c for c in FILE_CATEGORY.values() if c not in seed_cats]:
        kg.add_category(cname, description=(seed_cats.get(cname) or {}).get("full_name"))
    for mname, m in seed_mechs.items():
        kg.add_mechanism(mname, description=m.get("description"), code_location=m.get("code_reference"))

    for name, e in inv.items():
        cur = seed_params.get(name, {})
        cat = cur.get("category") or e["category"]
        kg.add_parameter(name, category=cat, description=e["comment"] or None, units=None,
                         code_location=cur.get("code_location"))
        node = kg.graph.nodes[pid(name)]
        node.update({"file": e["file"], "block_line": e["position"] + 1, "per_pft": bool(e["per_pft"]),
                     "n_values": e["n_values"], "n_community_types": e["n_cmt"], "curated": bool(cur),
                     # where a writer finds it: the file, and the data line of each community type's block
                     "addresses": [f"parameters/{e['file']}: data line {e['position'] + 1} of a block"]})
        if cur.get("guard"):
            node["guard"] = str(cur["guard"]).strip()
        if cur.get("inert"):
            node["inert"] = True
            node["inert_note"] = (cur.get("calibration_notes") or "").strip()
        if cat and cid(cat) in kg.graph:
            kg.add_relationship(cid(cat), pid(name), kg.CONTAINS)

    for name, ov in outputs.items():
        kg.add_output(name, description=ov.long_name, units=ov.units, level=ov.dimension_level)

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
    # with a parameter's `affects`, so both sides are walked. A driver the parameter side already
    # stated keeps its edge and gains the direct or indirect label only this block carries.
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
    # A name the seed gives that the model does not have is never made into a node: it is listed.
    if skipped:
        print(f"  WARNING: {len(skipped)} seed relation(s) name something the model does not have "
              f"and were NOT built:")
        for s in skipped[:40]:
            print(f"    {s}")
    kg.skipped_relations = skipped
    return kg


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the DVM-DOS-TEM knowledge base for a registered profile.")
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
    param_dir = _rel(ms.get("param_file") or "")
    registry = _rel(ms.get("output_cdl") or "")
    curated_path = ms.get("curated_yaml_path")
    missing = [f"{what}: {p}" for what, p, ok in (
        ("wiki", wiki_dir, wiki_dir.is_dir()),
        ("parameter files (param_file)", param_dir, param_dir.is_dir() and bool(parameter_files(param_dir))),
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
    print(f"  Building DVM-DOS-TEM knowledge base: {PROFILE}")
    print(f"  wiki:       {wiki_dir}")
    print(f"  parameters: {param_dir}")
    print(f"  outputs:    {registry}")
    print(f"  curated:    {curated_path}")
    print("=" * 68)

    seed = yaml.safe_load(_rel(curated_path).read_text()) or {}
    inv = parameter_inventory(param_dir)
    outputs = DvmdostemOutputParser().parse(registry)
    unresolved = unresolved_seed_parameters(seed, inv)
    if unresolved:
        print(f"ERROR: {len(unresolved)} seed parameter(s) are not a label of any parameter file, so "
              f"nothing was built: {', '.join(unresolved)}", file=sys.stderr)
        return 2
    print(f"  parameter labels: {len(inv)}   output variables: {len(outputs)}   "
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
                  "parameter_labels": len(inv), "output_variables": len(outputs)},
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
