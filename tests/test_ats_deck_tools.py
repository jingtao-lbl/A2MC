"""Tests for the ATS deck tools: scripts/derive_ats_deck.py, tools/check_ats_deck.py, and the
classifier rules in models/ats/parameter_parser.py that keep numerics and structure out of the
calibratable set.

visibility: public

Every test is written as a way the tool must FAIL if its rule is removed: a dropped branch whose
definition survives, a misspelled name that would silently do nothing, an input file that does not
exist, two observation lists writing one file, an alias left pointing at a dropped process kernel,
and three kinds of leaf (an additive-evaluator weight, an integer index, a numerical smoothing width)
that the classifier used to report as calibratable.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ats_deck_tools.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def _load(rel, name):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


derive_mod = _load("scripts/derive_ats_deck.py", "derive_ats_deck")
check_mod = _load("tools/check_ats_deck.py", "check_ats_deck")


def _deck(tmp_path, mesh="mesh.exo", extra_obs="", alias=True, extra_pk="", tree_extra=""):
    (tmp_path / "mesh.exo").write_text("x")
    xml = f"""<ParameterList name="main" type="ParameterList">
  <ParameterList name="mesh" type="ParameterList">
    <ParameterList name="domain" type="ParameterList">
      <ParameterList name="read mesh file parameters" type="ParameterList">
        <Parameter name="file" type="string" value="{mesh}"/>
      </ParameterList>
    </ParameterList>
  </ParameterList>
  <ParameterList name="regions" type="ParameterList"/>
  <ParameterList name="cycle driver" type="ParameterList">
    <Parameter name="end time" type="double" value="10.0"/>
    <ParameterList name="PK tree" type="ParameterList">
      <ParameterList name="top" type="ParameterList">
        <Parameter name="PK type" type="string" value="coupled flow and transport"/>
        <ParameterList name="water" type="ParameterList">
          <Parameter name="PK type" type="string" value="weak MPC"/>
          <ParameterList name="flow" type="ParameterList">
            <Parameter name="PK type" type="string" value="richards flow"/>
          </ParameterList>
        </ParameterList>
        <ParameterList name="chem" type="ParameterList">
          <Parameter name="PK type" type="string" value="chemistry alquimia"/>
        </ParameterList>
        {tree_extra}
      </ParameterList>
    </ParameterList>
  </ParameterList>
  <ParameterList name="PKs" type="ParameterList">
    <ParameterList name="top" type="ParameterList"><Parameter name="PK type" type="string" value="coupled flow and transport"/></ParameterList>
    <ParameterList name="water" type="ParameterList"><Parameter name="PK type" type="string" value="weak MPC"/></ParameterList>
    <ParameterList name="flow" type="ParameterList"><Parameter name="PK type" type="string" value="richards flow"/></ParameterList>
    <ParameterList name="chem" type="ParameterList"><Parameter name="PK type" type="string" value="chemistry alquimia"/></ParameterList>
    {extra_pk}
  </ParameterList>
  <ParameterList name="state" type="ParameterList">
    <ParameterList name="evaluators" type="ParameterList">
      <ParameterList name="water_source" type="ParameterList">
        <Parameter name="evaluator type" type="string" value="additive evaluator"/>
        <Parameter name="canopy-evaporation coefficient" type="double" value="-1.0"/>
      </ParameterList>
      <ParameterList name="surface-potential_evaporation" type="ParameterList">
        <Parameter name="evaluator type" type="string" value="potential evapotranspiration, Priestley-Taylor"/>
        <Parameter name="limiter dof" type="int" value="1"/>
      </ParameterList>
      <ParameterList name="dispersion_coefficient" type="ParameterList">
        <Parameter name="evaluator type" type="string" value="dispersion tensor"/>
      </ParameterList>
      {'<ParameterList name="snow-depth@chem_next" type="ParameterList"><Parameter name="evaluator type" type="string" value="alias"/></ParameterList>' if alias else ''}
    </ParameterList>
    <ParameterList name="initial conditions" type="ParameterList">
      <ParameterList name="mineral_volume_fractions" type="ParameterList"/>
      <ParameterList name="gravity" type="ParameterList"/>
    </ParameterList>
    <ParameterList name="model parameters" type="ParameterList">
      <ParameterList name="WRM parameters" type="ParameterList">
        <ParameterList name="soil" type="ParameterList">
          <Parameter name="van Genuchten alpha [Pa^-1]" type="double" value="1e-4"/>
          <Parameter name="smoothing interval width [saturation]" type="double" value="0.01"/>
        </ParameterList>
      </ParameterList>
    </ParameterList>
  </ParameterList>
  <ParameterList name="observations" type="ParameterList">
    <ParameterList name="fluxes" type="ParameterList">
      <Parameter name="observation output filename" type="string" value="water_balance.csv"/>
      <ParameterList name="observed quantities" type="ParameterList">
        <ParameterList name="net runoff [mol d^-1]" type="ParameterList">
          <Parameter name="variable" type="string" value="surface-water_flux"/>
        </ParameterList>
      </ParameterList>
    </ParameterList>
    <ParameterList name="pH O" type="ParameterList">
      <Parameter name="variable" type="string" value="pH"/>
      <Parameter name="observation output filename" type="string" value="pH_O.csv"/>
    </ParameterList>
    {extra_obs}
  </ParameterList>
</ParameterList>
"""
    p = tmp_path / "deck.xml"
    p.write_text(xml)
    return p


SPEC = {
    "pk_tree_root": "water",
    "drop_evaluators": ["dispersion_coefficient"],
    "drop_evaluator_tags": ["chem_next"],
    "drop_initial_conditions": ["mineral_volume_fractions"],
    "keep_observations": ["fluxes"],
    "absolute_paths": True,
}


def _codes(findings, level="ERROR"):
    return {f["check"] for f in findings if f["level"] == level}


# ---- derive ----------------------------------------------------------------------------------

def test_derive_keeps_the_branch_and_drops_the_rest(tmp_path):
    tree, rep = derive_mod.derive(_deck(tmp_path), SPEC)
    root = tree.getroot()
    pt = root.find("./ParameterList[@name='cycle driver']/ParameterList[@name='PK tree']")
    assert [c.get("name") for c in pt.findall("./ParameterList")] == ["water"]
    assert sorted(c.get("name") for c in root.find("./ParameterList[@name='PKs']")) == ["flow", "water"]
    assert sorted(rep["dropped"]["pk_definitions"]) == ["chem", "top"]
    assert rep["dropped"]["evaluators_by_tag"] == ["snow-depth@chem_next"]
    mesh = next(p for p in root.iter("Parameter") if p.get("name") == "file")
    assert mesh.get("value") == str((tmp_path / "mesh.exo").resolve())


@pytest.mark.parametrize("bad", [
    {"pk_tree_root": "nope"},
    {"pk_tree_root": "water", "drop_evaluators": ["misspelled"]},
    {"pk_tree_root": "water", "drop_evaluator_tags": ["no_such_tag"]},
    {"pk_tree_root": "water", "drop_initial_conditions": ["misspelled"]},
    {"pk_tree_root": "water", "keep_observations": ["misspelled"]},
    {"pk_tree_root": "water", "set": {"cycle driver/no such leaf": 1}},
])
def test_a_name_the_deck_does_not_have_is_refused(tmp_path, bad):
    with pytest.raises(derive_mod.SpecError):
        derive_mod.derive(_deck(tmp_path), bad)


def test_an_input_path_that_does_not_resolve_is_refused(tmp_path):
    with pytest.raises(derive_mod.SpecError):
        derive_mod.derive(_deck(tmp_path, mesh="missing.exo"), SPEC)


def test_set_edits_a_leaf_by_address(tmp_path):
    tree, _ = derive_mod.derive(_deck(tmp_path), dict(SPEC, set={"cycle driver/end time": 5.0}))
    v = tree.getroot().find("./ParameterList[@name='cycle driver']/Parameter[@name='end time']")
    assert v.get("value") == "5.0"


# ---- check -----------------------------------------------------------------------------------

def test_a_derived_hydrology_deck_is_clean(tmp_path):
    tree, _ = derive_mod.derive(_deck(tmp_path), SPEC)
    out = tmp_path / "derived" / "d.xml"
    out.parent.mkdir()
    tree.write(out)
    f = check_mod.check(out, None, hydrology_only=True)
    assert _codes(f) == set(), f


def test_the_coupled_source_fails_hydrology_only(tmp_path):
    f = check_mod.check(_deck(tmp_path), None, hydrology_only=True)
    assert "D6" in _codes(f)


def test_an_orphan_pk_definition_is_an_error(tmp_path):
    extra = '<ParameterList name="orphan" type="ParameterList"><Parameter name="PK type" type="string" value="richards flow"/></ParameterList>'
    assert "D2" in _codes(check_mod.check(_deck(tmp_path, extra_pk=extra), None, False))


def test_a_tree_node_without_definition_is_an_error(tmp_path):
    extra = '<ParameterList name="ghost" type="ParameterList"><Parameter name="PK type" type="string" value="richards flow"/></ParameterList>'
    assert "D2" in _codes(check_mod.check(_deck(tmp_path, tree_extra=extra), None, False))


def test_a_missing_input_file_is_an_error(tmp_path):
    assert "D3" in _codes(check_mod.check(_deck(tmp_path, mesh="gone.exo"), None, False))


def test_two_observation_lists_writing_one_file_is_an_error(tmp_path):
    extra = ('<ParameterList name="again" type="ParameterList">'
             '<Parameter name="variable" type="string" value="pH"/>'
             '<Parameter name="observation output filename" type="string" value="pH_O.csv"/>'
             '</ParameterList>')
    assert "D4" in _codes(check_mod.check(_deck(tmp_path, extra_obs=extra), None, False))


def test_an_alias_keyed_to_a_dropped_pk_is_an_error(tmp_path):
    # drop the chem PK but keep its alias: what a hand edit that forgot the aliases leaves
    tree, _ = derive_mod.derive(_deck(tmp_path), {"pk_tree_root": "water"})
    out = tmp_path / "half.xml"
    tree.write(out)
    assert "D7" in _codes(check_mod.check(out, None, False))


# ---- classifier rules ------------------------------------------------------------------------

def test_numerics_and_structure_are_not_calibratable(tmp_path):
    from models.ats.parameter_parser import ATSParameterParser
    recs = ATSParameterParser().parse(_deck(tmp_path))
    by_leaf = {v["leaf"]: v for v in recs.values()}
    # additive-evaluator weight with a name no list carries: judged by the evaluator's type
    assert not by_leaf["canopy-evaporation coefficient"]["calibratable"]
    # an integer index into a field's components
    assert not by_leaf["limiter dof"]["calibratable"]
    # numerical smoothing of the retention curve
    assert not by_leaf["smoothing interval width [saturation]"]["calibratable"]
    # ...while the real soil property next to it stays calibratable
    assert by_leaf["van Genuchten alpha [Pa^-1]"]["calibratable"]


def test_a_region_keyed_function_reports_its_region_not_its_function_type(tmp_path):
    """Amanzi keys a function by region, then by function TYPE: the region is the declared name."""
    from models.ats.parameter_parser import ATSParameterParser
    p = tmp_path / "r.xml"
    p.write_text("""<ParameterList name="main" type="ParameterList">
  <ParameterList name="regions" type="ParameterList">
    <ParameterList name="till" type="ParameterList"/>
  </ParameterList>
  <ParameterList name="state" type="ParameterList">
    <ParameterList name="evaluators" type="ParameterList">
      <ParameterList name="base_porosity" type="ParameterList">
        <Parameter name="evaluator type" type="string" value="independent variable"/>
        <ParameterList name="function" type="ParameterList">
          <ParameterList name="till" type="ParameterList">
            <ParameterList name="function" type="ParameterList">
              <ParameterList name="function-constant" type="ParameterList">
                <Parameter name="value" type="double" value="0.15"/>
              </ParameterList>
            </ParameterList>
          </ParameterList>
        </ParameterList>
      </ParameterList>
    </ParameterList>
  </ParameterList>
</ParameterList>
""")
    rec = ATSParameterParser().parse(p)[
        "state/evaluators/base_porosity/function/till/function/function-constant/value"]
    assert rec["region"] == "till"
    assert rec["calibratable"]
