**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `erosion.f`: rain-splash and runoff detachment, deposition, overland sediment transport between cells and across the grid edge, the soil constituents carried with the sediment, the erodibility parameters computed in `hour1.f`, how `REDIST` applies the result, and the as-written hazards
**Last verified:** 2026-11-27

# Erosion and sediment transport (`erosion.f`)

`EROSION` "calculates detachment and overland transport of surface sediment from precipitation in weather file and from runoff in 'WATSUB'" (`f77src/ecosys_core/erosion.f:1-5`). It runs only when the site file's erosion switch `IERSNG` is 1 or 3, and it is fully parameterized only for 3 ([when_salt_and_erosion_run.md](when_salt_and_erosion_run.md)). It works on one quantity per cell during the hour, the suspended sediment `SED` held in the cell's surface water, and turns the hour's sediment fluxes into fluxes of every solid soil constituent at the end of the hour. It moves nothing itself: `REDIST` applies the hourly fluxes to the soil, and the surface water and runoff that carry the sediment come from `WATSUB` ([03_soil_water_and_energy](../03_soil_water_and_energy/index.md)).

## Structure

| Part | Lines | When |
|---|---|---|
| detachment, deposition, transport out of each cell | `f77src/ecosys_core/erosion.f:30-203` | each of the `NPH` sub-steps (`DO 30 M=1,NPH`, `f77src/ecosys_core/erosion.f:30`) |
| sediment across the grid edge and net sediment flux per cell | `f77src/ecosys_core/erosion.f:207-331` | each sub-step |
| update of `SED` | `f77src/ecosys_core/erosion.f:335-344` | each sub-step; loop closes at `f77src/ecosys_core/erosion.f:347` |
| constituents carried between cells | `f77src/ecosys_core/erosion.f:349-786` | once per hour |
| constituents carried across the grid edge | `f77src/ecosys_core/erosion.f:788-1044` | once per hour |

## What it takes from other routines

| Variable | Meaning (source comment) | Set at |
|---|---|---|
| `ENGYPM` | "total energy impact for use in erosion.f" of rain and irrigation on the soil surface in the sub-step | `f77src/ecosys_core/watsub.f:792`, `f77src/ecosys_core/watsub.f:796-813` |
| `QRM`, `QRV` | "runoff, velocity for erosion, solute transfer" | `f77src/ecosys_core/watsub.f:2782`, `f77src/ecosys_core/watsub.f:2791-2793` |
| `QRMN` | the part of the runoff sent to each neighbour or across an edge | `f77src/ecosys_core/watsub.f:2856`, `f77src/ecosys_core/watsub.f:2888`, `f77src/ecosys_core/watsub.f:4076` |
| `XVOLWM`, `XVOLTM`, `XVOLIM` | free surface water, water plus ice, and ice of the cell at the start of the sub-step | `f77src/ecosys_core/watsub.f:4860-4862` |
| `VOLWG` | "ground surface water retention capacity" | comment `f77src/ecosys_core/watsub.f:789` |
| `FSNX` | snow-free fraction of the surface, `1-FSNW` | `f77src/ecosys_core/watsub.f:354` |
| `FMPR` | non-rock, non-macropore fraction of a layer, `(1-ROCK)*(1-FHOL)` from the soil file | `f77src/ecosys_core/readi.f:537` |
| `SLOPE(0)` | surface slope of the cell, from the topography file | [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| `DETS`, `DETE`, `CER`, `XER`, `PTDSNU`, `VLS`, `BKVLNU` | erodibility parameters and the surface layer's solid mass | `f77src/ecosys_core/hour1.f:1076-1112`, next section |

The rain energy is $ENGYD = \max(0,\ 8.95 + 8.44 \ln PRECM)$ for direct precipitation and $ENGYB = \max(0,\ 15.8\sqrt{\min(2.5, ZT)} - 5.87)$ for drip from a canopy of height $ZT$, combined as $ENGYPM = (ENGYD \cdot PRECD + ENGYB \cdot PRECB)\, e^{-2 HV}\, BARE \cdot XNPH$, where $HV$ is the depth of ponded water above the retention capacity and $BARE$ the soil fraction not covered by litter (`f77src/ecosys_core/watsub.f:796-810`; `BARE` defined at `f77src/ecosys_core/watsub.f:349`). This is computed whatever the erosion switch.

## Erodibility parameters (`hour1.f`, IERSNG 2 or 3 only)

Each hour `HOUR1` computes the surface layer's composition and, inside `IF(IERSNG.EQ.2.OR.IERSNG.EQ.3)`, the erosion parameters (`f77src/ecosys_core/hour1.f:1098-1122`):

| Quantity | Formula as written | Line |
|---|---|---|
| surface layer solid mass `BKVLNU` | `BKVLNM + 1.82E-06*ORGC` (mineral mass plus organic matter) | `f77src/ecosys_core/hour1.f:1076-1077` |
| organic mass fraction `CORGM` | `1.82E-06*ORGC/(SAND+SILT+CLAY+1.82E-06*ORGC)` | `f77src/ecosys_core/hour1.f:1083-1086` |
| mean particle size `D50` | `1*CCLAY + 10*CSILT + 100*CSAND + 100*CORGM` | `f77src/ecosys_core/hour1.f:1099-1100` |
| roughness `ZM` | `ZS + 0.041*(1.0E-06*D50)**0.167 + VOLR/AREA` | `f77src/ecosys_core/hour1.f:1101-1102` |
| transport capacity coefficient `CER` | `((D50+5)/0.32)**(-0.6)` | `f77src/ecosys_core/hour1.f:1103` |
| transport capacity exponent `XER` | `((D50+5)/300)**0.25` | `f77src/ecosys_core/hour1.f:1104` |
| rain-splash detachability `DETS` | `1.0E-06*(1+2*(1-CSILT-CORGM))` | `f77src/ecosys_core/hour1.f:1105` |
| cohesion `COHS` | `2 + 10*(CCLAY+CORGM) + 5*(1-exp(-2.0E-06*RTDNT))`, with `RTDNT` the root length density of the surface layer | `f77src/ecosys_core/hour1.f:1106-1107` |
| runoff detachability `DETE` | `0.79*exp(-0.85*max(1, COHS))` | `f77src/ecosys_core/hour1.f:1108` |
| particle density `PTDSNU` | `1.30*CORGM + 2.66*(1-CORGM)` | `f77src/ecosys_core/hour1.f:1109` |
| settling velocity `VLS` | Stokes' law, `3.6E+03*9.8*(PTDSNU-1)*(1.0E-06*D50)**2/(18*VISCWL)`, with water viscosity `VISCWL=VISCW*exp(0.533-0.0267*TCS(0))` | `f77src/ecosys_core/hour1.f:1110-1112` |

`ZS` is 0.020 on a mineral surface and `ZW` (0.01) on open water (`f77src/ecosys_core/hour1.f:1025-1029`, `ZW` at `f77src/ecosys_core/hour1.f:99`). Texture enters through the soil file's sand and silt rows ([soil_file.md](../02_inputs_and_initialization/soil_file.md)) and organic carbon through the initialized soil organic matter. Root density makes the soil more cohesive, so the plant types growing in a cell change its erodibility.

## Each sub-step, each cell

Fractions of the surface water: $FVOLIM = \mathrm{clamp}(XVOLIM/VOLWG)$ (ice), $FVOLWM = \mathrm{clamp}(XVOLWM/VOLWG)$ (liquid), and the erodible fraction $FERSNM = (1-FVOLIM)\,FVOLWM$, each clamped to 0..1 (`f77src/ecosys_core/erosion.f:36-38`). $A$ is the surface area of layer `NU` and $XNPX = \min(1, 20\,XNPH)$ (`f77src/ecosys_core/starts.f:82`) caps detachment at a fraction of the surface layer's mass $BKVL_{NU}$ per sub-step.

1. **Rain-splash detachment**, when the surface is soil, there is rain energy and there is surface water (`f77src/ecosys_core/erosion.f:42-61`): $DETW = DETS\,(1 + 2\,VOLWM_{NU}/VOLA_{NU})$, $DETR = \min\big(BKVL_{NU}\,XNPX,\ DETW \cdot ENGYPM \cdot A \cdot FMPR \cdot FSNX \cdot (1-FVOLIM)\big)$. Wetter surface soil detaches more; snow and ice cover protect it.
2. **Settling from still water**, when the surface water is within the retention capacity, $XVOLTM \le VOLWG$ (`f77src/ecosys_core/erosion.f:65-78`): $DEPI = \max\big(-SEDX,\ -VLS \cdot CSEDD \cdot A \cdot FERSNM \cdot FMPR \cdot XNPH\big)$, with $SEDX = SED + $ the detachment so far and $CSEDD = SEDX/XVOLWM$.
3. **Runoff detachment or deposition**, when water is ponded above the retention capacity (`f77src/ecosys_core/erosion.f:88-113`): stream power $STPR = 100\,QRV\,|SLOPE_0|$ and transport capacity $CSEDX = PTDSNU \cdot CER \cdot \max(0, STPR - 0.4)^{XER}$ (`f77src/ecosys_core/erosion.f:91-92`). Below capacity the flow detaches $DETI = \min\big(BKVL_{NU}\,XNPX,\ DETE\,(CSEDX - CSEDD)\,A \cdot FERSNM \cdot FMPR \cdot XNPH\big)$; above it the excess settles, $DETI = \max\big(-SEDX,\ VLS\,(CSEDX - CSEDD)\,A \cdot FERSNM \cdot FMPR \cdot XNPH\big)$ (`f77src/ecosys_core/erosion.f:94-106`).
4. **Transport out of the cell** with the runoff: $RERSED0 = \min\big(SEDX,\ (SEDX/XVOLWM) \cdot QRM \cdot (1-FVOLIM)\big)$ (`f77src/ecosys_core/erosion.f:121-132`), nothing if there is no runoff or the surface is not soil.
5. **Split among the neighbours** in proportion to the runoff each receives, $RERSED = RERSED0 \cdot QRMN/QRM$, for the east or south neighbour and for the west or north one, each added to the hourly sediment flux `XSEDER` (`f77src/ecosys_core/erosion.f:142-202`; for example `f77src/ecosys_core/erosion.f:168-170`).
6. **Across the grid edge**, the same rule with the edge's runoff, only if the edge's runoff flag `IRCHG` is 1 and its site-file factor `RCHQE`, `RCHQW`, `RCHQS` or `RCHQN` is non-zero (`f77src/ecosys_core/erosion.f:229-310`, test at `f77src/ecosys_core/erosion.f:293-294`). Sediment only leaves: run-on from outside the grid carries none (`f77src/ecosys_core/erosion.f:303-305`).
7. **Update**: the net transport `TERSED` (`f77src/ecosys_core/erosion.f:321-329`) and the detachment and deposition `RDTSED` are added to `SED` (`f77src/ecosys_core/erosion.f:340`).

## Once per hour: what the sediment carries

After the sub-steps, each hourly sediment flux is converted into fluxes of the source cell's surface-layer constituents by the fraction of that layer's solid mass it represents, $FSEDER = \min(1,\ XSEDER/BKVLNU)$ (`f77src/ecosys_core/erosion.f:391` for the east or south neighbour, `f77src/ecosys_core/erosion.f:587` for the west or north one, `f77src/ecosys_core/erosion.f:942` across the edge). Every constituent moves in that same proportion, so eroded material has the composition of the whole surface layer; there is no enrichment of clay or organic matter.

| Constituent group | Arrays carried | Lines |
|---|---|---|
| mineral texture and exchange capacity | sand, silt, clay, CEC, AEC (`XSANER`, `XSILER`, `XCLAER`, `XCECER`, `XAECER`) | `f77src/ecosys_core/erosion.f:392-396` |
| fertilizer pools, band and non-band | NH4, NH3, urea, NO3 | `f77src/ecosys_core/erosion.f:404-411` |
| exchangeable cations and anions | adsorbed NH4 (band and non-band), H, Al, Fe, Ca, Mg, Na, K, HCO3, AlOH2, FeOH2, the R-, R-OH and R-OH2 sites, adsorbed HPO4 and H2PO4 (band and non-band) | `f77src/ecosys_core/erosion.f:424-445` |
| precipitates | Al and Fe hydroxides, calcite, gypsum, Al and Fe phosphates, the three Ca phosphates, band and non-band | `f77src/ecosys_core/erosion.f:457-470` |
| organic matter | microbial C, N and P of every component, functional group and complex; microbial residue; adsorbed organic C, N, P and acetate; solid organic matter of every complex | `f77src/ecosys_core/erosion.f:474-497` |

Dissolved solutes are not part of the sediment: they travel in the runoff water through `TRNSFR` ([04_gas_and_solute_transport](../04_gas_and_solute_transport/index.md)) and, with the salt option, `TRNSFRS` ([salt_solute_fluxes.md](salt_solute_fluxes.md)).

## How REDIST applies it

| Effect | Lines |
|---|---|
| hourly fluxes reset when the hour starts | `f77src/ecosys_core/hour1.f:223-225` |
| net flux per cell: inflows minus outflows of bulk sediment `TSEDER` and of every constituent | `f77src/ecosys_core/redist.f:1357-1432`, `f77src/ecosys_core/redist.f:2407-2644` |
| surface layer pools changed: sand, silt, clay, exchange capacity, fertilizer, exchangeable ions, precipitates, organic matter; daily sediment total `TSED` | `f77src/ecosys_core/redist.f:3986-4098` |
| surface layer thickness changed by $-TSEDER/(BKVLNU/VOLX_{NU})$, so the cell's elevation falls where sediment leaves and rises where it settles | `f77src/ecosys_core/redist.f:5814-5826` |
| bottom layer index reset as layers thicken or thin | `f77src/ecosys_core/redist.f:8129-8147` |
| sediment lost across the grid edge added to `TSEDOU` and the cell's `USEDOU` | `f77src/ecosys_core/redist.f:718-722` |

The same updates, seen from the state-update side, are in [lateral_and_boundary_fluxes_in_the_update.md](../06_state_update/lateral_and_boundary_fluxes_in_the_update.md), [organic_matter_and_litter_state.md](../06_state_update/organic_matter_and_litter_state.md) and [soil_layer_geometry.md](../06_state_update/soil_layer_geometry.md). `USEDOU` is reported as the `SEDIMENT` column of the daily and hourly soil water outputs ([transect_and_multicell_output.md](../11_outputs_and_checkpoints/transect_and_multicell_output.md)). The elevation change feeds back into the next hour's runoff routing, which compares the surface elevations of neighbouring cells (`f77src/ecosys_core/watsub.f:2841-2847`).

## On a hillslope transect

In one row of cells, all sediment moves east-west: the north-south direction has no neighbours (`f77src/ecosys_core/erosion.f:155-158`). Sediment follows the runoff that `WATSUB` routes from a higher to a lower water surface (`f77src/ecosys_core/watsub.f:2840-2856`), so it moves downslope cell by cell and leaves the grid only through an edge whose runoff factor is non-zero. Erosion does not test the lateral-connection option `NCN`, so a run with `NCNG=3` still moves sediment between cells (see [when_salt_and_erosion_run.md](when_salt_and_erosion_run.md)).

## Hard-coded constants

| Name | Value | Where | What it controls |
|---|---|---|---|
| splash wetness factor | 2.0 | `f77src/ecosys_core/erosion.f:50` | increase of splash detachment with surface layer wetness |
| stream power scale | 1.0E+02 | `f77src/ecosys_core/erosion.f:91` | `STPR=100*QRV*SLOPE` |
| stream power threshold | 0.4 | `f77src/ecosys_core/erosion.f:92` | runoff transports nothing below it |
| `FSINK` | 0.01 | `f77src/ecosys_core/erosion.f:22` | declared but not used in `erosion.f` |
| `XNPX` cap | `min(1, 20/NPH)` | `f77src/ecosys_core/starts.f:82` | largest fraction of the surface layer detached per sub-step |
| organic C to mass | 1.82E-06 | `f77src/ecosys_core/hour1.f:1077` | converts `ORGC` to solid mass in `BKVLNU` and `CORGM` |
| `D50` weights | 1, 10, 100, 100 | `f77src/ecosys_core/hour1.f:1099-1100` | particle size of clay, silt, sand and organic matter |
| `CER`, `XER`, `DETS`, `COHS`, `DETE`, `PTDSNU` coefficients | as in the parameter table | `f77src/ecosys_core/hour1.f:1103-1109` | erodibility |
| `VISCW` | 1.0E-06 | `f77src/ecosys_core/hour1.f:99` | water viscosity in the settling velocity |
| `ZS` | 0.020 | `f77src/ecosys_core/hour1.f:1026` | base roughness of a soil surface |
| rain energy coefficients | 8.95, 8.44, 15.8, 2.5, 5.87, 2.0 | `f77src/ecosys_core/watsub.f:797-810` | kinetic energy of direct rain and canopy drip, attenuation by ponded water |

## As-written hazards

These are read from the source and have not been confirmed in a run; none of the shipped examples runs erosion.

1. **`IERSNG=1` leaves the parameters unset.** The erosion model runs but the parameter block above does not, so splash detachment, runoff transport capacity and settling are all zero unless a checkpoint restored the values. Details in [when_salt_and_erosion_run.md](when_salt_and_erosion_run.md).
2. **The east and south composition fluxes of interior cells are zeroed.** In the hourly loop `DO 9450 NN=1,2`, the pass `NN=1` fills the constituent fluxes towards the east or south neighbour, `X*ER(N,2,N5,N4)` (`f77src/ecosys_core/erosion.f:390-497`), and the pass `NN=2` takes the `ELSE` branch of the same `IF(NN.EQ.1)` and sets the same arrays to zero (`f77src/ecosys_core/erosion.f:498-584`), because `N4` and `N5` are set identically for both passes (`f77src/ecosys_core/erosion.f:358-366`). The pass `NN=2` is skipped only for the westernmost column (`f77src/ecosys_core/erosion.f:359-361`). The bulk flux `XSEDER` is not affected, because it was accumulated during the sub-steps (`f77src/ecosys_core/erosion.f:170`). `REDIST` subtracts `XSEDER` and each `X*ER` of the downhill face from the source cell and adds them to the receiver (`f77src/ecosys_core/redist.f:2411-2420`, `f77src/ecosys_core/redist.f:2486-2490`). As written, on a transect ordered west to east, sediment mass and the elevation change it causes move from every cell, but the sand, silt, clay, nutrients and organic matter move only out of the westernmost column. The sub-step flux `RERSED` has the same structure (`f77src/ecosys_core/erosion.f:167-179`).
3. **The west and north edges take their composition from the wrong flux.** Across the edge, the test uses the edge flux `XSEDER(N,NN,M5,M4)` (`f77src/ecosys_core/erosion.f:851-852`) but the fraction uses `XSEDER(N,NN,N5,N4)` (`f77src/ecosys_core/erosion.f:942`). For the east and south edges the two indices coincide; for the west and north edges `M4=NX` or `M5=NY` while `N4=NX+1` or `N5=NY+1` (`f77src/ecosys_core/erosion.f:799-800`, `f77src/ecosys_core/erosion.f:813-817`, `f77src/ecosys_core/erosion.f:825-826`, `f77src/ecosys_core/erosion.f:839-843`), so the fraction is that of the flux into the neighbouring cell. A deck whose west and north runoff factors are zero is not affected.
4. **The edge transport omits the ice factor.** Between cells the sediment leaving is reduced by `(1-FVOLIM)` (`f77src/ecosys_core/erosion.f:128`); across the edge it is not (`f77src/ecosys_core/erosion.f:221`).
