**Source pin:** ecosys commit 8e15619 (master)
**Scope:** soil biology: `NITRO` (`f77src/ecosys_core/nitro.f`, 4,073 lines), all soil and litter microbial transformations, and `EXTRACT` (`f77src/ecosys_core/extract.f`, 346 lines), the aggregation of plant-soil exchanges that feeds the microbe-root competition
**Last verified:** 2026-11-27

# 07 Soil biology

This section documents the soil microbial model of ecosys at commit `8e15619314a09668ccac0b515783b023cdb6dab6` (`v1.1-9-g8e15619`). Every statement is cited to a line of this commit. It was written from the Fortran source alone; nothing from EcoSIM, which descends from ecosys and has its own wiki, was used.

## Where these routines run

The hourly driver calls `WTHR`, `HOUR1`, `WATSUB`, `NITRO`, `HFUNC`, `UPTAKE`, `GROSUB`, `EXTRACT`, `SOLUTE`, `TRNSFR`, `TRNSFRS`, `EROSION` and `REDIST` in that order (f77src/ecosys_driver/soil.f:107-168). `NITRO` therefore sees this hour's soil temperature, water and gas state from `HOUR1` and `WATSUB`, and last hour's competition totals; its mineral and gas changes are exported and applied by `TRNSFR` and `REDIST` after the plants have taken up nutrients. `EXTRACT` runs after the plant routines and sums their fluxes.

| Routine | Lines | Header comment | Loops |
|---|---|---|---|
| `NITRO(I,J,NHW,NHE,NVN,NVS)` | 4,073 | "calculates all soil biological transformations" (f77src/ecosys_core/nitro.f:1-3) | grid cells, then layers `L=0..NL` (f77src/ecosys_core/nitro.f:184-196) |
| `EXTRACT(I,J,NHW,NHE,NVN,NVS)` | 346 | "aggregates all soil-plant C, N, P exchanges from 'UPTAKE' amd 'GROSUB' and sends results to 'REDIST'" (f77src/ecosys_core/extract.f:1-4) | grid cells, PFTs, roots, layers (f77src/ecosys_core/extract.f:31-33, f77src/ecosys_core/extract.f:64, f77src/ecosys_core/extract.f:82-83) |

## Pages

| Page | Covers |
|---|---|
| [organic_matter_pools_and_decomposition.md](organic_matter_pools_and_decomposition.md) | the substrate-microbe complexes (woody litter, non-woody litter, manure, POC, humus), kinetic components, C:N:P of each pool, decomposition driven by microbial activity, humification, sorption, priming, colonization, litter mixing, fire and removal, the order of updates |
| [microbial_functional_groups.md](microbial_functional_groups.md) | the seven heterotrophic and four autotrophic groups, electron donors and acceptors, energetics and growth yields, respiration, O2 uptake and the O2 limitation factor, maintenance, growth, senescence, competition with roots, methane and hydrogen |
| [nitrogen_and_phosphorus_transformations.md](nitrogen_and_phosphorus_transformations.md) | mineralization and immobilization of NH4, NO3, H2PO4, HPO4; residue microbes drawing on the top soil layer; the `NET_N_MIN` output; nitrification and its inhibitor; heterotrophic and nitrifier denitrification; N2O and N2; chemodenitrification; exported mineral changes |
| [n2_fixation_free_living.md](n2_fixation_free_living.md) | free-living N2 fixation by groups 6 and 7: gate, rate equation, C cost, limits, fate of fixed N, the `N2_FIXN` output, calibration levers |
| [environmental_controls_and_rate_constants.md](environmental_controls_and_rate_constants.md) | temperature with thermal acclimation, water potential and biologically active water, O2, pH, nutrient status and density functions; how soil moisture enters N mineralization; the full table of hard-coded rate constants |
| [extract_plant_soil_exchange.md](extract_plant_soil_exchange.md) | `EXTRACT`: litterfall into the organic pools, root gas and solute exchange, exudation, root demand for the competition totals, symbiotic N2 fixation, canopy totals |

## Index conventions used on every page

| Index | Range | Meaning |
|---|---|---|
| `L` | 0, then `NU..NL` | 0 is the surface residue layer, `NU` the top soil layer (f77src/ecosys_core/nitro.f:196-200) |
| `K` | 0..4, and 5 | substrate-microbe complex: 0 woody litter, 1 non-woody litter, 2 manure, 3 POC, 4 humus; 5 holds the autotrophs (f77src/ecosys_core/nitro.f:169-170, f77src/ecosys_core/nitro.f:905-912) |
| `N` | 1..7 | functional group: in `K<=4` obligate aerobes, facultative anaerobes (denitrifiers), fungi, acetogenic fermenters, acetotrophic methanogens, aerobic N2 fixers, acetogenic N2 fixers; in `K=5` NH3 oxidizers, NO2 oxidizers, methanotrophs, (none), hydrogenotrophic methanogens (f77src/ecosys_core/nitro.f:696-698, f77src/ecosys_core/nitro.f:782, f77src/ecosys_core/nitro.f:909-910) |
| `M` | 1..3 biomass, 1..4 solids, 1..2 residue | biomass: labile, resistant, nonstructural; litter solids: protein, soluble carbohydrate, cellulose, lignin (f77src/ecosys_core/nitro.f:2244, f77src/ecosys_core/hour1.f:3399-3400) |

## Data flow in one hour

| Into `NITRO` | From | Source |
|---|---|---|
| soil temperature `TKS`, matric potential `PSISM`, water `THETW`, `VOLWM`, `VOLW`, O2, CO2, CH4, N2, H2 concentrations | `HOUR1`, `WATSUB` and the previous hour's transport | f77src/ecosys_core/nitro.f:220-256, f77src/ecosys_core/nitro.f:306, f77src/ecosys_core/nitro.f:525-531 |
| last hour's total demand for O2, NH4, NO3, NO2, N2O, PO4, DOC, acetate (`*Y`) | `REDIST` (microbes) and `EXTRACT` (roots), copied by `HOUR1` | f77src/ecosys_core/redist.f:4900-4925, f77src/ecosys_core/extract.f:247-255, f77src/ecosys_core/hour1.f:1735-1762 |
| humification and POC fractions `EHUM`, `EPOC`, diffusivity factor `TFND` | `HOUR1` | f77src/ecosys_core/hour1.f:743-749, f77src/ecosys_core/hour1.f:1053-1055, f77src/ecosys_core/hour1.f:1775 |
| thermal offset `OFFSET` | `STARTS`, `WTHR` | f77src/ecosys_core/starts.f:464, f77src/ecosys_core/wthr.f:367 |
| microbial stoichiometry `CNOMC`, `CPOMC`, `FL`, O2 Km `OXKM` | `STARTS` | f77src/ecosys_core/starts.f:128, f77src/ecosys_core/starts.f:209-225 |

| Out of `NITRO` | Meaning | Consumer |
|---|---|---|
| organic pools `OSC`, `ORC`, `OQC`, `OHC`, `OMC` and their N, P | updated in place | every later routine |
| `XNH4S`, `XNO3S`, `XNO2S`, `XH2PS`, `XH1PS` and band versions; `XOQCS`, `XOQNS`, `XOQPS`, `XOQAS` | net mineral and dissolved organic changes (f77src/ecosys_core/nitro.f:3474-3529) | `TRNSFR` sinks (f77src/ecosys_core/trnsfr.f:681-682), `REDIST` |
| `RCO2O`, `RCH4O`, `RH2GO`, `RUPOXO`, `RN2O`, `RN2G`, `XN2GS` | net gas uptake, N2 production, free-living N2 fixation (f77src/ecosys_core/nitro.f:3455-3460, f77src/ecosys_core/nitro.f:3530) | `TRNSFR` (f77src/ecosys_core/trnsfr.f:666-672), `REDIST` |
| `TRINH4`, `TRIPO4` | cumulative net N and P immobilization | output columns `NET_N_MIN`, `NET_P_MIN` (f77src/ecosys_core/outsd.f:444, f77src/ecosys_core/outsd.f:728) |
| microbial demands `ROXYS`, `RINHO`, `RVMX4` and the rest | this hour's demand, for next hour's competition | `REDIST` (f77src/ecosys_core/redist.f:4900-4925) |
| `TOQCK`, `VOLQ`, `TFNQ` | activity, active water, temperature function | `SOLUTE` urea hydrolysis (f77src/ecosys_core/solute.f:150-191) |

## For calibration of the arctic transect case

The first A2MC case is a five-cell hillslope transect whose published explanation for the mid-slope shrub advantage involves faster mineralization and plant N uptake at intermediate soil moisture, and N2 fixation. In this code: net N mineralization is the nonstructural N surplus of each microbial group, so it is set by decomposition, DON uptake and C-limited growth (nitrogen_and_phosphorus_transformations.md). Soil water enters it on the dry side through the water-potential factor `WFNG` and the active-water volume `VOLWZ`, and on the wet side through the O2 limitation `WFN`, which reduces aerobic growth but not the activity that drives decomposition, and through denitrification (environmental_controls_and_rate_constants.md). Free-living fixation by groups 6 and 7 is microbial only, not gated on any plant flag, and is reported in its own output column, separate from symbiotic fixation (n2_fixation_free_living.md). Mineral N is shared with roots through one-hour-lagged demand ratios (microbial_functional_groups.md, extract_plant_soil_exchange.md).

Every rate constant in these pages is hard-coded; none is read from an input file. Calibration through inputs acts on the physical drivers (soil texture, pH, anion exchange capacity, organic C, N and P, litter, the site's mean annual temperature through the thermal offset), documented in `02_inputs_and_initialization/`. Changing a constant is a change to the model source.

## Source observations worth knowing

| Observation | Source |
|---|---|
| decomposition activity `ROQCK` is the O2-unlimited respiration capacity; the lines that would scale it by the O2 factor are commented out | f77src/ecosys_core/nitro.f:768, f77src/ecosys_core/nitro.f:1341-1345 |
| every run with mean annual soil temperature at or below 0 C shifts microbial temperature functions by +4.16 K | f77src/ecosys_core/starts.f:464, f77src/ecosys_core/nitro.f:243 |
| woody litter has the same component decomposition rates as non-woody litter; it is slowed only by a 1000-fold smaller colonization constant | f77src/ecosys_core/nitro.f:175-178 |
| litter mixing between layers runs downward only; the upward branches cannot execute because the block requires a positive mixing fraction | f77src/ecosys_core/nitro.f:3626-3640 |
| litter mixing moves non-woody litter and manure (`K=1,2`) only, not woody litter | f77src/ecosys_core/nitro.f:3627, f77src/ecosys_core/nitro.f:3655 |
| residue-layer NO3 immobilization uses `AMAX1` where its NH4 and P analogs use `AMIN1` | f77src/ecosys_core/nitro.f:1993, f77src/ecosys_core/nitro.f:1946 |
| the `L=NU` aggregation reads residue-layer arrays for `K=3,4` that are never assigned; they are zero only because the GNU build uses `-finit-local-zero` | f77src/ecosys_core/nitro.f:3388-3393, cmake/Modules/set_up_compilers.cmake:52-54 |
| `ROQCD`, the activity of a group, is not reset in the branch for a group with no biomass, so a group present in one layer and absent in the next carries its activity value into the next layer's `ROQCK` | f77src/ecosys_core/nitro.f:539, f77src/ecosys_core/nitro.f:2386-2459, f77src/ecosys_core/nitro.f:2526 |
| fixation demand and mineral N uptake are computed from the same N deficit within one hour | f77src/ecosys_core/nitro.f:1750, f77src/ecosys_core/nitro.f:2128 |
| NO2 oxidizers weight NO2 affinity by NH4 band fractions | f77src/ecosys_core/nitro.f:1059-1060 |
| `WFNG`, `TFNX`, `TFNY`, `TFNG`, `TFNR`, `FRM` are declared `REAL*4` while the build promotes default reals to 8 bytes | f77src/ecosys_core/nitro.f:183, cmake/Modules/set_up_compilers.cmake:56 |
| the header comment assigns `RCCY` to both P and C; the code uses `RCCQ` for P | f77src/ecosys_core/nitro.f:71-72, f77src/ecosys_core/nitro.f:2226 |

## Related folders

- `02_inputs_and_initialization/`: the soil file's organic matter and texture inputs and how the pools and microbial biomass are initialized; the management file's disturbance and fertilizer codes.
- `06_state_update`: `REDIST`, which applies the exported changes and sums the competition totals.
- `08_soil_chemistry`: `SOLUTE`, mineral N and P equilibria and urea hydrolysis.
- `09a_plant_growth_phenology_and_carbon/` and `09b_plant_growth_nutrients_roots_and_turnover/`: `GROSUB`; litterfall is in senescence_litterfall_and_turnover.md and nodule fixation in symbiotic_n2_fixation.md of `09b`.
- `10_plant_exchange`: `UPTAKE`, root nutrient uptake, exudation and root demand.
- `11_outputs_and_checkpoints/`: the output columns `NET_N_MIN`, `NET_P_MIN`, `N2_FIXN`, `N2_FLUX`, `ECO_RH`.
