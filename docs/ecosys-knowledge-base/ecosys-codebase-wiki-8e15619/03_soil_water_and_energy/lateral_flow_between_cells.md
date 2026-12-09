**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Exchange of water, snow and heat between adjacent grid cells in `watsub.f`: surface runoff (Manning velocity, routing by water-surface elevation), snow drift, lateral micropore, macropore, vapor and heat flux, the arrays that hold them, how `REDIST` applies them, and a worked 5-cell west-to-east transect
**Last verified:** 2026-11-27

# Lateral flow between cells

Adjacent cells are coupled in `WATSUB` by six transfers: surface runoff, snow drift, micropore water, macropore water, water vapor, and heat (conduction plus the heat carried by each water transfer). Solutes, gases and sediment ride on the water fluxes in `TRNSFR`, `TRNSFRS` and `EROSION`, which read the per-sub-step fluxes `QRM`, `QRV`, `QRMN`, `QSM`, `FLWM`, `FLWHM` exported here (`f77src/ecosys_core/watsub.f:2791-2793`, `f77src/ecosys_core/watsub.f:2856`, `f77src/ecosys_core/watsub.f:2965`, `f77src/ecosys_core/watsub.f:3682`, `f77src/ecosys_core/watsub.f:3455`). The published description of the Kougarok runs (surface runoff by Manning's equation, subsurface flow by Richards' or Green-Ampt equations) matches the code, with two additions: Darcy flow when both sides are saturated, and Poiseuille macropore flow (see [vertical_soil_water_and_heat.md](vertical_soil_water_and_heat.md)).

## Grid, neighbors and geometry

A run holds columns `NHW..NHE` (west to east) and rows `NVN..NVS` (north to south). Each cell exchanges with its east neighbor `NX+1` (`N=1`) and its south neighbor `NY+1` (`N=2`); the exchange with the west and north neighbors is the same calculation seen from the other cell. Faces on the grid edge are external boundaries ([boundaries_water_table_and_drainage.md](boundaries_water_table_and_drainage.md)).

| Quantity | Definition | Citation |
|---|---|---|
| cell widths | `DLYR(1,L)=DH` (west-east), `DLYR(2,L)=DV` (north-south), from site-file `DHI`, `DVI` | `f77src/ecosys_core/starts.f:494-497` |
| areas | `AREA(3,L)=DH*DV` (horizontal); `AREA(1,L)=DLYR(3,L)*DV` (east face); `AREA(2,L)=DLYR(3,L)*DH` (south face) | `f77src/ecosys_core/starts.f:498`, `f77src/ecosys_core/hour1.f:677-678` |
| center distance | `DIST(N,dest)=0.5*(DLYR(N,src)+DLYR(N,dest))` | `f77src/ecosys_core/starts.f:688` |
| slope components | `SLOPE(0)=AMAX1(1.745E-04,SIN(SL))`; `SLOPE(1)`, `SLOPE(2)` signed east-west and north-south projections; `SLOPE(3)=-1.0` | `f77src/ecosys_core/starts.f:246-276` |
| slope split | `FSLOPE(N)=ABS(SLOPE(N))/(ABS(SLOPE(1))+ABS(SLOPE(2)))`, or 0.5 each on flat ground | `f77src/ecosys_core/starts.f:277-285` |
| elevation | `ALT`, built from the north-west cell with half-widths times slope components ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)); fixed after `STARTS` | `f77src/ecosys_core/starts.f:293-318`, `f77src/ecosys_core/starts.f:435` |
| current ground elevation | `ALTG=ALT-CDPTH(NUM-1)`, following surface subsidence or heave | `f77src/ecosys_core/watsub.f:114` |

For compass aspect 90 (slope falling to the east) `SLOPE(1)=-SLOPE(0)`, `SLOPE(2)=0`, so `FSLOPE(1)=1`, `FSLOPE(2)=0`, and `ALT` falls by `0.5*DH(NX)*SLOPE(0,NX)+0.5*DH(NX+1)*SLOPE(0,NX+1)` from cell `NX` to `NX+1`. Note that `SL` is the topography-file `SL0`; `SLX` is never used.

**Which exchanges the site-file `NCNG` controls.** Subsurface exchange (water, vapor, heat) loops `DO 4320 N=NCN(N2,N1),3` (`f77src/ecosys_core/watsub.f:3029`), so `NCNG=1` enables both lateral directions, `NCNG=2` only north-south, `NCNG=3` none. Surface runoff and snow drift loop `DO 4310 N=1,2` without testing `NCN` (`f77src/ecosys_core/watsub.f:2808`), and so does `REDIST` when it applies them (`DO 8580 N=1,3`, `f77src/ecosys_core/redist.f:1650`). Cells declared unconnected with `NCNG=3` still exchange runoff, and their snow drift breaks. The lateral center distance `DIST` is set in `STARTS` by a loop that also starts at `NCN` (`DO 4320 N=NCN(N2,N1),3`, `f77src/ecosys_core/starts.f:662`, with `DIST` at `f77src/ecosys_core/starts.f:688`), so with `NCNG=3` the east-west and north-south distances are never set, while drift divides by them (`f77src/ecosys_core/watsub.f:2941-2942`). The drift gradient is then not finite, and once a source snowpack is deeper than `DPTHSX` the transfer is not finite either (`f77src/ecosys_core/watsub.f:2943-2946`): the state turns NaN and the run carries on, writing every output and nothing to its log. On a grid of more than one cell, `NCNG=3` is therefore not a way to uncouple cells; run each cell as its own one-cell deck, which has no lateral neighbour. Observed in a run at this commit: a five-cell deck with `NCNG=3` went NaN on day 13 of its first winter whether its cells were flat or sloped, and the same deck with `NCNG=1` did not.

## Surface runoff

### Water available to run off

Ponded water is stored in the surface litter layer `L=0`. `XVOLT` is litter water plus ice above the litter retention capacity `VOLWRX`, and `XVOLW` its liquid part (`f77src/ecosys_core/watsub.f:309-319`, updated each sub-step at `f77src/ecosys_core/watsub.f:4849-4859`). Runoff starts when `XVOLT` exceeds the ground-surface retention capacity `VOLWG` (`f77src/ecosys_core/watsub.f:2784`):

`VOLWD=AMAX1(0.001,0.112*ZS+3.10*ZS**2-0.012*ZS*SLOPE(0))*AREA(3,NU)` and `VOLWG=AMAX1(VOLWD,-(DTBLX-CDPTH(NU-1))*AREA(3,NU))` (`f77src/ecosys_core/hour1.f:1030-1034`). Both are set inside the `HOUR1` block that runs only when the cell's reset flag is on (`IF(IFLGS(NY,NX).NE.0)`, `f77src/ecosys_core/hour1.f:617-1060`): at the start of a run (`f77src/ecosys_core/starts.f:355`), after a checkpoint restart (`f77src/ecosys_core/routs.f:44`), and after tillage, fire or litter removal, and changes to the soil layers (`f77src/ecosys_core/redist.f:8190`, `f77src/ecosys_core/nitro.f:3788`, `f77src/ecosys_core/redist.f:6237`). They are not recomputed every hour.

With `ZS=0.020` m over soil (`f77src/ecosys_core/hour1.f:1025-1026`) the retention is about 3.5 mm. When the natural water table `DTBLX` lies above the ground surface, `VOLWG` grows to hold water up to the water-table level, so a cell with an emergent water table ponds before it runs off.

### Manning velocity and the runoff limit

Per sub-step (`f77src/ecosys_core/watsub.f:2784-2804`):

| Quantity | Equation | Meaning |
|---|---|---|
| `VX` | `XVOLT-VOLWG` | ponded volume above retention (m3) |
| `D` | `VX/AREA(3,0)` | ponded depth (m) |
| `R` | `D/2.828` | hydraulic radius |
| `V` | `R**0.67*SQRT(SLOPE(0))/ZM` | Manning velocity (m s-1) with roughness `ZM` |
| `Q` | `V*D*AREA(3,NUM)*3.6E+03*XNPH` | runoff capacity for the sub-step |
| `QRM` | `AMIN1(Q,VX*XNPX,VOLW1X*XNPX)*XVOLW/XVOLT` | runoff leaving the cell this sub-step (liquid share only) |
| `QRV` | `V` | velocity passed to erosion and solute transport |

Properties of this formulation that a transect deck must account for:

- **The velocity uses the cell's own slope `SLOPE(0)`** (from `SL0`), not the elevation difference between neighbors, and the comment's distance `DIST` (`f77src/ecosys_core/watsub.f:2779`) is not used. Neighbor elevations decide only where the water goes (below).
- **`Q` is multiplied by the cell's horizontal area** `AREA(3,NUM)=DH*DV` where a flow width would be expected. Since `D=VX/AREA`, `Q=V*VX*3.6E+03*XNPH`, which equals the Manning discharge through a width `DV` multiplied by the cell length `DH` in metres. The two agree only for `DH=1` m; for longer cells the cap `VX*XNPX` binds sooner. With `NPX` 20 or less, `XNPX=1` and the cap is the whole ponded excess in one sub-step (`f77src/ecosys_core/starts.f:82`).
- **`ZM` may never be assigned.** `ZM=ZS+ZD50+1.0*VOLR/AREA(3,0)` is computed only inside `IF(IERSNG.EQ.2.OR.IERSNG.EQ.3)` (`f77src/ecosys_core/hour1.f:1098-1102`); the only other statement that sets it reads it from a checkpoint (`f77src/ecosys_core/routs.f:77`). With `IERSNG` equal to -1, 0 or 1 in a fresh run, `V` is divided by whatever the COMMON storage of `ZM` (`f77src/ecosys_core/blk2a.h:8`) holds; if that is zero, `V` and `Q` are infinite and `QRM` reduces to the cap `AMIN1(VX*XNPX,VOLW1X*XNPX)*XVOLW/XVOLT`, while `QRV` passes an infinite velocity to `EROSION` and `TRNSFR`.

### Routing to neighbors by water-surface elevation

For each lateral direction `N` and each side `NN` (`NN=1` east or south, `NN=2` west or north), skipping sides on the grid edge (`f77src/ecosys_core/watsub.f:2808-2830`), the source water surface `ALT1=ALTG+XVOLT/AREA(3,NUM)` is compared with the neighbor's `ALT2=ALTG(nbr)+XVOLT(nbr)/AREA(3,NU(nbr))` (`f77src/ecosys_core/watsub.f:2841-2846`, `f77src/ecosys_core/watsub.f:2877`). If the source is higher (`f77src/ecosys_core/watsub.f:2847-2856`, `f77src/ecosys_core/watsub.f:2878-2888`):

`QRQ1=AMAX1(0,((ALT1-ALT2)*A1*A2-XVOLT2*A1+XVOLT1*A2)/(A1+A2))`, `QR1=AMIN1(QRQ1,QRM)*FSLOPE(N)`, `HQR1=4.19*TK1(0)*QR1`

with `A1`, `A2` the two horizontal areas and `TK1(0)` the source litter temperature. `QRQ1` is labelled "equilibrium runoff". Because `ALT1` and `ALT2` already include the ponded depths, for equal areas it equals `A*(ALT1-ALT2)/2+(XVOLT1-XVOLT2)/2`, larger than the `A*(ALT1-ALT2)/2` that would level the two water surfaces; the `QRM` cap usually governs.

Runoff can leave a cell through both sides of a direction in the same sub-step, each side taking up to `QRM*FSLOPE(N)`. Water goes only to a neighbor whose water surface is lower, so a cell whose water surface is below both neighbors' keeps its ponded water, and a cell above both can lose up to twice `QRM*FSLOPE(N)` in one sub-step.

| Array | Slot | Holds | Set at |
|---|---|---|---|
| `QR1(N,2,NY,NX+1)` | `NN=2` of the east (south) neighbor | runoff from `NX` flowing east (south) into `NX+1`, positive | `f77src/ecosys_core/watsub.f:2852` |
| `QR1(N,1,NY,NX-1)` | `NN=1` of the west (north) neighbor | runoff from `NX` flowing west (north) into `NX-1`, positive | `f77src/ecosys_core/watsub.f:2884` |
| `QR`, `HQR` | same slots | hourly sums of `QR1`, `HQR1` | `f77src/ecosys_core/watsub.f:2854-2855`, `f77src/ecosys_core/watsub.f:2886-2887` |
| `QRMN` | same slots | per-sub-step copy for `TRNSFR` and `EROSION` | `f77src/ecosys_core/watsub.f:2856`, `f77src/ecosys_core/watsub.f:2888` |
| `IFLBM(M,N,NN,...)` | same slots | 0 tells the netting below to subtract the slot from the budget of the cell to its west (north), 1 tells it not to; `IFLBH` is its value in the last sub-step | `f77src/ecosys_core/watsub.f:2857`, `f77src/ecosys_core/watsub.f:2869`, `f77src/ecosys_core/watsub.f:2889`, `f77src/ecosys_core/watsub.f:2897`, `f77src/ecosys_core/watsub.f:2905-2910`, `f77src/ecosys_core/watsub.f:4522-4527` |

At the grid edges the same slots carry the boundary exchange: the east-edge outflow of cell `NHE` is in `QR1(1,1,NY,NHE+1)` (positive out) and the west-edge exchange of cell `NHW` in its own `QR1(1,2,NY,NHW)` (negative out) ([boundaries_water_table_and_drainage.md](boundaries_water_table_and_drainage.md)).

### Net runoff per cell

Per sub-step, for each direction (`f77src/ecosys_core/watsub.f:4495-4532`):

`TQR1(cell)=TQR1+QR1(N,1,cell)+QR1(N,2,cell)` minus `QR1(N,NN,east-or-south neighbor)` for each `NN` whose flag `IFLBM` is 0, minus `QR1(N,1,west-or-north neighbor)`.

`TQR1` is added to the litter water of the cell (`f77src/ecosys_core/watsub.f:4840-4843`) and `THQR1` to its heat (`f77src/ecosys_core/watsub.f:4880-4881`).

## Snow drift

Between a cell and its east (south) neighbor (`f77src/ecosys_core/watsub.f:2938-2965`):

`SS=(ALTS1-ALTS2)/DIST`, with `ALTS=ALTG+DPTHS` the snow-surface elevation; `QSX=SS/AMAX1(1.0,DIST)*XNPH`. `DIST` is the lateral center distance, which `STARTS` sets only for the directions `NCNG` connects, so on a grid of more than one cell drift needs `NCNG=1` (or 2 for north-south only); see the `NCNG` paragraph above.

If `SS>0` and the source snowpack is deeper than `DPTHSX=0.075` m, the fraction `QSX` of the source's top-layer snow `VOLS0(1)`, water `VOLW0(1)` and ice `VOLI0(1)` moves to the neighbor, with heat at the source snow temperature; if `SS<0` and the neighbor is deeper than `DPTHSX`, the neighbor's top layer moves back (negative `QS1`). The transfer is stored at the destination as `QS1(N,NY,NX+1)`, `QW1`, `QI1`, `HQS1`, summed hourly into `QS`, `QW`, `QI`, `HQS`, and netted as `TQS1=QS1(N,cell)-QS1(N,east)` (`f77src/ecosys_core/watsub.f:4529-4532`). Drift moves snow down any snow-surface gradient, on a fraction per hour equal to gradient over distance (distance at least 1 m).

## Subsurface exchange

### Layer pairing

For `N=1` and `N=2` the destination layer is the same index, `N6=L` (`f77src/ecosys_core/watsub.f:3036`, `f77src/ecosys_core/watsub.f:3050`), moved deeper only if that layer has no volume in the neighbor (`DO 1100 LL=N6,NL(NY,NX)`, `f77src/ecosys_core/watsub.f:3073-3079`). Layers are paired by index, not by depth or elevation. Both layers must be at or below the surface layer of their cells (`f77src/ecosys_core/watsub.f:3091-3092`).

### Driving potential and conductance

The flux equation is the one used for vertical faces ([vertical_soil_water_and_heat.md](vertical_soil_water_and_heat.md)), with the lateral quantities:

| Term | Lateral form | Citation |
|---|---|---|
| total potential | `PSIST=PSISM1+PSISH+PSISO`, gravitational `PSISH=0.0098*(ALT-DPTH(L))` | `f77src/ecosys_core/watsub.f:3328-3329`, `f77src/ecosys_core/hour1.f:1933` |
| conductivity | `HCND(1,K,L)` or `HCND(2,K,L)`, built from the soil-file lateral `SCNH` | `f77src/ecosys_core/watsub.f:3315-3320`, `f77src/ecosys_core/hour1.f:943` |
| conductance | `AVCNDL=2*CND1*CNDL/(CND1*DH(nbr)+CNDL*DH(src))` (with `DV` for `N=2`) | `f77src/ecosys_core/watsub.f:3351-3353` |
| face area | `AREA(1,L)` of the source: source layer thickness times `DV` | `f77src/ecosys_core/watsub.f:3368` |
| flux | `FLQX=AVCNDL*(PSIST1-PSISTL)*AREA(N,L)*XNPH`, either sign; limits, saturation excess and regimes as for vertical faces | `f77src/ecosys_core/watsub.f:3368-3414` |

For two identical cells and identical layer depths, `AVCNDL=K/DIST` and the gravitational part of the potential difference is `0.0098*(ALT1-ALT2)`, so the lateral flux is Darcy's law with a hydraulic gradient equal to the slope sine along the transect, plus the matric and osmotic differences. `PSISH` uses the fixed elevation `ALT`, while runoff routing uses `ALTG`, which follows surface change.

### Macropores, vapor and heat

Lateral macropore flow uses `FLWHX=AVCNHL*(PSISH1-PSISHL)*AREA(N,L)*XNPH`, driven by gravity plus the water level in each macropore, in either direction (`f77src/ecosys_core/watsub.f:3437-3447`). Vapor diffuses down the vapor-density gradient and heat is conducted with the series thermal conductance `ATCNDL`, both across `AREA(N,L)` and `DIST`, and the heat carried by each water flux is added (`f77src/ecosys_core/watsub.f:3493-3529`, `f77src/ecosys_core/watsub.f:3573-3654`). All are stored at the destination: `FLW(N,L,NY,NX+1)`, `FLWX`, `FLWH`, `HFLW` (`f77src/ecosys_core/watsub.f:3678-3682`). Two blocks to stop lateral flow for a soil-warming experiment are commented out (`f77src/ecosys_core/watsub.f:3038-3042`, `f77src/ecosys_core/watsub.f:3052-3056`).

## From fluxes to state

| Where | Runoff | Subsurface | Citation |
|---|---|---|---|
| `WATSUB`, each sub-step except the last | `TQR1` netted with that sub-step's flags `IFLBM`, added to local litter water | `TFLWL(L)=FLWL(N,L)-FLWL(N,next)` summed over `N`, added to local layer water | `f77src/ecosys_core/watsub.f:4495-4574`, `f77src/ecosys_core/watsub.f:4839-4843`, `f77src/ecosys_core/watsub.f:4932-4933` |
| `REDIST`, end of hour | `TQR=QR(N,1,cell)+QR(N,2,cell)`, minus `QR(N,NN,east)` where `IFLBH=0`, minus `QR(N,1,west)`; `VOLW(0)=VOLW(0)+FLWR+THAWR+TQR` | `TFLW=FLW(N,L)-FLW(N,next)`; `VOLW=VOLW+TFLW+FINH+TTHAW+TUPWTR+FLU` | `f77src/ecosys_core/redist.f:1681-1728`, `f77src/ecosys_core/redist.f:3495-3496`, `f77src/ecosys_core/redist.f:2669-2675`, `f77src/ecosys_core/redist.f:4430-4431` |

**The hourly runoff netting uses the last sub-step's flags.** `REDIST` decides whether to subtract the hour's `QR` in each east (south) neighbor slot from the flag `IFLBH`, which `WATSUB` copies from the last sub-step only (`f77src/ecosys_core/watsub.f:4522-4527`, `f77src/ecosys_core/redist.f:1701-1703`). The flag of slot `QR(N,2,NX+1)` is 0 when cell `NX` ran off east or had no runoff, and 1 when it had runoff but its neighbor's water surface was higher (`f77src/ecosys_core/watsub.f:2857`, `f77src/ecosys_core/watsub.f:2869`, `f77src/ecosys_core/watsub.f:2905`); the flag of slot `QR(N,1,NX+1)`, which holds westward runoff from `NX+2`, is 1 only when that flow happened (`f77src/ecosys_core/watsub.f:2889`). So the hourly net equals the sum of the sub-step nets only when the flags do not change within the hour. If cell `NX` runs off east early in the hour and ends the hour ponded against a higher neighbor, `REDIST` does not remove that hour's eastward runoff from `NX`, which `NX+1` still receives. If `NX+2` runs off west early in the hour but not in the last sub-step, `REDIST` removes that runoff from `NX` as well as from `NX+2`. In a transect with standing water or flow that reverses within the hour, check runoff conservation with a whole-grid water balance rather than assume it.

## Worked example: a 5-cell west-to-east transect

One row (`NVN=NVS=1`), columns 1 to 5, compass aspect 90 in every cell, so the surface falls to the east and `ALT(1)>ALT(2)>...>ALT(5)`.

| Exchange | Cell 1 | Cells 2 to 4 | Cell 5 | Governing site-file values |
|---|---|---|---|---|
| runoff, east-west | to cell 2 (and back from it if its water surface is higher) | both neighbors by water-surface elevation | from cell 4; out of the east edge | `RCHQEG` for the east edge; the west edge is closed for compass 90 (`IRCHG(2,1)=0`, `f77src/ecosys_core/starts.f:251`) |
| runoff, north-south | no neighbor; `FSLOPE(2)=0`, nothing is routed internally; north edge open | same | same | `RCHQNG` (open edge, should be 0), `RCHQSG` (closed edge for compass 90) |
| snow drift | down the snow-surface gradient to and from cell 2; none across edges | both neighbors | from cell 4 | none (the edge drift slots are only ever set to zero, `f77src/ecosys_core/watsub.f:4090-4100`) |
| subsurface, east-west | layer `L` to layer `L` of cell 2; west edge boundary | both neighbors | from cell 4; east edge boundary | `NCNG=1`; `RCHGWUG`, `RCHGWTG`, `RCHGEUG`, `RCHGETG` |
| subsurface, north-south | north and south edge boundaries | same | same | `RCHGNUG`, `RCHGNTG`, `RCHGSUG`, `RCHGSTG` |
| bottom | gravity drainage | same | same | `RCHGDG` |

**Deck checklist for the lateral exchange.**

1. `NCNG=1` (`f77src/ecosys_core/watsub.f:3029`). With 2 the transect's east-west subsurface exchange is off; with 3 all subsurface exchange is off, runoff continues, and snow drift divides by distances that are never set, so the state turns NaN in the first deep snow (the `NCNG` paragraph above).
2. Compass aspect 90 (or 270) in the topography file for every cell. Any other aspect gives `FSLOPE(2)>0`, and that share of each cell's runoff has no neighbor to go to in a one-row grid; the boundary edges, not `FSLOPE`, then decide whether it leaves.
3. Slopes `SL0` per cell set both the elevation step between cells (subsurface gradient, routing) and the Manning velocity of each cell.
4. Identical layer boundaries `CDPTH` in the five soil files, because layers are paired by index.
5. Cell widths `DHI` near 1 m make the Manning `Q` dimensionally consistent; long cells make the `VX*XNPX` cap govern runoff.
6. `IERSNG` 2 or 3 so that `ZM` is computed; otherwise check that the build zero-fills COMMON and accept capped runoff with an infinite `QRV`.
7. `RCHQNG=RCHQSG=0` and the north-south subsurface values set deliberately; see [boundaries_water_table_and_drainage.md](boundaries_water_table_and_drainage.md).

## Values read from input files

| Process | Fortran variable as read | File and page |
|---|---|---|
| grid extent | `NHW`, `NVN`, `NHE`, `NVS` | runscript, [runscript_and_file_roles.md](../02_inputs_and_initialization/runscript_and_file_roles.md) |
| cell widths | `DHI`, `DVI` | site file records 5, 6, [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| lateral connection | `NCNG` | site file record 3, [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| roughness switch | `IERSNG` | site file record 3, [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| aspect, slope | `ASPX`, `SL0` | topography file, [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| lateral conductivity | `SCNH` | soil file row 7, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| layer boundaries | `CDPTH` | soil file row 2, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| roughness inputs | `CSAND`, `CSILT`, surface litter `RSC` | soil file, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| sub-step count | `NPX` | options file, [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
