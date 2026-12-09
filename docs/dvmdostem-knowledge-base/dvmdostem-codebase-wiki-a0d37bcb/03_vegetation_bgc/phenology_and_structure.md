**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The structural side of vegetation in `src/Vegetation.cpp`: the foliage index, the leaf phenology index, leaf area index (static and dynamic), foliage projective cover, vegetation cover, the growing-season logic, and the exact points at which each enters the carbon and nitrogen fluxes.
**Last verified:** 2026-11-18

# Phenology and vegetation structure

## 1. Where this code sits

`src/Vegetation.cpp` defines "vegetation structure" (src/Vegetation.cpp:4). One `Vegetation` object serves the whole community (include/Cohort.h:64), and each of its routines loops over the ten plant functional types (PFTs), skipping those with `vegcov` of zero. It holds per-PFT pointers to the environmental and biogeochemical data (`ed[NUM_PFT]`, `bd[NUM_PFT]`, include/Vegetation.h:52-53).

Its parameters are the structure `vegpar_dim` (include/parameters.h:33-52), held as `vegdimpar` (include/Vegetation.h:26).

The monthly entry point is `Cohort::updateMonthly_DIMveg` (src/Cohort.cpp:836-875), called once per month after the environmental module and before the biogeochemistry (src/Cohort.cpp:383, 392, 398). It runs, in order (src/Cohort.cpp:868-874):

1. `veg.phenology(currmind)`
2. `veg.updateLai(currmind)`, with the comment "this must be done after phenology"
3. `veg.updateFpc()`
4. `veg.updateVegcov()`
5. `veg.updateFrootfrac()`

Before these, the stand age of every PFT is set to the years since disturbance, and if that is zero or less the running maximum of the foliage index is reset: `cd.m_vegd.foliagemx[ip] = 0.` (src/Cohort.cpp:857-864).

Because this runs before `updateMonthly_Bgc`, every structural quantity of month $m$ is computed from the carbon pools left at the end of month $m-1$.

## 2. Parameters of this file

All are read per PFT from `cmt_dimvegetation.txt` by `CohortLookup::assignVegDimension` (src/CohortLookup.cpp:189-225) and copied into `vegdimpar` by `Vegetation::initializeParameter` for PFTs with `vegcov > 0` (src/Vegetation.cpp:103-120).

| Name in the file | `CohortLookup` member | Read at | Used in |
|---|---|---|---|
| `vegfrac` | `vegcov` | src/CohortLookup.cpp:198 | Existence test of a PFT throughout; initial `cd->m_veg.vegcov` (src/Vegetation.cpp:134-135) |
| `ifwoody` | `ifwoody` | src/CohortLookup.cpp:199 | Passed to `getFfoliage` but not used there (section 3.3) |
| `ifdeciwoody` | `ifdeciwoody` | src/CohortLookup.cpp:200 | Not used in `src/Vegetation.cpp` equations |
| `ifperenial` | `ifperenial` | src/CohortLookup.cpp:201 | Selects the foliage index formula (src/Vegetation.cpp:469) |
| `nonvasculartype` | `nonvascular` | src/CohortLookup.cpp:202 | Nitrogen uptake formula and litterfall routing in `Vegetation_Bgc` (src/Vegetation_Bgc.cpp:495, 805) |
| `sla` | `sla` | src/CohortLookup.cpp:203 | LAI from leaf carbon (src/Vegetation.cpp:244); maximum leaf carbon (src/Vegetation.cpp:368) |
| `klai` | `klai` | src/CohortLookup.cpp:204 | Foliage cover from LAI (src/Vegetation.cpp:264, 298) |
| `minleaf` | `minleaf` | src/CohortLookup.cpp:205 | Floors of the leaf indices (src/Vegetation.cpp:435-437, 454-455) |
| `aleaf`, `bleaf`, `cleaf` | same | src/CohortLookup.cpp:206-208 | Unnormalised leaf index (src/Vegetation.cpp:431-433) |
| `kfoliage`, `cov` | same | src/CohortLookup.cpp:209-210 | Foliage index (src/Vegetation.cpp:473) |
| `m1`, `m2`, `m3`, `m4` | same | src/CohortLookup.cpp:211-214 | Only in commented-out code (src/Vegetation.cpp:475-483) |
| `frprod[0]` to `frprod[9]` | `frootfrac[i]` | src/CohortLookup.cpp:216-218 | Root profile (src/Vegetation.cpp:153-155) |
| `initial_lai` | `initial_lai` | src/CohortLookup.cpp:220 | Initial LAI (src/Vegetation.cpp:151) |
| `static_lai[0]` to `static_lai[11]` | `static_lai[im]` | src/CohortLookup.cpp:222-224 | Static LAI (src/Vegetation.cpp:241); yearly maximum LAI (src/Vegetation.cpp:500-507) |

The label of `sla` in the parameter file gives its unit as "m2/gC" (parameters/cmt_dimvegetation.txt:11). Units of the other parameters are not stated.

## 3. The foliage index `ffoliage`

### 3.1 The equation

`phenology` calls `getFfoliage` with the PFT's total vegetation carbon `bd[ip]->m_vegs.call` (src/Vegetation.cpp:340-342). For a perennial PFT:

$$f_{foliage} = \frac{1}{1 + k_{foliage}\,\exp\left(cov\cdot C_{veg}\right)}$$

(src/Vegetation.cpp:473). For a PFT with `ifperenial` false, $f_{foliage} = 1$; the comment says "annual: yearly max. not controlled by current plant C biomass (because it dies every year)" (src/Vegetation.cpp:469-471).

### 3.2 The ratchet

The result is then compared with the running maximum `cd->m_vegd.foliagemx[ipft]`: if larger, the maximum is raised; if smaller, the maximum is returned instead (src/Vegetation.cpp:485-490). The comment states the assumption: "foliage will not go down during a growth cycle". So within a growth cycle

$$f_{foliage}(t) = \max_{t' \le t}\ \frac{1}{1 + k_{foliage}\,\exp\left(cov\cdot C_{veg}(t')\right)}$$

The maximum is reset to zero only when the stand age is zero or less (src/Cohort.cpp:861-863), which is the case after a disturbance sets `cd.yrsdist = 0` (src/Cohort.cpp:818). It is saved to and restored from restart data (src/Cohort.cpp:1431; src/Vegetation.cpp:186).

### 3.3 What the equation implies

- With `cov` negative, the exponential falls as vegetation carbon rises and the index rises towards 1. With `cov` positive, the unratcheted value would fall as carbon rises; the ratchet then holds the index at the value reached at the lowest carbon. The code accepts either sign.
- The index depends on total vegetation carbon (`call`), not on leaf carbon.
- A separate formula for woody plants, using `m1` to `m4`, exists only as comments, as does the `if(!ifwoody)` test that would select it (src/Vegetation.cpp:468, 475-483). The argument `ifwoody` is therefore unused, and the formula with `kfoliage` and `cov` applies to woody and non-woody perennials alike. The label in the parameter file still describes `kfoliage` and `cov` as "for non-woody plant's f(foliage)" and `m1` to `m4` as "for woody plant's f(foliage)" (parameters/cmt_dimvegetation.txt:17, 19).

### 3.4 Where it enters the fluxes

| Use | Line |
|---|---|
| Multiplies GPP | src/Vegetation_Bgc.cpp:371, 863 |
| Multiplies potential nitrogen uptake of vascular PFTs | src/Vegetation_Bgc.cpp:499, 1055 |
| Multiplies `nmax` to give potential nitrogen uptake of non-vascular PFTs | src/Vegetation_Bgc.cpp:510 |
| Scales the yearly maximum LAI, and through it the maximum leaf carbon | src/Vegetation.cpp:509, 368 |

## 4. The leaf phenology index `fleaf`

### 4.1 The unnormalised index

`getUnnormleaf` (src/Vegetation.cpp:415-440) computes

$$u = \max\left(0.5\,minleaf,\ \ aleaf\cdot\min\left(1,\ \frac{E}{E^{max}_{prev}}\right) + bleaf\cdot u_{prev} + cleaf\right)$$

(src/Vegetation.cpp:425-437).

| Symbol | Code name | Source |
|---|---|---|
| $E$ | `eet` in `phenology` | Monthly transpiration of the PFT, `ed[ip]->m_v2a.tran` (src/Vegetation.cpp:346), the sum of the daily values (src/EnvData.cpp:404). The variable is named `eet`, but a comment explains that "originally it's using 'l2a.eet', which includes soil/veg evaporation - that may not relate to leaf phenology" (src/Vegetation.cpp:346-348). |
| $E^{max}_{prev}$ | `prveetmx` | Mean of up to ten previous yearly maxima of $E$ from the queue `cd->prveetmxque[ip]` (src/Vegetation.cpp:330-336). A value of zero or less is replaced by 1.0 (src/Vegetation.cpp:421-423). |
| $u_{prev}$ | `cd->m_vegd.unnormleaf[ip]` | The index of the previous month (src/Vegetation.cpp:349-352). |

The index is thus a first-order recursion in time, driven by transpiration relative to its historical maximum. The header comment of the parameters describes the purpose: "eet adjusted leaf phenology including previous eet, implied some of drought's extended effects on leaf development" (include/parameters.h:38-40).

### 4.2 The normalised index

`getFleaf` (src/Vegetation.cpp:444-461) divides by the mean of up to ten previous yearly maxima of $u$, taken from the queue `cd->prvunnormleafmxque[ip]` (src/Vegetation.cpp:322-328):

$$f_{leaf} = \min\left(1,\ \max\left(minleaf,\ \frac{u}{u^{max}_{prev}}\right)\right)$$

with the ratio taken as zero when $u^{max}_{prev} \le 0$ (src/Vegetation.cpp:448-458). Afterwards `phenology` sets $f_{leaf} = 0$ if the PFT's LAI is zero or less (src/Vegetation.cpp:355-357).

When the queue is empty the mean is zero, the ratio is taken as zero, and the index equals `minleaf`. The queues are filled only at the end of a year (src/CohortData.cpp:215-247) or from a restart file (src/Vegetation.cpp:198-207).

### 4.3 Where it enters the fluxes

`fleaf` enters in one place: the leaf carbon demand `dleafc = maxleafc * fleaf - c[I_leaf]`, floored at zero (src/Vegetation_Bgc.cpp:230-234), which caps the NPP allocated to leaves (src/Vegetation_Bgc.cpp:431). It is read in `delta` and passed to the GPP function (src/Vegetation_Bgc.cpp:369, 373), but the GPP equation does not use it (src/Vegetation_Bgc.cpp:863-866, 872-874).

A consequence of section 4.2 and this formula: while the queue of previous maxima is empty, a PFT with `minleaf` of zero has a leaf demand of zero.

## 5. Yearly tracking inside `phenology`

In January (`currmind == 0`) the yearly trackers are restarted from the current month (src/Vegetation.cpp:362-368):

| Tracker | January value | Later months |
|---|---|---|
| `eetmx[ip]` | this month's transpiration | raised when exceeded (src/Vegetation.cpp:370-372) |
| `unnormleafmx[ip]` | this month's $u$ | raised when exceeded (src/Vegetation.cpp:374-375) |
| `topt[ip]` | this month's air temperature | set to the air temperature of any month that raises `unnormleafmx` (src/Vegetation.cpp:389) |
| `growingttime[ip]` | this month's root-zone degree-days `rtdpgdd` | raised when exceeded (src/Vegetation.cpp:392-395) |
| `maxleafc[ip]` | `getYearlyMaxLAI(ip) / sla` | not changed in other months |

At the end of the year the four yearly values are pushed to the front of their queues, which are trimmed to ten entries (src/CohortData.cpp:215-247), after being copied from monthly to yearly storage (src/CohortData.cpp:189-195).

| Queue | Read by | Purpose |
|---|---|---|
| `prveetmxque` | src/Vegetation.cpp:331 | Normalises transpiration in the next years' $u$ |
| `prvunnormleafmxque` | src/Vegetation.cpp:323 | Normalises $u$ into `fleaf` |
| `toptque` | src/Vegetation_Bgc.cpp:207 | Optimum temperature of the GPP temperature scalar |
| `prvgrowingttimeque` | src/Vegetation_Bgc.cpp:241 | Feeds `prvttime`, which no active line uses (src/Vegetation_Bgc.cpp:239-250, 252-283) |

The optimum temperature of photosynthesis is therefore an emergent quantity: the air temperature of the month of peak leaf index, averaged over up to ten years. The source cites Tian et al. (1999) for this (src/Vegetation.cpp:377-388; src/Vegetation_Bgc.cpp:188-204).

### 5.1 The maximum leaf carbon

`getYearlyMaxLAI` takes the largest of the twelve `static_lai` values of the PFT and multiplies it by the current `ffoliage` (src/Vegetation.cpp:496-511). An earlier scaling by vegetation cover is commented out (src/Vegetation.cpp:502). `phenology` divides the result by `sla` to obtain `maxleafc` (src/Vegetation.cpp:368):

$$C^{max}_{leaf} = \frac{f_{foliage}\cdot\max_{m} LAI_{static}(m)}{sla}$$

This is evaluated only in January, with January's `ffoliage`.

## 6. Leaf area index: static versus dynamic

### 6.1 The switch

`updateLai` chooses between two sources according to the member `update_LAI_from_vegc` (src/Vegetation.cpp:240). `Cohort::updateMonthly_DIMveg` sets that member every month from two configuration values (src/Cohort.cpp:844-852):

| Configuration item | Read at | Role |
|---|---|---|
| `stage_settings.<stage>.dyn_lai` | src/ModelData.cpp:52, 61, 70, 79, 88 | Per run stage. Applied at the start of each stage (src/TEM.cpp:656, 702, 767, 828, 886) as `dynamic_lai_module`. |
| `model_settings.dynamic_lai` | src/ModelData.cpp:119 | One value for the run, stored as `md->dynamic_LAI`, described as "True: calculate LAI as a function of vegc, False: use static_lai from CohortLookup" (include/ModelData.h:111). |

LAI is dynamic only when both are true: if the stage module is on, `update_LAI_from_vegc` takes the value of `md->dynamic_LAI`; if the stage module is off, it is false (src/Cohort.cpp:844-852). The source comments on this arrangement: "it would be possible to have the module enabled, but the user has set the config file to use static LAI. Seems funky." (src/Cohort.cpp:845-848).

The shipped configuration has `dyn_lai` false for the pre-run stage and true for the other four (config/config.js:73, 83, 93, 103, 113), and `dynamic_lai` set to 1 with the comment "from model (1) or from input (0)" (config/config.js:127). The calibration controller exposes the stage switch as the command `dynlai` (src/CalController.cpp:732).

### 6.2 Static LAI

$$LAI = LAI_{static}(m)$$

the table value of the current month (src/Vegetation.cpp:241).

### 6.3 Dynamic LAI

$$LAI = sla\cdot C_{leaf}\qquad\text{if } C_{leaf} > 0$$

(src/Vegetation.cpp:243-244). If leaf carbon is zero or less and the growing season is open (`rtdpgrowstart > 0` and `rtdpgrowend < 0`), LAI is set to 0.001, with the comment "this is needed for leaf emerging" (src/Vegetation.cpp:246-248). If leaf carbon is zero or less outside the growing season, LAI is left at its previous value; there is no `else`.

The 0.001 exists because of the rule in section 4.2 that `fleaf` is zero when LAI is zero: without a non-zero LAI the leaf demand would stay at zero and a leafless PFT could not regrow leaves.

### 6.4 What changes between the two modes for the carbon cycle

Less than the names suggest. Neither `Vegetation_Bgc::getGPP` nor any other routine of `src/Vegetation_Bgc.cpp` reads LAI or foliage cover. The mode changes the carbon fluxes only by these routes:

| Route | Lines |
|---|---|
| LAI and foliage cover are the inputs to the daily canopy radiation and water balance, which determines transpiration and canopy evaporation. | src/Cohort.cpp:563-564; src/Vegetation_Env.cpp:61-81, 83-232 |
| Transpiration drives the leaf index $u$ and so `fleaf`. | src/Vegetation.cpp:346-353 |
| Actual and potential evapotranspiration set the water scalar `gv` of GPP. | src/Cohort.cpp:1163-1169; src/Vegetation_Bgc.cpp:179-186 |
| LAI of zero forces `fleaf` to zero. | src/Vegetation.cpp:355-357 |

In both modes the maximum leaf carbon, and with it the cap on leaf allocation, comes from the `static_lai` table (section 5.1). In a dynamic-LAI run the table is therefore still an active input: its largest value, times `ffoliage`, divided by `sla`, is the ceiling towards which leaf carbon is allocated, and LAI then follows leaf carbon through the same `sla`.

In dynamic mode there is a loop that static mode does not have: leaf carbon sets LAI, LAI sets canopy water fluxes, and those set `fleaf` and `gv`, which act back on leaf allocation and GPP.

## 7. Foliage projective cover and vegetation cover

`updateFpc` (src/Vegetation.cpp:256-286) computes for each PFT

$$fpc = 1 - \exp\left(-klai\cdot LAI\right)$$

(src/Vegetation.cpp:264), and if the sum over PFTs exceeds 1 divides each by the sum (src/Vegetation.cpp:275-283). The sum is stored as `cd->m_vegd.fpcsum`.

`updateVegcov` (src/Vegetation.cpp:292-315) computes the same expression and raises `vegcov` to it if it is larger; `vegcov` never decreases here (src/Vegetation.cpp:298-302). The state definition describes `vegcov` as "max. fpc over time" and `fpc` as "foliage percentage coverage (seasonally dynamics), related to LAI" (include/states.h:33-38). The source notes that "this is not same as FPC" and that the treatment is provisional (src/Vegetation.cpp:288-291).

`fpc` is passed with LAI to the canopy radiation and water routines (src/Cohort.cpp:563-564), where it scales incoming radiation, PAR and precipitation onto the canopy (src/Vegetation_Env.cpp:66-72, 93-94). It is not used in `src/Vegetation_Bgc.cpp`, whose header states that its fluxes are "NOT 'fpc' adjusted" (src/Vegetation_Bgc.cpp:44-45). `vegcov` is used throughout as the test of whether a PFT exists (for example src/Cohort.cpp:718).

The PAR in the GPP equation is the atmospheric value `ed->m_a2l.par` (src/Vegetation_Bgc.cpp:366), not the canopy-absorbed PAR `d_a2v.parabsorb` that `Vegetation_Env::updateRadiation` computes from LAI (src/Vegetation_Env.cpp:72-76).

## 8. The growing season

The growing-season state is kept in the environmental data, not in `Vegetation`, and is computed daily in `EnvData::grnd_endOfDay` (src/EnvData.cpp:415, 613-669).

| Quantity | Rule | Line |
|---|---|---|
| Daily thaw flag `d_soid.rtdpthawpct` | 1 if the mean temperature of the top root zone `rtdpts` is at least 0.10, else 0 | src/Soil_Env.cpp:396-408 |
| Depth of that zone | the parameter `rtdp4gdd` | src/Soil_Env.cpp:371-372; src/CohortLookup.cpp:429 |
| Start of growing season `rtdpgrowstart` | the day of year on which the flag has been 1 for five consecutive days | src/EnvData.cpp:616-628 |
| End of growing season `rtdpgrowend` | once started, the day of year on which the flag has been 0 for five consecutive days | src/EnvData.cpp:641-646 |
| Degree-days `rtdpgdd` | sum of daily `rtdpts` while the season is open; reset to zero at start and at end | src/EnvData.cpp:630-631, 647-648, 662-666 |
| Monthly thaw fraction `m_soid.rtdpthawpct` | mean of the daily flags | src/EnvData.cpp:669 |

These enter the plant code at three points:

- The monthly thaw fraction multiplies GPP (src/Vegetation_Bgc.cpp:860, 866).
- The open-season test gates the 0.001 LAI of leaf emergence in dynamic mode (src/Vegetation.cpp:246-248).
- The degree-days are tracked as `growingttime` (src/Vegetation.cpp:365, 392-395), whose only consumer is the disabled seasonal litterfall (section 5).

The start and end days are written to the `GROWSTART` and `GROWEND` outputs from `edall->y_soid.rtdpGSoutput` and `rtdpGEoutput` (src/Runner.cpp:2283, 2296).

## 9. Root fractions

`initializeState` converts the ten `frprod` percentages to fractions (src/Vegetation.cpp:153-155). `updateFrootfrac` normalises them to sum to one for each PFT with cover (src/Vegetation.cpp:523-536); its own comment says "currently, it's only do some checking" and "Not sure how useful this code is" (src/Vegetation.cpp:514-521). The mapping of this ten-layer profile onto actual soil layers is done in `Cohort::getSoilFineRootFrac_Monthly` (src/Cohort.cpp:928-956) and is what plant nitrogen uptake reads; see [nitrogen_uptake_and_limitation.md](nitrogen_uptake_and_limitation.md).

## 10. Output variables

| Output | Model variable | Line |
|---|---|---|
| `LAI` by PFT | `cd.m_veg.lai[ip]`, yearly `cd.y_veg.lai[ip]` | src/Runner.cpp:2784-2785 |
| `LAI` total | sum of the above over PFTs with `vegcov > 0` | src/Runner.cpp:2811-2813 |
| `GROWSTART`, `GROWEND` | `edall->y_soid.rtdpGSoutput`, `edall->y_soid.rtdpGEoutput` | src/Runner.cpp:2296, 2283 |

The yearly LAI is the mean of the twelve monthly values (src/CohortData.cpp:182). No output named for `fleaf`, `ffoliage`, `fpc` or `vegcov` appears in `config/output_spec.csv` at this commit.

## 11. Notes on the source

1. **`m1`, `m2`, `m3`, `m4` are read and never used.** They are read twice (src/CohortLookup.cpp:211-214; src/Vegetation.cpp:75-78), copied (src/Vegetation.cpp:115-118), and referenced only in comments (src/Vegetation.cpp:477-480).
2. **`ifwoody` is passed to `getFfoliage` and not used** (src/Vegetation.cpp:464, 468).
3. **The static LAI table matters in dynamic mode** through `maxleafc` (section 6.4). The configuration comment "from model (1) or from input (0)" (config/config.js:127) does not reveal this.
4. **Two switches for one behaviour.** Dynamic LAI needs both the stage switch and the run-wide setting (section 6.1). `md->dynamic_LAI` is a `bool` filled with `asInt()` (include/ModelData.h:111; src/ModelData.cpp:119).
5. **The type flags of a non-vascular PFT are zeroed once and then restored.** `initializeState` sets `ifwoody`, `ifdeciwoody` and `ifperenial` to zero for a PFT with `nonvascular > 0`, under the comment "checking and resetting" (src/Vegetation.cpp:141-145). `updateVegcov`, which runs every month, copies all four flags back from the parameter values for any PFT with cover above 1e-5, without that reset (src/Vegetation.cpp:304-308). After the first monthly update the `ifperenial` of a non-vascular PFT is therefore whatever the parameter file says, and that decides whether its `ffoliage` is 1 or the carbon-dependent formula (src/Vegetation.cpp:469-474).
6. **The constructor reads the file a second time and mislabels one line.** `Vegetation(int, const ModelData*)` parses `cmt_dimvegetation.txt` itself (src/Vegetation.cpp:52-54). Its first read stores the `vegfrac` line in `vegdimpar.cov` (src/Vegetation.cpp:61), four lines are skipped (src/Vegetation.cpp:62-65), and `vegdimpar.cov` is later overwritten with the real `cov` line (src/Vegetation.cpp:74). A statement `l.front();` with no effect sits between (src/Vegetation.cpp:73). The comments there ask "MAYBE WE DON'T NEED TO SET PARAMETERS HERE?" (src/Vegetation.cpp:48-49). `initializeParameter` then overwrites the values from `CohortLookup` for PFTs with cover (src/Vegetation.cpp:106-119).
7. **The variable called `eet` in `phenology` is transpiration**, as the code's own comment explains (section 4.1). The parameter-file label still says "EET/PET controlled phenology" (parameters/cmt_dimvegetation.txt:13); no potential evapotranspiration enters `getUnnormleaf`.
8. **The comment above `getFleaf` is out of date**: it calls the index "f(phenology) in gpp calculation" (src/Vegetation.cpp:442-443), but the GPP equation does not use it.
9. **`updateVegcov` has no existence test.** Unlike the other routines it loops over all ten PFTs without checking `vegcov > 0` first (src/Vegetation.cpp:296-302).
10. **Hard-coded constants:** the 0.5 in the floor of the unnormalised index (src/Vegetation.cpp:435-436); the 0.001 emergence LAI (src/Vegetation.cpp:247); the five-day rule of the growing season (src/EnvData.cpp:625, 642); the 0.10 temperature threshold (src/Soil_Env.cpp:404); the ten-year queue length (src/CohortData.cpp:224, 231, 238, 245).
