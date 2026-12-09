#!/usr/bin/env python
"""Build the ATS RAG/GraphRAG index (default profile ats-88356cde).

visibility: public

Adapter-kit step 9, the ATS member of the per-model family:

    scripts/build_rag_index.py     FATES/ELM  (ELMFATESVersion-shaped)
    scripts/build_ecosim_rag.py    EcoSIM
    scripts/build_ats_rag.py       ATS        <- this file

**One script per model, by design.** These stay parallel rather than merged. A model's build has
model-specific shape -- ATS's parameter surface is a Teuchos ParameterList XML deck, which is ALSO
its output declaration (no NetCDF history tape, no separate CDL) -- and keeping the scripts
separate holds the blast radius of any change to a single model. A script is only worth making
generic once it genuinely works for EVERY model in A2MC; two models is not a mandate to merge.

**The axis of genericity here is the CASE STUDY, not the model.** Nothing below is specific to
oakharbor: deck, wiki, curated seed and output paths all come from `rag/milestones.json` or CLI
overrides, so a second ATS site (coweeta, a COMPASS column, a new milestone commit) builds with
this same script and no edits. Use `--profile` for a different ATS milestone and `--param-file` /
`--output-file` to point at another case study's deck.

Reuses the generic RAG building blocks (`rag.loader`, `rag.vector_store.FATESVectorStore`,
`rag.knowledge_graph`) fed with ATS content via the `models/ats` adapter + curated seed. Does NOT
touch `scripts/build_rag_index.py`, so the canonical FATES indices are byte-for-byte unaffected.

Inputs (from rag/milestones.json[<profile>] + the models/ats adapter; for ats-88356cde):
  - wiki:    docs/ats-knowledge-base/ats-codebase-wiki-88356cde/                  (47 md)
  - params:  docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml  (the deck)
  - outputs: docs/ats-knowledge-base/ats_output_info_88356cde.cdl                 (the registry)
  - curated: models/ats/curated_seed.yaml                                         (the seed)

Where it writes, and the guards it runs on itself (tools/kb_build_guards.py): the seed-citation
checker (tools/check_ats_seed_citations.py, with the ATS checkout in $A2MC_MODEL_PATH) before the
build; the build writes ONLY into tmp/kb_staging/<profile>/; coverage, the golden queries and the
nothing-lost check run on that staged copy; rag/ is replaced only when all of them pass.

Outputs:
  - rag/chroma_db/<profile>/   (vector store)
  - rag/graphs/<profile>.json  (knowledge graph)
  - rag/metadata/<profile>.json
  - writes expected_counts back into rag/milestones.json (arms the count-regression guard)

Usage:
    $PY scripts/build_ats_rag.py --reason "<why>"     # an update in place, the default (rebuild-rag Step 1b)
    $PY scripts/build_ats_rag.py --rebuild --reason "<why>"   # a full re-embed, only when every chunk changes
    $PY scripts/build_ats_rag.py --rebuild --profile ats-<commit> \
        --param-file use_cases/ATS_Coweeta/case_template/coweeta.xml

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import yaml

from rag.loader import load_markdown_files, chunk_documents
from rag.vector_store import FATESVectorStore
from rag.knowledge_graph import FATESKnowledgeGraph
from models.ats.parameter_parser import ATSParameterParser, strip_units
from models.ats.output_parser import ATSOutputParser
from tools.kb_build_guards import (PARTS, after_build, before_build, promote,  # noqa: E402
                                   record_history, release_vector_store, stage)
from tools.kb_index_sync import sync_index  # noqa: E402
from tools.kb_profile import kb_commit  # noqa: E402

MODEL = "ats"
DEFAULT_PROFILE = "ats-88356cde"
COLLECTION = "ats_knowledge"


def _rel(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def load_milestone(profile: str) -> dict:
    m = json.loads((REPO / "rag/milestones.json").read_text())
    if profile not in m["milestones"]:
        sys.exit(f"ERROR: profile '{profile}' not in rag/milestones.json")
    return m["milestones"][profile]


# ---------------------------------------------------------------------------
# Definition chunks (params + outputs) — the ATS parsers feed the vector store.
#
# NOTE ATS records are plain dicts ({address: {...}}), so fields are read by key. EcoSIM's parsers
# return dataclasses and its script reads them by attribute. That divergence is exactly why these
# scripts stay separate instead of sharing a dual-shape accessor.
# ---------------------------------------------------------------------------
def _retrieval_category(par: dict, seed_par: dict) -> str:
    """The category a parameter carries into the index and the graph.

    Only a calibratable parameter keeps the physical category its name matched. The classifier
    rules out integers, additive-evaluator weights and smoothing widths, but the keyword match
    still files them under, say, evapotranspiration; carried into retrieval, `limiter dof` and an
    evaporation weight of -1 then answer "which parameters control evapotranspiration" ahead of
    the Priestley-Taylor alphas (golden query `priestley_taylor_alphas`, 2026-11-05).
    """
    if seed_par.get("category"):
        return seed_par["category"]
    return (par.get("category") or "") if par.get("calibratable") else ""


def seed_by_address(seed: dict) -> dict[str, tuple[str, dict]]:
    """{deck address: (parameter name, its seed entry)} from each seed parameter's `instances`.

    The seed keys a parameter by its NAME and lists the deck addresses that are instances of it
    (seed v0.3); the deck parser keys records by address, so this is how one finds the other.
    """
    out: dict[str, tuple[str, dict]] = {}
    for pname, p in (seed.get("parameters") or {}).items():
        for inst in (p or {}).get("instances") or []:
            if (inst or {}).get("address"):
                out[inst["address"]] = (pname, p)
    return out


def build_definition_chunks(param_file: Path, output_file: Path, seed: dict) -> list[dict]:
    chunks: list[dict] = []
    pp = ATSParameterParser()
    by_addr = seed_by_address(seed)
    for name, par in pp.parse(param_file).items():
        pname, sp = by_addr.get(name, (None, {}))
        sp = sp or {}
        cal = sp.get("calibration_notes", "")
        dims = ", ".join(par.get("dimensions") or []) or "scalar"
        cat = _retrieval_category(par, sp)
        ctl, aff = sp.get("controls") or [], sp.get("affects") or []
        acts = ((f"Controls the mechanism {', '.join(ctl)}" if ctl else "")
                + (f", which affects {', '.join(aff)}. " if ctl and aff else ". " if ctl else ""))
        if sp.get("role"):                 # the seed says what the parameter is (seed v0.3 roles)
            role = (f"Role: {sp['role']}. "
                    + ("INERT in this deck: no evaluator that reaches the physics reads it. "
                       if sp.get("inert") else acts))
        elif not par.get("calibratable"):
            role = ("Not a calibration parameter: the classifier rules it out as structure, "
                    "numerics or a constant (an integer index, an additive-evaluator weight, a "
                    "smoothing width or a solver setting). ")
        elif sp.get("inert"):
            role = "INERT in this deck: no evaluator that reaches the physics reads it. "
        else:
            role = "Calibratable. " + acts
        # Which parameter this address is an instance of, said only when it adds something: the
        # parameter has one instance per region, or its name is not the address's leaf less its
        # unit (an evaluator's constant `value`). For a one-instance parameter named by its leaf
        # the sentence repeats the address, and that alone moved an inert parameter's chunk ahead
        # of the wiki passage golden query `keys_no_evaluator_reads` needs (distance 0.556 vs 0.557).
        n_inst = len(sp.get("instances") or [])
        instance_of = ""
        if pname and (n_inst > 1 or pname != strip_units(par.get("leaf") or "")):
            instance_of = (f"An instance of the parameter {pname}"
                           + (f", one of {n_inst}, one per region. " if n_inst > 1 else ". "))
        content = (
            f"ATS parameter {name} ({cat or 'uncategorized'}). "
            + instance_of
            + f"{par.get('long_name') or 'no long_name'}. "
            f"Units: {par.get('units') or 'unspecified'}. Dimensions: {dims}. "
            f"Region: {par.get('region') or 'none'}. "
            + role
            + (f"Calibration: {cal.strip()}" if cal else "")
        )
        chunks.append({
            "content": content,
            "source": f"param:{name}",
            "type": "parameter-definition",
            "title": name,
            "format": "definition",
            "entity_type": "parameter",
            "param_category": cat or "uncategorized",
            "is_pft_specific": False,      # ATS has no PFT axis; multiplicity is by REGION
            "chunk_id": f"ats/param/{name}",
        })

    op = ATSOutputParser()
    seed_outs = seed.get("outputs", {})
    for name, ov in op.parse(output_file).items():
        diag = (seed_outs.get(name, {}) or {}).get("diagnostic_value", "")
        dims = ", ".join(ov.get("dimensions") or []) or "scalar"
        units = ov.get("units")
        content = (
            f"ATS output variable {name} ({ov.get('category') or 'uncategorized'}). "
            f"{ov.get('long_name') or 'no long_name'}. "
            # ATS decks declare `time units` only, never per-variable units, so the clause is
            # omitted rather than written as an empty "Units: ." (dev log 20260801c).
            + (f"Units: {units}. " if units else "")
            + f"Dimensions: {dims}. Region: {ov.get('region') or 'none'}. "
            f"Functional: {ov.get('functional') or 'none'}. "
            + (f"Diagnostic: {diag.strip()}" if diag else "")
        )
        chunks.append({
            "content": content,
            "source": f"output:{name}",
            "type": "output-definition",
            "title": name,
            "format": "definition",
            "entity_type": "output",
            "output_category": ov.get("category") or "uncategorized",
            "dimension_level": ov.get("functional") or "unknown",
            "chunk_id": f"ats/output/{name}",
        })
    return chunks


# ---------------------------------------------------------------------------
# Curated-seed chunks — mechanisms + categories as retrievable calibration guidance.
# ---------------------------------------------------------------------------
def build_curated_chunks(seed: dict) -> list[dict]:
    chunks: list[dict] = []
    seed_params = seed.get("parameters") or {}

    def with_regions(pname: str) -> str:
        """A parameter name, with its regions when the deck holds one instance per region."""
        regs = [i.get("region") for i in (seed_params.get(pname) or {}).get("instances") or []
                if i.get("region")]
        return f"{pname} (one per region: {', '.join(regs)})" if len(regs) > 1 else pname

    for mname, m in seed.get("mechanisms", {}).items():
        content = (
            f"Mechanism {mname}: {m.get('description','')} "
            f"Code: {m.get('code_reference','')}. "
            f"Parameters: {', '.join(with_regions(p) for p in m.get('parameters',[]) or [])}. "
            f"Affects: {', '.join(m.get('affects',[]) or [])}. "
            f"{(m.get('notes') or '').strip()}"
        )
        chunks.append({
            "content": content, "source": f"curated:mechanism:{mname}",
            "type": "curated-mechanism", "title": mname, "format": "curated",
            "entity_type": "mechanism", "chunk_id": f"ats/mechanism/{mname}",
        })
    mechs = seed.get("mechanisms", {})
    for cname, c in seed.get("categories", {}).items():
        # The parameters that control this category, by NAME, so a question "which parameters
        # control <category>" finds them here as well as in the mechanism chunks. The seed's
        # mechanisms name parameters, not addresses, since seed v0.3; before it this list was
        # derived from addresses and named a region-keyed constant by its function type,
        # `function-constant`, instead of `base_porosity` or `permeability`.
        leaves = []
        for m in c.get("mechanisms", []) or []:
            for pname in (mechs.get(m, {}) or {}).get("parameters", []) or []:
                if pname not in leaves:
                    leaves.append(pname)
        # Two chunks per category. The parameter list stands ALONE: inside one 800-character chunk
        # with the description, mechanisms and outputs it ranked 13th to 17th for "which parameters
        # control evapotranspiration", behind short output chunks carrying the same category word;
        # alone it sits at cosine distance 0.19 from that question, against 0.31 for the best
        # output chunk (golden query `priestley_taylor_alphas`, 2026-11-05).
        full = c.get("full_name") or cname
        if leaves:
            chunks.append({
                "content": f"The parameters that control {full} in ATS: {', '.join(leaves)}.",
                "source": f"curated:category:{cname}:parameters",
                "type": "curated-category", "title": f"{cname} parameters", "format": "curated",
                "entity_type": "category", "chunk_id": f"ats/category/{cname}/parameters",
            })
        content = (
            f"Category {cname} ({c.get('full_name','')}): {c.get('description','')} "
            f"Mechanisms: {', '.join(c.get('mechanisms',[]) or [])}. "
            f"Key outputs: {', '.join(c.get('key_outputs',[]) or [])}."
        )
        chunks.append({
            "content": content, "source": f"curated:category:{cname}",
            "type": "curated-category", "title": cname, "format": "curated",
            "entity_type": "category", "chunk_id": f"ats/category/{cname}",
        })
    return chunks


# ---------------------------------------------------------------------------
# Knowledge graph — one node per deck parameter, the output surface, curated relations.
# ---------------------------------------------------------------------------
def build_graph(param_file: Path, output_file: Path, seed: dict) -> FATESKnowledgeGraph:
    kg = FATESKnowledgeGraph()

    for cname, c in seed.get("categories", {}).items():
        kg.add_category(cname, description=c.get("full_name"))
    for mname, m in seed.get("mechanisms", {}).items():
        kg.add_mechanism(mname, description=m.get("description"),
                         code_location=m.get("code_reference"))

    # ONE NODE PER PARAMETER, keyed by its name, with the deck addresses that are instances of it
    # attached as `addresses` (seed v0.3, the PFLOTRAN builder's rule): the same physical parameter
    # recurs once per region, and what the seed knows about it is true of every instance. EVERY
    # parameter the deck sets is a node, not only the calibratable ones: the graph is the mechanism
    # picture an agent reads before the source (PI, 2026-11-06), so constants, structural weights,
    # initial and boundary conditions and solver settings are in it, each with the `role` the seed
    # gives it and tied to the mechanism it acts in. v2.648 kept calibratable parameters only and
    # was reversed for that reason.
    seed_params = seed.get("parameters", {})
    by_addr = seed_by_address(seed)
    recs = ATSParameterParser().parse(param_file)
    groups: dict[str, list[str]] = {}
    for pname, p in seed_params.items():
        for inst in (p or {}).get("instances") or []:
            if inst.get("address") in recs:          # an unresolved instance is a seed defect
                groups.setdefault(pname, []).append(inst["address"])
    for addr, par in recs.items():                   # an address the seed leaves out
        if addr not in by_addr:
            groups.setdefault(par["parameter"], []).append(addr)
    for pname, addrs in groups.items():
        sp = seed_params.get(pname) or {}
        first = recs[addrs[0]]
        units = sorted({recs[a].get("units") or "" for a in addrs} - {""})
        # A constant `value` names nothing; the parameter's name is its description then.
        desc = first.get("long_name") if first.get("leaf") != "value" else pname
        nid = kg.add_parameter(pname, category=_retrieval_category(first, sp), description=desc,
                               units=", ".join(units))
        node = kg.graph.nodes[nid]
        node["addresses"] = addrs
        node["n_addresses"] = len(addrs)
        node["regions"] = [recs[a].get("region") or "" for a in addrs]
        node["defaults"] = [recs[a].get("default") for a in addrs]
        node["role"] = sp.get("role") or ("calibratable" if first.get("calibratable") else "not curated")
        if sp.get("inert"):
            node["inert"] = True
    for name, ov in ATSOutputParser().parse(output_file).items():
        kg.add_output(name, description=ov.get("long_name"), units=ov.get("units"),
                      level=ov.get("functional"))

    P, M, O, C = kg.PARAMETER, kg.MECHANISM, kg.OUTPUT, kg.CATEGORY

    def pid(n): return f"{P.lower()}:{n}"
    def mid(n): return f"{M.lower()}:{n}"
    def oid(n): return f"{O.lower()}:{n}"
    def cid(n): return f"{C.lower()}:{n}"

    def ensure_output(n):
        if oid(n) not in kg.graph:
            kg.add_output(n)

    for cname, c in seed.get("categories", {}).items():
        for mname in c.get("mechanisms", []) or []:
            if mid(mname) in kg.graph:
                kg.add_relationship(cid(cname), mid(mname), kg.CONTAINS)
        # `key_outputs`: the outputs this area of the model moves. Read for chunk text and for no
        # edge until 2026-11-05, when tools/check_graph_coverage.py reported its 31 entries
        # resolvable with zero edges; the EcoSIM and PFLOTRAN builders wire the same field.
        for oname in c.get("key_outputs", []) or []:
            ensure_output(oname)
            kg.add_relationship(cid(cname), oid(oname), kg.AFFECTS)
    for mname, m in seed.get("mechanisms", {}).items():
        for pname in m.get("parameters", []) or []:
            if pid(pname) in kg.graph:
                kg.add_relationship(pid(pname), mid(mname), kg.CONTROLS)
        for oname in m.get("affects", []) or []:
            ensure_output(oname)
            kg.add_relationship(mid(mname), oid(oname), kg.AFFECTS)

    for pname, p in seed_params.items():
        if pid(pname) not in kg.graph:
            continue
        for mname in (p.get("controls") or []):
            if mid(mname) in kg.graph:
                kg.add_relationship(pid(pname), mid(mname), kg.CONTROLS)
        for oname in (p.get("affects") or []):
            ensure_output(oname)
            kg.add_relationship(pid(pname), oid(oname), kg.AFFECTS)
        for rel in (p.get("related_to") or []):
            if pid(rel) in kg.graph:
                kg.add_relationship(pid(pname), pid(rel), kg.DEPENDS_ON)

    # The outputs block names each output's drivers from the output's side. Every ATS driver is also
    # named by its parameter's `affects`, so the edge already exists; what only this block states is
    # whether the driver is direct or indirect, carried onto the edge as `driver_kind`.
    for oname, o in (seed.get("outputs") or {}).items():
        ensure_output(oname)
        for kind, field in (("direct", "direct_drivers"), ("indirect", "indirect_drivers")):
            for pname in (o.get(field) or []):
                if pid(pname) not in kg.graph:
                    continue
                if kg.graph.has_edge(pid(pname), oid(oname)):
                    kg.graph.edges[pid(pname), oid(oname)].setdefault("driver_kind", kind)
                    continue
                kg.add_relationship(pid(pname), oid(oname), kg.AFFECTS, driver_kind=kind)
    return kg


def main():
    ap = argparse.ArgumentParser(description="Build the ATS RAG index (step 9).")
    ap.add_argument("--profile", default=DEFAULT_PROFILE,
                    help=f"ATS milestone profile (default {DEFAULT_PROFILE})")
    ap.add_argument("--param-file", help="Override the deck (a different ATS CASE STUDY)")
    ap.add_argument("--output-file", help="Override the output-declaring deck (default: the deck)")
    ap.add_argument("--rebuild", action="store_true", help="Rebuild vector store from scratch")
    ap.add_argument("--graph-only", action="store_true", help="Only rebuild the graph")
    ap.add_argument("--no-write-counts", action="store_true",
                    help="Do not write expected_counts back to milestones.json")
    ap.add_argument("--allow-shrink", action="store_true",
                    help="Bypass the count-regression guard (a deliberate smaller build)")
    ap.add_argument("--reason", help="one line on why this build is run, recorded in the as-built "
                    "record's build history")
    args = ap.parse_args()

    PROFILE = args.profile
    ms = load_milestone(PROFILE)
    kb_dir = _rel(ms["knowledge_base_dir"])
    wiki_dir = kb_dir / ms["model_wiki_subdir"]
    # ATS: the deck is BOTH the parameter file and the output declaration, and both are
    # repo-relative paths (not kb_dir-relative like EcoSIM's CDL). CLI overrides let a second
    # case study build without touching the milestone.
    param_file = _rel(args.param_file or ms["param_file"])
    output_file = _rel(args.output_file or args.param_file or ms["output_cdl"])
    curated = _rel(ms["curated_yaml_path"])
    seed = yaml.safe_load(curated.read_text())

    before_build("tools/check_ats_seed_citations.py", PROFILE)   # a broken citation stops it here

    # Everything below writes into the stage; rag/ is replaced only after every guard passes.
    stage_dir = stage(PROFILE)
    persist_dir = stage_dir / "chroma_db" / PROFILE
    graph_out = stage_dir / "graphs" / f"{PROFILE}.json"
    meta_out = stage_dir / "metadata" / f"{PROFILE}.json"

    os.environ["A2MC_RAG_DIR"] = str(stage_dir)
    os.environ["A2MC_RAG_ACTIVE"] = PROFILE

    print("=" * 64)
    print(f"  Building ATS RAG profile: {PROFILE}")
    print(f"  wiki:    {wiki_dir}")
    print(f"  deck:    {param_file}")
    print(f"  outputs: {output_file}")
    print(f"  curated: {curated}")
    print("=" * 64)

    chunk_count = 0
    index_update = {"mode": "graph only"}
    if not args.graph_only:
        wiki_docs = load_markdown_files(str(wiki_dir))
        for d in wiki_docs:
            d["kb_source"] = MODEL
        wiki_chunks = chunk_documents(wiki_docs)
        def_chunks = build_definition_chunks(param_file, output_file, seed)
        cur_chunks = build_curated_chunks(seed)
        all_chunks = wiki_chunks + def_chunks + cur_chunks
        print(f"\nchunks: wiki={len(wiki_chunks)} definitions={len(def_chunks)} "
              f"curated={len(cur_chunks)} total={len(all_chunks)}")

        if args.rebuild and persist_dir.exists():
            import shutil
            shutil.rmtree(persist_dir)
        vs = FATESVectorStore(persist_dir=str(persist_dir), collection_name=COLLECTION)
        # In proportion, as the EcoSIM and PFLOTRAN builders do (tools/kb_index_sync.py): changed
        # chunks re-embedded, vanished ones deleted. `add_documents` alone skips every chunk whose
        # ID the index already holds, so an edited seed entry or wiki page never reached the text.
        index_update = {"mode": "full re-embed" if args.rebuild else "proportional",
                        **sync_index(vs.collection, all_chunks)}
        if args.rebuild:
            index_update["reason"] = (args.reason or "").strip() or None
        chunk_count = vs.collection.count()
        print(f"vector store documents: {chunk_count}")
        del vs
        release_vector_store()        # close the staged database before it is checked and copied

    print("\nBuilding knowledge graph...")
    kg = build_graph(param_file, output_file, seed)
    kg.save(str(graph_out))
    stats = kg.get_stats()
    print(f"graph: {stats.get('total_nodes')} nodes, {stats.get('total_edges')} edges -> {graph_out}")

    if args.graph_only and meta_out.exists():
        chunk_count = json.loads(meta_out.read_text()).get("stats", {}).get("chunk_count", 0)

    from datetime import datetime, timezone
    meta = {
        "metadata_schema_version": 1,
        "profile_name": PROFILE,
        "adapter": MODEL,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "model_commit_built": ms["model_commit_built"],
        "wiki_subdir": ms["model_wiki_subdir"],
        "param_file": str(param_file.relative_to(REPO)),
        "output_cdl": str(output_file.relative_to(REPO)),
        "curated_yaml": ms["curated_yaml_path"],
        "curated_yaml_status": ms.get("curated_yaml_status", "v0.1-ai-draft-pending-PI-review"),
        "kb_commit": kb_commit(ms),
        "index_update": index_update,
        "stats": {
            "chunk_count": chunk_count,
            "graph_nodes": stats.get("total_nodes", 0),
            "graph_edges": stats.get("total_edges", 0),
        },
    }
    meta_out.write_text(json.dumps(meta, indent=2))
    print(f"metadata -> {meta_out}")

    # Count-regression guard: a >2% DROP in docs/nodes/edges vs the registered expected_counts
    # fails the build (the silent-index-shrink class). Growth is allowed.
    new_counts = {
        "documents": chunk_count,
        "nodes": stats.get("total_nodes", 0),
        "edges": stats.get("total_edges", 0),
    }
    prev = (ms.get("expected_counts") or {})
    if not args.graph_only and any(v is not None for v in prev.values()):
        regressions = [
            f"    {k}: built {new_counts[k]} < expected {prev[k]} "
            f"({100.0*(prev[k]-new_counts[k])/prev[k]:.1f}% drop)"
            for k in ("documents", "nodes", "edges")
            if prev.get(k) and new_counts[k] < prev[k] * 0.98
        ]
        if regressions and not args.allow_shrink:
            print("ERROR: ATS RAG index shrank vs expected_counts (rag/milestones.json).\n"
                  "This is the silent-degradation class. Mismatches:\n"
                  + "\n".join(regressions)
                  + "\n  Fix the inputs, or pass --allow-shrink if the smaller build is intended.",
                  file=sys.stderr)
            sys.exit(3)

    # The staged index and graph are written; check them before they replace the committed ones and
    # before the expected counts move with them.
    after_build(PROFILE, ("tools/check_rag_coverage.py", "tools/check_model_rag_queries.py",
                          "tools/check_kb_preserved.py"), stage_dir)
    record_history(PROFILE, stage_dir, args.reason)
    promote(PROFILE, stage_dir, PARTS if not args.graph_only else ("graphs", "metadata"))

    if not args.no_write_counts and not args.graph_only:
        mpath = REPO / "rag/milestones.json"
        mjson = json.loads(mpath.read_text())
        mjson["milestones"][PROFILE]["expected_counts"] = new_counts
        mpath.write_text(json.dumps(mjson, indent=2) + "\n")
        print(f"expected_counts written to milestones.json: "
              f"docs={chunk_count} nodes={stats.get('total_nodes')} edges={stats.get('total_edges')}")

    print("\nBUILD COMPLETE")


if __name__ == "__main__":
    main()
