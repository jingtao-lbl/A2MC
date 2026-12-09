**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Plant growth, second half: topic map for `f77src/ecosys_core/grosub.f` from line 5140 to its end at line 10269 (root and mycorrhizal growth, symbiotic N2 fixation, nutrient limitation and remobilization, senescence and litterfall, death, reseeding and disturbance), and the map from plant-type fields to these processes
**Last verified:** 2026-11-27

# 09b Plant growth: nutrients, roots and turnover

`GROSUB` (`f77src/ecosys_core/grosub.f:2`, "all plant biological transformations", `f77src/ecosys_core/grosub.f:4`) is called every hour after `HFUNC` and `UPTAKE` and before `EXTRACT` (`f77src/ecosys_driver/soil.f:125`, `f77src/ecosys_driver/soil.f:132`, `f77src/ecosys_driver/soil.f:138`, `f77src/ecosys_driver/soil.f:144`). It is one 10,269-line subroutine. The sibling section `09a_plant_growth_phenology_and_carbon` documents `hfunc.f` and `grosub.f` up to the secondary-root budget; this section starts at line 5140, the first section boundary after line 5100 (the comment `SECONDARY ROOT LITTERFALL CAUSED BY REMOBILIZATION`, `f77src/ecosys_core/grosub.f:5140`), and runs to `END` (`f77src/ecosys_core/grosub.f:10269`). The canopy N2-fixation block (`f77src/ecosys_core/grosub.f:4370-4716`) lies in the sibling's range and is documented here as well, because it shares its model and constants with the root nodules. Uptake by roots and the stomatal and canopy exchange are in `10_plant_exchange`; decomposition of the litter produced here is in `07_soil_biology`.

## Pages

| Page | What it covers |
|---|---|
| [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) | The hourly carbon budget of a root axis in a layer (maintenance, growth, deficit-driven senescence), secondary and primary extension, descent and withdrawal across layers, the draw of root C into storage, the geometry handed to `UPTAKE`, mycorrhizae |
| [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) | The `INTYP` gate, root nodules and canopy cyanobacteria, the rate array `FXRN`, bacterial respiration, fixation, decomposition and senescence, the carbon cost of fixed N, host exchange, outputs |
| [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) | Organ N:C and P:C from the plant-type file and their wood weighting, N and P limits on root growth, recycling fractions on senescence, root-to-storage transfer, the concentration-gradient exchanges among branches, stalk reserves, shoot and roots |
| [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) | The litterfall arrays and their indices, litter chemistry by plant type, woody versus non-woody, routing by `IBTYP` and `IGTYP`, dead branches and roots, standing dead |
| [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) | Living flags and death rules, reseeding of dead perennials and dormant seeds, harvest, grazing, herbivory, fire, tillage, the plant C, N, P balance checks |
| [parameter_to_process_map.md](parameter_to_process_map.md) | Every plant-type field that acts in this half of `grosub.f`, the process it moves, the line where it acts, and the hard-coded constants a calibration may need to expose |

## Line map of grosub.f from 5140 to 10269

| Lines | Section (source comment) | Page |
|---|---|---|
| 5140-5266 | secondary root litterfall, pool update, respiration, extension, axis number | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| 5269-6070 | primary root budget, extension, layer crossing, withdrawal, nodule move on withdrawal | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| 6072-6097 | draw from root nonstructural pool when storage is depleted | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| 6098-6197 | root and mycorrhizal length, density, volume, radius, area for `UPTAKE` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| 6199-6220 | seed dimensions; death on storage exhaustion | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| 6222-6569 | root N2 fixation (rhizobia) | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) |
| 6572-6664 | exchange among branch pools and among stalk reserves | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| 6666-6715 | root-mycorrhiza exchange | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| 6716-6748 | root nonstructural C, N, P to seasonal storage in perennials | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| 6750-6777 | root and nodule totals, respiration totals | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| 6779-6896 | shoot-root exchange (`PTSHT`) | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| 6898-6960 | branch and root totals; dead-plant soil exchange | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| 6962-8311 | harvest, grazing, herbivory, fire: shoot, roots, nodules, storage | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| 8313-8715 | tillage | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| 8717-9032 | dead branches: reset, litterfall, recovery to storage; living flags | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| 9034-9193 | dead roots and nodules | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| 9195-9419 | whole-plant litterfall at death, reset, reseeding | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| 9421-9594 | plant totals from branches, roots, nodules; soil-plant exchange totals | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md), [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| 9596-10092 | standing-dead harvest, removal accounting, manure, fire emissions, disturbance litterfall | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| 10095-10111 | dormant seed activation | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| 10113-10169 | standing-dead fall, litterfall totals, standing-dead totals | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| 10170-10269 | plant C, N, P balances; end | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |

## What a calibration of a nutrient-limited tundra case needs from this section

The first A2MC case is an arctic hillslope where the published study attributes a deciduous N2-fixing shrub's mid-slope advantage to N uptake and to symbiotic fixation "primed by increased root carbon allocation". In this code those words map onto specific mechanisms:

- **Root carbon allocation** is not a partition coefficient. It is the concentration-gradient exchange between each branch and each root layer at rate `PTSHT`, weighted by the layer's root sink strength and by a 0.667 root:shoot balance (`f77src/ecosys_core/grosub.f:6780-6896`). See [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md).
- **Fixation primed by root carbon**: root nonstructural C feeds the nodule nonstructural pool at `FXRN(INTYP)`, nodule respiration is limited by that pool, and fixation takes the share of surplus respiration claimed by the bacteria's N deficit at 5 g C per g N (`f77src/ecosys_core/grosub.f:6298-6353`, `f77src/ecosys_core/grosub.f:6531-6565`). See [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md).
- **N and P limitation of growth** acts through the nonstructural N:C and P:C of each pool (`CNPG`, `FNP`) against the plant-type ratios `CNRT`, `CPRT`, `CNND`, `CPND` (`f77src/ecosys_core/grosub.f:5331-5432`).
- **Root turnover** is a carbon balance, not a rate: roots shed litter only when their nonstructural C cannot pay maintenance (`f77src/ecosys_core/grosub.f:5478-5539`). See [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md).
- **Turnover type** `IBTYP` sets how fast root reserves move to storage (a factor of 1000 between 0 or 1 and 2), whether roots and stalks are woody, and where dead stalks go (`f77src/ecosys_core/grosub.f:6732`, `f77src/ecosys_core/grosub.f:337-349`, `f77src/ecosys_core/grosub.f:8845-8859`). See [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md).
- **Perennial survival** depends on seasonal storage: storage at zero kills the plant, and a dead perennial reseeds the next day (`f77src/ecosys_core/grosub.f:6216-6220`, `f77src/ecosys_core/grosub.f:9409-9417`). See [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md).

## Related pages

- Plant-type file, field by field: [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md); machine-readable: `../../ecosys_input_fields_8e15619.yaml`.
- Initial plant state (seed, root placement, derived constants): [initialization.md](../02_inputs_and_initialization/initialization.md).
- Outputs fed by this section (`ROOT_C`, `NDL_C`, `NDL_N`, `TL_N_FIXED`, `LITTER_C`, `STG_DEAD_C`, `DNS_RT_*`): [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md); hourly `N2_FIXN`: [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md).

## Source surprises found in this half (summary)

Each is stated with its citations on the page named.

| Surprise | Page |
|---|---|
| Primary root length and mass appear to be added twice to the totals that set root length density and area | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| A primary root crossing a layer boundary sends all of the hour's growth to the next layer | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `IDTHRN` is never incremented, so one death test reduces to "no root axis" | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| Fire litter on woody plants multiplies the surface woody litter instead of adding to it (`f77src/ecosys_core/grosub.f:10048-10049`) | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| Grazing overwrites the surface N and P litter accumulators; `BALP` double counts one standing-dead P component | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| `INTYP` values 1 to 3 (and 4 to 6) differ only in the host-bacteria exchange rate | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) |
| Canopy fixation reaches the daily `TL_N_FIXED` but not the hourly `N2_FIXN` | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) |
| The root woody N and P litter fractions use the root ratio where the stalk ratio is used elsewhere | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `grosub.f` has CRLF line endings | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
