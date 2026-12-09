**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The canopy radiation and water balance of `src/Vegetation_Env.cpp`: radiation reflected, absorbed and transmitted, interception of rain and snow, canopy evaporation, transpiration, sublimation, potential and actual evapotranspiration, and what is handed to the carbon code.
**Last verified:** 2026-11-19

# Canopy environment

## 1. One object per PFT, called daily

The cohort owns an array `Vegetation_Env vegenv[NUM_PFT]` (src/Cohort.cpp:107). Each element is told its PFT index (src/Cohort.cpp:243) and copies ten parameters of `cmt_envcanopy.txt` into its `envpar` (src/Vegetation_Env.cpp:36-47; see `environment_parameters.md`). The file header states that the calculation "is for ONE PFT only" and that there are "No calibrated Parameters at this stage" (src/Vegetation_Env.cpp:14-18).

In the daily loop, for every PFT with positive cover, the cohort first sets the soil water factor `btran`, then calls two routines in this order (src/Cohort.cpp:531-565):

1. `vegenv[ip].updateRadiation(cd.m_veg.lai[ip], cd.m_veg.fpc[ip])` (src/Cohort.cpp:563)
2. `vegenv[ip].updateWaterBalance(daylength, cd.m_veg.lai[ip], cd.m_veg.fpc[ip])` (src/Cohort.cpp:564)

Both receive the monthly leaf area index and the monthly foliar projective cover (FPC) of that PFT. These calls come before the ground thermal, snow and soil water steps of the same day (src/Cohort.cpp:630-639), so the canopy uses the soil state left by the previous day.

All fluxes written by these routines are scaled by the PFT's FPC, which the source marks repeatedly ("FPC adjusted", src/Vegetation_Env.cpp:66, 72, 93).

## 2. Radiation (`updateRadiation`, src/Vegetation_Env.cpp:61-80)

With $R$ the incident shortwave `d_a2l.nirr` in W/m2, $f$ the FPC, $\alpha$ the parameter `albvisnir`, $k$ the parameter `er` and $L$ the leaf area index:

$$sw_{refl} = R\, f\, \alpha$$

$$sw_{down} = R\, f - sw_{refl}$$

$$sw_{thfl} = sw_{down}\; e^{-k L}$$

$$sw_{inter} = sw_{down} - sw_{thfl}$$

(src/Vegetation_Env.cpp:66-69). `swrefl` is the radiation reflected by the canopy, `swdown` what enters it, `swthfl` what passes through to the ground, and `swinter` what the canopy absorbs. A single albedo is used for all shortwave; there is no separate visible and near-infrared treatment in this routine.

Photosynthetically active radiation is handled the same way from `d_a2l.par` (src/Vegetation_Env.cpp:72-76):

$$par_{down} = PAR\, f\,(1 - \alpha), \qquad par_{absorb} = par_{down}\left(1 - e^{-k L}\right)$$

The routine also computes a light multiplier for stomatal conductance, converting `pardown` to a photon flux with `EPAR = 4.55` umol/J (src/Vegetation_Env.cpp:63, 78-79):

$$m_{ppfd} = \frac{par_{down}\cdot 4.55}{par_{down}\cdot 4.55 + ppfd_{50}}$$

The transmitted shortwave `swthfl` is what the ground routines use on the vegetated fraction: the soil surface and the snow surface both take `swthfl * fpcsum + nirr * (1 - fpcsum)` as incoming shortwave (src/Soil_Env.cpp:319-320, src/Snow_Env.cpp:82-83).

## 3. Water balance (`updateWaterBalance`, src/Vegetation_Env.cpp:83-236)

### 3.1 Inputs

Day length is converted from hours to seconds (src/Vegetation_Env.cpp:85). Rain and snow on the canopy are the land values times FPC (src/Vegetation_Env.cpp:91-94). Vapour pressure deficit `d_atmd.vpd` (treated as Pa, src/Vegetation_Env.cpp:134) and air temperature `d_atms.ta` come from the atmosphere data (src/Vegetation_Env.cpp:89-90).

Everything below runs only when leaf area index is positive. Otherwise every canopy flux and both canopy stores are set to zero, including throughfall (src/Vegetation_Env.cpp:218-235). In that case rain and snow still reach the ground through the uncovered-fraction terms of the ground routines (src/Soil_Env.cpp:519-520, src/Snow_Env.cpp:15-17).

### 3.2 Interception and throughfall

Rain (`getRainInterception`, src/Vegetation_Env.cpp:343-362). Rain is converted to cm, a maximum interception is computed, and converted back to mm:

$$I_{max} = 10\left[P_{cm} - \left((0.77\, P_{cm} - 0.05) + 0.02\, P_{cm}\right)\right]$$

(src/Vegetation_Env.cpp:347-353). Interception is all the rain when rain is at most $I_{max}$, and $I_{max}$ otherwise (src/Vegetation_Env.cpp:355-359). Leaf area index is an argument but does not appear in the formula; the source notes "may need to add LAI adjustment?" and that there is no citation for the equation and no known reason why the parameter `ircoef` is not used (src/Vegetation_Env.cpp:348-351).

Snow (`getSnowInterception`, src/Vegetation_Env.cpp:364-381):

$$I_{snow} = \min(snow,\ iscoef \cdot L)$$

Throughfall is the remainder in each case: `rthfl = rnfl - rinter` and `sthfl = snfl - sinter` (src/Vegetation_Env.cpp:99-102).

### 3.3 Stomatal conductance

`getLeafStomaCond` (src/Vegetation_Env.cpp:299-341) is called only when `btran > 0`; otherwise stomatal conductance is zero (src/Vegetation_Env.cpp:106-112). It is a product of multipliers on the maximum conductance:

$$g_{st} = g_{max}\cdot m_{ppfd}\cdot m_{vpd}\cdot m_{co2}\cdot m_{tmin}\cdot m_{psi}$$

(src/Vegetation_Env.cpp:338-339), where:

| Multiplier | Definition | Where |
|---|---|---|
| $m_{ppfd}$ | $ppfd/(ppfd + ppfd_{50})$ with $ppfd = par_{down}\cdot 4.55$ | src/Vegetation_Env.cpp:110, 312 |
| $m_{vpd}$ | 1 below `vpd_open`; 0 above `vpd_close`; $(vpd_{close} - vpd)/(vpd_{close} - vpd_{open})$ between | src/Vegetation_Env.cpp:315-321 |
| $m_{co2}$ | the literal 1 | src/Vegetation_Env.cpp:324 |
| $m_{tmin}$ | with $t_{min} = T_{air} - 5$: 1 above 0; 0 below -8; $1 + 0.125\, t_{min}$ between | src/Vegetation_Env.cpp:325-336 |
| $m_{psi}$ | `btran`, the soil water factor | src/Vegetation_Env.cpp:323 |

The offset of 5 is explained in the source as "derived from mean air temperature and minimum air temperature difference from station data of Fairbanks" (src/Vegetation_Env.cpp:327-329). `m_ppfd` and `m_vpd` are returned by reference and stored in `d_vegd` (src/Vegetation_Env.cpp:110-111).

`btran` is the root-weighted soil water factor from `Soil_Env::getSoilTransFactor` for vascular PFTs, and a 0 or 1 switch on humidity and top-layer saturation for non-vascular ones (src/Cohort.cpp:533-560; equations in `soil_hydrology.md`, section 8). This is where soil moisture enters the canopy.

### 3.4 Conductances and resistances

With $g_{bl}$ = `gl_bl`, $g_c$ = `gl_c` and $L$ the leaf area index (src/Vegetation_Env.cpp:115-128):

$$g_{t} = \frac{g_{bl}\, g_{st}}{g_{bl} + g_{st} + g_c} \quad\text{(leaf, transpiration)}$$

$$g_{t,pet} = \frac{g_{bl}\, g_{max}}{g_{bl} + g_{max} + g_c} \quad\text{(leaf, potential transpiration)}$$

$$g_{e,canopy} = g_{bl}\, L, \qquad g_{sh,canopy} = g_{bl}\, L$$

The potential form replaces the actual stomatal conductance with its maximum, so every multiplier of section 3.3 is treated as 1. A temperature and pressure correction `gcorr` is set to the literal 1, with the original expression commented out (src/Vegetation_Env.cpp:105).

Note the scale of each: evaporation of intercepted water uses the canopy conductance (leaf value times LAI), while transpiration uses the per-leaf values `1/gl_t_wv` and `1/gl_sh` without the LAI factor (src/Vegetation_Env.cpp:137-138, 156-157, 182-183).

### 3.5 Penman-Monteith

`getPenMonET(ta, vpd, irad, rv, rh)` (src/Vegetation_Env.cpp:238-268) returns a rate in mm/s. With $c_p = 1004.64$ J/kgK, $p = 101300$ Pa, $\varepsilon = 0.6219$ and $\sigma = 5.67\times10^{-8}$:

$$\rho = 1.292 - 0.00428\, T, \qquad r_r = \frac{\rho\, c_p}{4\sigma\, T_K^{3}}, \qquad r_{hr} = \frac{r_h\, r_r}{r_h + r_r}$$

$$\lambda = 2.5023\times10^{6} - 2430.54\, T$$

$$e_s(T) = 610.7\,\exp\!\left(\frac{17.38\, T}{239 + T}\right), \qquad s = \frac{e_s(T + 0.2) - e_s(T - 0.2)}{0.4}$$

$$ET = \frac{1}{\lambda}\cdot\frac{s\, R_{abs} + \rho\, c_p\, vpd / r_{hr}}{\dfrac{p\, c_p\, r_v}{\lambda\, \varepsilon\, r_{hr}} + s}$$

(src/Vegetation_Env.cpp:242-267). The radiation term passed in is the canopy-absorbed shortwave `swinter` in every call (src/Vegetation_Env.cpp:129-131). `Soil_Env::getPenMonET` is a copy of the same function (src/Soil_Env.cpp:668-698).

### 3.6 Canopy evaporation and transpiration

Two cases, by whether rain was intercepted that day.

**Rain intercepted** (src/Vegetation_Env.cpp:136-179). The evaporation rate of wet canopy `et1` uses the canopy resistances. The time needed to evaporate the intercepted rain is

$$t_{wet} = \frac{rinter}{et1}$$

- If $t_{wet}$ exceeds the day length, the canopy stays wet all day: transpiration is 0 and evaporation is `et1 * daylsec` (or 0 when day length is 0) (src/Vegetation_Env.cpp:145-152).
- Otherwise all intercepted rain evaporates, `evap = rinter`; the day length is shortened by $t_{wet}$; and transpiration is the dry-canopy rate `et2`, computed with the leaf resistances, times the remaining time (src/Vegetation_Env.cpp:153-160).

**No rain intercepted** (src/Vegetation_Env.cpp:180-191). Evaporation is 0 and transpiration is the dry-canopy rate times the full day length.

### 3.7 Potential evaporation and transpiration

The same two cases are repeated with the potential conductances to give `evap_pet` and `tran_pet` (src/Vegetation_Env.cpp:162-179, 186-190). Two details of the intercepted-rain case:

- When the canopy stays wet all day under the potential rate, `evap_pet` is set equal to the actual `evap`, not to `et1_pet * daylsec` (src/Vegetation_Env.cpp:164-167).
- `daylsec` is the same local variable in both blocks. The actual block subtracts its wet time at src/Vegetation_Env.cpp:155, and the potential block then tests and subtracts again at src/Vegetation_Env.cpp:164 and 174. Potential transpiration on such a day is therefore computed over a day length already shortened by the actual wet time.

### 3.8 Canopy sublimation and the canopy stores

`getCanopySubl(swdown, sinter, lai)` (src/Vegetation_Env.cpp:270-297) limits sublimation three ways:

$$S = \min\left(sinter,\ \frac{sw_{down}\cdot 86400}{(\lambda_w + \lambda_f)/10^{7}},\ L\cdot iscoef\right)$$

with $\lambda_w = 2.501\times10^{6}$ and $\lambda_f = 3.337\times10^{5}$ J/kg (src/Vegetation_Env.cpp:275-282). The divisor is written `10e6` in the code (src/Vegetation_Env.cpp:279), which is $10^{7}$; the adjacent comment describes the intent as changing "the unit from J/kg to MJ/mm". The radiation passed in is `swdown`, the shortwave entering the canopy, not the absorbed part (src/Vegetation_Env.cpp:193).

The stores are then updated and drained (src/Vegetation_Env.cpp:196-217):

$$snow_{canopy} \mathrel{+}= sinter - S, \qquad water_{canopy} \mathrel{+}= rinter - evap$$

Anything above `0.10 * LAI` mm of snow leaves as snow drip `sdrip`, and anything above `0.05 * LAI` mm of water leaves as rain drip `rdrip`. The source calls both limits "arbitrary - needs more mechanism" (src/Vegetation_Env.cpp:199-201, 209-211).

The diagnostics `cc` and `rc` are the canopy conductance `gl_bl * LAI` and its inverse (src/Vegetation_Env.cpp:194-195).

## 4. Where the canopy fluxes go

| Output | Consumer | Where |
|---|---|---|
| `d_v2g.rthfl`, `d_v2g.rdrip` | water reaching the soil surface | src/Soil_Env.cpp:519 |
| `d_v2g.sthfl`, `d_v2g.sdrip` | snow added to the snowpack | src/Snow_Env.cpp:15 |
| `d_v2g.swthfl` | shortwave at the soil or snow surface | src/Soil_Env.cpp:319, src/Snow_Env.cpp:82 |
| `d_v2a.tran` per PFT | community transpiration and the transpiration-weighted root fraction that distribute root water uptake | src/Cohort.cpp:578-600 |
| `d_v2a.evap`, `tran`, `sublim` | actual evapotranspiration `eet` | src/Cohort.cpp:1163-1165 |
| `d_v2a.evap_pet`, `tran_pet`, `sublim` | potential evapotranspiration `pet` | src/Cohort.cpp:1167-1169 |

The PFT values are summed into the community structure `edall` by `getEd4allveg_daily` (src/Cohort.cpp:1129-1145).

## 5. Actual and potential evapotranspiration

`Cohort::getEd4land_daily` assembles both, per PFT and for the community (src/Cohort.cpp:1158-1180):

$$EET = evap_{canopy} + sublim_{canopy} + tran + sublim_{snow} + evap_{soil}$$

$$PET = evap_{pet,canopy} + sublim_{canopy} + tran_{pet} + sublim_{snow} + evap_{pet,soil}$$

The last term of PET, `d_soi2a.evap_pet`, is zeroed each day (src/EnvData.cpp:352) and no line in `src/` assigns it a computed value, so it contributes zero while the actual soil evaporation is included in EET. The two sublimation terms are the same in both sums.

## 6. What the carbon code receives

**The water scalar on GPP.** `Vegetation_Bgc::prepareIntegration` reads the monthly `m_l2a.pet` and `m_l2a.eet`, replaces a non-positive PET by 0.0001, and computes a conductance factor (src/Vegetation_Bgc.cpp:179-186):

$$g_v = \begin{cases} \max\left(0,\ -10\left(\dfrac{EET}{PET}\right)^{2} + 2.9\,\dfrac{EET}{PET}\right) & \dfrac{EET}{PET} \le 0.1 \\[2ex] 0.1 + 0.9\,\dfrac{EET}{PET} & \text{otherwise} \end{cases}$$

capped at 1 (src/Vegetation_Bgc.cpp:897-916). In `getGPP` this factor scales the CO2 seen by the leaf, `ci = co2 * gv`, and GPP is `cmax * foliage * ci/(kc + ci)` times the light, temperature and thaw factors (src/Vegetation_Bgc.cpp:859-866). So the canopy water balance reaches photosynthesis through the ratio of actual to potential evapotranspiration, not through `btran` directly: `btran` lowers stomatal conductance, which lowers actual transpiration relative to the potential one.

**Light for GPP.** `getGPP` is called with `ed->m_a2l.par`, the incident PAR (src/Vegetation_Bgc.cpp:366, 373), and uses `fpar = par/(ki + par)` (src/Vegetation_Bgc.cpp:861). The canopy-absorbed PAR `parabsorb` computed in section 2 is summed to the community (src/Cohort.cpp:1139) but `git grep "ed->" -- src/Vegetation_Bgc.cpp` shows no read of it there.

**The thaw factor.** `m_soid.rtdpthawpct` multiplies GPP (src/Vegetation_Bgc.cpp:860, 866); it comes from the soil thermal step, not the canopy (see `soil_temperature_and_freeze_thaw.md`, section 8.1).

**Leaf phenology.** The foliage growth index uses the PFT's monthly transpiration as its "eet": `double eet = ed[ip]->m_v2a.tran`, with a comment that it originally used `l2a.eet` (src/Vegetation.cpp:346-349).

**C:N adaptation.** Yearly EET and PET are passed to `adapt_c2n_ratio_with_co2` (src/Cohort.cpp:725).

## 7. State and restart

The canopy has two state variables, `d_vegs.rwater` and `d_vegs.snow`, initialised from `initvegwater` and `initvegsnow` (src/Vegetation_Env.cpp:50-53) or from the restart data (src/Vegetation_Env.cpp:55-58). The class also holds a `FirData` pointer set by `setFirData` (src/Vegetation_Env.cpp:391-393); no routine in this file reads it.

## 8. Things a reader might assume that the code does not do

- No canopy temperature or leaf energy balance is solved; air temperature is used throughout (src/Vegetation_Env.cpp:90).
- CO2 has no effect on stomatal conductance; `m_co2` is the literal 1 (src/Vegetation_Env.cpp:324).
- Rain interception does not depend on leaf area or on `ircoef` (src/Vegetation_Env.cpp:343-362).
- Air pressure in Penman-Monteith is the constant 101300 Pa (src/Vegetation_Env.cpp:244).
