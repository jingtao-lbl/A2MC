**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The daily mass and energy balance check in `exec.f` (what is summed, what is compared, the threshold, what is logged, when the baseline resets), the content and format of `logfile1`, `logfile2` and `logfile3`, the optional diagnostics `VISUAL` and `WRDIAG`, `ENDRUN`, and the console messages a run prints
**Last verified:** 2026-11-27

# Mass balance and diagnostics

ecosys checks its own conservation once per day and writes the result to `logfile1`. The check never stops a run: a deviation above the threshold is reported and the baseline of that quantity is reset (`f77src/ecosys_core/exec.f:44-81`). For calibration this file is the cheapest sanity check of a perturbed run, provided the reader knows what it measures; this page says exactly that. The places a run actually stops are listed in [program_flow_and_time_stepping.md](program_flow_and_time_stepping.md).

## What `EXEC` compares

`EXEC(I)` is called once at the end of every simulated day, after the daily output (`f77src/ecosys_driver/soil.f:213`). It works on landscape totals in COMMON `/BLK16/` (`f77src/ecosys_core/blk16.h:1-20`) of two kinds:

- **stocks**, zeroed by `HOUR1` at the start of every hour (`f77src/ecosys_core/hour1.f:114-133`) and re-summed over every cell, layer, snow layer, litter and canopy by `REDIST` during the hour, so that after the last hour they hold the end-of-day inventory of the whole grid (for example snow `f77src/ecosys_core/redist.f:4166-4176`, litter and canopy `f77src/ecosys_core/redist.f:4274-4290`, soil layers `f77src/ecosys_core/redist.f:4932-4938`);
- **cumulative inputs and outputs**, set to 0 by `STARTS` (`f77src/ecosys_core/starts.f:100-125`) and only ever added to, by the routines that move material across the external boundary of the grid.

| Balance | Expression (`exec.f`) | Stock terms | Input and output terms | Citation |
|---|---|---|---|---|
| water `TLW` | `VOLWSO-CRAIN+CRUN+CEVAP+VOLWOU` | `VOLWSO`: water plus ice (times the ice density `DENSI`) in snow, canopy surfaces, plants, litter and soil micro- and macropores | `CRAIN` rain, snow and irrigation in; `CEVAP` evaporation and transpiration out; `CRUN` runoff across the grid edge; `VOLWOU` subsurface outflow across the grid edges and the bottom, and subsurface irrigation | `f77src/ecosys_core/exec.f:18`, `f77src/ecosys_core/redist.f:3546-3552`, `f77src/ecosys_core/redist.f:584-588`, `f77src/ecosys_core/redist.f:855-861`, `f77src/ecosys_core/redist.f:4932-4934` |
| heat `TLH` | `HEATSO-HEATIN+HEATOU` | `HEATSO`: heat capacity times absolute temperature of snow, canopy, litter, soil | `HEATIN` heat of precipitation, irrigation, surface exchange; `HEATOU` heat leaving with water across the boundaries | `f77src/ecosys_core/exec.f:19`, `f77src/ecosys_core/redist.f:3557-3565`, `f77src/ecosys_core/redist.f:4170-4171`, `f77src/ecosys_core/redist.f:4938` |
| oxygen `TLO` | `OXYGSO-OXYGIN+OXYGOU` | dissolved and gaseous O2 | surface exchange in, boundary losses out | `f77src/ecosys_core/exec.f:20`, `f77src/ecosys_core/redist.f:3586-3594` |
| carbon `TLC` | `TLRSDC+TLORGC+TLCO2G-CO2GIN+TCOU-TORGF-XCSN` | residue C, soil organic C, CO2 plus CH4 in soil, litter and snow | `CO2GIN` net surface exchange of CO2 and CH4 into the grid; `TCOU` C leaving in water; `TORGF` organic amendments in; `XCSN` plant litterfall in | `f77src/ecosys_core/exec.f:21`, `f77src/ecosys_core/redist.f:3567-3584`, `f77src/ecosys_core/redist.f:3714`, `f77src/ecosys_core/hour1.f:3626` |
| nitrogen `TLN` | `TLRSDN+TLORGN+TLN2G+TLNH4+TLNO3-ZN2GIN-TZIN+TZOU-TORGN-XZSN` | residue N, soil organic N, N2 and N2O gas, NH4 and NH3, NO3 | `ZN2GIN` gas exchange; `TZIN` fertilizer and deposition; `TZOU` losses in water; `TORGN` amendments; `XZSN` litterfall | `f77src/ecosys_core/exec.f:22`, `f77src/ecosys_core/hour1.f:3371`, `f77src/ecosys_core/redist.f:3715` |
| phosphorus `TLP` | `TLRSDP+TLORGP+TLPO4-TPIN+TPOU-TORGP-XPSN` | residue P, soil organic P, phosphate | `TPIN` fertilizer and deposition; `TPOU` losses; `TORGP` amendments; `XPSN` litterfall | `f77src/ecosys_core/exec.f:23`, `f77src/ecosys_core/hour1.f:3372`, `f77src/ecosys_core/redist.f:3716` |
| ions `TLI` | `TION-TIONIN+TIONOU` | charge-weighted total of salt ions, summed only when `ISALTG` is not 0 | `TIONIN` lime and gypsum, deposition; `TIONOU` losses | `f77src/ecosys_core/exec.f:24`, `f77src/ecosys_core/redist.f:4179-4194`, `f77src/ecosys_core/hour1.f:3373` |

Three properties of this check follow from the code.

1. **Plants are outside the checked system.** No plant biomass term appears in `TLC`, `TLN` or `TLP`; plant material enters the checked system as litterfall (`XCSN`, `XZSN`, `XPSN`, accumulated from the cell litterfall totals, `f77src/ecosys_core/redist.f:3712-3716`). A carbon error inside plant growth does not show up here. The per-plant balances `BALC`, `BALN`, `BALP` (`f77src/ecosys_core/grosub.f:10187`) are summed into `TBALC`, `TBALN`, `TBALP` (`f77src/ecosys_core/extract.f:321-323`), which `HOUR1` zeroes each hour (`f77src/ecosys_core/hour1.f:131-133`) but `EXEC` never reads; the plant balance appears only as an output column (see [../11_outputs_and_checkpoints/plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md)).
2. **The check is for the whole grid, not per cell.** Stocks are summed over all cells and the deviations are divided by the total grid area `TAREA` (`f77src/ecosys_core/exec.f:30-37`, `f77src/ecosys_core/starts.f:500`). Lateral transfers between interior cells of a transect leave the landscape total unchanged, so a lateral flux that is added to one cell and subtracted from its neighbour consistently can be wrong in size or direction and still pass; only material crossing the grid edges, the bottom or the surface enters the input and output terms (`f77src/ecosys_core/redist.f:855-861`).
3. **Hydrogen and sediment are not checked.** `TLH2G`, `H2GIN`, `H2GOU` and `TSEDSO` are accumulated (`f77src/ecosys_core/hour1.f:117-118`, `f77src/ecosys_core/redist.f:3595-3599`, `f77src/ecosys_core/redist.f:4940`) but `EXEC` has no balance for them (`f77src/ecosys_core/exec.f:15-25`).

## When the baseline is set, when deviations are computed

The baselines `TLW`, `TLH`, `TLO`, `TLC`, `TLN`, `TLP`, `TLI` are local to `EXEC` and kept with `SAVE` (`f77src/ecosys_core/exec.f:13`). They are recomputed from the current totals on the first weather day `IBEGIN`, on the scene start `ISTART`, or on `ILAST+1`, the first simulated day of a later scene (`f77src/ecosys_core/exec.f:17-25`). Because `EXEC` runs at the end of the day, the baseline is the end-of-day state of that first day, and the deviation reported for it is 0 by construction. Every scene therefore starts a fresh check; deviations never accumulate across scenes.

On days that are multiples of `IOUT` (`f77src/ecosys_core/exec.f:29`), the deviation of each quantity since its baseline is computed per square metre of grid, for example `DIFFQ=(VOLWSO-CRAIN+CRUN+CEVAP+VOLWOU-TLW)/TAREA` (`f77src/ecosys_core/exec.f:30-37`). Then, in the order carbon, nitrogen, phosphorus, water, heat, oxygen, ions, any deviation whose magnitude exceeds 1.0E-06 is reported and that quantity's baseline alone is reset to the current value (`f77src/ecosys_core/exec.f:47-81`). After a reset, later deviations of that quantity are measured from the reset day, not from the scene start, so a logged value is "change since the last reset", which for a quantity that is lost every day is the deviation of a single day.

| Quantity | Units of the stock | Threshold per m2 of grid |
|---|---|---|
| water | m3 | 1.0E-06 m (1 µm) |
| heat | MJ (heat capacity times temperature in K, for example `4.19*TKA` per m3 of water, `f77src/ecosys_core/redist.f:220`) | 1.0E-06 MJ, that is 1 J |
| O2, C, N, P | g | 1.0E-06 g (1 µg) |
| ions | mol of charge | 1.0E-06 |

The comment says the threshold is 1 µg or 1 J "in entire model landscape" (`f77src/ecosys_core/exec.f:44-45`); the code divides by `TAREA` first, so it is per square metre.

## `logfile1` format

Units 18, 19 and 20 are opened as `logfile1`, `logfile2` and `logfile3` in the working directory by `READI` (`f77src/ecosys_core/readi.f:35-37`), which writes the date string ` 08 JUL 2021` as the first line of `logfile1` (`f77src/ecosys_core/readi.f:40`).

| Record | Written when | Format | Content | Citation |
|---|---|---|---|---|
| deviation line | every day that is a multiple of `IOUT` | `(2I6,10F16.6)` | day `I`, year `IYRC`, `DIFFQ`, `DIFFH`, `DIFFO`, `DIFFC`, `DIFFN`, `DIFFP`, `DIFFI` | `f77src/ecosys_core/exec.f:39-42` |
| loss line | after a deviation line, for each quantity above the threshold | `('... BALANCE LOST ON DAY, YEAR',2I4)` with `CARBON`, `NITROGEN`, `PHOSPHORUS`, `WATER`, `THERMAL`, `OXYGEN` or `ION` | day and year | `f77src/ecosys_core/exec.f:48-79` |

The loss line writes day and year in adjacent 4-character fields with no separator, so day 2 of 1800 prints as `   21800` and day 228 as `2281800`; a parser must take the last four digits as the year. Values are fixed point with 6 decimals, so deviations below 5E-07 print as `0.000000` or `-0.000000`.

The `logfile1` left in `examples/sample_run/` by the shipped run (an untracked output file, inspected at this commit) holds 1120 deviation lines: 366 days of 1800, 365 of 1801 and 1802, and 24 of 1803. It reports `THERMAL BALANCE LOST` on 305 of those days and `WATER BALANCE LOST` on 8, with no carbon, nitrogen, phosphorus, oxygen or ion losses; the heat deviation on day 2 of 1800 is 22.755309 MJ m-2. A perturbed run should be compared with this reference pattern, not with an expectation of zero heat loss lines.

## `logfile2` and `logfile3`

| Writer | Condition | Unit | Content | Citation |
|---|---|---|---|---|
| `REDIST` | `I=365` and `J=24` | 19 (`logfile2`) | `'ORGC'`, day, hour, year, cell `NX`, `NY`, then organic C of layers 0 to `NL` per m2 of the layer (`ORGC/AREA(3,L)`) | `f77src/ecosys_core/redist.f:9307-9312` |
| `REDIST` | same | 20 (`logfile3`) | `'ORGN'`, the same for organic N | `f77src/ecosys_core/redist.f:9310-9312` |
| `VISUAL` | options record 4 is `YES`, the year is within the range in file `years`, every `JOUT` hours | 19 | `'FLUXES'`, year, day, hour, landscape net radiation `TRN`, latent `TLE`, sensible `TSH` and ground `TGH` heat (W m-2, factor 277.8 per MJ h-1), net CO2 exchange `TCNET` and CH4 flux `HCH4G` (factor 23.14815, g C per hour to µmol m-2 s-1), then `TCNET` and `HCH4G` of every cell | `f77src/ecosys_core/visual.f:116-130`, `f77src/ecosys_core/visual.f:268-275` |
| `VISUAL` | same, at `J=24` | 20 | `'SWC'`, year, day, hour, snow depth of every cell, soil water content of one layer of every cell, and active-layer depth `-(DPTHA-CDPTH(NU-1))` of every cell | `f77src/ecosys_core/visual.f:131-142`, `f77src/ecosys_core/visual.f:276-283` |

The organic C and N profile is written on day 365 only, so in a 366-day year it is the profile one day before the year's end. `TRN` is the net shortwave plus longwave absorbed by the canopy (`f77src/ecosys_core/extract.f:274`). The `VISUAL` soil water content uses a hard-coded layer: layer 8 if the surface layer `NU` is 7, layer 5 if `NU` is 4, else layer 2 (`f77src/ecosys_core/visual.f:132-141`), which fits one particular site layout. `VISUAL` opens a file named `years` with `STATUS='OLD'` on its first call and reads the first and last year to write (`f77src/ecosys_core/visual.f:41-47`); the sample run directory has no such file, so switching visualization on without creating it ends the run with an open error. `VISUAL` also fills an array `OUT(1..68)` of per-cell carbon, energy, soil water, temperature, water flux and biomass terms, but the statements that would write it are commented out (`f77src/ecosys_core/visual.f:185-257`). The active-layer column carries the same caveats as the soil output column 49 (see [hourly_soil_state_reset.md](hourly_soil_state_reset.md)).

## Routines compiled but never called

| Routine | What it would do | Why it does not run | Citation |
|---|---|---|---|
| `WRDIAG` | open `photo.<year>.txt` on unit 313 at hour 1 of day 1 and write, every call, `I*100+J` and for every plant type `CO2Q`, `CO2I`, `XKCO2O`, `O2L` and canopy temperature in °C; two more files `hcnd_vr.<year>.txt` and `QDRAI.<year>.txt` are behind `if(.false.)` | no `CALL WRDIAG` anywhere in `f77src` | `f77src/ecosys_core/wrdiag.f:2-66`; `git grep -n -i "call *wrdiag" -- f77src` returns nothing |
| `ENDRUN(msg,line)` | print `msg` and ` at line ` and the line number, then `stop` | called only by `SPLITC`, which `SOIL` does not call | `f77src/ecosys_core/endrun.f:1-10`, `f77src/ecosys_core/splitc.f:28-35`, `f77src/ecosys_driver/soil.f:228-232` |
| `SPLITC`, `splits_`, `splitp_` | split the landscape output files with C code that reads fixed-length records, writing one file per cell (`splits.c`) or per cell and plant type (`splitp.c`) and deleting the landscape file with `rm -f` | the call is commented out; `SPLIT` is used instead | `f77src/ecosys_core/splitc.f:22-39`, `f77src/ecosys_core/splits.c:5-110`, `f77src/ecosys_core/splitp.c:47` |

All four are still compiled into the `core` library (`f77src/ecosys_core/CMakeLists.txt:75`, `f77src/ecosys_core/CMakeLists.txt:58`, `f77src/ecosys_core/CMakeLists.txt:81-82`, `f77src/ecosys_core/CMakeLists.txt:96-97`).

## Console output of a run

| Message | Written by | Citation |
|---|---|---|
| `NOW EXECUTING DAY <I> OF YEAR <IYRC>` | `EXEC`, on every day that is a multiple of `IOUT` | `f77src/ecosys_core/exec.f:38`, `f77src/ecosys_core/exec.f:41` |
| `auto` followed by year, day, hours, criterion, requirement and the terms of the trigger | `DAY`, when automatic irrigation fires | `f77src/ecosys_core/day.f:347-351` |
| a layer table and `hour1.f: model quit at zero water content for whole soil column` | `HOUR1`, before stopping | `f77src/ecosys_core/hour1.f:3682-3695` |
| `starts.f: model quit at negative soil layer thickness.` | `STARTS`, before stopping | `f77src/ecosys_core/starts.f:519-522` |
| `not sufficient input data in line 2of the soil file` | `READI`, before stopping | `f77src/ecosys_core/readi.f:232-234` |

Nearly all other diagnostic writes in the run-control routines are commented out (for example `f77src/ecosys_driver/soil.f:22`, `f77src/ecosys_core/day.f:301`), and several debugging blocks in `HOUR1` and `GROSUB` are disabled with `if(...and..false.)` (`f77src/ecosys_core/hour1.f:2291`, `f77src/ecosys_core/hour1.f:2336`, `f77src/ecosys_core/grosub.f:1199`).

## Hard-coded constants

| Name | Value | File:line | Controls |
|---|---|---|---|
| balance threshold | 1.0E-06 per m2 of grid | `f77src/ecosys_core/exec.f:47-77` | when a loss line is written and the baseline reset |
| profile dump day | `I=365`, `J=24` | `f77src/ecosys_core/redist.f:9307` | the yearly organic C and N profile in `logfile2` and `logfile3` |
| `VISUAL` layer choice | layer 8, 5 or 2 by `NU` | `f77src/ecosys_core/visual.f:132-141` | which soil water content is logged |
