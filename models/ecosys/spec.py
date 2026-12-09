"""ecosys ModelSpec: what the model is, as A2MC's shared code needs to know it.

Every field is from the source at commit 8e15619 and the model's own sample run; the seven
questions behind them are answered in README.md beside this file, and the input and output
details are in the codebase wiki `docs/ecosys-knowledge-base/ecosys-codebase-wiki-8e15619/`.
"""

from __future__ import annotations

from ..base import ModelSpec
from .output_parser import EcosysOutputParser
from .parameter_parser import EcosysParameterParser
from .version import EcosysBumpTierClassifier, EcosysMilestoneMetadata, EcosysVersionDetector


ECOSYS_SPEC = ModelSpec(
    # ---- Identity ----
    name="ecosys",
    display_name="Ecosys",

    # ---- Parameter names: the Fortran variable the reader fills, as written (VCMX, CHL, RSC(1,0)) ----
    param_name_regex=r"^[A-Z][A-Z0-9]*(?:\([0-9A-Z,]+\))?$",       # RSC(1,0), RSC(1,L), DHI(NX)
    param_categories={
        "plant_type": "Plant-type file: one plant functional type's traits (readq.f), the primary calibration surface",
        "soil": "Soil file: a header and one record per variable across layers (readi.f)",
        "site": "Site file: location, atmosphere and grid-edge boundary settings (readi.f)",
        "topography": "Topography file: per-cell aspect, slope and soil file name (readi.f)",
    },

    # ---- Output names: the column headers of the daily and hourly text files (SHOOT_C, ET, WTR_1) ----
    # Seven headers are written in brackets by the model itself ([TNC], [SOL._C], [CAN_CO2], ...)
    output_name_regex=r"^(?:[A-Z][A-Za-z0-9_.]*|\[[A-Z][A-Za-z0-9_.]*\])$",
    output_categories={
        "soil_carbon": "Soil and ecosystem carbon (dc, hc)", "soil_water": "Soil and surface water (dw, hw)",
        "soil_nitrogen": "Soil nitrogen (dn, hn)", "soil_phosphorus": "Soil phosphorus (dp, hp)",
        "soil_heat": "Soil heat and temperature (dh, hh)", "plant_carbon": "Plant carbon by plant type",
        "plant_water": "Plant water by plant type", "plant_nitrogen": "Plant nitrogen by plant type",
        "plant_phosphorus": "Plant phosphorus by plant type", "plant_heat": "Plant phenology and heat",
    },
    key_external_outputs=(),

    # ---- Grouping: the plant slot within a grid cell (1..5); a transect adds the cell ----
    grouping_axis="pft",
    grouping_axis_dim_name="",
    default_groups=(),

    # ---- Mechanism vocabulary: a phrase in free text (a diagnosis) -> a mechanism of the curated seed ----
    # models/ecosys/curated_seed.yaml names every mechanism here; reasoning/retrieval_vocab.py reads it.
    mechanism_keyword_map={
        "radiation absorption": "Canopy_Radiation_Absorption", "light interception": "Canopy_Radiation_Absorption",
        "carboxylation": "C3_Carboxylation", "rubisco": "C3_Carboxylation", "c4 ": "C4_Carboxylation",
        "photosynthesis": "Photosynthesis_Gate_And_Feedback", "leaf conductance": "Leaf_CO2_Conductance_And_Water_Limitation",
        "stomatal": "Stomatal_Resistance_And_Turgor", "turgor": "Stomatal_Resistance_And_Turgor",
        "transpiration": "Canopy_Energy_And_Water_Balance", "canopy temperature": "Canopy_Energy_And_Water_Balance",
        "water uptake": "Root_Water_Uptake", "root water potential": "Root_Water_Uptake",
        "root oxygen": "Root_O2_Uptake_And_Aeration", "aerenchyma": "Root_O2_Uptake_And_Aeration",
        "nutrient uptake": "Root_Nutrient_Uptake_And_Exudation", "nitrogen uptake": "Root_Nutrient_Uptake_And_Exudation",
        "exudation": "Root_Nutrient_Uptake_And_Exudation", "thermal adaptation": "Thermal_Adaptation_Offset",
        "node initiation": "Node_Initiation_And_Leaf_Appearance", "leaf appearance": "Node_Initiation_And_Leaf_Appearance",
        "floral initiation": "Floral_Initiation_And_Growth_Stages", "growth stage": "Floral_Initiation_And_Growth_Stages",
        "leafout": "Leafout_And_Leafoff_Counters", "leaf-out": "Leafout_And_Leafoff_Counters",
        "leafoff": "Leafout_And_Leafoff_Counters", "phenology": "Leafout_And_Leafoff_Counters",
        "branch initiation": "Branch_And_Root_Axis_Initiation", "root axis": "Branch_And_Root_Axis_Initiation",
        "leaf area": "Leaf_Area_And_Canopy_Structure", "canopy height": "Leaf_Area_And_Canopy_Structure",
        "autotrophic respiration": "Shoot_Respiration_And_Carbon_Budget", "maintenance respiration": "Shoot_Respiration_And_Carbon_Budget",
        "growth respiration": "Growth_Respiration_And_Organ_Yields", "growth yield": "Growth_Respiration_And_Organ_Yields",
        "nutrient limitation": "Nutrient_Limited_Shoot_Growth", "nitrogen limitation": "Nutrient_Limited_Shoot_Growth",
        "partitioning": "Carbon_Partitioning_Among_Shoot_Organs", "allocation": "Carbon_Partitioning_Among_Shoot_Organs",
        "storage reserve": "Seasonal_Storage_And_Leafout_Mobilization", "remobiliz": "Seasonal_Storage_And_Leafout_Mobilization",
        "senescence": "Autumn_Senescence_And_Resorption", "resorption": "Autumn_Senescence_And_Resorption",
        "leaf turnover": "Oldest_Leaf_Turnover", "evergreen turnover": "Oldest_Leaf_Turnover",
        "carbon deficit": "Carbon_Deficit_Remobilization_And_Branch_Death", "branch death": "Carbon_Deficit_Remobilization_And_Branch_Death",
        "litterfall": "Spring_Reset_And_End_Of_Season_Litterfall", "seed set": "Seed_Set_And_Grain_Fill",
        "grain fill": "Seed_Set_And_Grain_Fill", "cyanobacteri": "Canopy_Cyanobacterial_N2_Fixation",
        "nodule": "Root_Nodule_N2_Fixation", "symbiotic fixation": "Root_Nodule_N2_Fixation",
        "root respiration": "Root_Growth_Respiration_And_Senescence", "root senescence": "Root_Growth_Respiration_And_Senescence",
        "shoot-root": "Shoot_Root_Exchange", "root-shoot": "Shoot_Root_Exchange", "mycorrhiz": "Mycorrhizal_Population",
        "woody fraction": "Woody_Fractions_And_Litter_Chemistry", "litter chemistry": "Woody_Fractions_And_Litter_Chemistry",
        "standing dead": "Standing_Dead_Initialization_And_Fall", "reseed": "Plant_Initialization_Death_And_Reseeding",
        "planting density": "Plant_Initialization_Death_And_Reseeding", "plant death": "Plant_Initialization_Death_And_Reseeding",
        "harvest": "Disturbance_Harvest_Tillage_And_Fire", "tillage": "Disturbance_Harvest_Tillage_And_Fire",
        "fire": "Disturbance_Harvest_Tillage_And_Fire",
        "layer thickness": "Soil_Layer_Geometry_And_Porosity", "porosity": "Soil_Layer_Geometry_And_Porosity",
        "bulk density": "Soil_Layer_Geometry_And_Porosity", "retention curve": "Soil_Water_Retention_Curve",
        "field capacity": "Soil_Water_Retention_Curve", "wilting point": "Soil_Water_Retention_Curve",
        "soil water flow": "Vertical_Soil_Water_Flow", "infiltration": "Vertical_Soil_Water_Flow",
        "hydraulic conductivity": "Vertical_Soil_Water_Flow", "macropore": "Soil_Macropore_Flow",
        "crusting": "Rainfall_Energy_Soil_Surface_Crusting", "lateral flow": "Lateral_Subsurface_Flow_Between_Cells",
        "subsurface flow": "Lateral_Subsurface_Flow_Between_Cells", "runoff": "Surface_Runoff_Between_Cells",
        "edge discharge": "Subsurface_Drainage_At_Grid_Edges", "drainage": "Soil_Bottom_Drainage",
        "water table": "Water_Table_Depth_Per_Cell", "initial water": "Soil_Initial_Water_Ice_And_Temperature",
        "surface energy": "Ground_Surface_Energy_Balance", "soil evaporation": "Ground_Surface_Energy_Balance",
        "litter water": "Surface_Litter_Water_Retention", "heat conduction": "Soil_Heat_Conduction_And_Thermal_Properties",
        "thermal conductivity": "Soil_Heat_Conduction_And_Thermal_Properties", "soil temperature": "Soil_Heat_Conduction_And_Thermal_Properties",
        "freeze": "Soil_Freeze_Thaw", "thaw": "Soil_Freeze_Thaw", "permafrost": "Soil_Freeze_Thaw",
        "active layer": "Soil_Freeze_Thaw", "geothermal": "Geothermal_Bottom_Heat_Flux",
        "surface elevation": "Soil_Surface_Elevation_Change", "subsidence": "Soil_Surface_Elevation_Change",
        "gas diffusion": "Soil_Gas_Diffusion_And_Surface_Exchange", "soil oxygen": "Soil_Gas_Diffusion_And_Surface_Exchange",
        "solute": "Soil_Solute_Advection_And_Diffusion", "leaching": "Soil_Solute_Advection_And_Diffusion",
        "organic matter pool": "Soil_Organic_Matter_Pool_Initialization", "soil organic carbon": "Soil_Organic_Matter_Pool_Initialization",
        "decomposition": "Microbial_Decomposition_And_Heterotrophic_Respiration",
        "heterotrophic respiration": "Microbial_Decomposition_And_Heterotrophic_Respiration",
        "humification": "Soil_Humification_And_Organic_Sorption", "mineralization": "Soil_Nitrogen_Phosphorus_Mineralization",
        "immobilization": "Soil_Nitrogen_Phosphorus_Mineralization", "nitrification": "Soil_Nitrification_And_Denitrification",
        "denitrification": "Soil_Nitrification_And_Denitrification", "methane": "Soil_Methane_Production_And_Oxidation",
        "methanogen": "Soil_Methane_Production_And_Oxidation", "ammonium exchange": "Soil_Ammonium_Exchange_And_Speciation",
        "ammonia volatiliz": "Soil_Ammonium_Exchange_And_Speciation", "phosphate sorption": "Soil_Phosphate_Sorption_And_Precipitation",
        "phosphorus precipitation": "Soil_Phosphate_Sorption_And_Precipitation", "salinity": "Soil_Salt_And_Carbonate_Equilibria",
        "carbonate": "Soil_Salt_And_Carbonate_Equilibria",
        "grid cell area": "Landscape_Grid_Geometry_And_Elevation", "cell elevation": "Landscape_Grid_Geometry_And_Elevation",
        "day length": "Site_Day_Length_And_Hourly_Weather", "latitude": "Site_Day_Length_And_Hourly_Weather",
        "altitude": "Site_Altitude_Air_Humidity", "atmospheric co2": "Atmospheric_Gas_Boundary_Concentrations",
        "co2 concentration": "Atmospheric_Gas_Boundary_Concentrations", "grid edge": "Surface_Runoff_At_Grid_Edges",
        "snow drift": "Snow_Drift_Between_Cells", "snowpack": "Snowpack_Initial_State_And_Cover",
        "microbial temperature": "Microbial_Temperature_Acclimation_Offset", "arrhenius": "Microbial_Temperature_Acclimation_Offset",
        "free-living fixation": "Free_Living_Soil_N2_Fixation", "nonsymbiotic": "Free_Living_Soil_N2_Fixation",
        "aspect": "Slope_Aspect_Ground_Radiation", "slope": "Slope_Aspect_Ground_Radiation",
    },

    domain_summary=(
        "ecosys (Robert Grant, University of Alberta) is a process-based model of terrestrial ecosystem "
        "water, energy, carbon, nitrogen and phosphorus cycling, hourly, on a grid of soil columns that "
        "can be coupled by lateral surface and subsurface flow of water, heat, solutes and gases. Each "
        "cell holds up to five plant types, each with branches, nodes and roots by soil layer, whose "
        "traits come from a plant-type file; soil organic matter is decomposed by microbial functional "
        "groups, with nitrification, denitrification, methanogenesis and free-living and symbiotic N2 "
        "fixation. Inputs are plain-text files read by position; output is daily and hourly text per "
        "cell and plant type."
    ),

    # ---- Validator dispatch ----
    parameter_parser_class=EcosysParameterParser,
    output_parser_class=EcosysOutputParser,
    source_extensions=(".f", ".h", ".c"),
    routine_decl_patterns=(
        r"^\s+subroutine\s+(\w+)",
        r"^\s+(?:(?:integer|real|logical|character|double\s+precision)(?:\*\d+)?\s+)?function\s+(\w+)",
        r"^\s*(?:void|int|double|float)\s+(\w+)\s*\(",       # the two C helpers, splitp.c and splits.c
    ),
    # Not followed by a word character or a dot, so `f77src` or `e.g.` is not read as a file.
    module_file_pattern=r"[\w-]+\.(?:f|h|c)(?![\w.])",

    # ---- Version association ----
    version_detector_class=EcosysVersionDetector,
    bump_tier_classifier_class=EcosysBumpTierClassifier,
    milestone_label_format="{label}",
    milestone_metadata_class=EcosysMilestoneMetadata,

    # ---- Input and binary: the readers consume values by position, nothing to scan by name ----
    input_reader_sources=(),
    input_read_pattern="",

    # ---- Bounds generation ----
    fraction_param_names=(),
    fraction_categories=(),
    signed_param_names=(),

    grouping_axis_block_dim_name="",

    # ---- The run length is the runscript's scenes: one options file, and so one year, each ----
    run_length_control_label="A2MC_ECOSYS_RUNSCRIPT",

    # ---- Configuration concepts (models/base.py CONCEPT_ROLES) ----
    config_bindings={
        "BINARY": "A2MC_ECOSYS_BINARY",
        "MODULES": "A2MC_ECOSYS_MODULES",
        "RUNTEMPLATE": "A2MC_ECOSYS_RUNTEMPLATE",
        "PRE_RUN_HOOK": "A2MC_ECOSYS_PRE_RUN_HOOK",
        "POST_RUN_HOOK": "A2MC_ECOSYS_POST_RUN_HOOK",
        "BINARY_SHA256": "A2MC_ECOSYS_BINARY_SHA256",
        "COMMIT": "A2MC_ECOSYS_COMMIT",
    },
    config_not_applicable={},

    # ---- Setup inputs (tools/setup_fingerprint.py): the base deck holds every input file the
    # runscript names (site, topography, soil, plant, planting, management, options, weather,
    # output control), and the runscript's name says which scenes run ----
    setup_inputs=("A2MC_ECOSYS_BASE_DIR", "A2MC_ECOSYS_RUNSCRIPT"),
)
