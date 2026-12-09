**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Plant growth, part A: phenology (`hfunc.f`, all 889 lines) and the carbon, structure, allocation and shoot-turnover half of `grosub.f` (lines 1 to 5267); topic map, reading order, coverage boundary with sections 09b and 10
**Last verified:** 2026-11-27

# 09a Plant growth: phenology and carbon

This section documents how ecosys decides when a plant grows (phenology in `HFUNC`) and what it does with carbon each hour (the first half of `GROSUB`): CO2 fixation per leaf node, respiration, the carbon-deficit path, partitioning to organs, the stalk reserve and seasonal storage, seed production, and shoot senescence and litterfall. Every claim cites a line of ecosys commit `8e15619314a09668ccac0b515783b023cdb6dab6`, with paths relative to the ecosys source root. The plant-type file is ecosys's main calibration surface, so every page names the plant-type fields that move its processes, and [parameter_to_process_map.md](parameter_to_process_map.md) collects them in one table, each linked to its row in [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md).

## Pages

| Page | What it answers |
|---|---|
| [phenology_hfunc.md](phenology_hfunc.md) | When a plant is active, emerges, adds branches and root axes; node initiation and leaf appearance; the ten growth-stage dates; floral initiation and photoperiod; the leafout and leafoff hour counters for evergreen, cold-deciduous, drought-deciduous and combined types; how GROSUB and STOMATE close the cycle |
| [branch_node_and_canopy_structure.md](branch_node_and_canopy_structure.md) | Array dimensions; the single-branch limit for `IBTYP` 1 to 3; node slots and concurrent node growth; specific leaf area, petiole and internode extension; canopy height and layers; stalk sapwood; woody fractions |
| [carbon_balance_and_respiration.md](carbon_balance_and_respiration.md) | The hourly branch C budget; temperature and water-stress functions; C3 and C4 fixation per node and the fixed CO2 conductance of bryophytes; maintenance, growth and N-assimilation respiration; canopy N2-fixing bacteria; secondary-root and mycorrhizal respiration and growth |
| [allocation_storage_and_reproduction.md](allocation_storage_and_reproduction.md) | Partitioning coefficients by stage and every rule that changes them; growth yields and organ N, P; the stalk reserve and seasonal storage with all flows; leafout storage mobilization; seed number, size and grain fill |
| [senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md) | Litterfall arrays; resorption coefficients; oldest-leaf turnover; the deficit and autumn senescence cascade down to branch death; spring reset, end-of-season litterfall, self-seeding |
| [parameter_to_process_map.md](parameter_to_process_map.md) | Every plant-type field read in these lines, the process it moves and where; the type flags as path selectors; the calibration-critical subset for the arctic hillslope case |

## The hour, in the order the code runs it

1. `HFUNC` (f77src/ecosys_driver/soil.f:125): activation and planting, nonstructural concentrations, emergence, branch and root-axis addition, node and stage progress, leafout and leafoff counters (f77src/ecosys_core/hfunc.f:49-886).
2. `UPTAKE` (f77src/ecosys_driver/soil.f:132): canopy energy and water balance, root uptake, growth temperature functions `TFN3`, `TFN4` (f77src/ecosys_core/uptake.f:932-962); `STOMATE`, called from there, sets carboxylation capacities and the photosynthesis gate `FDBK`. Documented in `10_plant_exchange`.
3. `GROSUB` (f77src/ecosys_driver/soil.f:138), first half, per plant type: litter arrays zeroed (f77src/ecosys_core/grosub.f:206-223); woody fractions, maintenance temperature functions, root-axis multiplier and water-stress functions (f77src/ecosys_core/grosub.f:337-441); then per branch (f77src/ecosys_core/grosub.f:448-4717): partitioning, growth yields, fixation, respiration, organ growth on nodes, oldest-leaf turnover, the deficit and autumn senescence cascade, leaf N recovery, canopy layers and sapwood, seed set and grain fill, spring and fall resets, end-of-season litterfall, storage flows, canopy N2-fixing bacteria; then roots per layer to the end of the secondary-root update (f77src/ecosys_core/grosub.f:4718-5267).

## Coverage boundary

`grosub.f` (10269 lines) is one subroutine. This section stops at line 5267, the end of the secondary-root state update inside the root-layer loop; line 5268 begins primary-root extension. Lines 4718 to 5267 (root uptake respiration, root sink strengths, secondary-root respiration, growth and senescence) are documented here only for their carbon terms. From line 5268 on (primary roots, root nodules for `INTYP` 1 to 3, root-shoot and root-mycorrhiza exchange, root-to-storage transfer, plant totals, harvest, grazing, fire and tillage) see `09b_plant_growth_nutrients_roots_and_turnover`; canopy energy, water, stomata and nutrient uptake are in `10_plant_exchange`. Soil litter decomposition of what these pages send to `CSNC` is in `07_soil_biology`.

## Findings a calibrator should know first

1. A plant type with `IBTYP` 1, 2 or 3 is simulated as one branch (f77src/ecosys_core/hfunc.f:48; f77src/ecosys_core/hfunc.f:272).
2. None of the partitioning constants (0.725 leaf, 0.275 petiole, 0.60 stalk, 0.30 reserve, and so on) is a plant-type input (f77src/ecosys_core/grosub.f:469-531).
3. A carbon deficit is paid by consuming structure, lowest leaves first, then reserves, stalk and storage, and finally kills a perennial branch; leaf litter is 1 to 5 times the deficit (f77src/ecosys_core/grosub.f:2311-3025).
4. Cold-deciduous leafout counts hours above `TCZ` (about 1 °C for `ZTYPI=1`) and leafoff hours below `TCX` (about 8 °C); leafoff counting needs floral initiation, which a canopy above the snowpack gets on the first shortening day (f77src/ecosys_core/hfunc.f:685-731; f77src/ecosys_core/hfunc.f:426-430; f77src/ecosys_core/startq.f:283-285).
5. Autumn leaf drop of cold-deciduous types runs only in hours with canopy temperature below `CTC` (f77src/ecosys_core/grosub.f:607-610; f77src/ecosys_core/grosub.f:2311-2316).
6. Bryophytes (`IGTYP=0`) fix CO2 through a conductance set by `RSMX` alone (f77src/ecosys_core/grosub.f:433-434; f77src/ecosys_core/grosub.f:1125-1126).
7. Stalk litter assignments overwrite the non-woody litter slot with the woody one, a likely typo that breaks the plant C, N, P balance on the hours it runs (f77src/ecosys_core/grosub.f:2795-2800).
8. One leafout window releases about half of the seasonal storage C, whatever the temperature, if nothing else draws on storage meanwhile (`1-exp(-GVMX*ATRPX)`, f77src/ecosys_core/grosub.f:164; f77src/ecosys_core/grosub.f:3992-4016).

## Sources read

`f77src/ecosys_core/hfunc.f` in full; `f77src/ecosys_core/grosub.f` lines 1 to 5308; and, to confirm inputs and consumers, `f77src/ecosys_driver/soil.f` lines 100 to 150, `f77src/ecosys_core/startq.f` lines 66 to 135, 240 to 300, 330 to 470, `f77src/ecosys_core/uptake.f` lines 920 to 976 and 2718 to 2746, `f77src/ecosys_core/stomate.f` lines 120 to 185 and 562 to 578, `f77src/ecosys_core/day.f` lines 175 to 192, `f77src/ecosys_core/readq.f` lines 57 to 70, `f77src/ecosys_core/parameters.h`, and the declarations in `blk1cp.h` and `blk3.h`.
