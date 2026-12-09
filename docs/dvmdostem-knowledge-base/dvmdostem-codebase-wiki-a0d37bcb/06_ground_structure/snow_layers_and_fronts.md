**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Construction, ablation, division and combination of snow layers, the daily snow density and thickness update, and the bookkeeping of freezing and thawing fronts, whole-column thermal state and the drainage layer, as done in `src/Ground.cpp`, `src/SnowLayer.cpp` and `src/Snow.cpp`.
**Last verified:** 2026-11-19

# Snow layers and fronts

## Part 1: snow layers

### What a snow layer is

A `SnowLayer` is a `Layer` with `tkey = I_SNOW`, `isSnow = true` and `frozen = 1`; its liquid water, maximum liquid, carbon pools and `cfrac` are set to the missing value (src/SnowLayer.cpp:9-22). The quantities `Ground.cpp` works with are thickness `dz` (m), ice mass `ice` (kg/m2), density `rho` (kg/m3) and `age` (years) (include/Layer.h:43-49, 83).

Thermal properties of a snow layer (used by the temperature solver, another topic):

- Thermal conductivity, the same for the frozen and unfrozen calls: $tc = \max(0.04,\ 2.9\times10^{-6}\,\rho^{2})$ (src/SnowLayer.cpp:96-100). The comment attributes it to "Goodrich 1982"; an alternative from "Jordan 1991" is commented out (src/SnowLayer.cpp:90-95), and a third, `getThermCond5Sturm` (src/SnowLayer.cpp:74-85), is defined but its two calls are commented out (src/SnowLayer.cpp:60, 69).
- Volumetric heat capacity, the same for all three calls: $SHCICE \cdot ice / dz$, or 0 when `dz` is 0 (src/SnowLayer.cpp:111-121).

### The snow horizon object and its thickness limits

`Ground::snow` (include/Ground.h:61) is a `Snow` object holding the totals of the snow pack (include/Snow.h:14-26): `age`, `numl`, `thick`, `dense`, `swe`, `extramass` ("snow mass not yet reaches a minimum thickness for a snow-layer", kg/m2), `coverage`, and three arrays of length `MAX_SNW_LAY` = 6 (include/layerconst.h:4): `dz`, `maxdz`, `mindz`.

The `Snow` constructor fills the limit tables (src/Snow.cpp:3-23):

| Array index | `mindz` (m) | `maxdz` (m) | Lines |
|---|---|---|---|
| 0 | 0.005 | 0.10 | src/Snow.cpp:5-6 |
| 1 | 0.045 | 0.15 | src/Snow.cpp:8-9 |
| 2 | 0.075 | 0.33 | src/Snow.cpp:11-12 |
| 3 | 0.165 | 0.69 | src/Snow.cpp:14-15 |
| 4 | 0.345 | 1.00 | src/Snow.cpp:17-18 |
| 5 | 0.670 | 100 | src/Snow.cpp:20-21 |

`Ground.cpp` indexes these tables with the layer index `indl`: `snow.maxdz[currl->indl]` (src/Ground.cpp:1008) and `snow.mindz[currl->indl]` (src/Ground.cpp:1074, 1094). `indl` starts from 1 at the top layer (include/Layer.h:41, src/Ground.cpp:756-761). The top snow layer is therefore compared with the row of array index 1 (minimum 0.045 m, maximum 0.15 m), the second with index 2, and so on; the row of index 0 is never read in `Ground.cpp`, and a sixth snow layer (`indl` = 6) would index one element past the end of the six-element arrays. The code has no comment on this offset.

`Snow::reset` zeroes the totals, including `extramass`, and sets `dz[]` to missing (src/Snow.cpp:44-57). `Snow::setSnowThicknesses` (src/Snow.cpp:28-42) has no caller in `src/` or `include/`.

### The daily sequence

All snow restructuring is driven from `Snow_Env::updateDailyM` (src/Snow_Env.cpp:9-76), in this order:

1. The day's snow input `dsmass` is snow throughfall plus snow drip plus the uncovered fraction of snowfall (src/Snow_Env.cpp:15-17); 1 mm of water is taken as 1 kg/m2 (src/Snow_Env.cpp:19).
2. If the top layer is not snow and its temperature is above 0.01, all of `dsmass` is counted as melt and `snow.extramass` is set to 0. Otherwise `constructSnowLayers(dsmass, tsurface)` is called (src/Snow_Env.cpp:22-33).
3. If the top layer is snow, surface fluxes and melt are computed by `Snow_Env` (src/Snow_Env.cpp:39-45).
4. `constructSnowLayers(-dsmass, tsurface)` with `dsmass` now equal to sublimation plus melt removes that mass (src/Snow_Env.cpp:48-52).
5. `combineSnowLayers()`, then `divideSnowLayers()` (src/Snow_Env.cpp:59, 65).
6. `updateSnowLayerPropertiesDaily()`, `updateSnowHorizon()`, `checkWaterValidity()` (src/Snow_Env.cpp:72-74).

After each of steps 2, 4 and 5, `resortGroundLayers()` is called if the routine reported a change (src/Snow_Env.cpp:30-31, 54-55, 61-62, 67-68).

### Adding and removing snow: `constructSnowLayers`

`constructSnowLayers(dsmass, tdrv)` (src/Ground.cpp:932-995) first adds `dsmass` to `snow.extramass` (src/Ground.cpp:934), then acts on the sign of `extramass`.

**Accumulation** (`extramass > 0`, src/Ground.cpp:938-967). The thickness of the new snow is

$$dz_{new} = \frac{extramass}{\rho_{new}}$$

with $\rho_{new}$ = `snowdimpar.newden` (src/Ground.cpp:939-940).

- If the top layer is already snow, a new `SnowLayer` is created with `age = 0`, `rho = newden`, that thickness, `ice = extramass`, `frozen = 1` and temperature `tdrv`; it is inserted on top, `extramass` is set to 0 and the routine returns true (src/Ground.cpp:942-952). So every day with net positive `extramass` on an existing pack adds a new top layer, however thin; the thin layer is dealt with by the combination step.
- If there is no snow and the top layer's temperature is 0 or below, the same layer is created, without an explicit `age` assignment (the `Layer` constructor sets age 0, src/Layer.cpp:24) (src/Ground.cpp:953-966).
- If there is no snow and the top layer is warmer than 0, nothing is created and `extramass` is left as it is by this routine (src/Ground.cpp:954-967). It does not survive the day: see `updateSnowHorizon` below.

**Ablation** (`extramass < 0`, src/Ground.cpp:968-992). The amount to remove is `ablat = -extramass`, and `extramass` is reset to 0. While the top layer is snow and `ablat` is at least its ice mass, the whole layer is removed and its ice subtracted from `ablat`; the loop stops when the top layer is soil (src/Ground.cpp:973-984). If a snow layer remains on top, its thickness is scaled by the fraction of ice left and its ice reduced:

$$dz \leftarrow dz\,\frac{ice - ablat}{ice},\qquad ice \leftarrow ice - ablat$$

(src/Ground.cpp:988-991). Ablation left over after all snow is gone is discarded, since `extramass` was already zeroed.

The return value is true when a layer was created or a whole layer removed; partial removal alone returns false (src/Ground.cpp:952, 965, 978, 994).

### Dividing a thick layer: `divideSnowLayers`

`divideSnowLayers` (src/Ground.cpp:997-1059) walks down from the top until the first soil layer. For a snow layer with `dz > snow.maxdz[indl]` (src/Ground.cpp:1008):

- **Snow below.** Half of the layer's thickness, liquid and ice is moved into the layer below, whose density is recomputed as `ice/dz` (src/Ground.cpp:1009-1016). The comment says the layer below is assumed to meet its own limit.
- **No snow below** and `indl+1 < MAX_SNW_LAY-1`, that is `indl` of 3 or less (src/Ground.cpp:1018):
  - if half the thickness exceeds `snow.mindz[indl+1]`, the layer is halved and a clone carrying the other half is inserted below (src/Ground.cpp:1019-1029);
  - otherwise, if `dz - maxdz[indl] >= mindz[indl+1]`, the layer is cut to its maximum and the excess thickness, liquid and ice go into a new layer below (src/Ground.cpp:1030-1047).
  After either, indices are updated and the scan restarts from the top (src/Ground.cpp:1027-1029, 1045-1047).
- **No snow below** and `indl` of 4 or more: the scan stops (src/Ground.cpp:1049-1051).

`SnowLayer::clone` copies `liq`, `ice`, `dz`, `age` and `rho` (src/SnowLayer.cpp:28-34); temperature is copied separately (src/Ground.cpp:1025, 1039).

### Merging a thin layer: `combineSnowLayers`

`combineSnowLayers` (src/Ground.cpp:1061-1132) walks down from the top while a next layer exists, and stops at the first soil layer (src/Ground.cpp:1068, 1126-1128). A snow layer with `dz < snow.mindz[indl]` is merged and removed, and the scan restarts (src/Ground.cpp:1074, 1094):

| Position of the thin layer | Where its liquid, ice and thickness go | Lines |
|---|---|---|
| Top layer, snow below | Into the layer below; density recomputed as `ice/dz`; age set to the mean of the two ages | src/Ground.cpp:1075-1080 |
| Top layer, no snow below (the only snow layer) | Its ice is added to `snow.extramass`; the layer is removed | src/Ground.cpp:1081-1086 |
| Other layer, snow below | Into whichever of the layer below and the layer above is thinner (below if strictly thinner, otherwise above); density recomputed | src/Ground.cpp:1095-1107 |
| Other layer, no snow below | Into the layer above; density recomputed | src/Ground.cpp:1108-1113 |

Only the first case updates the age. In the second case the pack disappears as a layer and its ice is placed in `extramass`; the liquid of the removed layer is not transferred. `updateSnowHorizon`, called later in the same daily sequence, resets `extramass` to 0 (see below).

### Daily ageing, compaction and thickness

`updateSnowLayerPropertiesDaily` (src/Ground.cpp:1134-1148) does three things to each snow layer from the top:

1. `advanceOneDay`: `age += 1/365` (src/Layer.cpp:68-70).
2. `SnowLayer::updateDensity(&snowdimpar)` (src/SnowLayer.cpp:36-48): density relaxes toward the maximum density,

$$\rho \leftarrow (\rho - \rho_{max})\,e^{-0.24} + \rho_{max}$$

with $\rho_{max}$ = `snwpar->denmax`; the exponent is `-tao/tao1*adjust` with `tao = tao1 = 86400` s and `adjust = 0.24`, commented "corresponding to e-folding time of 4 days" (src/SnowLayer.cpp:37-40). The result is capped at $\rho_{max}$ (src/SnowLayer.cpp:42-44). The routine also sets `maxice = denmax * dz` and `maxliq = maxice` (src/SnowLayer.cpp:46-47).
3. `SnowLayer::updateThick`: $dz = ice/\rho$ (src/SnowLayer.cpp:51-53).

So compaction is a function of time only: a layer's thickness shrinks as its density approaches the maximum, and its ice mass is unchanged by these steps.

### Horizon totals: `updateSnowHorizon`

`updateSnowHorizon` (src/Ground.cpp:892-929) calls `snow.reset()` and then walks upward from the first soil layer over the snow layers. For each it sets the layer's `z` to the cumulative snow thickness up to and including that layer (src/Ground.cpp:900-901), stores `dz` in `snow.dz[]` with index 0 at the bottom of the pack (src/Ground.cpp:903-904), and accumulates the count, the thickness, the water equivalent `swe` as the sum of `ice`, and the largest layer age (src/Ground.cpp:902-911). Then (src/Ground.cpp:918-928):

| Case | `snow.dense` | `snow.coverage` |
|---|---|---|
| `snow.thick > 0` | `swe / thick` | 1 |
| no layer, `extramass > 0` | `snowdimpar.newden` | `extramass / newden / snow.mindz[1]` |
| otherwise | 0 | 0 |

`snow.reset()`, the first statement of this routine (src/Ground.cpp:893), sets `extramass` to 0 along with the other totals (src/Snow.cpp:44-57). Two things follow from the code as written. The second row of the table tests `extramass > 0` after that reset on the same call, so it cannot be true there. And any mass left in `extramass` by `constructSnowLayers` or `combineSnowLayers` earlier in the day is zeroed here, before `Snow_Env::updateSnowEd` reads it (src/Snow_Env.cpp:73-75, 218). The source has no comment on this.

`retrieveSnowDimension` copies per-layer `dz`, `age`, `rho`, `poro` from the top down and the totals `olds` (age), `thick`, `numsnwl`, `dense`, `extramass` into the cohort's `snwstate_dim` (src/Ground.cpp:1151-1182).

### Snow at start-up

- From parameters: one `SnowLayer` is created if the initial snow thickness is positive, with only `dz` assigned (src/Ground.cpp:424-428). `Snow_Env::initializeNewSnowState` then sets its ice to `dz * rho` (src/Snow_Env.cpp:246), and `rho` at that point is still the missing value from the `Layer` constructor (src/Layer.cpp:27), because neither the `SnowLayer` constructor nor `initSnowSoilLayers` assigns it. The initial snow density parameter is copied only to `snow.dense` (src/Ground.cpp:287). All 37 blocks of `parameters/cmt_dimground.txt` set the initial snow thickness to 0, so this path does not run with the shipped parameters.
- From restart data: one layer per positive `DZsnow`, with thickness, age and density from the restart arrays (src/Ground.cpp:535-549).

## Part 2: fronts

### Representation

A front is a depth at which the soil changes between frozen and unfrozen. `Ground` stores the fronts in two parallel deques (include/Ground.h:88-96):

- `frontsz`: front depths "in order from top to bottom: distance from ground soil surface";
- `frontstype`: `1` = freezing front, "front with upper frozen/lower unfrozen"; `-1` = thawing front, "front with upper unfrozen/lower frozen".

The header states the invariant that the two kinds alternate with depth (include/Ground.h:95-96). Two fixed arrays `frntz[MAX_NUM_FNT]` and `frnttype[MAX_NUM_FNT]`, with `MAX_NUM_FNT` = 10 (include/layerconst.h:28), mirror the deques (include/Ground.h:86-87). Per layer, the consequence of the fronts is the pair `frozen` (1, 0, -1) and `frozenfrac` (include/Layer.h:74-75).

### Who moves the fronts

`Ground.cpp` does not compute front movement. The Stefan solver pushes, pops and edits the deques directly (for example src/Stefan.cpp:296-297, 309-310, 646-649), and that belongs to the soil thermal topic. The deques are filled in two other places:

- `Ground::set_state_from_restartdata` clears them and appends each restart front with positive depth using `push_back`, preserving the stored order (src/Ground.cpp:552-567).
- `Soil_Env::initializeState` clears them, scans the non-snow layers from the top, and wherever a layer's `frozen` differs from the next layer's records a front at `z + 0.9999 dz` with type equal to the upper layer's `frozen` (src/Soil_Env.cpp:170-186). It then inserts the recorded fronts with `push_front` in scan order (src/Soil_Env.cpp:190-195), so when more than one front is found the deque holds them deepest first, the reverse of the order the header describes.

What `Ground.cpp` does is keep the fronts consistent when the column's geometry changes, and translate them into per-layer state.

### Shifting fronts when thickness changes

`adjustFrontsAfterThickchange(depth, thickadding)` (src/Ground.cpp:1805-1821) adds `thickadding`, which may be negative, to every front whose depth is at or below `depth` (src/Ground.cpp:1809-1813), then removes fronts from the top of the deque while the first one is at depth 0 or above (src/Ground.cpp:1817-1820).

| Caller | Arguments | Situation |
|---|---|---|
| `getOslThickness5Carbon` | layer top depth, new minus old thickness | An organic layer's thickness recomputed from carbon (src/Ground.cpp:2161) |
| `redivideMossLayers` | 0, new moss thickness | A moss layer created on top (src/Ground.cpp:1217) |
| `adjustSoilAfterburn` | 0, minus the removed thickness | A burned-out top layer removed (src/Ground.cpp:1728) |

The creation of a first fibric or first humic layer does not call it (src/Ground.cpp:1335-1381, 1470-1498).

### From fronts to a layer's frozen state

`getLayerFrozenstatusByFronts(soill)` (src/Ground.cpp:1827-1895) is used whenever a layer is split, merged or created (src/Ground.cpp:1360, 1548-1549, 1663, 1686).

- **No fronts in the column.** The layer is unfrozen (`frozen = -1`, `frozenfrac = 0`) if its temperature is above 0, otherwise frozen (`frozen = 1`, `frozenfrac = 1`) (src/Ground.cpp:1832-1840).
- **Fronts exist, none inside this layer.** For each front at or above the layer top, `frozen = -frontstype`, so the lowest such front decides (below a freezing front the soil is unfrozen). At the first front below the layer bottom, `frozen = frontstype` and the loop ends (above a freezing front the soil is frozen). `frozenfrac` is 1 or 0 accordingly (src/Ground.cpp:1850-1869).
- **One or more fronts inside this layer.** `frozen = 0`. The frozen thickness is accumulated front by front: for a freezing front, the stretch from the previous front in the layer (or the layer top) down to it is frozen; for a thawing front that is the last front in the deque, or whose successor lies below the layer, the stretch from it to the layer bottom is frozen. `frozenfrac` is the frozen thickness over `dz` (src/Ground.cpp:1871-1892).

The test for "a front inside this layer" uses closed bounds, `frontsz >= z && frontsz <= z + dz` (src/Ground.cpp:1845), while the loop that processes such fronts uses an open lower bound, `fntz > z` (src/Ground.cpp:1877). A front exactly at the layer top passes the first test and is skipped by the second.

### Validation: `checkFrontsValidity`

`checkFrontsValidity` (src/Ground.cpp:2223-2280):

1. removes fronts from the top of the deque while the first is at or above the top of the first soil layer (src/Ground.cpp:2226-2229);
2. removes fronts from the bottom while the last is at or below `lstsoill->z + 0.9999 * lstsoill->dz` (src/Ground.cpp:2232-2235), so no front is kept in the rock;
3. copies the first `MAX_NUM_FNT` fronts into `frntz` and `frnttype` and fills the rest with missing values, logging a warning if two adjacent fronts have the same type (src/Ground.cpp:2239-2254);
4. logs a warning for any soil layer that contains a front but whose `frozen` is not 0 (src/Ground.cpp:2259-2279).

It corrects only by removing out-of-range fronts; the two consistency problems are reported, not repaired. It is called from `setFstLstFrontLayers` (src/Ground.cpp:751), `combineTwoSoilLayersU2L` (src/Ground.cpp:1664), `updateWholeFrozenStatus` (src/Ground.cpp:2020) and `updateOslThickness5Carbon` (src/Ground.cpp:2079).

### Front layers, whole-column state and drainage

`setFstLstFrontLayers` (src/Ground.cpp:722-752) sets `fstfntl` to the first soil layer, searching down from `fstsoill`, with `frozen == 0`, and, if one was found, `lstfntl` to the last such soil layer searching up from the bottom. Both are `NULL` when no layer is partially frozen. These are located from the layers' `frozen` flags, not from the deques.

`updateWholeFrozenStatus` (src/Ground.cpp:2013-2021) sets `ststate`: if there is no front layer, the `frozen` value of the first soil layer (1 or -1); otherwise 0. The header describes `ststate` as "0: partially frozen, 1: totally frozen, -1: totally unfrozen" (include/Ground.h:109-110). `Soil_Env` calls it at the end of the daily thermal update (src/Soil_Env.cpp:305) and reads `ststate` to decide whether to run the Stefan solver (src/Soil_Env.cpp:284-294).

`setDrainL` (src/Ground.cpp:1898-1923) chooses the layer and depth of subsurface drainage, called daily before the soil moisture update (src/Cohort.cpp:638-639). It starts from `draindepth = 0`, `drainl = NULL`, then:

| Condition | `drainl` | `draindepth` | Lines |
|---|---|---|---|
| `ststate == 0`, first soil layer not fully frozen, a front layer exists and is not moss, top front is freezing (`frnttype[0] == 1`) | `fstfntl` | top of that layer, `fstfntl->z` | src/Ground.cpp:1903-1908 |
| same, but top front is thawing | `fstfntl` | the front depth `frntz[0]` | src/Ground.cpp:1910-1913 |
| `ststate == -1` (column fully thawed) | `lstsoill` | bottom of the soil column, `lstsoill->z + lstsoill->dz` | src/Ground.cpp:1916-1921 |
| anything else, including a fully frozen column | `NULL` | 0 | src/Ground.cpp:1900-1901 |

### Water checks tied to the frozen state

`checkWaterValidity` (src/Ground.cpp:2283-2358) walks from the top to the first rock layer. It sets `ice` and `liq` to 0 where their magnitude is below 1e-9 (src/Ground.cpp:2289-2295); every other finding is only a logged warning: negative ice or liquid (src/Ground.cpp:2297-2300); liquid in a fully frozen layer, or ice exceeding `maxice` by more than 0.01 (src/Ground.cpp:2302-2320); ice in a fully thawed layer, or liquid above `maxliq` in soil (src/Ground.cpp:2322-2332); and, for a partially frozen soil layer, liquid or ice above the pore space left by the other phase (src/Ground.cpp:2334-2349). It changes no state beyond the two zeroings.
