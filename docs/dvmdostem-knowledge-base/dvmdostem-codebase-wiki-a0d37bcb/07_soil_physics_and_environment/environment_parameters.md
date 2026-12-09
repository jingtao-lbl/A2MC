**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** What the physics code does with every parameter of `parameters/cmt_envground.txt` and `parameters/cmt_envcanopy.txt`, in file order, with the member each becomes, units as far as the source supports them, and where it is used.
**Last verified:** 2026-11-19

# Environment parameters: what the code does with them

## 1. How to read this page

This page is about use, not about reading. The reader side of both files (how a block is found and popped line by line) is documented in `../02_parameters/cmt_envground.md`, `../02_parameters/cmt_envcanopy.md` and `../02_parameters/parameter_file_format_and_reader.md`. Here each parameter is followed from the `CohortLookup` member into the equation that consumes it.

Labels are copied as written in the `// CMT20` blocks: `parameters/cmt_envground.txt` lines 520 to 561 and `parameters/cmt_envcanopy.txt` lines 186 to 199. The label after `//` is a comment; the model assigns values by position (src/CohortLookup.cpp:424-452 for the ground file, src/CohortLookup.cpp:282-293 for the canopy file).

A parameter is reported as **unused** when `git grep` over `src/` and `include/` finds the member only in its declaration, in the reader, and at most in a copy into a parameter struct that nothing reads.

## 2. `cmt_envground.txt`: 41 lines per community type

The reader asks for 41 lines (src/CohortLookup.cpp:418-420): 21 scalars, then ten `initts` and ten `initvwc` values (src/CohortLookup.cpp:446-452). Every value is one number per community type, not per PFT.

### 2.1 Summary

| # | Label as written | `CohortLookup` member | Status |
|---|---|---|---|
| 1 | `snwalbmax:` | `snwalbmax` | used |
| 2 | `snwalbmin:` | `snwalbmin` | used |
| 3 | `psimax:` | `psimax` | used |
| 4 | `evapmin:` | `evapmin` | used |
| 5 | `drainmax:` | `drainmax` | **unused** |
| 6 | `rtdp4gdd:rootdepthforestimatinggrowingdegreeday` | `rtdp4gdd` | used |
| 7 | `tcsolid(m):Soilthermalconductivityformoss(W/mK)` | `tcsolid_moss` | used |
| 8 | `tcsolid(f):Soilthermalconductivityforfibric(W/mK)` | `tcsolid_f` | used |
| 9 | `tcsolid(h):Soilthermalconductivityforhumic(W/mK)` | `tcsolid_h` | used |
| 10 | `porosity(m):porosityformosslayers` | `poro_moss` | used |
| 11 | `porosity(f):porosityforfibriclayers` | `poro_f` | used |
| 12 | `porosity(h):porosityforhumiclayers` | `poro_h` | used |
| 13 | `bulkden(m):bulkdensityformoss(g/m3)` | `bulkden_moss` | stored on the layer, **not used in any calculation** |
| 14 | `bulkden(f):bulkdensityforfibric(g/m3)` | `bulkden_f` | stored on the layer, **not used in any calculation** |
| 15 | `bulkden(h):bulkdensityforhumic(g/m3)` | `bulkden_h` | stored on the layer, **not used in any calculation** |
| 16 | `hksat(m):hydraulicconductivityatsaturationformoss(mm/s?)` | `hksat_moss` | assigned to moss layers; moss is outside the water solve (see 2.2) |
| 17 | `hksat(f):hydraulicconductivityatsaturationforfibric` | `hksat_f` | used |
| 18 | `hksat(h):hydraulicconductivityatsaturationforhumic` | `hksat_h` | used |
| 19 | `nfactor(s):Summernfactor` | `nfactor_s` | used |
| 20 | `nfactor(w):Winternfactor` | `nfactor_w` | used |
| 21 | `initsnwtem:initialsnowtemperature(oC)` | `initsnwtem` | **unused** |
| 22-31 | `initts(0)` ... `initts(9):initialsoiltemperatureat10cminterval(oC)` | `initts[0..9]` | read only in a branch that is never taken |
| 32-41 | `initvwc(0)` ... `initvwc(9):initialsoilvolumewatercontentatevery10cminterval` | `initvwc[0..9]` | read only in a branch that is never taken |

### 2.2 Each parameter

**`snwalbmax` and `snwalbmin`.** Declared with the comments "max. albedo of snow" and "min. albedo of snow" (include/CohortLookup.h:125-126); no unit is given, and they are used as dimensionless fractions. Copied to `snowenvpar.albmax` and `snowenvpar.albmin` (src/Snow_Env.cpp:232-233). They bound the temperature-dependent snow albedo for snow layer temperatures of -10 degrees C and above:

$$\alpha = \mathrm{clamp}\left(\alpha_{max} - (\alpha_{max} - \alpha_{min})\,\frac{T + 10}{10},\ \alpha_{min},\ \alpha_{max}\right)$$

(src/Snow_Env.cpp:134-137). Below -10 degrees C the albedo is the literal 0.9 and neither parameter is consulted (src/Snow_Env.cpp:131-132). See `snow.md`.

**`psimax`.** Declared "max. soil matrical potential for transpiration (root water uptake)" (include/CohortLookup.h:128-129). No unit is stated at the declaration; it is compared with layer `psisat` and with the matric potential, which the layer code holds in mm (src/MossLayer.cpp:37, src/SoilLayer.cpp:81, 90). Copied to `envpar.psimax` (src/Soil_Env.cpp:45). It is the dry limit of the root water uptake factor: the layer matric potential is clamped between `psimax` and `psisat`, and the wilting factor is `(psimax - psi)/(psimax + psisat)` (src/Soil_Env.cpp:876, 893-896). That factor sums over root fractions to `btran`, which scales stomatal conductance. See `soil_hydrology.md`, section 8.

**`evapmin`.** Declared "min. reduction of potential soil evaporation after rainfall (that's why 'dsr' is needed)" (include/CohortLookup.h:130-131). Dimensionless ratio. Copied to `envpar.evapmin` (src/Soil_Env.cpp:46). It is the floor of the ratio that scales potential soil evaporation by days since rain: `ratio = 0.3/dsr^2`, replaced by `evapmin` when smaller (src/Soil_Env.cpp:725, 733-739). It is not consulted on days when throughfall, drip and melt together reach the potential rate; then the factor is the literal 0.6 (src/Soil_Env.cpp:728-729).

**`drainmax`.** Declared under the comment "parameter for soil drainage" with no unit (include/CohortLookup.h:133-134). Copied to `envpar.drainmax` (src/Soil_Env.cpp:49). `git grep drainmax -- src include` finds only the declarations, the reader and that copy. **Read but never used**: lateral drainage in `Richards.cpp` is built from layer `hksat`, slope and the water table (src/Richards.cpp:242-246).

**`rtdp4gdd`.** The label reads "root depth for estimating growing degree day"; the struct comment is "active root depth criteria for determining thawing/freezing-derived growing season and degree-day" (include/parameters.h:182-183). It is compared with accumulated layer thickness `dz`, which is in metres. Copied to `envpar.rtdp4gdd` (src/Soil_Env.cpp:50). It is the depth of the top soil zone whose thickness-weighted mean temperature becomes `rtdpts` (src/Soil_Env.cpp:371-374, 396-397). `rtdpts >= 0.10` sets the daily thaw flag that multiplies GPP as a monthly fraction, and `rtdpts` accumulates into the growing degree days (src/Soil_Env.cpp:403-408, src/EnvData.cpp:662-669).

**`tcsolid(m)`, `tcsolid(f)`, `tcsolid(h)`.** Thermal conductivity of the solid fraction of moss, fibric and humic horizons, W/mK per the labels. Assigned to the layer's `tcsolid` when a layer is constructed (src/MossLayer.cpp:29, src/OrganicLayer.cpp:27, 42) and when a fibric layer is humified (src/OrganicLayer.cpp:67). Used in the geometric-mean saturated and dry conductivities, `tcsolid^(1-poro) * TCLIQ^poro` and the ice and air equivalents (src/SoilLayer.cpp:131-134), which feed the layer conductivity used by both the Stefan front algorithm (src/Stefan.cpp:67-68) and the temperature solver (src/TemperatureUpdator.cpp:159). Mineral layers do not use these; their `tcsolid` comes from texture (src/MineralLayer.cpp:47-48).

**`porosity(m)`, `porosity(f)`, `porosity(h)`.** Dimensionless pore fraction. Assigned to the layer's `poro` (src/MossLayer.cpp:21, src/OrganicLayer.cpp:21, 36, 61). Porosity is the most widely used of these parameters: it sets `minliq`, `maxliq` and `maxice` (src/SoilLayer.cpp:127-129); it is the exponent in the conductivity means and the weight of the solid heat capacity (src/SoilLayer.cpp:19, 131-133); it caps volumetric ice and liquid (src/Layer.cpp:143, 164); it is the denominator of saturation in the water table, runoff and Richards routines (src/Soil_Env.cpp:774, 836, src/Richards.cpp:299-300); and it is the denominator of `sws`, the saturation passed to the decomposition and N uptake moisture factors (src/Soil_Env.cpp:1197).

**`bulkden(m)`, `bulkden(f)`, `bulkden(h)`.** Bulk density, g/m3 per the labels and the constructor comments. Assigned to the layer's `bulkden` (src/MossLayer.cpp:22, src/OrganicLayer.cpp:22, 37, 62). `git grep bulkden -- src` finds no read of a moss or organic layer's `bulkden` after that assignment; the only arithmetic on a `bulkden` is inside `MineralLayer.cpp`, on the mineral layer's own value computed from porosity (src/MineralLayer.cpp:56-58). **Stored and never used in a calculation.** Organic layer thickness and carbon are related through other coefficients, documented under the ground structure topic.

**`hksat(m)`.** The label carries a question mark on the unit, "(mm/s?)"; the constructor comment says "mm/s" (src/MossLayer.cpp:36). Assigned to a moss layer's `hksat` for every moss type (src/MossLayer.cpp:36, 40, 44). The soil water routines skip moss: the water domain starts at the first shallow organic layer (src/Soil_Env.cpp:493-494) and `Richards::update` advances past moss layers before filling its arrays (src/Richards.cpp:56-61). The value therefore sits on the moss layer without entering the percolation or drainage arithmetic.

**`hksat(f)`, `hksat(h)`.** Saturated hydraulic conductivity of fibric and humic horizons. The labels give no unit; the Richards header says `ksat` is in mm/s (include/Richards.h:85). Assigned to the layer's `hksat` (src/OrganicLayer.cpp:29, 45, 70). Used as `ksat` in the unsaturated conductivity `hk = imped * ksat * s1^(2B+3)` (src/Richards.cpp:310, 351), in the thickness-weighted mean conductivity of saturated layers for lateral drainage (src/Richards.cpp:234), and in the maximum infiltration rate from the surface store (src/Soil_Env.cpp:578).

**`nfactor(s)`, `nfactor(w)`.** Dimensionless summer and winter n-factors. Copied to `envpar.nfactor_s` and `envpar.nfactor_w` (src/Soil_Env.cpp:47-48). Each day the cohort sets `d_soid.nfactor` to the summer value and replaces it with the winter value when the driving air temperature is at or below zero (src/Cohort.cpp:501-505). The ground surface temperature for the thermal step is then `tdrv * nfactor` (src/Soil_Env.cpp:252). The temperature tested at src/Cohort.cpp:503 is assigned later in the same loop iteration (src/Cohort.cpp:620), so the choice lags by one day; details in `soil_temperature_and_freeze_thaw.md`, section 2. The snow mass routine does not apply the n-factor (src/Snow_Env.cpp:12-13).

**`initsnwtem`.** Declared "1 snow input: initial snow temperature" (include/CohortLookup.h:152), degrees C per the label. `git grep initsnwtem -- src include` finds only the declaration and the reader (src/CohortLookup.cpp:444). **Read but never used.** A new snow layer takes the driving temperature as its temperature (src/Ground.cpp:950, 963).

**`initts(0..9)` and `initvwc(0..9)`.** Initial soil temperature and volumetric water content for ten 10 cm slices. Their only use is in `Soil_Env::initializeState`, inside `if (sitein)` (src/Soil_Env.cpp:56, 68-69). `sitein` is a local set to `false` two lines earlier (src/Soil_Env.cpp:54). **The branch is never taken**, so these twenty values do not affect a run. The branch that does run sets layer temperature from air temperature and water from a field-capacity calculation (src/Soil_Env.cpp:131-150).

### 2.3 Count

Of the 41 lines, 25 have no effect on a run: `drainmax`, the three `bulkden` values, `initsnwtem`, ten `initts` and ten `initvwc`. This matches the count reported on the reader page `../02_parameters/cmt_envground.md`. `hksat(m)` is a twenty-sixth line with no effect on the water arithmetic, for the separate reason that moss is skipped.

## 3. `cmt_envcanopy.txt`: 12 lines per community type, ten PFT columns each

The reader asks for 12 lines (src/CohortLookup.cpp:276-278) and fills one array of `NUM_PFT` values per line (src/CohortLookup.cpp:282-293). `Vegetation_Env::initializeParameter` copies the first ten into the per-PFT struct `envpar` (src/Vegetation_Env.cpp:36-47).

### 3.1 Summary

| # | Label as written | `CohortLookup` member | `envpar` field | Status |
|---|---|---|---|---|
| 1 | `albvisnir:canopyalbedo` | `albvisnir[]` | `albvisnir` | used |
| 2 | `er:lightextinctioncoefficient` | `er[]` | `er` | used |
| 3 | `ircoef:rainfallinterception` | `ircoef[]` | `ircoef` | **unused** |
| 4 | `iscoef:snowinterception` | `iscoef[]` | `iscoef` | used |
| 5 | `glmax:max.canopyconductance(m/s)` | `glmax[]` | `glmax` | used |
| 6 | `gl_bl:boundarylayerconductance` | `gl_bl[]` | `gl_bl` | used |
| 7 | `gl_c:cuticularconductance` | `gl_c[]` | `gl_c` | used |
| 8 | `vpd_open:vpd(pa)forleafstomatafullyopenness` | `vpd_open[]` | `vpd_open` | used |
| 9 | `vpd_close:vpd(pa)forleafstomatafullyclosure` | `vpd_close[]` | `vpd_close` | used |
| 10 | `ppfd50:` | `ppfd50[]` | `ppfd50` | used |
| 11 | `initvegwater:initialinterceptedrainwaterincanopy` | `initvegwater[]` | none | used at cold start |
| 12 | `initvegsnow:initialinterceptedsnowwaterincanopy` | `initvegsnow[]` | none | used at cold start |

### 3.2 Each parameter

**`albvisnir`.** "canopy radiation albedo for both visible and nir" (include/CohortLookup.h:106); dimensionless. It sets the shortwave reflected by the canopy, `swrefl = nirr * fpc * albvisnir` (src/Vegetation_Env.cpp:66), and the PAR that is not reflected, `pardown = par * fpc * (1 - albvisnir)` (src/Vegetation_Env.cpp:72-73).

**`er`.** "canopy light extinction coefficient" (include/CohortLookup.h:107); dimensionless, multiplies leaf area index. Radiation transmitted to the ground is `swdown * exp(-er * LAI)` (src/Vegetation_Env.cpp:68) and absorbed PAR is `pardown * (1 - exp(-er * LAI))` (src/Vegetation_Env.cpp:76).

**`ircoef`.** "canopy interception coeff for rain" (include/CohortLookup.h:109). Copied to `envpar.ircoef` (src/Vegetation_Env.cpp:39) and not read again. The rain interception routine says so itself: "We do not have a citation for these equations and do not know why ircoef from the parameter files is not used" (src/Vegetation_Env.cpp:348-349). **Read but never used.** Rain interception uses literal coefficients (see `canopy_environment.md`).

**`iscoef`.** "canopy interception coeff for snow" (include/CohortLookup.h:110); the interception routine gives the unit as "[mm /LAI /day ]" (src/Vegetation_Env.cpp:370). Used twice: potential snow interception is `iscoef * LAI`, capped by snowfall on the canopy (src/Vegetation_Env.cpp:368-378); and the second limit on canopy sublimation is `LAI * iscoef` (src/Vegetation_Env.cpp:274, 282).

**`glmax`.** "maximum leaf conductance m/s" (include/CohortLookup.h:112). Actual stomatal conductance is `m_tot * glmax` (src/Vegetation_Env.cpp:311, 338-339). It is also used directly, with no reduction, as the stomatal term of the potential transpiration conductance `gl_t_wv_pet` (src/Vegetation_Env.cpp:124).

**`gl_bl`.** "leaf boundary layer conductance m/s" (include/CohortLookup.h:113). It enters the combined conductance to water vapour for transpiration, `gl_bl*gl_st/(gl_bl+gl_st+gl_c)`, and is used alone as the leaf conductance to sensible heat and to evaporation of intercepted water; multiplied by LAI it gives the canopy conductances (src/Vegetation_Env.cpp:115-123). `gl_bl * LAI` is stored as the diagnostic `cc` and its inverse as `rc` (src/Vegetation_Env.cpp:194-195).

**`gl_c`.** "leaf cuticular conductance" in the lookup (include/CohortLookup.h:114), "canopy conductance" in the struct comment (include/parameters.h:82), "cuticular conductance m/s" where it is used (src/Vegetation_Env.cpp:117). In the code it appears only in the denominator of the combined conductances (src/Vegetation_Env.cpp:119, 124).

**`vpd_open` and `vpd_close`.** In Pa per the labels and the comments "start of conductance reduction" and "complete conductance reduction" (src/Vegetation_Env.cpp:309-310). They define the vapour pressure deficit multiplier on stomatal conductance: 1 below `vpd_open`, 0 above `vpd_close`, linear between (src/Vegetation_Env.cpp:315-321).

**`ppfd50`.** The label carries no description; the code comments give "mumol/m2s, ppfd for 0.5 stomatal closure" (src/Vegetation_Env.cpp:78). It is the half-saturation constant of the light multiplier `m_ppfd = ppfd/(ppfd + ppfd50)` (src/Vegetation_Env.cpp:79, 312).

**`initvegwater` and `initvegsnow`.** "canopy rain water (mm)" and "canopy snow water equivalent (mm)" (include/CohortLookup.h:120-121). They initialise the canopy stores `d_vegs.rwater` and `d_vegs.snow` at a cold start (src/Vegetation_Env.cpp:50-53). On a restart the stores come from the restart data instead (src/Vegetation_Env.cpp:55-58).

### 3.3 Count

Of the 12 lines, one, `ircoef`, has no effect on a run, matching `../02_parameters/cmt_envcanopy.md`.

## 4. Constants that behave like parameters but are not in either file

A reader looking for a tunable in these files will not find the following; they are literals in the code.

| Quantity | Value | Where |
|---|---|---|
| Maximum surface ponding | 4.0 mm | src/Soil_Env.cpp:38 |
| Ice impedance exponent `e_ice` | 6 | src/Richards.cpp:16 |
| Lateral drainage factor | `10.e-5` | src/Richards.cpp:243 |
| Water table saturation threshold | 0.90 | src/Soil_Env.cpp:778 |
| Runoff saturated-fraction factor `WFACT` | 0.75 | include/physicalconst.h:30 |
| Root-zone thaw threshold | 0.10 degrees C | src/Soil_Env.cpp:404 |
| Soil evaporation source depth | 0.10 m | src/Soil_Env.cpp:325 |
| Snow albedo below -10 degrees C | 0.9 | src/Snow_Env.cpp:132 |
| Snow radiation absorptivity | 0.6 | src/Snow_Env.cpp:298 |
| Canopy storage limits | 0.10 mm and 0.05 mm per unit LAI | src/Vegetation_Env.cpp:199, 209 |
| Rain interception coefficients | 0.77, 0.05, 0.02 | src/Vegetation_Env.cpp:350 |
| Solid heat capacity of moss and organic horizons | 2.5e6 J/m3K | src/MossLayer.cpp:30, src/OrganicLayer.cpp:28, 43 |

Snow density parameters (`snwdenmax`, `snwdennew`) are read from `cmt_dimground.txt`, not from these files (src/CohortLookup.cpp:233, 238-239).

## 5. Related pages

Equations that use these parameters are written out in `soil_temperature_and_freeze_thaw.md` (n-factors, `tcsolid`, porosity, `rtdp4gdd`), `soil_hydrology.md` (`psimax`, `evapmin`, `hksat`, porosity), `snow.md` (`snwalbmax`, `snwalbmin`) and `canopy_environment.md` (all canopy parameters).
