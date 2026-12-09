"""Regression tests for the ATS parameter classifier (models/ats/parameter_parser._classify).

visibility: public

WHY THIS FILE EXISTS. The classifier is a keyword map, and it fails in BOTH directions: too
narrow silently DROPS real physics, too broad silently SWEEPS IN numerics. Both failures are
invisible at parse time -- the parser returns a clean record either way -- and only surface as
a parameter mysteriously absent from a Morris design, or as a solver tolerance being sampled as
though it were a soil property.

The concrete miss these tests guard against: Jan et al. (2020) vary the desiccated-zone
thickness more than any other parameter, and their decks nest it under
`state/field evaluators/snow-source_sink/` rather than under a WRM block, where no rule reached it,
so it was classified `calibratable=False`. A rule must reach a knob wherever a deck nests it. The
account is in dev log `20260804b_ATS_Parameter_Classifier_Fixed_And_Guarded` on the retired branch
`A2MC-adapter-kit-ATS`, and the port that brought these tests here is
`memory/dev_logs_adapterkit/20261105b_ATS_Source_Cloned_At_1_6_0_And_Branch_Code_Ported.md`.

Each assertion below names the ATS source that justifies it, so a future reader can re-verify
the claim rather than trust the test.

Run:  a2mc_env/bin/python -m pytest tests/test_ats_parameter_classifier.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from models.ats.parameter_parser import (  # noqa: E402
    _CATEGORY_RULES,
    _DELIBERATELY_UNCATEGORISED_SEE_NOTE,
    _PHYSICAL_CATEGORIES,
    _classify,
)
from models.ats.spec import ATS_SPEC  # noqa: E402


# ---------------------------------------------------------------------------
# Physical knobs that MUST classify (too-narrow failure mode)
# ---------------------------------------------------------------------------

# (path, leaf, expected_category, source justification)
MUST_CLASSIFY = [
    # The Jan et al. (2020) d_l knob, in the location THEIR decks use -- not a WRM block.
    # soil_resistance_sakagucki_zeng_model.hh:70 reads it with default 0.1;
    # evaporation_downregulation_evaluator.cc:11 "Downregulates bare soil evaporation
    # through a dessicated zone via soil resistance".
    (["state", "field evaluators", "snow-source_sink"],
     "dessicated zone thickness [m]", "evapotranspiration"),
    # ... and in a WRM-adjacent location, where ATS also documents it
    # (wrm_evaluator.hh:79, rel_perm_evaluator.hh:94). Same physics, so same category.
    (["PKs", "flow", "water retention evaluator", "WRM parameters", "peat"],
     "dessicated zone thickness [m]", "evapotranspiration"),
    # LandCover SEB properties, LandCover.cc:85-88, readPositiveLandCoverParameter().
    (["state", "evaluators", "surface-albedos", "land cover types", "peat"],
     "roughness length of bare ground [m]", "radiation"),
    (["state", "evaluators", "surface-albedos", "land cover types", "peat"],
     "roughness length of snow [m]", "radiation"),
    (["state", "evaluators", "surface-albedos", "land cover types", "peat"],
     "water transition depth [m]", "radiation"),
    # Degree-day melt factor, snow_meltrate_evaluator.cc:22 (default 2.74).
    (["state", "evaluators", "snow-melt"], "snow melt rate [mm day^-1 C^-1]", "snow"),
]


@pytest.mark.parametrize("path,leaf,expected", MUST_CLASSIFY)
def test_physical_knob_is_classified(path, leaf, expected):
    """A real physical knob must land in a physical category, hence be calibratable."""
    got = _classify(path, leaf)
    assert got == expected, f"{leaf!r} under {'/'.join(path)} -> {got!r}, expected {expected!r}"
    assert got in _PHYSICAL_CATEGORIES, f"{got!r} is not a calibratable category"


def test_desiccated_zone_is_category_stable_across_deck_layouts():
    """The SAME physical knob must not change category with where a deck happens to nest it.

    This is the ordering guard. `_CATEGORY_RULES` is first-hit-wins on the joined path+leaf,
    and ATS documents this leaf inside WRM-adjacent evaluators, so if the rule is placed after
    the water_retention rules the `wrm` keyword claims it. Measured before the fix: 11
    occurrences classified `water_retention` and 8 `evapotranspiration` across 58 real decks --
    one knob, two categories, decided by deck layout rather than physics.
    """
    under_seb = _classify(["state", "field evaluators", "snow-source_sink"],
                          "dessicated zone thickness [m]")
    under_wrm = _classify(["PKs", "flow", "water retention evaluator", "WRM parameters", "moss"],
                          "dessicated zone thickness [m]")
    assert under_seb == under_wrm == "evapotranspiration", (
        f"category depends on deck layout: SEB->{under_seb!r}, WRM->{under_wrm!r}. "
        "The 'dessicated zone thickness' rule must precede the water_retention rules."
    )


def test_desiccated_rule_precedes_water_retention_rules():
    """Pin the ordering directly, so a re-sort of the rule table fails loudly here."""
    keywords = [kw for kw, _ in _CATEGORY_RULES]
    assert "dessicated zone thickness" in keywords, "the d_l rule has been removed"
    first_wrm = min(keywords.index(k) for k in ("van genuchten", "wrm") if k in keywords)
    assert keywords.index("dessicated zone thickness") < first_wrm, (
        "ordering broken: the water_retention rules now precede 'dessicated zone thickness', "
        "which makes its category depend on deck layout"
    )


# ---------------------------------------------------------------------------
# Non-physical leaves that MUST NOT classify (too-broad failure mode)
# ---------------------------------------------------------------------------

MUST_NOT_CLASSIFY = [
    # mpc_delegate_ewc.hh:57 -- width of the cusp in the EWC predictor. Solver globalization,
    # despite reading like a freezing-curve term.
    (["PKs", "flow and energy", "ewc delegate"], "freeze-thaw cusp width [K]"),
    # activelayer_average_temp_evaluator.hh:18 / thaw_depth_evaluator.cc:41 -- smoothing for a
    # DIAGNOSTIC. Changes the reported thaw depth, not the simulated state.
    (["state", "evaluators", "thaw_depth"], "transition width [K]"),
    # bgc_simple.cc:61-62 -- site and measurement geometry, not tunable properties.
    (["PKs", "BGC"], "latitude [degrees]"),
    (["PKs", "BGC"], "wind speed reference height [m]"),
    # Solver conditioning, richards.hh:44-47.
    (["PKs", "subsurface flow"], "permeability rescaling"),
]


@pytest.mark.parametrize("path,leaf", MUST_NOT_CLASSIFY)
def test_non_physical_leaf_is_not_calibratable(path, leaf):
    """Numerics, diagnostics and site geometry must not be sampled as physical knobs.

    `permeability rescaling` is the sharp one: it DOES classify (the `permeability` keyword hits)
    and is excluded downstream by `_NON_PHYSICAL_LEAVES` instead. So the assertion is on the
    calibratable outcome, not on the category being empty.
    """
    from models.ats.parameter_parser import _NON_PHYSICAL_LEAVES

    category = _classify(path, leaf)
    calibratable = (category in _PHYSICAL_CATEGORIES) and (leaf.lower() not in _NON_PHYSICAL_LEAVES)
    assert not calibratable, (
        f"{leaf!r} classified {category!r} and would be sampled as a physical parameter"
    )


def test_deliberately_uncategorised_note_stays_true():
    """The explanatory note must not drift from behaviour.

    `_DELIBERATELY_UNCATEGORISED_SEE_NOTE` documents leaves that are excluded *only* because no
    rule matches them. If a future broad rule ("width", "transition", "height") starts matching
    one, the note becomes a lie and this fails.
    """
    for fragment in _DELIBERATELY_UNCATEGORISED_SEE_NOTE:
        category = _classify([], fragment)
        assert category == "", (
            f"{fragment!r} now classifies as {category!r}; a new rule has swept in a leaf the "
            "note claims is deliberately uncategorised. Update the note or narrow the rule."
        )


def test_every_rule_targets_a_declared_category():
    """A rule pointing at a category the spec does not declare would be silently unusable."""
    undeclared = sorted({c for _, c in _CATEGORY_RULES if c not in ATS_SPEC.param_categories})
    assert not undeclared, f"rules target categories absent from ATS_SPEC: {undeclared}"


def test_physical_categories_are_all_declared():
    undeclared = sorted(_PHYSICAL_CATEGORIES - set(ATS_SPEC.param_categories))
    assert not undeclared, f"_PHYSICAL_CATEGORIES not in ATS_SPEC: {undeclared}"
