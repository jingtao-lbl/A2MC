"""A deck address resolves to the parameter node that lists it, in the graph query and the renderer.

visibility: public

A deck-addressed model keys a parameter node by the parameter's name and attaches the deck
addresses that are instances of it as `addresses` (the PFLOTRAN builder since 2026-08, the ATS
builder since seed v0.3), while a case's parameter list names the address the backend writes. So
`tools/kb_network.py` (Graph.find, seed_entries) and `tools/render_kg_html.py` (coverage,
subgraph_for) must take an address to its parameter's node, or every tested ATS parameter reads as
"not a node of the graph"; and `tools/validate_curated_yaml.py` must accept the parameter name a
parser reports for an address whose leaf names nothing (an evaluator's constant `value`). Account:
memory/dev_logs_adapterkit/20261106e_The_ATS_Graph_Holds_One_Node_Per_Parameter.md

Run:  ~/a2mc_env/bin/python -m pytest tests/test_address_resolves_to_parameter_node.py -p no:cacheprovider

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import json

import yaml

from tools import kb_network, render_kg_html

A1 = "state/model parameters/WRM parameters/O_soil/van Genuchten n [-]"
A2 = "state/model parameters/WRM parameters/till/van Genuchten n [-]"
NAME = "van Genuchten n"
GRAPH = {
    "nodes": [{"id": f"parameter:{NAME}", "node_type": "Parameter", "name": NAME,
               "addresses": [A1, A2], "n_addresses": 2},
              {"id": "parameter:other", "node_type": "Parameter", "name": "other"},
              {"id": "mechanism:VG", "node_type": "Mechanism", "name": "VG"},
              {"id": "output:water_content", "node_type": "Output", "name": "water_content"}],
    "links": [{"source": f"parameter:{NAME}", "target": "mechanism:VG", "relation_type": "controls"},
              {"source": "mechanism:VG", "target": "output:water_content", "relation_type": "affects"}],
}


def _graph_file(tmp_path):
    p = tmp_path / "g.json"
    p.write_text(json.dumps(GRAPH))
    return p


def test_query_tool_finds_a_parameter_by_an_address_it_lists(tmp_path):
    g = kb_network.Graph(_graph_file(tmp_path))
    assert g.find("parameter", A2) == [f"parameter:{NAME}"]
    assert g.find("parameter", NAME) == [f"parameter:{NAME}"]
    assert g.find("parameter", "state/model parameters/WRM parameters/bedrock/van Genuchten n [-]") == []
    assert g.find("output", A1) == []          # an address is a parameter's, never another kind's


def test_query_tool_returns_the_seed_entry_of_the_parameter_an_address_belongs_to(tmp_path):
    seed = {"parameters": {NAME: {"category": "water_retention",
                                  "instances": [{"address": A1}, {"address": A2}]}}}
    p = tmp_path / "seed.yaml"
    p.write_text(yaml.safe_dump(seed))
    got = kb_network.seed_entries(p, {"params": [A1, "absent"]})
    assert got[A1]["category"] == "water_retention" and "absent" not in got


def test_renderer_coverage_and_subgraph_resolve_an_address():
    nodes, links = render_kg_html.graph_from_json(GRAPH)
    row = render_kg_html.coverage(nodes, links, [A1])[0]
    assert row["node"] and row["controls"] == ["VG"] and row["path"], row
    keep = render_kg_html.subgraph_for(nodes, links, [A1])
    assert {f"parameter:{NAME}", "mechanism:VG", "output:water_content"} <= keep


def test_CONTROL_an_address_no_node_lists_is_still_reported_missing():
    nodes, links = render_kg_html.graph_from_json(GRAPH)
    row = render_kg_html.coverage(nodes, links, ["state/no/such/address"])[0]
    assert not row["node"]


def test_curated_yaml_validator_admits_the_parameter_name_a_parser_gives_an_address():
    """An evaluator's constant has the leaf `value`; the seed names it by the parameter the parser
    reports (`base_porosity`), and tools/validate_curated_yaml.py must accept that name."""
    from types import SimpleNamespace
    from tools import validate_curated_yaml as v
    addr = "state/evaluators/base_porosity/function/till/function/function-constant/value"

    class Parser:
        def parse(self, path):
            return {addr: {"name": addr, "leaf": "value", "parameter": "base_porosity"}}

    names = v.parse_parameter_surface(SimpleNamespace(name="toy", parameter_parser_class=Parser), None)
    assert {"base_porosity", addr, "value"} <= names

    class Plain:
        def parse(self, path):
            return {"RMOM": {"name": "RMOM"}}

    assert v.parse_parameter_surface(SimpleNamespace(name="toy", parameter_parser_class=Plain), None) == {"RMOM"}
