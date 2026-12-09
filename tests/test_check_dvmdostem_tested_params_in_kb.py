"""Tests for the DVM-DOS-TEM check that every sampled parameter is in the knowledge base.

visibility: public

Run against the committed profile `dvmdostem-a0d37bcb`. A list of curated carbon-cycle parameters
must pass; each way a list can be uncovered must fail: a name that is not a label of the parameter
files, and a label the curated seed does not hold. A plant-type suffix on a name is dropped.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_dvmdostem_tested_params_in_kb.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import check_dvmdostem_tested_params_in_kb as c  # noqa: E402
from models.dvmdostem.backend import DvmdostemBackend  # noqa: E402

ONLY = "S1,G1,G2,G3,K1,W1"          # K2 reads the model checkout, which a test machine may not have
GRAPH = REPO / "rag" / "graphs" / "dvmdostem-a0d37bcb.json"
pytestmark = pytest.mark.skipif(not GRAPH.is_file(), reason="the profile's graph is not built in this clone")


def run(tmp_path, names, capsys):
    f = tmp_path / "list.csv"
    f.write_text("name,pft,lower,upper\n" + "".join(f"{n},,0,1\n" for n in names))
    rc = c.main(["--param-list", str(f), "--only", ONLY])
    return rc, capsys.readouterr().out


def test_a_plant_type_suffix_is_dropped_and_a_label_is_kept():
    b = DvmdostemBackend()
    assert b.knowledge_base_name("cmax_3") == "cmax"
    assert b.knowledge_base_name("cfall(0)_10") == "cfall(0)"
    assert b.knowledge_base_name("kdcrawc") == "kdcrawc"
    assert b.knowledge_base_name("cmax_11") == "cmax_11"        # not a plant type: left for the check to refuse


def test_curated_carbon_cycle_parameters_pass(tmp_path, capsys):
    rc, out = run(tmp_path, ["cmax", "cfall(0)", "kdcrawc", "krb(0)", "cmax_3"], capsys)
    assert rc == 0, out


def test_a_name_that_is_not_a_label_fails(tmp_path, capsys):
    rc, out = run(tmp_path, ["cmax", "nosuchparameter"], capsys)
    assert rc == 1 and "nosuchparameter" in out and "G1" in out


def test_a_label_the_seed_does_not_hold_fails(tmp_path, capsys):
    import json
    import yaml
    seed = yaml.safe_load((REPO / "models" / "dvmdostem" / "curated_seed.yaml").read_text())["parameters"]
    nodes = json.loads(GRAPH.read_text())["nodes"]
    uncurated = next(n["name"] for n in nodes if n.get("node_type") == "Parameter" and n.get("name") not in seed)
    rc, out = run(tmp_path, [uncurated], capsys)
    assert rc == 1 and "K1" in out
