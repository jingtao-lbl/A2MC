**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The restart files `restart-<stage>.nc`: their dimensions and variables by group, when each is created, written and read, how a run stage starts from the previous one, the `restart_from` configuration key, and what a restart does not carry
**Last verified:** 2026-11-19

# Restart files

## Summary

A run of DVM-DOS-TEM writes up to five restart files into its output directory, one per run stage: `restart-pr.nc`, `restart-eq.nc`, `restart-sp.nc`, `restart-tr.nc` and `restart-sc.nc` (`src/TEM.cpp:232-236`). Each holds, for every pixel of the run grid, the state at the **end** of that stage: 63 variables covering vegetation, snow, soil layers, rock layers, freeze and thaw fronts, and short histories used for running means. The class behind them is `RestartData` (`include/RestartData.h:14-147`, `src/RestartData.cpp`), whose header comment gives the purpose: "The data structure is the starting states to run the model continuously", "initially this is for run-stage switch" (`src/RestartData.cpp:4-9`).

Four facts worth knowing before the detail:

1. **Spin-up, transient and scenario each start by reading a restart file. Equilibrium does not.** The equilibrium stage follows the pre-run in memory, with no file read (see "When a file is read").
2. **`restart_from` is one path used by every stage that runs.** If it is set and two stages run in one invocation, both load the same file (see "The `restart_from` key").
3. **Several variables written to the file are never used when it is read back**: `numsl`, `numsnwl`, `snwextramass`, `watertab` and `LIQsnow` (see "What is read but not restored").
4. **A restart carries state only.** It holds no parameters, no driving data, no module switches, no calendar position and no community type number (see "What a restart does not carry").

## The file layout

### Creation

`RestartData::create_empty_file(fname, ysize, xsize)` defines the file (`src/RestartData.cpp:942-1298`). Without MPI it is created with `nc_create(..., NC_CLOBBER, ...)`, which overwrites an existing file (`src/RestartData.cpp:952`); with MPI it is a parallel NetCDF-4 file (`src/RestartData.cpp:950`). The grid size is the size of the run mask (`num_rows`, `num_cols`; `src/TEM.cpp:227-228`, `:324`).

**A file is created empty at the start of a run, only for stages that will run**: one call per stage, each guarded by that stage's year count being above zero (`src/TEM.cpp:323-341`). The source comment gives the reason: "This avoids overwriting any restart files that might be in use" (`src/TEM.cpp:319-320`). A consequence: a run of the transient stage alone creates `restart-tr.nc` and leaves an existing `restart-sp.nc` in the output directory untouched.

Every variable gets a `_FillValue` attribute of `-9999` (`MISSING_I` for integers, `MISSING_D` for doubles; `include/errorcode.h:22-24`; for example `src/RestartData.cpp:1027-1028`). The file has one global attribute, `Git_SHA`, the commit of the build that wrote it (`src/RestartData.cpp:1284`). **No variable has a units or long-name attribute**: the only attributes written by `create_empty_file` are `_FillValue` and `Git_SHA`. Units on this page are therefore given only where a comment in the source states them, and otherwise marked as not stated.

### Dimensions

| Dimension | Length | Defined at | Constant |
|---|---|---|---|
| `Y` | rows of the run grid | `src/RestartData.cpp:973` | |
| `X` | columns of the run grid | `src/RestartData.cpp:974` | |
| `pft` | 10 | `src/RestartData.cpp:985` | `NUM_PFT` (`include/cohortconst.h:5`) |
| `pftpart` | 3 | `src/RestartData.cpp:986` | `NUM_PFT_PART` (`include/cohortconst.h:7`) |
| `snowlayer` | 6 | `src/RestartData.cpp:987` | `MAX_SNW_LAY` (`include/layerconst.h:4`) |
| `rootlayer` | 10 | `src/RestartData.cpp:988` | `MAX_ROT_LAY` (`include/layerconst.h:30`) |
| `soillayer` | 22 | `src/RestartData.cpp:989` | `MAX_SOI_LAY` = 1 moss + 3 shallow organic + 3 deep organic + 15 mineral (`include/layerconst.h:6-13`, `:23`) |
| `rocklayer` | 5 | `src/RestartData.cpp:990` | `MAX_ROC_LAY` (`include/layerconst.h:19`) |
| `fronts` | 10 | `src/RestartData.cpp:991` | written as the literal `10`; the arrays it holds are sized `MAX_NUM_FNT`, also 10 (`include/layerconst.h:28`) |
| `prevten` | 10 | `src/RestartData.cpp:992` | literal |
| `prevtwelve` | 12 | `src/RestartData.cpp:993` | literal |

A commented-out block just above gives `soillayer` as 23 (`src/RestartData.cpp:979`). That is a stale comment; the live code uses `MAX_SOI_LAY`, which evaluates to 22.

There is **no time dimension**. A restart file is a single snapshot per pixel.

## The variables, by group

All variables have `Y` and `X` as their first two dimensions. "Model state" is where the value comes from when the file is written, in `Cohort::set_restartdata_from_state()` (`src/Cohort.cpp:1383-1527`).

### Scalars per pixel (dimensions `Y, X`)

| Variable | Type | Defined at | Model state it is written from | Meaning per the source |
|---|---|---|---|---|
| `dsr` | int | `src/RestartData.cpp:1027` | `edall->d_atms.dsr` (`src/Cohort.cpp:1392`) | grouped under "atm" in the header (`include/RestartData.h:55-56`); not further described there |
| `firea2sorgn` | double | `:1047` | `fd->fire_a2soi.orgn` (`src/Cohort.cpp:1393`) | "to re-deposit fire-emitted N in one FRI" |
| `yrsdist` | int | `:1037` | `cd.yrsdist` (`src/Cohort.cpp:1396`) | years since disturbance (written to the calibration JSON as `YearsSinceDisturb`, `src/Runner.cpp:527`) |
| `numsnwl` | int | `:1031` | `cd.d_snow.numsnwl` (`src/Cohort.cpp:1465`) | number of snow layers |
| `snwextramass` | double | `:1049` | `cd.d_snow.extramass` (`src/Cohort.cpp:1466`) | not described in the source |
| `numsl` | int | `:1029` | `cd.d_soil.numsl` (`src/Cohort.cpp:1481`) | "actual number of soil layers" |
| `monthsfrozen` | double | `:1051` | `edall->monthsfrozen` (`src/Cohort.cpp:1482`) | not described |
| `rtfrozendays` | int | `:1033` | `edall->rtfrozendays` (`src/Cohort.cpp:1483`) | not described |
| `rtunfrozendays` | int | `:1035` | `edall->rtunfrozendays` (`src/Cohort.cpp:1484`) | not described |
| `watertab` | double | `:1053` | `edall->d_sois.watertab` (`src/Cohort.cpp:1485`) | water table |
| `wdebrisc` | double | `:1055` | `bdall->m_sois.wdebrisc` (`src/Cohort.cpp:1509`) | woody debris carbon |
| `wdebrisn` | double | `:1057` | `bdall->m_sois.wdebrisn` (`src/Cohort.cpp:1510`) | woody debris nitrogen |

### Vegetation, per plant functional type (dimensions `Y, X, pft`)

| Variable | Type | Defined at | Model state | Meaning per the source |
|---|---|---|---|---|
| `ifwoody` | int | `src/RestartData.cpp:1066` | `cd.m_veg.ifwoody[ip]` (`src/Cohort.cpp:1400`) | flag; the header groups these as 'veg_dim' (`include/RestartData.h:62`) |
| `ifdeciwoody` | int | `:1068` | `cd.m_veg.ifdeciwoody[ip]` (`:1401`) | flag |
| `ifperenial` | int | `:1070` | `cd.m_veg.ifperenial[ip]` (`:1402`) | flag |
| `nonvascular` | int | `:1072` | `cd.m_veg.nonvascular[ip]` (`:1403`) | flag |
| `vegage` | int | `:1074` | `cd.m_veg.vegage[ip]` (`:1404`) | vegetation age |
| `vegcov` | double | `:1091` | `cd.m_veg.vegcov[ip]` (`:1405`) | vegetation cover |
| `lai` | double | `:1093` | `cd.m_veg.lai[ip]` (`:1406`) | leaf area index |
| `vegwater` | double | `:1095` | `ed[ip].m_vegs.rwater` (`:1412`) | "canopy water" |
| `vegsnow` | double | `:1097` | `ed[ip].m_vegs.snow` (`:1413`) | "canopy snow" |
| `labn` | double | `:1099` | `bd[ip].m_vegs.labn` (`:1421`) | labile nitrogen |
| `deadc` | double | `:1101` | `bd[ip].m_vegs.deadc` (`:1422`) | standing dead carbon |
| `deadn` | double | `:1103` | `bd[ip].m_vegs.deadn` (`:1423`) | standing dead nitrogen |
| `topt` | double | `:1105` | `cd.m_vegd.topt[ip]` (`:1425`) | "yearly-evolved 'topt'" (`include/RestartData.h:81`) |
| `eetmx` | double | `:1107` | `cd.m_vegd.eetmx[ip]` (`:1424`) | "yearly max. month 'eet'" (`include/RestartData.h:82`) |
| `unnormleaf` | double | `:1109` | `cd.m_vegd.unnormleaf[ip]` (`:1426`) | not described |
| `unnormleafmx` | double | `:1111` | `cd.m_vegd.unnormleafmx[ip]` (`:1427`) | "yearly max. unnormalized 'fleaf'" (`include/RestartData.h:84`) |
| `growingttime` | double | `:1113` | `cd.m_vegd.growingttime[ip]` (`:1428`) | "yearly growthing t-time" (`include/RestartData.h:85`) |
| `foliagemx` | double | `:1115` | `cd.m_vegd.foliagemx[ip]` (`:1431`) | "for f(foliage) in GPP to be sure f(foliage) not going down" (`include/RestartData.h:87-88`) |

### Vegetation, per compartment and plant functional type (dimensions `Y, X, pftpart, pft`)

| Variable | Defined at | Model state | Meaning |
|---|---|---|---|
| `vegc` | `src/RestartData.cpp:1122` | `bd[ip].m_vegs.c[i]` (`src/Cohort.cpp:1416`) | vegetation carbon of leaf, stem, root |
| `strn` | `:1124` | `bd[ip].m_vegs.strn[i]` (`src/Cohort.cpp:1417`) | structural nitrogen of leaf, stem, root |
| `vegC2N` | `:1126` | `vegbgc[ip].bgcpar.c2neven[i]` (`src/Cohort.cpp:1418`) | the C:N ratio `c2neven`, which is a member of the vegetation parameter structure, saved as state |

The dimension order is compartment first, then plant functional type (`src/RestartData.cpp:1015-1018`), matching the C++ arrays `vegc[NUM_PFT_PART][NUM_PFT]` (`include/RestartData.h:74`).

### Roots (dimensions `Y, X, rootlayer, pft`)

| Variable | Defined at | Model state | Meaning |
|---|---|---|---|
| `rootfrac` | `src/RestartData.cpp:1250` | `cd.m_veg.frootfrac[i][ip]` (`src/Cohort.cpp:1409`) | fine root fraction in each of 10 root layers |

### Snow layers (dimensions `Y, X, snowlayer`)

| Variable | Defined at | Model state | Meaning |
|---|---|---|---|
| `TSsnow` | `src/RestartData.cpp:1205` | `edall->d_snws.tsnw[il]` (`src/Cohort.cpp:1474`) | snow layer temperature |
| `DZsnow` | `:1207` | `cd.d_snow.dz[il]` (`src/Cohort.cpp:1469`) | layer thickness |
| `LIQsnow` | `:1209` | `edall->d_snws.snwliq[il]` (`src/Cohort.cpp:1476`) | liquid water |
| `RHOsnow` | `:1211` | `cd.d_snow.rho[il]` (`src/Cohort.cpp:1471`) | density |
| `ICEsnow` | `:1213` | `edall->d_snws.snwice[il]` (`src/Cohort.cpp:1477`) | ice |
| `AGEsnow` | `:1215` | `cd.d_snow.age[il]` (`src/Cohort.cpp:1470`) | age |

Only layers `0` to `numsnwl - 1` are filled when written (`src/Cohort.cpp:1468`); the rest stay at `-9999`.

### Soil layers (dimensions `Y, X, soillayer`)

| Variable | Type | Defined at | Model state | Meaning |
|---|---|---|---|---|
| `TYPEsoil` | int | `src/RestartData.cpp:1140` | `cd.d_soil.type[il]` (`src/Cohort.cpp:1490`) | layer type (moss, shallow organic, deep organic, mineral) |
| `AGEsoil` | int | `:1142` | `cd.d_soil.age[il]` (`:1489`) | layer age |
| `FROZENsoil` | int | `:1138` | `edall->d_sois.frozen[il]` (`:1494`) | frozen state flag |
| `DZsoil` | double | `:1159` | `cd.d_soil.dz[il]` (`:1488`) | layer thickness |
| `TSsoil` | double | `:1157` | `edall->d_sois.ts[il]` (`:1491`) | layer temperature |
| `LIQsoil` | double | `:1161` | `edall->d_sois.liq[il]` (`:1492`) | liquid water |
| `ICEsoil` | double | `:1163` | `edall->d_sois.ice[il]` (`:1493`) | ice |
| `FROZENFRACsoil` | double | `:1165` | `edall->d_sois.frozenfrac[il]` (`:1495`) | frozen fraction |
| `rawc` | double | `:1167` | `bdall->m_sois.rawc[il]` (`:1513`) | raw (litter) carbon pool |
| `soma` | double | `:1169` | `bdall->m_sois.soma[il]` (`:1514`) | active soil organic carbon pool |
| `sompr` | double | `:1171` | `bdall->m_sois.sompr[il]` (`:1515`) | physically resistant pool |
| `somcr` | double | `:1173` | `bdall->m_sois.somcr[il]` (`:1516`) | chemically resistant pool |
| `orgn` | double | `:1175` | `bdall->m_sois.orgn[il]` (`:1517`) | organic nitrogen |
| `avln` | double | `:1177` | `bdall->m_sois.avln[il]` (`:1518`) | available nitrogen |

Only layers `0` to `numsl - 1` are filled when written (`src/Cohort.cpp:1487`, `:1512`).

### Rock layers (dimensions `Y, X, rocklayer`)

| Variable | Defined at | Model state | Meaning |
|---|---|---|---|
| `TSrock` | `src/RestartData.cpp:1225` | `edall->d_sois.trock[il]` (`src/Cohort.cpp:1499`) | rock layer temperature |
| `DZrock` | `:1227` | the constant `ROCKTHICK[il]` (`src/Cohort.cpp:1500`), that is 2, 4, 8, 16, 20 (`include/layerconst.h:20`) | rock layer thickness; a constant saved as state |

### Fronts (dimensions `Y, X, fronts`)

| Variable | Type | Defined at | Model state | Meaning |
|---|---|---|---|---|
| `frontZ` | double | `src/RestartData.cpp:1240` | `edall->d_sois.frontsz[il]` (`src/Cohort.cpp:1504`) | depth of each freezing or thawing front |
| `frontFT` | int | `:1238` | `edall->d_sois.frontstype[il]` (`src/Cohort.cpp:1505`) | type of each front |

### Histories for running means

| Variable | Dimensions | Defined at | Model state | Purpose per the source |
|---|---|---|---|---|
| `toptA` | `Y, X, prevten, pft` | `src/RestartData.cpp:1264` | the deque `cd.toptque[ip]` (`src/Cohort.cpp:1433-1438`) | "for f(temp) in GPP to calculate the mean of the 10 previous values" (`include/RestartData.h:90-91`) |
| `eetmxA` | `Y, X, prevten, pft` | `:1266` | `cd.prveetmxque[ip]` (`src/Cohort.cpp:1454-1459`) | "for f(phenology) in GPP to calculate the mean of the 10 previous values" (`include/RestartData.h:93-95`) |
| `unnormleafmxA` | `Y, X, prevten, pft` | `:1268` | `cd.prvunnormleafmxque[ip]` (`src/Cohort.cpp:1440-1445`) | same |
| `growingttimeA` | `Y, X, prevten, pft` | `:1270` | `cd.prvgrowingttimeque[ip]` (`src/Cohort.cpp:1447-1452`) | same |
| `prvltrfcnA` | `Y, X, prevtwelve, soillayer` | `:1280` | the deque `bdall->prvltrfcnque[il]` (`src/Cohort.cpp:1520-1525`) | "previous 12-month litterfall (root death) input C/N ratios in each soil layer for adjusting 'kd'" (`include/RestartData.h:142-144`) |

Each history is written for as many entries as the deque currently holds (`recnum`); unfilled slots stay at `-9999`.

### Count

The variables above number 12 + 18 + 3 + 1 + 6 + 14 + 2 + 2 + 5 = 63, which equals the element count of the MPI datatype that mirrors the class, `elems_in_restartdata = 63` (`src/RestartData.cpp:43`).

**Two members of the class are not in the file.** `chtid` (`include/RestartData.h:53`) and `TEXTUREsoil` (`include/RestartData.h:124`) are declared but appear nowhere in `src/RestartData.cpp`: not in `reinitValue`, not in `create_empty_file`, not in any read or write routine, and not in the MPI datatype.

## When a file is written

**Once per stage, after the stage's last year.** In `advance_model` each stage block ends with the same three steps: copy the running state into the `RestartData` object, log it, and write the pixel to that stage's file.

| Stage | Sync from state | Write | 
|---|---|---|
| pre-run | `src/TEM.cpp:667` | `write_pixel_to_ncfile(pr_restart_fname, ...)` at `src/TEM.cpp:674` |
| equilibrium | `src/TEM.cpp:732` | `src/TEM.cpp:739` |
| spin-up | `src/TEM.cpp:798` | `src/TEM.cpp:804` |
| transient | `src/TEM.cpp:856` | `src/TEM.cpp:862` |
| scenario | `src/TEM.cpp:919` | `src/TEM.cpp:925` |

`write_pixel_to_ncfile` calls nine routines, one per group of variables sharing a shape (`src/RestartData.cpp:412-441`). Each opens the file, writes one pixel at `(rowidx, colidx)`, and closes it.

Two details of the write:

- **The in-memory `RestartData` object is refreshed at the end of every month**, by `set_restartdata_from_state()` at the end of `Cohort::updateMonthly` (`src/Cohort.cpp:423-424`). That is memory only. **Nothing is written to disk within a stage**, so a run that stops partway through a stage leaves that stage's restart file with fill values for the pixel. There is no checkpoint within a stage.
- **Per-plant-type variables are written only for plant functional types with cover above zero.** The object is first reset to `-9999` everywhere (`src/Cohort.cpp:1389`) and the vegetation block is inside `if (cd.m_veg.vegcov[ip] > 0.0)` (`src/Cohort.cpp:1399`). For an absent plant type every vegetation variable, including `vegcov` itself, is `-9999` in the file, not zero.

A check runs before the write for the pre-run and equilibrium stages: `verify_logical_values()` (`src/TEM.cpp:669`, `:734`). It only logs a warning for any value below `-4000` (`src/RestartData.cpp:446-450`); it does not stop the run. Its own log line says "Currently this only checks for extreme negative values" (`src/RestartData.cpp:455`). Since unused slots are `-9999` by design, warnings from it are expected.

## When a file is read

| Stage | Reads a restart file? | Which file by default | Cited at |
|---|---|---|---|
| pre-run | no | | no `update_from_ncfile` call in the block `src/TEM.cpp:629-680` |
| equilibrium | **no** | | no `update_from_ncfile` call in the block `src/TEM.cpp:682-749` |
| spin-up | yes | `restart-eq.nc` of this run | `src/TEM.cpp:771-775` |
| transient | yes | `restart-sp.nc` of this run | `src/TEM.cpp:830-834` |
| scenario | yes | `restart-tr.nc` of this run | `src/TEM.cpp:890-894` |

**Equilibrium continues from the pre-run in memory.** All stages of a pixel run in one `Runner` object created at the top of `advance_model` (`src/TEM.cpp:615`), so the state after the pre-run is simply still there when the equilibrium block starts. `restart-pr.nc` is written (`src/TEM.cpp:674`) but no code in `src/TEM.cpp` reads it.

For the three stages that read, the sequence is:

1. `restartdata.update_from_ncfile(file, rowidx, colidx)` fills the `RestartData` object from the file, through nine read routines (`src/RestartData.cpp:386-409`).
2. `verify_logical_values()` logs out-of-range values, for spin-up and transient (`src/TEM.cpp:786`, `:842`); the scenario block does not call it.
3. `cohort.set_state_from_restartdata()` rebuilds the model state from the object (`src/TEM.cpp:792`, `:848`, `:906`).
4. `run_years(0, <stage years>, ...)` runs the stage (`src/TEM.cpp:795`, `:853`, `:916`).

So a spin-up, transient or scenario stage **rebuilds its state from the file even when the previous stage has just run in the same process**. The ground layer structure in particular is torn down and rebuilt (next section). This means the state at the start of spin-up is the state as it survives a round trip through the file, which is not identical to the in-memory state at the end of equilibrium wherever a variable is not restored.

## How the state is rebuilt from a restart

`Cohort::set_state_from_restartdata()` hands the object to each component in turn (`src/Cohort.cpp:1349-1363`):

| Component | Routine | What it restores | Cited at |
|---|---|---|---|
| Vegetation | `Vegetation::set_state_from_restartdata` | `yrsdist`; per plant type: `vegage`, `vegcov`, the four flags, `lai`, `rootfrac`, `eetmx`, `unnormleaf`, `unnormleafmx`, `growingttime`, `topt`, `foliagemx`; the four ten-value histories, skipping slots equal to `-9999`; then recomputes foliar cover and root fractions | `src/Vegetation.cpp:164-234` |
| Ground | `Ground::set_state_from_restartdata` | deletes all layers, then rebuilds rock layers from `DZrock`, mineral, deep organic, shallow organic and moss layers from `TYPEsoil`, `DZsoil`, `AGEsoil`, `FROZENsoil`, snow layers from `DZsnow`, `AGEsnow`, `RHOsnow`, and the fronts from `frontZ`, `frontFT` | `src/Ground.cpp:431-574` |
| Snow | `Snow_Env::set_state_from_restartdata` | snow layer temperature from `TSsnow` and ice from `ICEsnow` | `src/Snow_Env.cpp:255-285` |
| Soil physics | `Soil_Env::set_state_from_restartdata` | per soil layer: `TSsoil`, `LIQsoil`, `ICEsoil`, `FROZENFRACsoil`, `FROZENsoil`; then `dsr`, `monthsfrozen`, `rtfrozendays`, `rtunfrozendays` | `src/Soil_Env.cpp:208-247` |
| Rock | `SoilParent_Env::set_state_from_restartdata` | rock layer temperature from `TSrock` | `src/SoilParent_Env.cpp:28-32` |
| Soil biogeochemistry | `Soil_Bgc::set_state_from_restartdata` | per soil layer: `rawc`, `soma`, `sompr`, `somcr`, `orgn`, `avln`; the litterfall C:N history; `wdebrisc`, `wdebrisn` | `src/Soil_Bgc.cpp:333-381` |
| Fire | `WildFire::set_state_from_restartdata` | `firea2sorgn` | `src/WildFire.cpp:120-122` |
| Vegetation biogeochemistry, per plant type | `Vegetation_Bgc::set_state_from_restartdata` | `vegc`, `strn`, `vegC2N` into `bgcpar.c2neven`, `labn`, `deadc`, `deadn`; then recomputes the totals | `src/Vegetation_Bgc.cpp:147-171` |
| Canopy water, per plant type | `Vegetation_Env::set_state_from_restartdata` | `vegwater`, `vegsnow` | `src/Vegetation_Env.cpp:55-58` |

Behaviours inside these routines that change values on the way in:

- **Negative soil pools become zero.** Each of the six soil carbon and nitrogen pools is taken from the file only if it is `>= 0`, else set to 0 (`src/Soil_Bgc.cpp:337-366`). That is how the `-9999` in unused layers is absorbed.
- **A fronts entry is kept only if its depth is above zero** (`src/Ground.cpp:562-567`), and a snow layer is rebuilt only if its thickness is above zero (`src/Ground.cpp:536`).
- **`vegC2N` overwrites a parameter.** The value read from the file is assigned to `bgcpar.c2neven[i]` (`src/Vegetation_Bgc.cpp:151`), a member of the vegetation parameter structure. A restart therefore carries this one quantity past any change made to the parameter files between stages.
- **One vegetation variable is used for a soil quantity.** `ed->d_soid.rtdpgdd = rdata.growingttime[0]`, the value of plant functional type 0 (`src/Soil_Env.cpp:246`).
- **The source itself flags the rebuild as uncertain**: "It is difficult to tell if all ground values are being updated correctly since so many values are out of bounds when written to the restart file" (`src/Cohort.cpp:1370-1373`), and, before spin-up, "FIX: if restart file has -9999, then soil temps can end up impossibly low should check for valid values prior to actual use" (`src/TEM.cpp:781-782`).

### What is read but not restored

These are in the file and are read into the `RestartData` object, but no `set_state_from_restartdata` routine uses them. This was established by listing every `rdata.` and `rd.` member referenced in the nine routines above.

| Variable | What happens instead | Cited at |
|---|---|---|
| `LIQsnow` | snow layer liquid water is set to zero on restart | `currl->liq = 0.;` at `src/Snow_Env.cpp:275` |
| `snwextramass` | set to zero on restart | `snow.extramass = 0.;` at `src/Ground.cpp:531` |
| `numsnwl` | recounted from the layers with `DZsnow > 0` | `src/Ground.cpp:535-546` |
| `numsl` | the layer structure is rebuilt from `TYPEsoil` and `DZsoil`, then re-derived by `retrieveSoilDimension` | `src/Ground.cpp:488`, `:573` |
| `watertab` | not assigned by any restore routine | no reference to `rdata.watertab` in `src` |

### The litterfall history is restored to one value at most

The loop that restores `prvltrfcnA` runs over `i < 10` although the array has 12 entries, and **clears the deque inside the loop, before each push** (`src/Soil_Bgc.cpp:368-375`):

```
for(int i=0; i<10; i++) {
  bd->prvltrfcnque[il].clear();
  double tmpcn = rdata.prvltrfcnA[i][il];
  if(tmpcn!=MISSING_D) {
    bd->prvltrfcnque[il].push_back(tmpcn);
  }
}
```

As written, after the loop the deque holds only the entry `i = 9` if that entry is not `-9999`, and is empty otherwise; entries 10 and 11 are never read. The vegetation histories do not have this pattern: there the `clear()` is before the loop (`src/Vegetation.cpp:187-196`, `:220-229`). The history feeds the adjustment of the decomposition rates under nitrogen feedback, where the mean litterfall C:N is taken over whatever the deque holds (`src/Soil_Bgc.cpp:1104-1117`). This page reports the code; whether it is intended is not stated in the source.

## The `restart_from` key

`restart_from` is a key of the `IO` block of `config/config.js`, shipped as an empty string with the comment "default" (`config/config.js:24`). It is read into `ModelData::restart_from` (`src/ModelData.cpp:105`; declared with the comment "Restart from a previous run", `include/ModelData.h:83`). There is no command-line option for it in the option list of `src/ArgHandler.cpp:14-80`.

| Behaviour | Detail | Cited at |
|---|---|---|
| Empty (default) | each of spin-up, transient, scenario reads the restart file of the previous stage from **this run's output directory**, and logs a warning saying so | `src/TEM.cpp:771-775`, `:830-834`, `:890-894` |
| Set to a path | that file is read instead | `src/TEM.cpp:777-779`, `:836-838`, `:896-898` |
| File must exist | asserted at startup: "Restart file specified but not found!" | `src/TEM.cpp:181-182` |
| No pre-run years | asserted: "Cannot run PR years when restarting from a previous run!" | `src/TEM.cpp:184-185`; again at `:641-642` |
| No equilibrium years | asserted: "Cannot run EQ years when restarting from a previous run!" | `src/TEM.cpp:187-188`; again at `:688-689` |
| Output directory kept | when `restart_from` is set, the output directory is **not** deleted at startup, as with `--no-output-cleanup`; the log warns that old files may be present | `src/TEM.cpp:261-268` |

Points that follow from the code:

- **These checks are `assert` statements.** They are compiled out of a build made with `NDEBUG`; whether a given build keeps them depends on its compile flags, which are outside this topic.
- **One path serves every stage that runs.** The same `modeldata.restart_from` is used in the spin-up, transient and scenario blocks. If `restart_from` is set and both spin-up and transient years are requested, the transient stage loads `restart_from` again (`src/TEM.cpp:838`), **not** the `restart-sp.nc` that the spin-up stage of the same invocation has just written. To chain stages from an external restart file, run one stage per invocation, or leave `restart_from` empty and place the wanted file in the output directory under the default name.
- **The default path needs the previous stage's file to be in the output directory.** A transient-only run with `restart_from` empty reads `<output_dir>restart-sp.nc`. Since the output directory is deleted at startup unless `--no-output-cleanup` is given or `restart_from` is set (`src/TEM.cpp:261-268`), such a run needs `--no-output-cleanup`.
- **A log message is mislabelled.** In the transient block the message reads "User specified restart file for SP stage" (`src/TEM.cpp:836`); the file is being loaded for the transient stage.
- **The pixel indices must match.** A pixel is read at the same `(rowidx, colidx)` it has in the current run (`src/RestartData.cpp:564-566`); nothing in the read routines compares coordinates, grid size or the `Git_SHA` attribute of the file with the current run. The comment "Check dimension presence? length? size?" marks the absence (`src/RestartData.cpp:560`).
- **`restartfile_dir` is not a key.** It appears only inside a comment of the shipped config (`config/config.js:121`) and is read nowhere in `src`.

## What a restart does not carry

Each item below is absent from the variable list defined in `create_empty_file` (`src/RestartData.cpp:1019-1281`).

| Not in the restart | Where it comes from instead |
|---|---|
| Any parameter of `parameters/cmt_*.txt`, except the C:N ratio saved as `vegC2N` | read again from the parameter files when the `Cohort` is constructed for the run (`src/TEM.cpp:615`, `:623-624`) |
| The community type number of the pixel | the vegetation input map or `--force-cmt`. A restart file written under one community type can be read under another; nothing checks |
| Soil texture (sand, silt, clay) | mineral layers are rebuilt with `mineralinfo.sand/silt/clay` (`src/Ground.cpp:488-496`), which the restart does not supply. The class has a `TEXTUREsoil` member (`include/RestartData.h:124`) that is never written or read |
| Climate, CO2 and fire driving data | the input files of the current run's configuration |
| The module switches (`env`, `bgc`, `nfeed`, `avlnflg`, `baseline`, `dsb`, `dsl`, `dyn_lai`) | set from the current configuration at the start of each stage (for spin-up, `src/TEM.cpp:760-767`) |
| The simulation year or calendar position | every stage starts its year counter at zero: `run_years(0, modeldata.sp_yrs, "sp-run")` (`src/TEM.cpp:795`) and likewise for the others |
| Monthly and yearly flux totals (GPP, NPP, respiration, litterfall and so on) | recomputed; the file holds pools and a few history values, not fluxes |
| Canopy and soil diagnostic values such as active layer depth | recomputed |
| Snow liquid water, extra snow mass and the water table as model state | in the file, but not restored (see above) |
| The cohort identifier | `chtid` is a class member (`include/RestartData.h:53`) that is never written |

One more declared-but-unused item: `Runner` has a member `deque<RestartData> mlyres` (`include/Runner.h:97`), which is referenced nowhere else in `src` or `include`. There is no monthly restart series.

## The MPI datatype

With an MPI build, `RestartData::register_mpi_datatype()` builds a derived MPI type describing the class so that an object can be sent between processes (`src/RestartData.cpp:40-268`). It lists 63 blocks with their element counts, types and byte offsets (`src/RestartData.cpp:43-257`), in the same order and with the same membership as the file's variables; `chtid` and `TEXTUREsoil` are not in it. Adding a state variable to the restart therefore means editing the class, `reinitValue`, `create_empty_file`, one read and one write routine, the two `Cohort` synchronization functions, a component's restore routine, the checking and logging routines, and this datatype. The header carries a comment to that effect: "The following two functions should probably be replaced with something that does not require manually adding new members" (`include/RestartData.h:26-27`).

## Practical consequences for calibration runs

- **A calibration run of pre-run plus equilibrium only never reads a restart file.** With `--sp-yrs 0 --tr-yrs 0 --sc-yrs 0`, as in the developers' demo configurations (`mads_calibration/ca-config-demo.yaml:52`), the run writes `restart-pr.nc` and `restart-eq.nc` and reads neither.
- **A restart file from an equilibrium run can seed later stages**, by running them with `restart_from` pointing at it and with pre-run and equilibrium years set to zero.
- **Equilibrium cannot be continued from a restart.** There is no code path that loads a restart at the start of the equilibrium stage, and the assertions forbid `restart_from` together with equilibrium years (`src/TEM.cpp:687-689`). Extending an equilibrium run means running it again from the start with more years.
- **A change to `cmt_calparbgc.txt` takes effect in a restarted stage**, because parameters are not in the restart, with the single exception of the C:N ratio noted above.
