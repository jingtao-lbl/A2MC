**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** How the thickness of the organic horizons follows their carbon, the layer-division schemes, when moss, fibric and humic layers are created, split, merged or removed, the limits on layer count and thickness, the adjustment after fire, and the `dsl` switch.
**Last verified:** 2026-11-19

# Dynamic organic layers

## Summary

- Once a year, in the first month, and only when the module switch `dsl` is on, the thickness of every fibric and humic layer is recomputed from the carbon it holds, and the organic horizons are then re-divided into layers (src/Cohort.cpp:887-912).
- The relation between carbon and thickness is a power law fitted per horizon, with two coefficients per horizon read from `parameters/cmt_dimground.txt`: `coefshlwa`, `coefshlwb` for the shallow (fibric) horizon and `coefdeepa`, `coefdeepb` for the deep (humic) horizon (src/Ground.cpp:275-279).
- The relation applies to the *cumulative* carbon of a horizon measured from the top of that horizon, not to one layer in isolation (src/Ground.cpp:2132-2136).
- The moss layer is **not** dynamic: its thickness is never computed from carbon (src/Ground.cpp:2053-2063). A 0.01 m moss layer is created if none exists (src/Ground.cpp:1204-1210).
- Mineral layers never change thickness or number (src/Ground.cpp:614-615).
- A fire triggers its own restructuring, `adjustSoilAfterburn`, which is not conditioned on `dsl` (src/Cohort.cpp:778, 809).

## The switch: `dsl`

`dsl` is a per-stage setting of the run configuration. `ModelData` reads `stage_settings.<stage>.dsl` for the five stages into `pr_dsl`, `eq_dsl`, `sp_dsl`, `tr_dsl`, `sc_dsl` (src/ModelData.cpp:51, 60, 69, 78, 87). At the start of each stage `TEM.cpp` copies the stage's value into the active flag with `set_dslmodule` (src/TEM.cpp:655, 701, 766, 827, 885). The flag's own default is off (src/ModelData.cpp:171). In the shipped `config/config.js` it is `false` for the pre-run stage and `true` for the other four (config/config.js:72, 82, 92, 102, 112). The calibration controller can also toggle it at run time through the command `dsl` (src/CalController.cpp:83, 728).

`Cohort::updateMonthly` passes the flag to `updateMonthly_DIMgrd` every month (src/Cohort.cpp:393). That routine is commented "Dynamic Soil Layer Module Function" (src/Cohort.cpp:877) and does the following (src/Cohort.cpp:878-925):

1. Every month, regardless of the switch: `soilbgc.assignCarbonBd2LayerMonthly()` copies the soil carbon pools from the biogeochemistry data onto the layers (src/Cohort.cpp:884).
2. Only if `dslmodule && currmind==0`, with the comment "only update the thickness at begin of year, since it is a slow process" (src/Cohort.cpp:886-887):
   - `ground.updateOslThickness5Carbon(ground.fstsoill)` (src/Cohort.cpp:889);
   - if the cohort has a non-vascular PFT and `ground.moss.type <= 0`, a moss type is chosen from the PFTs (src/Cohort.cpp:895-906, see below);
   - `ground.redivideSoilLayers()` (src/Cohort.cpp:909);
   - `soilbgc.assignCarbonLayer2BdMonthly()` writes the layer carbon back (src/Cohort.cpp:911).
3. Every month: `ground.retrieveSoilDimension(&cd.m_soil)`, the fine-root fractions are recomputed, and the daily soil dimension is set equal to the monthly one (src/Cohort.cpp:915-919).

With `dsl` off, step 2 never runs, so organic layer thicknesses and the number of layers stay as constructed, apart from changes made by fire.

## The carbon-to-thickness relation

Both directions are implemented as private methods of `Ground`. The doc comments attribute the relation to "Yi et al, 2009" (src/Ground.cpp:2083, 2106).

### Thickness from carbon

`thicknessFromCarbon(carbon, coefA, coefB)` (src/Ground.cpp:2087-2104) computes, with $C$ in gC/m$^2$ and $T$ in m:

$$T = \frac{1}{100}\left(\frac{C}{10^{4}\,a}\right)^{1/b}$$

The code does this in two steps: `T = pow(carbon/10000.0/coefA, 1/coefB)` with the comment "convert gC/m^2 to gC/cm^2" (src/Ground.cpp:2093), then `T = T / 100.0` with the comment "convert thickness from cm to m" (src/Ground.cpp:2094). The coefficients are therefore defined for carbon in gC/cm$^2$ and thickness in cm: $C_{[gC/cm^2]} = a\,T_{[cm]}^{\,b}$ (src/Ground.cpp:2091, 2114).

The doc comment says the routine "Throws std::runtime_error if thickness goes negative" (src/Ground.cpp:2085). The code does not throw: when `!(T >= 0)` it logs three fatal-level messages and sets `T = 0.0001` (src/Ground.cpp:2096-2101). The test `!(T >= 0)` is also true for a not-a-number result. A commented-out assertion records that "Yi et al. 2009 says the b coefficient should be a fitted parameter constrained to >= 1" (src/Ground.cpp:2088-2089); the constraint is not enforced.

### Carbon from thickness

`carbonFromThickness(thickness, coefA, coefB)` (src/Ground.cpp:2110-2124) is the inverse:

$$C = 10^{4}\,a\,(100\,T)^{b}$$

(`C = coefA * pow(thickness*100.0, coefB)` at src/Ground.cpp:2116, then `C = C * 10000.0` at src/Ground.cpp:2117). This one does throw `std::runtime_error` when `!(C >= 0)` (src/Ground.cpp:2119-2121).

### Which coefficients

| Layer | $a$ | $b$ | Lines |
|---|---|---|---|
| Fibric (`isFibric`) | `soildimpar.coefshlwa` | `soildimpar.coefshlwb` | src/Ground.cpp:2145-2146, 2193-2194 |
| Humic (`isHumic`) | `soildimpar.coefdeepa` | `soildimpar.coefdeepb` | src/Ground.cpp:2150-2151, 2198-2199 |
| Anything else | none: both per-layer routines return without doing anything | | src/Ground.cpp:2153-2155, 2201-2203 |

The same power law, written out inline, initializes the carbon of the organic layers in `Soil_Bgc::initOslayerCarbon` (src/Soil_Bgc.cpp:464-472), and a third coefficient pair `coefminea`, `coefmineb` initializes mineral layer carbon in `Soil_Bgc::initMslayerCarbon` (src/Soil_Bgc.cpp:545-551). Those routines belong to the soil biogeochemistry topic. No routine of `Ground.cpp` uses the mineral pair after copying it (src/Ground.cpp:280-281).

## The yearly thickness update

`updateOslThickness5Carbon(fstsoil)` (src/Ground.cpp:2028-2080):

1. Returns immediately if the first soil layer is mineral or rock, that is, if there is no moss or organic layer (src/Ground.cpp:2029-2031).
2. Walks downward from the first soil layer while the layer is soil and is organic or moss, and stops at the first other layer (src/Ground.cpp:2040-2071).
3. Keeps two running totals of carbon, one for the humic horizon and one for the fibric horizon, each starting at 0 at the top of its horizon (src/Ground.cpp:2033-2036).
4. For a layer of total carbon $c_i = rawc + soma + sompr + somcr$, sets $C_{bot} = C_{top} + c_i$, calls `getOslThickness5Carbon(sl, C_top, C_bot)`, and then sets $C_{top} = C_{bot}$ for the next layer of the same horizon (src/Ground.cpp:2045-2052).
5. For a moss layer the branch is empty; the comment reads "The upper (living) moss layer has no SOC and so can't have its thickness adjusted by SOC content" (src/Ground.cpp:2053-2063).
6. Calls `updateLayerZ` after every layer (src/Ground.cpp:2067), and after the loop `updateSoilHorizons` and `checkFrontsValidity` (src/Ground.cpp:2077-2079).

`getOslThickness5Carbon(sl, plctop, plcbot)` (src/Ground.cpp:2130-2174) sets the thickness of one layer as the difference of the horizon depths reached by the cumulative carbon at its bottom and at its top:

$$dz_i = T(C_{bot}) - T(C_{top})$$

(src/Ground.cpp:2145-2157). Because $T(C)$ is not linear, the same carbon gives a different thickness depending on how deep in its horizon the layer sits; the source says "C cannot be calculated using the layer thickness but using the bottom depth of a layer from the top of the whole horizon" (src/Ground.cpp:2134-2136).

After setting `dz` the routine:

- shifts every front at or below the layer's top depth by the thickness change, `adjustFrontsAfterThickchange(sl->z, dz_new - dz_old)` (src/Ground.cpp:2161);
- calls `derivePhysicalProperty` so that `minliq`, `maxliq`, `maxice` follow the new thickness (src/Ground.cpp:2164);
- scales liquid water and ice by $f = \max\left(0,\ \min\left(1,\ \frac{dz_{new}}{dz_{old}},\ \frac{poro_{new}}{poro_{old}}\right)\right)$, so a shrinking layer loses water in proportion and a growing layer keeps its water unchanged (src/Ground.cpp:2166-2172);
- leaves temperature and frozen status unchanged (src/Ground.cpp:2173).

The update changes thickness only. It does not add or remove layers; the comment above `redivideSoilLayers` says so: "here will not do thickness change, which will carry out in 'updateOslThickness5Carbon'" (src/Ground.cpp:1185-1186).

## Re-dividing the horizons

`redivideSoilLayers` calls `redivideMossLayers(moss.type)`, `redivideShlwLayers()`, `redivideDeepLayers()`, then `checkWaterValidity()` (src/Ground.cpp:1189-1194).

### Limits on layer count

| Horizon | Maximum layers | Source |
|---|---|---|
| Moss | 1 (`MAX_MOS_LAY`) | include/layerconst.h:6; "one-layer moss currently assumed" (src/Ground.cpp:1248) |
| Shallow organic | 3 (`MAX_SLW_LAY`) | include/layerconst.h:8; the scheme returns at most 3 (src/Organic.cpp:19-64) |
| Deep organic | 3 (`MAX_DEP_LAY`) | include/layerconst.h:9; the scheme returns at most 3 (src/Organic.cpp:87-121) |
| Mineral | 15 (`MAX_MIN_LAY`), fixed | include/layerconst.h:13 |

There is no upper limit on the total thickness of an organic horizon in these routines: the last branch of each scheme takes any thickness.

### The shallow scheme

`Organic::ShlwThickScheme(totthickness)` (src/Organic.cpp:9-69) maps the total fibric thickness $T$ (m) to layer thicknesses. The source comment attributes the values to "Shuhua Yi's paper, 2010" (src/Organic.cpp:18).

| Total thickness $T$ (m) | Layers | Thicknesses, top to bottom (m) | Lines |
|---|---|---|---|
| $T \le 0$ | 0 | none | src/Organic.cpp:19-23 |
| $0 < T < 0.04$ | 1 | $T$ | src/Organic.cpp:24-28 |
| $0.04 \le T < 0.06$ | 2 | 0.02, $T - 0.02$ | src/Organic.cpp:29-33 |
| $0.06 \le T < 0.10$ | 2 | 0.03, $T - 0.03$ | src/Organic.cpp:34-38 |
| $0.10 \le T < 0.15$ | 3 | 0.02, 0.04, $T - 0.06$ | src/Organic.cpp:39-43 |
| $0.15 \le T < 0.20$ | 3 | 0.03, 0.06, $T - 0.09$ | src/Organic.cpp:44-48 |
| $0.20 \le T < 0.28$ | 3 | 0.04, 0.08, $T - 0.12$ | src/Organic.cpp:49-53 |
| $0.28 \le T < 0.40$ | 3 | 0.05, 0.11, $T - 0.16$ | src/Organic.cpp:54-58 |
| $T \ge 0.40$ | 3 | 0.1, 0.2, $T - 0.3$ | src/Organic.cpp:59-63 |

When at least one layer results, the thickness of the bottom one is stored in `lstshlwdz` (src/Organic.cpp:66-68).

### The deep scheme

`Organic::DeepThickScheme(totthickness)` (src/Organic.cpp:73-122) maps the total humic thickness $D$ (m) to layers, scaled by the thickness $L$ = `lstshlwdz` of the bottom fibric layer when that is positive.

| Condition | Layers | Thicknesses, top to bottom | Lines |
|---|---|---|---|
| $D \le 0$ | 0 | none | src/Organic.cpp:76-83 |
| $L > 0$ and $D < 3L$ | 1 | $D$ | src/Organic.cpp:88-92 |
| $L > 0$ and $3L \le D < 6L$ | 2 | $D/3$, $2D/3$ | src/Organic.cpp:93-97 |
| $L > 0$ and $D \ge 6L$ | 3 | $D/6$, $2D/6$, $3D/6$ | src/Organic.cpp:98-102 |
| $L \le 0$ and $D \le 0.02$ | 1 | $D$ | src/Organic.cpp:105-109 |
| $L \le 0$ and $0.02 < D \le 0.06$ | 2 | $D/3$, $2D/3$ | src/Organic.cpp:110-114 |
| $L \le 0$ and $D > 0.06$ | 3 | $D/6$, $2D/6$, $3D/6$ | src/Organic.cpp:115-119 |

`lstshlwdz` is written in two places only: by the shallow scheme when it returns at least one layer (src/Organic.cpp:67) and by `setFstLstShlwLayers` when it finds a last fibric layer (src/Ground.cpp:682). The `Organic` constructor is empty (src/Organic.cpp:3-4) and no line sets `lstshlwdz` to zero when the fibric horizon is absent, so in that case the deep scheme uses whatever value the member last held.

### Moss: create if absent

`redivideMossLayers(mosstype)` (src/Ground.cpp:1197-1251) re-finds the moss pointers and acts only when `fstmossl == NULL` (src/Ground.cpp:1199, 1204). It then:

- creates a `MossLayer` of thickness 0.01 m and the given type (src/Ground.cpp:1205-1211);
- gives it the temperature of the first soil layer and inserts it above that layer (src/Ground.cpp:1212-1214);
- shifts all fronts down by the new layer's thickness, `adjustFrontsAfterThickchange(ml->z, ml->dz)` with `ml->z = 0` (src/Ground.cpp:1213, 1217);
- fills it with water at the same volumetric content as the layer below: liquid only, `frozen = -1`, if its temperature is above 0; ice only, `frozen = 1`, otherwise (src/Ground.cpp:1224-1236);
- sets all four carbon pools and both nitrogen pools to 0 (src/Ground.cpp:1238-1243);
- calls `resortGroundLayers` and `updateSoilHorizons` (src/Ground.cpp:1244-1245).

The only condition is the absence of a moss layer. Unlike the initial construction, which requires a positive initial moss thickness and a PFT with cover (src/Ground.cpp:390-400), this routine does not test whether the community has a moss PFT. So when `dsl` is on, a column built without a moss layer acquires a 0.01 m one at the first yearly update. Nothing in `Ground.cpp` thickens, thins or removes a moss layer afterwards except the post-fire removal of layers holding no carbon (src/Ground.cpp:1720-1729). `soildimpar.maxmossthick` and `soildimpar.minmossthick` are set (src/Ground.cpp:272-273) and never read.

The moss type passed in is `ground.moss.type`, initially the `mosstype` parameter (src/Ground.cpp:290). If that is 0 or less and the cohort has a non-vascular PFT, `updateMonthly_DIMgrd` first replaces it with the `nonvascular` code of a non-vascular PFT whose cover exceeds `prvpft` (src/Cohort.cpp:895-906). `prvpft` is initialized to 0.0 and never updated (src/Cohort.cpp:896-904), so the type of the last non-vascular PFT with positive cover is the one kept; the source flags this with "FIX The following should be refined by at least taking the moss type with the largest percent cover" (src/Cohort.cpp:900-901).

### Shallow organic: merge and re-divide, or create

`redivideShlwLayers` (src/Ground.cpp:1253-1385) has two branches.

**A fibric layer exists** (`fstshlwl != NULL`, src/Ground.cpp:1257):

1. All fibric layers are merged into the first one: each lower neighbour is folded in with `combineTwoSoilLayersL2U` and removed, and the loop restarts until one remains (src/Ground.cpp:1263-1279).
2. `updateSoilHorizons` refreshes `organic.shlwthick`, and `ShlwThickScheme(organic.shlwthick)` gives the new division (src/Ground.cpp:1281-1285).
3. If the scheme returns 0 layers the two pointers are set to `NULL`; the layer itself is not removed from the list by this branch (src/Ground.cpp:1288-1290). If it returns 1, the layer's `dz` is set to the scheme's value (src/Ground.cpp:1291-1295). If it returns more, new `OrganicLayer` objects are split off the bottom of the merged layer, from the lowest upward, with `splitOneSoilLayer(shlwsl, plnew, 0., organic.shlwdz[i])` and inserted after it (src/Ground.cpp:1296-1306).

**No fibric layer exists** (src/Ground.cpp:1310-1382): a new one may be created above the first humic layer or, if there is none, above the first mineral layer (src/Ground.cpp:1313-1317).

- The trigger is aboveground litterfall: `abvgfallC = bd->m_v2soi.ltrfalcall - bd->m_v2soi.ltrfalc[I_root]`, and the layer is created if this is greater than 0 (src/Ground.cpp:1334-1335). `ltrfalcall` is commented "excluding moss/lichen mortality" (include/fluxes.h:139); its unit is not stated there.
- The layer's thickness is `thicknessFromCarbon(abvgfallC, coefshlwa, coefshlwb)` (src/Ground.cpp:1339, 1344), and its raw carbon is set to `abvgfallC`, with the other pools and nitrogen 0 (src/Ground.cpp:1361-1366).
- Its water is a share `frac = thick / nextsl->dz` of the layer below, capped at its own maxima (src/Ground.cpp:1346-1357). The lines that would subtract that water from the layer below are commented out (src/Ground.cpp:1370-1372), so the water is copied, not moved.
- Its temperature is that of the layer below and its frozen status is derived from the fronts (src/Ground.cpp:1359-1360).
- If the layer below is humic its thickness is reduced by the factor `(1 - frac)`; a mineral layer below is left unchanged (src/Ground.cpp:1374-1377).
- This branch makes no call to `adjustFrontsAfterThickchange` (src/Ground.cpp:1335-1381).

Two quantities are computed in this branch and not used: `cfall_ls_tot`, the sum of the leaf and stem `cfall` parameters over vascular PFTs (src/Ground.cpp:1319-1326), and `rawcmin`, the carbon equivalent of `MINSLWTHICK` (src/Ground.cpp:1328); the tests that used them are commented out (src/Ground.cpp:1331-1337). The constant `MINSLWTHICK` (0.02 m, include/layerconst.h:34) therefore does not limit anything at this commit, and neither does `soildimpar.minshlwthick` (set to 0.010 at src/Ground.cpp:274, never read).

Both branches end with `resortGroundLayers` (src/Ground.cpp:1384). `organic.shlwchanged` is set true whenever a fibric layer exists or is created (src/Ground.cpp:1254, 1261, 1338); no code in `src/` or `include/` reads it.

### Deep organic: merge and re-divide, or create

`redivideDeepLayers` (src/Ground.cpp:1387-1502) mirrors the shallow routine.

**A humic layer exists** (src/Ground.cpp:1389): all humic layers are merged into the first (src/Ground.cpp:1397-1413), the horizon summary is refreshed, and `DeepThickScheme(organic.deepthick)` gives the new division (src/Ground.cpp:1415-1420). With 0 layers, every humic layer is removed from the list and the pointers set to `NULL` (src/Ground.cpp:1423-1435); with 1, `dz` is set (src/Ground.cpp:1436-1440); with more, layers are split off the bottom with `splitOneSoilLayer(deepsl, plnew, 0., organic.deepdz[i])` (src/Ground.cpp:1441-1453).

**No humic layer exists** (src/Ground.cpp:1456-1499): one can be created only below an existing fibric layer; with no fibric layer the routine returns at once (src/Ground.cpp:1459-1463).

- The threshold is the carbon equivalent of the minimum deep thickness, $C_{min} = 10^{4}\,a_{deep}\,(100 \times 0.02)^{b_{deep}}$, from `carbonFromThickness(MINDEPTHICK, coefdeepa, coefdeepb)` (src/Ground.cpp:1465, include/layerconst.h:36).
- The carbon available is taken from the bottom fibric layer: $somc = 0.5\,soma + sompr + somcr$ (src/Ground.cpp:1468).
- If $somc \ge C_{min}$, `DeepThickScheme(MINDEPTHICK)` is called and a humic layer of thickness `organic.deepdz[0]` is created (src/Ground.cpp:1470-1472). By the deep scheme above, `deepdz[0]` is 0.02 m only when 0.02 is less than three times the bottom fibric layer's thickness (or that thickness is not positive); otherwise it is a third or a sixth of 0.02 m, and only that first layer is created.
- The new layer receives the share `frac = plnew->dz / lfibl->dz` of the fibric layer's water, its temperature and frozen flag, half of its `soma`, all of its `sompr`, `somcr`, `orgn` and `avln`, and no `rawc` (src/Ground.cpp:1473-1484). The fibric layer keeps the rest: its water is scaled by `(1 - frac)`, its `soma` halved, and the transferred pools set to 0 (src/Ground.cpp:1489-1495). Its thickness is not changed here.

The routine ends with `resortGroundLayers` (src/Ground.cpp:1501). `soildimpar.mindeepthick` (0.005, src/Ground.cpp:277) is never read; the struct declaration itself carries the comment "FIX: Unused???" (include/parameters.h:166).

## Splitting one layer

`splitOneSoilLayer(usl, lsl, updeptop, lsldz)` (src/Ground.cpp:1510-1638) divides the original layer `usl` into a new upper part (still `usl`) and the new lower layer `lsl` of thickness `lsldz`.

- **Geometry.** `usl->dz -= lsldz`; `lsl->z = usl->z + usl->dz`; both layers' derived properties are recomputed (src/Ground.cpp:1512-1519).
- **Temperature.** If there is no layer below, `lsl` takes the temperature of `usl`. Otherwise `lsl` is linearly interpolated between the original mid-point of `usl` and the mid-point of the layer below, and `usl` is then interpolated between the layer above and `lsl`, or extrapolated with the same gradient if there is no layer above (src/Ground.cpp:1523-1544).
- **Frozen state.** Both layers get `frozen` and `frozenfrac` from the fronts (src/Ground.cpp:1548-1549).
- **Ice.** The total ice is shared in proportion to frozen thickness, $ice_{lsl} = ice_{tot}\,\frac{f_2\,dz_{lsl}}{f_1\,dz_{usl} + f_2\,dz_{lsl}}$ with $f$ the frozen fractions, and each part is capped at the layer's `maxice`; if both layers are unfrozen both get 0 and a warning is logged when ice was present (src/Ground.cpp:1554-1582).
- **Liquid.** Shared the same way using unfrozen thickness, capped at `maxliq`; if both are fully frozen all liquid stays in `usl` (src/Ground.cpp:1585-1605).
- **Carbon.** `lsl` first receives a copy of all pools of `usl` (src/Ground.cpp:1611-1616). For an organic layer, `getOslCarbon5Thickness(lsl, pldtop, pldbot)` is called with `pldtop = updeptop + usl->dz` and `pldbot = pldtop + lsl->dz` (src/Ground.cpp:1618-1621); for any other layer the pools are multiplied by the thickness fraction `lslfrac` (src/Ground.cpp:1622-1629). The pools of `lsl` are then subtracted from `usl` (src/Ground.cpp:1632-1637).

`getOslCarbon5Thickness(sl, plztop, plzbot)` (src/Ground.cpp:2179-2218) computes the carbon the power law assigns to the depth interval, $c_{new} = C(d_{bot}) - C(d_{top})$ (src/Ground.cpp:2193-2199, 2208), and multiplies each of `rawc`, `soma`, `sompr`, `somcr` by $c_{new}/c_{old}$, where $c_{old}$ is the sum of the four pools the layer currently holds (src/Ground.cpp:2206, 2210-2217). So the split of an organic layer distributes carbon between the two parts according to the power-law depth profile, keeps the proportions among the four pools, and conserves their total.

`getOslCarbon5Thickness` rescales the four carbon pools only. In the organic branch of the split, `orgn` and `avln` of `lsl` remain the full copies made at src/Ground.cpp:1615-1616, and the subtraction at src/Ground.cpp:1636-1637 then leaves `usl` with zero `orgn` and `avln`. That is what the code does for the layer members; whether those members are subsequently used is a question for the soil biogeochemistry topic.

All calls to the split pass `updeptop = 0.` and always split off the first layer of the horizon (src/Ground.cpp:1303, 1450), so the depths are measured from the top of the horizon as the relation requires.

## Combining two layers

`combineTwoSoilLayersL2U(lsl, usl)` (src/Ground.cpp:1668-1688) folds the lower layer into the upper one: thickness, liquid, ice, the four carbon pools and `orgn` are added; temperature becomes the thickness-weighted mean $tem = tem_{usl}(1-\phi) + tem_{lsl}\,\phi$ with $\phi = dz_{lsl}/dz_{combined}$ (src/Ground.cpp:1670-1682); the frozen status is re-derived from the fronts and the derived properties recomputed (src/Ground.cpp:1686-1687). The caller removes the lower layer.

Available nitrogen is the exception: the line reads `usl->avln =+lsl->avln;` (src/Ground.cpp:1683), which assigns the lower layer's value rather than adding it. The mirror routine `combineTwoSoilLayersU2L` uses `+=` for the same member (src/Ground.cpp:1660) but has no caller.

## Adjustment after fire

`adjustSoilAfterburn` (src/Ground.cpp:1694-1802) is called from `Cohort::updateMonthly_Fir` after `fire.burn` and after the burned pools have been copied onto the layers (src/Cohort.cpp:778-809). It returns a thickness correction; the caller discards the return value (src/Cohort.cpp:809).

1. All snow layers are removed (src/Ground.cpp:1704-1714).
2. From the top, each moss or organic layer whose total carbon is 0 or less is removed, and every front is shifted up by its thickness with `adjustFrontsAfterThickchange(0, -currl->dz)`; the loop stops at the first layer that still holds carbon (src/Ground.cpp:1717-1738).
3. `resortGroundLayers` and `updateSoilHorizons` (src/Ground.cpp:1742-1743).
4. Every remaining fibric layer is converted to humic with `humify`, and its raw carbon is moved to the chemically resistant pool: `somcr += rawc; rawc = 0` (src/Ground.cpp:1749-1756).
5. Every humic layer with positive carbon gets a new thickness from its cumulative carbon with the deep coefficients, through `getOslThickness5Carbon` (src/Ground.cpp:1771-1785).
6. `resortGroundLayers`, `updateSoilHorizons`, then `redivideSoilLayers` (src/Ground.cpp:1793-1799).

Because step 6 calls `redivideSoilLayers`, a fire is followed immediately by the create-if-absent logic above: a 0.01 m moss layer is created if the moss layer was removed, and a fibric layer is created if the aboveground litterfall is positive. The comment on the initial construction routine notes that it "is not setup to be called after fire" (src/Ground.cpp:361); the post-fire path does not call it.

## What is absent

- No routine sets moss thickness from carbon or from vegetation; the parameters labelled `maxmossthick` and `coefmossa`/`coefmossb` have no dynamic role (`coefmossa` and `coefmossb` do not exist in `src/` or `include/` at all).
- No minimum-thickness test removes a thin fibric or humic layer: a horizon disappears only when its scheme receives a total thickness of 0 or less (src/Organic.cpp:19, 76) or after fire.
- No part of this code moves carbon between horizons as a horizon thickens, apart from the creation of the first humic layer from the bottom fibric layer described above.
