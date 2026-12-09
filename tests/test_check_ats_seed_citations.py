"""Tests for tools/check_ats_seed_citations.py, the ATS curated seed's citation and deck checker.

visibility: public

Each test is a way the checker must FAIL if its rule is removed: a citation of a missing file or an
out-of-range line, a quoted parameter name that is not near the cited line, an instance address the
deck does not have, an instance listed under the wrong parameter or listed twice, a calibratable deck
address the seed leaves out, a parameter or driver name `parameters:` does not list, a parameter no
mechanism names that is not declared inert, a default that does not match the deck, a doc_reference to
a page the wiki does not have, and a citation into a factory family the deck does not use (S6). The
seed keys a parameter by its NAME and lists its deck addresses as `instances` (seed v0.3,
memory/dev_logs_adapterkit/20261106e_The_ATS_Graph_Holds_One_Node_Per_Parameter.md). One test checks
the real seed.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_ats_seed_citations.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("cs", REPO / "tools/check_ats_seed_citations.py")
cs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cs)

ADDR = "state/model parameters/WRM parameters/soil/van Genuchten alpha [Pa^-1]"
NAME = "van Genuchten alpha"
DECK = f"""<ParameterList name="main" type="ParameterList">
  <ParameterList name="regions" type="ParameterList"><ParameterList name="soil" type="ParameterList"/></ParameterList>
  <ParameterList name="state" type="ParameterList">
    <ParameterList name="model parameters" type="ParameterList">
      <ParameterList name="WRM parameters" type="ParameterList">
        <ParameterList name="soil" type="ParameterList">
          <Parameter name="van Genuchten alpha [Pa^-1]" type="double" value="1e-4"/>
        </ParameterList>
      </ParameterList>
    </ParameterList>
  </ParameterList>
</ParameterList>
"""


@pytest.fixture
def env(tmp_path):
    src = tmp_path / "ats" / "src"
    src.mkdir(parents=True)
    (src / "wrm.cc").write_text("// header\n\nvoid f() {\n  alpha_ = plist_.get<double>(\"van Genuchten alpha\");\n}\n")
    deck = tmp_path / "deck.xml"
    deck.write_text(DECK)
    wiki = tmp_path / "wiki"
    (wiki / "05").mkdir(parents=True)
    (wiki / "05/water_retention.md").write_text("x")
    return tmp_path / "ats", deck, wiki


def _seed(tmp_path, code="'van Genuchten alpha' at [src: src/wrm.cc:4]", params=None, doc="05/water_retention.md",
          default=1e-4, instances=None, extra_params=None, outputs=None):
    params = params if params is not None else [NAME]
    insts = instances if instances is not None else [{"address": ADDR, "region": "soil", "default": default}]
    s = {"mechanisms": {"VG": {"code_reference": code, "doc_reference": doc, "parameters": params}},
         "parameters": {NAME: {"category": "water_retention", "role": "calibratable", "controls": ["VG"], "instances": insts}},
         "outputs": outputs or {}}
    s["parameters"].update(extra_params or {})
    p = tmp_path / "seed.yaml"
    p.write_text(yaml.safe_dump(s))
    return p


def _codes(problems):
    return {p.split()[0] for p in problems}


def test_a_clean_seed_passes(env, tmp_path):
    assert cs.check(_seed(tmp_path), *env) == []


def test_a_missing_file_or_bad_line_fails(env, tmp_path):
    assert "S1" in _codes(cs.check(_seed(tmp_path, code="[src: src/none.cc:1]"), *env))
    assert "S1" in _codes(cs.check(_seed(tmp_path, code="[src: src/wrm.cc:99]"), *env))
    assert "S1" in _codes(cs.check(_seed(tmp_path, code="[src: src/wrm.cc:2]"), *env))   # blank line


def test_a_quoted_name_far_from_its_citation_fails(env, tmp_path):
    assert "S2" in _codes(cs.check(_seed(tmp_path, code="'residual saturation' at [src: src/wrm.cc:4]"), *env))


def test_an_instance_address_the_deck_lacks_fails(env, tmp_path):
    bad = "state/model parameters/WRM parameters/peat/van Genuchten alpha [Pa^-1]"
    insts = [{"address": ADDR, "default": 1e-4}, {"address": bad, "default": 1e-4}]
    assert "S3" in _codes(cs.check(_seed(tmp_path, instances=insts), *env))


def test_an_instance_listed_under_the_wrong_parameter_fails(env, tmp_path):
    seed = _seed(tmp_path, params=["van Genuchten n"], instances=[],
                 extra_params={"van Genuchten n": {"role": "calibratable", "instances": [{"address": ADDR}]}})
    problems = cs.check(seed, *env)
    assert any("is an instance of" in p for p in problems), problems


def test_an_address_listed_twice_fails(env, tmp_path):
    insts = [{"address": ADDR, "default": 1e-4}, {"address": ADDR, "default": 1e-4}]
    problems = cs.check(_seed(tmp_path, instances=insts), *env)
    assert any("is listed under both" in p for p in problems), problems


def test_a_parameter_with_no_instances_fails(env, tmp_path):
    problems = cs.check(_seed(tmp_path, instances=[]), *env)
    assert any("lists no `instances`" in p for p in problems), problems


def test_a_deck_address_left_out_fails(env, tmp_path):
    p = tmp_path / "seed.yaml"
    p.write_text(yaml.safe_dump({"mechanisms": {}, "parameters": {}}))
    assert "S3" in _codes(cs.check(p, *env))


def test_a_name_parameters_does_not_list_fails(env, tmp_path):
    assert "S3" in _codes(cs.check(_seed(tmp_path, params=[NAME, "no such parameter"]), *env))
    outs = {"water_content": {"direct_drivers": [NAME, "no such driver"]}}
    problems = cs.check(_seed(tmp_path, outputs=outs), *env)
    assert any("the driver 'no such driver'" in p for p in problems), problems


def test_a_parameter_no_mechanism_names_must_be_declared_inert(env, tmp_path):
    problems = cs.check(_seed(tmp_path, params=[]), *env)
    assert any("not declared `inert: true`" in p for p in problems), problems
    seed = yaml.safe_load(_seed(tmp_path, params=[]).read_text())
    seed["parameters"][NAME]["inert"] = True
    (tmp_path / "seed.yaml").write_text(yaml.safe_dump(seed))
    assert cs.check(tmp_path / "seed.yaml", *env) == []


def test_a_default_that_differs_from_the_deck_fails(env, tmp_path):
    assert "S4" in _codes(cs.check(_seed(tmp_path, default=2e-4), *env))


def test_a_missing_wiki_page_fails(env, tmp_path):
    assert "S5" in _codes(cs.check(_seed(tmp_path, doc="05/no_such_page.md"), *env))


def _git_tree(root):
    """A two-family source tree in one directory, committed so `git grep` sees it."""
    d = root / "ats" / "src" / "por"
    d.mkdir(parents=True)
    (d / "por_reg.hh").write_text('PorEvaluator::fac_("plain por");\nPorLeijnseEvaluator::fac_("por, Leijnse");\n')
    (d / "por_evaluator.hh").write_text("class PorEvaluator : public Base {\n};\n")
    (d / "por_leijnse_evaluator.hh").write_text("class PorEvaluator;\nclass PorLeijnseEvaluator : public Base {\n};\n")
    for f in ("por_model.hh", "por_leijnse_model.hh"):
        (d / f).write_text('// model\nc_ = plist_.get<double>("pore compressibility [Pa^-1]");\n')
    run = lambda *a: subprocess.run(["git", "-C", str(root / "ats"), *a], check=True, capture_output=True)
    run("init", "-q")
    run("add", "-A")
    return root / "ats"


def _family_deck(tmp_path, key):
    deck = tmp_path / "fam.xml"
    deck.write_text(DECK.replace('<ParameterList name="state" type="ParameterList">',
                                 '<ParameterList name="state" type="ParameterList">\n'
                                 f'    <Parameter name="evaluator type" type="string" value="{key}"/>'))
    return deck


def test_a_citation_into_a_family_the_deck_does_not_use_fails(env, tmp_path):
    src, wiki = _git_tree(tmp_path), env[2]
    deck = _family_deck(tmp_path, "plain por")
    wrong = _seed(tmp_path, code="'pore compressibility' at [src: src/por/por_leijnse_model.hh:2]")
    assert "S6" in _codes(cs.check(wrong, src, deck, wiki))
    right = _seed(tmp_path, code="'pore compressibility' at [src: src/por/por_model.hh:2]")
    assert "S6" not in _codes(cs.check(right, src, deck, wiki))
    # the same citation is right when the deck builds the Leijnse family instead (`_seed` rewrites
    # one file, so the wrong seed is written again)
    wrong = _seed(tmp_path, code="'pore compressibility' at [src: src/por/por_leijnse_model.hh:2]")
    assert "S6" not in _codes(cs.check(wrong, src, _family_deck(tmp_path, "por, Leijnse"), wiki))


def test_the_longest_family_stem_wins_and_a_forward_declaration_is_not_a_class():
    fam = {("src/por", "por"): "plain por", ("src/por", "por_leijnse"): "por, Leijnse"}
    assert cs.family_of("src/por/por_leijnse_model.hh", fam) == ("por_leijnse", "por, Leijnse")
    assert cs.family_of("src/por/por_model.hh", fam) == ("por", "plain por")
    assert cs.family_of("src/other/por_model.hh", fam) is None


def test_the_committed_seed_passes_against_the_anchor():
    anchor = Path("/global/cfs/cdirs/m4218/jingtao/ats_at_88356cde")
    if not anchor.is_dir():
        pytest.skip("the ATS anchor checkout is not on this machine")
    assert cs.check(cs.DEFAULT_SEED, anchor, cs.DEFAULT_DECK, cs.DEFAULT_WIKI) == []


def test_a_parameter_name_carries_no_unit():
    """The unit is the record's and the node's `units` field, never part of the name (PI, 2026-11-06)."""
    from models.ats.parameter_parser import address_parameter_name, strip_units
    assert address_parameter_name(ADDR) == NAME == "van Genuchten alpha"
    assert strip_units("snow melt rate [mm day^-1 C^-1]") == "snow melt rate"
    assert address_parameter_name("state/evaluators/base_porosity/function/till/function/function-constant/value") == "base_porosity"
    names = list((yaml.safe_load(cs.DEFAULT_SEED.read_text()) or {}).get("parameters", {}))
    assert names and not [n for n in names if "[" in n], [n for n in names if "[" in n]


def test_a_parameters_code_location_is_checked_too(env, tmp_path):
    """A parameter's `code_location` carries its reading site; a broken one fails like a note's."""
    seed = yaml.safe_load(_seed(tmp_path).read_text())
    seed["parameters"][NAME]["code_location"] = "[src: src/wrm.cc:99]"
    (tmp_path / "seed.yaml").write_text(yaml.safe_dump(seed))
    problems = cs.check(tmp_path / "seed.yaml", *env)
    assert any(p.startswith("S1 parameter") and "code_location" in p for p in problems), problems


def test_a_role_is_required_and_calibratable_means_the_parser_says_so(env, tmp_path):
    seed = yaml.safe_load(_seed(tmp_path).read_text())
    del seed["parameters"][NAME]["role"]
    (tmp_path / "seed.yaml").write_text(yaml.safe_dump(seed))
    assert any(p.startswith("S7") and "is not one of" in p for p in cs.check(tmp_path / "seed.yaml", *env))
    seed["parameters"][NAME]["role"] = "numerical"          # the deck parser judges it calibratable
    (tmp_path / "seed.yaml").write_text(yaml.safe_dump(seed))
    assert any(p.startswith("S7") and "judges its instances calibratable" in p
               for p in cs.check(tmp_path / "seed.yaml", *env))


def test_an_amanzi_citation_resolves_against_the_amanzi_tree(env, tmp_path):
    amanzi = tmp_path / "amanzi"
    (amanzi / "src" / "solvers").mkdir(parents=True)
    (amanzi / "src" / "solvers" / "S.hh").write_text("// header\n  tol_ = get(\"nonlinear tolerance\");\n")
    good = _seed(tmp_path, code="'nonlinear tolerance' at [amanzi: src/solvers/S.hh:2]")
    assert cs.check(good, *env, amanzi=amanzi) == []
    bad = _seed(tmp_path, code="[amanzi: src/solvers/S.hh:9]")
    assert any("amanzi" in p and p.startswith("S1") for p in cs.check(bad, *env, amanzi=amanzi))
    near = _seed(tmp_path, code="'diverged tolerance' at [amanzi: src/solvers/S.hh:2]")
    assert any(p.startswith("S2") for p in cs.check(near, *env, amanzi=amanzi))


def test_the_amanzi_tree_is_found_from_an_ats_source_inside_it(tmp_path, monkeypatch):
    monkeypatch.delenv("A2MC_AMANZI_PATH", raising=False)
    root = tmp_path / "amanzi"
    (root / "src" / "solvers").mkdir(parents=True)
    (root / "src" / "physics" / "ats").mkdir(parents=True)
    assert cs.amanzi_tree(None, root / "src" / "physics" / "ats") == root.resolve()
    assert cs.amanzi_tree(None, tmp_path / "standalone_ats") is None


def test_a_generic_leaf_is_named_by_its_owner():
    """Generic deck leaves carry their owner, so two different parameters never share a node."""
    from models.ats.parameter_parser import address_parameter_name as n
    assert n("state/evaluators/snow-temperature/function/function2/shift") == "snow-temperature shift"
    assert n("state/evaluators/canopy-temperature/constant shift") == "canopy-temperature constant shift"
    assert n("PKs/snow/initial conditions/value") == "snow initial condition"
    assert n("state/initial conditions/atmospheric_pressure/value") == "atmospheric_pressure initial condition"
    assert n("PKs/overland_flow/boundary conditions/seepage face head/surface/boundary head/function-constant/value") == "overland_flow seepage face head"
    assert n("PKs/surface_subsurface_water/inverse/boomer amg parameters/tolerance") == "boomer amg tolerance"
    assert n("PKs/snow/time integrator/nka_bt_ats parameters/nonlinear tolerance") == "nonlinear tolerance"


def test_a_solver_setting_left_out_of_the_seed_fails(env, tmp_path):
    """Every address the deck sets belongs to a seed parameter, solver settings included; before
    2026-11-06 only calibratable addresses had to."""
    src, deck, wiki = env
    deck.write_text(DECK.replace('<ParameterList name="state" type="ParameterList">',
                                 '<ParameterList name="PKs" type="ParameterList"><ParameterList name="flow" type="ParameterList">'
                                 '<ParameterList name="time integrator" type="ParameterList">'
                                 '<Parameter name="nonlinear tolerance" type="double" value="1e-6"/>'
                                 '</ParameterList></ParameterList></ParameterList>\n'
                                 '  <ParameterList name="state" type="ParameterList">'))
    problems = cs.check(_seed(tmp_path), src, deck, wiki)
    assert any("deck address is an instance of no seed parameter: PKs/flow/time integrator/nonlinear tolerance" in p
               for p in problems), problems
