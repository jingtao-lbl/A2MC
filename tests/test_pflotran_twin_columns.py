"""A PFLOTRAN parameter that affects one column of a cumulative and rate pair reaches the other.

visibility: public

PFLOTRAN writes each quantity crossing a coupler twice under one name, once accumulated and once
per time unit. The curated seed relates a parameter to one of the two; a case scores whichever
its observations match. `scripts/build_pflotran_rag.py` gives the parameter an edge to the twin,
and these tests hold that: on a small graph, and on the committed profile graph, where a
parameter edge to one column of a pair without the edge to the other is a failure.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
pytest.importorskip("yaml")
pytest.importorskip("networkx")


def _builder():
    spec = importlib.util.spec_from_file_location("_build_pflotran_rag",
                                                  REPO / "scripts" / "build_pflotran_rag.py")
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ImportError as e:                     # the vector-store stack is not in this environment
        pytest.skip(f"the PFLOTRAN builder does not import here: {e}")
    return mod


def test_column_twins_pairs_a_cumulative_with_its_rate():
    twins = _builder().column_twins([
        "east Ca++ [mol]", "east Ca++ [mol/h]", "east Water Mass [kg]", "east Water Mass [kg/h]",
        "Global Glass_FB [mol]", "Time [h]", "top Na+ [mol/h]"])
    assert twins == {"east Ca++ [mol]": "east Ca++ [mol/h]", "east Ca++ [mol/h]": "east Ca++ [mol]",
                     "east Water Mass [kg]": "east Water Mass [kg/h]",
                     "east Water Mass [kg/h]": "east Water Mass [kg]"}


def test_twin_edges_are_added_once_and_never_replace_a_stated_edge():
    from rag.knowledge_graph import FATESKnowledgeGraph
    b = _builder()
    kg = FATESKnowledgeGraph()
    kg.add_parameter("RATE_CONSTANT", category="mineral_kinetics")
    kg.add_parameter("ALPHA", category="water_retention")
    for o in ("east Ca++ [mol]", "east Ca++ [mol/h]", "east Water Mass [kg/h]",
              "east Water Mass [kg]", "Global Glass_FB [mol]"):
        kg.add_output(o)
    kg.add_relationship("parameter:RATE_CONSTANT", "output:east Ca++ [mol]", kg.AFFECTS)
    kg.add_relationship("parameter:RATE_CONSTANT", "output:Global Glass_FB [mol]", kg.AFFECTS)
    kg.add_relationship("parameter:ALPHA", "output:east Water Mass [kg/h]", kg.AFFECTS)
    kg.add_relationship("parameter:ALPHA", "output:east Water Mass [kg]", kg.AFFECTS, stated=True)
    assert b.add_twin_column_edges(kg) == 1
    edge = kg.graph.edges["parameter:RATE_CONSTANT", "output:east Ca++ [mol/h]"]
    assert edge["derived_from"] == "east Ca++ [mol]" and edge["relation_type"] == kg.AFFECTS
    # the pair the seed states both sides of is left as stated
    assert kg.graph.edges["parameter:ALPHA", "output:east Water Mass [kg]"].get("stated") is True
    assert "derived_from" not in kg.graph.edges["parameter:ALPHA", "output:east Water Mass [kg]"]
    # a column with no twin gains nothing, and a second pass adds nothing
    assert not kg.graph.has_edge("parameter:RATE_CONSTANT", "output:Global Glass_FB [mol/h]")
    assert b.add_twin_column_edges(kg) == 0


def unpaired_parameter_edges(graph_path):
    """Parameter edges to one column of a pair whose twin edge is missing, in a saved graph."""
    b = _builder()
    g = json.loads(pathlib.Path(graph_path).read_text())
    outputs = [n["id"].split(":", 1)[1] for n in g["nodes"] if n.get("node_type") == "Output"]
    twins = b.column_twins(outputs)
    edges = {(e["source"], e["target"]) for e in g["links"] if e.get("relation_type") == "affects"}
    return sorted((s, t) for s, t in edges
                  if s.startswith("parameter:") and t.split(":", 1)[1] in twins
                  and (s, "output:" + twins[t.split(":", 1)[1]]) not in edges)


def test_the_committed_pflotran_graph_pairs_every_parameter_edge():
    from tools import kb_profile
    reg = kb_profile.registry(REPO)
    live = [k for k, v in reg.items() if kb_profile.model_of(v) == "pflotran" and not v.get("legacy")]
    assert live
    for profile in live:
        graph = REPO / "rag" / "graphs" / f"{profile}.json"
        if not graph.is_file():
            pytest.skip(f"{profile}: graph not in this copy")
        assert unpaired_parameter_edges(graph) == []
