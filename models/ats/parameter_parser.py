"""ATS parameter parser — reads a Trilinos/Teuchos ParameterList XML input deck.

ATS has NO single parameter file. Calibration knobs are ``<Parameter>`` leaves
scattered across a nested ``<ParameterList>`` XML deck (the "Amanzi spec"). A knob
is therefore addressed by its **full ParameterList path**, not a bare name — the same
physical parameter (e.g. van Genuchten alpha) recurs once per mesh region/material.

This parser flattens a deck into a uniform dict of records keyed on that path address:

    {
        "state/evaluators/permeability/value": {
            "name": "state/evaluators/permeability/value",   # the address (unique key)
            "leaf": "value",                                 # the <Parameter> name
            "path": ["state", "evaluators", "permeability"], # ancestor ParameterList names
            "default": 2e-13,
            "dimensions": [],                                # scalar; region name if region-keyed
            "units": "m^2",
            "long_name": "permeability",
            "category": "permeability",                      # from spec.param_categories
            "xml_type": "double",
            "region": "permeability",                        # nearest region/block ancestor
            "calibratable": True,                            # numeric + physical category
        },
        ...
    }

Units are parsed from the ``[...]`` in the leaf name (e.g. ``alpha [Pa^-1]``) or from a
sibling ``units`` Parameter. Only numeric leaves (``double`` / ``int``) become records.

The address helpers (:func:`iter_parameters`, :func:`format_address`,
:func:`set_parameter_values`) are shared with ``backend.write_parameter_file`` so parse
and write use one addressing scheme.

Contract: no-arg ``__init__`` + ``parse(file_path)`` (adapter-kit Footgun 1).
Grounded in real decks under ``models/ats/tests/fixtures/`` (COMPASS oakharbor_*,
ats-demos priestley_taylor) and the wiki at ``docs/ats-knowledge-base/``.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

# Teuchos numeric scalar types we treat as calibratable knobs.
_NUMERIC_TYPES = {"double", "float", "int"}
_UNIT_RE = re.compile(r"\[([^\]]+)\]")

# Keyword -> category. Ordered; first hit on the joined path+leaf wins.
_CATEGORY_RULES: Tuple[Tuple[str, str], ...] = (
    # --- MUST STAY FIRST: bare-soil evaporation resistance (2026-08-04) ---
    # ATS spells it "dessicated" (sic); match the deck's spelling, not the dictionary's.
    # "Downregulates bare soil evaporation through a dessicated zone via soil resistance"
    # -- evaporation_downregulation_evaluator.cc:11; read at
    # soil_resistance_sakagucki_zeng_model.hh:70 as get<double>("dessicated zone thickness [m]", 0.1).
    #
    # THIS IS THE KNOB Jan et al. (2020) VARY MOST (their d_l, tested 5/10/20 cm), and it was
    # silently NON-CALIBRATABLE: in their decks it sits under
    # state/field evaluators/snow-source_sink/, which no rule reached.
    #
    # ORDERING IS LOAD-BEARING, and measured rather than assumed. This rule must precede the
    # water_retention rules below. ATS documents the same leaf inside WRM-adjacent evaluators
    # (wrm_evaluator.hh:79, rel_perm_evaluator.hh:94/144, rel_perm_sutraice_evaluator.hh:97,
    # rel_perm_frzBC_evaluator.hh:117), so on a first-hit-wins scan the "wrm" rule would claim
    # it wherever a deck nests it there. Placed after, it split 11x water_retention / 8x
    # evapotranspiration across the 58 real decks -- one physical knob, two categories,
    # depending only on deck layout. It is bare-soil evaporation physics wherever it appears.
    ("dessicated zone thickness", "evapotranspiration"),
    ("van genuchten", "water_retention"),
    ("brooks-corey", "water_retention"),
    ("brooks corey", "water_retention"),
    ("wrm", "water_retention"),
    ("residual saturation", "water_retention"),
    ("residual sat", "water_retention"),
    ("permeability", "permeability"),
    ("porosity", "porosity"),
    ("compressibility", "porosity"),
    ("manning", "surface_flow"),
    ("overland conductivity", "surface_flow"),
    ("priestley", "evapotranspiration"),
    ("rooting depth", "evapotranspiration"),
    ("transpiration", "evapotranspiration"),
    ("evapo", "evapotranspiration"),
    # --- surface energy balance (2026-08-01) ---
    # These drive net radiation, which is the forcing Priestley-Taylor PET consumes, so they are
    # the surface HEAT-TRANSFER knobs even in an isothermal flow deck. All are first-class
    # LandCover properties (src/.../land_cover/LandCover.cc:78-84); albedo and emissivity are read
    # via readZeroOneLandCoverParameter(), i.e. source itself bounds them to [0,1].
    ("albedo", "radiation"),
    ("emissivity", "radiation"),
    ("beer's law", "radiation"),
    ("beers law", "radiation"),
    ("extinction coefficient", "radiation"),
    # --- surface energy balance, non-radiative terms (2026-08-04) ---
    # Same LandCover constructor block as albedo/emissivity above (LandCover.cc:85-88), all read
    # via readPositiveLandCoverParameter(). They are SEB properties rather than radiative ones,
    # which is why the `radiation` category's label is "Surface energy balance".
    #   roughness length {bare ground, snow, snow-covered ground} -- aerodynamic roughness; sets
    #     turbulent sensible/latent exchange (surf.roughness, seb_twocomponent_evaluator.cc:289).
    #   water transition depth -- the ponded-water analogue of "snow transition depth"; sets the
    #     land/water partition of the surface, factor = 1 - min(1, ponded_depth/water_transition_depth)
    #     (seb_physics_funcs.cc:505, seb_twocomponent_evaluator.cc:277-282).
    ("roughness length", "radiation"),
    ("water transition depth", "radiation"),
    # --- plant hydraulics / water uptake (2026-08-01) ---
    # The plant-side water FLOW path: rooting profile shape sets which layers supply uptake, and
    # the capillary-pressure thresholds set stomatal closure and xylem failure.
    # LandCover.cc:62-68, read via readPositiveLandCoverParameter().
    ("rooting profile", "plant_hydraulics"),
    ("xylem", "plant_hydraulics"),
    ("stomata", "plant_hydraulics"),
    # --- snow (2026-08-01) --- LandCover.cc:85
    # Match SPECIFIC snow-physics leaves, never a bare "snow" substring. A bare rule matched the
    # whole "snow distribution" PK subtree in the coupled flow-energy deck: 29 hits of which
    # exactly ONE was physics, the other 28 being time-integrator, timestep-controller and AMG
    # preconditioner settings (cycle applications, smoother sweeps, strong threshold). A keyword
    # map fails in BOTH directions -- too narrow drops real physics (see radiation above), too
    # broad sweeps in numerics -- so every rule here is a specific leaf, not a subtree keyword.
    ("snow transition", "snow"),
    ("snow-ground transitional depth", "snow"),
    # Degree-day melt factor, snow_meltrate_evaluator.cc:22 -- get<double>("snow melt rate
    # [mm day^-1 C^-1]", 2.74). A genuine, classically-tuned snow knob (2026-08-04).
    # NOTE the near-miss neighbour "snow-melt coefficient" is NOT this: it is an
    # AdditiveEvaluator weight, listed under _NON_PHYSICAL_LEAVES with the other coefficients.
    ("snow melt rate", "snow"),
    # --- phenology (2026-08-01) ---
    ("leaf on time", "phenology"),
    ("leaf off time", "phenology"),
    ("thermal conduct", "thermal"),
    # Subsurface energy: heat capacity is read by the IEM evaluators
    # (src/pks/energy/constitutive_relations/internal_energy/iem_linear.cc:42-51, four unit
    # variants). Verified against the coupled SEB+permafrost deck
    # docs/tutorial/session5-sampling/test7-v_fwd.xml, where 4 heat-capacity entries were
    # previously landing UNCATEGORIZED while the 13 thermal-conductivity entries classified fine.
    ("heat capacity", "thermal"),
    ("latent heat", "thermal"),
    ("unsaturated alpha", "thermal"),
    # Wet-dry TC variant (thermal_conductivity_threephase_wetdry.cc:101-103)
    ("thermal conductivity, dry", "thermal"),
    ("thermal conductivity, saturated", "thermal"),
    ("saturated beta frozen", "thermal"),
    # --- soil freezing / phase change (2026-08-01) ---
    # The soil freezing characteristic: ice-water capillary pressure via the generalized
    # Clausius-Clapeyron relation (src/pks/flow/constitutive_relations/wrm/pc_ice_water.cc:106-115)
    # and the frozen-soil relative-permeability drag term
    # (rel_perm_sutraice_evaluator.cc:103-104). Together these set unfrozen water content vs
    # temperature and how much water still moves once ice is present. Applies to ANY freezing
    # soil -- seasonal frost, frozen-ground hydrology, cold-region infiltration -- with
    # permafrost as one application, not the defining case.
    ("interfacial tension", "freezing_curve"),
    ("smoothing width [k]", "freezing_curve"),
    ("reference temperature", "freezing_curve"),
    ("drag term of kr", "freezing_curve"),
    ("minimum rel perm cutoff", "freezing_curve"),
    ("unfrozen rel perm cutoff", "freezing_curve"),
    # --- initial state (2026-08-01, PI directive) ---
    # Initial water-table depth. A spinup/initial-condition knob rather than a material property,
    # but a legitimate calibration target: in a run too short to equilibrate, the starting water
    # table persists and biases storage and baseflow throughout.
    ("hydrostatic head", "initial_state"),
    ("density", "fluid_property"),
    ("viscosity", "fluid_property"),
    ("molar mass", "fluid_property"),
)

# Physical categories that are legitimate calibration knobs (vs solver/IO/numeric control).
#
# NOTE: "fluid_property" is deliberately NOT here. Density/viscosity/molar-mass entries are
# still CATEGORIZED as fluid_property (useful metadata) but are not calibratable, verified in
# source rather than inferred from their names:
#   - ATS's own spec doc calls these "A constant molar and mass density of water, independent
#     of temperature or concentration, but related to each other by a molar mass of water"
#     (src/constitutive_relations/eos/eos_constant.hh). Decks set them via Amanzi's
#     "independent variable constant" evaluator at the physical constants of water
#     (1000.0 kg m^-3, 8.9e-4 Pa s).
#   - mass and molar density are ALGEBRAICALLY COUPLED through the molar mass
#     (1000.0 / 0.0180153 = 55508.37343813, exactly the value decks carry), so sampling them
#     as independent Morris columns would produce internally inconsistent states, not merely
#     unphysical ones.
#   - the one genuinely tunable fluid-adjacent knob, pore compressibility [Pa^-1], is already
#     categorized under "porosity", so excluding fluid_property loses no calibratable knob.
_PHYSICAL_CATEGORIES = {
    "water_retention", "permeability", "porosity",
    "surface_flow", "evapotranspiration", "thermal",
    "radiation", "plant_hydraulics", "snow", "phenology",
    "freezing_curve", "initial_state",
}

# Individual addresses that land in a physical category by name, but are NOT physical properties.
# Each verified in ATS source (paths relative to the pinned anchor worktree). Sampling any of
# these perturbs numerics or the mass-balance structure, not a property -- Morris would then
# attribute the effect to the category it sits in (e.g. "permeability sensitivity").
_NON_PHYSICAL_LEAVES = {
    # Solver conditioning: "rescales both the relative and absolute permeabilities to avoid
    # multiplying small numbers (absolute permeability) by a large number (rho/mu)"
    # -- src/pks/flow/richards.hh:44-47. Deck 1e7, the documented default.
    "permeability rescaling",
    # Linear weights in an "additive evaluator" sum: "DEPENDENCY coefficient [double] 1.0 -- A
    # multiple for each dependency in the sum" -- src/constitutive_relations/generic_evaluators/
    # AdditiveEvaluator.hh:19. Deck -1.0, i.e. the SIGN making ET a sink on the water source;
    # perturbing it violates mass balance rather than calibrating anything.
    "transpiration coefficient",
    "surface-evaporation coefficient",
    "surface-surface_subsurface_flux coefficient",
    # Same AdditiveEvaluator weights, seen in the workshop + regression decks (2026-08-04).
    # "snow-melt coefficient" is a deliberate near-miss for the new "snow melt rate" rule above:
    # a weight in a sum, not the degree-day melt factor.
    "snow-melt coefficient",
    "ponded_depth coefficient",
    "surface-ponded_depth coefficient",
    "depression_depth coefficient",
    # Standard atmosphere (101325.0 Pa), a physical constant like the fluid properties above --
    # it is the datum pressures are measured against, not a tunable property.
    "atmospheric_pressure",
}

# Category is right, but the leaf is a PHASE CONSTANT or a numerical floor, not a soil property.
# Verified against the coupled SEB+permafrost deck test7-v_fwd.xml, where these repeat per
# material region (peat, upper mineral) -- so leaving them in would add 3 unphysical knobs PER
# REGION. Thermal conductivities of ice / liquid water / gas are properties of the phases
# (2.27742 / 0.5611 / 0.024 W m^-1 K^-1 in that deck, the standard values); only the SOIL
# conductivity and the Kersten-number alphas are genuine calibration knobs.
_CONSTANT_LEAF_SUBSTRINGS = (
    "thermal conductivity of ice",
    "thermal conductivity of liquid",
    "thermal conductivity of gas",
    "minimum thermal conductivity",   # 1e-15 numerical floor
    # Latent heat of fusion of water (3.34e5 J kg^-1, pc_ice_water.cc:115 / iem_linear.cc:57) --
    # a physical constant, not a soil property.
    "latent heat",
    "epsilon [-]",                    # 1e-10 regularization in both TC models
    # Numerical smoothing, not soil or surface properties:
    #   van Genuchten "smoothing interval width [saturation]" (default 0.0) smooths the retention
    #   curve near saturation -- src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.hh:34;
    #   "slope regularization epsilon" regularizes the upwinded overland slope --
    #   src/operators/upwinding/UpwindFluxFactory.cc:70 (default 1e-2).
    "smoothing interval width",
    "slope regularization epsilon",
)

# Leaves whose deck value is a SENTINEL meaning "unused / computed", not a physical setting.
# leaf on/off time are -1.0 in these decks; LandCover phenology falls back to a computed
# threshold when they are negative, so sampling them would silently switch the model into
# prescribed-phenology mode -- a structural change, not a calibration.
_SENTINEL_LEAVES = {
    "leaf on time [doy]",
    "leaf off time [doy]",
}

# Ancestor list names that mark a region/material block boundary (for multiplicity).
_REGION_PARENTS = {"wrm parameters", "model parameters", "water retention model parameters"}


# Leaves that LOOK physical and are deliberately left UNCATEGORISED (hence non-calibratable).
# No code reads this set — it exists so the next reader does not "fix" a gap that is not one.
# Each checked in the anchor source on 2026-08-04, prompted by a sweep over 58 real decks
# (Jan et al. 2020 x7, workshop x6, regression suite 04/05/08):
#
#   "freeze-thaw cusp width [K]"      mpc_delegate_ewc.hh:57 — width of the cusp in the EWC
#                                     predictor/globalization. SOLVER machinery, not a soil
#                                     property, despite reading like a freezing-curve term.
#   "transition width [K]"            activelayer_average_temp_evaluator.hh:18 /
#                                     thaw_depth_evaluator.cc:41 — smoothing for a DIAGNOSTIC
#                                     (thaw depth, active-layer mean T). Changes the reported
#                                     number, not the simulated state.
#   "latitude [degrees]"              bgc_simple.cc:61 — site geometry.
#   "wind speed reference height [m]" bgc_simple.cc:62 — measurement geometry (default 2.0 m).
#   "heat of fusion of water [J/kg]"  a phase constant, like the thermal conductivities of
#                                     ice/liquid/gas already in _CONSTANT_LEAF_SUBSTRINGS.
#
# They currently fall through _CATEGORY_RULES and are excluded by that alone. The risk this
# note guards against is a later BROAD rule ("width", "transition", "height") sweeping them in —
# which is the same failure the bare-"snow" rule caused, recorded above.
_DELIBERATELY_UNCATEGORISED_SEE_NOTE = (
    "freeze-thaw cusp width",
    "transition width [k]",
    "latitude [degrees]",
    "wind speed reference height",
    "heat of fusion of water",
)


def _is_additive_weight(path: List[str], leaf: str, evaluator_type: Dict[str, str]) -> bool:
    """True for a "<dependency> coefficient" weight of an additive evaluator, whatever its name.

    AdditiveEvaluator reads one "<dependency> coefficient" per summed term
    (src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:33-38): a weight, usually
    the sign that makes a flux a sink, never a property. Judged by the evaluator's TYPE, so a deck
    whose additive evaluators sum terms _NON_PHYSICAL_LEAVES does not list is still covered.
    """
    return (leaf.endswith(" coefficient") and len(path) == 3 and path[:2] == ["state", "evaluators"]
            and evaluator_type.get(path[2]) == "additive evaluator")


def _classify(path: List[str], leaf: str) -> str:
    """Infer a category from the address text; '' if nothing physical matched."""
    hay = " ".join(path + [leaf]).lower()
    for kw, cat in _CATEGORY_RULES:
        if kw in hay:
            return cat
    return ""


def _units_for(leaf: str, siblings_units: str) -> str:
    m = _UNIT_RE.search(leaf)
    if m:
        return m.group(1).strip()
    return siblings_units


def iter_parameters(root: ET.Element) -> Iterator[Tuple[List[str], ET.Element]]:
    """Yield ``(path, parameter_element)`` for every ``<Parameter>`` leaf.

    ``path`` is the list of ancestor ``<ParameterList>`` names (the root list's own
    name — usually "Main" — is dropped so addresses start at the first real section).
    Shared by parse() and the backend writer.
    """

    def _walk(elem: ET.Element, path: List[str]) -> Iterator[Tuple[List[str], ET.Element]]:
        for child in elem:
            tag = child.tag.rsplit("}", 1)[-1]  # strip any XML namespace
            name = child.get("name", "")
            if tag == "Parameter":
                yield path, child
            elif tag == "ParameterList":
                yield from _walk(child, path + [name])

    # Drop the root list's own name from the path.
    root_tag = root.tag.rsplit("}", 1)[-1]
    if root_tag == "ParameterList":
        yield from _walk(root, [])
    else:
        yield from _walk(root, [])


def format_address(path: List[str], leaf: str) -> str:
    """Canonical, human-readable, unique knob address: ``a/b/c/leaf``."""
    return "/".join([*path, leaf])


# Evaluator settings whose leaf is the same word in every evaluator that has it; the parameter is
# the evaluator's setting, so its name carries the evaluator (`snow-temperature shift`).
_GENERIC_EVALUATOR_LEAVES = {"coefficient", "shift", "constant shift", "y0", "limiter dof",
                             "limiter number of dofs"}


def strip_units(leaf: str) -> str:
    """A leaf without its bracketed unit: ``van Genuchten alpha [Pa^-1]`` -> ``van Genuchten alpha``."""
    return _UNIT_RE.sub("", leaf).strip()


def parameter_name(path: List[str], leaf: str) -> str:
    """The PARAMETER an address is one instance of: the name the knowledge graph keys it by.

    The same physical parameter recurs once per region (a van Genuchten alpha per material layer),
    and what is known about it is true of every instance, so the graph holds one node per parameter
    and lists the addresses on it. The name is the leaf without its bracketed unit, which the record
    and the graph node carry in their own `units` field. For an evaluator's constant value, Amanzi
    spells the address ``state/evaluators/<field>/.../value`` (region-keyed or not), and ``value``
    names nothing, so the parameter is the evaluator's field (``base_porosity``, ``permeability``).
    """
    if leaf == "value" and "evaluators" in path[:-1]:
        return path[path.index("evaluators") + 1]
    # A leaf that names nothing on its own is qualified by what owns it, so two different
    # parameters never share a name: a PK's or a field's initial condition, a boundary
    # condition's value, a generic evaluator setting, a preconditioner's tolerance.
    if leaf == "value" and "initial conditions" in path:
        owner = path[path.index("initial conditions") - 1] if path[0] == "PKs" else path[-1]
        return f"{owner} initial condition"
    if leaf == "value" and "boundary conditions" in path:
        i = path.index("boundary conditions")
        return f"{path[i - 1]} {path[i + 1]}"
    if leaf in _GENERIC_EVALUATOR_LEAVES and "evaluators" in path[:-1]:
        return f"{path[path.index('evaluators') + 1]} {leaf}"
    if leaf == "tolerance" and "inverse" in path:
        return f"{path[-1].replace(' parameters', '')} tolerance"
    return strip_units(leaf)


def address_parameter_name(address: str) -> str:
    """:func:`parameter_name` for an address string (``a/b/c/leaf``)."""
    parts = address.split("/")
    return parameter_name(parts[:-1], parts[-1])


class ATSParameterParser:
    """Parses an ATS ParameterList XML deck into a uniform dict of records."""

    def parse(self, param_file: Path) -> Dict[str, Dict[str, Any]]:
        param_file = Path(param_file)
        tree = ET.parse(param_file)
        root = tree.getroot()

        # First pass: collect, per ParameterList path, a 'units' sibling if present,
        # so a value/leaf without a bracketed unit can borrow its list's units param.
        units_by_path: Dict[Tuple[str, ...], str] = {}
        for path, p in iter_parameters(root):
            if p.get("name") == "units":
                units_by_path[tuple(path)] = (p.get("value") or "").strip()

        # The deck's declared region names. A parameter's region is the deepest name on its path
        # that the deck declares as a region: that covers WRM blocks ("WRM parameters/till") and
        # Amanzi region-keyed functions ("base_porosity/function/till/function/function-constant"),
        # whose last list is the function's TYPE, not a region.
        regions_pl = root.find("./ParameterList[@name='regions']")
        declared_regions = ({c.get("name") for c in regions_pl.findall("./ParameterList")}
                            if regions_pl is not None else set())

        # Each state evaluator's type, so a leaf can be judged by the evaluator it belongs to.
        evaluator_type: Dict[str, str] = {}
        for path, p in iter_parameters(root):
            if (len(path) == 3 and path[:2] == ["state", "evaluators"]
                    and p.get("name") == "evaluator type"):
                evaluator_type[path[2]] = (p.get("value") or "").strip()

        records: Dict[str, Dict[str, Any]] = {}
        for path, p in iter_parameters(root):
            xml_type = (p.get("type") or "").strip()
            if xml_type not in _NUMERIC_TYPES:
                continue
            leaf = p.get("name", "")
            raw_val = (p.get("value") or "").strip()
            try:
                default: Any = int(raw_val) if xml_type == "int" else float(raw_val)
            except ValueError:
                continue  # not a plain scalar (skip)

            address = format_address(path, leaf)
            category = _classify(path, leaf)
            region = path[-1] if path else ""
            # If the parent block is a region container, the region is the immediate parent.
            dims: List[str] = []
            if len(path) >= 2 and path[-2].lower() in _REGION_PARENTS:
                region = path[-1]
                dims = [region]
            hit = next((n for n in reversed(path) if n in declared_regions), None)
            if hit is not None:
                region = hit
                dims = [hit]

            records[address] = {
                "name": address,
                "leaf": leaf,
                "parameter": parameter_name(path, leaf),
                "path": list(path),
                "default": default,
                "dimensions": dims,
                "units": _units_for(leaf, units_by_path.get(tuple(path), "")),
                "long_name": leaf,
                "category": category,
                "xml_type": xml_type,
                "region": region,
                "calibratable": (category in _PHYSICAL_CATEGORIES
                                 # an integer is a count, an index or a switch, never a
                                 # property: "limiter number of dofs" / "limiter dof" pick a
                                 # component of a field (pet_priestley_taylor_evaluator.cc:104-105)
                                 and xml_type != "int"
                                 and not _is_additive_weight(path, leaf, evaluator_type)
                                 and leaf not in _NON_PHYSICAL_LEAVES
                                 and leaf not in _SENTINEL_LEAVES
                                 and not any(s in leaf.lower()
                                             for s in _CONSTANT_LEAF_SUBSTRINGS)),
            }
        return records

    def calibration_parameters(self, param_file: Path) -> Dict[str, Dict[str, Any]]:
        """Convenience: only the physical (calibratable) knobs."""
        return {k: v for k, v in self.parse(param_file).items() if v["calibratable"]}


def set_parameter_values(root: ET.Element, modifications: Dict[str, Any]) -> List[str]:
    """Set ``<Parameter value=...>`` in-place for each address→value in ``modifications``.

    Returns the list of addresses that were NOT found (so the caller can fail loud).
    Shared with :meth:`ATSParameterParser.parse` via the same addressing scheme.
    """
    index: Dict[str, ET.Element] = {}
    for path, p in iter_parameters(root):
        index[format_address(path, p.get("name", ""))] = p

    missing: List[str] = []
    for address, new_value in modifications.items():
        elem = index.get(address)
        if elem is None:
            missing.append(address)
            continue
        # float() first: a NumPy scalar is a float subclass whose repr is `np.float64(0.8)`, and
        # a sampled matrix hands this function NumPy scalars.
        elem.set("value", repr(float(new_value)) if isinstance(new_value, float) else str(new_value))
    return missing
