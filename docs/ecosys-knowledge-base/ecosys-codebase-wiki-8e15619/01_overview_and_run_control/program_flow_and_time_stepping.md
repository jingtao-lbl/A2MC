**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Run control: what the build compiles, `PROGRAM main`, `SUBROUTINE soil`, the block, scenario, scene, day and hour loops, the order and purpose of every routine called, the day counter, how scenes chain years, and every place a run can stop
**Last verified:** 2026-11-27

# Program flow and time stepping

ecosys is one executable, `ecosys.x`, whose main program reads a runscript and calls `SOIL` once per scene. `SOIL` reads the scene's inputs, initializes state when needed, and then runs a fixed sequence of process routines every hour of every day of the scene. Everything in a run happens inside that sequence, so this page is the map from "when" to "which routine". The grammar of the runscript itself is documented in [../02_inputs_and_initialization/runscript_and_file_roles.md](../02_inputs_and_initialization/runscript_and_file_roles.md) and is not repeated here.

## What the build compiles

| Target | Sources | Citation |
|---|---|---|
| library `core` | 39 Fortran files and the two C files `splitp.c` and `splits.c` listed in `ECOSYS_SOURCES` | `f77src/ecosys_core/CMakeLists.txt:55-101` |
| headers | every `blk*.h`, `filec.h`, `files.h` and `parameters.h` is copied unchanged into the build tree so the `include` statements resolve there | `f77src/ecosys_core/CMakeLists.txt:1-54` |
| library `ecosys_driver` | `soil.f`, `main.f` | `f77src/ecosys_driver/CMakeLists.txt:1-10` |
| executable `ecosys.x` | `main.f soil.f`, linked against the libraries above; installed to `bin` | `f77src/ecosys_driver/CMakeLists.txt:14-18` |

`BLOCKDATA001.f` is in the directory but commented out of the source list (`f77src/ecosys_core/CMakeLists.txt:56`). It would set the month-correction table `ICOR` by a `DATA` statement (`f77src/ecosys_core/BLOCKDATA001.f:1-4`); instead `main.f` assigns the same twelve values at run time with a Fortran 90 array constructor (`f77src/ecosys_driver/main.f:20`). The code is fixed-form Fortran 77 but not pure Fortran 77: besides that constructor, `ENDRUN` uses `implicit none`, `character(len=*)` and `intent` (`f77src/ecosys_core/endrun.f:3-6`), and `main.f` calls the GNU extensions `GETCWD`, `GETARG`, `CHDIR` and `SYSTEM` (`f77src/ecosys_driver/main.f:21-39`), so a Fortran 90 compiler with those extensions is needed. Compiler flags live under `cmake/`, which is outside this wiki.

## The outer loops in `main.f`

`PROGRAM main` sets the file-name prefix and output directory, creates `./outputs/` with `mkdir -p` (`f77src/ecosys_driver/main.f:25-39`), sets the scene counter `IGO=0` (`f77src/ecosys_driver/main.f:44`) and reads the runscript header and the first script block (`f77src/ecosys_driver/main.f:48-98`). It then executes the block with four nested loops that share one terminal statement (`f77src/ecosys_driver/main.f:102-108`):

| Loop variable | Range | Meaning |
|---|---|---|
| `NTX` | 1 to `NDX` | repetition of the whole block |
| `NEX` | 1 to `NAX` | scenario |
| `NT` | 1 to `ND(NEX)` | repetition of scenario `NEX` |
| `NE` | 1 to `NA(NEX)` | scene; one `CALL SOIL(NA,ND,NT,NE,NAX,NDX,NTX,NEX,NHW,NHE,NVN,NVS)` |

After each scene `IGO` is incremented (`f77src/ecosys_driver/main.f:107`). `IGO` lives in COMMON `/BLKC/` (`f77src/ecosys_core/blkc.h:9`), so every routine can tell the first scene of the run (`IGO.EQ.0`) from later ones. When the block finishes, control returns to label 100 and reads the next block header (`f77src/ecosys_driver/main.f:112`, `f77src/ecosys_driver/main.f:61`).

## One scene: `SUBROUTINE soil`

`SOIL` keeps the scenario and block lengths `NF`, `NFX` and the counters `NTZ`, `NTZX` between calls with `SAVE` and `DATA` (`f77src/ecosys_driver/soil.f:15-16`); `READS` uses them to shift years when scenarios repeat (`f77src/ecosys_core/reads.f:111-146`). The scene runs in three parts.

### Part 1: read and initialize (once per scene)

| Order | Call | Condition | What it does | Citation |
|---|---|---|---|---|
| 1 | `READI` | first scene only (`IGO.EQ.0`) | reads the site, topography and soil files; sets `IOLD=0` | `f77src/ecosys_driver/soil.f:21-25`, `f77src/ecosys_core/readi.f:613` |
| 2 | `READS` | every scene | reads the options, weather and soil management files; sets the scene's day bounds `ISTART`, `IFIN`, `ILAST` and the day counter `IDAYR` | `f77src/ecosys_driver/soil.f:27-28`, `f77src/ecosys_core/reads.f:178-204`, `f77src/ecosys_core/reads.f:718-729` |
| 3 | `FOUTS` | every scene | opens and labels the soil output files | `f77src/ecosys_driver/soil.f:30`, `f77src/ecosys_core/fouts.f:4` |
| 4 | `STARTS` | `(DATA(20)='YES' and IGO=0)` or `IDAYR` differs from `IOLD` | initializes all soil variables | `f77src/ecosys_driver/soil.f:34-36`, `f77src/ecosys_core/starts.f:3` |
| 5 | `ROUTS` | inside 4, when resuming (`DATA(20)='YES'`) and the scene is at or after the run start | reads soil checkpoint files | `f77src/ecosys_driver/soil.f:41-47` |
| 6 | `ROUTQ` | every scene | opens plant checkpoint files and reads the plant management file | `f77src/ecosys_driver/soil.f:53`, `f77src/ecosys_core/routq.f:4-5` |
| 7 | `READQ` | every scene | reads every plant-type file and planting file | `f77src/ecosys_driver/soil.f:59-60` |
| 8 | `FOUTP` | every scene | opens and labels the plant output files | `f77src/ecosys_driver/soil.f:62` |
| 9 | `STARTQ(NHW,NHE,NVN,NVS,1,5)` | same condition as 4 | initializes plant slots 1 to 5 | `f77src/ecosys_driver/soil.f:66-68` |
| 10 | `ROUTP` | inside 9, when resuming and strictly after the run start day | reads plant checkpoint files | `f77src/ecosys_driver/soil.f:73-79` |
| 11 | `STARTE` | every scene | initializes all soil chemistry variables | `f77src/ecosys_driver/soil.f:85`, `f77src/ecosys_core/starte.f:3` |

What each reader reads and each initializer derives is on the [inputs and initialization](../02_inputs_and_initialization/index.md) pages; the restart reads (5 and 10), including the `GE` versus `GT` difference between the two resume tests, are on [../11_outputs_and_checkpoints/checkpoints_and_restart.md](../11_outputs_and_checkpoints/checkpoints_and_restart.md).

### Part 2: the day loop and the hour loop

The day loop is a `GO TO` loop on label 9000 (`f77src/ecosys_driver/soil.f:89-222`). Each pass computes the day of year `I` from `IDAYR`, runs `DAY`, runs 24 hours, writes daily output and calls `EXEC`; `EXEC` then advances the counter (see "The day counter" below).

| Step | Call | Runs | One-line role (from the routine's header comment or the call-site comment) | Citation |
|---|---|---|---|---|
| D1 | `DAY(I,...)` | once per day | daily reset of accumulators, day length, daily-to-hourly weather parameters, climate-change modifiers, tillage mixing fraction, automatic irrigation; see [hourly_soil_state_reset.md](hourly_soil_state_reset.md), [weather_to_hourly_drivers.md](weather_to_hourly_drivers.md) | `f77src/ecosys_driver/soil.f:101`, `f77src/ecosys_core/day.f:3-4` |
| H1 | `WTHR(I,J,...)` | every hour `J=1..24` | hourly air temperature, humidity, wind, precipitation, direct and diffuse shortwave and PAR, longwave, irrigation | `f77src/ecosys_driver/soil.f:102`, `f77src/ecosys_driver/soil.f:107`, `f77src/ecosys_core/wthr.f:3-4` |
| H2 | `HOUR1(I,J,...)` | every hour | hourly reset of flux arrays and accumulators, soil and litter properties, concentrations, canopy radiation, fertilizer and residue events | `f77src/ecosys_driver/soil.f:110`, `f77src/ecosys_core/hour1.f:3-4` |
| H3 | `WATSUB` | every hour | energy balances of snow, residue and soil surfaces, freezing, thawing, heat and water transfer through the profile | `f77src/ecosys_driver/soil.f:115`, `f77src/ecosys_core/watsub.f:3-5` |
| H4 | `NITRO` | every hour | soil biological transformations | `f77src/ecosys_driver/soil.f:120`, `f77src/ecosys_core/nitro.f:3` |
| H5 | `HFUNC` | every hour | plant phenology; calls `STARTQ` for a plant on its planting day | `f77src/ecosys_driver/soil.f:125`, `f77src/ecosys_core/hfunc.f:4`, `f77src/ecosys_core/hfunc.f:84` |
| H6 | `UPTAKE` | every hour | canopy-atmosphere and root-soil exchanges of energy, C, N and P; calls `STOMATE` | `f77src/ecosys_driver/soil.f:132`, `f77src/ecosys_core/uptake.f:4-5`, `f77src/ecosys_core/uptake.f:236` |
| H7 | `GROSUB` | every hour | plant biological transformations: CO2 fixation, respiration, allocation, growth | `f77src/ecosys_driver/soil.f:134-138`, `f77src/ecosys_core/grosub.f:4` |
| H8 | `EXTRACT` | every hour | aggregates soil-plant C, N, P exchanges from `UPTAKE` and `GROSUB` for `REDIST` | `f77src/ecosys_driver/soil.f:144`, `f77src/ecosys_core/extract.f:3-4` |
| H9 | `SOLUTE` | every hour | solute transformations from thermodynamic equilibria | `f77src/ecosys_driver/soil.f:149`, `f77src/ecosys_core/solute.f:3-4` |
| H10 | `TRNSFR` | every hour | three-dimensional fluxes of non-salt solutes and gases | `f77src/ecosys_driver/soil.f:154`, `f77src/ecosys_core/trnsfr.f:3-4` |
| H11 | `TRNSFRS` | every hour (called unconditionally) | three-dimensional fluxes of salt solutes; its salt sections are guarded by `ISALTG.NE.0` | `f77src/ecosys_driver/soil.f:158`, `f77src/ecosys_core/trnsfrs.f:3-4`, `f77src/ecosys_core/trnsfrs.f:331` |
| H12 | `EROSION` | every hour (called unconditionally) | detachment and overland transport of sediment; active only for `IERSNG` 1 or 3 | `f77src/ecosys_driver/soil.f:162`, `f77src/ecosys_core/erosion.f:3-5`, `f77src/ecosys_core/erosion.f:33` |
| H13 | `REDIST` | every hour | updates all soil state variables with the fluxes of the earlier routines; accumulates the mass-balance totals | `f77src/ecosys_driver/soil.f:168`, `f77src/ecosys_core/redist.f:4-5` |
| H14 | `OUTSH`, `OUTPH` | hours that are multiples of `JOUT` | hourly soil and plant output | `f77src/ecosys_driver/soil.f:173-177` |
| H15 | `VISUAL` | hours that are multiples of `JOUT`, only if options record 4 (`DATA(18)`) is `YES` | landscape flux and soil-water diagnostics (see [mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md)) | `f77src/ecosys_driver/soil.f:181-186` |
| D2 | `WOUTS`, `WOUTP`, `WOUTQ` | after hour 24, if `DATA(19)='YES'` and `KOUT>0`, on days that are multiples of `KOUT` and on day `IFIN` | checkpoint files | `f77src/ecosys_driver/soil.f:188-200` |
| D3 | `OUTSD`, `OUTPD` | days that are multiples of `IOUT` | daily soil and plant output | `f77src/ecosys_driver/soil.f:204-208` |
| D4 | `EXEC(I)` | every day | mass and energy balance checks; advances the day counter | `f77src/ecosys_driver/soil.f:213`, `f77src/ecosys_core/exec.f:1-5` |
| D5 | `ROUTS`, `ROUTP` | if `NYR.NE.1` and `IDAYR.NE.IOLD`; this never fires in a normal run because `EXEC` has just set both to `I` | intended mid-run re-initialization from checkpoints | `f77src/ecosys_driver/soil.f:217-221`, `f77src/ecosys_core/exec.f:83-90` |

The frequencies `JOUT`, `IOUT` and `KOUT` come from options record 11 (`f77src/ecosys_core/reads.f:104`; see [../02_inputs_and_initialization/weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md)). The tests `(J/JOUT)*JOUT.EQ.J` and `(I/IOUT)*IOUT.EQ.I` use integer division on the hour of the day and the day of the year, so output times are aligned to the calendar, not to the scene start. A zero `JOUT` or `IOUT` divides by zero.

Inside an hour, `WATSUB` and the transport routines sub-cycle: `NPH` cycles per hour for water, heat and solutes and `NPG=NPH*NPT` for gases, with `NPR=30` and `NPS=10` sub-cycles per `NPH` cycle for litter and snow, all set in `STARTS` from options record 11 (`f77src/ecosys_core/starts.f:60-77`). The arrays that hold one value per water sub-cycle are dimensioned 60 (`f77src/ecosys_core/blk10.h:1-10`) and `WATSUB` loops `M=1,NPH` over them (`f77src/ecosys_core/watsub.f:693`), so `NPX` in the options file must not exceed 60.

### Part 3: end of scene

When `I` exceeds `IFIN` the loop exits to label 9999 (`f77src/ecosys_driver/soil.f:96`, `f77src/ecosys_driver/soil.f:223`) and `SPLIT` copies each cell's and each plant type's rows from the landscape output files into per-cell `.txt` files (`f77src/ecosys_driver/soil.f:229`, `f77src/ecosys_core/split.f:24-127`). The lines `Cifdef _WIN_`, `Celse`, `Cendif` around that call are comments, not preprocessor directives, so `SPLIT` is always called and the alternative `SPLITC` (which would call the C splitters `splits_` and `splitp_`) is never called (`f77src/ecosys_driver/soil.f:228-232`). The file layout `SPLIT` produces is documented in [../11_outputs_and_checkpoints/file_naming_and_layout.md](../11_outputs_and_checkpoints/file_naming_and_layout.md).

## The day counter

Five COMMON integers in `/BLKC/` drive the day loop (`f77src/ecosys_core/blkc.h:10-12`): `IDAYR` (the day just completed), `IOLD` (the last day simulated), `NYR` (a flag that the scene starts on 1 January), `IYRR` (the year of `IDAYR`) and `IFIN` (the last day of the scene).

1. `READS` sets `IDAYR=MIN(ISTART-1,ILAST)`, `IYRR` to the scene year and `NYR=0`; if `IDAYR` is 0 (a scene starting on 1 January), it sets `IDAYR=LYRX`, the length of the previous year, `IYRR` to the previous year and `NYR=1` (`f77src/ecosys_core/reads.f:722-729`).
2. At label 9000 `SOIL` sets `I=IDAYR+1`; when `NYR` is not 0 and `I` exceeds `LYRX` it subtracts `LYRX` and increments `IYRR` (`f77src/ecosys_driver/soil.f:89-95`). This is the only year rollover: it turns "the day after the last day of the previous year" into day 1.
3. `IF(I.GT.IFIN) GO TO 9999` ends the scene (`f77src/ecosys_driver/soil.f:96`). `IFIN` is the day of year of the options end date, cut to the last complete weather day (`f77src/ecosys_core/reads.f:186-190`, `f77src/ecosys_core/reads.f:718-721`).
4. After the 24 hours, `EXEC` sets `IDAYR=I` (or `LYRX+IDAYR` if `IDAYR` were negative), `IOLD=I`, `IMNG=0` and `NYR=0` (`f77src/ecosys_core/exec.f:83-90`), and the loop returns to label 9000 (`f77src/ecosys_driver/soil.f:222`).

Consequences. A scene covers days of one calendar year only, because the end date enters only as a day of year: a scene whose end date lies in a later year than its start runs to that day of year, or not at all if it is earlier than the start day. On the first scene `ILAST=ISTART-1`, so the loop starts at `ISTART` (`f77src/ecosys_core/reads.f:198`). On later scenes `ILAST=MIN(ISTART-1,ITERM,IEND)` uses the previous scene's end day `ITERM` and last weather day `IEND` (`f77src/ecosys_core/reads.f:202`), so if a later scene's start date leaves a gap after the previous scene, the loop starts at `ILAST+1` and the gap days are simulated with the new scene's weather file, whose records after `ILAST` are kept (`f77src/ecosys_core/reads.f:290-292`).

## How scenes chain years, and when state is rebuilt

`STARTS` and `STARTQ` rebuild soil and plant state from the input files whenever `IDAYR.NE.IOLD` at the start of a scene (`f77src/ecosys_driver/soil.f:34`, `f77src/ecosys_driver/soil.f:66`). The test compares day numbers only, never years.

| Situation | `IDAYR` set by `READS` | `IOLD` left by the previous scene | Result |
|---|---|---|---|
| first scene of the run | `ISTART-1`, or `LYRX` for a 1 January start | 0, from `READI` (`f77src/ecosys_core/readi.f:613`) | always initialized |
| next scene starts 1 January, previous scene ended on the last day of the previous year | `LYRX` | that last day, 365 or 366 | equal: state carries over |
| same, but the previous year's length `LYRX` (from `MOD(year-1,4)`, `f77src/ecosys_core/reads.f:192-193`) differs from the day the previous scene ended, for example a weather file that ended early | `LYRX` | the earlier day | differ: soil and plant state rebuilt from the input files |
| next scene starts mid-year after a scene in the same year | `MIN(ISTART-1, previous end)` | previous end | equal unless the new scene starts on or before the previous end day |
| next scene jumps to a different year, starting 1 January | `LYRX` | 365 or 366 | equal whenever the lengths match: state carries over across the jump |

The last row is how a spin-up recycles weather: the sample runscript runs 211 one-year scenes from 1800 to 2010 with the 1980s weather files rotated through the spin-up years (see [../02_inputs_and_initialization/index.md](../02_inputs_and_initialization/index.md)), and the state carries through because each scene ends on 31 December and the next starts on 1 January. Because the length test uses `MOD(year,4)` with no century rule, a scene sequence is continuous only if each weather file supplies day 366 in years divisible by 4; `READS` copies day 365 into day 366 when a file stops at day 365 (`f77src/ecosys_core/reads.f:638-646`). The year a scene is labelled with, `IYRC`, comes from its options file (`f77src/ecosys_core/reads.f:113-124`), so two consecutive scenes can carry any year labels.

Other per-scene behavior that matters when chaining: the weather type used by `DAY` and `WTHR` is `IWTHR(1)`, the type of the first scene's weather file, on the first scene, and `IWTHR(2)`, the type of the current file, afterwards (`f77src/ecosys_core/reads.f:197`, `f77src/ecosys_core/reads.f:201`, `f77src/ecosys_core/reads.f:254`, `f77src/ecosys_core/reads.f:420`, `f77src/ecosys_core/wthr.f:62-66`, `f77src/ecosys_core/day.f:197-201`); the test `I.LE.ILAST` in those two routines cannot be true on a later scene, because the loop starts at `ILAST+1`. The mass-balance baselines in `EXEC` are reset on the first simulated day of each scene (see [mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md)).

## Where a run stops

| Stop | Trigger | Message | Citation |
|---|---|---|---|
| normal end | runscript block header `0 0` | none (`STOP` at label 1000) | `f77src/ecosys_driver/main.f:61-62`, `f77src/ecosys_driver/main.f:113` |
| normal end | end of file while reading a scene's weather-file name | none | `f77src/ecosys_driver/main.f:78`, `f77src/ecosys_driver/main.f:113` |
| input error | a soil layer depth below `ZERO` on soil-file row 2 | `not sufficient input data in line 2of the soil file` | `f77src/ecosys_core/readi.f:229-235` |
| input error | negative soil layer thickness | `starts.f: model quit at negative soil layer thickness.` | `f77src/ecosys_core/starts.f:517-523` |
| state error | water plus ice in layers `NU` to `NL` of a cell below `ZERO`, checked every hour for every cell | `hour1.f: model quit at zero water content for whole soil column`, followed by the layer table and the day | `f77src/ecosys_core/hour1.f:3677-3696` |
| runtime error | any `OPEN(...,STATUS='OLD')` on a missing file, for example the inputs (see [runscript_and_file_roles.md](../02_inputs_and_initialization/runscript_and_file_roles.md)) or the file `years` that `VISUAL` opens | the compiler's runtime message | `f77src/ecosys_core/readi.f:38-39`, `f77src/ecosys_core/visual.f:44` |
| runtime error | a list-directed read that meets a malformed value, or an end of file where no `END=` is given | the compiler's runtime message | for example `f77src/ecosys_driver/main.f:48` |
| none | mass-balance deviations | logged to `logfile1`, never fatal | `f77src/ecosys_core/exec.f:47-81` |

Three `stop` statements are unreachable: the two in `GROSUB` sit inside `if(I==6.and.J==22.and..false.)` debugging blocks (`f77src/ecosys_core/grosub.f:1199-1206`, `f77src/ecosys_core/grosub.f:1313-1316`), and the one in `ENDRUN` (`f77src/ecosys_core/endrun.f:7-8`) is reached only from `SPLITC` (`f77src/ecosys_core/splitc.f:28-35`), which is never called. The readi check compares against `ZERO`, which is assigned only in `STARTS` (`f77src/ecosys_core/starts.f:90`); on the first scene `READI` runs before `STARTS` (`f77src/ecosys_driver/soil.f:21-36`), so the check sees whatever value the COMMON variable `ZERO` holds before any assignment.

## Grid loops and the transect

Every per-cell loop in the run-control routines runs `NX=NHW..NHE` (west to east) outside `NY=NVN..NVS` (north to south), for example `f77src/ecosys_core/day.f:65-66` and `f77src/ecosys_core/hour1.f:575-576`. Cells are processed one after another within each routine, and lateral exchange happens only inside `WATSUB`, `TRNSFR`, `TRNSFRS`, `EROSION` and `REDIST`, through face-indexed flux arrays that `HOUR1` zeroes each hour over the extended range `NHW..NHE+1`, `NVN..NVS+1` (see [hourly_soil_state_reset.md](hourly_soil_state_reset.md) and [grid_dimensions_and_common_blocks.md](grid_dimensions_and_common_blocks.md) for the convention). For the five-cell hillslope transect, `NVN=NVS=1` and `NHW..NHE` spans five columns; all five cells receive the same weather in every hour (see [weather_to_hourly_drivers.md](weather_to_hourly_drivers.md)), and `EXEC` checks one balance for the whole grid (see [mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md)).
