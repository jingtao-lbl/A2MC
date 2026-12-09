**Source pin:** ecosys commit 8e15619 (master)
**Scope:** State update: topic map for `REDIST` (`f77src/ecosys_core/redist.f`, 9,423 lines), the routine that applies every hourly flux to the soil, snowpack and surface residue state, moves layer boundaries, performs tillage, and fills the mass-balance totals read by `EXEC`
**Last verified:** 2026-11-27

# 06 State update

`REDIST` is the last process routine of each hour. `SOIL` calls, per hour `J=1..24` (`f77src/ecosys_driver/soil.f:102`), `WTHR`, `HOUR1`, `WATSUB`, `NITRO`, `HFUNC`, `UPTAKE`, `GROSUB`, `EXTRACT`, `SOLUTE`, `TRNSFR`, `TRNSFRS`, `EROSION` and then `REDIST(I,J,NHW,NHE,NVN,NVS)` (`f77src/ecosys_driver/soil.f:107-168`), whose call site is commented "update all soil state variables for water, heat, gas, solute and sediment fluxes" (`f77src/ecosys_driver/soil.f:164-168`). The routine's own header reads "this subroutine updates soil state variables with water, heat, C, N, P, solute fluxes calculated in earlier subroutines" (`f77src/ecosys_core/redist.f:2-5`). Once per day, after the hour loop, `EXEC` checks the balances `REDIST` has accumulated (`f77src/ecosys_driver/soil.f:213`).

Two facts frame everything on these pages. First, the flux routines compute and store fluxes per cell face; `REDIST` is where the stocks change. Second, not every stock changes here: `NITRO` updates the microbial and organic pools in place (`organic_matter_and_litter_state.md`), and the plant routines keep their own pools; `REDIST` receives their exchange with the soil as hourly totals.

All line numbers refer to commit `8e15619314a09668ccac0b515783b023cdb6dab6`. Input-file variables are named as the readers read them and documented in `02_inputs_and_initialization/`. The fluxes applied here are documented in `03_soil_water_and_energy` (`watsub.f`), `04_gas_and_solute_transport` (`trnsfr.f`), `05_salt_transport_and_erosion` (`trnsfrs.f`, `erosion.f`), `07_soil_biology` (`nitro.f`), `08_soil_chemistry` (`solute.f`) and `10_plant_exchange` (`uptake.f`, `extract.f`); what is written out is in `11_outputs_and_checkpoints`.

## Pages

| Page | What it covers |
|---|---|
| [lateral_and_boundary_fluxes_in_the_update.md](lateral_and_boundary_fluxes_in_the_update.md) | the index conventions that turn face fluxes into a net per cell and layer; subsurface flow, overland runoff (two slots and the `IFLBH` gate), snow drift and sediment; which faces are grid edges; every pathway by which water and mass enter or leave the domain; a five-cell transect; eight defects in the lateral and edge code |
| [water_heat_and_ice_state.md](water_heat_and_ice_state.md) | soil water, ice, air-filled porosity, heat capacity and temperature; freeze-thaw; the surface residue layer; the snowpack (snowfall density, compaction, melt-out, re-layering); the 2022 temperature clamps; output diagnostics |
| [soil_layer_geometry.md](soil_layer_geometry.md) | layer boundaries moved by frost heave, erosion, organic C change and ponding; the surface layer number; the fractions with which matter follows a moved boundary; roots left behind |
| [organic_matter_and_litter_state.md](organic_matter_and_litter_state.md) | litterfall and root litter into the residue and soil pools, exudation, dissolved organic matter, erosion and settling of organic matter, organic C totals, tillage mixing and residue incorporation |
| [solute_gas_and_sediment_state.md](solute_gas_and_sediment_state.md) | solutes, gases, bubbles, exchangeable ions, precipitates, salts, conductivity, snowpack solutes, sediment |
| [mass_balance_accounting.md](mass_balance_accounting.md) | stock sums and cumulative totals, the daily check in `EXEC`, ecosystem flux totals such as `TNBP` and `RECO`, and every known break in the balance |

## Order of operations for one cell

`REDIST` loops over columns `NX=NHW..NHE` and rows `NY=NVN..NVS` (`f77src/ecosys_core/redist.f:197-198`) and does, for each cell:

| Step | Lines | Page |
|---|---|---|
| Litterfall to the surface residue; residue demand totals for next hour | `f77src/ecosys_core/redist.f:203-284` | organic matter |
| Settling of solids in pond layers | `f77src/ecosys_core/redist.f:286-507` | solute and sediment |
| Book fluxes across grid edges into cumulative totals | `f77src/ecosys_core/redist.f:509-1124` | lateral and boundary |
| Water-table disturbance and mobile water table | `f77src/ecosys_core/redist.f:1126-1171` | lateral and boundary |
| Zero the net-flux accumulators | `f77src/ecosys_core/redist.f:1173-1440` | |
| Per layer: bubble-connected layer `LG`, water and ice snapshot, net fluxes across all faces, freeze-thaw | `f77src/ecosys_core/redist.f:1444-3194` | lateral and boundary, water |
| Snowpack mass, density, heat, solutes; drift; melt-out | `f77src/ecosys_core/redist.f:3196-3481` | water, solute |
| Surface residue water and heat | `f77src/ecosys_core/redist.f:3483-3542` | water |
| Surface boundary fluxes: precipitation, evaporation, gases, N, P, salts, litterfall totals | `f77src/ecosys_core/redist.f:3544-3779` | mass balance |
| Residue solutes and gases, then net overland runoff | `f77src/ecosys_core/redist.f:3781-3982` | solute |
| Net sediment into the top soil layer | `f77src/ecosys_core/redist.f:3984-4098` | solute and sediment, organic matter |
| Drift solutes into the top snow layer | `f77src/ecosys_core/redist.f:4100-4156` | solute |
| Snowpack and residue stock totals | `f77src/ecosys_core/redist.f:4158-4411` | mass balance |
| Soil layers `NU..NL`: water, ice, heat, litter, DOC, solutes, gases, bubbles, root gas exchange, stock totals, salts, conductivity | `f77src/ecosys_core/redist.f:4413-5440` | water, organic matter, solute, mass balance |
| Snow re-layering | `f77src/ecosys_core/redist.f:5442-5674` | water |
| Soil layer geometry and matter transfer (only if `IERSNG>=0`) | `f77src/ecosys_core/redist.f:5676-8152` | geometry |
| Ecosystem flux totals | `f77src/ecosys_core/redist.f:8153-8165` | mass balance |
| Tillage (solar-noon hour of a tillage day) | `f77src/ecosys_core/redist.f:8180-9274` | organic matter |
| Water and ice content diagnostics; yearly organic C and N profile write | `f77src/ecosys_core/redist.f:9276-9313` | water, organic matter |

## Switches from the input files that change what `REDIST` does

| Switch (as read) | Where read | Effect in `REDIST` | Citation |
|---|---|---|---|
| `ISALTG` (salt option, site file) | `02_inputs_and_initialization/site_and_topography_files.md` | all salt-ion, salt-phosphate and conductivity branches | for example `f77src/ecosys_core/redist.f:652`, `f77src/ecosys_core/redist.f:5128` |
| `IERSNG` (erosion and elevation option, site file) | same | `>=0` enables layer geometry; 1 or 3 erosion; 2 or 3 organic C subsidence | `f77src/ecosys_core/redist.f:5678`, `f77src/ecosys_core/redist.f:5814`, `f77src/ecosys_core/redist.f:5837` |
| `NCNG` (stored `NCN`, lateral connections, site file) | same | 3 removes lateral subsurface exchange from the net sums and the edge bookkeeping | `f77src/ecosys_core/redist.f:856`, `f77src/ecosys_core/redist.f:2654` |
| `IDTBLG` (stored `IDTBL`, water-table type, site file) | same | mobile tables re-anchored each hour; drainage events switch type | `f77src/ecosys_core/redist.f:1150-1171` |
| `ITILL`, `DCORP` (disturbance type and depth, soil management file) | `02_inputs_and_initialization/management_files.md` | types 1 to 20 tillage mixing, 23 and 24 drainage | `f77src/ecosys_core/redist.f:1141`, `f77src/ecosys_core/redist.f:1148`, `f77src/ecosys_core/redist.f:8185-8186` |

## Findings a calibration should know first

1. Hourly temperature changes larger than 2.5 percent in K (about 6.8 K at 273 K) in the surface residue, in soil layer 1 and in the soil surface after snowmelt-out are discarded and the old temperature kept, without booking the energy (`f77src/ecosys_core/redist.f:3462-3464`, `f77src/ecosys_core/redist.f:3506-3509`, `f77src/ecosys_core/redist.f:4487-4489`; commit `763c196`, 2022). Surface temperature targets and freeze-thaw timing can be affected; see `water_heat_and_ice_state.md`.
2. With the sample setting `IERSNG=0`, frost heave and thaw change layer depth every hour while layer contents stay put; compare simulated layers with fixed-depth observations using the current `CDPTH` (`soil_layer_geometry.md`).
3. On a multi-cell grid, cell-to-cell runoff and subsurface flow change state but are never written out; only edge losses are booked. The edge bookkeeping of snow drift reads stale indices for interior cells, so winter runoff columns and the daily water balance of multi-cell runs need care (`lateral_and_boundary_fluxes_in_the_update.md`).
4. Several defects change state, not only accounting: the runoff gate taken from the last sub-step, complex salt runoff, sediment debited from the wrong cell for backward erosion, and solutes dropped when net water flux is zero. All are listed with citations in `mass_balance_accounting.md`; none has been confirmed by a run.
5. In soil (not pond) layers, roots and nodules do not move when layer boundaries move (`f77src/ecosys_core/redist.f:7932`).
