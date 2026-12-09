**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The daily soil water step: water reaching the ground, surface runoff and ponding, infiltration, the Richards percolation solution and its fallbacks, lateral drainage, the water table, soil evaporation, root water uptake, liquid and ice content, and the moisture scalars handed to the carbon and nitrogen code.
**Last verified:** 2026-11-19

# Soil hydrology

## 1. Entry point and order

The soil water step is `Soil_Env::updateDailySM(weighted_veg_tran)` (src/Soil_Env.cpp:491). It is called once per day from `Cohort::updateMonthly_Env` (src/Cohort.cpp:639), after the thermal step (src/Cohort.cpp:630), after the snow mass step (src/Cohort.cpp:632), and immediately after `ground.setDrainL()` has chosen the drainage layer (src/Cohort.cpp:638). Phase change is therefore already done when water moves: the ice and liquid split of each layer was set by the front algorithm (see `soil_temperature_and_freeze_thaw.md`, section 5.9).

The order inside `updateDailySM`:

| Step | What | Where |
|---|---|---|
| 1 | Root water uptake per layer from community transpiration | src/Soil_Env.cpp:504-512 |
| 2 | Collect soil evaporation, water reaching the ground, snowmelt | src/Soil_Env.cpp:514-522 |
| 3 | Water table depth | src/Soil_Env.cpp:528 |
| 4 | Surface runoff | src/Soil_Env.cpp:529-533 |
| 5 | Infiltration and available pore space | src/Soil_Env.cpp:536-554 |
| 6 | Ponding ("magic puddle") in and out | src/Soil_Env.cpp:556-593 |
| 7 | Unit conversion from mm/day to mm/s | src/Soil_Env.cpp:599-604 |
| 8 | Richards percolation and lateral drainage, or the no-percolation fallback | src/Soil_Env.cpp:618-653 |
| 9 | Moss layers matched to the first shallow organic layer | src/Soil_Env.cpp:656-661 |

Moss is excluded from the water domain: the top of the domain is `ground->fstshlwl`, the first shallow organic layer, with the comment "Skip moss for all soil moisture calculations" (src/Soil_Env.cpp:493-494).

## 2. The drainage layer

`Ground::setDrainL` (src/Ground.cpp:1898-1923) defines how deep liquid water can move:

| Column state | `drainl` | `draindepth` |
|---|---|---|
| Partly frozen (`ststate == 0`), first soil layer not fully frozen, a front layer exists and is not moss, top front is a freezing front | the first front layer | the top of that layer |
| Same, but top front is a thawing front | the first front layer | the depth of the top front |
| Fully thawed (`ststate == -1`) | the last soil layer | the bottom of the last soil layer |
| Anything else, including a fully frozen column | `NULL` | 0 |

`draindepth` is also copied to `ed->d_sois.draindepth` each day (src/Soil_Env.cpp:1241) and is used by the nitrogen leaching code (src/Soil_Bgc.cpp:187-194).

## 3. Water reaching the ground

Three inputs are assembled (src/Soil_Env.cpp:514-522), all in mm/day:

$$rnth = (rthfl + rdrip) + (1 - fpc_{sum})\cdot rnfl$$

where `rthfl` is rain throughfall and `rdrip` is canopy drip, both already scaled by foliar projective cover, and `rnfl` is rainfall on the uncovered fraction (src/Soil_Env.cpp:518-520). `melt` is `ed->d_snw2soi.melt` from the snow routine (src/Soil_Env.cpp:522), and `evap` is the soil evaporation `ed->d_soi2a.evap` computed during the thermal step (src/Soil_Env.cpp:514).

## 4. Soil surface radiation and evaporation

These are computed in `Soil_Env::updateDailySurfFlux`, which is called from the thermal routine only when the top layer is soil (src/Soil_Env.cpp:254-255).

Shortwave reaching the soil is the canopy throughfall radiation on the covered fraction plus incident radiation on the uncovered fraction, and half of it is reflected with each of the two soil albedos (src/Soil_Env.cpp:319-321):

$$insw = swthfl \cdot fpc_{sum} + nirr\,(1 - fpc_{sum}), \qquad swrefl = 0.5\, insw\, \alpha_{vis} + 0.5\, insw\, \alpha_{nir}$$

The soil albedos depend on surface water content, `albsat + max(0, 0.11 - 0.4(theta_liq + theta_ice))`, capped at the dry albedo (src/SoilLayer.cpp:101-121); the saturated and dry values are constants per horizon type (src/MossLayer.cpp:24-27, src/OrganicLayer.cpp:23-26, src/MineralLayer.cpp:67-70).

Water available to evaporate is taken from the top 0.10 m of soil, as the liquid above 1 percent of each layer's `maxliq` (src/Soil_Env.cpp:324-350). Evaporation happens only if that amount is positive and the top layer is an unfrozen soil layer, and is capped by it (src/Soil_Env.cpp:354-359):

$$evap = \min(availliq,\ getEvaporation(dayl,\ insw - swrefl))$$

`getEvaporation` (src/Soil_Env.cpp:700-743):

- Returns 0 when day length is under 0.1 s (src/Soil_Env.cpp:708-711).
- Converts the daily radiation to a daytime value, `rad*86400/daylsec` (src/Soil_Env.cpp:713). The header comment calls `rad` "MJ/m2day" (src/Soil_Env.cpp:702) while the line comment on the result says "w/m2"; the value passed in is the difference of two W/m2 quantities (src/Soil_Env.cpp:319-323).
- Uses a boundary-layer resistance `rbl = 107 * rcorr` with `rcorr = 1/((T+273.15)/293.15)^1.75`, attributed to Jones (1992) (src/Soil_Env.cpp:714-717), for both the vapour and the heat resistance of a Penman-Monteith call (src/Soil_Env.cpp:718).
- Potential evaporation is the Penman-Monteith rate times the day length in seconds (src/Soil_Env.cpp:726).
- If the water arriving that day, `rdrip + rthfl + melt`, is at least the potential, evaporation is 0.6 of the potential (src/Soil_Env.cpp:728-729). Otherwise it is reduced by a function of the days since rain `dsr` (at least 1), with the parameter `evapmin` as the floor (src/Soil_Env.cpp:719-739):

$$evap = E_{pot}\cdot \max\left(\frac{0.3}{dsr^{2}},\ evapmin\right)$$

`dsr` is reset to 0 on any day with precipitation and incremented otherwise (src/EnvData.cpp:873-878).

The Penman-Monteith function `Soil_Env::getPenMonET` (src/Soil_Env.cpp:668-698) is the same formula as the canopy one and is written out in `canopy_environment.md`.

A potential soil evaporation is not produced: `d_soi2a.evap_pet` is zeroed at the start of each day (src/EnvData.cpp:352) and summed into monthly and yearly values (src/EnvData.cpp:674, 852), but `git grep evap_pet -- src` finds no line in `Soil_Env.cpp` or elsewhere that assigns it a computed value. It enters the PET sum as zero (src/Cohort.cpp:1167-1169).

## 5. Water table

`Soil_Env::getWaterTable` (src/Soil_Env.cpp:748-816) is commented as "new water table logic based on CLM5 documentation and FORTRAN code" (src/Soil_Env.cpp:745-746). It returns a depth in metres below the soil surface.

- A frozen column, or a frozen first soil layer, returns 0 (src/Soil_Env.cpp:750-752).
- The search starts at the last soil layer, or at the first front layer if the column is partly frozen, "to avoid taliks" (src/Soil_Env.cpp:753-759).
- For each layer the saturation of the thawed part is computed. The thawed thickness is the layer thickness times `(1 - frozenfrac)`, or, in the first front layer, the distance from the layer top to the top front (src/Soil_Env.cpp:762-768). Saturation is the volumetric liquid of that part over porosity, capped at 1 (src/Soil_Env.cpp:770-774).
- The threshold is 0.90, with the comment "CLM 4.5 suggests the watertable is at the depth where saturation reaches 0.90" (src/Soil_Env.cpp:776-778). If the layer is at or above it the search moves up one layer (src/Soil_Env.cpp:779-782).
- In the first layer below the threshold the depth is found by linear interpolation of saturation against depth, either between this layer and the next (when this layer is unfrozen and the next is not rock), or within the thawed part of this layer assuming what lies below acts as saturated (src/Soil_Env.cpp:788-803).
- The result is limited to the top thaw front depth and to the bottom of the soil column (src/Soil_Env.cpp:804-811).

If every layer up to the surface is at or above the threshold the loop ends and the routine returns 0 (src/Soil_Env.cpp:815).

## 6. Surface runoff

Runoff is computed only when rain throughfall plus melt is positive (src/Soil_Env.cpp:529-533). `Soil_Env::getRunoff` (src/Soil_Env.cpp:818-857):

- If there is no drainage layer, or the first layer passed in is not soil, all the water runs off (src/Soil_Env.cpp:828-829).
- Otherwise a thickness-weighted mean saturation $\bar{s}$ of total water (ice plus liquid over porosity, each capped at 1) is taken over the layers from the top of the water domain until the layer count reaches the drainage layer's soil index (src/Soil_Env.cpp:831-847).
- The saturated fraction and runoff follow, with source comments citing CLM3 (Oleson 2004) equations 7.53 and 7.59 (src/Soil_Env.cpp:849-854):

$$f_{sat} = W_{fact}\cdot \min(1,\ e^{-z_{wt}}), \qquad q_{over} = \left[f_{sat} + (1 - f_{sat})\,\bar{s}^{\,4}\right](rnth + melt)$$

`WFACT` is 0.75 (include/physicalconst.h:30) and $z_{wt}$ is the water table depth in metres.

## 7. Infiltration and ponding

Infiltration is what does not run off: `infil = rnth + melt - qover` (src/Soil_Env.cpp:536).

Free pore space is summed from the top of the domain to the drainage layer, as `max(min(poro - theta_ice - theta_liq, poro), 0) * DENLIQ * dz`, but only if a drainage layer exists and the top front is not a freezing front (src/Soil_Env.cpp:541-550). It is then reduced by the day's infiltration and floored at zero (src/Soil_Env.cpp:553-554).

A surface store, `ed->d_soi2l.magic_puddle`, holds runoff up to a maximum `ponding_max_mm`. The value is 4.0 mm, set in the constructor (src/Soil_Env.cpp:38); the nearby comment says "up to 10 mm" (src/Soil_Env.cpp:556), and the code uses 4.0. Runoff fills the store and is reduced by the amount stored (src/Soil_Env.cpp:557-561).

When pore space is left and the store holds water, water moves from the store into infiltration, limited three ways (src/Soil_Env.cpp:566-593):

- by the free pore space and by the store content (src/Soil_Env.cpp:586);
- by a maximum infiltration rate with comments citing CLM 5 equations 7.27 and 7.37:

$$f_{sat} = 0.25\cdot 10^{-0.5\cdot 0.5\cdot z_{wt}}, \qquad q_{in,max} = (1 - f_{sat})\cdot \min_{\text{first 3 layers}}\left(10^{-e_{ice}\, \theta_{ice}/\phi}\; k_{sat}\right)$$

(src/Soil_Env.cpp:569-582), converted to mm/day and given a floor of 0.5 mm/day (src/Soil_Env.cpp:583-584). `e_ice` is the ice impedance constant of the Richards object, 6 (src/Richards.cpp:16).

The final infiltration is stored as `ed->d_soi2l.qinfl` (src/Soil_Env.cpp:595).

## 8. Root water uptake

Transpiration is distributed over layers before the water step. For each vascular PFT, `Soil_Env::getSoilTransFactor` (src/Soil_Env.cpp:862-946, called at src/Cohort.cpp:542-544) computes a per-layer wilting factor and their root-weighted sum, with comments citing CLM3 equations 8.11, 8.10 and 7.83:

$$w_i = \frac{\psi_{max} - \psi_i}{\psi_{max} + \psi_{sat,i}}, \qquad \beta_T = \sum_i r_i\, w_i, \qquad r_{e,i} = \frac{r_i\, w_i}{\beta_T}$$

(src/Soil_Env.cpp:896, 902, 915-917, 925-932). Here $\psi_{max}$ is the parameter `psimax`, $\psi_i$ is the layer matric potential clamped between `psimax` and `psisat` (src/Soil_Env.cpp:892-894), and $r_i$ is the PFT's fine root fraction in the layer. Layers colder than 0.01 degrees C contribute zero (src/Soil_Env.cpp:890, 905-908). Moss layers are skipped and the root fraction index is shifted by one because element 0 is the moss layer (src/Soil_Env.cpp:880-884, 900-902). The return value $\beta_T$ is stored as the PFT's `btran` (src/Cohort.cpp:542). Note that the denominator in the code is `psimax + psisat` (src/Soil_Env.cpp:896); a different form is left in a comment on the next line (src/Soil_Env.cpp:897).

The matric potential is `SoilLayer::getMatricPotential` (src/SoilLayer.cpp:75-98): below zero it is $1000\,(L_f/g)\,T/(T+273.16)$, and otherwise $\psi_{sat}\, w^{-b}$ with $w$ the effective volumetric liquid clamped to 0.01 to 1, both floored at -1.e8.

For non-vascular PFTs `btran` is 1 when relative humidity is at least 0.60 or the top soil layer's saturation `sws[0]` exceeds 0.60, and 0 otherwise (src/Cohort.cpp:551-559).

The community effective root fraction is a transpiration-weighted mean over PFTs (CLM3 equation 7.82 per the comment), and community transpiration is the cover-weighted sum (src/Cohort.cpp:568-600):

$$r_{e,i} = \frac{\sum_p r_{e,ip}\, tran_p\, fpc_p}{\sum_p tran_p\, fpc_p}, \qquad T_{veg} = \sum_p tran_p\, fpc_p$$

Uptake from each layer is then `root_water_up[il] = r_e_i[il] * weighted_veg_tran` in mm/day (src/Soil_Env.cpp:504-507).

The conversion loop that follows runs `for (int i=0; i<MAX_SOI_LAY+1; i++)` over `root_water_up` (src/Soil_Env.cpp:599-601), while the array is declared with `MAX_SOI_LAY` elements (include/Soil_Env.h:28). The last iteration indexes one element past the declared length.

## 9. The Richards solution (`src/Richards.cpp`)

### 9.1 When it runs

Richards runs only if neither the first shallow organic layer nor the first moss layer is fully frozen (src/Soil_Env.cpp:618). The comment explains this "prevents Richards from executing in a talik" (src/Soil_Env.cpp:614-617). Inside `Richards::update` there is a second guard: if the drain depth is at or above the top of the first layer passed in, the routine returns without percolating (src/Richards.cpp:40-52).

The file header states that the routine was rewritten in March 2019 to follow the CLM 5 technical note and the CLM Fortran code (src/Richards.cpp:22-28). Inputs are already in mm/s (src/Richards.cpp:35).

### 9.2 Column set-up

`prepareSoilColumn` (src/Richards.cpp:283-323) fills arrays indexed by the layer's ground index, from the first non-moss layer down to one layer below the drainage layer. A layer counts as active if it is not fully frozen and is at or above the drainage layer (src/Richards.cpp:292-294). Per layer:

- liquid `soi_liq = max(0.0001, liq)` in mm, volumetric liquid and ice, total porosity, and the liquid-available porosity `liq_poro = max(0, poro - vol_ice)` (src/Richards.cpp:295-300);
- the ice fraction of porosity `ice_frac = vol_ice/vol_poro` (src/Richards.cpp:301);
- thickness, bottom interface depth and node (centre) depth in mm (src/Richards.cpp:302-304);
- effective minimum and maximum liquid, the layer's `minliq` and `maxliq` times the unfrozen fraction (src/Richards.cpp:305-307);
- `psisat` with its sign reversed, `ksat` from the layer's `hksat`, and `Bsw` from `bsw` (src/Richards.cpp:309-311).

A rock layer below the drainage layer is given zero water and a porosity of 1e-9 to avoid division by zero (src/Richards.cpp:312-320).

The per-horizon hydraulic constants come from the layer constructors: moss `psisat` -10, -120 or -50 mm by moss type and `bsw` 1.01 (src/MossLayer.cpp:35-47); fibric `bsw` 2.7 and `psisat` -10; humic `bsw` 8 and `psisat` -12 (src/OrganicLayer.cpp:29-31, 44-46); mineral from texture, $k_{sat} = 0.0070556\cdot 10^{-0.884 + 0.0153\,\%sand}$, $\psi_{sat} = -10\cdot 10^{1.88 - 0.0131\,\%sand}$, $b = 2.91 + 0.159\,\%clay$ (src/MineralLayer.cpp:50-54). `hksat` for moss and organic horizons comes from `cmt_envground.txt` (src/MossLayer.cpp:36, src/OrganicLayer.cpp:29, 45). The liquid limits are `minliq = 0.05*poro*DENLIQ*dz` and `maxliq = poro*DENLIQ*dz` (src/SoilLayer.cpp:127-128).

### 9.3 Hydraulic properties

`computeHydraulicProperties` (src/Richards.cpp:325-358). The node saturation is $s_{2,i} = \theta_{liq,i}/\phi_{liq,i}$ clamped to 0.01 to 1 (src/Richards.cpp:331-333). The interface saturation is the mean of this node and the next, $s_{1,i} = 0.5\,(s_{2,i} + s_{2,i+1})$, also clamped (src/Richards.cpp:345, 348-349). Then:

$$imped_i = 10^{-e_{ice}\cdot 0.5\,(f_{ice,i} + f_{ice,i+1})}$$

$$hk_i = imped_i\; k_{sat,i}\; s_{1,i}^{\,2B_i + 3}, \qquad \frac{\partial hk_i}{\partial \theta} = \frac{(2B_i + 3)\, hk_i}{s_{1,i}}$$

$$smp_i = -\psi_{sat,i}\; s_{2,i}^{-B_i}, \qquad \frac{\partial smp_i}{\partial \theta} = \frac{-B_i\, smp_i}{s_{2,i}\,\phi_{liq,i}}$$

(src/Richards.cpp:346, 351-354). Because `psisat[ind]` was stored with its sign reversed, `smp` is negative. The header gives the units as mm/s for `hk` and mm for `smp` and the CLM 5 equation numbers each array follows (include/Richards.h:73-77).

### 9.4 Fluxes and the tridiagonal system

`computeMoistureFluxesAndDerivs` (src/Richards.cpp:360-402). For a layer that is not the drainage layer:

$$q_{out,i} = -hk_i\, \frac{smp_{i+1} - smp_i}{z_{i+1} - z_i} + hk_i$$

(src/Richards.cpp:377, 395), with $z$ the node depths. The flux into the top layer is the infiltration (src/Richards.cpp:366), the flux into any other layer is the flux out of the one above (src/Richards.cpp:383), and the flux out of the drainage layer is zero (src/Richards.cpp:372-375, 390-393). So there is no gravitational drainage through the bottom of the active column in this solve; water leaves the column only by evaporation, uptake and the lateral drainage of section 10.

`computeLHS` and `computeRHS` (src/Richards.cpp:404-445) build, for each layer,

$$a_i = \frac{\partial q_{in,i}}{\partial \theta_{i-1}}\frac{\Delta t}{\Delta z_i}, \quad b_i = -1 - \left(-\frac{\partial q_{in,i}}{\partial \theta_i} + \frac{\partial q_{out,i}}{\partial \theta_i}\right)\frac{\Delta t}{\Delta z_i}, \quad c_i = -\frac{\partial q_{out,i}}{\partial \theta_{i+1}}\frac{\Delta t}{\Delta z_i}$$

$$r_i = -\left(q_{in,i} - q_{out,i} - q_{trans,i}\right)\frac{\Delta t}{\Delta z_i}$$

with $a$ zero for the top layer and $c$ zero for the drainage layer, and with soil evaporation added to the sink of the top layer only (src/Richards.cpp:436). The unknown is the change in volumetric liquid of each layer, `deltathetaliq`.

### 9.5 Solver, with its internal fallback

The system is solved with LAPACK `LAPACKE_dgtsv` when the flag `lapack_solver` is true and there are at least two active layers (src/Richards.cpp:128-152). The flag is a local hard-wired to `true` (src/Richards.cpp:103). Otherwise, which in practice means a single active layer, the older Thomas algorithm `CrankNicholson::tridiagonal` is used (src/Richards.cpp:153-155, src/CrankNicholson.cpp:113-138).

### 9.6 Adaptive sub-steps

The day (`delta_t = SEC_IN_DAY`, src/Richards.cpp:12) is covered by sub-steps starting at one twenty-fourth of a day (src/Richards.cpp:100). After each solve an error is estimated per layer as

$$err_i = \left|\,(q_{in,i} - q_{out,i} - q_{trans,i}) - \frac{\Delta\theta_i}{\Delta t/\Delta z_i}\,\right|\cdot \Delta t \cdot 0.5$$

(src/Richards.cpp:157-162). If the largest error exceeds `toler_upper = 0.1` and the sub-step is longer than `dtmin = 10` s, the sub-step is halved (not below `dtmin`) and the solve repeated (src/Richards.cpp:13-14, 163-166). Once accepted, each layer's liquid is changed by `dzmm * deltathetaliq` and the change is accumulated in `percolation[ind]` (src/Richards.cpp:171-184). If the largest error was below `toler_lower = 0.01` the next sub-step is doubled, and it is always limited to the time remaining (src/Richards.cpp:15, 193-196).

At the end the column total is compared with the starting total plus infiltration minus evaporation minus uptake, and a warning is logged if they differ by more than 5 mm (src/Richards.cpp:84-95, 199-209). It is a warning only; nothing is corrected there.

## 10. Lateral drainage

After percolation, layers whose liquid saturation `vol_liq/liq_poro` is at least 0.9 are treated as saturated (src/Richards.cpp:227-237). If any exists, a perched drainage rate is computed with comments citing CLM5 equations 7.103 and 7.102 (src/Richards.cpp:240-246):

$$k_{drain} = 10^{-4}\,\sin(slope)\;\frac{\sum_{sat} k_{sat,i}\,\Delta z_i}{\sum_{sat}\Delta z_i}, \qquad q_{drain} = k_{drain}\,(z_{drain} - z_{wt})\, f_{base}$$

The factor is written `10.e-5` in the code (src/Richards.cpp:243), which is $10^{-4}$, with the comment "original factor 10e-5; to be adjusted per S.Swenson". The slope is the cell slope from the topography input, converted from degrees to radians (src/Richards.cpp:242, src/Cohort.cpp:53). The ice impedance was deliberately left out of the numerator "to achieve sufficient drainage" (src/Richards.cpp:232-233).

$f_{base}$ is the `baseflow` flag: 1.0 by default and 0.0 when the cell's drainage type is 1, poorly drained (src/Soil_Env.cpp:607-612). In a poorly drained cell lateral drainage is therefore zero.

Each saturated layer's share is `qdrain_perch * SEC_IN_DAY * dz / sum(dz)`, limited to its liquid above the effective minimum; the shares are summed into `qdrain` in mm/day (src/Richards.cpp:252-263). The total is then removed from the column from the top layer downward, not from the saturated layers themselves, "to avoid creating isolated unsaturated deep layers" (src/Richards.cpp:264-279).

Back in `Soil_Env`, `richards.qdrain` is added to `ed->d_soi2l.qdrain` and the per-layer values are copied to `ed->d_soi2l.layer_drain` (src/Soil_Env.cpp:622-626).

The parameter `drainmax` of `cmt_envground.txt` plays no part in this: it is copied to `envpar.drainmax` (src/Soil_Env.cpp:49) and `git grep drainmax -- src` finds no other use.

## 11. Fallbacks when Richards does not run

There are three distinct paths:

1. **Frozen top (in `Soil_Env`).** If the first shallow organic layer or the first moss layer is fully frozen, no percolation is done. Infiltration is returned to the surface store up to its limit and the rest to runoff, and `qinfl` is set to 0 (src/Soil_Env.cpp:629-640). Transpiration, if any, is subtracted directly from each layer that is not fully frozen (src/Soil_Env.cpp:641-650).
2. **Drain depth at the surface (in `Richards`).** The routine tries to return infiltration to ponding and runoff, but it writes to `ed`, which in this class is a private `EnvData` object, not a pointer to the cohort's data (include/Richards.h:46, src/Richards.cpp:44-49). `setEnvData` and `setCohortData` are declared (include/Richards.h:39-40) but `git grep` finds no definition and no call. The limit used there is a hard-coded 100 mm, with a TODO noting it should be the `Soil_Env` value (src/Richards.cpp:43-44). On this path the infiltration computed by `Soil_Env` is not added to any layer and the cohort's ponding and runoff values are not changed by Richards.
3. **Single active layer.** The Thomas algorithm replaces LAPACK (section 9.5).

## 12. Keeping liquid within bounds

After either path `checkSoilLiquidWaterValidity` is called (src/Soil_Env.cpp:627, 651). It follows "logic from CLM 4.5 pg 176" (src/Soil_Env.cpp:949) over the layers down to the first front layer, or the whole column if none (src/Soil_Env.cpp:954-965), using effective limits `minliq*(1-frozenfrac)` and `maxliq*(1-frozenfrac)` (src/Soil_Env.cpp:981-982):

- Upward pass: liquid above a layer's maximum is moved into layers above that have room; what cannot be placed goes to the surface store and then to runoff (src/Soil_Env.cpp:986-1017).
- Downward pass: a layer below its minimum takes liquid from layers below; if still short it takes from the surface store, then from `qdrain`, then from `qover` (src/Soil_Env.cpp:1019-1065).
- The last active layer is topped up from the layers above and then from the same three stores (src/Soil_Env.cpp:1067-1108).
- Finally every layer is forced into its limits, with a warning when the forced change exceeds 1 mm (src/Soil_Env.cpp:1110-1136).

`Ground::checkWaterValidity` (src/Ground.cpp:2283-2358) is a separate routine that zeroes values under 1e-9 and otherwise only logs warnings.

Moss layers, which are outside the water domain, are assigned liquid so that their unfrozen part has the same volumetric liquid as the first shallow organic layer (src/Soil_Env.cpp:654-661).

## 13. Liquid, ice and the diagnostic water variables

Layer water is held as `liq` and `ice` in kg/m2, equal to mm of water. The volumetric forms are `liq/DENLIQ/dz` and `ice/DENICE/dz`, each capped at porosity for soil (src/Layer.cpp:131-170).

`Soil_Env::retrieveDailyTM` (src/Soil_Env.cpp:1141-1242) copies the layer state into the daily environment data after both the thermal and water steps (src/Cohort.cpp:647):

| Variable | Definition | Where |
|---|---|---|
| `d_sois.ts`, `liq`, `ice`, `frozen`, `frozenfrac` | layer values | src/Soil_Env.cpp:1189-1193 |
| `d_soid.vwc` | `min(poro, theta_ice + theta_liq)` | src/Soil_Env.cpp:1194, src/Layer.cpp:109-113 |
| `d_soid.iwc`, `lwc` | volumetric ice, volumetric liquid | src/Soil_Env.cpp:1195-1196 |
| `d_soid.sws` | volumetric liquid over porosity | src/Soil_Env.cpp:1197 |
| `d_soid.aws` | volumetric liquid over ice-free porosity, set to 1e-14 when the ice-free porosity is below 1e-14 | src/Soil_Env.cpp:1198-1203 |
| `d_soid.tcond` | the layer's last thermal conductivity | src/Soil_Env.cpp:1204 |
| `d_soid.hcond` | the layer's `hcond` | src/Soil_Env.cpp:1205 |
| `d_soid.tsave`, `liqsum`, `icesum` | thickness-weighted mean soil temperature, column liquid, column ice | src/Soil_Env.cpp:1230-1235 |

A layer's `hcond` is initialised to the missing value in the constructor (src/Layer.cpp:55) and `git grep` finds no other assignment to a layer's `hcond` in `src/`, so `d_soid.hcond` carries the missing value.

## 14. What the carbon and nitrogen code receives

The biogeochemistry runs monthly and reads monthly means built from these daily values (for example `m_soid.sws[il] += d_soid.sws[il]/dinm`, src/EnvData.cpp:545; `m_sois.ts` and `m_sois.liq`, src/EnvData.cpp:467-468).

| Scalar or state | Built from | Used for | Where used |
|---|---|---|---|
| `m_soid.sws[il]`, liquid saturation of pore space | section 13 | moisture factor on decomposition, `getRhmoist(sws, moistmin, moistmax, moistopt)` | src/Soil_Bgc.cpp:614-617, 1037-1049 |
| `m_soid.sws[il]` | section 13 | moisture factor on plant N uptake, `knmoist = sws^3` | src/Soil_Bgc.cpp:176, 1141-1149 |
| `m_sois.ts[il]` | layer temperature | Q10 factor on decomposition; and below 0 the moisture factor is replaced by `rhmoistfrozen` | src/Soil_Bgc.cpp:609-610, 619 |
| `m_sois.liq[il]` | layer liquid | root-zone liquid for N uptake; N immobilisation; N loss concentration | src/Vegetation_Bgc.cpp:1037, src/Soil_Bgc.cpp:692, 720-722 |
| `m_soi2l.qdrain`, `m_soi2l.qover` | sections 6 and 10 | N lost with drainage and with surface runoff | src/Soil_Bgc.cpp:717, 722 |
| `m_sois.draindepth` | section 2 | which layers take part in leaching | src/Soil_Bgc.cpp:187-194 |
| `m_soid.rtdpthawpct` | root-zone thaw flag | multiplier on GPP | src/Vegetation_Bgc.cpp:860, 866 |
| `btran` per PFT | section 8 | stomatal conductance, hence transpiration, hence the EET to PET ratio behind the GPP conductance factor | src/Vegetation_Env.cpp:109-111, 323, 338; see `canopy_environment.md` |

The decomposition moisture function is

$$f(\theta) = \frac{(\theta - \theta_{min})(\theta - \theta_{max})}{(\theta - \theta_{min})(\theta - \theta_{max}) - (\theta - \theta_{opt})^2}$$

floored at zero (src/Soil_Bgc.cpp:1041-1046), with $\theta$ the saturation `sws`; its three parameters belong to `cmt_bgcsoil.txt` and are documented under the soil biogeochemistry topic.

## 15. Routines present but not used

`Soil_Env::getInflFrozen` and `updateLayerTemp5Lat` sit under the banner "The following codes NOT used" (src/Soil_Env.cpp:1262-1375); `getInflFrozen` has no caller, and `updateLayerTemp5Lat` is called only from it. `Soil_Env::resetDiagnostic` is declared (include/Soil_Env.h:39) with no definition in `src/`. The diagnostic `d_soid.frasat` is averaged into monthly and yearly values (src/EnvData.cpp:555, 806), but the saturated fraction computed in `getRunoff` is a local variable (src/Soil_Env.cpp:851) and no line assigns `d_soid.frasat`.
