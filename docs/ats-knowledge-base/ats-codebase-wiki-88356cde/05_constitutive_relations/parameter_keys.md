---
**Source pin:** ATS commit `88356cde` (`ats-1.5.0-41-g88356cde`)
**Scope:** where ATS reads the calibratable land-cover, surface-balance and subsurface constitutive parameter keys, their defaults and guards, and which evaluator requests each one
**Last verified:** 2026-11-25
---

# Parameter Keys: Land Cover, Surface Balance and Constitutive Relations

An ATS input deck is a Teuchos ParameterList, and a parameter is addressed by its path in it. This page lists, for the parameters a hydrology calibration usually adjusts, the exact key string, the source line that reads it, its default and range guard, and the evaluator (by its factory key, the `"evaluator type"` string a deck names) that uses it. A key that a deck sets but no evaluator reads has no effect on the run; two such keys are marked below.

The Hubbard Brook Watershed 1 hydrology deck (`docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml`) is the worked example: every factory key named here occurs in it.

## 1. Land-cover parameters

### How they are read

Land-cover parameters live under `state/model parameters/land cover types/<region>/`, one sublist per surface region. The `LandCover` constructor reads every key of a region at once (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:60-89), through three readers:

| reader | guard | source |
|---|---|---|
| `readPositiveLandCoverParameter` | throws if the value is negative | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:21-31) |
| `readNegativeLandCoverParameter` | throws if the value is positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:34-44) |
| `readZeroOneLandCoverParameter` | positive, and throws above 1 | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:47-57) |

Each reader's default is `NAN` (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:23), and `NAN < 0` is false, so an absent key is accepted at read time. A key becomes required only when an evaluator asks for it: each evaluator passes the member names it needs to `getLandCover`, and `checkValid` calls `throwInvalid`, which throws `missing parameter`, for a requested member that is still NaN (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:124-129, src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:133-188). The source comment says the same: values not used by a deck's models may be left out (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.hh:28-30). The range guards are the hard bounds for any perturbation: a calibration bound outside `[0, 1]` on an albedo or emissivity aborts the run when the deck is read.

### The keys

| key | member | guard | read at | requested by (factory key) |
|---|---|---|---|---|
| `Priestley-Taylor alpha of snow [-]` | `pt_alpha_snow` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:72) | `potential evapotranspiration, Priestley-Taylor` with `evaporation type` = `snow` |
| `Priestley-Taylor alpha of canopy [-]` | `pt_alpha_canopy` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:73) | the same evaluator, `evaporation type` = `canopy` |
| `Priestley-Taylor alpha of bare ground [-]` | `pt_alpha_ground` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:74-75) | the same evaluator, `evaporation type` = `bare ground` |
| `Priestley-Taylor alpha of transpiration [-]` | `pt_alpha_transpiration` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:76-77) | the same evaluator, `evaporation type` = `transpiration` |
| `rooting depth max [m]` | `rooting_depth_max` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:61) | `root fraction` |
| `rooting profile alpha [-]` | `rooting_profile_alpha` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:62) | `root fraction` |
| `rooting profile beta [-]` | `rooting_profile_beta` | none (plain `get`) | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:63) | `root fraction` |
| `capillary pressure at fully closed stomata [Pa]` | `stomata_closed_capillary_pressure` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:64-65) | `plant wilting factor` |
| `capillary pressure at fully open stomata [Pa]` | `stomata_open_capillary_pressure` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:66-67) | `plant wilting factor` |
| `leaf on time [doy]` | `leaf_on_doy` | none (plain `get`, default NaN); NaN refused when requested (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:163-164) | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:70) | `transpiration distribution, rooting depth` |
| `leaf off time [doy]` | `leaf_off_doy` | none (plain `get`, default NaN); NaN refused when requested (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:165-166) | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:71) | `transpiration distribution, rooting depth` |
| `albedo of bare ground [-]` | `albedo_ground` | `[0, 1]` | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:78) | `subgrid albedos, two components` |
| `emissivity of bare ground [-]` | `emissivity_ground` | `[0, 1]` | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:79) | `subgrid albedos, two components` |
| `albedo of canopy [-]` | `albedo_canopy` | `[0, 1]` | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:80) | `radiation balance, surface and canopy` |
| `Beer's law extinction coefficient, shortwave [-]` | `beers_k_sw` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:81-82) | `radiation balance, surface and canopy` |
| `Beer's law extinction coefficient, longwave [-]` | `beers_k_lw` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:83-84) | `radiation balance, surface and canopy` |
| `snow transition depth [m]` | `snow_transition_depth` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:85) | `area fractions, two components` and `snow melt rate` |
| `Manning's n [?]` | `mannings_n` | positive | (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:89) | **none**: documented as not currently used (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.hh:121-122); overland roughness comes from the `surface-manning_coefficient` field instead |

`emissivity of canopy [-]` is not in this list because `LandCover` has no such member and never reads the key: a deck that sets it changes nothing.

Which members each evaluator requests, by source line:

| evaluator | members requested | source |
|---|---|---|
| Priestley-Taylor PET | `pt_alpha_<evaporation type>` | (src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:230) |
| root fraction | `rooting_depth_max`, `rooting_profile_alpha`, `rooting_profile_beta` | (src/pks/surface_balance/constitutive_relations/land_cover/rooting_depth_fraction_evaluator.cc:140-141) |
| plant wilting factor | the two stomatal capillary pressures | (src/pks/surface_balance/constitutive_relations/land_cover/plant_wilting_factor_evaluator.cc:103-104) |
| subgrid albedos, two components | `emissivity_ground`, `albedo_ground` | (src/pks/surface_balance/constitutive_relations/land_cover/albedo_twocomponent_evaluator.cc:143-144) |
| radiation balance, surface and canopy | `beers_k_lw`, `beers_k_sw`, `albedo_canopy` | (src/pks/surface_balance/constitutive_relations/land_cover/radiation_balance_evaluator.cc:85-86) |
| area fractions, two components | `snow_transition_depth` | (src/pks/surface_balance/constitutive_relations/land_cover/area_fractions_twocomponent_evaluator.cc:116) |
| snow melt rate | `snow_transition_depth` | (src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:50) |
| transpiration distribution, rooting depth | `leaf_on_doy`, `leaf_off_doy` | (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:167-168) |

## 2. What each parameter does

### Priestley-Taylor alphas

One evaluator type computes four fluxes; the deck's `evaporation type` picks the alpha (src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:136-145), and `bare ground` is stored internally as `ground` (src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:84-85). Per cell:

$$E = \max\!\left(0,\; \frac{\alpha}{\lambda}\,\frac{\Delta}{\Delta + \gamma}\,\frac{R_n - G}{1000}\right)$$

with $\lambda$ the latent heat of vaporization (of snow for `snow`, of water otherwise), $\Delta$ the slope of the saturation vapour pressure, $\gamma$ the psychrometric constant, $R_n$ the net radiation and $G$ the ground heat flux, in m s$^{-1}$ (src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:148-164). The `max` forbids condensation (src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:164). An optional limiter multiplies the result by one degree of freedom of another field, asserted to lie in `[0, 1]` (src/pks/surface_balance/constitutive_relations/land_cover/pet_priestley_taylor_evaluator.cc:168-179). The flux is linear in $\alpha$, so each alpha scales its flux directly.

In the Hubbard Brook deck the four instances are `canopy-evaporation` (limited by `canopy-fracwet`), `snow-evaporation` (limited by the snow area fraction), `surface-potential_evaporation` (limited by the bare-or-water area fraction) and `canopy-potential_transpiration` (multiplied by one minus `canopy-fracwet`).

### Soil resistance and dessicated zone thickness

`surface-evaporation` is the bare-ground potential evaporation divided by one plus a soil resistance (src/pks/surface_balance/constitutive_relations/land_cover/evaporation_downregulation_evaluator.cc:57), factory key `evaporation downregulation, soil resistance`. The resistance comes from the `soil resistance, Sakagucki-Zeng` evaluator (src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_evaluator_reg.hh:15):

$$r_{soil} = \frac{d\,\left(e^{s_g^{5}} - 1\right)/(e - 1)}{2.2\times10^{-5}\,\phi^{2}\,(1 - s_r)^{2 + 3b}}$$

with $s_g$ the gas saturation of the top cell, $\phi$ the porosity, $s_r$ the residual saturation and $b$ derived from the water retention model's van Genuchten $n$ or $m$, Brooks-Corey $\lambda$ or Clapp-Hornberger $b$ (src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:36-47, src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:69-89). $d$ is `dessicated zone thickness [m]`, default 0.1 (src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:69). It is read from each soil type's sublist of `WRM parameters`, beside the retention parameters. A saturated top cell ($s_g = 0$, ponded water) has zero resistance (src/pks/flow/constitutive_relations/sources/soil_resistance_sakagucki_zeng_model.hh:39-40).

### Rooting profile and plant wilting

`transpiration distribution, rooting depth` spreads the canopy's potential transpiration down each column in proportion to root fraction times wilting factor, normalized by the column total (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:115-128), and only during the leaf-on period; a leaf-on time of -1 means evergreen (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.hh:58-63). The root fraction integrates the CLM 4.5 profile $-\tfrac12(e^{-\alpha z} + e^{-\beta z})$ (src/pks/surface_balance/constitutive_relations/land_cover/rooting_depth_fraction_evaluator.cc:34-36) and is zero below `rooting depth max` (src/pks/surface_balance/constitutive_relations/land_cover/rooting_depth_fraction_evaluator.cc:91). The wilting factor is 1 below the open-stomata capillary pressure, 0 above the closed-stomata one, and linear between (src/pks/surface_balance/constitutive_relations/land_cover/plant_wilting_factor_model.cc:26-31). Both pressures are positive values (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.hh:48-52).

### Leaf-on and leaf-off days

`leaf on time [doy]` and `leaf off time [doy]` gate all transpiration: `transpiration distribution, rooting depth` fills a land cover's columns only when the current time is inside the leaf-on period, and leaves them at zero otherwise (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:114-115). A negative value of either key makes the land cover evergreen, transpiring all year (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:194-195). Otherwise the time of year is the simulation time modulo `year duration`, default 1 in `year duration units` `noleap`, that is 365 days (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:74-75, src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:198); each day is converted at 86400 s (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:199-200). Leaf on before leaf off is a northern-hemisphere season, transpiring from leaf on to leaf off; leaf off before leaf on is a southern one, transpiring from leaf off to leaf on (src/pks/surface_balance/constitutive_relations/land_cover/transpiration_distribution_evaluator.cc:202-217). The days count from simulation time 0, not from the deck's start time, so they are calendar days of the year only when time 0 is 1 January (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.hh:64-70). Because the period repeats every 365 days of model time, a run whose forcing follows the real calendar sees the leaf-on day fall one calendar day earlier after each leap day.

Since transpired water leaves the soil before it can drain, these two days set how much of the year the canopy draws the soil down, and through it the seasonal outlet discharge. An unset key is refused when the evaluator requests it, and the message names `leaf off time [doy]` for both keys (src/pks/surface_balance/constitutive_relations/land_cover/LandCover.cc:163-166).

### Albedo, emissivity and Beer's law

`subgrid albedos, two components` blends the water and bare-ground albedo and emissivity by the water area fraction (src/pks/surface_balance/constitutive_relations/land_cover/albedo_twocomponent_evaluator.cc:104, src/pks/surface_balance/constitutive_relations/land_cover/albedo_twocomponent_evaluator.cc:113). `radiation balance, surface and canopy` splits shortwave and longwave between canopy and surface with a Beer's-law absorptivity of the leaf area index (src/pks/surface_balance/constitutive_relations/land_cover/radiation_balance_evaluator.cc:143-148). These set the net radiation $R_n$ the Priestley-Taylor fluxes scale.

### Snow melt and the snow transition depth

`snow melt rate` melts at `snow melt rate [mm day^-1 C^-1]` times the expected snow temperature above 273.15 K, default 2.74 mm day$^{-1}$ C$^{-1}$, converted to m s$^{-1}$ on read (src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:22-23, src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:71-72). The key is read from the evaluator's own sublist, not from the land-cover list. Where the snow water equivalent is below `snow transition depth`, the melt is scaled down by their ratio (src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:74-76). The same depth sets the snow area fraction in `area fractions, two components`: fully snow-covered at or above it, linear below (src/pks/surface_balance/constitutive_relations/land_cover/area_fractions_twocomponent_evaluator.cc:60-65). The old key `air-snow temperature difference [C]` is refused with a message (src/pks/surface_balance/constitutive_relations/land_cover/snow_meltrate_evaluator.cc:26-33).

## 3. Subsurface constitutive parameters

### Pore compressibility

The factory key `compressible porosity` is registered by `CompressiblePorosityEvaluator` (src/pks/flow/constitutive_relations/porosity/compressible_porosity_evaluator_reg.hh:22) and builds `CompressiblePorosityModel`, which reads `pore compressibility [Pa^-1]` with no default, `pore compressibility inflection point [Pa]` with default 1000, and `cap porosity at 1`, default true (src/pks/flow/constitutive_relations/porosity/compressible_porosity_model.hh:105-107). Above atmospheric pressure the porosity grows from its base value, quadratically up to the inflection point and linearly after it (src/pks/flow/constitutive_relations/porosity/compressible_porosity_model.hh:63-76). The separate key `compressible porosity, Leijnse` (src/pks/flow/constitutive_relations/porosity/compressible_porosity_leijnse_evaluator_reg.hh:22) reads the same parameter name into a different, exponential law (src/pks/flow/constitutive_relations/porosity/compressible_porosity_leijnse_model.hh:60-70, src/pks/flow/constitutive_relations/porosity/compressible_porosity_leijnse_model.hh:102); which law a run uses is decided by the deck's factory key, not by the parameter name.

### Minimum relative permeability

`minimum rel perm cutoff`, default 0, is read by the relative permeability evaluator (src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:98) and floors the relative permeability in cells and on boundary faces (src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:152, src/pks/flow/constitutive_relations/wrm/rel_perm_evaluator.cc:190). It is a numerical safeguard against zero conductivity rather than a property of the soil.

## 4. The evaporation, transpiration and snow output fields

| field | produced by (factory key) | what it is |
|---|---|---|
| `canopy-evaporation` | `potential evapotranspiration, Priestley-Taylor`, type `canopy` | evaporation of water intercepted by the canopy |
| `snow-evaporation` | the same, type `snow` | sublimation from the snow-covered fraction |
| `surface-evaporation` | `evaporation downregulation, soil resistance` | bare-ground evaporation after the soil resistance |
| `surface-transpiration` | `column sum evaluator` over the `transpiration distribution, rooting depth` field | the column total of transpiration |
| `surface-total_evapotranspiration` | `additive evaluator` | the sum of the four fields above |
| `snow-melt` | `snow melt rate` | the degree-day melt rate |
| `snow-water_content` | the snow PK's conserved quantity | the snowpack's water |

These are the names in the Hubbard Brook deck, where the outputs are wired; another deck may name them differently, since a field's name is the key of its evaluator sublist. The registry of field names ATS can produce is `docs/ats-knowledge-base/ats_output_info_88356cde.cdl`.
