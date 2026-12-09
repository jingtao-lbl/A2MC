**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Gas and solute transport: topic map for `f77src/ecosys_core/trnsfr.f` (three-dimensional fluxes of all non-salt soil solutes and gases, and their exchange with the atmosphere, the surface litter, the snowpack and the grid edges)
**Last verified:** 2026-11-27

# 04 Gas and solute transport

This section documents `SUBROUTINE trnsfr` (`f77src/ecosys_core/trnsfr.f:1`), whose header describes it as the routine that "CALCULATES 3-DIMENSIONAL FLUXES OF ALL SOIL NON-SALT SOLUTES AND GASES" (`f77src/ecosys_core/trnsfr.f:3-4`). It is one 6,330-line subroutine with no internal subroutines or functions; it ends at `f77src/ecosys_core/trnsfr.f:6329-6330`. All paths are relative to the ecosys source root and every line number refers to commit `8e15619314a09668ccac0b515783b023cdb6dab6`. Nothing here is carried over from the EcoSIM wiki.

## Pages in this section

| Page | What it covers |
|---|---|
| [solute_advection_and_diffusion.md](solute_advection_and_diffusion.md) | Subsurface movement of dissolved species between layers and cells: upwind advection with micropore and macropore water flux, aqueous diffusion with tortuosity and dispersion, the band and non-band split, macropore-micropore exchange, subsurface irrigation, and how microbial, root and equilibrium sinks enter the sub-steps |
| [gas_phase_transport_and_soil_atmosphere_exchange.md](gas_phase_transport_and_soil_atmosphere_exchange.md) | Gas-phase diffusion and displacement between layers, air-water exchange inside a layer, soil-surface and litter exchange with the atmosphere (O2, CO2, CH4, N2, N2O, NH3, H2), NH3 volatilization from band and non-band, bubbling, and what happens to O2 supply in a saturated layer |
| [surface_and_runoff_solute_transport.md](surface_and_runoff_solute_transport.md) | Solutes in rain, snow and irrigation, the snowpack and its melt discharge, litter-soil convective and diffusive exchange, the surface macropore-micropore exchange, overland flow, and snow drift |
| [lateral_transport_between_cells.md](lateral_transport_between_cells.md) | How a column couples to its neighbours: grid indices, the direction and sign convention of every flux array, which cell stores a face flux, `NCN`, layer pairing by index, internal lateral fluxes, runoff routing, the east, west, north, south and bottom boundaries, net-flux assembly, and a five-cell transect worked through |
| [constants_and_parameters.md](constants_and_parameters.md) | Every hard-coded constant that acts like a parameter (diffusivities, solubilities, tortuosity and dispersivity coefficients, flux caps, boundary-layer multipliers, the bubbling threshold), and every input-file variable this routine reads, linked to `02_inputs_and_initialization/` |

## Where TRNSFR sits in the hour

`SOIL` calls `TRNSFR` after `SOLUTE` and before `TRNSFRS`, `EROSION` and `REDIST` (`f77src/ecosys_driver/soil.f:154`, `f77src/ecosys_driver/soil.f:158`, `f77src/ecosys_driver/soil.f:162`, `f77src/ecosys_driver/soil.f:168`). `TRNSFRS` adds the salt solutes only when the salt option `ISALTG` is non-zero (`f77src/ecosys_driver/soil.f:156-158`, `f77src/ecosys_core/trnsfrs.f:331`) and is not documented here. `TRNSFR` reads the water fluxes, water and air volumes, tortuosities and air-water exchange coefficients that `WATSUB` computed for each water sub-step (see `03_soil_water_and_energy`), the sinks and sources that `NITRO` (see `07_soil_biology`), `UPTAKE`, `EXTRACT` and `SOLUTE` (see `08_soil_chemistry`) computed for the hour (`f77src/ecosys_core/trnsfr.f:200-229`), and the diffusivities and solubilities that `HOUR1` set at the start of the hour (`f77src/ecosys_core/hour1.f:1773-1795`, `f77src/ecosys_core/hour1.f:1862-1876`).

`TRNSFR` does not change the model state. It copies every gas and solute content into local working arrays with the suffix `2` (declared at `f77src/ecosys_core/trnsfr.f:31-190`, filled at `f77src/ecosys_core/trnsfr.f:258-276` and `f77src/ecosys_core/trnsfr.f:805-862`), moves material between those copies sub-step by sub-step, and adds every sub-step flux to an hourly accumulator with prefix `X`. `REDIST` then applies the hourly accumulators to the real state, for example aqueous CO2 at `f77src/ecosys_core/redist.f:4582-4584` and gaseous CO2 at `f77src/ecosys_core/redist.f:4768` (see `06_state_update`). The accumulators are reset by `HOUR1` (for example `f77src/ecosys_core/hour1.f:303`, `f77src/ecosys_core/hour1.f:355`, `f77src/ecosys_core/hour1.f:1159`, `f77src/ecosys_core/hour1.f:1544`).

## Two nested clocks

| Clock | Count per hour | Index | What runs on it | Citation |
|---|---|---|---|---|
| gas sub-step | `NPG=NPH*NPT` | `MM=1..NPG` | gas-phase diffusion and displacement, air-water exchange in every layer, soil-surface and litter gas exchange, gas sinks | `f77src/ecosys_core/trnsfr.f:870`, `f77src/ecosys_core/starts.f:67-69` |
| water and solute sub-step | `NPH` | `M=MIN(NPH,INT((MM-1)*XNPT)+1)` | everything inside `IF(M.NE.MX)`: solute advection and diffusion, surface aqueous exchange, runoff, snow, macropore-micropore exchange, bubbling, boundary fluxes | `f77src/ecosys_core/trnsfr.f:871`, `f77src/ecosys_core/trnsfr.f:874`, `f77src/ecosys_core/trnsfr.f:1065`, `f77src/ecosys_core/trnsfr.f:3205`, `f77src/ecosys_core/trnsfr.f:5098` |

`NPH` and `NPT` are the options-file values `NPX` and `NPY` (`f77src/ecosys_core/starts.f:67-68`; see `02_inputs_and_initialization/weather_and_options_files.md`); the shipped sample options file uses 30 and 20, so 600 gas sub-steps and 30 solute sub-steps per hour. `MX` records the water step of the previous gas step (`f77src/ecosys_core/trnsfr.f:869`, `f77src/ecosys_core/trnsfr.f:6327`), so a block guarded by `M.NE.MX` runs once per water step. The working copies are updated after every gas sub-step except the last (`f77src/ecosys_core/trnsfr.f:5970`), because `REDIST` applies the hour's totals.

## Array-name grammar

Names are built from a prefix, a species code and a suffix. The species codes are listed at `f77src/ecosys_core/trnsfr.f:204-207` and `f77src/ecosys_core/trnsfr.f:312`.

| Part | Values | Meaning | Citation |
|---|---|---|---|
| prefix `R` | `RCOFLS`, `ROXFLG` | flux in the current sub-step | `f77src/ecosys_core/trnsfr.f:1822-1823` |
| prefix `X` | `XCOFLS`, `XOXFLG` | hourly accumulator, read by `REDIST` | `f77src/ecosys_core/trnsfr.f:1888-1889` |
| prefix `T` | `TCOFLS`, `TOXFLG` | net flux into one cell in the sub-step | `f77src/ecosys_core/trnsfr.f:5764-5767` |
| suffix `2` | `CO2S2`, `OXYG2` | working copy of a content | `f77src/ecosys_core/trnsfr.f:790-792` |
| species | `CO` CO2, `CH` CH4, `OX` O2, `NG` N2, `N2` N2O, `HG` H2, `OC` `ON` `OP` `OA` DOC, DON, DOP, acetate, `N4` NH4, `N3` NH3, `NO` NO3, `NX` NO2, `H1P` HPO4, `H2P` H2PO4 | band species add `B` (`N4B`, `N3B`, `NOB`, `N2B`, `P1B`, `POB`) | `f77src/ecosys_core/trnsfr.f:204-207` |
| `FLS`, `FLW`, `FLB` | micropore flux, non-band or band | | `f77src/ecosys_core/trnsfr.f:4011-4012` |
| `FHS`, `FHW`, `FHB` | macropore flux, non-band or band | | `f77src/ecosys_core/trnsfr.f:4013-4014` |
| `FXS`, `FXB` | macropore-micropore exchange within a layer | | `f77src/ecosys_core/trnsfr.f:4384` |
| `FLG` | gas-phase flux | | `f77src/ecosys_core/trnsfr.f:4586` |
| `DFG` | air-water exchange inside a layer | | `f77src/ecosys_core/trnsfr.f:4637` |
| `DFS`, `DFR` | exchange between the atmosphere and soil-surface water, or litter water | | `f77src/ecosys_core/trnsfr.f:1315`, `f77src/ecosys_core/trnsfr.f:1503` |
| `QRS`, `QRW` | solute in overland flow | | `f77src/ecosys_core/trnsfr.f:2336` |
| `QSS` | solute in drifting snow | | `f77src/ecosys_core/trnsfr.f:2659` |
| `BLS`, `BLW` | solute in the snowpack | | `f77src/ecosys_core/trnsfr.f:1074-1075` |
| `BBL` | bubble flux | | `f77src/ecosys_core/trnsfr.f:4918` |
| `FLZ`, `FBZ` | subsurface irrigation | | `f77src/ecosys_core/trnsfr.f:739` |
| `SK2` | sink from `NITRO`, `UPTAKE`, `SOLUTE` per sub-step | | `f77src/ecosys_core/trnsfr.f:211` |

Units are those of the state variables: contents in g of C, N, O, P or H per cell, gas concentrations in g m-3 of air and aqueous concentrations in g m-3 of water. The atmospheric conversion factors `5.36E-04` (CO2, CH4 as g C), `1.43E-03` (O2), `1.25E-03` (N2, N2O as g N), `6.25E-04` (NH3 as g N) and `8.92E-05` (H2) per ppm make this explicit (`f77src/ecosys_core/hour1.f:144-150`).

## Order of operations inside one gas sub-step

| Step | Block | Lines |
|---|---|---|
| 1 | per cell, on a new water step: reset runoff and snow accumulators, subtract solute sinks from the working copies | `f77src/ecosys_core/trnsfr.f:874-936`, `f77src/ecosys_core/trnsfr.f:947-1037` |
| 2 | per cell, every gas step: subtract gas sinks (O2 from the time-resolved `ROXSK`) | `f77src/ecosys_core/trnsfr.f:937-943`, `f77src/ecosys_core/trnsfr.f:1045-1058` |
| 3 | per cell, on a new water step: snowpack, litter and soil-surface aqueous exchange with the atmosphere, litter-soil exchange, surface macropore-micropore exchange, runoff and snow drift to neighbours | `f77src/ecosys_core/trnsfr.f:1065-2681` |
| 4 | per cell, every gas step: litter air-water exchange, soil-surface gas exchange, soil-surface air-water exchange | `f77src/ecosys_core/trnsfr.f:2704-3142` |
| 5 | per cell, per layer, per direction (east, south, down): subsurface solute fluxes (new water step only), gas fluxes, air-water exchange in the layer below, bubbling | `f77src/ecosys_core/trnsfr.f:3149-4980` |
| 6 | all cells: boundary fluxes at grid edges and the bottom, then net flux per cell | `f77src/ecosys_core/trnsfr.f:4989-5966` |
| 7 | all cells, if not the last gas step: update the working copies | `f77src/ecosys_core/trnsfr.f:5970-6326` |

Because every flux of steps 3 to 6 is computed from the working copies as they stood at the start of the sub-step, and the copies are changed only in step 7, a face flux does not depend on the order in which the two cells on either side of it are visited. The one exception is the sinks of steps 1 and 2, which are subtracted cell by cell inside the cell loop (`f77src/ecosys_core/trnsfr.f:872-873`, `f77src/ecosys_core/trnsfr.f:1052-1058`), so when a lateral flux from cell `NX` to `NX+1` is computed the eastern cell has not yet had its own sinks of that sub-step removed.

## Hand-overs to other sections

| Quantity | Computed in | Section |
|---|---|---|
| water fluxes `FLWM`, `FLWHM`, `FINHM`, `FLWRM`, runoff `QRM`, `QRMN`, snow transfer `QSM`, volumes `VOLWM`, `VOLWHM`, `VOLPM`, air-filled porosity `THETPM` | `watsub.f` | `03_soil_water_and_energy` |
| tortuosity `TORT`, `TORTH` and air-water rate constant `DFGS` | `f77src/ecosys_core/watsub.f:769-783`, `f77src/ecosys_core/watsub.f:870-902` | `03_soil_water_and_energy` |
| boundary-layer conductances `PARG`, `PARR` | `f77src/ecosys_core/watsub.f:614`, `f77src/ecosys_core/watsub.f:719` | `03_soil_water_and_energy` |
| microbial gas and solute sinks `RCO2O`, `RCH4O`, `RN2O`, `XNH4S`, `XOQCS` and O2 sink `ROXSK` | `nitro.f` (for example `f77src/ecosys_core/nitro.f:1312`) | `07_soil_biology` |
| root O2 sink added to `ROXSK` | `f77src/ecosys_core/uptake.f:1825` | (plant uptake) |
| dissolution terms `TRN4S`, `TRNO3`, `TRH2P`, NH3 gas term `TRN3G`, CO2 term `TRCO2` | `solute.f` | `08_soil_chemistry` |
| application of the hourly accumulators, fate of bubbles, surface flux totals `UCO2G`, `HCO2G`, `HOXYG` | `f77src/ecosys_core/redist.f:3569-3596`, `f77src/ecosys_core/redist.f:4808-4840` | `06_state_update` |
| hourly outputs `SOIL_CO2_FLUX`, `O2_FLUX`, `O2_1..O2_15` | `outsh.f` | `11_outputs_and_checkpoints/hourly_outputs.md` |

## Findings a calibrator should know

1. **A saturated layer has no gas phase in the transport.** Gas diffusion and displacement between two layers or cells run only when the air-filled porosity of both exceeds `THETX=1.0E-03` (`f77src/ecosys_core/trnsfr.f:4454-4457`, `f77src/ecosys_core/starts.f:93`), and soil-atmosphere gas exchange only when the top layer does (`f77src/ecosys_core/trnsfr.f:2803-2804`). Below that, O2 reaches a layer only dissolved: by aqueous diffusion, whose O2 coefficient `OLSG=8.57E-06` m2 h-1 is about 7,500 times smaller than the gas-phase `OGSG=6.43E-02` (`f77src/ecosys_core/hour1.f:71-72`), by advection with water, and by plant transport outside this routine. See [gas_phase_transport_and_soil_atmosphere_exchange.md](gas_phase_transport_and_soil_atmosphere_exchange.md).
2. **Cells are coupled layer index to layer index, not by elevation.** Layer `L` of a cell exchanges with layer `L` of its east or south neighbour, or the next non-empty layer below that (`f77src/ecosys_core/trnsfr.f:3162-3188`). See [lateral_transport_between_cells.md](lateral_transport_between_cells.md).
3. **Water entering through a grid edge or the bottom carries no dissolved gas and no organic solute**, and carries NH4, NH3, NO3 and phosphate at the initial soil-solution concentrations without the molar-mass factor used everywhere else (`f77src/ecosys_core/trnsfr.f:5319-5353`, compare `f77src/ecosys_core/trnsfr.f:726` and `f77src/ecosys_core/starte.f:1730`). Overland run-on carries dissolved gases but `COXU=0` makes its O2 zero (`f77src/ecosys_core/trnsfr.f:5193-5197`, `f77src/ecosys_core/starte.f:1652`).
4. **Two diffusivities are swapped at the surface.** In the litter and soil-surface volatilization blocks the N2O transfer coefficient is built from `ZNSGL` (aqueous NH3, `ZNSG=4.00E-06`) and the NH3 coefficient from `ZVSGL` (aqueous N2O, `ZVSG=5.72E-06`) (`f77src/ecosys_core/trnsfr.f:1261-1262`, `f77src/ecosys_core/trnsfr.f:1397-1398`, codes at `f77src/ecosys_core/hour1.f:65-66`); the subsurface code uses them the other way round (`f77src/ecosys_core/trnsfr.f:3502`, `f77src/ecosys_core/trnsfr.f:3509`).
5. **The litter aqueous CO2 diffusivity `CLSGL(0)` is never assigned anywhere in the source.** `HOUR1` sets the other litter diffusivities (`f77src/ecosys_core/hour1.f:2236-2247`) and sets `CLSGL` only for soil layers `NUI..NLI` (`f77src/ecosys_core/hour1.f:1354`, `f77src/ecosys_core/hour1.f:1783`), yet `TRNSFR` uses `CLSGL(0)` for litter CO2 volatilization and litter-soil CO2 diffusion (`f77src/ecosys_core/trnsfr.f:604`, `f77src/ecosys_core/trnsfr.f:1257`, `f77src/ecosys_core/trnsfr.f:1722`). The other references are the declaration (`f77src/ecosys_core/blk11a.h:24`) and soil-layer uses.

The full list of surprises, with their effect, is on each page and collected in [constants_and_parameters.md](constants_and_parameters.md).
