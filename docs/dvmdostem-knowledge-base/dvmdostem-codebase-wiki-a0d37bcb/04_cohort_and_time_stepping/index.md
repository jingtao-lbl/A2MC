**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the cohort and time stepping topic: the `Cohort` object that holds one pixel, the order in which it is stepped through days, months and years, the adaptive integrator of the carbon and nitrogen pools, and the data containers (`CohortData`, `EnvData`, `BgcData`) with their naming convention and accumulation rules.
**Last verified:** 2026-11-18

# Cohort and time stepping

## What this topic covers

A DVM-DOS-TEM simulation of one pixel is one `Cohort` object. The cohort owns every process module of the pixel (vegetation, ground, snow, soil, fire), one environmental and one biogeochemical module per plant functional type (PFT), the data containers that those modules read and write, and two kinds of integrator (`include/Cohort.h:61-93`, `include/Cohort.h:122-123`). The whole model advances through a single public routine, `Cohort::updateMonthly` (`src/Cohort.cpp:363`), which `Runner::run_years` calls twelve times per simulated year (`src/Runner.cpp:96-99`). Daily steps, monthly steps and yearly steps are all nested inside that one call: the daily loop is inside the environmental module (`src/Cohort.cpp:480`), and the yearly operations are branches on the month index being 0 or 11 (for example `src/Cohort.cpp:371`, `src/Cohort.cpp:417`).

This topic documents that machinery, not the science inside each module. The equations of photosynthesis, respiration, decomposition, soil temperature and fire belong to the other topics of this wiki; here each of them appears as a named call with its position in the sequence.

The files owned by this topic are `src/Cohort.cpp` (1,527 lines) and `include/Cohort.h` (154 lines), `src/Integrator.cpp` (951 lines) and `include/Integrator.h` (185 lines), `src/CohortData.cpp` (250 lines) and `include/CohortData.h` (85 lines), `src/EnvData.cpp` (968 lines) and `include/EnvData.h` (164 lines), `src/EnvDataDly.cpp` (12 lines) and `include/EnvDataDly.h` (48 lines), and `src/BgcData.cpp` (437 lines) with `include/BgcData.h` (81 lines). The struct types that the containers are built from are declared in `include/states.h`, `include/fluxes.h` and `include/diagnostics.h`, and the array sizes in `include/cohortconst.h`, `include/layerconst.h`, `include/timeconst.h` and `include/temconst.h`.

## Pages

| Page | What it answers |
|---|---|
| [cohort_structure_and_initialization.md](cohort_structure_and_initialization.md) | What a `Cohort` owns, how its internal pointers are wired, how its state is initialized from the parameter lookup (`CohortLookup`) and from the restart data, and how plant functional types, compartments and soil layers are indexed. |
| [time_step_order.md](time_step_order.md) | The exact order of operations within a year, within a month and within a day, as a numbered sequence with the routine and `file:line` of each step, and which steps each module switch (`env`, `bgc`, `nfeed`, `avlnflg`, `baseline`, `dsb`, `dsl`, `dyn_lai`) removes. |
| [integrator.md](integrator.md) | The state vector of the carbon and nitrogen integration (which pools and fluxes, in what order), the Runge-Kutta-Fehlberg method, its step-size control and tolerance, what happens when it does not converge, and how vegetation and soil are integrated separately. |
| [data_containers_and_accumulation.md](data_containers_and_accumulation.md) | The `EnvData`, `BgcData` and `CohortData` structures, the naming convention of their members (the `d_`, `m_`, `y_` prefixes; the `s`, `d` suffixes; the `a2v`, `v2a`, `v2soi`, `soi2a` flux groups), and how daily values become monthly ones and monthly values become yearly ones. Read this page first if a member name such as `bdall->m_soi2a.rhsom` in another topic is unclear. |

## The five facts a reader of any other topic needs

1. **One pixel is one `Cohort`; one `Cohort` is stepped one month at a time.** `Runner::run_years` loops over years and months and calls `cohort.updateMonthly(iy, im, DINM[im], stage)` (`src/Runner.cpp:59`, `src/Runner.cpp:96-99`). `DINM` is the fixed table of days per month with 28 days in February (`include/timeconst.h:6`), so a model year always has 365 days (`include/timeconst.h:4`).

2. **Environmental processes run daily, biogeochemistry runs monthly.** The day loop is `for(int id = 0; id < dinmcurr; id++)` inside `Cohort::updateMonthly_Env` (`src/Cohort.cpp:480`). Carbon and nitrogen are integrated once per month in `Cohort::updateMonthly_Bgc` (`src/Cohort.cpp:699`), after the month's daily loop has finished, so the biogeochemistry sees monthly means and sums of the environment.

3. **There are two sets of data containers.** Each PFT has its own `EnvData ed[NUM_PFT]` and `BgcData bd[NUM_PFT]`, and the pixel has one aggregated `EnvData * edall` and one `BgcData * bdall` (`include/Cohort.h:82-85`). The file header says so directly: "There are two sets of 'ed', 'bd': one set is for 'vegetation' with multiple PFTs; and another set is the integrated for all. These two is not same for PFTs, but same for 'ground'" (`src/Cohort.cpp:12-14`). Soil pools exist once, in `bdall`, and are copied to every PFT's `bd` (`src/Cohort.cpp:1183-1205`).

4. **A member name encodes its time step and its kind.** `m_vegs.c[I_leaf]` is the monthly (`m_`) vegetation (`veg`) state (`s`) of carbon in the leaf compartment; `y_a2v.gppall` is the yearly (`y_`) atmosphere-to-vegetation (`a2v`) flux of gross primary production summed over compartments. The comments that define this convention are at `include/EnvData.h:29-47` and `include/CohortData.h:49-51`. Fluxes are summed to yearly values, pools are taken as the December value, and diagnostics are averaged (`src/BgcData.cpp:74-147`).

5. **Vegetation and soil are integrated separately, vegetation first.** Each PFT has its own `Integrator` and the soil has one (`include/Cohort.h:122-123`). Within a month every PFT's vegetation pools are integrated, then the results are summed into `bdall`, then the soil pools are integrated (`src/Cohort.cpp:717-746`). The integrator's own header comment gives the reason: "vegetation, soil are integrated separately, because vegetation may have multple PFTs, but all of which share ONE soil" (`src/Integrator.cpp:9-11`).

## Observations about the source that this topic records

These are facts of the pinned code that a reader would not expect from the names alone. Each is documented with its evidence on the page named.

| Observation | Where documented |
|---|---|
| The error test of the integrator returns `index + 1` for the failing variable, and `ACCEPT` is 1, so a tolerance failure of the variable with index 0 (leaf carbon for vegetation, raw carbon of soil layer 0 for soil) is returned as acceptance (`src/Integrator.cpp:53-54`, `src/Integrator.cpp:734`, `src/Integrator.cpp:853`). | [integrator.md](integrator.md) |
| Non-convergence of the integrator is silent: the flag `blackhol` is set and never read, and the return value of `adapt` is discarded (`src/Integrator.cpp:206`, `src/Integrator.cpp:227`, `src/Integrator.cpp:322`). | [integrator.md](integrator.md) |
| The integrator works in single precision (`float y[NUMEQ]`, `include/Integrator.h:149`) while the containers hold `double`. | [integrator.md](integrator.md) |
| `BgcData::soil_updatePools` is called twice per month when the biogeochemistry module is on, so the litter carbon-to-nitrogen queue receives two entries per month (`src/BgcData.cpp:286`, `src/Cohort.cpp:415`, `src/BgcData.cpp:394-401`). | [data_containers_and_accumulation.md](data_containers_and_accumulation.md) |
| `m_soid.tbotrock` is accumulated every day but is not reset at the start of a month (`src/EnvData.cpp:556`, `src/EnvData.cpp:272-347`). | [data_containers_and_accumulation.md](data_containers_and_accumulation.md) |
| The driving air temperature `tdrv` that selects the summer or winter n-factor is read before it is assigned on the first day of every month (`src/Cohort.cpp:478`, `src/Cohort.cpp:503`, `src/Cohort.cpp:620`). | [time_step_order.md](time_step_order.md) |
| The year-end adjustment of the vegetation carbon-to-nitrogen ratio reads the yearly evapotranspiration and carbon dioxide of PFT 0 for every PFT (`src/Cohort.cpp:725`). | [time_step_order.md](time_step_order.md) |
| `EnvDataDly` is declared and compiled but no other file of `src/` or `include/` uses it. | [data_containers_and_accumulation.md](data_containers_and_accumulation.md) |
| "Uninitialized" members are zero, not a flag value: `UIN_D = 0.0` and `UIN_I = 0` (`include/errorcode.h:39-41`). | [data_containers_and_accumulation.md](data_containers_and_accumulation.md) |

## Constants used throughout this topic

| Constant | Value | Meaning | Source |
|---|---|---|---|
| `NUM_PFT` | 10 | maximum number of plant functional types in a community | `include/cohortconst.h:5` |
| `NUM_PFT_PART` | 3 | number of plant compartments | `include/cohortconst.h:7` |
| `I_leaf`, `I_stem`, `I_root` | 0, 1, 2 | compartment indices | `include/cohortconst.h:9` |
| `MAX_SOI_LAY` | 22 (1 + 3 + 3 + 15) | maximum number of soil layers: moss, shallow organic, deep organic, mineral | `include/layerconst.h:6-13`, `include/layerconst.h:23` |
| `MAX_SNW_LAY` | 6 | maximum number of snow layers | `include/layerconst.h:4` |
| `MAX_ROC_LAY` | 5 | number of rock layers below the soil | `include/layerconst.h:19` |
| `MAX_ROT_LAY` | 10 | number of fine root layers of a PFT, each 0.1 thick (`ROOTTHICK`) | `include/layerconst.h:30-31` |
| `MAX_NUM_FNT` | 10 | maximum number of freezing and thawing fronts | `include/layerconst.h:28` |
| `MINEZONE` | {2, 6, 14} | last mineral layer index of the three mineral zones a, b and c | `include/layerconst.h:15` |
| `DINY`, `MINY` | 365, 12 | days and months in a model year | `include/timeconst.h:4-5` |
| `NUMEQ_VEG`, `NUMEQ_SOI` | 44, 270 | length of the vegetation and soil integration vectors (computed from `include/temconst.h:13-36`) | `include/temconst.h:35-36` |

The comment beside `ROOTTHICK` does not give a unit; the neighbouring constants `MINSLWTHICK` and `MINDEPTHICK` are commented "(meter)" (`include/layerconst.h:33-36`).
