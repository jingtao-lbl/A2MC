**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Overview and run control: topic map (build and program flow, grid limits and COMMON blocks, weather to hourly drivers, hourly and daily state reset, canopy radiation and management events, mass balance and diagnostics)
**Last verified:** 2026-11-27

# 01 Overview and run control

ecosys (github.com/jinyun1tang/ECOSYS, commit `8e15619314a09668ccac0b515783b023cdb6dab6`, `git describe` `v1.1-9-g8e15619`) is a Fortran 77, fixed-form, COMMON-block model of soil, plant and atmosphere processes on a grid of columns `NHW..NHE` and rows `NVN..NVS`. This section documents how a run is driven: what is built, how the runscript's scenes become calls of `SOIL`, the fixed order of the routines called every hour and every day, the shared state they communicate through, how weather becomes hourly drivers, what is reset each hour and day, and how the model checks and reports its own conservation. All paths are relative to the ecosys source root, and every line number refers to this commit.

## Pages in this section

| Page | What it covers |
|---|---|
| [program_flow_and_time_stepping.md](program_flow_and_time_stepping.md) | the build targets; `PROGRAM main` and its block, scenario, repeat and scene loops; the order, condition and role of every routine `SOIL` calls per scene, per day and per hour; the day counter and its only year rollover; when soil and plant state is rebuilt between scenes and why a spin-up can recycle weather years; every place a run stops |
| [grid_dimensions_and_common_blocks.md](grid_dimensions_and_common_blocks.md) | `parameters.h` (`JX`, `JY`, `JZ`, `JH`, `JV`, `JD`, `JP`, `JC`, `JS`) and the literal inner dimensions; the face-indexed flux convention (direction index, where the east, south and bottom faces are stored, the edge handling); a catalogue of all 53 COMMON headers by subsystem |
| [weather_to_hourly_drivers.md](weather_to_hourly_drivers.md) | day length and solar elevation; daily-to-hourly interpolation of radiation, temperature, humidity, wind and precipitation; hourly pass-through; the direct, diffuse, PAR and longwave partition; rain versus snow; irrigation; climate-change modifiers and thermal acclimation; atmospheric gas concentrations; why every cell of a transect sees the same weather |
| [hourly_soil_state_reset.md](hourly_soil_state_reset.md) | the layout of `hour1.f`; which accumulators restart every hour, every day and every year; the face-flux reset; soil properties recomputed only after a disturbance, with the pedotransfer estimates; erosion and runoff-roughness parameters; per-layer concentrations, diffusivities, solubilities and water potentials; active-layer and water-table depth; surface residue |
| [canopy_radiation_and_management_events.md](canopy_radiation_and_management_events.md) | canopy layering; the multilayer direct and diffuse SW and PAR model and how the plant-type optical properties enter it; ground albedo; radiation fractions, roughness and boundary-layer resistance; canopy interception; fertilizer, residue, manure and inhibitor events at solar noon; tillage mixing fraction and automatic irrigation in `day.f` |
| [mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md) | the seven daily balances of `exec.f`, what they include and exclude, the baseline reset, the threshold and units; `logfile1`, `logfile2`, `logfile3` formats and a reference pattern from the sample run; `VISUAL`; routines compiled but never called (`WRDIAG`, `ENDRUN`, `SPLITC`); console messages |

## The run in one table

| Level | Loop or call | Citation |
|---|---|---|
| program | read runscript header and blocks; loop blocks `NTX`, scenarios `NEX`, repeats `NT`, scenes `NE`; `CALL SOIL` per scene | `f77src/ecosys_driver/main.f:48-112` |
| scene | `READI` (first scene), `READS`, `FOUTS`, `STARTS` and `ROUTS` (if not continuing), `ROUTQ`, `READQ`, `FOUTP`, `STARTQ` and `ROUTP` (if not continuing), `STARTE` | `f77src/ecosys_driver/soil.f:21-85` |
| day | `DAY`, then 24 hours, then checkpoints `WOUTS`, `WOUTP`, `WOUTQ`, daily output `OUTSD`, `OUTPD`, then `EXEC` | `f77src/ecosys_driver/soil.f:89-222` |
| hour | `WTHR`, `HOUR1`, `WATSUB`, `NITRO`, `HFUNC`, `UPTAKE`, `GROSUB`, `EXTRACT`, `SOLUTE`, `TRNSFR`, `TRNSFRS`, `EROSION`, `REDIST`, hourly output `OUTSH`, `OUTPH`, `VISUAL` | `f77src/ecosys_driver/soil.f:102-187` |
| scene end | `SPLIT` | `f77src/ecosys_driver/soil.f:229` |

The process routines the hour loop calls are documented in the other sections of this wiki: soil water and energy ([../03_soil_water_and_energy/index.md](../03_soil_water_and_energy/index.md)), gas and solute transport ([../04_gas_and_solute_transport/index.md](../04_gas_and_solute_transport/index.md)), salt transport and erosion ([../05_salt_transport_and_erosion/index.md](../05_salt_transport_and_erosion/index.md)), soil biology ([../07_soil_biology/index.md](../07_soil_biology/index.md)), soil chemistry ([../08_soil_chemistry/index.md](../08_soil_chemistry/index.md)), plant growth ([../09a_plant_growth_phenology_and_carbon/index.md](../09a_plant_growth_phenology_and_carbon/index.md), [../09b_plant_growth_nutrients_roots_and_turnover/index.md](../09b_plant_growth_nutrients_roots_and_turnover/index.md)), plant exchange ([../10_plant_exchange/index.md](../10_plant_exchange/index.md)); inputs and initialization ([../02_inputs_and_initialization/index.md](../02_inputs_and_initialization/index.md)); outputs and checkpoints ([../11_outputs_and_checkpoints/index.md](../11_outputs_and_checkpoints/index.md)).

## For a multi-cell transect

- All cells get the same weather each hour; they differ through slope and aspect at the ground, their own soil, plant and management inputs, cell area, and lateral exchange ([weather_to_hourly_drivers.md](weather_to_hourly_drivers.md), [canopy_radiation_and_management_events.md](canopy_radiation_and_management_events.md)).
- Lateral exchange happens only inside `WATSUB`, `TRNSFR`, `TRNSFRS`, `EROSION` and `REDIST`, through flux arrays indexed by the receiving face; the face across the east or south edge of the grid is stored at `NHE+1` or `NVS+1` and cleared each hour by `HOUR1` (`f77src/ecosys_core/hour1.f:176-178`, [grid_dimensions_and_common_blocks.md](grid_dimensions_and_common_blocks.md)).
- The conservation check is for the grid as a whole, per square metre of grid; transfers between interior cells cancel in it ([mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md)).

## Source surprises (details on the linked pages)

1. **Runoff roughness `ZM` is assigned only for `IERSNG` 2 or 3**, inside the erosion-parameter block of `HOUR1` (`f77src/ecosys_core/hour1.f:1098-1102`), or from a checkpoint (`f77src/ecosys_core/routs.f:77`), yet `WATSUB` divides the surface-runoff velocity by it for every `IERSNG` (`f77src/ecosys_core/watsub.f:2788`). The sample site uses `IERSNG=0`. The erosion coefficients themselves are computed for `IERSNG` 2 or 3 while `EROSION` runs for 1 or 3 (`f77src/ecosys_core/erosion.f:33`). See [hourly_soil_state_reset.md](hourly_soil_state_reset.md).
2. **Automatic irrigation is scaled by the cell area**: `DAY` computes the requirement as a volume per cell and `WTHR` multiplies it by the cell area again as if it were a depth (`f77src/ecosys_core/day.f:341-344`, `f77src/ecosys_core/wthr.f:280`, `f77src/ecosys_core/wthr.f:453`); scheduled irrigation is a depth (`f77src/ecosys_core/reads.f:1022`). See [canopy_radiation_and_management_events.md](canopy_radiation_and_management_events.md).
3. **The active-layer depth `DPTHA` is a permafrost-table depth, keeps its last value in ice-free hours, and uses 9999 as a sentinel** (`f77src/ecosys_core/hour1.f:1981-2003`). See [hourly_soil_state_reset.md](hourly_soil_state_reset.md).
4. **Soil properties (porosity, field capacity, wilting point, conductivity tables, macropores) are recomputed only in the hour after a disturbance flag** (initialization, restart, tillage, fire, layer re-partitioning), not hourly (`f77src/ecosys_core/hour1.f:617`, `f77src/ecosys_core/hour1.f:1059`).
5. **State carries across scenes whenever day numbers match, regardless of the year**, which is how spin-up recycles weather; a scene that does not start the day after the previous one ended (or a short weather file) silently rebuilds soil and plant state from the inputs (`f77src/ecosys_driver/soil.f:34`, `f77src/ecosys_driver/soil.f:66`). See [program_flow_and_time_stepping.md](program_flow_and_time_stepping.md).
6. **The ground albedo in the canopy model is always the soil-file `ALBS` when there is no snow**, because `ALBX=ALBS` (`f77src/ecosys_core/starts.f:424`, `f77src/ecosys_core/hour1.f:2818-2819`).
7. **The phytotron branch of `WTHR` never assigns the direct and diffuse beam values**, and the night-time beam computation divides 0 by 0 before `HOUR1` zeroes it (`f77src/ecosys_core/wthr.f:208`, `f77src/ecosys_core/wthr.f:230-239`, `f77src/ecosys_core/hour1.f:2406-2416`).
8. **Daily precipitation falls only in hours 13 to 24** (`f77src/ecosys_core/wthr.f:132-144`), and **the daily minimum and maximum temperatures are placed at sunrise and 3 h after solar noon** (`f77src/ecosys_core/wthr.f:95-104`).
9. **The balance check excludes plants** (they enter as litterfall), excludes H2 and sediment, resets each scene, and in the sample run's `logfile1` reports a heat-balance loss on 305 of 1120 days (`f77src/ecosys_core/exec.f:17-81`). See [mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md).
10. **`BLOCKDATA001.f`, `WRDIAG`, `ENDRUN` and `SPLITC` are dead code** at this commit, and the mid-run re-initialization hook in `SOIL` never fires (`f77src/ecosys_core/CMakeLists.txt:56`, `f77src/ecosys_driver/soil.f:217-221`, `f77src/ecosys_driver/soil.f:228-232`).
11. **Two runoff bookkeeping arrays are dimensioned per cell `(JY,JX)` but read at the east neighbour `NX+1`** (`f77src/ecosys_core/blk2a.h:30-31`, `f77src/ecosys_core/redist.f:1701`), which overruns the column bound only for a grid using all `JX=10` columns.
12. **`HOUR1` includes `/FILEC/` with only its first member declared as character**, so every later member is an implicitly typed scalar there (`f77src/ecosys_core/hour1.f:48`).

## Secondary documents

`README.md` in the source root gives the build through the top-level `Makefile` (`make config`, `make install`, executable in `./local/bin/ecosys.x`) and the run command from `examples/sample_run/` (`./ecosys.x < runscript_test`), with output in `outputs/`; it says nothing about the run control documented here. `ecosys_documentation.pdf` was not used for these pages; every statement here rests on the cited source lines.
