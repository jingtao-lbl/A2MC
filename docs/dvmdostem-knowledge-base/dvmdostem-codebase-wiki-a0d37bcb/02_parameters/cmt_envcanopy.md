**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_envcanopy.txt` (canopy radiation, interception and conductance parameters, and the initial canopy water and snow), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-18

# cmt_envcanopy.txt: canopy environment parameters

## 1. What this file is

`cmt_envcanopy.txt` holds the physical parameters of the canopy: how much radiation it reflects and absorbs, how much rain and snow it intercepts, and the conductances and limits that control transpiration. It is read by `CohortLookup::assignEnv4Canopy`, which expects **12 data lines** per community type (src/CohortLookup.cpp:276-278). All 12 are per-plant-type lines of 10 values, read with `pfll2data_pft` (src/CohortLookup.cpp:282-293).

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_envcanopy.txt:186-199. The line of plant-type names at parameters/cmt_envcanopy.txt:187 is a comment and is not read by the model.

**Label consistency across community types.** The name before the colon is identical at every one of the 12 positions in all 37 community-type blocks of the file.

The first ten members are copied into the `envpar` structure of each plant type's `Vegetation_Env` by `Vegetation_Env::initializeParameter` (src/Vegetation_Env.cpp:36-47). The last two are initial states, set by `Vegetation_Env::initializeState` (src/Vegetation_Env.cpp:50-53). Both are called per plant type when a cohort is set up (src/Cohort.cpp:246, 250). The copy order in `initializeParameter` differs from the file order; only the order in `assignEnv4Canopy` matters for the file.

In community type 20 every one of the 12 lines carries the same value in all ten columns, including the three unused "Misc" columns (parameters/cmt_envcanopy.txt:188-199). A column takes effect only for a plant type that is switched on by its cover fraction in `cmt_dimvegetation.txt`.

## 2. Summary table

| # | File line (CMT20) | Label in file | `CohortLookup` member | Read at | Copied to |
|---|---|---|---|---|---|
| 1 | 188 | `albvisnir` | `albvisnir[NUM_PFT]` | src/CohortLookup.cpp:282 | `envpar.albvisnir`, src/Vegetation_Env.cpp:37 |
| 2 | 189 | `er` | `er[NUM_PFT]` | src/CohortLookup.cpp:283 | `envpar.er`, src/Vegetation_Env.cpp:38 |
| 3 | 190 | `ircoef` | `ircoef[NUM_PFT]` | src/CohortLookup.cpp:284 | `envpar.ircoef`, src/Vegetation_Env.cpp:39 |
| 4 | 191 | `iscoef` | `iscoef[NUM_PFT]` | src/CohortLookup.cpp:285 | `envpar.iscoef`, src/Vegetation_Env.cpp:40 |
| 5 | 192 | `glmax` | `glmax[NUM_PFT]` | src/CohortLookup.cpp:286 | `envpar.glmax`, src/Vegetation_Env.cpp:45 |
| 6 | 193 | `gl_bl` | `gl_bl[NUM_PFT]` | src/CohortLookup.cpp:287 | `envpar.gl_bl`, src/Vegetation_Env.cpp:41 |
| 7 | 194 | `gl_c` | `gl_c[NUM_PFT]` | src/CohortLookup.cpp:288 | `envpar.gl_c`, src/Vegetation_Env.cpp:42 |
| 8 | 195 | `vpd_open` | `vpd_open[NUM_PFT]` | src/CohortLookup.cpp:289 | `envpar.vpd_open`, src/Vegetation_Env.cpp:44 |
| 9 | 196 | `vpd_close` | `vpd_close[NUM_PFT]` | src/CohortLookup.cpp:290 | `envpar.vpd_close`, src/Vegetation_Env.cpp:43 |
| 10 | 197 | `ppfd50` | `ppfd50[NUM_PFT]` | src/CohortLookup.cpp:291 | `envpar.ppfd50`, src/Vegetation_Env.cpp:46 |
| 11 | 198 | `initvegwater` | `initvegwater[NUM_PFT]` | src/CohortLookup.cpp:292 | `ed->d_vegs.rwater`, src/Vegetation_Env.cpp:51 |
| 12 | 199 | `initvegsnow` | `initvegsnow[NUM_PFT]` | src/CohortLookup.cpp:293 | `ed->d_vegs.snow`, src/Vegetation_Env.cpp:52 |

The members are declared at include/CohortLookup.h:106-121.

## 3. Radiation

### 3.1 `albvisnir` (line 188)

- **Form:** per plant type, 10 values.
- **Read into:** `albvisnir[NUM_PFT]` (src/CohortLookup.cpp:282), then `envpar.albvisnir` (src/Vegetation_Env.cpp:37).
- **Units:** dimensionless. The file says "canopy albedo" (parameters/cmt_envcanopy.txt:188); the header says "canopy radiation albedo for both visible and nir" (include/CohortLookup.h:106).
- **Used:** in `Vegetation_Env::updateRadiation`. Reflected shortwave is incoming radiation times the foliar projected cover times this albedo (src/Vegetation_Env.cpp:66), and the photosynthetically active radiation reaching the canopy is reduced by the factor $(1 - albvisnir)$ (src/Vegetation_Env.cpp:73). One value serves both wavebands.

### 3.2 `er` (line 189)

- **Form:** per plant type, 10 values.
- **Read into:** `er[NUM_PFT]` (src/CohortLookup.cpp:283), then `envpar.er` (src/Vegetation_Env.cpp:38).
- **Units:** dimensionless, per unit leaf area index. The file says "light extinction coefficient" (parameters/cmt_envcanopy.txt:189); the header says "canopy light extinction coefficient" (include/CohortLookup.h:107).
- **Used:** shortwave transmitted through the canopy is $sw_{down} \cdot e^{-er \cdot LAI}$ (src/Vegetation_Env.cpp:68), and absorbed photosynthetically active radiation is $par_{down} \cdot (1 - e^{-er \cdot LAI})$ (src/Vegetation_Env.cpp:76).

## 4. Interception

### 4.1 `ircoef` (line 190): read and copied, but not used

- **Form:** per plant type, 10 values.
- **Read into:** `ircoef[NUM_PFT]` (src/CohortLookup.cpp:284), then `envpar.ircoef` (src/Vegetation_Env.cpp:39).
- **Units:** not stated in source. The file says "rainfall interception" (parameters/cmt_envcanopy.txt:190); the header says "canopy interception coeff for rain" (include/CohortLookup.h:109).
- **Used: nowhere.** A search of `src/` for `ircoef` finds only the read (src/CohortLookup.cpp:284), the copy (src/Vegetation_Env.cpp:39) and a comment. Rain interception is computed in `getRainInterception` from the rainfall alone: `max_int = raincm - ((raincm*0.77-0.05)+0.02 * raincm)`, converted back to millimetres (src/Vegetation_Env.cpp:343-362). The comment in that routine says so directly: "We do not have a citation for these equations and do not know why ircoef from the parameter files is not used" (src/Vegetation_Env.cpp:348-349). The routine also receives the leaf area index and does not use it (src/Vegetation_Env.cpp:344, 351). **This parameter does not affect the simulation at this commit.**

### 4.2 `iscoef` (line 191)

- **Form:** per plant type, 10 values.
- **Read into:** `iscoef[NUM_PFT]` (src/CohortLookup.cpp:285), then `envpar.iscoef` (src/Vegetation_Env.cpp:40).
- **Units:** a code comment at the use says "it should be vegetation specific [mm /LAI /day]" (src/Vegetation_Env.cpp:368-370). The file says "snow interception" (parameters/cmt_envcanopy.txt:191); the header says "canopy interception coeff for snow" (include/CohortLookup.h:110).
- **Used in two places.** In `getSnowInterception`, potential snow interception is `iscoef * lai`, and the intercepted amount is the smaller of that and the snowfall (src/Vegetation_Env.cpp:364-381). In `getCanopySubl`, the same parameter multiplied by leaf area index is one of two caps on potential sublimation of canopy snow (src/Vegetation_Env.cpp:274, 282-288).

## 5. Conductance and its limits

### 5.1 `glmax` (line 192)

- **Form:** per plant type, 10 values.
- **Read into:** `glmax[NUM_PFT]` (src/CohortLookup.cpp:286), then `envpar.glmax` (src/Vegetation_Env.cpp:45).
- **Units:** metres per second. The file says "max. canopy conductance (m/s)" (parameters/cmt_envcanopy.txt:192); the header says "maximum leaf conductance m/s" (include/CohortLookup.h:112); the use site says "m/s, maximum stomata conductance" (src/Vegetation_Env.cpp:311). The three descriptions call it a canopy, a leaf and a stomatal conductance; the code multiplies it by a product of limiting factors to get a leaf conductance "per unit LAI" (src/Vegetation_Env.cpp:304, 338-339).
- **Used:** in `getLeafStomaCond`, `gl = m_tot * glmax`, where `m_tot` is the product of the light, vapour pressure deficit, carbon dioxide, minimum temperature and soil water factors (src/Vegetation_Env.cpp:338-339). It is also used unreduced to compute the potential transpiration conductance, `(gl_bl * glmax) / (gl_bl + glmax + gl_c)` (src/Vegetation_Env.cpp:124).

### 5.2 `gl_bl` (line 193)

- **Form:** per plant type, 10 values.
- **Read into:** `gl_bl[NUM_PFT]` (src/CohortLookup.cpp:287), then `envpar.gl_bl` (src/Vegetation_Env.cpp:41).
- **Units:** metres per second; the use site says "boundary layer conductance (projected area basis) m/s" (src/Vegetation_Env.cpp:115) and the header says "leaf boundary layer conductance m/s" (include/CohortLookup.h:113). The file gives no units (parameters/cmt_envcanopy.txt:193).
- **Used:** in `updateWaterBalance`. It is combined with the stomatal and cuticular conductances into the leaf conductance to water vapour, `(gl_bl * gl_st) / (gl_bl + gl_st + gl_c)` (src/Vegetation_Env.cpp:119), and is used on its own as the leaf conductance to sensible heat and to evaporation of intercepted water (src/Vegetation_Env.cpp:120-121), each scaled to the canopy by leaf area index (src/Vegetation_Env.cpp:122-123).

### 5.3 `gl_c` (line 194)

- **Form:** per plant type, 10 values.
- **Read into:** `gl_c[NUM_PFT]` (src/CohortLookup.cpp:288), then `envpar.gl_c` (src/Vegetation_Env.cpp:42).
- **Units:** metres per second according to the use site, "cuticular conductance m/s" (src/Vegetation_Env.cpp:117). The header and the file give no units (include/CohortLookup.h:114, parameters/cmt_envcanopy.txt:194).
- **Used:** in the denominator of both the actual and the potential leaf conductance to water vapour (src/Vegetation_Env.cpp:119, 124).

### 5.4 `vpd_open` (line 195)

- **Form:** per plant type, 10 values.
- **Read into:** `vpd_open[NUM_PFT]` (src/CohortLookup.cpp:289), then `envpar.vpd_open` (src/Vegetation_Env.cpp:44).
- **Units:** pascals. The file says "vpd (pa) for leaf stomata fully openness" (parameters/cmt_envcanopy.txt:195); the use site says "Pa, start of conductance reduction" (src/Vegetation_Env.cpp:309).
- **Used:** in `getLeafStomaCond`, the vapour pressure deficit factor is 1 below `vpd_open`, 0 above `vpd_close`, and $(vpd_{close} - vpd)/(vpd_{close} - vpd_{open})$ between them (src/Vegetation_Env.cpp:315-321).

### 5.5 `vpd_close` (line 196)

- **Form:** per plant type, 10 values.
- **Read into:** `vpd_close[NUM_PFT]` (src/CohortLookup.cpp:290), then `envpar.vpd_close` (src/Vegetation_Env.cpp:43).
- **Units:** pascals. The file says "vpd (pa) for leaf stomata fully closure" (parameters/cmt_envcanopy.txt:196); the use site says "Pa, complete conductance reduction" (src/Vegetation_Env.cpp:310).
- **Used:** the upper end of the same ramp (src/Vegetation_Env.cpp:315-321). The code does not check that `vpd_close` is above `vpd_open`; equal values would make the middle branch divide by zero, though that branch is reached only for a deficit strictly between the two.

### 5.6 `ppfd50` (line 197)

- **Form:** per plant type, 10 values.
- **Read into:** `ppfd50[NUM_PFT]` (src/CohortLookup.cpp:291), then `envpar.ppfd50` (src/Vegetation_Env.cpp:46).
- **Units:** micromoles per square metre per second; the use site says "mumol/m2s, ppfd for 0.5 stomatal closure" (src/Vegetation_Env.cpp:78), and the header says "ppfd for half stomata closure" (include/CohortLookup.h:118). The file gives no description (parameters/cmt_envcanopy.txt:197).
- **Used in two places with the same form.** In `updateRadiation`, the light factor is $\frac{par \cdot EPAR}{par \cdot EPAR + ppfd50}$, with `EPAR` = 4.55 micromoles per joule (src/Vegetation_Env.cpp:63, 78-79). In `getLeafStomaCond`, `m_ppfd = ppfdabsorb / (ppfdabsorb + ppfd50)` (src/Vegetation_Env.cpp:312), which overwrites the value passed in from the first place (src/Vegetation_Env.cpp:110-111, 302).
- **Not to be confused with `ki`** of `cmt_bgcvegetation.txt`, which is the half-saturation constant for light in photosynthesis (src/Vegetation_Bgc.cpp:861). In community type 20 both are 75 (parameters/cmt_envcanopy.txt:197, parameters/cmt_bgcvegetation.txt:441), but they are separate members used in separate equations.

## 6. Initial states

### 6.1 `initvegwater` (line 198)

- **Form:** per plant type, 10 values.
- **Read into:** `initvegwater[NUM_PFT]` (src/CohortLookup.cpp:292).
- **Units:** millimetres; the header says "canopy rain water (mm)" (include/CohortLookup.h:120). The file says "initial intercepted rain water in canopy" (parameters/cmt_envcanopy.txt:198).
- **Used:** sets the starting canopy water store, `ed->d_vegs.rwater` (src/Vegetation_Env.cpp:51). When a run starts from restart data the store is set from that data instead (src/Vegetation_Env.cpp:55-56).

### 6.2 `initvegsnow` (line 199)

- **Form:** per plant type, 10 values.
- **Read into:** `initvegsnow[NUM_PFT]` (src/CohortLookup.cpp:293).
- **Units:** millimetres of water equivalent; the header says "canopy snow water equivalent (mm)" (include/CohortLookup.h:121). The file says "initial intercepted snow water in canopy" (parameters/cmt_envcanopy.txt:199).
- **Used:** sets the starting canopy snow store, `ed->d_vegs.snow` (src/Vegetation_Env.cpp:52), likewise replaced by restart data when present (src/Vegetation_Env.cpp:57).

## 7. Findings for this file

1. **One parameter is read but never used:** `ircoef`. The source says so in its own comment (src/Vegetation_Env.cpp:348-349). Changing it changes nothing in the simulation.
2. **No label disagrees with a member name.** All 12 names before the colon are the member names.
3. **`glmax` is described three ways** (canopy, leaf, stomatal conductance) in the file, the header and the code; the code uses it as the maximum leaf-level conductance per unit leaf area index (section 5.1).
4. **The function comment above `initializeState` is a leftover:** it reads "set the intial monthly LAI from 'CohortLookup'" (src/Vegetation_Env.cpp:49), but the routine sets canopy water and snow (src/Vegetation_Env.cpp:51-52). Leaf area index is not set there.
5. **No range is enforced on any of the 12 values**, including the ordering of `vpd_open` and `vpd_close`.
6. **Several numbers in the canopy routines are constants, not parameters.** Examples next to these parameters: the photon energy 4.55 (src/Vegetation_Env.cpp:63, 86), the minimum temperature ramp between -8 and 0 around an offset of 5 degrees (src/Vegetation_Env.cpp:325-336), the rain interception coefficients 0.77, 0.05 and 0.02 (src/Vegetation_Env.cpp:350), and the canopy snow capacity of 0.10 per unit leaf area index, called "arbitrary" in its comment (src/Vegetation_Env.cpp:199-200). None can be changed from a parameter file.

## 8. Reading order, for anyone writing this file by program

The 12 data lines of a block must appear in exactly this order: `albvisnir`, `er`, `ircoef`, `iscoef`, `glmax`, `gl_bl`, `gl_c`, `vpd_open`, `vpd_close`, `ppfd50`, `initvegwater`, `initvegsnow` (src/CohortLookup.cpp:282-293). Each needs 10 numeric values. `ircoef` must still be present, with 10 numeric values, even though it is not used: the count check requires 12 data lines (src/TEMUtilityFunctions.cpp:1188-1193), and a non-numeric token would only log a message and store a sentinel (include/TEMUtilityFunctions.h:306-309).

## 9. Values in community type 20, for orientation

These are the values of the block used for the line numbers on this page (parameters/cmt_envcanopy.txt:188-199). Every line holds one value repeated in all ten columns. They are given so that a reader can recognize the block; they are not defaults, and other community types differ.

| Label | Value in every column | File line |
|---|---|---|
| `albvisnir` | 0.10 | 188 |
| `er` | 0.5 | 189 |
| `ircoef` | 0.041 | 190 |
| `iscoef` | 0.041 | 191 |
| `glmax` | 0.003 | 192 |
| `gl_bl` | 0.08 | 193 |
| `gl_c` | 0.00001 | 194 |
| `vpd_open` | 930 | 195 |
| `vpd_close` | 4100 | 196 |
| `ppfd50` | 75 | 197 |
| `initvegwater` | 0.0 | 198 |
| `initvegsnow` | 0.0 | 199 |
