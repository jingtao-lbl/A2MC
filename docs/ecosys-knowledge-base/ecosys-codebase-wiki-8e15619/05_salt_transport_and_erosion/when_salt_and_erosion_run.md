**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The salt switch `ISALTG` and the erosion switch `IERSNG`: where they are read, every place they are tested, what `trnsfrs.f` and `erosion.f` do when each is off, and the as-written hazards of the erosion switch values
**Last verified:** 2026-11-27

# When the salt and erosion code runs

Two routines are called every hour whatever the deck says, and each decides internally whether to do anything. `SOIL` calls `TRNSFRS` ("calculate additional solute fluxes in 'TRNSFRS' if salt option selected") and then `EROSION` ("calculate soil sediment transport in 'EROSION'") inside the hourly loop `DO 9995 J=1,24`, with no condition around either call (`f77src/ecosys_driver/soil.f:102`, `f77src/ecosys_driver/soil.f:156-162`). Both come after `SOLUTE` and `TRNSFR` and before `REDIST`, which applies their hourly fluxes to the soil state (`f77src/ecosys_driver/soil.f:149-168`). This page establishes when each routine is active; [salt_solute_fluxes.md](salt_solute_fluxes.md) and [erosion_and_sediment_transport.md](erosion_and_sediment_transport.md) describe what they move when they are.

## The two switches

Both are integers on record 3 of the site file, read once per run by `READI` with `READ(1,*)IETYPG,ISALTG,IERSNG,NCNG,DTBLIG,DTBLDIG,DTBLGG` (`f77src/ecosys_core/readi.f:77`); the field-by-field description of that record is in [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md). Unlike most site values, neither is copied into a per-cell array: both stay grid-wide scalars in the common block `/BLKC/` (`f77src/ecosys_core/blkc.h:10-11`), so a grid of five hillslope cells has one salt setting and one erosion setting for all five. `READI` echoes the salt switch to standard output as `ISALT` followed by `ISALTG` and `IDTBLG` (`f77src/ecosys_core/readi.f:83`), so a run's log shows which salt setting it used; the erosion switch is not echoed.

| Switch | Site file position | Values | Meaning per the source comment | Comment |
|---|---|---|---|---|
| `ISALTG` | record 3, value 2 | 0 off; any non-zero value on | "salt" option; every test in the source is `ISALTG.NE.0` | `f77src/ecosys_core/readi.f:54` |
| `IERSNG` | record 3, value 3 | -1, 0, 1, 2, 3 | -1 no change in elevation; 0 freeze-thaw changes elevation; 1 freeze-thaw plus erosion; 2 freeze-thaw plus SOC accumulation; 3 freeze-thaw plus SOC accumulation plus erosion | `f77src/ecosys_core/readi.f:64-69` |

Every site file shipped with this commit sets both to zero: `examples/sample_run/st022852` (`62 0 0 1 ...`), `examples/DukeForest/st069342` and `st107641`, `examples/blodgett/st_1900`, `st_1980` and `st_2013`, `examples/dryland_maize/mesite` and `examples/lake/vasite` (record 3 of each, read at `f77src/ecosys_core/readi.f:77`). None of the shipped examples therefore exercises either routine.

## TRNSFRS with the salt option off

Every executable statement of `trnsfrs.f` sits inside one of four `IF(ISALTG.NE.0)THEN` blocks, each inside a loop over the grid cells:

| Block | Lines | What it contains |
|---|---|---|
| hourly preparation, per cell | `IF` at `f77src/ecosys_core/trnsfrs.f:331`, closed at `f77src/ecosys_core/trnsfrs.f:1429` | atmospheric deposition, sub-step rates, solute-reaction sinks, subsurface irrigation, diffusivities, working copies of the state |
| sub-step fluxes within and between cells | `IF` at `f77src/ecosys_core/trnsfrs.f:1438`, closed at `f77src/ecosys_core/trnsfrs.f:6305` | snowpack, litter, surface layer, overland flow, snow drift, lateral and vertical soil fluxes |
| external boundaries | `IF` at `f77src/ecosys_core/trnsfrs.f:6316`, closed at `f77src/ecosys_core/trnsfrs.f:7901` | edges of the grid and the bottom of each column, then the net flux per cell |
| sub-step state update | `IF` at `f77src/ecosys_core/trnsfrs.f:7909`, closed at `f77src/ecosys_core/trnsfrs.f:8255` | adds the net fluxes to the working copies |

Outside these blocks there are only the declarations, two constants (`f77src/ecosys_core/trnsfrs.f:324`), the cell loops, the sub-step loop `DO 30 M=1,NPH` (`f77src/ecosys_core/trnsfrs.f:1435`, closed at `f77src/ecosys_core/trnsfrs.f:8258`) and `RETURN` (`f77src/ecosys_core/trnsfrs.f:8259`). With `ISALTG=0` the routine therefore runs empty loops and returns without assigning any variable: in a run without the salt option, `trnsfrs.f` adds nothing. All solute transport in such a run is done by `trnsfr.f`, which contains no `ISALTG` test at all and is documented in [04_gas_and_solute_transport](../04_gas_and_solute_transport/index.md).

The salt option is a set of switches, not one routine. The same scalar also gates the full equilibrium chemistry in `SOLUTE` (`IF(ISALTG.NE.0)THEN` at `f77src/ecosys_core/solute.f:406`, with the reduced non-salt chemistry in its `ELSE` at `f77src/ecosys_core/solute.f:2653`; described in [08_soil_chemistry](../08_soil_chemistry/index.md)), the aqueous diffusivities of the salt ions (`f77src/ecosys_core/hour1.f:1797-1809`), the hourly resets of the salt flux accumulators (`f77src/ecosys_core/hour1.f:378`, `f77src/ecosys_core/hour1.f:1216`), the salt chemistry initialization in `STARTE` (`f77src/ecosys_core/starte.f:186`, `f77src/ecosys_core/starte.f:405`, `f77src/ecosys_core/starte.f:1985`, `f77src/ecosys_core/starte.f:2042`), the 30 blocks of `REDIST` that apply the salt fluxes (for example the runoff boundary losses at `f77src/ecosys_core/redist.f:652`), and the salt fields of the checkpoint read and write (`f77src/ecosys_core/routs.f:218`, `f77src/ecosys_core/wouts.f:192`). Switching the option on changes all of these together.

## EROSION with the erosion option off

`erosion.f` has the same shape. Every executable statement is inside one of five blocks that test `IERSNG.EQ.1.OR.IERSNG.EQ.3`:

| Block | Lines | What it contains |
|---|---|---|
| detachment, deposition and transport, per sub-step | `f77src/ecosys_core/erosion.f:33-203` | inside `DO 30 M=1,NPH` (`f77src/ecosys_core/erosion.f:30`) |
| boundary sediment fluxes, per sub-step | `f77src/ecosys_core/erosion.f:211-331` | same loop |
| suspended sediment update, per sub-step | `f77src/ecosys_core/erosion.f:339-344` | same loop, closed at `f77src/ecosys_core/erosion.f:347` |
| sediment composition between cells, once per hour | `f77src/ecosys_core/erosion.f:353-784` | after the sub-step loop |
| sediment composition across the grid edge, once per hour | `f77src/ecosys_core/erosion.f:792-1042` | also requires a non-zero surface bulk density |

With `IERSNG` equal to -1, 0 or 2 the routine runs empty loops and returns (`f77src/ecosys_core/erosion.f:1045`). In a run without the erosion option, `erosion.f` does nothing.

## What each IERSNG value switches on

The erosion switch is tested in five files (`day.f`, `erosion.f`, `hour1.f`, `redist.f`, `starts.f`). The table lists every test in `f77src/ecosys_core/` (from `git grep IERSNG`), so it is the complete answer to "what does this value turn on".

| Test | Where | What it gates |
|---|---|---|
| `IERSNG.GE.0` | `f77src/ecosys_core/redist.f:5678` | "soil subsidence": layer thickness change from freeze-thaw, on for 0, 1, 2, 3 |
| `IERSNG.EQ.1.OR.IERSNG.EQ.3` | `f77src/ecosys_core/erosion.f:33`, `211`, `339`, `353`, `792` | the whole erosion model |
| same | `f77src/ecosys_core/starts.f:626-628` | sets the suspended sediment `SED` to zero at initialization |
| same | `f77src/ecosys_core/day.f:169-171` | resets the daily sediment accumulator `TSED` |
| same | `f77src/ecosys_core/hour1.f:223-225` | resets the hourly sediment fluxes `XSEDER`, `XSANER`, ... |
| same | `f77src/ecosys_core/redist.f:718`, `1357`, `2407`, `3986`, `5814`, `8129` | boundary sediment loss, net sediment fluxes, the change in the surface layer's mineral and organic pools, the elevation change from erosion, the reset of the bottom layer number |
| `IERSNG.EQ.2.OR.IERSNG.EQ.3` | `f77src/ecosys_core/hour1.f:1098-1122` | computes the erosion parameters and the surface roughness `ZM` (see below) |
| same | `f77src/ecosys_core/hour1.f:1319`, `f77src/ecosys_core/redist.f:5084`, `f77src/ecosys_core/redist.f:5837` | the change in soil organic carbon and the layer thickness change it causes |

## Hazards of the IERSNG values, as written

**IERSNG=1 runs erosion without its parameters.** `erosion.f` runs for 1 or 3, but the parameters it uses, the rain-splash detachability `DETS`, the runoff detachability `DETE`, the transport capacity coefficients `CER` and `XER`, the particle density `PTDSNU` and the settling velocity `VLS`, are assigned only in the block of `hour1.f` that runs for 2 or 3 (`f77src/ecosys_core/hour1.f:1098`, `f77src/ecosys_core/hour1.f:1103-1112`). A search for assignments of these six names finds no other one; the only other references are the checkpoint read and write (`f77src/ecosys_core/routs.f:87-88`, `f77src/ecosys_core/wouts.f:61-62`). With `IERSNG=1` they keep whatever their storage holds, which is zero unless a checkpoint restored them. With all six zero, rain-splash detachment is zero (`f77src/ecosys_core/erosion.f:50-55`), the runoff transport capacity is zero (`f77src/ecosys_core/erosion.f:92`) and so is the settling velocity that drives deposition (`f77src/ecosys_core/erosion.f:71-73`, `f77src/ecosys_core/erosion.f:100-102`), and `SED` starts at zero (`f77src/ecosys_core/starts.f:627`), so nothing is detached or moved. Only `IERSNG=3` runs the erosion model with its parameters computed. This is read from the source and has not been confirmed in a run.

**The overland flow roughness is set only for IERSNG 2 or 3.** The same block assigns `ZM`, the surface roughness used in the runoff velocity of `WATSUB`, `V=R**0.67*SQRT(SLOPE(0))/ZM` (`f77src/ecosys_core/hour1.f:1102`, `f77src/ecosys_core/watsub.f:2788`). `git grep -w ZM` finds no other assignment in `f77src/ecosys_core/` or `f77src/ecosys_driver/` apart from the checkpoint read (`f77src/ecosys_core/routs.f:77`). In a run with `IERSNG` -1, 0 or 1, which includes every shipped example, the divisor is whatever its storage holds. The gfortran flags of this commit include `-finit-local-zero`, which applies to local variables, not to common blocks, and no floating-point trap option (`cmake/Modules/set_up_compilers.cmake:50-60`). How `WATSUB` behaves with that value is documented in [lateral_flow_between_cells.md](../03_soil_water_and_energy/lateral_flow_between_cells.md); the point here is that the erosion switch changes overland flow velocity even when no erosion is computed, and that a deck that turns erosion on with 3 also changes runoff.

**Lateral coupling does not stop surface transport.** The site file's `NCNG=3` is commented as "no connections" between cells (`f77src/ecosys_core/readi.f:55`) and is copied to each cell's `NCN` (`f77src/ecosys_core/readi.f:98`). The subsurface loops start their direction index at `NCN`, so `NCNG=3` leaves only vertical subsurface exchange (`f77src/ecosys_core/trnsfrs.f:4223`, `f77src/ecosys_core/watsub.f:3029`). The surface paths do not test it: the overland flow routing between cells loops over `N=1,2` (`f77src/ecosys_core/watsub.f:2808-2809`), the salt runoff between cells does the same (`f77src/ecosys_core/trnsfrs.f:3597-3598`), and `erosion.f` contains no reference to `NCN`. A transect run that sets `NCNG=3` to uncouple its cells therefore still passes surface runoff, the solutes it carries and, with erosion on, sediment from cell to cell. Its snow drift does worse: it divides by lateral distances that `NCNG=3` leaves unset, and the state turns NaN in the first deep snow ([lateral_flow_between_cells.md](../03_soil_water_and_energy/lateral_flow_between_cells.md)).

## Summary for a run without the salt or erosion option

| File | Active with `ISALTG=0`? | Active with `IERSNG` -1, 0 or 2? | Fully active when |
|---|---|---|---|
| `trnsfrs.f` | no; empty loops only (`f77src/ecosys_core/trnsfrs.f:331`, `1438`, `6316`, `7909`) | not affected | `ISALTG` non-zero |
| `erosion.f` | not affected | no; empty loops only (`f77src/ecosys_core/erosion.f:33`) | `IERSNG=3`; `IERSNG=1` runs it with zero parameters, see above |
