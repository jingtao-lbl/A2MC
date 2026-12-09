"""DVM-DOS-TEM ModelSpec: what the model is, as A2MC's shared code needs to know it.

Every field is from the source at commit a0d37bcb and the model's own sample run; the seven
questions behind them are answered in README.md beside this file.
"""

from __future__ import annotations

from ..base import ModelSpec
from .output_parser import DvmdostemOutputParser
from .parameter_parser import DvmdostemParameterParser
from .version import DvmdostemBumpTierClassifier, DvmdostemMilestoneMetadata, DvmdostemVersionDetector


DVMDOSTEM_SPEC = ModelSpec(
    # ---- Identity ----
    name="dvmdostem",
    display_name="DVM-DOS-TEM",

    # ---- Parameter names: the label at the end of a data line, as written (cmax, cfall(0), kdcrawc) ----
    param_name_regex=r"^[A-Za-z][\w().\[\]\-]*$",   # cmax, cfall(0), frprod[0], tcsolid(m)
    param_categories={
        "calibration_bgc": "Calibration parameters of the carbon and nitrogen cycle (cmt_calparbgc.txt)",
        "vegetation_bgc": "Vegetation carbon and nitrogen (cmt_bgcvegetation.txt)",
        "soil_bgc": "Soil carbon and nitrogen (cmt_bgcsoil.txt)",
        "vegetation_structure": "Vegetation structure and phenology (cmt_dimvegetation.txt)",
        "ground_structure": "Moss, organic and mineral soil layers (cmt_dimground.txt)",
        "canopy_environment": "Canopy energy and water (cmt_envcanopy.txt)",
        "ground_environment": "Snow and soil physics (cmt_envground.txt)",
        "fire": "Fire (cmt_firepar.txt)",
    },

    # ---- Output names: the Name column of config/output_spec.csv (GPP, VEGC, TLAYER) ----
    output_name_regex=r"^[A-Z][A-Z0-9]*$",
    output_categories={
        "carbon_flux": "Carbon fluxes", "carbon_pool": "Carbon pools", "nitrogen": "Nitrogen",
        "water": "Water", "thermal": "Soil temperature and permafrost", "structure": "Structure",
        "fire": "Fire", "forcing": "Driving data",
    },
    key_external_outputs=(),

    # ---- Grouping: the community type picks the block; within it the axis is the plant type ----
    grouping_axis="pft",
    grouping_axis_dim_name="pft",
    default_groups=(),

    mechanism_keyword_map={},          # filled with the curated seed (onboard-model step 7)

    domain_summary=(
        "DVM-DOS-TEM (the Dynamic Vegetation, Dynamic Organic Soil Terrestrial Ecosystem Model) is a "
        "process-based model of carbon and nitrogen cycling in high-latitude ecosystems. A pixel is one "
        "community type (CMT) made of up to ten plant functional types, each with leaf, stem and root "
        "compartments, over moss, organic and mineral soil layers whose thickness changes with carbon "
        "stocks, with soil thermal and hydrological dynamics, permafrost and fire. It is calibrated per "
        "community type against vegetation and soil carbon and nitrogen stocks and fluxes, by running to "
        "equilibrium on a single pixel."
    ),

    # ---- Validator dispatch ----
    parameter_parser_class=DvmdostemParameterParser,
    output_parser_class=DvmdostemOutputParser,
    # The model is C++ with its own Python tools (pyddt/, scripts/), which the wiki also cites.
    source_extensions=(".cpp", ".h", ".py"),
    routine_decl_patterns=(
        r"^\s*(?:[A-Za-z_][\w:<>,\*&\s]*?\s+)?(?:\w+::)?(\w+)\s*\([^;{]*\)\s*(?:const)?\s*\{",
        # A member definition, whatever precedes or follows it on other lines: the pattern above
        # spans lines, so one match can swallow the definition that follows it.
        r"^[ \t]*(?:[\w:<>,\*&]+[ \t]+)*\w+::~?(\w+)[ \t]*\(",
        # A declaration in a header: `void assignCarbonLayer2BdMonthly();`
        r"^[ \t]*(?:virtual[ \t]+|static[ \t]+|inline[ \t]+)*[\w:<>,\*&]+[ \t\*&]+(\w+)[ \t]*\([^;{()]*\)[ \t]*(?:const)?[ \t]*;",
        # A Python function of the model's own tools.
        r"^[ \t]*def[ \t]+(\w+)[ \t]*\(",
    ),
    # Not followed by a word character, so a struct member (`d_soid.hcond`) is not read as a file.
    module_file_pattern=r"[\w-]+\.(?:cpp|h|py)(?!\w)",

    # ---- Names the wiki legitimately uses that the model's source does not declare ----
    external_symbol_names=(
        "asInt", "asString", "asBool", "asDouble",     # jsoncpp accessors on the parsed config
        "system",                                       # the C library call
    ),
    external_module_patterns=(
        r"^File\.(?:cpp|h|py)$",     # the wiki's own placeholder in "cited as (src/File.cpp:NNN)"
        r"^_Bgc\.cpp$",              # `Soil\_Bgc.cpp` inside a LaTeX formula
        r"^Soil_bgc\.cpp$",          # quoted from a source comment that misspells Soil_Bgc.cpp
        # Files the model's own mads_calibration/README.md and equilibrium_check.py name and the
        # repository does not hold at this commit; the wiki names them to say so.
        r"^TEM\.py$", r"^post_run\.py$", r"^run_mads_sensitivity\.py$",
        r"^validate_\w+\.py$",       # A2MC's own wiki validators, named in the wiki's index
    ),

    # ---- Version association ----
    version_detector_class=DvmdostemVersionDetector,
    bump_tier_classifier_class=DvmdostemBumpTierClassifier,
    milestone_label_format="{label}",
    milestone_metadata_class=DvmdostemMilestoneMetadata,

    # ---- Input and binary: the reader pops a fixed number of lines per block, nothing to scan by name ----
    input_reader_sources=(),
    input_read_pattern="",

    # ---- Bounds generation ----
    fraction_param_names=(),
    fraction_categories=(),
    signed_param_names=("kra", "krb(0)", "krb(1)", "krb(2)"),     # negative in every community type

    grouping_axis_block_dim_name="",

    # ---- The run length is the stage years in the run arguments (-p -e -s -t -n) ----
    run_length_control_label="A2MC_DVMDOSTEM_RUN_ARGS",

    # ---- Configuration concepts (models/base.py CONCEPT_ROLES) ----
    config_bindings={
        "BINARY": "A2MC_DVMDOSTEM_BINARY",
        "MODULES": "A2MC_DVMDOSTEM_MODULES",
        "RUNTEMPLATE": "A2MC_DVMDOSTEM_RUNTEMPLATE",
        "PRE_RUN_HOOK": "A2MC_DVMDOSTEM_PRE_RUN_HOOK",
        "POST_RUN_HOOK": "A2MC_DVMDOSTEM_POST_RUN_HOOK",
        "BINARY_SHA256": "A2MC_DVMDOSTEM_BINARY_SHA256",
        "COMMIT": "A2MC_DVMDOSTEM_COMMIT",
    },
    config_not_applicable={},

    # ---- Setup inputs (tools/setup_fingerprint.py): the base workspace's configuration, parameter
    # files and run mask, not its output/ or calibration/ folders, which every run rewrites; the
    # community type and the run-stage arguments are plain values ----
    setup_inputs=("A2MC_DVMDOSTEM_BASE_DIR/config", "A2MC_DVMDOSTEM_BASE_DIR/parameters",
                  "A2MC_DVMDOSTEM_BASE_DIR/run-mask.nc", "A2MC_DVMDOSTEM_CMT", "A2MC_DVMDOSTEM_RUN_ARGS"),
)
