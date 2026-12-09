"""The knowledge-base coverage check of a parameter list: each rule on a graph built to break it.

visibility: public

`tools/check_list_params_in_kb.py` reads a profile's graph, its curated seed and its wiki. The
rules are proven here on a small graph in memory, one deliberate defect at a time, so a rule that
stopped firing fails a test. Two tests then read the real ATS and PFLOTRAN profiles: every seed
parameter is a node of its graph, and an ATS deck address is checked under its parameter's name.
"""
from __future__ import annotations

import importlib
import json
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools import check_list_params_in_kb as kb  # noqa: E402


def _graph(extra_nodes=(), extra_links=(), drop_links=()):
    nodes = [
        {"id": "parameter:alpha", "node_type": "Parameter"},
        {"id": "mechanism:Retention", "node_type": "Mechanism"},
        {"id": "category:soil", "node_type": "Category"},
        {"id": "output:discharge", "node_type": "Output"},
        {"id": "output:storage", "node_type": "Output"},
    ] + list(extra_nodes)
    links = [
        ("parameter:alpha", "controls", "mechanism:Retention"),
        ("mechanism:Retention", "affects", "output:discharge"),
        ("category:soil", "contains", "parameter:alpha"),
    ] + list(extra_links)
    links = [l for l in links if l not in set(drop_links)]
    by_id = {n["id"]: n for n in nodes}
    out = {}
    for s, r, t in links:
        out.setdefault(s, []).append((r, t))
    return by_id, out


SEED = {"alpha": {"calibration_notes": "sets the retention curve"}}
PAGES = {"wiki/flow.md": "The parameter alpha scales capillary pressure."}
TARGETS = {"outlet": ["discharge"]}


def test_a_covered_parameter_is_clean():
    nodes, out = _graph()
    assert kb.check(["alpha"], SEED, nodes, out, PAGES, TARGETS) == ([], [])


def test_k1_no_seed_entry_and_no_calibration_notes():
    nodes, out = _graph()
    errors, _ = kb.check(["alpha"], {}, nodes, out, PAGES, TARGETS)
    assert [e[:2] for e in errors] == ["K1"]
    errors, _ = kb.check(["alpha"], {"alpha": {"calibration_notes": " "}}, nodes, out, PAGES, TARGETS)
    assert [e[:2] for e in errors] == ["K1"]


def test_g1_no_parameter_node():
    nodes, out = _graph()
    del nodes["parameter:alpha"]
    errors, _ = kb.check(["alpha"], SEED, nodes, out, PAGES, TARGETS)
    assert any(e.startswith("G1") for e in errors)


def test_g2_no_controls_edge_to_a_mechanism():
    nodes, out = _graph(extra_links=[("parameter:alpha", "affects", "output:discharge")],
                        drop_links=[("parameter:alpha", "controls", "mechanism:Retention")])
    errors, _ = kb.check(["alpha"], SEED, nodes, out, PAGES, TARGETS)
    assert [e[:2] for e in errors] == ["G2"]


def test_g3_reaches_an_output_but_not_a_scored_one():
    nodes, out = _graph()
    errors, _ = kb.check(["alpha"], SEED, nodes, out, PAGES, {"store": ["storage"]})
    assert [e[:2] for e in errors] == ["G3"]
    # with no targets file the same graph is clean: any output counts
    assert kb.check(["alpha"], SEED, nodes, out, PAGES, None) == ([], [])


def test_g3_a_route_through_a_category_does_not_count():
    nodes, out = _graph(
        extra_links=[("parameter:alpha", "member_of", "category:soil"),
                     ("category:soil", "affects", "output:storage")])
    assert kb.reachable_outputs(nodes, out, "parameter:alpha") == {"output:discharge"}


def test_g3_respects_the_hop_limit():
    nodes, out = _graph()
    assert kb.reachable_outputs(nodes, out, "parameter:alpha", max_hops=1) == set()


def test_w1_named_on_no_wiki_page():
    nodes, out = _graph()
    errors, _ = kb.check(["alpha"], SEED, nodes, out, {"wiki/flow.md": "alphabet soup"}, TARGETS)
    assert [e[:2] for e in errors] == ["W1"]


def test_w1_a_short_name_must_be_in_backticks():
    assert kb.named_on("M", {"a.md": "Mualem M and more"}) == []
    assert kb.named_on("M", {"a.md": "the exponent `M` of the curve"}) == ["a.md"]


def test_w1_an_array_element_is_named_by_its_array():
    # the wiki writes a Fortran array once, UPMXZH, for every element UPMXZH(1), UPMXZH(2), ...
    assert kb.named_on("UPMXZH(1)", {"a.md": "root NH4 uptake capacity `UPMXZH` per root order"}) == ["a.md"]
    assert kb.named_on("UPMXZH(1)", {"a.md": "the element UPMXZH(1)"}) == ["a.md"]
    # a longer name sharing the prefix is not the array, and a plain name gains nothing
    assert kb.named_on("UPMXZH(1)", {"a.md": "UPMXZHX is another field"}) == []
    assert kb.named_on("UPMXZH", {"a.md": "UPMXZHX is another field"}) == []


def test_t0_a_target_variable_that_is_not_an_output_node():
    nodes, out = _graph()
    errors, _ = kb.check(["alpha"], SEED, nodes, out, PAGES, {"ghost": ["no_such_output"]})
    assert any(e.startswith("T0") for e in errors)


def test_t1_a_scored_output_no_sampled_parameter_reaches():
    nodes, out = _graph()
    errors, warnings = kb.check(["alpha"], SEED, nodes, out, PAGES,
                                {"outlet": ["discharge"], "store": ["storage"]})
    assert errors == [] and [w[:2] for w in warnings] == ["T1"] and "storage" in warnings[0]


def test_target_variables_reads_single_and_listed_variables(tmp_path):
    f = tmp_path / "targets.yaml"
    f.write_text("targets:\n  a: {variable: x}\n  b: {variable: [y, z]}\n  c: {note: none}\n")
    assert kb.target_variables(f) == {"a": ["x"], "b": ["y", "z"]}


def test_an_ats_address_is_checked_under_its_parameter_name():
    importlib.import_module("models.ats")
    from models import registry
    backend = registry.get_model("ats")
    address = "state/model parameters/WRM parameters/till/van Genuchten alpha [Pa^-1]"
    assert backend.knowledge_base_name(address) == "van Genuchten alpha"
    assert backend.knowledge_base_name("snow melt rate") == "snow melt rate"


@pytest.mark.parametrize("model", ["ats", "pflotran"])
def test_every_seed_parameter_of_the_real_profile_is_a_graph_node(model):
    yaml = pytest.importorskip("yaml")
    from tools import kb_profile
    reg = kb_profile.registry(REPO)
    live = [k for k, v in reg.items() if kb_profile.model_of(v) == model and not v.get("legacy")]
    assert live, f"no live {model} profile"
    for profile in live:
        graph = REPO / "rag" / "graphs" / f"{profile}.json"
        seed = REPO / reg[profile]["curated_yaml_path"]
        if not graph.is_file() or not seed.is_file():
            pytest.skip(f"{profile}: graph or seed not in this copy")
        nodes, _ = kb.graph_index(graph)
        params = yaml.safe_load(seed.read_text())["parameters"]
        missing = [p for p in params if f"parameter:{p}" not in nodes]
        assert not missing, f"{profile}: seed parameters with no node: {missing[:5]}"


def test_main_refuses_a_missing_list_and_an_empty_one(tmp_path, capsys):
    assert kb.main(["--model", "pflotran", "--param-list", str(tmp_path / "nope.csv")]) == 2
    empty = tmp_path / "empty.csv"
    empty.write_text("name,pft,lower_bound,upper_bound\n")
    assert kb.main(["--model", "pflotran", "--param-list", str(empty),
                    "--profile", "pflotran-157a26f7"]) == 2
    assert "NOT CHECKED" in capsys.readouterr().err


# ------------------------------------------------- a deck model's own tool (model_coverage, model_main)

def _deck_graph(**node):
    nodes, out = _graph()
    nodes["parameter:alpha"] = {**nodes["parameter:alpha"], "addresses": ["a/b/alpha"], **node}
    return nodes, out


CITED = {"alpha": {"calibration_notes": "sets the curve [src: wrm.cc:12]"}}


def test_model_coverage_is_clean_for_a_covered_parameter():
    nodes, out = _deck_graph()
    assert kb.model_coverage(["alpha"], CITED, nodes, out, PAGES) == {}


def test_model_coverage_s1_a_node_with_no_deck_address():
    nodes, out = _deck_graph(addresses=[])
    assert kb.model_coverage(["alpha"], CITED, nodes, out, PAGES) == {
        "alpha": ["S1 its graph node carries no deck address: the knowledge base's example deck sets no entry of it"]}


def test_model_coverage_k1_an_entry_with_no_source_citation():
    nodes, out = _deck_graph()
    fails = kb.model_coverage(["alpha"], SEED, nodes, out, PAGES)
    assert [m[:2] for m in fails["alpha"]] == ["K1"]
    # ATS keeps the citation in `code_location`
    assert kb.model_coverage(["alpha"], {"alpha": {"code_location": "[src: wrm.cc:12]"}}, nodes, out, PAGES) == {}


def test_model_coverage_g1_g2_g3_and_w1_each_fail():
    nodes, out = _deck_graph()
    del nodes["parameter:alpha"]
    assert [m[:2] for m in kb.model_coverage(["alpha"], CITED, nodes, out, PAGES)["alpha"]] == ["G1"]
    nodes, out = _deck_graph()
    out["parameter:alpha"] = []
    assert [m[:2] for m in kb.model_coverage(["alpha"], CITED, nodes, out, PAGES)["alpha"]] == ["G2", "G3"]
    nodes, out = _deck_graph()
    fails = kb.model_coverage(["alpha"], CITED, nodes, out, PAGES, targets={"store": ["storage"]})
    assert [m[:2] for m in fails["alpha"]] == ["G3"]
    fails = kb.model_coverage(["alpha"], CITED, nodes, out, {"w.md": "nothing here"})
    assert [m[:2] for m in fails["alpha"]] == ["W1"]


def test_model_coverage_only_restricts_the_checks():
    nodes, out = _deck_graph(addresses=[])
    assert kb.model_coverage(["alpha"], SEED, nodes, out, {}, only=("G1", "G2", "G3")) == {}


@pytest.mark.parametrize("model", ["pflotran", "ats"])
def test_a_deck_models_tool_reports_in_the_lines_the_setup_check_parses(model, tmp_path, capsys):
    """The header and the per-parameter lines are read by tools/check_setup_ready.py."""
    import re
    tool = importlib.import_module(f"tools.check_{model}_tested_params_in_kb")
    pl = tmp_path / "list.csv"
    pl.write_text("name,pft,lower_bound,upper_bound\nno_such_parameter_anywhere,,0,1\n")
    rc = tool.main(["--param-list", str(pl), "--only", "G1,K1"])
    out = capsys.readouterr().out
    assert rc == 1, out
    assert re.search(r" KB coverage of 1 tested parameters, profile \S+, checks G1,K1: 0 clean, 2 failure\(s\)", out)
    assert re.search(r"^  no_such_parameter_anywhere G1 ", out, re.M)
    assert tool.main(["--param-list", str(tmp_path / "absent.csv")]) == 2
    assert "NOT CHECKED" in capsys.readouterr().out


def test_an_unknown_check_code_is_refused(tmp_path, capsys):
    tool = importlib.import_module("tools.check_pflotran_tested_params_in_kb")
    pl = tmp_path / "list.csv"
    pl.write_text("name,pft,lower_bound,upper_bound\nRATE_CONSTANT,Glass_FB,-13,-11\n")
    assert tool.main(["--param-list", str(pl), "--only", "S1,Z9"]) == 2
