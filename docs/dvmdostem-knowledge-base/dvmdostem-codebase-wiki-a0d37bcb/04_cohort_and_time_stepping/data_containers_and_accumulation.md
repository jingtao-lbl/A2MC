**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The data containers `EnvData`, `BgcData` and `CohortData` (and the unused `EnvDataDly`): what they hold at daily, monthly and yearly steps, the naming convention of their members, and the rules by which daily values are accumulated or averaged to monthly ones and monthly values to yearly ones.
**Last verified:** 2026-11-18

# Data containers and accumulation

## Why this page matters for every other topic

Almost every quantity the model computes lives in one of three container classes, and almost every line of the process code and of the output code refers to a member such as `bd[ip].m_a2v.gpp[I_leaf]` or `edall->y_soid.ald`. The names are systematic. Once the convention is known, a name tells the reader the time step of the value, whether it is a state, a diagnostic or a flux, and between which parts of the ecosystem a flux runs. This page states the convention with the declaring lines, and then states how a value at one time step is turned into the value at the next longer one, because that rule (sum, mean, last value, maximum) differs by member and decides how an output must be interpreted.

## The three containers

| Class | Holds | Time steps | Instances in a cohort | Declared at |
|---|---|---|---|---|
| `EnvData` | physical environment: atmosphere, canopy water and radiation, snow, soil temperature and water | daily, monthly, yearly | `ed[NUM_PFT]` per PFT, `edall` for the pixel | `include/EnvData.h:21`, `include/Cohort.h:82`, `include/Cohort.h:84` |
| `BgcData` | carbon and nitrogen pools and fluxes of vegetation and soil | monthly, yearly | `bd[NUM_PFT]` per PFT, `bdall` for the pixel | `include/BgcData.h:20`, `include/Cohort.h:83`, `include/Cohort.h:85` |
| `CohortData` | structure ("dimension") of vegetation, snow and soil; community type; time since disturbance | daily, monthly, yearly | `cd`, one for the pixel | `include/CohortData.h:17`, `include/Cohort.h:92` |

`BgcData` has no daily members; its header describes it as containing "the bgc at monthly and annually time steps" (`include/BgcData.h:1-2`). This matches the time stepping: the environment is computed daily and the biogeochemistry monthly (see [time_step_order.md](time_step_order.md)).

Each `EnvData` and `BgcData` object carries a pointer `cd` to the cohort's `CohortData` (`include/EnvData.h:133`, `include/BgcData.h:27`), set by `Cohort::setProcessData` (`src/Cohort.cpp:219-225`). The accumulation routines use it to know how many snow and soil layers exist and what type each layer is (`src/EnvData.cpp:420`, `src/EnvData.cpp:462`, `src/BgcData.cpp:355`).

### Per-PFT and pixel instances

In a per-PFT `ed[ip]` only the canopy members are computed for that PFT. Its atmosphere members are a daily copy of those of `edall` (`src/Cohort.cpp:1044-1052`), and its snow and soil members are a daily copy of those of `edall` (`src/Cohort.cpp:1055-1071`). In a per-PFT `bd[ip]` only the vegetation members are computed for that PFT, and its soil members are a monthly copy of those of `bdall` (`src/Cohort.cpp:1183-1205`). In `edall` and `bdall` the vegetation members are sums over the active PFTs (`src/Cohort.cpp:1095-1153`, `src/Cohort.cpp:1208-1343`). The routines are described on [cohort_structure_and_initialization.md](cohort_structure_and_initialization.md).

So `bd[3].m_sois.rawc[il]` and `bdall->m_sois.rawc[il]` are the same number, while `bd[3].m_vegs.c[I_leaf]` is the leaf carbon of PFT 3 and `bdall->m_vegs.c[I_leaf]` is the leaf carbon of all PFTs added together.

## The naming convention

A member of `EnvData` or `BgcData` is named `<time step>_<group>`, and its type is a struct named `<group long name>_<domain>`.

### Part 1: the time-step prefix

| Prefix | Meaning | Defining comment |
|---|---|---|
| `d_` | daily | "for daily - 'd' is daily" (`include/EnvData.h:28`) |
| `m_` | monthly | "at monthly-interval - 'm' is for monthly" (`include/CohortData.h:50`); `// monthly` (`include/EnvData.h:49`) |
| `y_` | yearly | "at yearly-interval - 'y' is for yearly" (`include/CohortData.h:51`); `// annually` (`include/EnvData.h:70`) |

The same struct type is used at all three time steps. `d_soid`, `m_soid` and `y_soid` are three objects of type `soidiag_env` (`include/EnvData.h:37`, `include/EnvData.h:58`, `include/EnvData.h:79`), so every member that exists daily also exists monthly and yearly, whether or not the accumulation routines give the longer-step copy a meaningful value.

### Part 2: states and diagnostics

A group name ending in `s` is a state and a group name ending in `d` is a diagnostic. The defining comments are "last 's' - state variable" (`include/EnvData.h:29`) and "last 'd' - diagnostic variable" (`include/EnvData.h:34`). The stem names the part of the ecosystem.

| Stem | Part | State group | Diagnostic group |
|---|---|---|---|
| `atm` | atmosphere | `atms` | `atmd` |
| `veg` | vegetation | `vegs` | `vegd` |
| `snw` | snow | `snws` | `snwd` |
| `soi` | soil | `sois` | `soid` |

A state is a quantity the model carries from one step to the next (a pool, a temperature, a water content). A diagnostic is derived from states within a step (a sum over layers, a mean over a soil horizon, a limiting factor).

### Part 3: flux groups

A group name of the form `X2Y` is a flux from X to Y. The defining comments are "'l' - land, '2' - 'to', 'a' - atm" (`include/EnvData.h:39`), "'v' - veg" (`include/EnvData.h:41`), "'g' - ground" (`include/EnvData.h:43`), "'soi' - soil" (`include/EnvData.h:44`) and "'snw' - snow" (`include/EnvData.h:46`).

| Token | Meaning |
|---|---|
| `a` | atmosphere |
| `l` | land: vegetation and ground together; the struct comment says "land includes both veg and ground" (`include/fluxes.h:26`) |
| `v` | vegetation |
| `g` | ground |
| `soi` | soil |
| `snw` | snow |

Atmosphere, land, vegetation and ground are abbreviated to one letter and soil and snow to three. `v2soi` is therefore vegetation to soil and `soi2a` is soil to atmosphere.

### Part 4: the struct type and its domain suffix

The type of a group is the group's long name plus a suffix naming the domain.

| Suffix | Domain | Used in | Example |
|---|---|---|---|
| `_env` | physical environment | `EnvData` | `soistate_env` (`include/states.h:207`) |
| `_bgc` | carbon and nitrogen | `BgcData` | `soistate_bgc` (`include/states.h:248`) |
| `_dim` | structure (dimension) | `CohortData` | `soistate_dim` (`include/states.h:157`) |
| `_fir` | fire | `FirData` | `soi2atm_fir` (`include/fluxes.h:301`) |

The same group name exists in more than one domain with different content. `m_sois` in an `EnvData` is a `soistate_env` holding temperature, liquid water and ice per layer (`include/states.h:207-224`); `m_sois` in a `BgcData` is a `soistate_bgc` holding the carbon and nitrogen pools per layer (`include/states.h:248-260`). The object the member belongs to (`ed`/`edall` or `bd`/`bdall`) tells which one is meant.

### Reading a full name

| Expression | Decoded | Declared at |
|---|---|---|
| `bd[ip].m_vegs.c[I_leaf]` | PFT `ip`, monthly, vegetation state, carbon of the leaf compartment | `include/BgcData.h:30`, `include/states.h:69` |
| `bd[ip].m_a2v.gpp[I_stem]` | PFT `ip`, monthly, atmosphere-to-vegetation flux, gross primary production allocated to the stem compartment | `include/BgcData.h:35`, `include/fluxes.h:66` |
| `bdall->y_a2v.nppall` | pixel, yearly, atmosphere-to-vegetation flux, net primary production summed over compartments | `include/BgcData.h:51`, `include/fluxes.h:71` |
| `bdall->m_v2soi.ltrfalc[I_root]` | pixel, monthly, vegetation-to-soil flux, litterfall carbon from roots | `include/BgcData.h:37`, `include/fluxes.h:141` |
| `bdall->m_soi2a.rhsom` | pixel, monthly, soil-to-atmosphere flux, heterotrophic respiration of soil organic matter | `include/BgcData.h:41`, `include/fluxes.h:247` |
| `bdall->y_soid.shlwc` | pixel, yearly, soil diagnostic, carbon summed over the shallow organic layers | `include/BgcData.h:47`, `include/diagnostics.h:219` |
| `edall->d_sois.ts[il]` | pixel, daily, soil state, temperature of layer `il` | `include/EnvData.h:32`, `include/states.h:214` |
| `ed[ip].d_v2a.tran` | PFT `ip`, daily, vegetation-to-atmosphere flux, transpiration | `include/EnvData.h:42`, `include/fluxes.h:86` |
| `edall->m_soi2l.qdrain` | pixel, monthly, soil-to-land flux, drainage | `include/EnvData.h:65`, `include/fluxes.h:204` |
| `edall->y_snws.snowstart` | pixel, yearly, snow state, day of year on which the snow cover started | `include/EnvData.h:73`, `include/states.h:141` |
| `cd.m_soil.dz[il]` | monthly soil dimension, thickness of layer `il` | `include/CohortData.h:62`, `include/states.h:176` |

Three conventions inside the structs complete the picture.

- **The suffix `all` is the sum over the three compartments.** `gppall` beside `gpp[NUM_PFT_PART]`, `call` beside `c[NUM_PFT_PART]` (`include/fluxes.h:65-66`, `include/states.h:68-69`). The sums are computed after the vegetation integration (`src/Vegetation_Bgc.cpp:767-803`).
- **The prefix `in` on a carbon flux means not limited by nitrogen.** `ingpp` is commented "gpp not limited by nitrogen availability" (`include/fluxes.h:62`); `ingpp`/`innpp` stand beside the actual `gpp`/`npp` (`include/fluxes.h:62-72`).
- **The suffix `sum` on a soil member is the sum over layers.** `rhrawcsum` beside `rhrawc[MAX_SOI_LAY]` (`include/fluxes.h:237-245`), `rawcsum` in the diagnostics beside `rawc[]` in the states (`include/diagnostics.h:225`).

### Two traps in the names

**`m_ppfd` and `m_vpd` are member names, not monthly values.** The canopy diagnostic struct `vegdiag_env` has members literally named `m_ppfd` and `m_vpd` (`include/diagnostics.h:61-62`). The daily value is therefore written `d_vegd.m_ppfd` (`src/Cohort.cpp:1101`) and the monthly value `m_vegd.m_ppfd` (`src/EnvData.cpp:400`). The `m_` inside the struct is not the time-step prefix. The declaration carries no comment explaining the prefix.

**`CohortData` drops the `s` of the state groups.** Its state members are `d_veg`, `m_veg`, `y_veg`, `d_snow`, `m_snow`, `y_snow`, `d_soil`, `m_soil`, `y_soil` (`include/CohortData.h:49-63`), and only the vegetation diagnostic keeps the `d`: `d_vegd`, `m_vegd`, `y_vegd` (`include/CohortData.h:53-55`). So `cd.m_soil` is structure (layer thickness, type, root fractions), `edall->m_sois` is physics, and `bdall->m_sois` is carbon and nitrogen. The comment on `d_vegd` reads "'d' is for monthly" (`include/CohortData.h:53`); the member is the daily one, as its neighbours and its prefix show.

## The groups of `EnvData`

Each group exists as `d_`, `m_` and `y_` (`include/EnvData.h:29-47`, `include/EnvData.h:50-68`, `include/EnvData.h:71-89`).

| Group | Type | Members (units where the declaration gives them) | Declared at |
|---|---|---|---|
| `atms` | `atmstate_env` | `co2` (ppmv), `ta`, `dsr` (day since rain) | `include/states.h:12-19` |
| `vegs` | `vegstate_env` | `snow`, `rwater`: snow and rain water on the canopy (mm H2O) | `include/states.h:61-65` |
| `snws` | `snwstate_env` | per snow layer `tsnw`, `swe`, `snwliq`, `snwice`; `extraswe`, `swesum` (mm H2O, or kg/m2), `tsnwave`, `snowthick`, `days_present`, `days_absent`, `snowstart`, `snowend` | `include/states.h:123-155` |
| `sois` | `soistate_env` | per soil layer `frozen`, `frozenfrac`, `ts`, `liq` and `ice` (kg/m2); `trock` per rock layer; `frontstype`, `frontsz` per front; `watertab` (m), `draindepth` (m) | `include/states.h:207-246` |
| `atmd` | `atmdiag_env` | `vpd`, `vp`, `svp` (Pa) | `include/diagnostics.h:14-19` |
| `vegd` | `vegdiag_env` | `btran`, `rc` (s/m), `cc` (m/s), `m_ppfd`, `m_vpd` | `include/diagnostics.h:55-67` |
| `snwd` | `snwdiag_env` | `snowfreeFst`, `snowfreeLst`, `tcond` per snow layer, `fcmelt` | `include/diagnostics.h:87-100` |
| `soid` | `soidiag_env` | `permafrost`, `unfrzcolumn` (m), `alc` (m), `ald` (m), the root-zone growing-season members `rtdp*`, `nfactor`, per-layer `vwc`, `iwc`, `lwc`, `sws`, `aws`, `minliq`, `tcond`, `hcond`, `r_e_i`, `r_e_ij`, `fbtran`, and the horizon summaries `tsave`, `t*`, `tc*`, `vwc*`, `hk*` for `shlw`, `deep`, `minea`, `mineb`, `minec`, plus `tbotrock`, `frasat`, `liqsum`, `icesum` | `include/diagnostics.h:102-204` |
| `l2a` | `lnd2atm_env` | `eet`, `pet`: actual and potential evapotranspiration | `include/fluxes.h:15-19` |
| `a2l` | `atm2lnd_env` | `prec`, `snfl`, `rnfl` (mm); `nirr`, `par` (W/m2) | `include/fluxes.h:26-38` |
| `a2v` | `atm2veg_env` | `rnfl`, `snfl`, `rinter`, `sinter`; `swdown`, `swinter`, `pardown`, `parabsorb` (W/m2) | `include/fluxes.h:40-58` |
| `v2a` | `veg2atm_env` | `tran`, `evap`, `tran_pet`, `evap_pet`, `sublim` (mm/day); `swrefl` (W/m2) | `include/fluxes.h:84-99` |
| `v2g` | `veg2gnd_env` | `rthfl`, `sthfl` (rain and snow throughfall), `rdrip`, `sdrip`, `swthfl` (W/m2) | `include/fluxes.h:118-131` |
| `soi2l` | `soi2lnd_env` | `qinfl`, `qover`, `qdrain`, `layer_drain` per layer, `magic_puddle` | `include/fluxes.h:201-214` |
| `soi2a` | `soi2atm_env` | `evap`, `evap_pet`, `swrefl` | `include/fluxes.h:227-232` |
| `snw2a` | `snw2atm_env` | `sublim`, `swrefl` | `include/fluxes.h:262-266` |
| `snw2soi` | `snw2soi_env` | `melt` | `include/fluxes.h:268-271` |

Besides the groups, `EnvData` holds three counters without a time-step prefix: `monthsfrozen`, commented "months since bottom soil frozen started - 24 months is the criterion for permafrost", `rtfrozendays` and `rtunfrozendays`, the numbers of consecutive days the top root zone has been frozen and unfrozen (`include/EnvData.h:128-131`).

It also holds a set of arrays named `daily_*` of length 31 that keep one month of daily values for the daily NetCDF output, for example `daily_eet[31]`, `daily_tshlw[31]`, `daily_tlayer[31][MAX_SOI_LAY]` (`include/EnvData.h:93-126`). These are filled at the end of each day at a zero-based day-of-month index: `daily_eet[dayidx]` with the loop index of the day (`src/EnvData.cpp:390-391`, `src/Cohort.cpp:668`), and the soil arrays at `dom = temutil::doy2dom(doy)` (`src/EnvData.cpp:417`, `src/EnvData.cpp:680-715`, `src/TEMUtilityFunctions.cpp:147-153`). `daily_swesum`, `daily_snowthick`, `daily_root_water_uptake` and `daily_percolation` are filled directly in the cohort's day loop (`src/Cohort.cpp:634-635`, `src/Cohort.cpp:641-644`). They are overwritten every month.

## The groups of `BgcData`

Each group exists as `m_` and `y_` (`include/BgcData.h:30-43`, `include/BgcData.h:46-59`).

| Group | Type | Members | Declared at |
|---|---|---|---|
| `vegs` | `vegstate_bgc` | `c[]`, `call`: carbon; `strn[]`, `strnall`: structural nitrogen; `labn`: labile nitrogen; `nall`: total nitrogen; `nreq[]`, `nreqall`; `deadc`, `deadn`: carbon and nitrogen in dead vegetation; `deadc0`, `deadn0`: their initial values after a fire | `include/states.h:67-94` |
| `sois` | `soistate_bgc` | per layer `rawc`, `soma`, `sompr`, `somcr` (raw plant material, active, physically resistant and chemically resistant soil organic carbon), `orgn`, `avln` (organic and available nitrogen); `wdebrisc`, `wdebrisn` (woody debris) | `include/states.h:248-273` |
| `vegd` | `vegdiag_bgc` | `raq10`, `ftemp` (temperature factor for gpp), `gv`, `kr[]` (maintenance respiration), `fna` (effect of nitrogen availability on gpp), `fca` (effect of carbon availability on nitrogen uptake) | `include/diagnostics.h:69-85` |
| `soid` | `soidiag_bgc` | per layer `knmoist`, `rhmoist`, `rhq10`, `ltrfcn`, `tsomc`; horizon sums `shlwc`, `deepc`, `mineac`, `minebc`, `minecc`; column sums `rawcsum`, `somasum`, `somprsum`, `somcrsum`, `orgnsum`, `avlnsum` | `include/diagnostics.h:206-246` |
| `l2a` | `lnd2atm_bgc` | `nep` | `include/fluxes.h:21-24` |
| `a2v` | `atm2veg_bgc` | `ingpp[]`, `ingppall`, `gpp[]`, `gppall`, `innpp[]`, `innppall`, `npp[]`, `nppall` | `include/fluxes.h:60-82` |
| `v2a` | `veg2atm_bgc` | `rm[]`, `rmall` (maintenance respiration), `rg[]`, `rgall` (growth respiration) | `include/fluxes.h:101-116` |
| `v2soi` | `veg2soi_bgc` | `ltrfalc[]`, `ltrfalcall`, `ltrfaln[]`, `ltrfalnall` (litterfall, "excluding moss/lichen mortality"), `mossdeathc`, `mossdeathn`, `d2wdebrisc`, `d2wdebrisn` (dead standing to ground debris), `rtlfalfrac[]` (vertical distribution of root mortality) | `include/fluxes.h:133-161` |
| `soi2v` | `soi2veg_bgc` | `innuptake`, `lnuptake`, `snuptake[]`, `snuptakeall`, `nextract[]` (root nitrogen extraction from each soil layer) | `include/fluxes.h:163-182` |
| `v2v` | `veg2veg_bgc` | `nmobil[]`, `nmobilall` (labile pool to tissue), `nresorb[]`, `nresorball` (resorption into the labile pool at litterfall) | `include/fluxes.h:184-199` |
| `soi2l` | `soi2lnd_bgc` | `doclost`, `avlnlost` (N leaching), `orgnlost` (N loss with DOC) | `include/fluxes.h:216-224` |
| `soi2a` | `soi2atm_bgc` | `rhwdeb` (respiration from wood debris); per layer `rhrawc`, `rhsoma`, `rhsompr`, `rhsomcr`; their layer sums; `rhsom` | `include/fluxes.h:234-260` |
| `a2soi` | `atm2soi_bgc` | `orgcinput`, `orgninput`, `avlninput` | `include/fluxes.h:273-278` |
| `soi2soi` | `soi2soi_bgc` | per layer `netnmin`, `nimmob` (net mineralization, immobilization) and their sums | `include/fluxes.h:280-294` |

The declarations of the carbon and nitrogen flux structs carry no unit comments. The two soil nitrogen pools are commented "kg/m2" (`include/states.h:259-260`); the units of the remaining pools and fluxes are not stated at their declarations and are not asserted here.

`v2v` is the one group whose two ends are the same: it holds transfers inside the plant between the labile nitrogen pool and the tissues.

`BgcData` also holds `prvltrfcnque[MAX_SOI_LAY]`, one queue per soil layer of recent values of `m_soid.ltrfcn`, the carbon-to-nitrogen ratio of litter input (`include/BgcData.h:61`, `include/diagnostics.h:213-214`).

## The members of `CohortData`

| Member | Type | Content | Declared at |
|---|---|---|---|
| `cmttype` | `int` | community type | `include/CohortData.h:31` |
| `yrsdist`, `mthsdist` | `int` | years and months since the last disturbance | `include/CohortData.h:32-33` |
| `drainage_type`, `cell_slope`, `cell_aspect`, `cell_elevation` | | site properties read at construction | `include/CohortData.h:35-38` |
| `hasnonvascular` | `bool` | whether the community has a non-vascular PFT | `include/CohortData.h:40` |
| `fri` | `int` | fire return interval, kept here because `Soil_Bgc` needs it (`include/Cohort.h:50-54`) | `include/CohortData.h:46` |
| `d_veg`, `m_veg`, `y_veg` | `vegstate_dim` | per PFT: `vegage`, the type flags, `vegcov`, `lai`, `fpc`, and `frootfrac[MAX_ROT_LAY][NUM_PFT]` | `include/CohortData.h:49-51`, `include/states.h:21-59` |
| `d_vegd`, `m_vegd`, `y_vegd` | `vegdiag_dim` | `fpcsum` and the per-PFT phenology variables `growingttime`, `maxleafc`, `fleaf`, `unnormleaf`, `eetmx`, `unnormleafmx`, `topt`, `ffoliage`, `foliagemx` | `include/CohortData.h:53-55`, `include/diagnostics.h:21-53` |
| `d_snow`, `m_snow`, `y_snow` | `snwstate_dim` | `numsnwl`, `olds`, `thick` (m), `dense` (kg/m3), `extramass` (kg/m2), and per layer `dz` (m), `age` (years), `rho` (kg/m3), `por` | `include/CohortData.h:57-59`, `include/states.h:96-120` |
| `d_soil`, `m_soil`, `y_soil` | `soistate_dim` | `numsl`, the layer counts and thicknesses per horizon, and per layer `z`, `dz`, `por`, `age`, `type`, `frootfrac[MAX_SOI_LAY][NUM_PFT]` | `include/CohortData.h:61-63`, `include/states.h:157-205` |
| `prveetmxque`, `prvunnormleafmxque`, `prvgrowingttimeque`, `toptque` | `deque<double>[NUM_PFT]` | the last ten yearly values of four phenology variables | `include/CohortData.h:67-73` |

## "Uninitialized" is zero

Every struct constructor sets its members to `UIN_D` or `UIN_I`, and both are zero: `const int UIN_I = 0;` and `const double UIN_D = 0.0;` (`include/errorcode.h:39-41`). The comment above them records that flag values such as -999999.0 were tried and resulted "in many broken model dynamics", and that "setting all value to zero seems to fix the dynamics issues" (`include/errorcode.h:34-38`). A member that no routine ever writes therefore reads as 0, not as a recognizable missing value. The value used where the code does want to mark a missing number is `MISSING_D = -9999.` or `MISSING_I = -9999` (`include/errorcode.h:22-24`), assigned explicitly in some reset routines (for example `y_soid.ald = MISSING_D`, `src/EnvData.cpp:199`).

There are exceptions inside the constructors. `evap_pet` of `veg2atm_env` and of `soi2atm_env` is initialized to a signaling NaN (`include/fluxes.h:96`, `include/fluxes.h:231`); the daily soil one is zeroed at the start of each day (`src/EnvData.cpp:352`). The constructor of `vegstate_bgc` does not initialize `nreqall` and `nreq[]` (`include/states.h:76-77`, `include/states.h:85-93`), and that of `snwdiag_env` does not initialize `tcond[]` to anything but `UIN_D` while `soidiag_env` does not list `r_e_i`, `r_e_ij`, `rtdpGSoutput` or `rtdpGEoutput` (`include/diagnostics.h:179-203`).

## Accumulation: the general scheme

Every container has routines named `<part>_beginOf<Period>` and `<part>_endOf<Period>`. A `beginOf` routine resets the accumulators of the period to zero; an `endOf` routine of the shorter period adds its value into the accumulator of the longer period.

| Container | Reset monthly accumulators | Daily into monthly | Reset yearly accumulators | Monthly into yearly |
|---|---|---|---|---|
| `EnvData` | `atm_`, `veg_`, `grnd_beginOfMonth` (`src/EnvData.cpp:225-347`) | `atm_`, `veg_`, `grnd_endOfDay` (`src/EnvData.cpp:362-717`) | `atm_`, `veg_`, `grnd_beginOfYear` (`src/EnvData.cpp:78-222`) | `atm_`, `veg_`, `grnd_endOfMonth` (`src/EnvData.cpp:719-856`) |
| `BgcData` | none called (see below) | not applicable | `veg_`, `soil_`, `land_beginOfYear` (`src/BgcData.cpp:151-200`, `src/BgcData.cpp:228-279`, `src/BgcData.cpp:56-58`) | `veg_`, `soil_`, `land_endOfMonth` (`src/BgcData.cpp:64-148`, `src/BgcData.cpp:281-334`, `src/BgcData.cpp:51-54`) |
| `CohortData` | `beginOfMonth` (`src/CohortData.cpp:139-151`) | `endOfDay` (`src/CohortData.cpp:163-170`) | `beginOfYear` (`src/CohortData.cpp:81-136`) | `endOfMonth` (`src/CohortData.cpp:174-213`) |

Where each is called in the time step is on [time_step_order.md](time_step_order.md).

The rule applied to a member is one of four, and the comment at the head of the daily routines states the first two: "accumulate fluxes, average state and diagnostics" (`src/EnvData.cpp:360-361`).

| Rule | Form in the code | Meaning of the longer-step value |
|---|---|---|
| sum | `m_x += d_x;` or `y_x += m_x;` | total over the period |
| mean | `m_x += d_x/dinm;` or `y_x += m_x/12.;` | average over the period |
| last value | `m_x = d_x;` or `y_x = m_x;` | value at the end of the period |
| maximum | `if (m_x < d_x) m_x = d_x;` | largest value in the period |

**The yearly mean is the unweighted mean of twelve monthly means.** For example `y_atms.ta += m_atms.ta/12.;` (`src/EnvData.cpp:720`). Months are not weighted by their number of days, so a yearly mean differs slightly from the mean of the 365 daily values.

## Accumulation in `EnvData`

`dinm` is the number of days in the month, passed from the cohort (`src/Cohort.cpp:668-670`).

### Daily to monthly

| Members | Rule | Lines |
|---|---|---|
| `atms.ta`, `atms.co2`, `atmd.vp`, `atmd.svp`, `atmd.vpd` | mean | `src/EnvData.cpp:364-369` |
| `atms.dsr` | last value | `src/EnvData.cpp:366` |
| `a2l.nirr`, `a2l.par` | mean; "radiation unit is fluxes" | `src/EnvData.cpp:371-372` |
| `a2l.prec`, `a2l.rnfl`, `a2l.snfl` | sum; "precipation unit is amount" | `src/EnvData.cpp:373-375` |
| `a2v.pardown`, `a2v.parabsorb`, `a2v.swdown`, `a2v.swinter` | mean | `src/EnvData.cpp:377-380` |
| `a2v.rnfl`, `a2v.rinter`, `a2v.snfl`, `a2v.sinter` | sum | `src/EnvData.cpp:381-384` |
| `l2a.eet`, `l2a.pet` | sum | `src/EnvData.cpp:386-387` |
| `vegs.rwater`, `vegs.snow`, `vegd.rc`, `vegd.cc`, `vegd.btran`, `vegd.m_ppfd`, `vegd.m_vpd` | mean | `src/EnvData.cpp:395-401` |
| `v2a.swrefl`, `v2g.swthfl` | mean | `src/EnvData.cpp:402`, `src/EnvData.cpp:408` |
| `v2a.evap`, `v2a.tran`, `v2a.evap_pet`, `v2a.tran_pet`, `v2a.sublim`, `v2g.rdrip`, `v2g.sdrip`, `v2g.rthfl`, `v2g.sthfl` | sum | `src/EnvData.cpp:403-412` |
| `snws.swe[i]`, `snwliq[i]`, `snwice[i]`, `tsnw[i]`, `swesum`, `tsnwave` | mean, added only on days when snow layers exist and only for the layers existing that day | `src/EnvData.cpp:420-430` |
| `snw2a.swrefl` | mean | `src/EnvData.cpp:458` |
| `snw2a.sublim`, `snw2soi.melt` | sum | `src/EnvData.cpp:459-460` |
| `sois.frozen[il]`, `frozenfrac[il]`, `ts[il]`, `liq[il]`, `ice[il]`, `watertab`, `draindepth` | mean | `src/EnvData.cpp:464-473` |
| `soid.vwc[il]`, `lwc[il]`, `iwc[il]`, `sws[il]`, `aws[il]`, `fbtran[il]`, `tcond[il]`, `hcond[il]` | mean | `src/EnvData.cpp:541-549` |
| `soid.liqsum`, `soid.icesum` | mean of the daily column totals | `src/EnvData.cpp:550-551` |
| `soid.tsave` | mean over days of the unweighted mean over layers | `src/EnvData.cpp:552` |
| the horizon summaries `soid.vwc*`, `t*`, `tc*`, `hk*`; `soid.frasat`, `tbotrock`, `unfrzcolumn` | mean | `src/EnvData.cpp:555-577` |
| `soid.rtdpts`, `soid.rtdpthawpct` | mean | `src/EnvData.cpp:614`, `src/EnvData.cpp:669` |
| `soid.rtdpgdd` | running value: the monthly and yearly members are set to the daily one | `src/EnvData.cpp:666-667` |
| `soid.ald`, `soid.alc` | maximum of the daily values when the month is flagged permafrost; otherwise `ald` is the total soil thickness and `alc` is 0 | `src/EnvData.cpp:597-611` |
| `soi2a.swrefl` | mean | `src/EnvData.cpp:672` |
| `soi2a.evap`, `soi2a.evap_pet`, `soi2l.qover`, `soi2l.qdrain`, `soi2l.qinfl` | sum | `src/EnvData.cpp:673-677` |

Because a `frozen` flag of a day is 1, 0 or -1, its monthly mean lies between -1 and 1; the comment says so (`src/EnvData.cpp:465`, `include/states.h:209-211`).

The horizon summaries are first computed for the day, inside `grnd_endOfDay`, as thickness-weighted means over the layers of each horizon. For the shallow organic horizon, for example, `d_soid.tshlw += d_sois.ts[il]*cd->d_soil.dz[il]/cd->d_soil.shlwthick` over the layers of type 1 (`src/EnvData.cpp:497-501`); the deep organic horizon uses type 2 and `deepthick` (`src/EnvData.cpp:502-506`), and the three mineral zones use type 3 with the mineral layer counter compared against `MINEZONE` (`src/EnvData.cpp:507-538`). With $T_l$ the temperature and $\Delta z_l$ the thickness of layer $l$ and $H$ the set of layers of a horizon:

$$T_H = \sum_{l \in H} T_l \, \frac{\Delta z_l}{\sum_{k \in H} \Delta z_k}$$

where the denominator is the horizon thickness stored in `cd->d_soil`.

### State machines kept by `grnd_endOfDay`

Three pieces of logic in the daily ground routine are not accumulations.

**Permafrost.** If the daily flag `d_soid.permafrost` is 0, `m_soid.permafrost` is set to 0 and `monthsfrozen` to 0. Otherwise `monthsfrozen` grows by `1./dinm` per day, and `m_soid.permafrost` becomes 1 once `monthsfrozen >= 24.` (`src/EnvData.cpp:580-593`). The comment notes that the daily flag "is ONLY for indicating if the soil frozen, not really a permafrost" (`src/EnvData.cpp:580-581`).

**Growing season of the root zone.** `rtunfrozendays` and `rtfrozendays` count consecutive days with `d_soid.rtdpthawpct` above zero or not (`src/EnvData.cpp:616-622`). After 5 consecutive unfrozen days the growing season starts: the day of year is written to the daily, monthly and yearly `rtdpgrowstart` and to `rtdpGSoutput` (`src/EnvData.cpp:624-640`). After 5 consecutive frozen days it ends, with `rtdpgrowend` and `rtdpGEoutput` (`src/EnvData.cpp:641-657`). Between start and end the degree-day sum `d_soid.rtdpgdd` accumulates the root-zone temperature (`src/EnvData.cpp:662-664`).

**Snow season.** `y_snws.days_present` and `y_snws.days_absent` count consecutive days with and without a snow layer (`src/EnvData.cpp:422-437`). When snow has been present 7 days and the day of year is above 182, `snowstart` is set to `doy - 6` at all three time steps; when it has been absent 7 days and the day of year is below 182, `snowend` is set likewise (`src/EnvData.cpp:446-456`).

### Monthly to yearly

`atm_endOfMonth`, `veg_endOfMonth` and `grnd_endOfMonth` (`src/EnvData.cpp:719-856`) apply to each member the same rule as the daily-to-monthly step, with `/12.` in place of `/dinm`: means for states, diagnostics and radiation (for example `src/EnvData.cpp:720-728`, `src/EnvData.cpp:748-755`, `src/EnvData.cpp:784-828`), sums for water fluxes (`src/EnvData.cpp:729-731`, `src/EnvData.cpp:737-743`, `src/EnvData.cpp:756-765`, `src/EnvData.cpp:851-855`). The exceptions:

| Members | Rule | Lines |
|---|---|---|
| `y_atms.dsr` | set to the daily value `d_atms.dsr` | `src/EnvData.cpp:722` |
| `y_snws.swesum`, `y_snws.tsnwave` | mean; per-layer snow values are not accumulated to yearly, "it's not practical to calculate the yearly-averaged layered snow variables" | `src/EnvData.cpp:770-772` |
| `y_soid.permafrost` | last value of the monthly flag | `src/EnvData.cpp:830` |
| `y_soid.ald`, `y_soid.alc` | maximum of the monthly values when `y_soid.permafrost == 1`; otherwise the total soil thickness and 0 | `src/EnvData.cpp:833-844` |
| `y_soid.liqsum`, `y_soid.icesum`, `y_soid.tsave` | mean, recomputed from the monthly per-layer states | `src/EnvData.cpp:792-795` |

### An observation: `m_soid.tbotrock` is never reset

`grnd_endOfDay` adds `d_soid.tbotrock/dinm` to `m_soid.tbotrock` every day (`src/EnvData.cpp:556`). `grnd_beginOfMonth`, which zeroes the other monthly soil diagnostics, has no line for `tbotrock` (`src/EnvData.cpp:272-347`); a `git grep` for `tbotrock` over `src` and `include` finds assignments to the monthly or yearly member only at `src/EnvData.cpp:210` (yearly reset), `src/EnvData.cpp:556` and `src/EnvData.cpp:807`. As written, the monthly value keeps growing from month to month instead of being a monthly mean, and the yearly value built from it (`src/EnvData.cpp:807`) inherits that.

## Accumulation in `BgcData`

### No monthly reset

`BgcData::veg_beginOfMonth` has an empty body (`src/BgcData.cpp:60-62`), and `BgcData::soil_beginOfMonth` has a body that zeroes the monthly soil pools and respiration fluxes (`src/BgcData.cpp:205-226`), but a `git grep` for either name over `src` and `include` finds only their declarations and definitions: neither is called. The monthly members are not reset; they are overwritten each month. The integrator writes the pools and the monthly fluxes at the end of its integration (`src/Integrator.cpp:438-507`), and the sums are recomputed from zero after it (`src/Vegetation_Bgc.cpp:767-795`, `src/BgcData.cpp:289-294`, `src/BgcData.cpp:338-348`).

### Vegetation: `veg_endOfMonth`

`BgcData::veg_endOfMonth(currmind)` (`src/BgcData.cpp:64-148`) is called for every active `bd[ip]` and for `bdall` (`src/Cohort.cpp:722`, `src/Cohort.cpp:733`).

| Members | Rule | Lines |
|---|---|---|
| `m_vegs.c[ic]` | guard: a NaN is logged at fatal level and replaced by 0 | `src/BgcData.cpp:67-72` |
| pools `y_vegs.c[]`, `strn[]`, `labn`, `strnall`, `call`, `nall`, `deadc`, `deadn`, `deadc0`, `deadn0` | December value: assigned only when `currmind==11` | `src/BgcData.cpp:74-88` |
| diagnostics `y_vegd.fca`, `fna`, `ftemp`, `kr[]`, `gv`, `raq10` | mean (`/12`) | `src/BgcData.cpp:102-111` |
| fluxes per compartment `y_a2v.ingpp[]`, `innpp[]`, `gpp[]`, `npp[]`, `y_v2a.rg[]`, `rm[]`, `y_v2v.nmobil[]`, `nresorb[]`, `y_v2soi.ltrfalc[]`, `ltrfaln[]`, `y_soi2v.snuptake[]` | sum | `src/BgcData.cpp:114-126` |
| flux totals `y_a2v.*all`, `y_v2a.*all`, `y_v2soi.ltrfalcall`, `ltrfalnall`, `mossdeathc`, `mossdeathn`, `y_v2v.*all`, `y_soi2v.nextract[]`, `innuptake`, `lnuptake`, `snuptakeall` | sum | `src/BgcData.cpp:128-147` |

The rule for pools is explained in a comment inside the routine: "annual values of the pools are meaningful only at the end of the year (december month)" and "annual change in VEGC should equal annual NPP minus annual litterfall and ANNUAL FIRE vegetation EMISSIONS" (`src/BgcData.cpp:91-96`). The comment on the assignment itself says "average yearly status variables" (`src/BgcData.cpp:75`); the code assigns the December value and does not average. `veg_beginOfYear` sets the yearly pools to 0 in January (`src/BgcData.cpp:152-174`), so from January to November `y_vegs` holds zeros, not the previous year's value. `deadc0` and `deadn0` are not in the reset list.

`y_v2soi.d2wdebrisc` and `d2wdebrisn` are neither reset nor accumulated by these routines.

### Soil: `soil_endOfMonth` and `soil_updatePools`

`BgcData::soil_endOfMonth(currmind)` (`src/BgcData.cpp:281-334`) is called on `bdall` only (`src/Cohort.cpp:747`). It first calls `soil_updatePools` (below), then:

1. Sums the per-layer monthly fluxes over all `MAX_SOI_LAY` slots into `m_soi2a.rhrawcsum`, `rhsomasum`, `rhsomprsum`, `rhsomcrsum`, `m_soi2soi.netnminsum` and `nimmobsum` (`src/BgcData.cpp:289-303`).
2. Computes the total heterotrophic respiration of soil organic matter (`src/BgcData.cpp:305-308`):

$$\mathit{rhsom} = \mathit{rhrawcsum} + \mathit{rhsomasum} + \mathit{rhsomprsum} + \mathit{rhsomcrsum}$$

   Respiration of woody debris, `rhwdeb`, is not part of `rhsom`.
3. Adds the monthly values to the yearly ones (sum): `y_soi2a.rhwdeb`, the four layer sums, `rhsom`, the per-layer respiration and nitrogen transformation fluxes, `y_soi2soi.netnminsum` and `nimmobsum`, and the open nitrogen cycle terms `y_a2soi.orgninput`, `y_soi2l.orgnlost`, `y_a2soi.avlninput`, `y_soi2l.avlnlost` (`src/BgcData.cpp:311-333`).

`BgcData::soil_updatePools(currmind)` (`src/BgcData.cpp:336-435`) recomputes the monthly pool diagnostics from the monthly pools:

1. For every layer slot, `m_soid.tsomc[il] = rawc + soma + sompr + somcr` (`src/BgcData.cpp:352-353`).
2. The horizon sums by layer type: type 1 into `shlwc`, type 2 into `deepc`, and type 3 into `mineac`, `minebc` or `minecc` according to the count of mineral layers so far against `MINEZONE` (`src/BgcData.cpp:355-372`).
3. The column sums `rawcsum`, `somasum`, `somprsum`, `somcrsum`, `orgnsum`, `avlnsum`, each adding a layer's value only if it is not negative (`src/BgcData.cpp:373-390`).
4. Pushes each layer's `m_soid.ltrfcn` onto the front of `prvltrfcnque[il]` and drops the oldest entry when the queue exceeds 12 (`src/BgcData.cpp:394-401`).
5. **[December only]** assigns the yearly pools and pool diagnostics the monthly values: per layer `y_soid.tsomc`, `rhmoist`, `rhq10`, `ltrfcn`, `knmoist` and the six pools of `y_sois`; then `wdebrisc`, `wdebrisn`, the five horizon sums and the six column sums (`src/BgcData.cpp:404-433`). The comment states the rule: "Annual value should be the December value, not averaged or summed" (`src/BgcData.cpp:403`).

As with vegetation, `soil_beginOfYear` zeroes the yearly pools and diagnostics in January (`src/BgcData.cpp:228-279`), so they read zero until December.

### An observation: `soil_updatePools` runs twice a month

The comment in `soil_endOfMonth` explains why the pool update is a separate routine: "it also needs to be done post disturbance, and the fluxes should not be done multiple times" (`src/BgcData.cpp:283-285`). The routine is then called a second time at the end of every month from `Cohort::updateMonthly` (`src/Cohort.cpp:415`). Recomputing the sums twice is harmless, since they start from zero each time. Step 4 is not idempotent: each call pushes one entry onto every layer's queue. With the biogeochemistry module on, the queue therefore receives two identical entries per month, and its 12 entries cover 6 months; with the module off it receives one entry per month from the call at `src/Cohort.cpp:415`. The queue is read in `Soil_Bgc`, which averages its entries to adjust the decomposition rate for the litter carbon-to-nitrogen ratio (`src/Soil_Bgc.cpp:1102-1110`); the average of pairwise duplicated entries equals the average of the distinct ones.

### Land: net ecosystem production

`BgcData::land_endOfMonth` (`src/BgcData.cpp:51-54`) computes

$$\mathit{NEP} = \mathit{NPP}_{all} - \mathit{RH}_{som} - \mathit{RH}_{wdeb}$$

as `m_l2a.nep = m_a2v.nppall - m_soi2a.rhsom - m_soi2a.rhwdeb`, and adds it to `y_l2a.nep` (sum). It is called on `bdall` only (`src/Cohort.cpp:748`). Fire emissions are not part of this expression.

## Accumulation in `CohortData`

| Routine | Members | Rule | Lines |
|---|---|---|---|
| `beginOfDay` | `d_veg`, `d_soil` | set to the monthly `m_veg`, `m_soil` | `src/CohortData.cpp:154-159` |
| `endOfDay` | `m_snow.thick`, `dense`, `extramass` | mean over the days of the month | `src/CohortData.cpp:166-168` |
| `endOfDay` | `m_snow.olds` | last value | `src/CohortData.cpp:169` |
| `beginOfMonth` | per-layer monthly snow `age`, `dz`, `por`, `rho`, and `numsnwl` | set to the missing value; "monthly layered data make no sense" | `src/CohortData.cpp:143-150` |
| `endOfMonth` | `mthsdist` | incremented | `src/CohortData.cpp:175` |
| `endOfMonth` | `y_vegd.fpcsum`, `y_veg.lai[ip]`, `y_veg.fpc[ip]`, `y_veg.frootfrac[il][ip]`, `y_vegd.unnormleaf[ip]`, `fleaf[ip]`, `ffoliage[ip]` | mean (`/12.`), for active PFTs | `src/CohortData.cpp:178-192` |
| `endOfMonth` | `y_vegd.growingttime[ip]`, `eetmx[ip]`, `unnormleafmx[ip]`, `topt[ip]`, `foliagemx[ip]`, `maxleafc[ip]` | last value | `src/CohortData.cpp:189-197` |
| `endOfMonth` | `y_snow.thick`, `dense`, `extramass` | mean | `src/CohortData.cpp:202-204` |
| `endOfMonth` | `y_soil` | set to `m_soil` | `src/CohortData.cpp:206` |
| `endOfYear` | `yrsdist` | incremented | `src/CohortData.cpp:216` |
| `endOfYear` | the four queues | the year's `y_vegd.eetmx`, `unnormleafmx`, `growingttime` and `topt` are pushed on the front; the oldest entry is dropped beyond 10 | `src/CohortData.cpp:220-248` |

`beginOfYear` first sets the three yearly dimension structs equal to the monthly ones, so that members which do not vary within a year have a value, and then zeroes the members that are averaged (`src/CohortData.cpp:82-135`).

### Two observations

**The yearly soil root fraction is not a yearly mean.** `endOfMonth` assigns the whole struct, `y_soil = m_soil;` (`src/CohortData.cpp:206`), which includes `frootfrac`, and then adds `m_soil.frootfrac[il][ip]/12.` to `y_soil.frootfrac[il][ip]` (`src/CohortData.cpp:208-212`). Since the assignment replaces whatever had been accumulated, the value after each month is the current month's fraction times $1 + 1/12$, not the mean of the months so far. The same assignment also replaces the yearly thicknesses that `beginOfYear` had zeroed (`src/CohortData.cpp:132-135`) with the current monthly ones, consistent with the comment "soil: constant within a year, except for the root distribution" (`src/CohortData.cpp:205`).

**`y_vegd.unnormleaf` is accumulated but not reset.** It is increased by a twelfth of the monthly value every month (`src/CohortData.cpp:190`), and the list of members zeroed in `beginOfYear` (`src/CohortData.cpp:104-109`) does not contain it. A `git grep` for `y_vegd.unnormleaf` followed by a non-word character finds no other reference in `src` or `include`.

## `EnvDataDly`

`EnvDataDly` declares the same seventeen daily groups as `EnvData`, plus a daily snow dimension `d_snow` and a cohort identifier `chtid` (`include/EnvDataDly.h:14-42`). Its source file consists of an empty constructor and an empty destructor (`src/EnvDataDly.cpp:8-12`), with the header comment "define output variables for daily (bio)physical variables" (`src/EnvDataDly.cpp:1-4`). A `git grep` for `EnvDataDly` over `src` and `include` finds matches only in those two files. The class is compiled but nothing instantiates it; the daily values that are written to output come from the `d_` members and the `daily_*` arrays of `EnvData` (for example `cohort.edall->daily_swesum[id]`, `src/Runner.cpp:5623`).

## Rules of thumb for interpreting a value

| If the name is | then the value is | Evidence |
|---|---|---|
| a `y_` flux of `BgcData` | the sum of the twelve monthly fluxes of the year | `src/BgcData.cpp:114-147`, `src/BgcData.cpp:311-333` |
| a `y_` pool of `BgcData` (`y_vegs`, `y_sois`) or a `y_soid` carbon or nitrogen sum | the December value; zero from January to November | `src/BgcData.cpp:74-88`, `src/BgcData.cpp:404-433`, `src/BgcData.cpp:152-174`, `src/BgcData.cpp:228-258` |
| a `y_vegd` member of `BgcData` | the mean of the twelve monthly values | `src/BgcData.cpp:102-111` |
| an `m_` flux of `BgcData` | the flux integrated over the month by the integrator | `src/Integrator.cpp:474-507` |
| an `m_` pool of `BgcData` | the pool at the end of the month's integration, or after fire if the pixel burned that month | `src/Integrator.cpp:438-472`, `src/Cohort.cpp:806-815` |
| an `m_` or `y_` water flux of `EnvData` (precipitation, evaporation, transpiration, runoff, drainage, melt) | the sum of the daily amounts | `src/EnvData.cpp:373-375`, `src/EnvData.cpp:403-412`, `src/EnvData.cpp:673-677` |
| an `m_` or `y_` radiation member of `EnvData` | the mean of the daily values | `src/EnvData.cpp:371-372`, `src/EnvData.cpp:377-380` |
| an `m_` or `y_` state or diagnostic of `EnvData` (temperature, water content, conductivity) | the mean, with the yearly one an unweighted mean of monthly means | `src/EnvData.cpp:464-473`, `src/EnvData.cpp:784-828` |
| `ald`, `alc` at `m_` or `y_` | the maximum over the period under permafrost; the total soil thickness and 0 otherwise | `src/EnvData.cpp:597-611`, `src/EnvData.cpp:833-844` |
| a member no routine writes | 0 | `include/errorcode.h:39-41` |
