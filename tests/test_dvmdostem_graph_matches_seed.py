"""The committed DVM-DOS-TEM graph must carry every curated relation whose endpoints exist.

visibility: public

A seed field that no builder pass reads is inert, and no count guard can see it, because counts do
not fall when an edge is never created. The first test asserts an IMPLICATION and not a count: for
every curated relation whose two endpoints are both nodes, the edge is in the graph. It fails on a
builder pass removed or never written, and on a seed edited without a rebuild. The others pin single
blocks so a regression names itself, and check that no name the seed gives was made into a node the
model does not have. The shape follows tests/test_ats_graph_matches_seed.py.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_graph_matches_seed.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
SEED = REPO / "models/dvmdostem/curated_seed.yaml"


def _live_profile() -> str:
    m = json.loads((REPO / "rag/milestones.json").read_text())["milestones"]
    live = [k for k, v in m.items() if v.get("adapter") == "dvmdostem" and not v.get("legacy")]
    assert len(live) == 1, live
    return live[0]


GRAPH = REPO / "rag/graphs" / f"{_live_profile()}.json"

pytestmark = pytest.mark.skipif(not (SEED.exists() and GRAPH.exists()),
                                reason="DVM-DOS-TEM seed or graph not present in this checkout")


def _load(graph=GRAPH):
    seed = yaml.safe_load(SEED.read_text())
    g = json.load(Path(graph).open())
    nodes = {n["id"]: n for n in g["nodes"]}
    edges = {(e["source"], e["target"], e["relation_type"]): e for e in g["links"]}
    return seed, nodes, edges


def _expected(seed):
    """(source id, target id, relation, where) for every curated relation in the seed."""
    out = []
    for cname, c in (seed.get("categories") or {}).items():
        for m in (c.get("mechanisms") or []):
            out.append((f"category:{cname}", f"mechanism:{m}", "contains", f"categories.{cname}.mechanisms"))
        for o in (c.get("key_outputs") or []):
            out.append((f"category:{cname}", f"output:{o}", "affects", f"categories.{cname}.key_outputs"))
    for mname, m in (seed.get("mechanisms") or {}).items():
        for p in (m.get("parameters") or []):
            out.append((f"parameter:{p}", f"mechanism:{mname}", "controls", f"mechanisms.{mname}.parameters"))
        for o in (m.get("affects") or []):
            out.append((f"mechanism:{mname}", f"output:{o}", "affects", f"mechanisms.{mname}.affects"))
    for pname, p in (seed.get("parameters") or {}).items():
        for m in (p.get("controls") or []):
            out.append((f"parameter:{pname}", f"mechanism:{m}", "controls", f"parameters.{pname}.controls"))
        for o in (p.get("affects") or []):
            out.append((f"parameter:{pname}", f"output:{o}", "affects", f"parameters.{pname}.affects"))
        for r in (p.get("related_to") or []):
            out.append((f"parameter:{pname}", f"parameter:{r}", "depends_on", f"parameters.{pname}.related_to"))
    for oname, o in (seed.get("outputs") or {}).items():
        for field in ("direct_drivers", "indirect_drivers"):
            for p in (o.get(field) or []):
                out.append((f"parameter:{p}", f"output:{oname}", "affects", f"outputs.{oname}.{field}"))
    return out


def _missing(graph=GRAPH):
    seed, nodes, edges = _load(graph)
    return [f"{w}: {s} -{r}-> {t}" for s, t, r, w in _expected(seed)
            if s in nodes and t in nodes and (s, t, r) not in edges]


def test_every_resolvable_curated_relation_is_an_edge():
    missing = _missing()
    assert not missing, (f"{len(missing)} curated relation(s) have both endpoints in the graph but no "
                         "edge; update with `python scripts/build_dvmdostem_rag.py`, or fix the builder "
                         "if a whole seed block is skipped:\n  " + "\n  ".join(missing[:25]))


def test_the_seed_states_each_kind_of_relation_and_most_resolve():
    """Guards the test above against passing on nothing: each seed block contributes relations, and
    they resolve to nodes. A seed or graph that is not the expected one fails here."""
    seed, nodes, _ = _load()
    by_block = {}
    for s, t, r, w in _expected(seed):
        k = w.split(".")[0] + "." + w.rsplit(".", 1)[1]
        n, ok = by_block.get(k, (0, 0))
        by_block[k] = (n + 1, ok + (s in nodes and t in nodes))
    for k in ("categories.mechanisms", "categories.key_outputs", "mechanisms.parameters", "mechanisms.affects",
              "parameters.controls", "parameters.affects", "outputs.direct_drivers"):
        n, ok = by_block.get(k, (0, 0))
        assert n > 0 and ok == n, f"{k}: {ok} of {n} relation(s) resolve to nodes"


def test_every_seed_name_is_a_node():
    """The builder lists a seed name the model does not have and builds no node for it; the committed
    seed has none, so every category, mechanism, parameter and output it names is in the graph."""
    seed, nodes, _ = _load()
    absent = [f"{kind}:{n}" for kind, block in (("category", "categories"), ("mechanism", "mechanisms"),
                                                 ("parameter", "parameters"), ("output", "outputs"))
              for n in (seed.get(block) or {}) if f"{kind}:{n}" not in nodes]
    assert not absent, absent[:10]


def test_every_output_block_driver_carries_its_driver_kind():
    seed, nodes, edges = _load()
    seen = 0
    for oname, o in (seed.get("outputs") or {}).items():
        for field in ("direct_drivers", "indirect_drivers"):
            for p in (o.get(field) or []):
                e = edges.get((f"parameter:{p}", f"output:{oname}", "affects"))
                if e is not None:
                    seen += 1
                    assert e.get("driver_kind") in ("direct", "indirect"), (p, oname, e)
    assert seen, "no output-block driver is an edge"


def test_no_parameter_node_was_minted_from_the_seed():
    """Every parameter node comes from the model's parameter files, so it carries the file and the
    line of its block; a node with neither is what a name taken from the seed alone looks like."""
    _, nodes, _ = _load()
    minted = [n for n, d in nodes.items() if n.startswith("parameter:")
              and not (d.get("file") and d.get("block_line"))]
    assert not minted, minted[:5]


def test_no_output_node_was_minted_from_the_seed():
    """Every output node comes from the model's output registry, which gives each a description."""
    seed, nodes, _ = _load()
    registry = json.loads((REPO / json.loads((REPO / "rag/milestones.json").read_text())
                           ["milestones"][_live_profile()]["output_cdl"]).read_text())
    names = {v["name"] for v in registry["variables"]}
    assert names, "the output registry lists no variable"
    extra = [n for n in nodes if n.startswith("output:") and n.split(":", 1)[1] not in names]
    assert not extra, extra[:5]


def test_an_inert_parameter_is_marked_and_controls_nothing():
    """A parameter the model reads and never uses is marked on its node and has no controls edge."""
    seed, nodes, edges = _load()
    inert = [p for p, e in seed["parameters"].items() if e.get("inert")]
    assert inert, "the seed marks no parameter inert"
    for p in inert:
        assert nodes[f"parameter:{p}"].get("inert") is True, p
        controls = [k for k in edges if k[0] == f"parameter:{p}" and k[2] == "controls"]
        assert not controls, (p, controls[:3])


def test_CONTROL_the_completeness_test_fails_on_a_graph_without_the_key_output_edges(tmp_path):
    g = json.load(GRAPH.open())
    g["links"] = [e for e in g["links"]
                  if not (e["source"].startswith("category:") and e["target"].startswith("output:"))]
    stale = tmp_path / "graph.json"
    stale.write_text(json.dumps(g))
    missing = _missing(stale)
    assert missing and all(".key_outputs" in m for m in missing), missing[:3]


def test_CONTROL_the_completeness_test_fails_on_a_graph_without_the_output_block_edges(tmp_path):
    """Drop every edge only the outputs block states; the test must name that block."""
    seed, _, _ = _load()
    stated_elsewhere = {(s, t) for s, t, r, w in _expected(seed) if not w.startswith("outputs.")}
    only_outputs = {(s, t) for s, t, r, w in _expected(seed) if w.startswith("outputs.")} - stated_elsewhere
    assert only_outputs, "every output-block driver is also stated on the parameter side"
    g = json.load(GRAPH.open())
    g["links"] = [e for e in g["links"] if (e["source"], e["target"]) not in only_outputs]
    stale = tmp_path / "graph.json"
    stale.write_text(json.dumps(g))
    missing = _missing(stale)
    assert missing and all(m.startswith("outputs.") for m in missing), missing[:3]
