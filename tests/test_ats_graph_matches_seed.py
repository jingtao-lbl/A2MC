"""The committed ATS graph must carry every curated relation whose endpoints exist.

visibility: public

WHY THIS TEST EXISTS. A seed field that no builder pass reads is inert, and no count guard can see
it, because counts do not fall when an edge is never created. `scripts/build_ats_rag.py` once read
`categories.*.key_outputs` for chunk text and for no edge, the defect
`tests/test_ecosim_graph_matches_seed.py` (whose shape this file follows) pins for EcoSIM. The
account: memory/dev_logs_adapterkit/20261105h_ATS_Knowledge_Base_Built_And_A_Seed_Citation_Into_An_Unused_Model_Caught.md

The first test asserts an IMPLICATION rather than a count: for every curated relation whose two
endpoints are both nodes, the edge is in the graph. It fails on a builder pass removed or never
written, and on a seed edited without a rebuild. The others pin the category key outputs and the outputs-block labels
on their own, so a regression names itself, and check that no seed name was minted as a node.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ats_graph_matches_seed.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
SEED = REPO / "models/ats/curated_seed.yaml"


def _live_ats_profile() -> str:
    m = json.loads((REPO / "rag/milestones.json").read_text())["milestones"]
    live = [k for k, v in m.items() if v.get("adapter") == "ats" and not v.get("legacy")]
    assert len(live) == 1, live
    return live[0]


GRAPH = REPO / "rag/graphs" / f"{_live_ats_profile()}.json"

pytestmark = pytest.mark.skipif(not (SEED.exists() and GRAPH.exists()),
                                reason="ATS seed or graph not present in this checkout")


def _load(graph=GRAPH):
    seed = yaml.safe_load(SEED.read_text())
    g = json.load(Path(graph).open())
    nodes = {n["id"]: n for n in g["nodes"]}
    edges = {(e["source"], e["target"], e["relation_type"]): e for e in g["links"]}
    return seed, nodes, edges


def _expected(seed):
    """(source id, target id, relation, where) for every curated relation in the ATS seed."""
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
                         "edge; rebuild with `python scripts/build_ats_rag.py`, or fix the builder if "
                         "a whole seed block is skipped:\n  " + "\n  ".join(missing[:25]))


def test_the_category_key_outputs_are_wired():
    seed, nodes, edges = _load()
    want = [(s, t, r) for s, t, r, w in _expected(seed) if w.endswith(".key_outputs")]
    resolvable = [e for e in want if e[0] in nodes and e[1] in nodes]
    assert resolvable, "no category key output resolves; the seed or the graph is not the expected one"
    absent = [e for e in resolvable if e not in edges]
    assert not absent, f"{len(absent)} category key outputs reach no edge: {absent[:5]}"


def test_every_output_block_driver_carries_its_driver_kind():
    seed, nodes, edges = _load()
    for oname, o in (seed.get("outputs") or {}).items():
        for kind, field in (("direct", "direct_drivers"), ("indirect", "indirect_drivers")):
            for p in (o.get(field) or []):
                e = edges.get((f"parameter:{p}", f"output:{oname}", "affects"))
                if e is not None:
                    assert e.get("driver_kind") in ("direct", "indirect"), (p, oname, e)


def test_no_seed_parameter_was_minted_as_a_node():
    """Every parameter node comes from the deck, so it carries the deck's units or long name; a node
    with neither is what a name minted from the seed alone looks like."""
    _, nodes, _ = _load()
    minted = [n for n, d in nodes.items() if n.startswith("parameter:")
              and not (d.get("units") or d.get("description"))]
    assert not minted, minted[:5]


def test_CONTROL_the_completeness_test_fails_on_a_graph_without_the_key_output_edges(tmp_path):
    g = json.load(GRAPH.open())
    g["links"] = [e for e in g["links"]
                  if not (e["source"].startswith("category:") and e["target"].startswith("output:"))]
    stale = tmp_path / "graph.json"
    stale.write_text(json.dumps(g))
    missing = _missing(stale)
    assert missing and all(".key_outputs" in m for m in missing), missing[:3]


# --- one node per deck parameter (seed v0.3) -----------------------------------------------------
# The seed keys a parameter by its name and lists its deck addresses under `instances`; the graph
# holds one node per parameter carrying those addresses, and no node for the deck's structure,
# numerics or constants. Account:
# memory/dev_logs_adapterkit/20261106e_The_ATS_Graph_Holds_One_Node_Per_Parameter.md

def _deck_records():
    import sys
    sys.path.insert(0, str(REPO))
    from models.ats.parameter_parser import ATSParameterParser
    m = json.loads((REPO / "rag/milestones.json").read_text())["milestones"][_live_ats_profile()]
    return ATSParameterParser().parse(REPO / m["param_file"])


def _one_node_problems(graph=None):
    """What breaks the one-node-per-parameter rule in `graph` (default: the committed graph)."""
    seed, nodes, _ = _load(graph or GRAPH)
    recs = _deck_records()
    out = []
    pnodes = {n: d for n, d in nodes.items() if n.startswith("parameter:")}
    want_ids = {f"parameter:{p}" for p in seed["parameters"]}
    out += [f"parameter node not a seed parameter: {n}" for n in sorted(set(pnodes) - want_ids)]
    out += [f"seed parameter with no node: {n}" for n in sorted(want_ids - set(pnodes))]
    for p, e in seed["parameters"].items():
        d = pnodes.get(f"parameter:{p}")
        want = [i["address"] for i in e["instances"]]
        if d is not None and (d.get("addresses") != want or d.get("n_addresses") != len(want)):
            out.append(f"{p}: addresses {d.get('addresses')} != seed instances {want}")
    claimed = collections.Counter(a for d in nodes.values() for a in (d.get("addresses") or []))
    out += [f"deck address on more than one node: {a}" for a, k in sorted(claimed.items()) if k > 1]
    out += [f"deck address on no node: {a}" for a in sorted(set(recs) - set(claimed))]
    return out


def test_one_node_per_deck_parameter_each_listing_its_instances():
    """Every parameter the deck sets is a node, not only the calibratable ones (PI, 2026-11-06)."""
    problems = _one_node_problems()
    assert not problems, "\n  ".join(problems[:10])


def test_CONTROL_the_address_keyed_graph_before_seed_v0_3_fails_the_rule(tmp_path):
    import subprocess
    old = subprocess.run(["git", "-C", str(REPO), "show", f"ce2b47f69:rag/graphs/{GRAPH.name}"],
                         capture_output=True, text=True)
    if old.returncode != 0:
        pytest.skip("the v0.2 graph is not in this checkout's history")
    f = tmp_path / "graph_v02.json"
    f.write_text(old.stdout)
    problems = _one_node_problems(f)
    assert any(p.startswith("parameter node not a seed parameter: parameter:state/") for p in problems)
    assert any(p.startswith("deck address on no node") for p in problems)


def test_CONTROL_the_calibratable_only_graph_fails_the_rule(tmp_path):
    """The graph of v2.648 to v2.650 held calibratable parameters only; the rule must reject it."""
    import subprocess
    old = subprocess.run(["git", "-C", str(REPO), "show", f"f73bd2427:rag/graphs/{GRAPH.name}"],
                         capture_output=True, text=True)
    if old.returncode != 0:
        pytest.skip("the v2.650 graph is not in this checkout's history")
    f = tmp_path / "graph_v2650.json"
    f.write_text(old.stdout)
    problems = _one_node_problems(f)
    assert any(p.startswith("deck address on no node: PKs/") for p in problems), problems[:3]


def test_every_parameter_node_carries_its_role():
    seed, nodes, _ = _load()
    for p, e in seed["parameters"].items():
        assert nodes[f"parameter:{p}"].get("role") == e["role"], p


def test_every_related_to_pair_is_a_depends_on_edge_both_ways():
    """`related_to` pairs parameters that act in one formula, stated from both ends (seed header,
    Links); the builder wires each as a depends_on edge, so both directions are in the graph."""
    seed, nodes, edges = _load()
    pairs = [(p, r) for p, e in seed["parameters"].items() for r in (e.get("related_to") or [])]
    assert pairs, "the seed states no related_to pair"
    one_sided = [(p, r) for p, r in pairs if p not in (seed["parameters"][r].get("related_to") or [])]
    assert not one_sided, one_sided[:5]
    missing = [(p, r) for p, r in pairs
               if (f"parameter:{p}", f"parameter:{r}", "depends_on") not in edges]
    assert not missing, missing[:5]


def test_an_inert_parameter_has_no_edge_but_its_category():
    """A parameter the deck sets and no evaluator it runs reads controls nothing and reaches nothing."""
    seed, nodes, edges = _load()
    for p, e in seed["parameters"].items():
        if e.get("inert"):
            touching = [k for k in edges if f"parameter:{p}" in (k[0], k[1]) and k[2] != "contains"]
            assert not touching, (p, touching[:3])


STORES = ("water_content", "saturation_liquid", "surface-ponded_depth", "surface-water_content",
          "snow-water_content", "canopy-water_content")


def _storage_rule_problems(graph=None):
    """What breaks the seed header's two storage rules in `graph` (default: the committed graph).

    Water content and liquid saturation are one subsurface state, so a parameter with an affects
    edge to either has one to both; and every water store drains to the outlet, so a parameter with
    an affects edge to any store has one to runoff (`surface-water_flux`), the scored discharge.
    """
    _, nodes, edges = _load(graph or GRAPH)
    reach = collections.defaultdict(set)
    for s, t, r in edges:
        if r == "affects" and s.startswith("parameter:") and t.startswith("output:"):
            reach[s].add(t.split(":", 1)[1])
    out = []
    for p, outs in sorted(reach.items()):
        if ("water_content" in outs) != ("saturation_liquid" in outs):
            out.append(f"{p}: reaches one of water_content and saturation_liquid, not both")
        if outs & set(STORES) and "surface-water_flux" not in outs:
            out.append(f"{p}: reaches a water store and not runoff")
    return out


def test_the_storage_rules_hold_in_the_graph():
    problems = _storage_rule_problems()
    assert not problems, "\n  ".join(problems[:10])


def test_CONTROL_the_graph_before_the_storage_rules_fails_them(tmp_path):
    """The v2.651 graph linked 30 parameters to a water store and not to runoff."""
    import subprocess
    old = subprocess.run(["git", "-C", str(REPO), "show", f"a0e789be8:rag/graphs/{GRAPH.name}"],
                         capture_output=True, text=True)
    if old.returncode != 0:
        pytest.skip("the v2.651 graph is not in this checkout's history")
    f = tmp_path / "graph_v2651.json"
    f.write_text(old.stdout)
    problems = _storage_rule_problems(f)
    assert sum(p.endswith("not runoff") for p in problems) == 30, problems[:3]
    assert "parameter:rooting depth max: reaches a water store and not runoff" in problems
