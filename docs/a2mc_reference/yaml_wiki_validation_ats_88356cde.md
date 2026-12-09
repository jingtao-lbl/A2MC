# YAML-Wiki Validation: curated_relationships.yaml vs ats-codebase-wiki-88356cde

**Generated:** 2026-11-26T02:19:38Z

**YAML:** `models/ats/curated_seed.yaml`
**Wiki:** `docs/ats-knowledge-base/ats-codebase-wiki-88356cde`
**Parameter file:** `docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml`
**Output CDL:** `docs/ats-knowledge-base/ats_output_info_88356cde.cdl`

---

## Sanity assessment

- Total YAML parameters: 93
- Total YAML mechanisms: 22
- Total YAML output references: 34 (deduplicated)
- Total wiki .md files: 48

| Dimension | Status | Pass / Total |
|---|---|---|
| A. Parameter coverage in wiki | red | 40/93 |
| B. Mechanism coverage in wiki | red | 0/22 |
| C. Output reference validity | red | 23/34 |
| D. Code-reference resolution | red | 0/22 |
| E. Citation freshness sample | green | 0/0 |
| F. applies_in: schema (Phase B) | green | 0/0 |

**Overall verdict:** Red

(Green = all dimensions >= 90% pass; Yellow = any dimension 70-90%; Red = any dimension < 70%)

---

## A. Parameter coverage in wiki

- Documented in wiki: 40 / 93
- ABSENT from wiki: 53 (listed below)

### Wiki-absent parameters

| Parameter | In param file? | Notes |
|---|---|---|
| `atmospheric_pressure initial condition` | NO | MISSING from param file too |
| `backtrack factor` | NO | MISSING from param file too |
| `backtrack lag` | NO | MISSING from param file too |
| `backtrack tolerance` | NO | MISSING from param file too |
| `boomer amg tolerance` | NO | MISSING from param file too |
| `canopy-drainage coefficient` | NO | MISSING from param file too |
| `canopy-evaporation coefficient` | NO | MISSING from param file too |
| `canopy-temperature constant shift` | NO | MISSING from param file too |
| `canopy_water initial condition` | NO | MISSING from param file too |
| `cap over atmospheric` | NO | MISSING from param file too |
| `count before increasing increase factor` | NO | MISSING from param file too |
| `cycle iterations` | NO | MISSING from param file too |
| `diverged tolerance` | NO | MISSING from param file too |
| `growth wait after fail` | NO | MISSING from param file too |
| `initial timestep` | NO | MISSING from param file too |
| `latitude` | NO | MISSING from param file too |
| `limit iterations` | NO | MISSING from param file too |
| `max backtrack steps` | NO | MISSING from param file too |
| `max timestep` | NO | MISSING from param file too |
| `max timestep size` | NO | MISSING from param file too |
| `maximum number of iteration` | NO | MISSING from param file too |
| `min iterations` | NO | MISSING from param file too |
| `min timestep` | NO | MISSING from param file too |
| `nka lag iterations` | NO | MISSING from param file too |
| `nonlinear tolerance` | NO | MISSING from param file too |
| `overland_flow seepage face head` | NO | MISSING from param file too |
| `slope regularization epsilon` | NO | MISSING from param file too |
| `smoother sweeps` | NO | MISSING from param file too |
| `snow initial condition` | NO | MISSING from param file too |
| `snow-density` | NO | MISSING from param file too |
| `snow-evaporation coefficient` | NO | MISSING from param file too |
| `snow-evaporation limiter dof` | NO | MISSING from param file too |
| `snow-evaporation limiter number of dofs` | NO | MISSING from param file too |
| `snow-expected_temperature constant shift` | NO | MISSING from param file too |
| `snow-melt coefficient` | NO | MISSING from param file too |
| `snow-temperature shift` | NO | MISSING from param file too |
| `snow-temperature y0` | NO | MISSING from param file too |
| `snow-water_equivalent coefficient` | NO | MISSING from param file too |
| `strong threshold` | NO | MISSING from param file too |
| `surface-evaporation coefficient` | NO | MISSING from param file too |
| `surface-mass_density_liquid` | NO | MISSING from param file too |
| `surface-molar_density_liquid` | NO | MISSING from param file too |
| `surface-porosity` | NO | MISSING from param file too |
| `surface-potential_evaporation limiter dof` | NO | MISSING from param file too |
| `surface-potential_evaporation limiter number of dofs` | NO | MISSING from param file too |
| `surface-relative_permeability` | NO | MISSING from param file too |
| `surface-source_molar_density` | NO | MISSING from param file too |
| `surface-temperature y0` | NO | MISSING from param file too |
| `timestep increase factor` | NO | MISSING from param file too |
| `timestep reduction factor` | NO | MISSING from param file too |
| `transpiration coefficient` | NO | MISSING from param file too |
| `viscosity_liquid` | NO | MISSING from param file too |
| `write interval` | NO | MISSING from param file too |

## B. Mechanism coverage in wiki

| Mechanism | Status | Name match form | Ref file | Ref routine | Ref status |
|---|---|---|---|---|---|
| `Canopy_Water_Balance` | ABSENT | - | the general surface balance reads its source key [src: src/pks/surface_balance/surface_balance_base.cc:42]; the additive source's coefficients [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:34]; the wet fraction [src: src/pks/surface_balance/constitutive_relations/land_cover/drainage_evaluator.cc:85] | - | NEITHER |
| `Incident_Shortwave_On_Slopes` | ABSENT | - | the latitude [src: src/pks/surface_balance/constitutive_relations/land_cover/incident_shortwave_radiation_model.cc:35] and the slope-aspect radiation [src: src/pks/surface_balance/constitutive_relations/land_cover/incident_shortwave_radiation_model.cc:73] | - | NEITHER |
| `Initial_State` | PARTIAL | Initial State | each kernel reads its initial conditions [amanzi: src/pks/PK_Physical_Default.cc:102] | - | NEITHER |
| `Intrinsic_And_Relative_Permeability` | ABSENT | - | [src: src/pks/flow/richards_pk.cc:88] Richards reads its conductivity key (default relative_permeability); the floor 'minimum rel perm cutoff' at [src: src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:98] | - | NEITHER |
| `Leaf_On_Period` | ABSENT | - | the period test [src: src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:114]; the two days [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:70] | - | NEITHER |
| `Liquid_Properties_And_Reference_Pressure` | ABSENT | - | Richards' mass density [src: src/pks/flow/richards_pk.cc:85]; the relative permeability's density and viscosity [src: src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:52]; capillary pressure p_atm - p [src: src/pks/flow/constitutive_relations/wrm/pc_liq_atm.hh:28] | - | NEITHER |
| `Outlet_Seepage_Face` | ABSENT | - | the seepage-face boundary [src: src/pks/flow/flow_bc_factory.hh:378] | - | NEITHER |
| `Overland_Flow_Manning` | ABSENT | - | [src: src/pks/flow/constitutive_relations/overland_conductivity/overland_conductivity_evaluator.cc:44] reads the coefficient key (default manning_coefficient); 'Manning exponent' at [src: src/pks/flow/constitutive_relations/overland_conductivity/manning_conductivity_model.cc:23] (default 2/3), the model the evaluator builds from its sublist | - | NEITHER |
| `Porosity_And_Compressibility` | ABSENT | - | the deck's factory key "compressible porosity" is registered at [src: src/pks/flow/constitutive_relations/porosity/compressible_porosity_evaluator_reg.hh:22] and builds CompressiblePorosityModel, which reads 'pore compressibility [Pa^-1]' at [src: src/pks/flow/constitutive_relations/porosity/compressible_porosity_model.hh:105] and adds it to the base porosity above atmospheric pressure at [src: src/pks/flow/constitutive_relations/porosity/compressible_porosity_model.hh:68]; water content multiplies porosity in [src: src/pks/flow/constitutive_relations/water_content/richards_water_content_evaluator.cc:52] | - | NEITHER |
| `Prescribed_Temperatures` | ABSENT | - | the additive shift [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:43]; the melt reads the expected temperature [src: src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:39]; longwave emission by temperature [src: src/pks/surface_balance/constitutive_relations/land_cover/radiation_balance_evaluator.cc:160] | - | NEITHER |
| `Priestley_Taylor_Evapotranspiration` | ABSENT | - | [src: src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:137] chooses the alpha by evaporation type; the four alphas read at [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:72] | - | NEITHER |
| `Rooting_Profile_And_Wilting` | ABSENT | - | [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:61] rooting depth and profile; stomatal pressures at [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:66] | - | NEITHER |
| `Run_Control` | ABSENT | - | the start, end and largest step [src: src/executables/coordinator.cc:484] | - | NEITHER |
| `Snow_Melt_And_Cover` | ABSENT | - | [src: src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:22] 'snow melt rate [mm day^-1 C^-1]' (default 2.74), melt = rate (T - 273.15) at [src: src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:72]; the transition depth in [src: src/pks/surface_balance/constitutive_relations/land_cover/area_fractions_twocomponent_evaluator.cc:60] | - | NEITHER |
| `Snow_Water_Balance` | ABSENT | - | the water equivalent's factor [src: src/constitutive_relations/generic_evaluators/MultiplicativeEvaluator.cc:41]; the additive source's coefficients [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:34] | - | NEITHER |
| `Soil_Resistance_To_Evaporation` | ABSENT | - | [src: src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:69] reads 'dessicated zone thickness [m]'; the resistance at [src: src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:43] | - | NEITHER |
| `Surface_And_Canopy_Radiation` | ABSENT | - | [src: src/pks/surface_balance/constitutive_relations/land_cover/radiation_balance_evaluator.cc:144] Beer's-law canopy absorptivity; ground albedo and emissivity read at [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:78] | - | NEITHER |
| `Surface_And_Subsurface_Water_Sources` | PARTIAL | Surface And Subsurface Water Sources | the additive coefficients [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:34]; the source molar density [src: src/pks/flow/overland_pressure_pk.cc:376] | - | NEITHER |
| `Time_Integration_canopy_water` | ABSENT | - | the nonlinear solver's settings [amanzi: src/solvers/SolverNKA_BT_ATS.hh:221]; the timestep controller's [amanzi: src/time_integration/TimestepControllerSmarter.cc:71] | - | NEITHER |
| `Time_Integration_snow` | ABSENT | - | the nonlinear solver's settings [amanzi: src/solvers/SolverNKA_BT_ATS.hh:221]; the timestep controller's [amanzi: src/time_integration/TimestepControllerSmarter.cc:71] | - | NEITHER |
| `Time_Integration_surface_subsurface_water` | ABSENT | - | the nonlinear solver's settings [amanzi: src/solvers/SolverNKA_BT_ATS.hh:221]; the timestep controller's [amanzi: src/time_integration/TimestepControllerSmarter.cc:71] | - | NEITHER |
| `Van_Genuchten_Water_Retention` | ABSENT | - | [src: src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.hh:65] class WRMVanGenuchten; alpha and residual saturation read at [src: src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.cc:165] and [src: src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.cc:180] | - | NEITHER |

## C. Output reference validity

- CDL-missing: 0; wiki-missing: 11; both-pass: 23

### Outputs absent from wiki

| Output | In CDL? |
|---|---|
| `canopy-radiation_balance` | yes |
| `canopy-water_content` | yes |
| `canopy-water_source` | yes |
| `root_fraction` | yes |
| `snow-water_equivalent` | yes |
| `snow-water_source` | yes |
| `surface-albedos` | yes |
| `surface-area_fractions` | yes |
| `surface-incident_shortwave_radiation` | yes |
| `surface-soil_resistance` | yes |
| `surface-water_source` | yes |

## D. Code-reference resolution

| Mechanism | Ref file | Ref routine | Classification |
|---|---|---|---|
| `Canopy_Water_Balance` | `the general surface balance reads its source key [src: src/pks/surface_balance/surface_balance_base.cc:42]; the additive source's coefficients [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:34]; the wet fraction [src: src/pks/surface_balance/constitutive_relations/land_cover/drainage_evaluator.cc:85]` | `-` | NEITHER_FOUND |
| `Incident_Shortwave_On_Slopes` | `the latitude [src: src/pks/surface_balance/constitutive_relations/land_cover/incident_shortwave_radiation_model.cc:35] and the slope-aspect radiation [src: src/pks/surface_balance/constitutive_relations/land_cover/incident_shortwave_radiation_model.cc:73]` | `-` | NEITHER_FOUND |
| `Initial_State` | `each kernel reads its initial conditions [amanzi: src/pks/PK_Physical_Default.cc:102]` | `-` | NEITHER_FOUND |
| `Intrinsic_And_Relative_Permeability` | `[src: src/pks/flow/richards_pk.cc:88] Richards reads its conductivity key (default relative_permeability); the floor 'minimum rel perm cutoff' at [src: src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:98]` | `-` | NEITHER_FOUND |
| `Leaf_On_Period` | `the period test [src: src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:114]; the two days [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:70]` | `-` | NEITHER_FOUND |
| `Liquid_Properties_And_Reference_Pressure` | `Richards' mass density [src: src/pks/flow/richards_pk.cc:85]; the relative permeability's density and viscosity [src: src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:52]; capillary pressure p_atm - p [src: src/pks/flow/constitutive_relations/wrm/pc_liq_atm.hh:28]` | `-` | NEITHER_FOUND |
| `Outlet_Seepage_Face` | `the seepage-face boundary [src: src/pks/flow/flow_bc_factory.hh:378]` | `-` | NEITHER_FOUND |
| `Overland_Flow_Manning` | `[src: src/pks/flow/constitutive_relations/overland_conductivity/overland_conductivity_evaluator.cc:44] reads the coefficient key (default manning_coefficient); 'Manning exponent' at [src: src/pks/flow/constitutive_relations/overland_conductivity/manning_conductivity_model.cc:23] (default 2/3), the model the evaluator builds from its sublist` | `-` | NEITHER_FOUND |
| `Porosity_And_Compressibility` | `the deck's factory key "compressible porosity" is registered at [src: src/pks/flow/constitutive_relations/porosity/compressible_porosity_evaluator_reg.hh:22] and builds CompressiblePorosityModel, which reads 'pore compressibility [Pa^-1]' at [src: src/pks/flow/constitutive_relations/porosity/compressible_porosity_model.hh:105] and adds it to the base porosity above atmospheric pressure at [src: src/pks/flow/constitutive_relations/porosity/compressible_porosity_model.hh:68]; water content multiplies porosity in [src: src/pks/flow/constitutive_relations/water_content/richards_water_content_evaluator.cc:52]` | `-` | NEITHER_FOUND |
| `Prescribed_Temperatures` | `the additive shift [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:43]; the melt reads the expected temperature [src: src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:39]; longwave emission by temperature [src: src/pks/surface_balance/constitutive_relations/land_cover/radiation_balance_evaluator.cc:160]` | `-` | NEITHER_FOUND |
| `Priestley_Taylor_Evapotranspiration` | `[src: src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:137] chooses the alpha by evaporation type; the four alphas read at [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:72]` | `-` | NEITHER_FOUND |
| `Rooting_Profile_And_Wilting` | `[src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:61] rooting depth and profile; stomatal pressures at [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:66]` | `-` | NEITHER_FOUND |
| `Run_Control` | `the start, end and largest step [src: src/executables/coordinator.cc:484]` | `-` | NEITHER_FOUND |
| `Snow_Melt_And_Cover` | `[src: src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:22] 'snow melt rate [mm day^-1 C^-1]' (default 2.74), melt = rate (T - 273.15) at [src: src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:72]; the transition depth in [src: src/pks/surface_balance/constitutive_relations/land_cover/area_fractions_twocomponent_evaluator.cc:60]` | `-` | NEITHER_FOUND |
| `Snow_Water_Balance` | `the water equivalent's factor [src: src/constitutive_relations/generic_evaluators/MultiplicativeEvaluator.cc:41]; the additive source's coefficients [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:34]` | `-` | NEITHER_FOUND |
| `Soil_Resistance_To_Evaporation` | `[src: src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:69] reads 'dessicated zone thickness [m]'; the resistance at [src: src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:43]` | `-` | NEITHER_FOUND |
| `Surface_And_Canopy_Radiation` | `[src: src/pks/surface_balance/constitutive_relations/land_cover/radiation_balance_evaluator.cc:144] Beer's-law canopy absorptivity; ground albedo and emissivity read at [src: src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:78]` | `-` | NEITHER_FOUND |
| `Surface_And_Subsurface_Water_Sources` | `the additive coefficients [src: src/constitutive_relations/generic_evaluators/AdditiveEvaluator.cc:34]; the source molar density [src: src/pks/flow/overland_pressure_pk.cc:376]` | `-` | NEITHER_FOUND |
| `Time_Integration_canopy_water` | `the nonlinear solver's settings [amanzi: src/solvers/SolverNKA_BT_ATS.hh:221]; the timestep controller's [amanzi: src/time_integration/TimestepControllerSmarter.cc:71]` | `-` | NEITHER_FOUND |
| `Time_Integration_snow` | `the nonlinear solver's settings [amanzi: src/solvers/SolverNKA_BT_ATS.hh:221]; the timestep controller's [amanzi: src/time_integration/TimestepControllerSmarter.cc:71]` | `-` | NEITHER_FOUND |
| `Time_Integration_surface_subsurface_water` | `the nonlinear solver's settings [amanzi: src/solvers/SolverNKA_BT_ATS.hh:221]; the timestep controller's [amanzi: src/time_integration/TimestepControllerSmarter.cc:71]` | `-` | NEITHER_FOUND |
| `Van_Genuchten_Water_Retention` | `[src: src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.hh:65] class WRMVanGenuchten; alpha and residual saturation read at [src: src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.cc:165] and [src: src/pks/flow/constitutive_relations/wrm/wrm_van_genuchten.cc:180]` | `-` | NEITHER_FOUND |

## E. Citation freshness (sample)

- No file citations found in calibration_notes; nothing to validate.

## F. applies_in: schema (Phase B)

- No applies_in: blocks present in YAML. Phase B curation has not yet been applied; this is OK pre-Phase-B.

---

## Summary recommendations

- Dimension A at 43%: 53 parameters absent from wiki. Either add wiki documentation or remove them from the curated YAML.
- Dimension B at 0%: 22 mechanisms not fully documented (`Canopy_Water_Balance`, `Incident_Shortwave_On_Slopes`, `Initial_State`, `Intrinsic_And_Relative_Permeability`, `Leaf_On_Period`...). Update mechanism names to match wiki vocabulary or extend wiki coverage.
- Dimension C at 67%: outputs missing from CDL or wiki. Check whether YAML references pin to a stale FATES version.
- Dimension D at 0%: code references do not resolve. Wiki may not include those source files; consider using filenames the wiki actually cites.

---

## Triage (2026-11-06, seed v0.3)

**Dimension A now counts parameters, not addresses: 28 of 30, and the two misses are real.** Regenerated after the parameter names dropped their bracketed unit (`memory/dev_logs_adapterkit/20261106g_ATS_Parameter_Names_Carry_No_Unit.md`) and again after the links were made per parameter (`memory/dev_logs_adapterkit/20261106h_ATS_Seed_Links_Made_Per_Parameter_From_Source.md`), which added 13 intermediate outputs. Dimension A did not change. Dimension C now reads 21 of 26, and every one of the 26 is in the registry (CDL-missing 0): the five misses are wiki lookups, because the wiki names those fields by their evaluator's factory key (`root fraction`, `subgrid albedos, two components`, `area fractions, two components`, `soil resistance, Sakagucki-Zeng`, `radiation balance, surface and canopy`) rather than by the Hubbard Brook deck's field names, a documentation gap recorded in `TODO.md` with the two parameters above. Dimension D went from 1 of 9 to 0 of 9 because the Overland_Flow_Manning reference now cites the reader this deck runs; D is the citation-grammar false positive described below. Seed v0.3 keys a parameter by its name and lists its deck addresses under `instances` (`memory/dev_logs_adapterkit/20261106e_The_ATS_Graph_Holds_One_Node_Per_Parameter.md`). Under v0.2 this dimension read 48 of 48, but two of those were hollow: `surface-porosity` and `surface-relative_permeability` were keyed by addresses ending in `value`, and the validator's leaf retry matched the word `value`, which is on nearly every page. By name, the wiki mentions neither; the generic row `DOMAIN-relative_permeability` in `02_flow_energy/flow_overview.md:74` is the nearest. Both are constants the seed says to hold fixed (1.0), so this is a documentation gap, not a calibration risk; it is recorded in `TODO.md` as an ATS wiki gap for the next wiki patch.

**Regenerated again after every deck parameter joined the seed** (`memory/dev_logs_adapterkit/20261106i_The_ATS_Graph_Holds_Every_Deck_Parameter.md`): dimension A reads 38 of 93 and C 23 of 34. The 55 parameters absent from the wiki by name are the solver and timestep settings, the additive and multiplicative weights, the prescribed-temperature shifts, the liquid properties and the initial and boundary conditions that joined the seed; every output is still in the registry (CDL-missing 0), and the 11 absent by name are intermediate fields. The wiki was written for the calibration-relevant keys, so this is the documentation gap the wider graph exposes, recorded in `TODO.md` for a wiki page on the deck's other parameters.

**Regenerated 2026-11-25 after the leaf-season update** (`memory/dev_logs_adapterkit/20261125f_ATS_HBEF_Setup_Gaps_Closed_Round_Record_Gate_One_And_The_Leaf_Season.md`): dimension A reads 40 of 93, because `leaf on time` and `leaf off time` are now documented in `05_constitutive_relations/parameter_keys.md`, written from source at `88356cde`. Both are in the first ATS case's round-1 parameter list, which is why they were documented first. The 53 still absent are the kinds the paragraph above names. Dimension C is unchanged at 23 of 34.

**Earlier (2026-11-05): dimensions A and C were real gaps, and were fixed.** The first run of this validator on the ATS seed found 24 of 48 parameters and 6 of 13 outputs with no wiki row: the land-cover keys, snow melt rate, pore compressibility, dessicated zone thickness, the relative-permeability floor, and the evaporation, transpiration and snowmelt fields. The wiki page `05_constitutive_relations/parameter_keys.md`, written from source at `88356cde`, documents them; this report is the run after it (48/48, 13/13).

**Dimensions B and D are validator false positives for ATS's seed grammar, not missing knowledge.**

- **B** matches each mechanism's name against wiki section titles. The ATS seed names mechanisms by process (`Priestley_Taylor_Evapotranspiration`) and records the page that documents each in its `doc_reference`; `tools/check_ats_seed_citations.py` check S5 asserts every such page exists in the wiki (9 of 9 pass).
- **D** parses `code_reference` as FATES's `File::routine`. The ATS seed writes `[src: path:N]` citations; `tools/check_ats_seed_citations.py` checks S1 (the file and line exist), S2 (a quoted key is within three lines of its citation) and S6 (the cited file belongs to a factory family the deck builds) cover them, with 0 problems across 22 citations.

This validator is shared with FATES and EcoSIM and is left unchanged; the ATS-specific checks above are this model's gate for B and D (`reference_per_model_kb_build_tools`).
