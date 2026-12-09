**Source pin:** ecosys commit 8e15619 (master)
**Scope:** External boundaries in `watsub.f`: which faces are boundaries, boundary runoff and run-on, subsurface edge drainage with and without a water table, tile drains, the bottom boundary, the geothermal heat flux, the water-table depth and how it moves, the 13 site-file boundary values, and the boundary-loss diagnostics
**Last verified:** 2026-11-27

# Boundaries, water table and drainage

After the interior fluxes, `WATSUB` visits every layer of every cell again (loop `9595`, `f77src/ecosys_core/watsub.f:3747-4720`) and computes the exchange across each face that lies on the edge of the grid or below the bottom layer. The water-table depths, their flags and the boundary values come from the site file ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)); `READI` copies every value to every cell, and `WATSUB` applies each one only at its own edge.

## Which faces are boundaries

`DO 9580 N=1,3` and `DO 9575 NN=1,2` (`f77src/ecosys_core/watsub.f:3898-3995`) select, for the source cell `(L,NY,NX)`:

| `N`, `NN` | Edge | Source condition | Flux stored at `(M6,M5,M4)` | `XN` | Values used |
|---|---|---|---|---|---|
| 1, 1 | east | `NX.EQ.NHE` | `(L,NY,NX+1)` | -1 | `RCHQE`, `RCHGEU`, `RCHGET` |
| 1, 2 | west | `NX.EQ.NHW` | `(L,NY,NX)` | +1 | `RCHQW`, `RCHGWU`, `RCHGWT` |
| 2, 1 | south | `NY.EQ.NVS` | `(L,NY+1,NX)` | -1 | `RCHQS`, `RCHGSU`, `RCHGST` |
| 2, 2 | north | `NY.EQ.NVN` | `(L,NY,NX)` | +1 | `RCHQN`, `RCHGNU`, `RCHGNT` |
| 3, 1 | bottom | `L.EQ.NL` | `(L+1,NY,NX)` | -1 | `RCHGFU=RCHGD`, `RCHGFT=1.0` |

With the convention of [index.md](index.md), a positive flux in an east, south or bottom slot and a negative flux in a west or north slot both leave the grid; `XN` converts between them. In a single-row grid every cell is in both row `NVN` and row `NVS`, so every cell has a north and a south boundary.

## Boundary runoff and run-on

For the surface layer and lateral edges only, and only while the ground surface is not deeper than its initial depth `CDPTHI` (`f77src/ecosys_core/starts.f:540`) or the initial surface layer is soil (`CDPTH(NU-1).LE.CDPTHI.OR.BKDS(NUI).GT.ZERO`, `f77src/ecosys_core/watsub.f:4004-4006`); a pond whose bed has subsided loses its runoff edges:

| Case | Condition | Flux | Citation |
|---|---|---|---|
| closed | `IRCHG(NN,N).EQ.0`, or `RCHQF.EQ.0.0`, or no runoff `QRM` | `QR1=0` | `f77src/ecosys_core/watsub.f:4009-4012` |
| runoff | `ALT1>ALT2` and the water surface lies above the natural water table, `CDPTH(NU-1)-DPTHW1<DTBLX` | `QR1=-XN*QRM*RCHQF` | `f77src/ecosys_core/watsub.f:4029-4038` |
| run-on | `CDPTH(NU-1)-DPTHW1>DTBLX`, water table above the water surface | `VX=AMIN1(0,(DTBLX-CDPTH(NU-1)+DPTHW1)*AREA)`, `QRM=VX*XNPX`, `QR1=-XN*QRM*RCHQF` (inflow) | `f77src/ecosys_core/watsub.f:4054-4062` |

`ALT1=ALTG+XVOLT/AREA` is the source water surface and `ALT2=ALTG+VOLWG/AREA-XN*SLOPE(N)*DLYR(N,NUM)` a virtual neighbor one cell-width away along the cell's own slope component, holding water at the retention level (`f77src/ecosys_core/watsub.f:4029-4032`). Runoff through an edge is not multiplied by `FSLOPE`: each open edge with a non-zero `RCHQ` can take up to `QRM*RCHQF`, in addition to the runoff routed to interior neighbors ([lateral_flow_between_cells.md](lateral_flow_between_cells.md)). The run-on branch needs a non-zero `QRM` to pass the first test, but `QRM` is positive only when `XVOLT>VOLWG`, and `VOLWG` was set to hold water up to an emergent water table (`f77src/ecosys_core/hour1.f:1032-1034`). As long as `DTBLX`, `CDPTH(NU-1)` and the surface layer are unchanged since `VOLWG` was last set (it is set only in the `HOUR1` reset block, `f77src/ecosys_core/hour1.f:617-1060`), that makes `CDPTH(NU-1)-DPTHW1<DTBLX` and the run-on branch is not reached; it can act only after the water table or the ground surface has moved without a reset. Snow is never transferred across an edge (`f77src/ecosys_core/watsub.f:4090-4100`).

**Which edges `IRCHG` opens.** `STARTS` sets the flags from the aspect quadrant (`f77src/ecosys_core/starts.f:247-275`); `ASP=450-ASPX` modulo 360, with `ASPX` the compass aspect from the topography file:

| Compass aspect `ASPX` | `ASP` branch | East | West | South | North |
|---|---|---|---|---|---|
| just above 0 to 90 (north-east to east) | `0<=ASP<90` | open | closed | closed | open |
| 271 to 360 and 0 (north-west to north) | `90<=ASP<180` | closed | open | closed | open |
| just above 180 to 270 (south-west to west) | `180<=ASP<270` | closed | open | open | closed |
| just above 90 to 180 (south-east to south) | `270<=ASP<=360` | open | closed | open | closed |

Compass 90 opens the east and north edges, compass 270 the west and south edges. For both, the north-south slope component is zero, so on the open side edge `ALT2=ALTG+VOLWG/AREA` and the runoff test passes whenever the cell has runoff. In a one-row transect `RCHQNG` and `RCHQSG` must be zero, or every cell drains its ponded excess through its side.

## Subsurface edges without a water table, and the bottom

When `IDTBLG=0`, and at the bottom face whatever `IDTBLG` is (`IF(IDTBL(N2,N1).EQ.0.OR.N.EQ.3)`, `f77src/ecosys_core/watsub.f:4129`), each layer drains by gravity (`f77src/ecosys_core/watsub.f:4130-4155`):

| Flux | Equation |
|---|---|
| micropores | `FLWL=AMIN1(VOLW1*XNPX,XN*0.0098*-ABS(SLOPE(N))*CND1*AREA(3,L))*RCHGFU*RCHGFT*XNPH` |
| macropores | `FLWHL=AMIN1(VOLWH1*XNPX,XN*0.0098*-ABS(SLOPE(N))*CNDH1*AREA(3,L))*RCHGFU*RCHGFT*XNPH` |
| heat | `HFLWL=4.19*TK1*(FLWL+FLWHL)` |

`CND1=HCND(N,K1,L)` at the current water content, times `FKSAT` for the top layer. `0.0098` MPa m-1 is the unit gravitational gradient, scaled by the sine of the slope component, so the bottom (with `SLOPE(3)=-1.0`, `f77src/ecosys_core/starts.f:276`) drains at the unsaturated conductivity times `RCHGDG`: `RCHGDG=0` closes the bottom and `RCHGDG=1` is free drainage. Four properties matter for a lateral edge:

- The sign is fixed by `XN` and `ABS(SLOPE(N))`, so an edge drains outward whether it is downslope or upslope; only the multipliers distinguish the two ends of a transect.
- The area is the horizontal area `AREA(3,L)=DH*DV`, not the lateral face area `AREA(N,L)` used by interior faces and by the water-table branch below.
- A face with zero slope component drains nothing, so for compass 90 or 270 the north and south edges of a one-row transect are closed in this branch whatever their multipliers.
- On the west and north edges (`XN=+1`) the flux is negative, so `AMIN1(VOLW1*XNPX, flux)` returns the flux and the cap on available water does not bind.

## Subsurface edges with a water table

When `IDTBLG` is not zero, lateral edges (not the bottom) exchange water with a water table outside the edge. Each layer is tested separately.

**When a layer discharges.** A layer whose midpoint is above the natural water table `DTBLX` and whose matric potential is above hydrostatic equilibrium with it, `PSISM1>0.0098*(DPTH-DTBLX)`, discharges (`IFLGU=0`) unless a deeper layer above the water table is drier than equilibrium or lies below the frozen-ground depth `DPTHA` (`f77src/ecosys_core/watsub.f:3764-3781`). Macropores discharge when their water level `DPTHH` is above the water table and they hold water (`f77src/ecosys_core/watsub.f:3793-3811`; the deeper-layer test is commented out). The tile-drain tests are the same with the artificial water table `DTBLY` and need `IDTBLG` 3 or 4 (`f77src/ecosys_core/watsub.f:3829-3877`).

| Flux | Driving potential | Flux | Citation |
|---|---|---|---|
| micropore discharge to the water table | `PSISWT=AMIN1(0,-PSISA1-0.03*PSISO+0.0098*(DPTH-DTBLX)-0.0098*AMAX1(0,DPTH-DPTHT))`, then minus `PSISWD` if negative | `FLWT=PSISWT*HCND(N,1,L)*AREA(N,L)*(1-AREAU)/(RCHGFU+1)*RCHGFT*XNPH`; `FLWL=XN*FLWT` | `f77src/ecosys_core/watsub.f:4185-4199` |
| macropore discharge | `PSISWTH=-0.03*PSISO+0.0098*(DPTHH-DTBLX)-0.0098*AMAX1(0,DPTHH-DPTHT)`, minus `PSISWD` if negative | `FLWTH=PSISWTH*CNDH1*AREA(N,L)*(1-AREAU)/(RCHGFU+1)*RCHGFT*XNPH`, limited by macropore water | `f77src/ecosys_core/watsub.f:4234-4251` |
| micropore discharge to tile drain | as above with `DTBLY` | as above with `AREAUD` | `f77src/ecosys_core/watsub.f:4278-4289` |
| macropore discharge to tile drain | as above with `DTBLY` | as above with `AREAUD` | `f77src/ecosys_core/watsub.f:4320-4334` |
| micropore recharge from the water table | `PSISUT=AMAX1(0,-PSISA1-0.03*PSISO+0.0098*(DPTH-DTBLX))`, plus `PSISWD` if positive | `FLWU=PSISUT*HCND(N,1,L)*AREA(N,L)*AREAU/(RCHGFU+1)*RCHGFT*XNPH`, limited by air space `VOLP2` | `f77src/ecosys_core/watsub.f:4364-4405` |
| macropore recharge | `PSISUTH=-0.03*PSISO+0.0098*(DPTHH-DTBLX)`, plus `PSISWD` if positive | `FLWUH=PSISUTH*CNDH1*AREA(N,L)*AREAU/(RCHGFU+1)*RCHGFT*XNPH`, limited by `VOLPH2*XNPX` | `f77src/ecosys_core/watsub.f:4426-4453` |

Recharge happens only for layers at or below the water table and above the frozen-ground depth, with the water table itself above that depth (`f77src/ecosys_core/watsub.f:4364-4369`, `f77src/ecosys_core/watsub.f:4426-4430`). `PSISWD=XN*0.005*SLOPE(N)*DLYR(N,L)*(1-DTBLG)` adds the head drop over half a cell along the slope (`f77src/ecosys_core/watsub.f:4186-4187`): it strengthens discharge through the downslope edge and weakens it through the upslope edge, and vanishes when the water table parallels the surface (`DTBLGG=1`). `HCND(N,1,L)` is the saturated lateral conductivity (class 1). `AREAU` and `AREAUD` are the fractions of the layer below the natural and artificial water tables, `AMIN1(1,AMAX1(0,(CDPTH-DTBLX)/DLYR(3)))` (`f77src/ecosys_core/watsub.f:270-283`). `DPTHT` is the depth of the internal (perched) water table diagnosed by `HOUR1` from the air-filled porosity profile (`f77src/ecosys_core/hour1.f:2015-2060`), and `DPTHA` the depth of the top of permanently frozen ground, 9999 if an unfrozen layer lies below (`f77src/ecosys_core/hour1.f:1981-2002`).

**How the two multipliers act here.** `RCHGFT` multiplies the flux and switches the whole water-table exchange off when zero (every test includes `RCHGFT.NE.0.0`). `RCHGFU` enters as `1/(RCHGFU+1)`, a conductance that falls as the value grows. In the no-water-table branch both multiply. The site-file comment calls the `RCHG*T` values "distance to water table (m)" and the `RCHG*U` values "bound condns ... subsurf flow" (`f77src/ecosys_core/readi.f:59-60`); in the water-table branch the code treats the `U` value as the distance-like term and the `T` value as a factor and switch.

**The water table acts only through lateral edges.** The bottom face always uses the gravity form above (`f77src/ecosys_core/watsub.f:4129`). In a one-row transect the three interior cells have no east or west edge, so their only connection to the water table is through their north and south faces, governed by `RCHGNUG`, `RCHGNTG`, `RCHGSUG`, `RCHGSTG`. Setting those `T` values to zero cuts the interior cells off from the water table; leaving them non-zero exchanges water with the water table through both sides of every cell.

## Bottom heat flux

Unless the climate zone is the phytotron code `IETYPG=-2`, the bottom face also conducts heat to a deep source at fixed temperature (`f77src/ecosys_core/watsub.f:4465-4469`): `HFLWL=HFLWL+(TK1(NL)-TKSD)*TCNDG/(DPTHSK-CDPTH(NL))*AREA(3)*XNPH`, with `TCNDG=8.1E-03` MJ m-1 K-1 h-1, `DPTHSK=AMAX1(10.0,CDPTH(NL)+1.0)` m and `TKSD=ATKS+2.052E-04*DPTHSK/TCNDG`, where `ATKS` is the site-file mean annual air temperature `ATCAG` in kelvin and `2.052E-04` MJ m-2 h-1 (0.057 W m-2) a geothermal flux (`f77src/ecosys_core/starts.f:607-611`, `f77src/ecosys_core/starts.f:358-360`).

## Water-table depth

| Quantity | Definition | Citation |
|---|---|---|
| initial depths per cell | `DTBLZ=DTBLI-(ALTZ-ALT)*(1-DTBLG)`, `DTBLD=AMAX1(0,DTBLDI-(ALTZ-ALT)*(1-DTBLG))`, both zero for a cell whose surface layer is water | `f77src/ecosys_core/starts.f:645-656` |
| current natural depth | `DTBLX=DTBLZ` for `IDTBL` 0, 1 or 3; `DTBLX=DTBLZ+CDPTH(NU-1)` for 2 or 4 | `f77src/ecosys_core/hour1.f:1009-1013` |
| current artificial depth | `DTBLY=DTBLD` for `IDTBL` 3 or 4 | `f77src/ecosys_core/hour1.f:1014-1016` |
| each hour, "mobile" tables | `DTBLX=DTBLZ+CDPTH(NU-1)`; `DTBLY=DTBLY-0.0*HVOLO/AREA-0.00167*(DTBLY-DTBLD)` | `f77src/ecosys_core/redist.f:1163-1171` |
| management events | `ITILL=23` resets the natural depth to `DCORP` below the surface; `ITILL=24` installs a tile drain at depth `DCORP` and changes `IDTBL` 1 to 3 or 2 to 4 | `f77src/ecosys_core/redist.f:1141-1159` |

`DTBLI`, `DTBLDI`, `DTBLG`, `IDTBL` are the site-file `DTBLIG`, `DTBLDIG`, `DTBLGG`, `IDTBLG`. So a "mobile" water table keeps a fixed depth below the current ground surface; the terms that would move it with the boundary water loss `HVOLO` are commented out or multiplied by `0.0` (`f77src/ecosys_core/redist.f:1164`, `f77src/ecosys_core/redist.f:1169`). A "stationary" table keeps a fixed depth below the initial datum. With `DTBLGG=0` the table is level across the grid, so upslope cells see a deeper water table; with `DTBLGG=1` it parallels the surface. The `HOUR1` assignments sit in its reset block (`f77src/ecosys_core/hour1.f:617-1060`), which runs at the start of a run and after disturbances such as tillage (`f77src/ecosys_core/redist.f:8190`).

## Boundary-loss diagnostics

| Variable | What it accumulates | Citation |
|---|---|---|
| `URUN`, `CRUN` | water leaving through the runoff edges (`WQRN=XN*QR`) | `f77src/ecosys_core/redist.f:583-588` |
| `UVOLO`, `HVOLO`, `VOLWOU` | water leaving through lateral and bottom subsurface faces, `WO=XN*(FLW+FLWH)` | `f77src/ecosys_core/redist.f:856-863` |
| `HEATOU` | heat leaving through the same faces | `f77src/ecosys_core/redist.f:589-590`, `f77src/ecosys_core/redist.f:857` |
| `QDRAIZ(L)` | per-layer subsurface boundary flux, written by `wrdiag.f` | `f77src/ecosys_core/watsub.f:4154-4155`, `f77src/ecosys_core/watsub.f:4195`, `f77src/ecosys_core/watsub.f:4247`, `f77src/ecosys_core/wrdiag.f:54` |

`QDRAIZ` is updated with `-XN*(FLWL+FLWHL)` in the gravity branch but with `+XN*FLWT` and `+XN*FLWTHL` in the water-table branch. On the east and bottom faces both forms record outflow as positive; on the west and north faces the water-table branch records outflow as negative. Recharge and tile-drain fluxes are not added to it. `HOUR1` resets it every hour (`f77src/ecosys_core/hour1.f:3024`).

## The 13 site-file boundary values

| Site-file variable | Cell variable | Gravity branch (`IDTBLG=0`, and the bottom) | Water-table branch |
|---|---|---|---|
| `RCHQNG`, `RCHQEG`, `RCHQSG`, `RCHQWG` | `RCHQN`, `RCHQE`, `RCHQS`, `RCHQW` | multiply boundary runoff `QRM`; zero closes the edge | same |
| `RCHGNUG`, `RCHGEUG`, `RCHGSUG`, `RCHGWUG` | `RCHGNU`, `RCHGEU`, `RCHGSU`, `RCHGWU` | multiply edge drainage | conductance factor `1/(value+1)` |
| `RCHGNTG`, `RCHGETG`, `RCHGSTG`, `RCHGWTG` | `RCHGNT`, `RCHGET`, `RCHGST`, `RCHGWT` | multiply edge drainage | multiply exchange; zero switches it off |
| `RCHGDG` | `RCHGD` | multiplies bottom drainage, used as `RCHGFU` with `RCHGFT=1.0` | bottom unchanged (always the gravity branch) |

The site-file variables are read at `f77src/ecosys_core/readi.f:78-79` and copied to every cell ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)).

## Boundary settings for a 5-cell west-to-east transect

For one row, compass 90, runoff and subsurface flow leaving at the east end:

| Value | Setting | Reason |
|---|---|---|
| `RCHQEG` | non-zero (1 passes all runoff that reaches the edge) | east edge open for compass 90 |
| `RCHQWG` | any | west edge closed for compass 90 |
| `RCHQNG`, `RCHQSG` | 0 | north edge is open for compass 90 and every cell is on it |
| `RCHGEUG`, `RCHGETG` | non-zero for an outlet at cell 5 | |
| `RCHGWUG`, `RCHGWTG` | `RCHGWTG=0` for a no-flow upslope boundary | without a water table the upslope edge drains outward by the same gravity formula |
| `RCHGNUG`, `RCHGNTG`, `RCHGSUG`, `RCHGSTG` | `IDTBLG=0`: inert for compass 90; `IDTBLG` not zero: the only water-table connection of cells 2 to 4 | see above |
| `RCHGDG` | 0 above an impermeable layer, 1 for free drainage | bottom is gravity drainage in every case |
| `IDTBLG`, `DTBLIG`, `DTBLGG` | as the site's water table requires; with `DTBLGG=0` the table is level and deeper under upslope cells | |
