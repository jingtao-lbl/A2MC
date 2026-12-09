**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Soil water and energy (`watsub.f`): topic map, routine structure, time stepping, flux-array direction convention, and the rules a multi-cell hillslope transect deck must get right
**Last verified:** 2026-11-27

# 03 Soil water and energy

This section documents subroutine `WATSUB` (`f77src/ecosys_core/watsub.f:1`), which "calculates energy balances of snow, residue and soil surfaces, freezing, thawing, and heat and water transfer through soil profiles" (`f77src/ecosys_core/watsub.f:3-5`). It is called once per hour by `SOIL`, after `WTHR` and `HOUR1` and before `UPTAKE`, `TRNSFR` and `REDIST` (`f77src/ecosys_driver/soil.f:107`, `f77src/ecosys_driver/soil.f:110`, `f77src/ecosys_driver/soil.f:115`, `f77src/ecosys_driver/soil.f:132`, `f77src/ecosys_driver/soil.f:154`, `f77src/ecosys_driver/soil.f:168`). All paths are relative to the ecosys source root and every line number refers to commit `8e15619314a09668ccac0b515783b023cdb6dab6`. Input variables are named as the readers read them; the readers are documented in [../02_inputs_and_initialization/index.md](../02_inputs_and_initialization/index.md).

## Pages in this section

| Page | What it covers |
|---|---|
| [surface_energy_balance.md](surface_energy_balance.md) | What the canopy and weather hand in; precipitation partition among snow, litter, soil micropores and macropores; snow and litter cover fractions; radiation, boundary-layer resistances and the Richardson correction; the soil-surface and litter energy balances; litter-soil water exchange; rainfall-energy crusting of surface conductivity; litter freeze-thaw |
| [snowpack.md](snowpack.md) | Snow cover, the snowpack sub-cycle, the snow-surface energy balance, meltwater, vapor and heat transfer between snow layers, discharge to litter and soil, snowpack freeze-thaw, snowpack creation and disappearance |
| [vertical_soil_water_and_heat.md](vertical_soil_water_and_heat.md) | The water-retention curve, the conductivity lookup table, the Darcy, Green-Ampt and Richards regime choice, flux limits, macropore (Poiseuille) flow and macropore-micropore exchange, vapor diffusion, thermal conductivity and heat flux, soil freeze-thaw, the in-loop state update and the wetting front |
| [lateral_flow_between_cells.md](lateral_flow_between_cells.md) | The core of a transect run: surface runoff by Manning's equation and its routing by water-surface elevation, snow drift, lateral micropore, macropore, vapor and heat exchange between adjacent cells, the arrays that hold them, how `REDIST` applies them, and a worked 5-cell transect |
| [boundaries_water_table_and_drainage.md](boundaries_water_table_and_drainage.md) | External edges: boundary runoff and run-on, subsurface edge drainage with and without a water table, tile drains, the bottom boundary, the geothermal heat flux, how the water table depth is set and moved, and the site-file boundary multipliers |
| [constants.md](constants.md) | Every hard-coded constant that acts like a parameter in `watsub.f` and the initialization values it depends on, with value, location and what it controls |

## Routine structure

`WATSUB` has five stages. Stage 3 is the only place the hour is sub-stepped.

| Stage | Lines | What it does |
|---|---|---|
| 1 Per-cell setup | `f77src/ecosys_core/watsub.f:103-629` | copies state into local arrays (`VOLW1`, `VOLI1`, `VOLWH1`, `TK1`, snow `VOLS0`, `VOLW0`, `VOLI0`, `TK0`); computes cover fractions, precipitation partition, radiation inputs and boundary-layer conductances |
| 2 Macropore conductances | `f77src/ecosys_core/watsub.f:637-689` | harmonic-mean macropore conductance `AVCNHL` for every east, south and downward face |
| 3 Sub-step loop `DO 3320 M=1,NPH` | `f77src/ecosys_core/watsub.f:693-5125` | 3a per cell (loop `9895`, `f77src/ecosys_core/watsub.f:694-3740`): snowpack, soil surface and litter energy balances, infiltration, surface runoff between cells, snow drift, and water, vapor and heat flux across every internal face; 3b per cell (loop `9595`, `f77src/ecosys_core/watsub.f:3747-4720`): external boundary fluxes, net fluxes, macropore-to-micropore infiltration, soil freeze-thaw; 3c if `M.NE.NPH`, update the local state (`f77src/ecosys_core/watsub.f:4724-5107`); if `M.EQ.NPH`, store the surface-layer fluxes `FLWNU` for `REDIST` (`f77src/ecosys_core/watsub.f:5108-5124`) |

`WATSUB` never assigns the water, ice and heat state (`VOLW`, `VOLI`, `VOLWH`, `VOLIH`, `TKS`, `VHCP`, and the snowpack `VOLSSL`, `VOLWSL`, `VOLISL`, `TKW`); it does update a few slow states of its own, such as the cumulative rainfall energy `ENGYP` (`f77src/ecosys_core/watsub.f:811`) and the boundary-layer resistances. It accumulates hourly fluxes (`FLW`, `FLWX`, `FLWH`, `HFLW`, `FLWR`, `HFLWR`, `QR`, `HQR`, `QS`, `QW`, `QI`, `HQS`, `THAW`, `THAWH`, `HTHAW`, `THAWR`, `HTHAWR`, `XFLWS`, `XFLWW`, `XFLWI`, `XHFLWW`, `XTHAWW`, `FINH`), and `REDIST` adds them to the state at the end of the hour, for example `VOLW(L)=VOLW(L)+TFLW(L)+FINH(L)+TTHAW(L)+TUPWTR(L)+FLU(L)` (`f77src/ecosys_core/redist.f:4430-4431`) and `VOLW(0)=VOLW(0)+FLWR+THAWR+TQR` for the litter layer that holds ponded water (`f77src/ecosys_core/redist.f:3495-3496`). `HOUR1` zeroes these accumulators every hour for columns `NHW..NHE+1`, rows `NVN..NVS+1` and layers `0..NL+1`, so the slots just beyond the east and south edges and below the bottom layer are reset too (`f77src/ecosys_core/hour1.f:176-178`, `f77src/ecosys_core/hour1.f:185-186`, `f77src/ecosys_core/hour1.f:327-330`). The local state updated inside the sub-step loop exists only so that later sub-steps see the effect of earlier ones.

## Time stepping

| Symbol | Value | Meaning | Set at |
|---|---|---|---|
| `NPH` | `NPX` from the options file | sub-steps per hour for water, heat and solute fluxes | `f77src/ecosys_core/starts.f:67`; `NPX` read at `f77src/ecosys_core/reads.f:104`, see [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
| `XNPH` | `1/NPH` | sub-step length in hours; multiplies every rate | `f77src/ecosys_core/starts.f:72` |
| `NPS`, `XNPS` | 10, 0.1 | snowpack sub-cycles per sub-step | `f77src/ecosys_core/starts.f:71`, `f77src/ecosys_core/starts.f:76` |
| `NPR`, `XNPR` | 30, 1/30 | litter sub-cycles per sub-step | `f77src/ecosys_core/starts.f:70`, `f77src/ecosys_core/starts.f:75` |
| `XNPY`, `XNPZ`, `XNPQ` | `XNPH*XNPS`, `XNPH*XNPR`, `XNPZ*XNPS` | time fractions for snowpack, litter, and snow-litter fluxes | `f77src/ecosys_core/starts.f:77-79` |
| `XNPX` | `AMIN1(1.0,20.0*XNPH)` | fraction of a store that one sub-step may move; equals 1 whenever `NPX` is 20 or less | `f77src/ecosys_core/starts.f:82` |
| `XNPA`, `XNPB`, `XNPC` | `XNPX*XNPS`, `XNPX*XNPR`, `XNPX*XNPV` | the same store limit inside the snowpack and litter sub-cycles | `f77src/ecosys_core/starts.f:83-85` |

Every flux is explicit: computed from the temperatures and water contents at the start of the sub-step and then capped. A cap of the form `AMIN1(flux, store*XNPX)` limits the flux to a fraction `XNPX` of the source's water, air space or heat. No equation is solved iteratively: comments such as "solve for soil surface temperature at which energy balance occurs" (`f77src/ecosys_core/watsub.f:2056-2058`) describe one explicit evaluation per sub-step.

## Direction convention for every flux array

A face flux is stored at the cell and layer it flows **into** across that cell's west, north or upper face, and it is positive when it flows east, south or down.

| Index `N` | Direction | Neighbor of source `(L,NY,NX)` | Stored at | Evidence |
|---|---|---|---|---|
| 1 | west to east | `(L,NY,NX+1)` | `FLW(1,L,NY,NX+1)` | `f77src/ecosys_core/watsub.f:3030-3036`, `f77src/ecosys_core/watsub.f:3678` |
| 2 | north to south | `(L,NY+1,NX)` | `FLW(2,L,NY+1,NX)` | `f77src/ecosys_core/watsub.f:3044-3050` |
| 3 | layer above to below | `(L+1,NY,NX)` | `FLW(3,L+1,NY,NX)` | `f77src/ecosys_core/watsub.f:3061-3067` |

The net flux into a layer is the flux on its own face minus the flux on its downstream neighbor's face, `TFLWL(L)=TFLWL(L)+FLWL(N,L)-FLWL(N,next)` (`f77src/ecosys_core/watsub.f:4552-4553`). Surface runoff `QR(N,NN,NY,NX)` adds a second index `NN` because it can flow both ways across a face; see [lateral_flow_between_cells.md](lateral_flow_between_cells.md). `N` and grid geometry: `DLYR(1,L)=DH` and `DLYR(2,L)=DV` are the column and row widths (`f77src/ecosys_core/starts.f:494-497`), `AREA(1,L)=DLYR(3,L)*DLYR(2,L)` and `AREA(2,L)=DLYR(3,L)*DLYR(1,L)` are the lateral face areas, and `AREA(3,L)=DH*DV` is the horizontal area (`f77src/ecosys_core/hour1.f:677-678`, `f77src/ecosys_core/starts.f:498`).

## What a 5-cell transect deck must get right

The full reasoning, with citations, is in [lateral_flow_between_cells.md](lateral_flow_between_cells.md) and [boundaries_water_table_and_drainage.md](boundaries_water_table_and_drainage.md). For one row of five columns:

1. **`NCNG=1`.** It switches on subsurface exchange between cells (`DO 4320 N=NCN(N2,N1),3`, `f77src/ecosys_core/watsub.f:3029`). Surface runoff and snow drift between cells do not test `NCN` and run even with `NCNG=3` (`f77src/ecosys_core/watsub.f:2808`), and with `NCNG=3` on a grid of more than one cell the drift divides by lateral distances that are never set and turns the state NaN ([lateral_flow_between_cells.md](lateral_flow_between_cells.md)).
2. **Compass aspect exactly 90 or 270.** Only then is the north-south slope component zero, so all runoff routed between cells goes east-west (`FSLOPE(1)=1`, `f77src/ecosys_core/starts.f:247-285`). Any other aspect gives the north-south share `FSLOPE(2)` to a direction with no neighbor, where it is not moved.
3. **North and south edges closed for runoff: `RCHQNG=RCHQSG=0`.** In one row every cell is on both edges. For compass 90 the north edge is open (`IRCHG(2,2)=1`, `f77src/ecosys_core/starts.f:248-253`), and with a zero north-south slope the boundary test passes whenever the cell has runoff (`f77src/ecosys_core/watsub.f:4029-4035`), so a non-zero `RCHQNG` drains every cell's ponded water out of its side.
4. **Subsurface edge multipliers chosen per branch.** Without a water table (`IDTBLG=0`) every edge drains by gravity at `K(theta)*0.0098*|SLOPE(N)|`, upslope edges included, and `RCHG*U` and `RCHG*T` multiply it (`f77src/ecosys_core/watsub.f:4145-4151`). With a water table they act as a conductance `RCHGFT/(RCHGFU+1)` (`f77src/ecosys_core/watsub.f:4192-4193`), the north and south faces are active on every cell, and they are the only path to the water table for the three interior cells.
5. **`IERSNG` 2 or 3, or accept an unassigned Manning roughness.** The roughness `ZM` that divides the runoff velocity is assigned only when `IERSNG` is 2 or 3 (`f77src/ecosys_core/hour1.f:1098-1102`) or restored from a checkpoint (`f77src/ecosys_core/routs.f:77`).
6. **Identical layer depths in all five soil files.** Lateral subsurface flow pairs layer `L` of one cell with layer `L` of its neighbor (`N6=L`, `f77src/ecosys_core/watsub.f:3036`), whatever their depths.

## Source surprises

- `WATSUB` runoff velocity divides by `ZM` (`f77src/ecosys_core/watsub.f:2788`), which is assigned only inside `IF(IERSNG.EQ.2.OR.IERSNG.EQ.3)` (`f77src/ecosys_core/hour1.f:1098-1122`). The `st022852` sample site file uses `IERSNG=0` ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)).
- `REDIST` nets the hour's accumulated runoff with the direction flag `IFLBH` of the last sub-step only (`f77src/ecosys_core/redist.f:1701-1703`, `f77src/ecosys_core/watsub.f:4522-4527`); see [lateral_flow_between_cells.md](lateral_flow_between_cells.md).
- The minimum boundary-layer resistance is written `RAM=1.39-03` (`f77src/ecosys_core/watsub.f:77`), which Fortran evaluates as 1.39 minus 3, that is -1.61, so the lower bound `AMAX1(RAM,...)` it provides never binds (`f77src/ecosys_core/watsub.f:1010`, `f77src/ecosys_core/watsub.f:2011`, `f77src/ecosys_core/watsub.f:2207`). `HOUR1` has its own `RAM=2.78E-03` (`f77src/ecosys_core/hour1.f:101`).
- A "mobile" water table (`IDTBLG` 2 or 4) does not respond to the water balance: the water-loss term is commented out or multiplied by `0.0` (`f77src/ecosys_core/redist.f:1161-1170`).
- The water table acts only through lateral edges; the bottom boundary is always gravity drainage (`IF(IDTBL(N2,N1).EQ.0.OR.N.EQ.3)`, `f77src/ecosys_core/watsub.f:4129`).
- Several sub-step temperature updates are discarded when they change by more than 2.5 percent in kelvin (`f77src/ecosys_core/watsub.f:2362-2369`, `f77src/ecosys_core/watsub.f:4816-4818`, `f77src/ecosys_core/watsub.f:4883-4886`, `f77src/ecosys_core/watsub.f:5019-5021`).
