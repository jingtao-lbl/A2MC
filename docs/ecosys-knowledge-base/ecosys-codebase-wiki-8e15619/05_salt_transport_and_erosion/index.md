**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Salt transport and erosion: topic map for `f77src/ecosys_core/trnsfrs.f` (8,261 lines) and `f77src/ecosys_core/erosion.f` (1,046 lines), the switches that turn them on, and what each moves between grid cells
**Last verified:** 2026-11-27

# 05 Salt transport and erosion

This section documents the two optional transport routines of ecosys. `TRNSFRS` moves the salt ions, ion pairs and phosphate complexes that exist only when the salt option is on, and `EROSION` detaches surface soil and carries it with overland flow. Both are called every hour, right after the always-on solute transport `TRNSFR` and right before `REDIST`, which applies their fluxes to the soil state (`f77src/ecosys_driver/soil.f:149-168`). All paths are relative to the ecosys source root, and every line number refers to commit `8e15619314a09668ccac0b515783b023cdb6dab6`.

## The short answer: does either run in my deck?

| File | Switch (site file record 3) | Active when | In a run without the option |
|---|---|---|---|
| `trnsfrs.f` | `ISALTG`, value 2 (`f77src/ecosys_core/readi.f:77`) | `ISALTG` non-zero | does nothing: all executable code is inside four `IF(ISALTG.NE.0)` blocks (`f77src/ecosys_core/trnsfrs.f:331`, `1438`, `6316`, `7909`) |
| `erosion.f` | `IERSNG`, value 3 (`f77src/ecosys_core/readi.f:77`) | `IERSNG` 1 or 3; its parameters are computed only for 2 or 3 (`f77src/ecosys_core/hour1.f:1098`), so only 3 runs it as intended | does nothing for -1, 0 or 2: all executable code is inside five `IF(IERSNG.EQ.1.OR.IERSNG.EQ.3)` blocks (`f77src/ecosys_core/erosion.f:33`, `211`, `339`, `353`, `792`) |

Every site file shipped with this commit sets both switches to zero, so none of the examples runs either routine. A deck for a tundra hillslope that keeps `ISALTG=0` and `IERSNG=0` gets no contribution from these two files; its solutes move through `TRNSFR` alone ([04_gas_and_solute_transport](../04_gas_and_solute_transport/index.md)), and its soil surface still changes elevation with freeze-thaw (`IERSNG.GE.0`, `f77src/ecosys_core/redist.f:5678`).

## Pages in this section

| Page | What it covers |
|---|---|
| [when_salt_and_erosion_run.md](when_salt_and_erosion_run.md) | Where the two switches are read and stored, every test of each in the source, the line ranges of the gated blocks, the full meaning of each `IERSNG` value, and three hazards: `IERSNG=1` runs erosion with unset parameters, the overland flow roughness `ZM` is set only for `IERSNG` 2 or 3, and the lateral-connection option `NCNG=3` does not stop surface transport between cells |
| [salt_solute_fluxes.md](salt_solute_fluxes.md) | What `trnsfrs.f` adds when the salt option is on: the 49 species (12 free ions, 21 complexes and ion pairs, 8 phosphate species in and out of the fertilizer band), the snowpack, litter, micropore and macropore compartments, the 15 pathways in code order, the convective and diffusive flux rules, transport between cells and across the grid edge, constants, inputs and the hand-off to `REDIST` |
| [erosion_and_sediment_transport.md](erosion_and_sediment_transport.md) | `erosion.f` in full: the inputs from `WATSUB` and `HOUR1`, the erodibility parameters, rain-splash and runoff detachment, settling, transport between cells and across the edge, the soil constituents carried with the sediment, how `REDIST` changes the surface layer and its elevation, constants, and four as-written hazards |

## What moves between cells

On a grid of columns `NHW..NHE` and rows `NVN..NVS`, both routines exchange with the east and south neighbours and handle west and north flows from the neighbour's side; a five-cell transect in one row exchanges only east-west.

| Routine | What crosses a cell boundary | Carried by | Stopped by `NCNG=3`? |
|---|---|---|---|
| `TRNSFRS` | salt in overland flow and drifting snow | runoff and snow transfer from `WATSUB`, in proportion to the runoff each neighbour receives (`f77src/ecosys_core/trnsfrs.f:3637-3640`) | no (`f77src/ecosys_core/trnsfrs.f:3597`) |
| `TRNSFRS` | salt in micropore and macropore water, convective and diffusive | soil water fluxes from `WATSUB` and concentration differences | yes (`f77src/ecosys_core/trnsfrs.f:4223`) |
| `EROSION` | suspended sediment, and with it the surface layer's sand, silt, clay, exchangeable ions, precipitates, fertilizer and organic matter | runoff from `WATSUB` (`f77src/ecosys_core/erosion.f:168-170`, `f77src/ecosys_core/erosion.f:391-497`) | no; `erosion.f` never tests `NCN` |

## Related sections

- [02_inputs_and_initialization](../02_inputs_and_initialization/index.md): the site file record that holds both switches ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)), the rain chemistry of the weather file, and the soil file's texture and solute rows.
- [03_soil_water_and_energy](../03_soil_water_and_energy/index.md): `WATSUB`, which computes the runoff, its velocity and the surface water that both routines use.
- [04_gas_and_solute_transport](../04_gas_and_solute_transport/index.md): `TRNSFR`, the always-on transport of gases, dissolved organic matter and the nutrient solutes, of which `TRNSFRS` is the salt counterpart.
- [06_state_update](../06_state_update/lateral_and_boundary_fluxes_in_the_update.md): `REDIST`, which applies the hourly salt and sediment fluxes to the soil state, including the surface elevation change from erosion ([soil_layer_geometry.md](../06_state_update/soil_layer_geometry.md)).
- [08_soil_chemistry](../08_soil_chemistry/index.md): `STARTE` and `SOLUTE`, which create and consume the salt species; their full equilibrium chemistry is switched by the same `ISALTG`.
- [11_outputs_and_checkpoints](../11_outputs_and_checkpoints/index.md): the `SEDIMENT` and `TTL_SALT_DISCHG` output columns.

## How this section was checked

Each gated block was delimited by matching every `IF ... THEN` with its `ENDIF` across continuation lines, not by indentation, and the line ranges above are the matched ones. The claim that a routine does nothing when its switch is off rests on that matching: no executable statement other than loop control, `RETURN`, declarations and the `PARAMETER` statements lies outside the gated blocks. The hazards listed on the pages are read from the source and have not been confirmed in a run, because no shipped example turns either option on.
