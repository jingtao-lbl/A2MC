**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** What a `Cohort` owns, how its internal pointers are wired, how its state is initialized from the parameter lookup and from the restart data, what is written back to the restart data, and how plant functional types, plant compartments and soil layers are indexed.
**Last verified:** 2026-11-18

# Cohort structure and initialization

## What a cohort is

`Cohort` is the object that holds one pixel. Its purpose line reads "call TEM core processes at community (cohort)-level within a common grid" (`src/Cohort.cpp:4`). A cohort is identified by its row `y` and column `x` in the input grid (`include/Cohort.h:40-41`) and carries one community type (CMT) with up to `NUM_PFT = 10` plant functional types (`include/cohortconst.h:5`).

The cohort is a member of `Runner` (`include/Runner.h:45`), and `Runner` also owns the three aggregated data containers that the cohort only points to (`src/Runner.cpp:43-48`).

## Members

All members below are public except the two integrators (`include/Cohort.h:35`, `include/Cohort.h:120-123`).

| Member | Type | Role | Declared at |
|---|---|---|---|
| `y`, `x` | `int` | row and column of the pixel | `include/Cohort.h:40-41` |
| `lon`, `lat` | `float` | coordinates read from the historic climate file | `include/Cohort.h:43-44`, `src/Cohort.cpp:40-42` |
| `errorid`, `failed` | `int`, `bool` | declared as "model running status"; neither is assigned in `src/Cohort.cpp` | `include/Cohort.h:47-48` |
| `chtlu` | `CohortLookup` | the parameters of this community type, read from the `cmt_*.txt` files | `include/Cohort.h:61` |
| `veg` | `Vegetation` | vegetation dimension: cover, leaf area index, foliage cover, phenology, root distribution | `include/Cohort.h:64` |
| `ground` | `Ground` | the snow, soil and rock layer stack (a linked list of layers) | `include/Cohort.h:65` |
| `climate` | `Climate` | the driving climate and carbon dioxide of the pixel | `include/Cohort.h:68` |
| `vegenv[NUM_PFT]` | `Vegetation_Env` | canopy radiation and water balance, one per PFT | `include/Cohort.h:71` |
| `snowenv` | `Snow_Env` | snow water and thickness | `include/Cohort.h:72` |
| `soilenv` | `Soil_Env` | soil temperature and moisture | `include/Cohort.h:73` |
| `solprntenv` | `SoilParent_Env` | the rock layers below the soil | `include/Cohort.h:74` |
| `vegbgc[NUM_PFT]` | `Vegetation_Bgc` | vegetation carbon and nitrogen, one per PFT | `include/Cohort.h:76` |
| `soilbgc` | `Soil_Bgc` | soil carbon and nitrogen, one for the pixel | `include/Cohort.h:77` |
| `fire` | `WildFire` | fire disturbance | `include/Cohort.h:79` |
| `ed[NUM_PFT]` | `EnvData` | environmental data per PFT | `include/Cohort.h:82` |
| `bd[NUM_PFT]` | `BgcData` | biogeochemical data per PFT | `include/Cohort.h:83` |
| `edall` | `EnvData *` | environmental data of the whole pixel; points to `Runner::chted` | `include/Cohort.h:84`, `src/Runner.cpp:43`, `src/Runner.cpp:48` |
| `bdall` | `BgcData *` | biogeochemical data of the whole pixel; points to `Runner::chtbd` | `include/Cohort.h:85`, `src/Runner.cpp:44`, `src/Runner.cpp:48` |
| `year_fd[12]` | `FirData` | fire data of each month of the current year, kept for output | `include/Cohort.h:87`, `src/Cohort.cpp:831` |
| `fd` | `FirData *` | fire data of the current month; points to `Runner::chtfd` | `include/Cohort.h:88`, `src/Runner.cpp:45`, `src/Runner.cpp:48` |
| `md` | `ModelData *` | run configuration and module switches | `include/Cohort.h:90` |
| `cd` | `CohortData` | dimensions of vegetation, snow and soil at daily, monthly and yearly steps, the community type, and the time since disturbance | `include/Cohort.h:92` |
| `restartdata` | `RestartData` | the state that is written to and read from a restart file | `include/Cohort.h:93` |
| `vegintegrator[NUM_PFT]` | `Integrator` (private) | integrator of the vegetation pools, one per PFT | `include/Cohort.h:122` |
| `solintegrator` | `Integrator` (private) | integrator of the soil pools | `include/Cohort.h:123` |

The split between per-PFT objects and per-pixel objects is the structural fact to keep in mind. Canopy processes and vegetation biogeochemistry exist ten times (`vegenv`, `vegbgc`, `ed`, `bd`, `vegintegrator`); the ground, the snow, the soil physics, the soil biogeochemistry and fire exist once (`ground`, `snowenv`, `soilenv`, `solprntenv`, `soilbgc`, `fire`, `solintegrator`). The comment at the top of the file states the consequence for data: the per-PFT and the aggregated containers differ for vegetation and are the same for the ground (`src/Cohort.cpp:12-14`).

## Construction

`Runner`'s constructor builds the cohort with `this->cohort = Cohort(y, x, &mdldata)` (`src/Runner.cpp:31`). The constructor `Cohort::Cohort(int y, int x, ModelData* modeldatapointer)` (`src/Cohort.cpp:34-127`) does the following, in this order.

1. Stores `y`, `x` and the `ModelData` pointer in the initializer list (`src/Cohort.cpp:34-35`).
2. Reads latitude and longitude from the historic climate file (`src/Cohort.cpp:40-42`).
3. Makes an empty `CohortData` (`src/Cohort.cpp:45`).
4. Sets the community type: `modeldatapointer->force_cmt` when it is zero or greater, otherwise the vegetation class read from the vegetation map (`src/Cohort.cpp:47-51`). This is where the command-line option `--force-cmt` takes effect; the default of `force_cmt` is -1 (`src/ModelData.cpp:167`).
5. Reads the drainage class from the drainage file, and slope, aspect and elevation from the topography file, into `cd.drainage_type`, `cd.cell_slope`, `cd.cell_aspect` and `cd.cell_elevation` (`src/Cohort.cpp:52-55`).
6. Builds the parameter lookup for the community type: `CohortLookup(modeldatapointer->parameter_dir, temutil::cmtnum2str(cd.cmttype))` (`src/Cohort.cpp:58`).
7. Builds the `Vegetation` object for the community type and an empty `Soil_Bgc` (`src/Cohort.cpp:61-62`).
8. Builds the `Climate` object from the historic climate file and the carbon dioxide file, copies the baseline period into it, and prepares the averaged climate used by the equilibrium stage (`src/Cohort.cpp:70-75`). The comment says that historic climate is assumed at construction and is overwritten by projected climate later when necessary (`src/Cohort.cpp:68-69`); the overwrite is `Cohort::load_proj_climate` (`src/Cohort.cpp:138-140`), called before the scenario stage (`src/TEM.cpp:909`).
9. Builds a `MineralInfo` object from the soil texture file and constructs `Ground` with it (`src/Cohort.cpp:78-81`).
10. Builds the `WildFire` object from the fire return interval file and the historic explicit fire file, with slope, aspect and elevation (`src/Cohort.cpp:84-85`).
11. Builds an empty `Soil_Env` (`src/Cohort.cpp:88`).
12. Calls `initialize_internal_pointers()` (`src/Cohort.cpp:93`) and then `veg.setCohortData(&(this->cd))` (`src/Cohort.cpp:98`).

After the cohort is built, `Runner` creates the aggregated containers and hands their addresses to the cohort (`src/Runner.cpp:43-48`). `Cohort::setProcessData` stores them in `edall`, `bdall` and `fd`, and sets the back-pointer `cd` of `edall`, `bdall` and every `ed[i]` and `bd[i]` to the cohort's own `CohortData` (`src/Cohort.cpp:215-226`).

### Two observations on construction

**The pointer wiring is done twice, and the first pass happens before the aggregated containers exist.** `initialize_internal_pointers()` is called inside the constructor (`src/Cohort.cpp:93`), when `edall`, `bdall` and `fd` have not yet been set; the source carries a `FIX` comment on exactly this point (`src/Cohort.cpp:149-150`). `setProcessData` is called afterwards (`src/Runner.cpp:48`), and `advance_model` calls `initialize_internal_pointers()` a second time, immediately before the state is initialized (`src/TEM.cpp:623`). The second call is the one made with all three aggregated pointers set. Note also that the constructor at `src/Runner.cpp:31` builds a temporary `Cohort` and assigns it to the member, so pointers taken to the temporary's own members during the first pass (such as `&cd` and `&ed[i]`, `src/Cohort.cpp:153-169`) are replaced by pointers to the member's own fields in the second pass.

**`md` is set to the address of a by-value constructor parameter.** `Runner::Runner` takes `ModelData mdldata` by value (`src/Runner.cpp:19`, `include/Runner.h:38`), copies it into `Runner::md` (`src/Runner.cpp:25`), and passes `&mdldata`, the address of the parameter and not of the member copy, to the cohort (`src/Runner.cpp:31`). `Cohort::setModelData` exists (`src/Cohort.cpp:211-213`) but a `git grep` for `setModelData` over `src` and `include` finds only its declaration and definition, so no later code re-points `cohort.md`. The stage code then sets the module switches through that pointer (`src/TEM.cpp:649-656`) while `Runner` reads its own copy for output control (`src/Runner.cpp:105`, `src/Runner.cpp:127`). This page records the code as written and does not assess its run-time consequence.

## Pointer wiring: `initialize_internal_pointers`

`Cohort::initialize_internal_pointers` (`src/Cohort.cpp:147-207`) gives every module the addresses of the containers it reads and writes. The table shows which data each module is wired to, which is what determines whether a module computes per PFT or for the pixel.

| Module | Parameter lookup | `CohortData` | Environmental data | Biogeochemical data | Other | Lines |
|---|---|---|---|---|---|---|
| `veg` | `&chtlu` | `&cd` | `&ed[i]` for every PFT | `&bd[i]` for every PFT | | `src/Cohort.cpp:153-154`, `src/Cohort.cpp:160-161` |
| `ground` | `&chtlu` | | | `bdall` | | `src/Cohort.cpp:155-156` |
| `vegenv[i]` | `&chtlu` | | `&ed[i]` | | `fd` | `src/Cohort.cpp:162-164` |
| `vegbgc[i]` | `&chtlu` | `&cd` | `&ed[i]` | `&bd[i]` | | `src/Cohort.cpp:165-168` |
| `snowenv` | `&chtlu` | `&cd` | `edall` | | `&ground` | `src/Cohort.cpp:172-175` |
| `soilenv` | `&chtlu` | `&cd` | `edall` | | `&ground` | `src/Cohort.cpp:176-179` |
| `solprntenv` | | | `edall` | | `&ground` | `src/Cohort.cpp:180-181` |
| `soilbgc` | `&chtlu` | `&cd` | `edall` | `bdall` | `&ground`, `fd` | `src/Cohort.cpp:182-187` |
| `fire` | `&chtlu` | `&cd` | `edall` | `bdall`, and `&bd[i]` for every PFT | `fd` | `src/Cohort.cpp:189-197` |
| `vegintegrator[i]` | | | | `&bd[i]` | `&vegbgc[i]` | `src/Cohort.cpp:200-203` |
| `solintegrator` | | | | `bdall` | `&soilbgc` | `src/Cohort.cpp:205-206` |

Two consequences follow directly from this table. Vegetation biogeochemistry of PFT `i` reads the environment from `ed[i]`, not from `edall`, so the ground portion of `edall` has to be copied into every `ed[i]` each day; that copy is `assignGroundEd2pfts_daily` (`src/Cohort.cpp:1055-1071`). Soil biogeochemistry reads and writes only `bdall`, so the soil portion of `bdall` has to be copied into every `bd[i]` each month; that copy is `assignSoilBd2pfts_monthly` (`src/Cohort.cpp:1183-1205`).

## Initialization from the parameters: `initialize_state_parameters`

`advance_model` prepares the daily climate of year 0, wires the pointers, and then calls `runner.cohort.initialize_state_parameters()` once per pixel, before any stage runs (`src/TEM.cpp:621-624`). The routine (`src/Cohort.cpp:230-314`) proceeds in this order.

1. Loads the climate of day 0 of month 0 into the daily atmosphere members of `edall` and of every `ed[ipft]` with `update_from_climate(this->climate, 0, 0)` (`src/Cohort.cpp:233-236`). The comment dates this as an experiment that "seems to help with soil temperature" (`src/Cohort.cpp:232`).
2. `veg.initializeState()` and `veg.initializeParameter()` (`src/Cohort.cpp:238-239`). `Vegetation::initializeState` sets the stand age of every PFT to 0, and for every PFT whose `chtlu->vegcov` is above zero copies the cover and the four type flags `ifwoody`, `ifdeciwoody`, `ifperenial` and `nonvascular` into `cd->m_veg`, sets the leaf area index to `chtlu->initial_lai`, and converts the root distribution from percent to a fraction (`chtlu->frootfrac[il][i]/100.0`) (`src/Vegetation.cpp:124-161`). A non-vascular PFT has its three woody and perennial flags forced to 0 and sets `cd->hasnonvascular` (`src/Vegetation.cpp:141-149`). `Vegetation::initializeParameter` copies the vegetation dimension parameters, again only for PFTs with cover above zero (`src/Vegetation.cpp:99-121`).
3. For each of the ten PFT slots, sets the index `ipft` of `vegenv[ip]` and `vegbgc[ip]`, then calls `initializeParameter()` and `initializeState()` of both (`src/Cohort.cpp:242-251`). This loop is not conditional on cover: all ten slots are initialized. `Vegetation_Bgc::initializeState` sets the compartment carbon to `chtlu->initvegc[i][ipft]`, the structural nitrogen to 95 percent of `chtlu->initvegn[i][ipft]`, the labile nitrogen to 5 percent of the summed initial vegetation nitrogen, and dead carbon and nitrogen to `chtlu->initdeadc[ipft]` and `chtlu->initdeadn[ipft]` (`src/Vegetation_Bgc.cpp:116-128`).
4. `ground.initParameter()` reads the default snow and soil parameters (`src/Cohort.cpp:255`, `src/Ground.cpp:267`).
5. `snowenv.initializeParameter()`, `soilenv.initializeParameter()` and `soilbgc.initializeParameter()` (`src/Cohort.cpp:257-259`).
6. `ground.initDimension()` reads the snow and soil structure from the parameter lookup (`src/Cohort.cpp:261`, `src/Ground.cpp:285`). A block that would have replaced the soil texture by grid-level data is commented out and marked "NOT IMPLEMENTED YET" (`src/Cohort.cpp:263-280`).
7. `ground.initLayerStructure(&cd.d_snow, &cd.m_soil)` builds the layer stack and fills the daily snow dimension and the monthly soil dimension; the comment explains "snow updated daily, while soil dimension at monthly" (`src/Cohort.cpp:283-285`, `src/Ground.cpp:329`). The daily soil dimension is then set equal to the monthly one (`src/Cohort.cpp:287`).
8. `snowenv.initializeNewSnowState()` (one initial snow layer as new snow, per the comment), `soilenv.initializeState()` and `solprntenv.initializeState()` set the physical state of snow, soil and rock (`src/Cohort.cpp:291-295`).
9. `getSoilFineRootFrac_Monthly()` distributes each PFT's root profile onto the soil layers (`src/Cohort.cpp:297`; described below).
10. `soilbgc.initializeState()` sets the soil carbon and nitrogen pools (`src/Cohort.cpp:300`). `Soil_Bgc::initializeState` distributes the three initial carbon amounts `chtlu->initshlwc`, `chtlu->initdeepc` and `chtlu->initminec` over the layers, sets woody debris carbon to 0, and distributes `chtlu->initsoln` (organic nitrogen) and `chtlu->initavln` (available nitrogen) in proportion to each layer's share of the total carbon; available nitrogen is set only in layers where the summed root fraction is above zero (`src/Soil_Bgc.cpp:284-331`).
11. `getBd4allveg_monthly()` sums the per-PFT initial vegetation pools into `bdall` (`src/Cohort.cpp:302-304`).
12. `fd->init()`, `fire.initializeState()` and `fire.initializeParameter()` (`src/Cohort.cpp:307-311`).

## Initialization from the restart data

### Which stages read a restart file

The five stages are run in order by `advance_model` (`src/TEM.cpp:604`). The pre-run and the equilibrium stage start from the parameter-initialized state and may not be restarted: both assert that the configuration setting `restart_from` is empty (`src/TEM.cpp:641-642`, `src/TEM.cpp:688-689`). When both run, the equilibrium stage continues from the in-memory state left by the pre-run; no restart file is read between them (`src/TEM.cpp:661-702`).

The spin-up, transient and scenario stages each read a restart file into `cohort.restartdata` and then copy it into the model state. The file is the one written by the preceding stage of the same run when `restart_from` is empty, and the file named by `restart_from` otherwise (`src/TEM.cpp:771-780`, `src/TEM.cpp:830-839`, `src/TEM.cpp:890-899`). Each of the three then calls `runner.cohort.set_state_from_restartdata()` (`src/TEM.cpp:792`, `src/TEM.cpp:848`, `src/TEM.cpp:906`). `restartdata.verify_logical_values()` is called before that copy in the spin-up and transient stages (`src/TEM.cpp:786`, `src/TEM.cpp:842`) and is not called in the scenario stage; its four call sites in `src/TEM.cpp` are lines 669, 734, 786 and 842.

Because the transient stage of a continuous run reads back the file that the spin-up stage has just written, a continuous run and a restarted run pass through the same code path at each stage boundary.

### `set_state_from_restartdata`

`Cohort::set_state_from_restartdata` (`src/Cohort.cpp:1349-1375`) delegates to each module, passing `this->restartdata`, in this order: `veg` (`src/Cohort.cpp:1353`), `ground` with the daily snow and monthly soil dimensions (`src/Cohort.cpp:1354`), `snowenv`, `soilenv`, `solprntenv`, `soilbgc` (`src/Cohort.cpp:1355-1358`), `fire` (`src/Cohort.cpp:1359`), and then `vegbgc[ii]` and `vegenv[ii]` for each of the ten PFT slots (`src/Cohort.cpp:1361-1364`).

Two of the delegates are in files this topic cites for illustration. `Vegetation::set_state_from_restartdata` restores `cd->yrsdist`, the per-PFT dimension state, the phenology diagnostics, and the four ten-year queues, skipping entries equal to `MISSING_D`, then recomputes foliage cover and root fractions (`src/Vegetation.cpp:164-234`). `Vegetation_Bgc::set_state_from_restartdata` restores compartment carbon, structural nitrogen, the compartment carbon-to-nitrogen ratio `bgcpar.c2neven`, labile nitrogen, and dead carbon and nitrogen (`src/Vegetation_Bgc.cpp:147-172`).

The routine ends with a `FIX` comment saying that it is difficult to tell whether all ground values are restored correctly "since so many values are out of bounds when written to the restart file" (`src/Cohort.cpp:1366-1373`).

### `set_restartdata_from_state`

`Cohort::set_restartdata_from_state` (`src/Cohort.cpp:1383-1527`) is the reverse copy. It is called at the end of every month by `updateMonthly` (`src/Cohort.cpp:424`) and again explicitly at the end of every stage before the restart file is written (`src/TEM.cpp:667`, `src/TEM.cpp:732`, `src/TEM.cpp:798`, `src/TEM.cpp:856`, `src/TEM.cpp:919`). It first resets the object with `restartdata.reinitValue()` (`src/Cohort.cpp:1389`) and then fills it as follows.

| Restart field | Model state it is copied from | Lines |
|---|---|---|
| `dsr` | `edall->d_atms.dsr`, days since rain | `src/Cohort.cpp:1392` |
| `firea2sorgn` | `fd->fire_a2soi.orgn`; the comment says "to re-deposit fire-emitted N in one FRI" | `src/Cohort.cpp:1393` |
| `yrsdist` | `cd.yrsdist`, years since disturbance | `src/Cohort.cpp:1396` |
| `ifwoody`, `ifdeciwoody`, `ifperenial`, `nonvascular`, `vegage`, `vegcov`, `lai` | `cd.m_veg`, for PFTs with cover above zero | `src/Cohort.cpp:1399-1406` |
| `rootfrac[i][ip]` | `cd.m_veg.frootfrac[i][ip]`, the PFT's own ten-layer profile | `src/Cohort.cpp:1408-1410` |
| `vegwater`, `vegsnow` | `ed[ip].m_vegs.rwater`, `ed[ip].m_vegs.snow` | `src/Cohort.cpp:1412-1413` |
| `vegc[i][ip]`, `strn[i][ip]`, `vegC2N[i][ip]` | `bd[ip].m_vegs.c[i]`, `bd[ip].m_vegs.strn[i]`, `vegbgc[ip].bgcpar.c2neven[i]` | `src/Cohort.cpp:1415-1419` |
| `labn`, `deadc`, `deadn` | `bd[ip].m_vegs` | `src/Cohort.cpp:1421-1423` |
| `eetmx`, `topt`, `unnormleaf`, `unnormleafmx`, `growingttime`, `foliagemx` | `cd.m_vegd` | `src/Cohort.cpp:1424-1431` |
| `toptA`, `unnormleafmxA`, `growingttimeA`, `eetmxA` | the four ten-year queues of `cd` | `src/Cohort.cpp:1433-1459` |
| `numsnwl`, `snwextramass`, `DZsnow`, `AGEsnow`, `RHOsnow` | `cd.d_snow` | `src/Cohort.cpp:1465-1471` |
| `TSsnow`, `LIQsnow`, `ICEsnow` | `edall->d_snws` | `src/Cohort.cpp:1474-1477` |
| `numsl`, `DZsoil`, `AGEsoil`, `TYPEsoil` | `cd.d_soil` | `src/Cohort.cpp:1481`, `src/Cohort.cpp:1488-1490` |
| `monthsfrozen`, `rtfrozendays`, `rtunfrozendays`, `watertab` | `edall` | `src/Cohort.cpp:1482-1485` |
| `TSsoil`, `LIQsoil`, `ICEsoil`, `FROZENsoil`, `FROZENFRACsoil` | `edall->d_sois` | `src/Cohort.cpp:1491-1495` |
| `TSrock`, `DZrock` | `edall->d_sois.trock`, the constant `ROCKTHICK` | `src/Cohort.cpp:1498-1501` |
| `frontZ`, `frontFT` | `edall->d_sois.frontsz`, `edall->d_sois.frontstype` | `src/Cohort.cpp:1503-1506` |
| `wdebrisc`, `wdebrisn` | `bdall->m_sois` | `src/Cohort.cpp:1509-1510` |
| `rawc`, `soma`, `sompr`, `somcr`, `orgn`, `avln` per layer | `bdall->m_sois` | `src/Cohort.cpp:1512-1518` |
| `prvltrfcnA[i][il]` | the queue `bdall->prvltrfcnque[il]` | `src/Cohort.cpp:1520-1525` |

The time step of each source is deliberate and stated in a comment: "'restart' from the last point, so be the daily for 'cd' and 'ed', but monthly for 'bd'" (`src/Cohort.cpp:1463-1464`). Physical state (snow, soil temperature and water) is saved from the daily members, which hold the last day simulated; carbon and nitrogen are saved from the monthly members, which hold the pools after the last monthly integration. Per-PFT fields are written only for PFTs with `cd.m_veg.vegcov[ip] > 0.0` (`src/Cohort.cpp:1399`).

## Indexing

### Plant functional types

A PFT is an index `ip` from 0 to `NUM_PFT - 1` into every per-PFT array. Each per-PFT module is told its own index once, at initialization: `vegenv[ip].ipft = ip; vegbgc[ip].ipft = ip;` (`src/Cohort.cpp:243-244`).

A PFT slot is active when its cover is above zero. The test `cd.m_veg.vegcov[ip] > 0.` guards the monthly operations (for example `src/Cohort.cpp:453`, `src/Cohort.cpp:704`, `src/Cohort.cpp:718`, `src/Cohort.cpp:858`) and the test `cd.d_veg.vegcov[ip] > 0.0` guards the daily ones (`src/Cohort.cpp:532`, `src/Cohort.cpp:667`). `vegcov` is declared as the vegetation coverage fraction (`include/states.h:33-34`). The daily copy `d_veg` is refreshed from the monthly `m_veg` at the start of every day (`src/CohortData.cpp:154-159`), which is why the begin-of-month resets, which run before the day loop, test `m_veg` instead; the comment at `src/Cohort.cpp:451-452` explains that `d_veg.vegcov` was found not yet initialized at that point.

Vascular and non-vascular PFTs are distinguished by `nonvascular[ip]`. The enumeration is `I_vascular = 0, I_sphagnum, I_feathermoss, I_other` (`include/cohortconst.h:11`), and the member's comment reads "vascular plant (0), sphagnum (1), feathermoss (2), lichen (3)" (`include/states.h:31-32`). The enumeration names value 3 `I_other` and the comment names it lichen; the code tests only `== 0`, `<= 0`, `> 0` and `!= I_vascular` (`src/Cohort.cpp:533`, `src/Cohort.cpp:899`, `src/Cohort.cpp:1271`, `src/Cohort.cpp:1297`).

### Plant compartments

A compartment is an index from 0 to `NUM_PFT_PART - 1 = 2`, with `I_leaf = 0`, `I_stem = 1` and `I_root = 2` (`include/cohortconst.h:7-9`). Inside a `BgcData` object, which already belongs to one PFT, a compartment array has one index: `bd[ip].m_vegs.c[i]` (`src/Cohort.cpp:793`).

Two-dimensional arrays in the parameter lookup and in the restart data put the compartment first and the PFT second: `chtlu->initvegc[i][ipft]` (`src/Vegetation_Bgc.cpp:120`) and `restartdata.vegc[i][ip]` (`src/Cohort.cpp:1416`). The same order, layer first and PFT second, holds for root fractions: `frootfrac[MAX_ROT_LAY][NUM_PFT]` in the vegetation dimension (`include/states.h:39`) and `frootfrac[MAX_SOI_LAY][NUM_PFT]` in the soil dimension (`include/states.h:182`).

### Soil layers

The soil arrays in the data containers have the fixed length `MAX_SOI_LAY = 22` (`include/layerconst.h:23`), and the number of layers in use is `cd.m_soil.numsl` (`include/states.h:159`). Index 0 is the top layer. Each layer has a type code in `cd.m_soil.type[il]`: 0 for moss, 1 for shallow organic, 2 for deep organic and 3 for mineral (`include/states.h:179-180`). Loops that should skip moss test `type[il] > 0` (`src/Cohort.cpp:950`).

The mineral layers are grouped into three zones by counting mineral layers from the top with a separate counter: zone a is mineral layers 0 to `MINEZONE[0] = 2`, zone b is 3 to `MINEZONE[1] = 6`, and zone c is 7 to `MINEZONE[2] = 14` (`include/layerconst.h:15`, `src/BgcData.cpp:359-372`). With the fixed thicknesses in `MINETHICK` (`include/layerconst.h:14`) the comment gives the zones as 0 to 0.3 m, 0.3 to 1.0 m, and below 1 m (`include/layerconst.h:17`).

The arrays in the containers are a flat copy of the linked list of layers held by `Ground`. `ground.retrieveSoilDimension(&cd.m_soil)` copies the layer geometry into `cd.m_soil` (`src/Cohort.cpp:915`, `src/Ground.cpp:1926`), and `soilbgc.assignCarbonBd2LayerMonthly()` and `soilbgc.assignCarbonLayer2BdMonthly()` copy carbon between `bdall` and the layers in the two directions (`src/Soil_Bgc.cpp:56`, `src/Soil_Bgc.cpp:81`). Any routine that changes the layer structure has to call these in the right order; the fire routine shows the pattern (`src/Cohort.cpp:806-824`).

### Root distribution on the soil layers

Each PFT's fine roots are given by the parameters as fractions in ten root layers of fixed thickness (`MAX_ROT_LAY`, `ROOTTHICK`, `include/layerconst.h:30-31`), held in `cd.m_veg.frootfrac[il][ip]`. `Cohort::getSoilFineRootFrac_Monthly` (`src/Cohort.cpp:928-977`) maps them onto the actual soil layers. For each active PFT it builds the cumulative root fraction over the ten root layers (`src/Cohort.cpp:936-941`), and for every non-moss soil layer computes the layer's top and bottom depth below the moss (`src/Cohort.cpp:951-952`) and calls `assignSoilLayerRootFrac`, which interpolates the cumulative profile linearly at the two depths and returns the difference, floored at zero (`src/Cohort.cpp:979-1034`). The result is stored in `cd.m_soil.frootfrac[il][ip]` (`src/Cohort.cpp:953-956`).

A comment inside the routine says that at this point the soil fine root fraction "ACTUALLY IS ROOT BIOMASS C distribution along soil profile" and that "the variable names are misleading" (`src/Cohort.cpp:944-948`). The code that would have multiplied the fraction by root carbon and renormalized it over PFTs is commented out (`src/Cohort.cpp:957-958`, `src/Cohort.cpp:966-976`), so in the pinned code the stored value is the interpolated fraction and no multiplication by root carbon takes place. The comment and the code disagree; the code stores a fraction.

The routine is called at initialization (`src/Cohort.cpp:297`), every month from `updateMonthly_DIMgrd` (`src/Cohort.cpp:917`), and after a fire (`src/Cohort.cpp:824`).

## Aggregation between the per-PFT and the pixel containers

Eight private routines move data between the two sets of containers (`include/Cohort.h:143-151`). They are the only place where per-PFT values become pixel values.

| Routine | Direction | What it does | Lines |
|---|---|---|---|
| `assignAtmEd2pfts_daily` | pixel to PFT | copies `d_atms`, `d_atmd` and `d_a2l` from `edall` to every active `ed[ip]` | `src/Cohort.cpp:1044-1052` |
| `getEd4allveg_daily` | PFT to pixel | zeroes the daily vegetation members of `edall` and adds the same members of every active `ed[ip]` | `src/Cohort.cpp:1095-1153` |
| `getSoilTransfactor4all_daily` | PFT to pixel | sums `d_soid.fbtran[il]` over active PFTs into `edall` | `src/Cohort.cpp:1074-1084` |
| `getEd4allgrnd_daily` | ground to pixel | copies the front depths and types from `ground` into `edall->d_sois` | `src/Cohort.cpp:1087-1092` |
| `assignGroundEd2pfts_daily` | pixel to PFT | copies the daily snow and soil states, diagnostics and fluxes, and the three frozen-period counters, from `edall` to every active `ed[ip]` | `src/Cohort.cpp:1055-1071` |
| `getEd4land_daily` | within each container | computes actual and potential evapotranspiration `d_l2a.eet` and `d_l2a.pet` as the sum of canopy evaporation, canopy sublimation, transpiration, snow sublimation and soil evaporation, for every active `ed[ip]` and for `edall` | `src/Cohort.cpp:1158-1180` |
| `getBd4allveg_monthly` | PFT to pixel | zeroes the monthly vegetation states and fluxes of `bdall` and adds those of every active `bd[ip]`; builds the carbon-weighted vertical distribution of root litterfall | `src/Cohort.cpp:1208-1343` |
| `assignSoilBd2pfts_monthly` | pixel to PFT | copies the monthly and yearly soil states, diagnostics and fluxes and the litter queue from `bdall` to every active `bd[ip]` | `src/Cohort.cpp:1183-1205` |

The comments above `getEd4allveg_daily`, `getSoilTransfactor4all_daily` and `getBd4allveg_monthly` describe the aggregation as weighted ("fpc weighted" at `src/Cohort.cpp:1073` and `src/Cohort.cpp:1094`, "vegfrac weighted" at `src/Cohort.cpp:1207`). The code in all three is an unweighted sum over active PFTs (`src/Cohort.cpp:1080`, `src/Cohort.cpp:1125-1150`, `src/Cohort.cpp:1260-1313`). The comment and the code disagree; the code adds without a weight. Whether the per-PFT values are already expressed per unit area of the pixel is decided in the routines that compute them, which belong to other topics.

`getBd4allveg_monthly` treats litterfall of non-vascular PFTs differently. Compartment and total litterfall are added to `bdall->m_v2soi.ltrfalc`, `ltrfaln`, `ltrfalcall` and `ltrfalnall` only for PFTs with `nonvascular == 0` (`src/Cohort.cpp:1271-1274`, `src/Cohort.cpp:1292-1295`), and for PFTs with `nonvascular > 0` the members `mossdeathc` and `mossdeathn` are added instead (`src/Cohort.cpp:1297-1302`); the comment says that for moss and lichen "litterfalling" means moss death (`src/Cohort.cpp:1220`, `src/Cohort.cpp:1298-1299`). The vertical distribution of root litterfall, `bdall->m_v2soi.rtlfalfrac[il]`, is each PFT's soil root fraction weighted by that PFT's root litterfall carbon `ltrfalc[I_root]` and normalized to sum to one, or set to zero when there is no root litterfall (`src/Cohort.cpp:1318-1342`).
