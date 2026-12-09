**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every parameter of `parameters/cmt_dimground.txt`, in file order: its label as written, the member it becomes, units and meaning as far as the source supports them, and what the ground code does with it.
**Last verified:** 2026-11-19

# Ground dimension parameters (`cmt_dimground.txt`)

## How to read this page

The reader side (how a block is located and parsed, and the labels across all community types) is documented in the parameters topic at [../02_parameters/cmt_dimground.md](../02_parameters/cmt_dimground.md). This page documents what the ground code *does* with each value after it has been read.

A block has 15 data lines. `CohortLookup::assignGroundDimension` asks the parser for exactly 15 lines of the community type's block (src/CohortLookup.cpp:232-234) and pops them in order into 15 members (src/CohortLookup.cpp:238-254). The file is read by position; the `//name:` text on each line is a label. The file holds 37 blocks. Its second header line describes it as "soil microbial activity (BGC) parameters and default initial conditions" (parameters/cmt_dimground.txt:2), which does not describe this file's content.

The list below is taken from the `// CMT20` block, "EML Shrub Tundra" (parameters/cmt_dimground.txt:217-232).

From `CohortLookup`, the values reach the ground code through two routines called once at cohort initialization (src/Cohort.cpp:255, 261):

- `Ground::initParameter` copies snow and soil dimension parameters into the structs `snowdimpar` (`snwpar_dim`, include/parameters.h:250-254) and `soildimpar` (`soipar_dim`, include/parameters.h:155-178) (src/Ground.cpp:267-282);
- `Ground::initDimension` copies the initial thicknesses and the moss type into the horizon objects (src/Ground.cpp:285-294).

## Summary table

| # | File line (CMT20) | Label as written | CMT20 value | `CohortLookup` member | Copied to | Effect in the code |
|---|---|---|---|---|---|---|
| 1 | 218 | `snwdenmax` | 250 | `snwdenmax` | `snowdimpar.denmax` | Density that snow compacts toward; caps snow ice content |
| 2 | 219 | `snwdennew` | 50 | `snwdennew` | `snowdimpar.newden` | Density of a newly created snow layer |
| 3 | 220 | `initsnwthick` | 0. | `initsnwthick` | `snow.thick` | Creates one initial snow layer if positive |
| 4 | 221 | `initsnwdense` | 0. | `initsnwdense` | `snow.dense` | Reported once; not applied to the initial snow layer |
| 5 | 222 | `maxmossthick` | 0.035 | `maxdmossthick` | `soildimpar.maxmossthick`, `soildimpar.minmossthick` | None: neither copy is read |
| 6 | 223 | `initdmossthick` | 0.005 | `initdmossthick` | `moss.thick` | On/off gate for creating the initial moss layer |
| 7 | 224 | `mosstype` | 2 | `mosstype` | `moss.type` | Selects the moss layer's saturated matric potential |
| 8 | 225 | `initfibthick` | 0.147 | `initfibthick` | `organic.shlwthick` | Initial total thickness of the shallow organic horizon |
| 9 | 226 | `inithumthick` | 0.255 | `inithumthick` | `organic.deepthick` | Initial total thickness of the deep organic horizon |
| 10 | 227 | `coefshlwa` | 0.0652 | `coefshlwa` | `soildimpar.coefshlwa` | Coefficient $a$ of the fibric carbon-thickness relation |
| 11 | 228 | `coefshlwb` | 0.7080 | `coefshlwb` | `soildimpar.coefshlwb` | Exponent $b$ of the fibric relation |
| 12 | 229 | `coefdeepa` | 0.0545 | `coefdeepa` | `soildimpar.coefdeepa` | Coefficient $a$ of the humic relation |
| 13 | 230 | `coefdeepb` | 0.9750 | `coefdeepb` | `soildimpar.coefdeepb` | Exponent $b$ of the humic relation |
| 14 | 231 | `coefminea` | 0.0996 | `coefminea` | `soildimpar.coefminea` | Coefficient of the initial mineral carbon profile |
| 15 | 232 | `coefmineb` | 0.7810 | `coefmineb` | `soildimpar.coefmineb` | Exponent of the initial mineral carbon profile |

## The parameters one by one

### 1. `snwdenmax`

- **Label:** `//snwdenmax:max.snowdensity(kg/m3)//None` (parameters/cmt_dimground.txt:218).
- **Member:** `CohortLookup::snwdenmax`, commented "max. snow bulk density: kg snow /m3" (include/CohortLookup.h:75); read at src/CohortLookup.cpp:238; copied to `snowdimpar.denmax` (src/Ground.cpp:269, with the comment `kg/m3`).
- **Use:**
  - `SnowLayer::updateDensity`: the daily compaction relaxes each snow layer's density toward it, $\rho \leftarrow (\rho - \rho_{max})\,e^{-0.24} + \rho_{max}$, and caps the result at it (src/SnowLayer.cpp:40-44).
  - The same routine sets the layer's `maxice = denmax * dz` and `maxliq = maxice` (src/SnowLayer.cpp:46-47).
  - `Snow_Env` sets `maxice = dz * denmax` for a new snow layer and for snow layers restored from restart data (src/Snow_Env.cpp:245, 278).
- **Consequence:** because thickness is recomputed as `ice / rho` after each density update (src/SnowLayer.cpp:52), a larger value gives a thinner aged snow pack for the same water equivalent.

### 2. `snwdennew`

- **Label:** `//snwdennew:new(min.)snowdensity(kg/m3)//None` (parameters/cmt_dimground.txt:219).
- **Member:** `CohortLookup::snwdennew` (include/CohortLookup.h:76); read at src/CohortLookup.cpp:239; copied to `snowdimpar.newden` (src/Ground.cpp:270). The comment on the member's declaration repeats "max. snow bulk density" from the line above it; the file label and the code's use say new-snow density.
- **Use:**
  - `Ground::constructSnowLayers`: thickness of a new snow layer is `extramass / newden`, and the layer's density is set to `newden` (src/Ground.cpp:939-940, 945, 958).
  - `Ground::updateSnowHorizon`: in the branch for snow mass not yet forming a layer, `snow.dense = newden` and `snow.coverage = extramass / newden / snow.mindz[1]` (src/Ground.cpp:922-924). As noted on [snow_layers_and_fronts.md](snow_layers_and_fronts.md), that branch follows a reset of `extramass` in the same call.

### 3. `initsnwthick`

- **Label:** `//initsnwthick:initialsnowthickness(m)//None` (parameters/cmt_dimground.txt:220).
- **Member:** `CohortLookup::initsnwthick`, "initial snow thickness (m)" (include/CohortLookup.h:78); read at src/CohortLookup.cpp:240; copied to `snow.thick` (src/Ground.cpp:286).
- **Use:** `Ground::initSnowSoilLayers` creates a single `SnowLayer` with `dz = snow.thick` if the value is positive; the comment reads "only ONE snow layer input assummed, if any" (src/Ground.cpp:423-428).
- **Shipped values:** 0 in all 37 blocks, so no pixel starts with snow when initialized from parameters.

### 4. `initsnwdense`

- **Label:** `//initsnwdense:initialsnowdensity(kg/m3)//None` (parameters/cmt_dimground.txt:221).
- **Member:** `CohortLookup::initsnwdense`, "initial snow bulk density: kg snow /m3" (include/CohortLookup.h:79); read at src/CohortLookup.cpp:241; copied to `snow.dense` (src/Ground.cpp:287).
- **Use:** the only read of that copy is `retrieveSnowDimension`, which writes `snow.dense` into the cohort's snow dimension struct at the end of `initLayerStructure` (src/Ground.cpp:346, 1180). The first later call of `updateSnowHorizon` resets and recomputes `snow.dense` (src/Ground.cpp:893, 918-928).
- **Not done:** the initial snow layer's own density `rho` is not set from this parameter. `initSnowSoilLayers` assigns only `dz` (src/Ground.cpp:425-427), and `Snow_Env::initializeNewSnowState` then computes the layer's ice as `dz * rho` (src/Snow_Env.cpp:246) with `rho` still at the missing value from the `Layer` constructor (src/Layer.cpp:27). With the shipped value of parameter 3 (0 everywhere) no initial snow layer exists and this is not exercised.

### 5. `maxmossthick`

- **Label:** `//maxmossthick:max.mossthickness(m)//None` in the CMT20 block (parameters/cmt_dimground.txt:222); other blocks word it "max. dead moss thickness", for example the CMT00 block (parameters/cmt_dimground.txt:9).
- **Member:** the label is `maxmossthick` but the member is `CohortLookup::maxdmossthick` (include/CohortLookup.h:83); read at src/CohortLookup.cpp:243.
- **Copied to:** `soildimpar.maxmossthick = chtlu->maxdmossthick` and `soildimpar.minmossthick = chtlu->maxdmossthick * 0.050` (src/Ground.cpp:272-273).
- **Use:** none. Neither `soildimpar.maxmossthick` nor `soildimpar.minmossthick` is read anywhere in `src/` or `include/`; their only occurrences are the struct declaration (include/parameters.h:158-159, 173) and the two assignments above. The moss layer's thickness is fixed at 0.01 m where it is created (src/Ground.cpp:403, 1208) and is never limited by this parameter. Changing this value does not change a run.

### 6. `initdmossthick`

- **Label:** `//initdmossthick:initialdeadmossthickness(m)//None` (parameters/cmt_dimground.txt:223). Several other blocks add "(not using anymore)" to the label.
- **Member:** `CohortLookup::initdmossthick` (include/CohortLookup.h:84); read at src/CohortLookup.cpp:244; copied to `moss.thick` (src/Ground.cpp:289).
- **Use:** `Ground::initSnowSoilLayers` creates a moss layer only if `moss.thick > 0.0` and at least one PFT has positive `vegcov` (src/Ground.cpp:390-400). The thickness of the created layer is the hard-coded 0.01 m, not this value (src/Ground.cpp:402-407). After construction `moss.thick` is recomputed from the layers by `updateSoilHorizons` (src/Ground.cpp:805, 841).
- **Consequence:** the value acts as a switch (zero or positive). Its magnitude has no effect. With the `dsl` module on, a 0.01 m moss layer is created at the first yearly update even if this switch left the column without one (src/Ground.cpp:1204-1210); see [dynamic_organic_layers.md](dynamic_organic_layers.md).

### 7. `mosstype`

- **Label:** `//mosstype:// moss type (1: sphagnum; 2: feathermoss; 3: other)` (parameters/cmt_dimground.txt:224).
- **Member:** `CohortLookup::mosstype`, an `int` (include/CohortLookup.h:85); read at src/CohortLookup.cpp:245; copied to `moss.type` (src/Ground.cpp:290).
- **Use:**
  - Passed to the `MossLayer` constructor at construction (src/Ground.cpp:411), from restart (src/Ground.cpp:523) and when a moss layer is created later (src/Ground.cpp:1190, 1210). There it selects the saturated matric potential: -10 mm for 1, -120 mm for 2, -50 mm for any other value; saturated conductivity and `bsw` are the same for all (src/MossLayer.cpp:35-47).
  - `Cohort::updateMonthly_DIMgrd` replaces `ground.moss.type` with a non-vascular PFT's code when the value is 0 or less and the cohort has a non-vascular PFT (src/Cohort.cpp:895-906).
- **Shipped values:** 1, 2 and 3, and 0 in three blocks. A value of 0 falls in the "other" branch of the constructor (-50 mm) until the replacement above happens.
- **Note:** the struct `soistate_dim` has a `mosstype` member commented "1: sphagnum, 0: feathermoss" (include/states.h:165), a different coding from the file's; `Ground::retrieveSoilDimension` does not assign it (src/Ground.cpp:1926-2011).

### 8. `initfibthick`

- **Label:** `//initfibthick:meters//None` (parameters/cmt_dimground.txt:225).
- **Member:** `CohortLookup::initfibthick` (include/CohortLookup.h:88); read at src/CohortLookup.cpp:247; copied to `organic.shlwthick` (src/Ground.cpp:291).
- **Use:** `Ground::initSnowSoilLayers` passes it to `organic.ShlwThickScheme` (src/Ground.cpp:374), which divides it into up to three fibric layers by the table at src/Organic.cpp:19-64; one `OrganicLayer` of type 1 is created per entry (src/Ground.cpp:384-387). The initial carbon of those layers is then set from their depth by `Soil_Bgc::initOslayerCarbon` using parameters 10 and 11 (src/Soil_Bgc.cpp:464-467).
- **Worked example, CMT20:** 0.147 m falls in the 0.10 to 0.15 band, giving three layers of 0.02, 0.04 and 0.087 m (src/Organic.cpp:39-43).

### 9. `inithumthick`

- **Label:** `//inithumthick://None` (parameters/cmt_dimground.txt:226). No unit in this label; the code treats it like parameter 8, in meters (src/Ground.cpp:375, comment "humthick in m").
- **Member:** `CohortLookup::inithumthick` (include/CohortLookup.h:89); read at src/CohortLookup.cpp:248; copied to `organic.deepthick` (src/Ground.cpp:292).
- **Use:** passed to `organic.DeepThickScheme` (src/Ground.cpp:375), which divides it into up to three humic layers relative to the thickness of the bottom fibric layer (src/Organic.cpp:87-121); one `OrganicLayer` of type 2 per entry (src/Ground.cpp:379-382).
- **Worked example, CMT20:** the bottom fibric layer is 0.087 m; 0.255 m is less than three times that (0.261 m), so the humic horizon starts as a single layer of 0.255 m (src/Organic.cpp:88-92).

### 10 and 11. `coefshlwa`, `coefshlwb`

- **Labels:** `//coefshlwa://None`, `//coefshlwb://None` (parameters/cmt_dimground.txt:227-228). No unit or description in the file.
- **Members:** `CohortLookup::coefshlwa`, `coefshlwb`, both commented "carbon vs thick" (include/CohortLookup.h:91-92); read at src/CohortLookup.cpp:249-250; copied to `soildimpar.coefshlwa`, `soildimpar.coefshlwb` (src/Ground.cpp:275-276).
- **Use:** the coefficient $a$ and exponent $b$ of the power law between cumulative carbon and depth in the shallow organic horizon,

$$C = 10^{4}\,a\,(100\,T)^{b},\qquad T = \frac{1}{100}\left(\frac{C}{10^{4}\,a}\right)^{1/b}$$

with $C$ in gC/m$^2$ and $T$ in m, so that $a$ is in gC/cm$^2$ per cm$^{b}$ (src/Ground.cpp:2093-2094, 2116-2117). They are used:
  - in the yearly thickness update of fibric layers (src/Ground.cpp:2145-2146);
  - when a fibric layer is split, to apportion carbon by depth (src/Ground.cpp:2193-2194);
  - for the thickness of a newly created first fibric layer (src/Ground.cpp:1339);
  - in `Soil_Bgc::initOslayerCarbon`, for the initial carbon of fibric layers (src/Soil_Bgc.cpp:464-467).
- **Worked example, CMT20:** $a = 0.0652$, $b = 0.708$ assign $10^{4}\times0.0652\times14.7^{0.708} \approx 4372$ gC/m$^2$ to the initial 0.147 m horizon.
- **Note:** a commented-out assertion in the source records that the fitted $b$ "should be ... constrained to >= 1" (src/Ground.cpp:2088-2089). It is not enforced, and the CMT20 value is below 1.

### 12 and 13. `coefdeepa`, `coefdeepb`

- **Labels:** `//coefdeepa://None`, `//coefdeepb://None` (parameters/cmt_dimground.txt:229-230).
- **Members:** `CohortLookup::coefdeepa`, `coefdeepb`, "carbon vs thick" (include/CohortLookup.h:94-95); read at src/CohortLookup.cpp:251-252; copied to `soildimpar.coefdeepa`, `soildimpar.coefdeepb` (src/Ground.cpp:278-279).
- **Use:** the same power law for the deep organic horizon:
  - yearly thickness update of humic layers (src/Ground.cpp:2150-2151);
  - apportioning carbon when a humic layer is split (src/Ground.cpp:2198-2199);
  - the carbon threshold for creating a first humic layer, $C_{min} = 10^{4}\,a\,(100\times0.02)^{b}$ (src/Ground.cpp:1465);
  - the thickness of humic layers after fire, including former fibric layers that were converted (src/Ground.cpp:1771-1785);
  - `Soil_Bgc::initOslayerCarbon`, for the initial carbon of humic layers (src/Soil_Bgc.cpp:469-472).
- **Worked example, CMT20:** $a = 0.0545$, $b = 0.975$ assign about 12,817 gC/m$^2$ to the initial 0.255 m horizon, and give a creation threshold $C_{min} \approx 1071$ gC/m$^2$.

### 14 and 15. `coefminea`, `coefmineb`

- **Labels:** `//coefminea://None`, `//coefmineb://None` (parameters/cmt_dimground.txt:231-232).
- **Members:** `CohortLookup::coefminea`, `coefmineb`, commented "carbon density vs ham" (include/CohortLookup.h:97-98); read at src/CohortLookup.cpp:253-254; copied to `soildimpar.coefminea`, `soildimpar.coefmineb` (src/Ground.cpp:280-281).
- **Use in the ground code:** none beyond the copy. No routine of `src/Ground.cpp` or of the layer classes reads them.
- **Use elsewhere:** `Soil_Bgc::initMslayerCarbon` uses them once, to set the initial carbon of the mineral layers from the cumulative depth $d$ (m) below the top of the mineral horizon: $C(d) = 10^{4}\,a\,(100\,d)^{b}$, each layer receiving the increment over its thickness, split among the four pools by equilibrium fractions, provided the increment exceeds 0.01 and $d \le 2$ m; otherwise the layer's pools are set to 0 (src/Soil_Bgc.cpp:545-562). That routine belongs to the soil biogeochemistry topic.

## Ground dimensions that are not in the file

These values shape the column but are constants in the source, not parameters.

| Quantity | Value | Where |
|---|---|---|
| Thickness of a moss layer when created | 0.01 m | src/Ground.cpp:403, 1208 |
| Total rock thickness | 50.0 m | src/Ground.cpp:294 |
| Rock layer thicknesses | 2, 4, 8, 16, 20 | include/layerconst.h:20 |
| Mineral layer thicknesses (15 layers) | 0.1 to 1.0 | include/layerconst.h:14 |
| Shallow organic layer division bands | table | src/Organic.cpp:19-64 |
| Deep organic layer division rule | table | src/Organic.cpp:87-121 |
| Minimum thickness for forming a deep organic layer, `MINDEPTHICK` | 0.02 m | include/layerconst.h:36, used at src/Ground.cpp:1465, 1471 |
| `MINSLWTHICK` | 0.02 m | include/layerconst.h:34; used only for a value that is not read (src/Ground.cpp:1328) |
| `soildimpar.minshlwthick` | 0.010 m | src/Ground.cpp:274; never read |
| `soildimpar.mindeepthick` | 0.005 m | src/Ground.cpp:277; never read ("FIX: Unused???", include/parameters.h:166) |
| Snow layer minimum and maximum thicknesses | table | src/Snow.cpp:5-21 |
| Snow compaction rate constant | 0.24 per day | src/SnowLayer.cpp:37-40 |

Mineral texture is not in this file either: percent sand, silt and clay are read per pixel from the soil texture input file (src/MineralInfo.cpp:16-18). A commented-out loop in the reader shows that per-layer mineral texture was once expected at the end of each block (src/CohortLookup.cpp:256-268).

## Which parameters matter for calibration

Stated strictly from what the code reads:

- **Change the run:** `snwdenmax`, `snwdennew` (snow thickness and therefore insulation), `mosstype` (one hydraulic property of the moss layer), `initfibthick`, `inithumthick` (initial organic layering and, through the power law, initial organic carbon), `coefshlwa`, `coefshlwb`, `coefdeepa`, `coefdeepb` (initial organic carbon; organic thickness every year when `dsl` is on), `coefminea`, `coefmineb` (initial mineral carbon only).
- **Act only as a switch:** `initdmossthick` (zero versus positive).
- **No effect at this commit:** `maxmossthick`; `initsnwdense` beyond one reported value; `initsnwthick` at its shipped value of 0.
