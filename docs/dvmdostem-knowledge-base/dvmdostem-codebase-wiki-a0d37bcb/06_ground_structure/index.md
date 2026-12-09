**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the ground structure topic: the `Ground` class, the layer classes, the horizon bookkeeping classes, and the parameters of `parameters/cmt_dimground.txt`.
**Last verified:** 2026-11-18

# Ground structure (dynamic organic soil layers)

## What this topic covers

`Ground` is the class that owns the vertical column of a pixel: snow on top, then moss, shallow (fibric) organic, deep (humic) organic and mineral soil layers, then rock at the bottom. The file header states its purpose as "used to manipulate the structure of snow and soil layers" (src/Ground.cpp:4). `Ground` inherits from `DoubleLinkedList` (include/Ground.h:48), so the column is a doubly linked list of `Layer` objects reached from `toplayer` and `botlayer` (include/DoubleLinkedList.h:18-20).

The topic is the *structure* of that column: which layers exist, how thick they are, how they are created, split, merged and removed, and how the positions of freezing and thawing fronts are kept consistent when thicknesses change. The physics that runs on the column (heat conduction, the Stefan front solver, Richards-equation water movement, decomposition) belongs to other topics; this topic documents only what `Ground.cpp` and the layer classes do, and names the callers.

The "dynamic organic soil" of the model's name is implemented here: once a year, when the module switch `dsl` is on, the thickness of every fibric and humic layer is recomputed from the carbon the layer holds, and the organic horizons are then re-divided into layers (src/Cohort.cpp:887-912).

## Pages

| Page | Contents |
|---|---|
| [layer_classes_and_the_ground_column.md](layer_classes_and_the_ground_column.md) | The `Layer` class hierarchy and what each layer type sets; the linked list; the horizon bookkeeping objects (`Snow`, `Moss`, `Organic`, `MineralInfo`, `SoilParent`); the first/last pointers; construction of the column from parameters and from restart data. |
| [dynamic_organic_layers.md](dynamic_organic_layers.md) | The carbon-to-thickness relation and its inverse, the yearly thickness update, the division schemes for the shallow and deep organic horizons, creation of a new moss, fibric or humic layer, splitting and combining, the adjustment after fire, and the `dsl` switch. |
| [snow_layers_and_fronts.md](snow_layers_and_fronts.md) | Construction, ablation, division and combination of snow layers; the daily density and thickness update; the freezing and thawing front deques and the routines that keep them valid; the drainage layer. |
| [ground_parameters.md](ground_parameters.md) | Every parameter of `parameters/cmt_dimground.txt` in file order: label, the `CohortLookup` member it is read into, and where the code uses it. |

## Files of this topic

| File | Lines | Role |
|---|---|---|
| `src/Ground.cpp` | 2,554 | The `Ground` class: every routine listed below. |
| `include/Ground.h` | 217 | Declaration of `Ground` and of the `LayerVariableProfile` template (include/Ground.h:39-46). |
| `include/Ground.ipp` | 47 | The template member `get_variable_bylayer` (include/Ground.ipp:22). |
| `src/Layer.cpp`, `include/Layer.h` | 184, 114 | Base class of all layers: list pointers, type flags, geometry, thermal and hydrological state, carbon pools. |
| `src/SoilLayer.cpp`, `include/SoilLayer.h` | 136, 34 | Base class of moss, organic and mineral layers: heat capacity, thermal conductivity, albedo, matric potential, derived properties. |
| `src/MossLayer.cpp`, `include/MossLayer.h` | 56, 20 | Moss layer. |
| `src/OrganicLayer.cpp`, `include/OrganicLayer.h` | 75, 21 | Fibric (type 1) and humic (type 2) organic layers, and `humify`. |
| `src/MineralLayer.cpp`, `include/MineralLayer.h` | 104, 27 | Mineral layer with properties computed from percent sand and clay. |
| `src/ParentLayer.cpp`, `include/ParentLayer.h` | 72, 35 | Rock (soil parent material) layer. |
| `src/SnowLayer.cpp`, `include/SnowLayer.h` | 122, 38 | Snow layer: density ageing, thickness, thermal conductivity. |
| `src/DoubleLinkedList.cpp`, `include/DoubleLinkedList.h` | 136, 34 | Insert and remove operations of the list. |
| `src/Snow.cpp`, `include/Snow.h` | 59, 32 | Snow horizon summary and the per-layer minimum and maximum thickness tables. |
| `src/Moss.cpp`, `include/Moss.h` | 22, 22 | Moss horizon summary. |
| `src/Organic.cpp`, `include/Organic.h` | 161, 41 | Organic horizon summary and the two layer-division schemes. |
| `src/MineralInfo.cpp`, `include/MineralInfo.h` | 80, 36 | Mineral horizon summary: layer thicknesses and texture. |
| `src/SoilParent.cpp`, `include/SoilParent.h` | 27, 23 | Rock horizon summary. |
| `include/layerconst.h` | 38 | The layer-count limits and default thicknesses used throughout (not in the owned list, but every limit of this topic is defined there). |
| `parameters/cmt_dimground.txt` | 641 | 37 community-type blocks of 15 parameter lines each. |

## Routines of `src/Ground.cpp`, grouped by purpose

Line numbers are the line of the function definition.

### Construction, parameters and reporting

| Routine | Line | What it does |
|---|---|---|
| `soildesc2tag` (free function) | src/Ground.cpp:25 | Formats a type tag for the layer report. |
| `layer2pointertag` (free function) | src/Ground.cpp:40 | Returns `<-` when a layer is the one a first/last pointer points to, ` x` when the pointer is not set. |
| `Ground::Ground(MineralInfo mi)` | src/Ground.cpp:52 | Stores the `MineralInfo`; the body is empty, so it does not set the first/last pointers to `NULL`. This is the constructor `Cohort` uses (src/Cohort.cpp:81). |
| `Ground::Ground()` | src/Ground.cpp:56 | Sets all first/last pointers to `NULL` and `rocklayercreated` to false. |
| `Ground::~Ground` | src/Ground.cpp:73 | Calls `cleanAllLayers`. |
| `layer_report_string()` | src/Ground.cpp:79 | Calls the next routine with `"all"`. |
| `layer_report_string(const std::string&)` | src/Ground.cpp:114 | Builds a text table of the column; column groups `depth`, `thermal`, `hydro`, `CN`, `ptr`, `desc`, `all` (src/Ground.cpp:129-142). Used only in log messages. |
| `initParameter` | src/Ground.cpp:267 | Copies the snow and soil dimension parameters from `CohortLookup` into `snowdimpar` and `soildimpar`. |
| `initDimension` | src/Ground.cpp:285 | Copies the initial snow, moss and organic thicknesses and the moss type from `CohortLookup`; sets the rock thickness to 50 m. |
| `setBgcData` | src/Ground.cpp:2547 | Stores the pointer to the biogeochemistry data. |
| `setCohortLookup` | src/Ground.cpp:2551 | Stores the pointer to the parameter lookup. |

### Building the column

| Routine | Line | What it does |
|---|---|---|
| `initLayerStructure` | src/Ground.cpp:329 | Removes any existing layers, builds rock, then soil and snow layers, re-indexes, and copies the structure to the cohort data. |
| `initRockLayers` | src/Ground.cpp:350 | Creates the `ParentLayer` objects. |
| `initSnowSoilLayers` | src/Ground.cpp:362 | Creates mineral, deep organic, shallow organic, moss and snow layers, each inserted at the front, so the column is built from the bottom up. |
| `set_state_from_restartdata` | src/Ground.cpp:431 | Rebuilds the whole column, and the front deques, from a `RestartData` object. |
| `cleanSnowSoilLayers` | src/Ground.cpp:2360 | Removes every layer above the first rock layer. Its only call is in a branch that cannot be reached (src/Ground.cpp:333-337). |
| `cleanAllLayers` | src/Ground.cpp:2377 | Walks the list from the top removing layers. |
| `cleanRockLayers` | src/Ground.cpp:2388 | Removes the bottom layer. |

### Indexing and horizon bookkeeping

| Routine | Line | What it does |
|---|---|---|
| `resortGroundLayers` | src/Ground.cpp:577 | Calls the seven routines below in a fixed order; called after every structural change. |
| `setFstLstSoilLayer` | src/Ground.cpp:588 | Finds the first and last layer with `isSoil`. |
| `setFstLstMineLayers` | src/Ground.cpp:616 | Finds the first and last mineral layer. |
| `setFstLstMossLayers` | src/Ground.cpp:642 | Finds the first and last moss layer, starting at the first soil layer. |
| `setFstLstShlwLayers` | src/Ground.cpp:667 | Finds the first and last fibric layer and records the last one's thickness in `organic.lstshlwdz`. |
| `setFstLstDeepLayers` | src/Ground.cpp:695 | Finds the first and last humic layer. |
| `setFstLstFrontLayers` | src/Ground.cpp:722 | Finds the first and last soil layer whose `frozen` is 0 (a layer that contains a front), then calls `checkFrontsValidity`. |
| `updateLayerIndex` | src/Ground.cpp:754 | Numbers all layers (`indl`) and the soil layers (`solind`), both from 1. |
| `updateLayerZ` | src/Ground.cpp:774 | Recomputes the depth `z` of the top of each layer from the thicknesses. |
| `updateSoilHorizons` | src/Ground.cpp:803 | Recomputes the layer counts, total thicknesses and per-layer thickness arrays of the `moss`, `organic` and `mineralinfo` objects from the list. |
| `retrieveSoilDimension` | src/Ground.cpp:1926 | Copies the soil structure into a `soistate_dim` struct of the cohort data. |
| `retrieveSnowDimension` | src/Ground.cpp:1151 | Copies the snow structure into a `snwstate_dim` struct. |

### Dynamic organic layers

| Routine | Line | What it does |
|---|---|---|
| `updateOslThickness5Carbon` | src/Ground.cpp:2028 | Walks the organic layers from the top and sets each layer's thickness from the cumulative carbon of its horizon. |
| `thicknessFromCarbon` | src/Ground.cpp:2087 | $T = (C/a)^{1/b}$ with unit conversions. |
| `carbonFromThickness` | src/Ground.cpp:2110 | $C = a\,T^{b}$ with unit conversions. |
| `getOslThickness5Carbon` | src/Ground.cpp:2130 | Thickness of one layer from the cumulative carbon at its top and bottom; rescales water; shifts fronts. |
| `getOslCarbon5Thickness` | src/Ground.cpp:2179 | Carbon of one layer from the depth of its top and bottom within its horizon; rescales the four carbon pools. |
| `redivideSoilLayers` | src/Ground.cpp:1189 | Calls the three routines below, then `checkWaterValidity`. |
| `redivideMossLayers` | src/Ground.cpp:1197 | Creates a 0.01 m moss layer when none exists. |
| `redivideShlwLayers` | src/Ground.cpp:1253 | Merges all fibric layers into one and re-divides it, or creates a first fibric layer. |
| `redivideDeepLayers` | src/Ground.cpp:1387 | Merges all humic layers into one and re-divides it, or creates a first humic layer. |
| `splitOneSoilLayer` | src/Ground.cpp:1510 | Splits a lower layer off an existing one: geometry, temperature, frozen state, water and carbon. |
| `combineTwoSoilLayersL2U` | src/Ground.cpp:1668 | Merges a lower layer into the one above it. |
| `combineTwoSoilLayersU2L` | src/Ground.cpp:1644 | Merges an upper layer into the one below it. No call to it exists in `src/` or `include/`. |
| `adjustSoilAfterburn` | src/Ground.cpp:1694 | Restructures the column after a fire. |

### Snow layers

| Routine | Line | What it does |
|---|---|---|
| `constructSnowLayers` | src/Ground.cpp:932 | Adds a snow layer from accumulated snowfall, or removes snow for melt and sublimation. |
| `divideSnowLayers` | src/Ground.cpp:997 | Divides a snow layer thicker than its maximum. |
| `combineSnowLayers` | src/Ground.cpp:1061 | Merges a snow layer thinner than its minimum into a neighbour. |
| `updateSnowLayerPropertiesDaily` | src/Ground.cpp:1134 | Ages each snow layer by a day, updates its density and then its thickness. |
| `updateSnowHorizon` | src/Ground.cpp:892 | Recomputes the snow horizon totals: layer count, thickness, water equivalent, age, density, coverage. |
| `checkSnowLayer` | include/Ground.h:129 | Declared only. There is no definition in `src/Ground.cpp`. |

### Fronts, thermal state and drainage

| Routine | Line | What it does |
|---|---|---|
| `adjustFrontsAfterThickchange` | src/Ground.cpp:1805 | Shifts every front at or below a depth by a thickness change; drops fronts that reach the surface. |
| `getLayerFrozenstatusByFronts` | src/Ground.cpp:1827 | Sets one layer's `frozen` and `frozenfrac` from the front deques. |
| `checkFrontsValidity` | src/Ground.cpp:2223 | Drops fronts outside the soil column, copies the deques into the fixed arrays `frntz` and `frnttype`, and logs warnings on inconsistencies. |
| `updateWholeFrozenStatus` | src/Ground.cpp:2013 | Sets `ststate`, the thermal state of the whole column. |
| `setDrainL` | src/Ground.cpp:1898 | Chooses the drainage layer and depth from the thermal state and the top front. |

### Checks and queries

| Routine | Line | What it does |
|---|---|---|
| `checkWaterValidity` | src/Ground.cpp:2283 | Zeroes ice and liquid smaller than 1e-9 in magnitude and logs warnings for water contents inconsistent with the frozen state. |
| `getCarbonForDepthRange` | src/Ground.cpp:2405 | Sum of the four carbon pools between two depths, starting at the first fibric layer. Called by `Runner` for the soil carbon depth outputs (src/Runner.cpp:5137, 5174, 5211, 5248). |
| `getVWCAtDepth` | src/Ground.cpp:2466 | Linear interpolation of volumetric water content at a depth. No call to it exists in `src/` or `include/`; `Runner` uses `EnvData::getVWCAtDepthFromArray` instead (src/Runner.cpp:6493). |
| `getTempAtDepth` | src/Ground.cpp:2510 | Linear interpolation of temperature at a depth. No call to it exists in `src/` or `include/`; `Runner` uses `EnvData::getTempAtDepthFromArray` instead (src/Runner.cpp:6073). |
| `get_variable_bylayer` | include/Ground.ipp:22 | Returns one `Layer` member for every soil and rock layer, with type key, thickness and depth. |

## Who calls `Ground`, and when

| Caller | Call | When |
|---|---|---|
| `Cohort` constructor | `Ground(mineral_info)` (src/Cohort.cpp:78-81) | Once per pixel, with texture read from the soil texture file. |
| `Cohort::initialize_internal_pointers` (src/Cohort.cpp:147) | `setBgcData`, `setCohortLookup` (src/Cohort.cpp:155-156) | Once. |
| `Cohort::initialize_state_parameters` (src/Cohort.cpp:230) | `initParameter` (src/Cohort.cpp:255), `initDimension` (src/Cohort.cpp:261), `initLayerStructure` (src/Cohort.cpp:285) | When a cohort is initialized from parameters. |
| `Cohort::set_state_from_restartdata` (src/Cohort.cpp:1349) | `Ground::set_state_from_restartdata` (src/Cohort.cpp:1354) | When the cohort state is set from restart data. |
| `Cohort::updateMonthly_DIMgrd` (src/Cohort.cpp:878) | `updateOslThickness5Carbon`, `redivideSoilLayers` (src/Cohort.cpp:889, 909), `retrieveSoilDimension` (src/Cohort.cpp:915) | Every month; the first two only in month index 0 and only when `dsl` is on (src/Cohort.cpp:887). |
| `Cohort::updateMonthly_Fir` (src/Cohort.cpp:765) | `adjustSoilAfterburn` (src/Cohort.cpp:809) | After a burn, once the burned carbon pools have been written back to the layers. |
| `Cohort::updateMonthly_Env` (src/Cohort.cpp:433), daily loop | `setDrainL` (src/Cohort.cpp:638), `retrieveSnowDimension` (src/Cohort.cpp:660-661, called twice in a row) | Every day. |
| `Snow_Env::updateDailyM` | `constructSnowLayers`, `combineSnowLayers`, `divideSnowLayers`, `updateSnowLayerPropertiesDaily`, `updateSnowHorizon`, `checkWaterValidity` (src/Snow_Env.cpp:28-74) | Every day. |
| `Soil_Env` | `setFstLstFrontLayers` (src/Soil_Env.cpp:198, 297), `updateWholeFrozenStatus` (src/Soil_Env.cpp:305), `checkWaterValidity` (src/Soil_Env.cpp:205, 302) | At initialization and every day. |
| `Stefan` | Reads and writes `frontsz` and `frontstype` directly (for example src/Stefan.cpp:296-297, 309-310) and calls `setFstLstFrontLayers` (src/Stefan.cpp:106) | Every day. |

## Limits defined in `include/layerconst.h`

| Constant | Value | Meaning in the source comment | Line |
|---|---|---|---|
| `MAX_SNW_LAY` | 6 | Maximum number of snow layers | include/layerconst.h:4 |
| `MAX_MOS_LAY` | 1 | Maximum number of moss layers | include/layerconst.h:6 |
| `MAX_SLW_LAY` | 3 | Maximum number of shallow organic layers | include/layerconst.h:8 |
| `MAX_DEP_LAY` | 3 | Maximum number of deep organic layers | include/layerconst.h:9 |
| `MAX_MIN_LAY` | 15 | Maximum number of mineral layers | include/layerconst.h:13 |
| `MINETHICK` | 0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.3, 0.3, 0.3, 0.3, 0.5, 0.5, 1.0, 1.0 | Default mineral layer thicknesses (the source gives no unit on this line; `MineralInfo::dz` is commented as meters at include/MineralInfo.h:24) | include/layerconst.h:14 |
| `MINEZONE` | 2, 6, 14 | Last mineral layer index (from 0) of each of three zones | include/layerconst.h:15 |
| `MAX_ROC_LAY` | 5 | Maximum number of rock layers | include/layerconst.h:19 |
| `ROCKTHICK` | 2, 4, 8, 16, 20 | Rock layer thicknesses | include/layerconst.h:20 |
| `MAX_SOI_LAY` | 22 (1 + 3 + 3 + 15) | Maximum number of soil layers | include/layerconst.h:23 |
| `MAX_GRN_LAY` | 33 (6 + 22 + 5) | Maximum number of ground layers | include/layerconst.h:26 |
| `MAX_NUM_FNT` | 10 | Maximum number of fronts | include/layerconst.h:28 |
| `MINSLWTHICK` | 0.02 | Minimum thickness (m) for forming a shallow organic layer | include/layerconst.h:34 |
| `MINDEPTHICK` | 0.02 | Minimum thickness (m) for forming a deep organic layer | include/layerconst.h:36 |

## Things a reader should not assume

- The moss layer is not dynamic. `updateOslThickness5Carbon` has an empty branch for moss (src/Ground.cpp:2053-2063), and `redivideMossLayers` only creates a layer when none exists (src/Ground.cpp:1204, 1248). See [dynamic_organic_layers.md](dynamic_organic_layers.md).
- Mineral layers are never added or removed. The source comment says so (src/Ground.cpp:614-615) and no routine of `Ground.cpp` creates a `MineralLayer` outside the two construction routines (src/Ground.cpp:365, 492).
- There are no buried organic horizons. The searches for fibric and humic layers stop at the first mineral layer (src/Ground.cpp:686-688, 713-715).
- `Ground.cpp` does not compute temperature, water movement or decomposition. It only redistributes existing temperature, water and carbon when layers are split, merged or resized.
- Several members and routines exist with no effect on a run: `checkSnowLayer` (declared only), `combineTwoSoilLayersU2L`, `getVWCAtDepth`, `getTempAtDepth` (no callers), and four of the ten members of `soildimpar` (see [ground_parameters.md](ground_parameters.md)).
