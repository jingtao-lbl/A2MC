**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the soil carbon and nitrogen topic: what `src/Soil_Bgc.cpp` and `include/Soil_Bgc.h` do, the pages of this topic, and every routine of `Soil_Bgc.cpp` in call order.
**Last verified:** 2026-11-18

# Soil carbon and nitrogen (`Soil_Bgc`)

## What this topic covers

The class `Soil_Bgc` computes the monthly change of soil carbon and nitrogen for one community (one pixel, all plant functional types together). Its own header comment states the purpose as "Calculating Soil C and N changes" (src/Soil_Bgc.cpp:4) and that the calculation "is for ONE community with multple PFT" (src/Soil_Bgc.cpp:17).

The state it advances is, for every soil layer, four carbon pools and two nitrogen pools, plus one pair of surface wood debris pools:

- `rawc`, `soma`, `sompr`, `somcr`: raw litter carbon, active soil organic matter carbon, physically resistant carbon, chemically resistant carbon, each an array over `MAX_SOI_LAY` layers. The comments naming them are at src/Soil_Bgc.cpp:601-604.
- `orgn`, `avln`: organic nitrogen and available (inorganic) nitrogen per layer (src/Soil_Bgc.cpp:226-227).
- `wdebrisc`, `wdebrisn`: wood debris carbon and nitrogen at the ground surface, a single value each, not per layer (src/Soil_Bgc.cpp:241-242).

`MAX_SOI_LAY` is 22: one moss layer, three shallow organic, three deep organic and fifteen mineral layers (include/layerconst.h:6, include/layerconst.h:8-9, include/layerconst.h:13, include/layerconst.h:23).

The class does not integrate these pools itself. It supplies derivatives (`deltac`, `deltan`, `deltastate`) to the adaptive integrator in `src/Integrator.cpp`, which calls them repeatedly within a month (src/Integrator.cpp:529-542). `Soil_Bgc` therefore holds two work structures: `tmp_sois`, "the previous soistate_bgc", which the integrator fills with the trial state, and `del_sois`, "the change of soistate_bgc", which `Soil_Bgc` fills with the rate of change (include/Soil_Bgc.h:28-29).

Parameters reach the class in two structures: `calpar` (type `soipar_cal`: `micbnup`, `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr`) and `bgcpar` (type `soipar_bgc`: everything read from `parameters/cmt_bgcsoil.txt` except the five initial-condition values) (include/Soil_Bgc.h:37-38, src/Soil_Bgc.cpp:385-403). The file reader in `src/CohortLookup.cpp` belongs to another topic of this wiki; this topic documents what the equations do with the values.

## Pages of this topic

| Page | What it answers |
|---|---|
| [index.md](index.md) | This page: scope, the routine list in call order, the things in the source that surprise a reader. |
| [soil_carbon_pools_and_decomposition.md](soil_carbon_pools_and_decomposition.md) | The four carbon pools, the decomposition equation of each, the temperature and moisture modifiers, heterotrophic respiration, the transfer fractions, wood debris, and how vascular litter and moss litter enter the soil. |
| [soil_nitrogen.md](soil_nitrogen.md) | Organic and available nitrogen per layer, immobilization and net mineralization (`micbnup`), nitrogen inputs and losses, the supply to plant uptake, and what the `nfeed`, `avlnflg` and `baseline` switches change. |
| [layers_and_vertical_distribution.md](layers_and_vertical_distribution.md) | Layer types and horizons, the initial distribution of carbon and nitrogen over layers, the movement of carbon from the shallow to the deep organic horizon and from the deep horizon to the mineral soil, and how SHLWC, DEEPC, MINEC, AVLN and ORGN are summed. |
| [parameters_to_outputs.md](parameters_to_outputs.md) | A table from each soil parameter to the flux or pool it controls and the output variable that carries it, with the direction of the effect where the equation fixes it. |

## Who calls `Soil_Bgc`

One `Soil_Bgc` object, `soilbgc`, is a member of each `Cohort` (include/Cohort.h:77). The cohort wires it to its data (src/Cohort.cpp:182-187), hands it to the integrator (src/Cohort.cpp:206), and drives it once per month in this order (src/Cohort.cpp:742-747):

1. `soilbgc.prepareIntegration(md->get_nfeed(), md->get_avlnflg(), md->get_baseline())`
2. `soilbgc.clear_del_structs()`
3. `solintegrator.updateMonthlySbgc(MAX_SOI_LAY)`
4. `soilbgc.afterIntegration()`
5. `bdall->soil_endOfMonth(currmind)`

Step 3 is where the equations run. `Integrator::updateMonthlySbgc` copies the pools from the monthly data structure `bd->m_sois` into the integrator's state vector, calls `adapt`, and copies pools and fluxes back (src/Integrator.cpp:212-231). Each evaluation of the derivative inside `adapt` runs `ssl->deltac()`, `ssl->deltan()`, `ssl->deltastate()` in that order (src/Integrator.cpp:535-538). Step 5 is in `src/BgcData.cpp`, not in `Soil_Bgc`; it sums the layer values into the horizon and profile totals that the outputs are written from (src/BgcData.cpp:281-334).

The soil routine runs after the vegetation routine of the same month, so the litterfall and root nitrogen extraction it reads are this month's values, already aggregated over the plant functional types (src/Cohort.cpp:732-733, src/Cohort.cpp:742).

## Routines of `src/Soil_Bgc.cpp` in call order

### Construction and wiring (once per cohort)

| Routine | Lines | What it does |
|---|---|---|
| `Soil_Bgc::Soil_Bgc()` | src/Soil_Bgc.cpp:32-46 | Sets the three switches to false and the scalar members and the `ltrflc`, `ltrfln`, `rtnextract` arrays to `UIN_D`. |
| `setGround`, `setCohortLookup`, `setCohortData`, `setEnvData`, `setBgcData`, `setFirData` | src/Soil_Bgc.cpp:1151-1173 | Store the pointers `ground`, `chtlu`, `cd`, `ed`, `bd`, `fd`. Called at src/Cohort.cpp:182-187. |

### Initialization (once per run, or on restart)

| Routine | Lines | What it does |
|---|---|---|
| `initializeParameter()` | src/Soil_Bgc.cpp:383-419 | Copies the calibrated and soil parameters from `chtlu` into `calpar` and `bgcpar`, sets the four equilibrium pool fractions `eqrawc`, `eqsoma`, `eqsompr`, `eqsomcr` from hard-coded constants, and computes `decay` from `propftos`. Called at src/Cohort.cpp:259, and again by the calibration controller after it reloads the parameter file (src/CalController.cpp:624). |
| `initializeState()` | src/Soil_Bgc.cpp:284-331 | Reads `initshlwc`, `initdeepc`, `initminec`, builds the layer carbon pools, zeroes wood debris carbon, and distributes `initsoln` and `initavln` over layers in proportion to layer carbon. Called at src/Cohort.cpp:300. |
| `initSoilCarbon(shlwc, deepc, minec)` | src/Soil_Bgc.cpp:421-437 | Zeroes all layer carbon, calls the two routines below, and raises `initminec` to 0.10 if it is smaller. |
| `initOslayerCarbon(shlwc, deepc)` | src/Soil_Bgc.cpp:440-539 | Gives each organic layer a share of carbon from a power function of depth within its horizon, then rescales each horizon to the requested total. |
| `initMslayerCarbon(minec)` | src/Soil_Bgc.cpp:541-597 | The same for mineral layers, within the top 2 m, rescaled to `initminec`. |
| `assignCarbonLayer2BdMonthly()` | src/Soil_Bgc.cpp:81-106 | Copies the four carbon pools from the `Ground` layer objects into `bd->m_sois` and zeroes the entries below the last soil layer. |
| `set_state_from_restartdata(rdata)` | src/Soil_Bgc.cpp:333-381 | The alternative to `initializeState`: loads pools from restart data, replacing negative values with 0, reloads the litter C:N history and wood debris, then calls `assignCarbonBd2LayerMonthly`. Called at src/Cohort.cpp:1358. |

### Every month, before the integration

| Routine | Lines | What it does |
|---|---|---|
| `prepareIntegration(nfeed, avlnflg, baseline)` | src/Soil_Bgc.cpp:108-213 | Stores the three switches; distributes this month's litterfall and moss death over layers into `ltrflc[]` and `ltrfln[]` and records the litter C:N ratio per layer; calls `updateKdyrly4all`; and, when `nfeed` is on, copies the root nitrogen extraction per layer, computes the moisture factor `knmoist`, sums liquid water and available nitrogen above the drainage depth, and sets the organic nitrogen input from fire redeposition. Finally copies the dead-standing-to-debris fluxes. |
| `updateKdyrly4all()` | src/Soil_Bgc.cpp:1095-1132 | Sets the per-layer decomposition rate constants `bgcpar.kdrawc[]`, `kdsoma[]`, `kdsompr[]`, `kdsomcr[]` from the calibrated `kdc*` values, adjusted by litter C:N when `nfeed` is on. |
| `getKdyrly(yrltrcn, lcclnc, kdc)` | src/Soil_Bgc.cpp:1134-1139 | The C:N adjustment itself. |
| `getKnsoilmoist(vsm)` | src/Soil_Bgc.cpp:1141-1149 | The cube of the liquid saturation, used for immobilization and for plant uptake. |
| `clear_del_structs()` | src/Soil_Bgc.cpp:239-282 | Zeroes every `del_` structure. Called once per month (src/Cohort.cpp:744), not once per derivative evaluation. |

### Every derivative evaluation inside the integrator

| Routine | Lines | What it does |
|---|---|---|
| `deltac()` | src/Soil_Bgc.cpp:600-673 | Per layer: the moisture and temperature modifiers, then the respiration flux of each of the four carbon pools. Then the respiration of surface wood debris. |
| `getRhmoist(vsm, moistmin, moistmax, moistopt)` | src/Soil_Bgc.cpp:1037-1049 | The moisture modifier of decomposition. |
| `getRhq10(tsoil)` | src/Soil_Bgc.cpp:1051-1055 | The temperature modifier of decomposition. |
| `deltan()` | src/Soil_Bgc.cpp:676-766 | Only when `nfeed` is on. Per layer: the immobilization factor and net mineralization. Then the available nitrogen loss (leaching and runoff when `avlnflg` is on, a budget closure otherwise) and the `baseline` branch. |
| `getNimmob(soilh2o, soilorgc, soilorgn, availn, ksoil, kn2)` | src/Soil_Bgc.cpp:1057-1072 | A saturating function of the available nitrogen concentration. |
| `getNetmin(nimmob, soilorgc, soilorgn, rh, tcnsoil, decay, nup, soilts)` | src/Soil_Bgc.cpp:1074-1093 | Net nitrogen mineralization of one layer. |
| `deltastate()` | src/Soil_Bgc.cpp:768-1035 | Turns fluxes into pool derivatives: (I) litter input, respiration and the formation of new organic matter in each non-moss layer; wood debris; (II) the downward movement of carbon between horizons; then, when `nfeed` is on, the organic and available nitrogen derivatives and wood debris nitrogen. |

### Every month, after the integration

| Routine | Lines | What it does |
|---|---|---|
| `afterIntegration()` | src/Soil_Bgc.cpp:215-237 | Copies the integrated pools from `bd->m_sois` back to the `Ground` layer objects and recomputes the per-layer total `bd->m_soid.tsomc[]`. |

### On demand, when the layer structure changes

| Routine | Lines | What it does |
|---|---|---|
| `assignCarbonBd2LayerMonthly()` | src/Soil_Bgc.cpp:56-76 | Copies the four carbon pools from `bd->m_sois` to the layer objects, and `shlwc`, `deepc` to `ground->organic`. Called after a burn (src/Cohort.cpp:806) and at the start of the dynamic soil layer step (src/Cohort.cpp:884). |
| `assignCarbonLayer2BdMonthly()` | src/Soil_Bgc.cpp:81-106 | The reverse copy, after the layers were adjusted by a burn (src/Cohort.cpp:812) or re-divided (src/Cohort.cpp:911). |

### Switch accessors

| Routine | Lines | What it does |
|---|---|---|
| `set_nfeed`, `get_nfeed` | src/Soil_Bgc.cpp:1175-1182 | Set and return `nfeed`. |
| `set_avlnflg`, `get_avlnflg` | src/Soil_Bgc.cpp:1184-1191 | Set and return `avlnflg`. |
| `set_baseline`, `get_baseline` | src/Soil_Bgc.cpp:1193-1200 | Set and return `baseline`. |

## Data structures the class reads and writes

| Structure | Declared at | Role here |
|---|---|---|
| `bd->m_sois` (`soistate_bgc`) | include/BgcData.h:31, used at src/Integrator.cpp:247-256 | The monthly soil state: `rawc[]`, `soma[]`, `sompr[]`, `somcr[]`, `orgn[]`, `avln[]`, `wdebrisc`, `wdebrisn`. |
| `bd->m_soid` (`soidiag_bgc`) | include/diagnostics.h:207-231 | Diagnostics: `knmoist[]`, `rhmoist[]`, `rhq10[]`, `ltrfcn[]`, `tsomc[]`, and the sums `shlwc`, `deepc`, `mineac`, `minebc`, `minecc`, `rawcsum`, `somasum`, `somprsum`, `somcrsum`, `orgnsum`, `avlnsum`. |
| `bd->m_soi2a` (`soi2atm_bgc`) | include/fluxes.h:238-247 | Respiration per pool per layer, their sums, `rhsom`, and `rhwdeb`. |
| `bd->m_soi2soi` (`soi2soi_bgc`) | include/fluxes.h:281-282 | `netnmin[]`, `nimmob[]` and their sums. |
| `bd->m_soi2l` (`soi2lnd_bgc`) | include/fluxes.h:216-223 | `avlnlost`, `orgnlost`, `doclost`. |
| `bd->m_a2soi` (`atm2soi_bgc`) | include/fluxes.h:273-277 | `orgninput`, `avlninput`, `orgcinput`. |
| `bd->m_v2soi` (`veg2soi_bgc`) | include/fluxes.h:135-150 | Inputs from vegetation: `ltrfalc[]`, `ltrfalcall`, `ltrfaln[]`, `ltrfalnall`, `mossdeathc`, `mossdeathn`, `rtlfalfrac[]`, `d2wdebrisc`, `d2wdebrisn`. |
| `bd->m_soi2v.nextract[]` | include/fluxes.h:171 | Root nitrogen extraction per layer, computed by the vegetation routine. |
| `ed->m_sois.ts[]`, `ed->m_sois.liq[]`, `ed->m_soid.sws[]`, `ed->m_sois.draindepth`, `ed->m_soi2l.qdrain`, `ed->m_soi2l.qover` | used at src/Soil_Bgc.cpp:609, 692, 614, 187, 717, 722 | The physical drivers: layer temperature, liquid water, liquid saturation, drainage depth, drainage and surface runoff. |
| `cd->m_soil.type[]`, `z[]`, `dz[]`, `numsl`, `deepthick`, `frootfrac[][]` | used at src/Soil_Bgc.cpp:140, 187, 129, 819, 310 | The layer structure. |

## Things in the source a reader would not expect

Each of these is documented on the page named, with the lines that show it.

1. **`avlninput` is never assigned.** The atmospheric input of available nitrogen, `bd->m_a2soi.avlninput`, is read in four places of `Soil_Bgc.cpp` (src/Soil_Bgc.cpp:726, 734, 742, 996) and written to the `NINPUT` output (src/Runner.cpp:3514), but a `git grep` for `avlninput` over `src` and `include` finds no statement that gives the monthly value anything other than its constructor default `UIN_D` (include/fluxes.h:277), and `UIN_D` is `0.0` (include/errorcode.h:41). See [soil_nitrogen.md](soil_nitrogen.md).
2. **The `baseline` branch computes numbers that do not reach the pools.** It fills `del_a2soi.orgninput` and `del_soi2l.orgnlost` (src/Soil_Bgc.cpp:751-763), but `del_a2soi` is read nowhere else in the source, and the code that would subtract `orgnlost` from the organic nitrogen pool is commented out (src/Soil_Bgc.cpp:970-990). See [soil_nitrogen.md](soil_nitrogen.md).
3. **`nimmob` is a dimensionless saturating factor, yet it is integrated and written as a flux.** See [soil_nitrogen.md](soil_nitrogen.md).
4. **Three constants that act like parameters are hard-coded in `deltastate`:** `s2dfraction = 1.0`, `xtopdlthick = min(0.10, deepthick)` and `xtopmlthick = 0.20` (src/Soil_Bgc.cpp:817-820). So are the exponent `-0.784` of the litter C:N adjustment (src/Soil_Bgc.cpp:1137), the exponent 3 of the moisture factor (src/Soil_Bgc.cpp:1145), the three coefficients of `decay` (src/Soil_Bgc.cpp:416-418) and the four Jenkinson and Rayner pool sizes used for initialization (src/Soil_Bgc.cpp:410-413).
5. **Comments that disagree with the code:** "all structs are value initialized to -77777" (src/Soil_Bgc.cpp:38) against `UIN_D = 0.0` (include/errorcode.h:41); "set moistlim always 1" (src/Soil_Bgc.cpp:1040) above a function that computes a moisture response; the header comment of `baseline`, which repeats the comment of `avlnflg` word for word (include/Soil_Bgc.h:82-86).
6. **Members declared and never used in an equation:** `kdshlw`, `kddeep` and `nup` (include/Soil_Bgc.h:97-100) appear in `Soil_Bgc.cpp` only in the constructor's initializer list (src/Soil_Bgc.cpp:34-35); the `nup` at src/Soil_Bgc.cpp:1077 is a function argument of the same name, bound to `calpar.micbnup` at src/Soil_Bgc.cpp:699. The members `mossdeathc` and `mossdeathn` are assigned (src/Soil_Bgc.cpp:116-117) and not read again; the litter code reads `bd->m_v2soi.mossdeathc` directly (src/Soil_Bgc.cpp:144).
7. **There is no NetCDF output named `RH`.** Heterotrophic respiration of soil organic matter is `RHSOM` (config/output_spec.csv:76, src/Runner.cpp:4559); `RH` is a key of the calibration JSON written from the same variable (src/Runner.cpp:504, src/Runner.cpp:747).

## The three switches at a glance

The switches are per-stage settings of the configuration file, held by `ModelData` (src/ModelData.cpp:47-49) and passed to `prepareIntegration` every month (src/Cohort.cpp:742-743). The detail is in [soil_nitrogen.md](soil_nitrogen.md).

| Switch | Off | On |
|---|---|---|
| `nfeed` | Carbon only. The nitrogen derivatives stay at the zero set by `clear_del_structs` (src/Soil_Bgc.cpp:271-272), and the decomposition rate constants are the calibrated values unchanged (src/Soil_Bgc.cpp:1104). | `deltan` runs (src/Soil_Bgc.cpp:677), the nitrogen pools change (src/Soil_Bgc.cpp:959-1034), and the rate constants are adjusted by litter C:N (src/Soil_Bgc.cpp:1113-1117). |
| `avlnflg` | Available nitrogen loss is the closure of the budget (src/Soil_Bgc.cpp:742-743). | Available nitrogen loss is leaching with drainage plus loss with surface runoff, scaled by `fnloss` (src/Soil_Bgc.cpp:712-739). |
| `baseline` | Organic nitrogen loss is zero (src/Soil_Bgc.cpp:746-748). | A loss or input that would bring the profile to the C:N ratio `nmincnsoil` is computed (src/Soil_Bgc.cpp:749-764); only the loss is carried forward, and neither changes the pool. |

`avlnflg` and `baseline` are read only inside the `nfeed` block (src/Soil_Bgc.cpp:677, src/Soil_Bgc.cpp:765).

## Conventions used on these pages

- Line numbers are those of commit a0d37bcb. A citation such as (src/Soil_Bgc.cpp:800) is relative to the root of the source checkout.
- An equation is a transcription of the cited line or lines, with the code's variable names kept where a symbol would hide them. $RH_\Sigma$ is the sum of the four respiration fluxes of one layer (src/Soil_Bgc.cpp:791-794) and $s$ is `som2co2` (src/Soil_Bgc.cpp:780).
- "Derivative" means the value `Soil_Bgc` writes into a `del_` structure for the integrator (include/Soil_Bgc.h:29-35); the integrator decides the step (src/Integrator.cpp:529-542).
- Where a comment in the source and the code disagree, both are quoted and the page says which the code does.
- Statements that something is absent rest on a `git grep` of the tracked `src` and `include` files at this commit, named where the statement is made.
