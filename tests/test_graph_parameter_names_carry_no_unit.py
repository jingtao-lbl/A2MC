"""No committed knowledge graph names a parameter node with its unit; the unit is the node's `units` field.

visibility: public

THE RULE (the PI's). A parameter's node id is the name an agent queries the graph by and the label a
reader sees, and its unit is already on the node as `units`. A name that also carries the unit
("snow melt rate [mm day^-1 C^-1]") duplicates the field and differs from what the same parameter is
called everywhere else. A model whose native keys carry units (ATS writes them inside its deck keys)
must strip them when it names a node. This test holds every model's graph to the rule at build time.
Why it was added: memory/dev_logs_adapterkit/20261106j_Every_Knowledge_Graph_Names_Its_Parameters_Without_Units.md

The graphs are the ones git tracks on this branch, not whatever sits on disk.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_graph_parameter_names_carry_no_unit.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
UNIT = re.compile(r"\[[^\]]*\]")          # a bracketed unit, as ATS writes it inside a deck key


def _tracked_graphs() -> list[str]:
    r = subprocess.run(["git", "-C", str(REPO), "ls-files", "--", "rag/graphs/*.json"],
                       capture_output=True, text=True, check=True)
    return [p for p in r.stdout.split() if p]


def unit_named(graph: dict) -> list[str]:
    """The parameter nodes whose id or name carries a bracketed unit."""
    out = []
    for n in graph.get("nodes", []):
        if n.get("node_type") != "parameter" and not str(n.get("id", "")).startswith("parameter:"):
            continue
        name = str(n.get("id", "")).split(":", 1)[-1]
        if UNIT.search(name) or UNIT.search(str(n.get("name", ""))):
            out.append(n["id"])
    return out


GRAPHS = _tracked_graphs()


def test_there_are_graphs_to_check():
    assert len(GRAPHS) >= 4, GRAPHS        # FATES (two), EcoSIM, PFLOTRAN, ATS on this branch


@pytest.mark.parametrize("path", GRAPHS)
def test_no_parameter_node_names_its_unit(path):
    g = json.loads((REPO / path).read_text())
    params = [n for n in g.get("nodes", []) if str(n.get("id", "")).startswith("parameter:")]
    assert params, f"{path}: no parameter nodes, so this check would pass vacuously"
    bad = unit_named(g)
    assert not bad, f"{path}: {len(bad)} parameter node(s) carry a unit in their name: {bad[:5]}"


def test_CONTROL_the_first_name_keyed_ats_graph_fails():
    """The ATS graph of v2.648 (commit c1cf0f883) named 23 of its 30 parameter nodes with a unit."""
    r = subprocess.run(["git", "-C", str(REPO), "show", "c1cf0f883:rag/graphs/ats-88356cde.json"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        pytest.skip("commit c1cf0f883 is not in this clone's history")
    bad = unit_named(json.loads(r.stdout))
    assert len(bad) == 23 and "parameter:snow melt rate [mm day^-1 C^-1]" in bad, bad[:5]
