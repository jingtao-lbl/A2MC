#!/usr/bin/env python
"""Build the PFLOTRAN RAG index for the profile covering the commit in use (tools/kb_profile.py), or --profile.

Mirrors `scripts/build_ecosim_rag.py` -- the established per-model build path for
a non-FATES adapter. It reuses the generic building blocks (`rag.loader`,
`rag.vector_store.FATESVectorStore`) and does NOT touch the FATES
`scripts/build_rag_index.py`, which is `ELMFATESVersion`-shaped and hard-requires
an E3SM checkout (`components/elm/`), so the canonical FATES indices are
unaffected.

WHAT THIS BUILDS, AND WHAT IT REFUSES TO
----------------------------------------
PFLOTRAN differs from EcoSIM in the two inputs the GRAPH layer is built from:

  * **No parameter NetCDF.** PFLOTRAN's parameter surface is a free-form text
    card deck, per-case, so there is no model-default file to parse for a
    parameter inventory (addressing scheme: dev logs 20260730d / 20260731e).
    The knowledge base commits one example deck, registered as the milestone's
    `param_file`, and the graph reads it only for each parameter node's deck
    `addresses`; it is read before any case's `$A2MC_PFLOTRAN_DECK`, so every
    clone builds the same graph.
  * **No output CDL.** Outputs are a fixed-width mass-balance text file plus
    Tecplot snapshots, not NetCDF (wiki `output_io/`).
  * **No curated seed yet.** `models/pflotran/curated_seed.yaml` does not exist;
    authoring it is `onboard-model` step 7 and is PI-in-the-loop.

The vector layer needs none of those -- it is built from the wiki, which is
validated Green. The graph layer needs all three. So this script builds the
vector layer and **refuses to write a graph** until a curated seed exists.

That refusal is deliberate. Writing an empty graph would produce a
profile that LOOKS built: `rag/graphs/pflotran-157a26f7.json` would exist, the
metadata would record a successful build, and the failure would only surface
much later as a GraphRAG traversal that silently returns nothing. The
`build-rag-from-scratch` skill's Step V calls this exact shape a "silent
half-build". Better to have no graph file than a misleading one.

Where it writes, and the guards it runs on itself (tools/kb_build_guards.py): the seed-citation
checker runs before anything is built (a broken citation stops the build, exit 5). The build then
writes into `tmp/kb_staging/<profile>/`, a copy of the committed index, graph and metadata. The
coverage, golden-query and nothing-lost checkers run against that stage (a failure stops the build,
exit 4, or 6 when it would lose committed knowledge), and only when all three pass are the files in
`rag/` replaced and the expected counts rewritten. A failed build leaves the committed knowledge base
byte-identical. The golden-query checker's
count regression compares this build's documents, nodes and edges with the previous build's, so
the build records all three.

The index is updated in proportion to the change (tools/kb_index_sync.py): every chunk is computed
from the inputs, and only the new or changed ones are embedded and the vanished ones deleted. A full
re-embed (`--rebuild`) is for a change that touches every chunk (a new embedding model, new chunking
rules, a corrupted index); on a profile with patches it needs `--reason`, which is recorded in the
as-built metadata.

Usage:
    ~/a2mc_env/bin/python scripts/build_pflotran_rag.py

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

# Never written here: `main()` takes `--profile`, else the milestone tools/kb_profile.py resolves for
# the commit in use (the PFLOTRAN checkout at $A2MC_MODEL_PATH, which a PFLOTRAN case config sets).
PROFILE: str | None = None
COLLECTION = "pflotran_knowledge"


def _rel(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else REPO / p


def load_milestone() -> dict:
    ms = json.loads((REPO / "rag/milestones.json").read_text())["milestones"]
    if PROFILE not in ms:
        sys.exit(f"ERROR: milestone {PROFILE} not registered in rag/milestones.json")
    return ms[PROFILE]



# ---------------------------------------------------------------------------
# Curated chunks — the seed's prose, retrievable by the vector layer.
# ---------------------------------------------------------------------------
def build_curated_chunks(seed: dict) -> list:
    """One chunk per curated entity, so a semantic query can hit the CURATED
    statement (with its citations) and not only the wiki page behind it."""
    chunks = []
    for mname, m in (seed.get("mechanisms") or {}).items():
        chunks.append({
            "content": f"Mechanism {mname}: {m.get('description','')} "
                       f"Source: {m.get('source','')}.",
            "source": f"curated:mechanism:{mname}", "type": "curated-mechanism",
            "title": mname, "format": "curated", "entity_type": "mechanism",
            "chunk_id": f"pflotran/mechanism/{mname}",
        })
    for cname, c in (seed.get("categories") or {}).items():
        chunks.append({
            "content": f"Category {cname} ({c.get('full_name','')}): "
                       f"{c.get('description','')} "
                       f"Mechanisms: {', '.join(c.get('mechanisms') or [])}. "
                       f"Key outputs: {', '.join(c.get('key_outputs') or [])}. "
                       f"Calibratable: {c.get('calibratable')}.",
            "source": f"curated:category:{cname}", "type": "curated-category",
            "title": cname, "format": "curated", "entity_type": "category",
            "chunk_id": f"pflotran/category/{cname}",
        })
    for pname, par in (seed.get("parameters") or {}).items():
        chunks.append({
            "content": f"Parameter {pname} (category {par.get('category','')}): "
                       f"{(par.get('calibration_notes') or '').strip()}",
            "source": f"curated:parameter:{pname}", "type": "curated-parameter",
            "title": pname, "format": "curated", "entity_type": "parameter",
            "chunk_id": f"pflotran/parameter/{pname}",
        })
    for oname, o in (seed.get("outputs") or {}).items():
        chunks.append({
            "content": f"Output {oname} (category {o.get('category','')}): "
                       f"{o.get('description','')} {(o.get('notes') or '').strip()} "
                       f"Affected by: {', '.join(o.get('affected_by') or [])}.",
            "source": f"curated:output:{oname}", "type": "curated-output",
            "title": oname, "format": "curated", "entity_type": "output",
            "chunk_id": f"pflotran/output/{oname}",
        })
    return chunks


# ---------------------------------------------------------------------------
# Knowledge graph.
# ---------------------------------------------------------------------------
def _output_inventory(mas: Path, registry: Path = None):
    """``{full_header: PFLOTRANOutputVariable}`` from the live tape, else the
    committed registry, else empty.

    Order matters and is deliberate: the tape a run actually produced is that run's
    truth, while the registry is a pinned SNAPSHOT of one deck's surface
    (`scripts/extract_pflotran_outputs.py` — read its scope warning: the registry is
    DECK-scoped, not model-scoped). Falling back keeps a machine without the 99 MB
    case bundle from silently building a graph with zero output nodes.
    """
    from models.pflotran.output_parser import PFLOTRANOutputParser as _P
    if mas and Path(mas).is_file():
        return _P().parse(mas)
    # `scripts/` is not a package, so load the sibling by path rather than by import.
    import importlib.util
    _spec = importlib.util.spec_from_file_location(
        "_extract_pflotran_outputs", Path(__file__).resolve().parent / "extract_pflotran_outputs.py")
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    reg = Path(registry) if registry is not None else _mod.default_registry_path()
    load_registry = _mod.load_registry
    if reg.is_file():
        print(f"  outputs: tape absent — using the committed registry {reg.name} "
              f"(DECK-SCOPED snapshot)")
        return load_registry(reg)
    print("  outputs: NEITHER the reference tape NOR the committed registry is present "
          "— the graph will carry only curated outputs")
    return {}


def resolve_deck(ms: dict):
    """The input deck the graph reads its parameter addresses from.

    The deck the knowledge base commits (the milestone's `param_file`) comes first, so the graph
    does not depend on which case config is sourced; a case's own `$A2MC_PFLOTRAN_DECK` is used only
    by a profile that commits none. None when neither exists.
    """
    if ms.get("param_file"):
        deck = _rel(ms["param_file"])
        if deck.is_file():
            return deck
        print(f"  WARNING: the milestone's deck {ms['param_file']} is missing from this clone")
    env_deck = Path(os.environ.get("A2MC_PFLOTRAN_DECK", ""))
    return env_deck if env_deck.is_file() else None


def build_graph(seed: dict, deck: Path, mas: Path) -> "FATESKnowledgeGraph":
    """PFLOTRAN's graph, and it differs from EcoSIM's in ONE structural way.

    EcoSIM keys parameters by a bare Fortran name, so parser keys and seed keys
    are the same string. PFLOTRAN's parser keys by DECK BLOCK PATH
    (`CHEMISTRY/MINERAL_KINETICS/Glass_FB/RATE_CONSTANT`) while the seed keys by
    the CARD/LEAF (`RATE_CONSTANT`) -- deliberately, because the knowledge is
    true of every instance of the card and an address-keyed seed would describe
    one deck rather than the model.

    So the graph node is the LEAF, and the deck addresses that share it are
    recorded on that node as `addresses`. That keeps the graph model-scoped
    (which is what a calibration agent reasons about) without losing the
    per-address information a WRITER needs. It is also why a parameter can be
    reached from the seed at all: an address-keyed node set would match nothing.
    """
    from rag.knowledge_graph import FATESKnowledgeGraph
    from models.pflotran.parameter_parser import PFLOTRANParameterParser
    from models.pflotran.output_parser import PFLOTRANOutputParser

    kg = FATESKnowledgeGraph()

    for cname, c in (seed.get("categories") or {}).items():
        kg.add_category(cname, description=c.get("full_name") or c.get("description"))
    for mname, m in (seed.get("mechanisms") or {}).items():
        kg.add_mechanism(mname, description=m.get("description"),
                         code_location=m.get("source"))

    # --- parameter nodes: leaf-keyed, with their deck addresses attached ---
    addresses = {}
    if deck and deck.is_file():
        for path, knob in PFLOTRANParameterParser().parse(deck).items():
            leaf = path.split("/")[-1].split("[")[0]
            if "#" in leaf:                       # positional col, e.g. 'Glass_FB#vol_frac'
                leaf = leaf.split("#")[-1]
            addresses.setdefault(leaf, []).append(path)

    seed_params = seed.get("parameters") or {}
    for pname, par in seed_params.items():
        kg.add_parameter(pname, category=par.get("category"),
                         description=(par.get("calibration_notes") or "").strip()[:400])
        node = f"parameter:{pname}"
        if node in kg.graph and pname in addresses:
            kg.graph.nodes[node]["addresses"] = addresses[pname]
            kg.graph.nodes[node]["n_addresses"] = len(addresses[pname])

    # --- output nodes: every real column, so the graph knows the full surface ---
    # Two sources, same result. The live tape is preferred (it is the run's own
    # truth); the COMMITTED REGISTRY is the fallback, because the tape lives in a
    # 99 MB team bundle outside this repo and its absence used to drop all 332
    # column nodes while the build still reported success.
    for name, ov in _output_inventory(mas).items():
        kg.add_output(name, description=ov.variable, units=ov.units,
                      level=ov.dimension_level)

    P, M, O, C = kg.PARAMETER, kg.MECHANISM, kg.OUTPUT, kg.CATEGORY
    pid = lambda n: f"{P.lower()}:{n}"          # noqa: E731
    mid = lambda n: f"{M.lower()}:{n}"          # noqa: E731
    oid = lambda n: f"{O.lower()}:{n}"          # noqa: E731
    cid = lambda n: f"{C.lower()}:{n}"          # noqa: E731

    def ensure_output(n):
        if oid(n) not in kg.graph:
            kg.add_output(n)

    for cname, c in (seed.get("categories") or {}).items():
        for mname in (c.get("mechanisms") or []):
            if mid(mname) in kg.graph:
                kg.add_relationship(cid(cname), mid(mname), kg.CONTAINS)
        for oname in (c.get("key_outputs") or []):
            ensure_output(oname)
            kg.add_relationship(cid(cname), oid(oname), kg.AFFECTS)

    for pname, par in seed_params.items():
        if pid(pname) not in kg.graph:
            continue
        cat = par.get("category")
        if cat and cid(cat) in kg.graph:
            kg.add_relationship(cid(cat), pid(pname), kg.CONTAINS)
        for mname in (par.get("controls") or []):
            if mid(mname) in kg.graph:
                kg.add_relationship(pid(pname), mid(mname), kg.CONTROLS)
        for oname in (par.get("affects") or []):
            ensure_output(oname)
            kg.add_relationship(pid(pname), oid(oname), kg.AFFECTS)
        for rel in (par.get("related_to") or []):
            if pid(rel) in kg.graph:
                kg.add_relationship(pid(pname), pid(rel), kg.DEPENDS_ON)

    # outputs -> affected_by -> parameters (the seed carries this direction too;
    # it is NOT symmetric with `affects`, so both are walked deliberately)
    for oname, o in (seed.get("outputs") or {}).items():
        ensure_output(oname)
        for pname in (o.get("affected_by") or []):
            if pid(pname) in kg.graph:
                kg.add_relationship(pid(pname), oid(oname), kg.AFFECTS)

    add_twin_column_edges(kg)
    return kg


#: A cumulative unit and the unit of its rate twin. PFLOTRAN writes every quantity that crosses
#: a coupler twice under one name, once accumulated and once per output time unit:
#: [src: output_observation.F90:2617-2622] for water mass, [src: output_observation.F90:2704-2729]
#: for each primary species. The mass-balance tape's time unit is hours here, hence `/h`.
_TWIN_UNITS = {"kg": "kg/h", "mol": "mol/h"}


def column_twins(output_names) -> dict:
    """{column: its twin} for every cumulative and rate pair among the output column names.

    `east Ca++ [mol]` and `east Ca++ [mol/h]` are one flux read two ways, so each is the other's
    twin. A column whose twin is not among the names has no entry.
    """
    import re
    names = set(output_names)
    twins = {}
    for name in names:
        m = re.match(r"^(.*) \[([^\]]+)\]$", name)
        if not m or m.group(2) not in _TWIN_UNITS:
            continue
        rate = f"{m.group(1)} [{_TWIN_UNITS[m.group(2)]}]"
        if rate in names:
            twins[name], twins[rate] = rate, name
    return twins


def add_twin_column_edges(kg) -> int:
    """Give a parameter that affects one column of a cumulative and rate pair an edge to the other.

    The seed states a parameter's effect on one of the two columns, by whichever the curator
    named; a case scores whichever its observations match. Without this, a traversal from a
    scored rate column finds no parameter although the seed relates the parameter to the same
    flux. An edge added here carries `derived_from`, naming the column the seed stated, and an
    edge the seed already states is never replaced. Returns the number of edges added.
    """
    out_prefix = f"{kg.OUTPUT.lower()}:"
    par_prefix = f"{kg.PARAMETER.lower()}:"
    twins = column_twins(n[len(out_prefix):] for n in kg.graph if n.startswith(out_prefix))
    stated = [(s, t) for s, t, d in kg.graph.edges(data=True)
              if d.get("relation_type") == kg.AFFECTS and s.startswith(par_prefix)
              and t.startswith(out_prefix) and t[len(out_prefix):] in twins]
    added = 0
    for s, t in stated:
        twin = out_prefix + twins[t[len(out_prefix):]]
        if kg.graph.has_edge(s, twin):
            continue
        kg.add_relationship(s, twin, kg.AFFECTS, derived_from=t[len(out_prefix):])
        added += 1
    return added


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the PFLOTRAN RAG index for a registered profile.")
    ap.add_argument("--profile", help="the milestone to build (default: the one tools/kb_profile.py "
                                      "resolves for the commit in use)")
    ap.add_argument("--rebuild", action="store_true",
                    help="delete the index and re-embed every chunk (the default updates only what "
                         "changed); a profile with patches also needs --reason")
    ap.add_argument("--reason", help="one line on why this build is run, recorded in the as-built "
                                     "metadata's build history; required with --rebuild on a profile "
                                     "with patches, where it must say why every chunk must change")
    ap.add_argument("--no-write-counts", action="store_true",
                    help="Do not write expected_counts back to milestones.json")
    args = ap.parse_args()

    global PROFILE
    try:
        res = resolve_or_default("pflotran") if not args.profile else None
    except NoMatch as e:
        sys.exit(f"ERROR: {e}\nPass --profile to build a registered profile explicitly.")
    PROFILE = args.profile or res.profile
    if res is not None:
        print(f"  profile {PROFILE} resolved ({res.via}{': ' + res.note if res.note else ''})")

    ms = load_milestone()
    # A full re-embed of an evolved knowledge base is the exception, never the routine (PI): the
    # default updates the index in proportion to the change.
    if args.rebuild and (ms.get("patches") or []) and len((args.reason or "").strip()) < 10:
        sys.exit(f"ERROR: {PROFILE} carries {len(ms['patches'])} patch(es), so --rebuild (a full "
                         f"re-embed) needs --reason \"<why every chunk must change>\" (10 characters "
                         f"or more), which is recorded in the as-built metadata. Without --rebuild the "
                         f"build updates only the chunks that changed.")
    kb_dir = _rel(ms["knowledge_base_dir"])
    wiki_dir = kb_dir / ms["model_wiki_subdir"]
    if not wiki_dir.is_dir():
        sys.exit(f"ERROR: wiki dir not found: {wiki_dir}")

    curated_path = ms.get("curated_yaml_path")
    os.environ["A2MC_RAG_ACTIVE"] = PROFILE

    print("=" * 68)
    print(f"  Building PFLOTRAN RAG profile: {PROFILE}")
    print(f"  wiki:    {wiki_dir}")
    print(f"  curated: {curated_path or '(none — GRAPH LAYER WILL BE SKIPPED)'}")
    print("=" * 68)
    if curated_path:
        before_build("tools/check_pflotran_seed_citations.py", PROFILE)   # a broken citation stops it here

    # Everything below writes into the stage; rag/ is replaced only after every guard passes.
    stage_dir = stage(PROFILE)
    persist_dir = stage_dir / "chroma_db" / PROFILE
    meta_out = stage_dir / "metadata" / f"{PROFILE}.json"
    os.environ["A2MC_RAG_DIR"] = str(stage_dir)

    # ---- vector layer (wiki only) ----
    wiki_docs = load_markdown_files(str(wiki_dir))
    for d in wiki_docs:
        d["kb_source"] = "pflotran"
    chunks = chunk_documents(wiki_docs)
    if curated_path:
        _seed_for_chunks = yaml.safe_load(_rel(curated_path).read_text())
        cur_chunks = build_curated_chunks(_seed_for_chunks)
        chunks = chunks + cur_chunks
        print(f"curated chunks: {len(cur_chunks)}")
    print(f"\nwiki pages: {len(wiki_docs)}   chunks: {len(chunks)}")

    if args.rebuild and persist_dir.exists():
        shutil.rmtree(persist_dir)            # the staged copy; rag/ is replaced only on a pass
    vs = FATESVectorStore(persist_dir=str(persist_dir), collection_name=COLLECTION)
    index_update = {"mode": "full re-embed" if args.rebuild else "proportional",
                    **sync_index(vs.collection, chunks)}
    if args.rebuild:
        index_update["reason"] = (args.reason or "").strip() or None
    chunk_count = vs.collection.count()
    print(f"vector store documents: {chunk_count}  -> {persist_dir}")
    del vs
    release_vector_store()            # close the staged database before it is checked and copied

    # ---- graph layer: build it, or refuse rather than write an empty one ----
    graph_built = False
    n_nodes = n_edges = None
    deck = None
    if curated_path:
        seed = yaml.safe_load(_rel(curated_path).read_text())
        deck = resolve_deck(ms)
        mas = Path(os.environ.get("A2MC_PFLOTRAN_REFERENCE_MAS", "")) or None
        if mas is None or not mas.is_file():
            ds_mas = _rel(ms.get("output_cdl") or "")
            mas = ds_mas if ds_mas.is_file() else None
        print(f"\n  deck:    {deck or '(absent — parameter ADDRESSES will be omitted)'}")
        print(f"  outputs: {mas if (mas and mas.is_file()) else '(tape absent — falling back to the committed registry)'}")

        kg = build_graph(seed, deck, mas)
        graph_out = stage_dir / "graphs" / f"{PROFILE}.json"
        kg.save(str(graph_out))
        n_nodes = kg.graph.number_of_nodes()
        n_edges = kg.graph.number_of_edges()
        graph_built = True
        print(f"\ngraph: {n_nodes} nodes, {n_edges} edges  -> {graph_out}")
    else:
        print("\n" + "!" * 68)
        print("GRAPH LAYER SKIPPED — no curated seed for PFLOTRAN.")
        print("  A graph needs a parameter inventory, an output inventory and curated")
        print("  relationships. PFLOTRAN has no parameter NetCDF and no output CDL (its")
        print("  deck is text and its outputs are fixed-width text + Tecplot), and")
        print("  models/pflotran/curated_seed.yaml has not been authored")
        print("  (onboard-model step 7, PI-in-the-loop).")
        print("  Writing an EMPTY graph here would look like a successful build and")
        print("  fail silently later, so no graph file is written at all.")
        print("  THIS PROFILE IS VECTOR-ONLY until the seed exists.")
        print("!" * 68)

    meta = {
        "metadata_schema_version": 1,
        "profile_name": PROFILE,
        "adapter": "pflotran",
        "built_at": datetime.now(timezone.utc).isoformat(),
        "model_commit_built": ms["model_commit_built"],
        "kb_commit": kb_commit(ms),
        "patches": [p["commit"] for p in (ms.get("patches") or [])],
        "wiki_subdir": ms["model_wiki_subdir"],
        "param_file": (None if deck is None else str(deck.relative_to(REPO)) if deck.is_relative_to(REPO)
                       else f"(a case deck outside the repository: {deck.name})"),
        "output_cdl": None,
        "curated_yaml": curated_path,
        "layers_built": ["vector"] + (["graph"] if graph_built else []),
        "index_update": index_update,
        "vector_only_reason": (None if graph_built else
                               "no curated seed (onboard-model step 7, PI-in-the-loop); "
                               "PFLOTRAN also has no param NetCDF / output CDL"),
        "stats": {"chunk_count": chunk_count,
                  "graph_nodes": n_nodes, "graph_edges": n_edges},
    }
    meta_out.write_text(json.dumps(meta, indent=2) + "\n")
    print(f"\nmetadata -> {meta_out}")

    # The staged index and graph are written; check them before they replace the committed ones and
    # before the expected counts move with them.
    after_build(PROFILE, ("tools/check_rag_coverage.py", "tools/check_model_rag_queries.py",
                          "tools/check_kb_preserved.py"), stage_dir)
    record_history(PROFILE, stage_dir, args.reason)
    promote(PROFILE, stage_dir, PARTS if graph_built else ("chroma_db", "metadata"))

    if not args.no_write_counts:
        mp = REPO / "rag/milestones.json"
        allm = json.loads(mp.read_text())
        counts = allm["milestones"][PROFILE]["expected_counts"]
        counts["documents"] = chunk_count
        if graph_built:                       # a vector-only build leaves the graph counts alone
            counts["nodes"], counts["edges"] = n_nodes, n_edges
        mp.write_text(json.dumps(allm, indent=2) + "\n")
        print(f"armed count-regression guard: documents={chunk_count}"
              + (f" nodes={n_nodes} edges={n_edges}" if graph_built else ""))

    return 0


if __name__ == "__main__":
    sys.exit(main())
