**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the vegetation carbon and nitrogen topic: what it covers, its pages, and every routine of `src/Vegetation_Bgc.cpp` and `src/Vegetation.cpp` in call order.
**Last verified:** 2026-11-18

# Vegetation carbon and nitrogen (topic 03)

## What this topic covers

This topic documents the plant side of the carbon and nitrogen cycle of DVM-DOS-TEM: gross primary production (GPP), maintenance and growth respiration, net primary production (NPP), plant nitrogen uptake and nitrogen limitation, allocation of new production to leaf, stem and root, litterfall, nitrogen resorption, and the vegetation pools those fluxes change. It also documents the structural side that feeds the fluxes: leaf phenology, the foliage index, leaf area index (LAI), foliage projective cover and the growing season.

The main file is `src/Vegetation_Bgc.cpp` (1,117 lines). Its own header comment states the purpose as "Calculating (IN)GPP, (IN)NPP, RM, RG, N UPTAKE and resulted C & N changes" (src/Vegetation_Bgc.cpp:21-22). The class is instantiated once per plant functional type (PFT): a cohort holds `Vegetation_Bgc vegbgc[NUM_PFT]` (include/Cohort.h:76), and the file's header comment says "The calculation is for ONE PFT only" (src/Vegetation_Bgc.cpp:36-38). `NUM_PFT` is 10 and `NUM_PFT_PART` is 3, with the compartment indices `I_leaf = 0`, `I_stem`, `I_root` (include/cohortconst.h:5-9).

The structural file is `src/Vegetation.cpp` (561 lines). Unlike `Vegetation_Bgc`, one `Vegetation` object serves all PFTs of the community (include/Cohort.h:64), and its routines loop over PFTs internally (src/Vegetation.cpp:13-15).

The data carrier is `BgcData` (include/BgcData.h:20-79): one object per PFT (`BgcData bd[NUM_PFT]`, include/Cohort.h:83) plus one community total, `bdall`. It holds monthly (`m_`) and yearly (`y_`) copies of the state, diagnostic and flux structures defined in `include/states.h`, `include/diagnostics.h` and `include/fluxes.h`.

All fluxes in `Vegetation_Bgc` are per unit of ground and are not scaled by foliage projective cover: the header comment says "all calculations are NOT 'fpc' adjusted - so, the unit is PER projected ground" (src/Vegetation_Bgc.cpp:44-45).

## What this topic does not cover

The parameter reader (`src/CohortLookup.cpp`) is documented in another topic; here it is cited only for the line where each member is read. The integrator (`src/Integrator.cpp`) is cited only for the order in which it calls the vegetation routines. Soil carbon and nitrogen (`src/Soil_Bgc.cpp`), fire (`src/WildFire.cpp`) and the canopy water and energy balance (`src/Vegetation_Env.cpp` beyond the parts the carbon code reads) belong to other topics.

## Pages

| Page | What it documents |
|---|---|
| [gpp_npp_and_respiration.md](gpp_npp_and_respiration.md) | The GPP equation and each of its scalars, the two versions of GPP and NPP the model carries (`ingpp`/`innpp` not limited by nitrogen, `gpp`/`npp` limited), the `nfeed` and `avlnflg` switches, maintenance respiration (`kra`, `krb[]`), growth respiration (`frg`) and NPP. |
| [nitrogen_uptake_and_limitation.md](nitrogen_uptake_and_limitation.md) | Potential plant nitrogen uptake (`nmax`, `knuptake`, the root and moisture terms), the nitrogen requirement from the C:N ratios, how a nitrogen shortfall reduces GPP and NPP, structural and labile nitrogen, resorption, and the yearly C:N adjustment. |
| [allocation_litterfall_and_pools.md](allocation_litterfall_and_pools.md) | Partition of NPP among leaf, stem and root (`cpart`), carbon and nitrogen litterfall (`cfall[]`, `nfall[]`), standing dead material, the vegetation pools and their names in the code, and the order of updates within a time step. |
| [phenology_and_structure.md](phenology_and_structure.md) | `src/Vegetation.cpp`: the leaf phenology index `fleaf`, the foliage index `ffoliage`, LAI (static versus dynamic, `dyn_lai`), foliage projective cover, the growing-season logic, and how each enters the carbon fluxes. |
| [parameters_to_outputs.md](parameters_to_outputs.md) | A table tracing each parameter of the plant cycle to the flux or pool it controls and to the output variables written by `src/Runner.cpp`, with the direction of the effect where the equation makes it unambiguous. |

## Where the vegetation routines are called from

The monthly driver calls the structural update first and the biogeochemistry second. `Cohort::updateMonthly_DIMveg` is called at src/Cohort.cpp:392 and `Cohort::updateMonthly_Bgc` at src/Cohort.cpp:398, the latter only when the `bgc` module is on (src/Cohort.cpp:395).

Inside `Cohort::updateMonthly_Bgc` (src/Cohort.cpp:699), the vegetation of every PFT with `vegcov > 0` is processed before the soil (src/Cohort.cpp:717-730), then the PFT values are summed into the community total (src/Cohort.cpp:732), and only then is the soil integrated (src/Cohort.cpp:742-746).

For one PFT and one month the sequence is (src/Cohort.cpp:719-722):

1. `vegbgc[ip].prepareIntegration(md->get_nfeed())`
2. `vegintegrator[ip].updateMonthlyVbgc()`, which copies the pools into the integrator's state vector, integrates, and copies pools and fluxes back (src/Integrator.cpp:193-210). Each evaluation of the derivative calls `veg->delta()`, `veg->deltanfeed()`, `veg->deltastate()` in that order (src/Integrator.cpp:517-520).
3. `vegbgc[ip].afterIntegration()`
4. `bd[ip].veg_endOfMonth(currmind)`, the yearly accumulation.

In December (`currmind==11`) the C:N ratios of new production are re-derived by `adapt_c2n_ratio_with_co2` (src/Cohort.cpp:724-725).

## Routines of `src/Vegetation_Bgc.cpp` in call order

### Set-up (once per PFT)

| Routine | Line | What it does |
|---|---|---|
| `Vegetation_Bgc::Vegetation_Bgc()` | src/Vegetation_Bgc.cpp:56 | Constructor. Sets one value only: `bgcpar.dc2n = 0.000519`, the change in C:N per ppm of CO2 (src/Vegetation_Bgc.cpp:57). No other member is initialised here. |
| `setCohortLookup`, `setCohortData`, `setEnvData`, `setBgcData` | src/Vegetation_Bgc.cpp:1090-1104 | Store the four data pointers `chtlu`, `cd`, `ed`, `bd`. Called at src/Cohort.cpp:165-168. The header comment says five pointers including `fd` (src/Vegetation_Bgc.cpp:40-42); the class has only these four (include/Vegetation_Bgc.h:79-83). |
| `initializeParameter()` | src/Vegetation_Bgc.cpp:69 | Copies this PFT's column of the `CohortLookup` arrays into `bgcpar` (struct `vegpar_bgc`) and `calpar` (struct `vegpar_cal`). Called at src/Cohort.cpp:247 and again by the calibration controller at src/CalController.cpp:621. |
| `initializeState()` | src/Vegetation_Bgc.cpp:116 | Sets the pools from `initvegc`, `initvegn`, `initdeadc`, `initdeadn`; 95 percent of initial nitrogen becomes structural and 5 percent labile (src/Vegetation_Bgc.cpp:122, 126). Called at src/Cohort.cpp:249. |
| `set_state_from_restartdata()` | src/Vegetation_Bgc.cpp:147 | Alternative to `initializeState`: sets the pools and `bgcpar.c2neven[]` from a restart file. Called at src/Cohort.cpp:1362. |

### Every month (per PFT)

| Order | Routine | Line | What it does |
|---|---|---|---|
| 1 | `prepareIntegration(nfeedback)` | src/Vegetation_Bgc.cpp:175 | Sets the nitrogen switch, the water scalar `gv`, the GPP temperature scalar `ftemp`, the respiration temperature factor `raq10`, the leaf carbon demand `dleafc`, moves standing dead material towards woody debris, and copies the pools into `tmp_vegs`. |
| 1a | `getGV(eet, pet)` | src/Vegetation_Bgc.cpp:897 | Water scalar from the ratio of actual to potential evapotranspiration. Called at src/Vegetation_Bgc.cpp:186. |
| 1b | `getTempFactor4GPP(tair, prev_topt)` | src/Vegetation_Bgc.cpp:918 | Temperature scalar of GPP. Called at src/Vegetation_Bgc.cpp:218. |
| 1c | `getRaq10(tair)` | src/Vegetation_Bgc.cpp:962 | Temperature factor of plant respiration and of nitrogen uptake. Called at src/Vegetation_Bgc.cpp:221. |
| 2 | `delta()` | src/Vegetation_Bgc.cpp:350 | Fluxes without nitrogen limitation: GPP, maintenance respiration per compartment, allocation of the remainder to `innpp[]` and growth respiration, `ingpp[]`, and carbon litterfall. |
| 2a | `getGPP(co2, par, leaf, foliage, ftemp, gv)` | src/Vegetation_Bgc.cpp:843 | The GPP equation. Called at src/Vegetation_Bgc.cpp:373. |
| 2b | `getKr(vegc, ipart)` | src/Vegetation_Bgc.cpp:952 | Maintenance respiration rate constant from `kra` and `krb[]`. Called at src/Vegetation_Bgc.cpp:385. |
| 2c | `getRm(vegc, raq10, kr)` | src/Vegetation_Bgc.cpp:879 | Maintenance respiration of one compartment. Called at src/Vegetation_Bgc.cpp:386. |
| 3 | `deltanfeed()` | src/Vegetation_Bgc.cpp:491 | With `nfeed` on: potential nitrogen uptake, nitrogen litterfall and resorption, nitrogen requirement, the reduction of `gpp[]`/`npp[]`, and the split of nitrogen among compartments and the labile pool. With `nfeed` off: copies `ingpp` to `gpp` and `innpp` to `npp` (src/Vegetation_Bgc.cpp:735-738). |
| 3a | `getNuptake(foliage, raq10, kn1, nmax)` | src/Vegetation_Bgc.cpp:1024 | Potential nitrogen uptake of a vascular PFT, and the per-layer extraction fractions `fracnuptake[]`. Called at src/Vegetation_Bgc.cpp:498. |
| 4 | `deltastate()` | src/Vegetation_Bgc.cpp:743 | Turns the fluxes into rates of change of the pools (`del_vegs`). |
| 5 | `afterIntegration()` | src/Vegetation_Bgc.cpp:765 | Sums compartments into PFT totals (`call`, `strnall`, `nall`, `gppall`, `nppall` and the others), separates vascular litterfall from moss and lichen death, and distributes the actual nitrogen uptake over soil layers (`nextract[]`). |

### Every December (per PFT)

| Routine | Line | What it does |
|---|---|---|
| `adapt_c2n_ratio_with_co2(yreet, yrpet, initco2, currentco2)` | src/Vegetation_Bgc.cpp:982 | Recomputes `bgcpar.c2neven[]`, the C:N ratio of new production, from `c2nb[]`, `c2na`, the yearly ratio of actual to potential evapotranspiration and the CO2 concentration. Called at src/Cohort.cpp:725. |

### Accessors and inactive code

| Item | Line | Note |
|---|---|---|
| `get_nfeed()`, `set_nfeed(string)`, `set_nfeed(bool)` | src/Vegetation_Bgc.cpp:1106-1116 | Read and write the class's own private `nfeed` (include/Vegetation_Bgc.h:66). |
| `updateCNeven()` | declared include/Vegetation_Bgc.h:85 | Declared in the header, but the definition is commented out as "an unused duplicate" (src/Vegetation_Bgc.cpp:1002-1021). |
| `fltrfall` | include/Vegetation_Bgc.h:74 | Seasonal litterfall fraction. It is assigned only inside a commented-out block (src/Vegetation_Bgc.cpp:252-283) and is not used in any active line. |
| `adapt()` | include/Vegetation_Bgc.h:50 | Commented-out declaration. |

## Routines of `src/Vegetation.cpp` in call order

| Order | Routine | Line | What it does |
|---|---|---|---|
| set-up | `Vegetation(int cmtnum, const ModelData* mdp)` | src/Vegetation.cpp:36 | Reads `cmt_dimvegetation.txt` directly into `vegdimpar`. Called at src/Cohort.cpp:61. |
| set-up | `initializeState()` | src/Vegetation.cpp:124 | Sets cover, the type flags, initial LAI and the root fractions from `CohortLookup`, then calls `updateFpc` and `updateFrootfrac`. |
| set-up | `initializeParameter()` | src/Vegetation.cpp:99 | Copies the dimension parameters from `CohortLookup` for PFTs with `vegcov > 0`. |
| set-up | `set_state_from_restartdata()` | src/Vegetation.cpp:164 | Restores cover, LAI, phenology states and the four ten-year queues from a restart file. |
| monthly 1 | `phenology(currmind)` | src/Vegetation.cpp:319 | Computes `ffoliage` and `fleaf`, and tracks the yearly maxima used next year. Called at src/Cohort.cpp:868. |
| 1a | `getFfoliage(ipft, ifwoody, ifperenial, vegc)` | src/Vegetation.cpp:464 | Foliage index from total vegetation carbon. |
| 1b | `getUnnormleaf(ipft, prveetmx, eet, prvunleaf)` | src/Vegetation.cpp:415 | Unnormalised leaf index from transpiration. |
| 1c | `getFleaf(ipft, unnormleaf, prvunnormleafmx)` | src/Vegetation.cpp:444 | Normalised leaf phenology index. |
| 1d | `getYearlyMaxLAI(ipft)` | src/Vegetation.cpp:496 | Largest of the twelve `static_lai` values times `ffoliage`; used in January to set `maxleafc`. |
| monthly 2 | `updateLai(currmind)` | src/Vegetation.cpp:237 | LAI from the static table or from leaf carbon. Called at src/Cohort.cpp:869. |
| monthly 3 | `updateFpc()` | src/Vegetation.cpp:256 | Foliage projective cover from LAI. Called at src/Cohort.cpp:872. |
| monthly 4 | `updateVegcov()` | src/Vegetation.cpp:292 | Vegetation cover as the running maximum of foliage cover. Called at src/Cohort.cpp:873. |
| monthly 5 | `updateFrootfrac()` | src/Vegetation.cpp:516 | Normalises the fine-root fractions to sum to one. Called at src/Cohort.cpp:874. |

## Routines of `src/BgcData.cpp` that touch vegetation

| Routine | Line | What it does |
|---|---|---|
| `veg_beginOfYear()` | src/BgcData.cpp:151 | Zeroes the yearly vegetation pools, diagnostics and fluxes. Called in January at src/Cohort.cpp:705. |
| `veg_endOfMonth(currmind)` | src/BgcData.cpp:64 | Resets a NaN compartment carbon to zero (src/BgcData.cpp:67-72); in December copies the pools into the yearly structure (src/BgcData.cpp:74-88); every month adds the monthly fluxes to the yearly sums (src/BgcData.cpp:114-147). |
| `veg_beginOfMonth()`, `veg_endOfYear()` | src/BgcData.cpp:60, 202 | Empty bodies. |
| `land_endOfMonth()` | src/BgcData.cpp:51 | Net ecosystem production: `nep = nppall - rhsom - rhwdeb` (src/BgcData.cpp:52). |

## Data structures used by this topic

| Structure | Defined at | Holds | Instances in `Vegetation_Bgc` and `BgcData` |
|---|---|---|---|
| `vegpar_cal` | include/parameters.h:10-30 | `cmax`, `nmax`, `cfall[]`, `nfall[]`, `kra`, `krb[]`, `frg` | `calpar` (include/Vegetation_Bgc.h:27) |
| `vegpar_bgc` | include/parameters.h:95-138 | `cpart[]`, the C:N parameters, `labncon`, `raq10a0..3`, `kc`, `ki`, the temperature limits, `knuptake` | `bgcpar` (include/Vegetation_Bgc.h:28) |
| `vegpar_dim` | include/parameters.h:33-71 | `sla`, `klai`, the leaf phenology and foliage parameters | `vegdimpar` (include/Vegetation.h:26) |
| `vegstate_bgc` | include/states.h:67-94 | carbon and nitrogen pools | `m_vegs`, `y_vegs` (include/BgcData.h:30, 46); `tmp_vegs`, `del_vegs` (include/Vegetation_Bgc.h:30, 37) |
| `vegdiag_bgc` | include/diagnostics.h:69-85 | `raq10`, `ftemp`, `gv`, `kr[]`, and the unused `fna`, `fca` | `m_vegd`, `y_vegd` (include/BgcData.h:32, 48) |
| `vegdiag_dim` | include/diagnostics.h:21-53 | `fleaf`, `ffoliage`, `foliagemx`, `maxleafc`, `topt`, `eetmx`, `unnormleaf`, `unnormleafmx`, `growingttime` | `cd->m_vegd` |
| `atm2veg_bgc` | include/fluxes.h:60-82 | `ingpp`, `gpp`, `innpp`, `npp` and their totals | `m_a2v`, `y_a2v`; `del_a2v` |
| `veg2atm_bgc` | include/fluxes.h:101-116 | `rm`, `rg` and their totals | `m_v2a`, `y_v2a`; `del_v2a` |
| `veg2soi_bgc` | include/fluxes.h:133-161 | litterfall, moss death, dead-to-debris | `m_v2soi`, `y_v2soi`; `del_v2soi` |
| `soi2veg_bgc` | include/fluxes.h:163-182 | `innuptake`, `lnuptake`, `snuptake[]`, `nextract[]` | `m_soi2v`, `y_soi2v`; `del_soi2v` |
| `veg2veg_bgc` | include/fluxes.h:184-199 | `nmobil[]`, `nresorb[]` and their totals | `m_v2v`, `y_v2v`; `del_v2v` |

## Short glossary of code names

| Code name | Meaning | Page |
|---|---|---|
| `ingpp`, `innpp` | GPP and NPP before nitrogen limitation | gpp_npp_and_respiration.md |
| `gpp`, `npp` | GPP and NPP after nitrogen limitation | gpp_npp_and_respiration.md |
| `rm`, `rg` | maintenance and growth respiration | gpp_npp_and_respiration.md |
| `gv`, `ftemp`, `raq10` | water scalar, GPP temperature scalar, respiration temperature factor | gpp_npp_and_respiration.md |
| `innuptake` | potential nitrogen uptake | nitrogen_uptake_and_limitation.md |
| `snuptake`, `lnuptake` | actual uptake into structural and into labile nitrogen | nitrogen_uptake_and_limitation.md |
| `nmobil`, `nresorb` | labile to structural transfer; structural to labile transfer at litterfall | nitrogen_uptake_and_limitation.md |
| `c2neven` | C:N ratio of new production | nitrogen_uptake_and_limitation.md |
| `strn`, `labn`, `nall` | structural, labile and total vegetation nitrogen | allocation_litterfall_and_pools.md |
| `ltrfalc`, `ltrfaln` | carbon and nitrogen litterfall | allocation_litterfall_and_pools.md |
| `dleafc`, `maxleafc` | leaf carbon demand of the month; yearly ceiling of leaf carbon | allocation_litterfall_and_pools.md |
| `deadc`, `deadc0`, `d2wdebrisc` | standing dead carbon, its value at the fire, its flux to woody debris | allocation_litterfall_and_pools.md |
| `ffoliage`, `fleaf` | foliage index from vegetation carbon; leaf phenology index from transpiration | phenology_and_structure.md |
| `fpc`, `vegcov` | foliage projective cover; its running maximum | phenology_and_structure.md |
| `rtdpthawpct` | fraction of the month with a thawed root zone | phenology_and_structure.md |

## Things a reader should know before the other pages

- **Two sets of flux names.** `ingpp`, `innpp` and `innuptake` are the values before nitrogen limitation; `gpp`, `npp`, `snuptake` and `lnuptake` are the values after it (include/fluxes.h:60-72, 163-171).
- **The `del_` structures are rates, the `tmp_vegs` structure is a trial state.** The integrator writes a trial state into `veg->tmp_vegs` (src/Integrator.cpp:548-556), calls the three `delta` routines, and reads the rates back from `del_vegs`, `del_a2v`, `del_v2a`, `del_v2soi`, `del_soi2v` and `del_v2v` (src/Integrator.cpp:574-615).
- **The community total is a plain sum over PFTs.** `Cohort::getBd4allveg_monthly` adds each PFT's pools and fluxes with no weighting factor (src/Cohort.cpp:1254-1301), although its comment says "(vegfrac weighted)" (src/Cohort.cpp:1207).
- **Surprises are collected at the end of each page** under a heading "Notes on the source", so that a comment that disagrees with the code, a parameter that is read but not used, or a hard-coded constant is reported next to the equation it concerns.
