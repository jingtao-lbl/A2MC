"""Tests for the ecosys check that every sampled parameter is in the knowledge base.

visibility: public

Run against the committed profile `ecosys-8e15619`. A list of curated plant-type fields, one with a
plant-slot suffix, must pass. Each way a list can be uncovered must fail: a name that is not a
field of the input files, and, with a targets file, a field with no route to the scored output.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_ecosys_tested_params_in_kb.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import check_ecosys_tested_params_in_kb as c  # noqa: E402
from check_list_params_in_kb import graph_index, reachable_outputs  # noqa: E402
from models.ecosys.backend import EcosysBackend  # noqa: E402

ONLY = "S1,G1,G2,G3,K1,W1"          # K2 reads the model checkout, which a test machine may not have
GRAPH = REPO / "rag" / "graphs" / "ecosys-8e15619.json"
pytestmark = pytest.mark.skipif(not GRAPH.is_file(), reason="the profile's graph is not built in this clone")


def run(tmp_path, names, capsys, targets=None):
    f = tmp_path / "list.csv"
    f.write_text("name,pft,lower_bound,upper_bound\n" + "".join(f"{n},,0,1\n" for n in names))
    argv = ["--param-list", str(f), "--only", ONLY]
    if targets:
        t = tmp_path / "targets.yaml"
        t.write_text("model: ecosys\ntargets:\n" + "".join(f"  t{i}:\n    variable: {v}\n" for i, v in enumerate(targets)))
        argv += ["--targets", str(t)]
    rc = c.main(argv)
    return rc, capsys.readouterr().out


def test_a_plant_slot_suffix_is_dropped():
    b = EcosysBackend()
    assert b.knowledge_base_name("VCMX_3") == "VCMX" and b.knowledge_base_name("RSC(1,L)_2") == "RSC(1,L)"
    assert b.knowledge_base_name("VCMX") == "VCMX"


def test_curated_plant_type_fields_pass(tmp_path, capsys):
    rc, out = run(tmp_path, ["VCMX", "CNLF", "VCMX_3"], capsys)
    assert rc == 0, out
    assert "2 tested parameters" in out                  # VCMX_3 is VCMX


def test_a_name_that_is_not_a_field_fails(tmp_path, capsys):
    rc, out = run(tmp_path, ["VCMX", "NOSUCHFIELD"], capsys)
    assert rc == 1 and "NOSUCHFIELD" in out and "G1" in out


def test_a_field_with_no_route_to_the_scored_output_fails(tmp_path, capsys):
    nodes, edges = graph_index(GRAPH)
    target = "output:SHOOT_C"
    params = [n["name"] for k, n in nodes.items() if n.get("node_type") == "Parameter"]
    unreached = next((p for p in params if target not in reachable_outputs(nodes, edges, f"parameter:{p}")), None)
    reached = next((p for p in params if target in reachable_outputs(nodes, edges, f"parameter:{p}")), None)
    if unreached is None or reached is None:
        pytest.skip("every parameter, or none, reaches SHOOT_C in this graph")
    rc, out = run(tmp_path, [reached], capsys, targets=["SHOOT_C"])
    assert rc == 0, out
    rc, out = run(tmp_path, [unreached], capsys, targets=["SHOOT_C"])
    assert rc == 1 and "G3" in out and unreached in out


def test_no_list_is_not_checked(tmp_path, capsys):
    assert c.main(["--param-list", str(tmp_path / "missing.csv")]) == 2
