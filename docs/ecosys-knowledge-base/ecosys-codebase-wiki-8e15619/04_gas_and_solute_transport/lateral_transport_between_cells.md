**Source pin:** ecosys commit 8e15619 (master)
**Scope:** How `trnsfr.f` couples grid cells: indices and direction codes, where each face flux is stored and its sign, the lateral-connection switch `NCN`, layer pairing, internal lateral solute and gas fluxes, overland flow and snow drift between cells, the east, west, north, south and bottom boundaries, net-flux assembly, and a five-cell hillslope transect
**Last verified:** 2026-11-27

# Lateral transport between cells

## Indices and directions

A deck is a rectangle of cells, columns `NX=NHW..NHE` from west to east and rows `NY=NVN..NVS` from north to south (`f77src/ecosys_core/trnsfr.f:872-873`; grid limits on `02_inputs_and_initialization/index.md`), each with layers from the top soil layer `NU` (or the current top `NUM`) to the bottom `NL`. The direction index `N` is 1 for east-west, 2 for north-south and 3 for vertical (`f77src/ecosys_core/starts.f:641`). Cell widths come from the site file, `DLYRI(1)=DH` and `DLYRI(2)=DV` (`f77src/ecosys_core/starts.f:494-495`; `DHI` and `DVI` on `02_inputs_and_initialization/site_and_topography_files.md`), and the face areas are `AREA(1)=DLYR(3)*DLYR(2)`, `AREA(2)=DLYR(3)*DLYR(1)`, `AREA(3)=DLYR(1)*DLYR(2)` (`f77src/ecosys_core/starts.f:498`, `f77src/ecosys_core/starts.f:536-537`, recomputed each hour at `f77src/ecosys_core/hour1.f:677-678`).

## The storage and sign convention

Every subsurface face flux is stored at the cell-layer on the east, south or lower side of the face and is positive toward increasing index, that is eastward, southward or downward.

| Evidence | Citation |
|---|---|
| for each source `(N3,N2,N1)=(L,NY,NX)` the destination is `(L,NY,NX+1)` for `N=1`, `(L,NY+1,NX)` for `N=2`, `(L+1,NY,NX)` for `N=3` | `f77src/ecosys_core/trnsfr.f:3158-3182` |
| the flux is written to the destination's slot, for example `RCOFLS(N,N6,N5,N4)` | `f77src/ecosys_core/trnsfr.f:4044`, `f77src/ecosys_core/trnsfr.f:4591` |
| a positive water flux `FLWM(M,N,N6,N5,N4)` moves the source's content | `f77src/ecosys_core/trnsfr.f:3273-3303` |
| a cell's net flux is its own slot minus the slot of its east, south or lower neighbour, `TCOFLS(N3)=TCOFLS(N3)+RCOFLS(N,N3,N2,N1)-RCOFLS(N,N6,N5,N4)` | `f77src/ecosys_core/trnsfr.f:5803-5804`, `f77src/ecosys_core/trnsfr.f:5939-5940` |

So `RCOFLS(1,L,NY,NX)` is the dissolved CO2 that crossed the west face of `(L,NY,NX)` from `(L,NY,NX-1)`, `RCOFLS(3,L,NY,NX)` the flux across its top face from the layer above, and `RCOFLS(3,NU,NY,NX)` the flux from the litter into the top layer (`f77src/ecosys_core/trnsfr.f:1867`). Each internal face is computed once, from the west, north or upper cell (`f77src/ecosys_core/trnsfr.f:3157-3182`). The water fluxes from `WATSUB` follow the same convention and the same pairing (`f77src/ecosys_core/watsub.f:3029-3050`; see `03_soil_water_and_energy`).

| Flux family | Array | Stored at | Positive | Citation |
|---|---|---|---|---|
| micropore solute, non-band and band | `R*FLS(N,L,NY,NX)`, `R*FLW`, `R*FLB` | east, south or lower cell-layer | east, south, down | `f77src/ecosys_core/trnsfr.f:4044-4061` |
| macropore solute | `R*FHS`, `R*FHW`, `R*FHB` | same | same | `f77src/ecosys_core/trnsfr.f:4062-4079` |
| gas | `R*FLG(N,L,NY,NX)` | same; `R*FLG(3,NU)` is the atmosphere-to-soil flux | same; into the soil at the surface | `f77src/ecosys_core/trnsfr.f:4591-4597`, `f77src/ecosys_core/trnsfr.f:2928-2934` |
| overland flow | `RQR*(N,NN,NY,NX)` | the receiving cell; `NN=2` for flow arriving from the west or north neighbour, `NN=1` for flow arriving from the east or south neighbour | into the receiving cell | `f77src/ecosys_core/trnsfr.f:2426`, `f77src/ecosys_core/trnsfr.f:2494` |
| snow drift | `RQS*(N,NY,NX)` | the east or south cell of the face | east, south | `f77src/ecosys_core/trnsfr.f:2626`, `f77src/ecosys_core/trnsfr.f:5671` |

## The lateral switch NCN and layer pairing

The direction loop starts at `NCN`: `DO 120 N=NCN(N2,N1),3` (`f77src/ecosys_core/trnsfr.f:3157`). `NCN` is the site-file value `NCNG`, "1:lateral connections between grid cells,3:no connections" (`f77src/ecosys_core/readi.f:55`, `f77src/ecosys_core/readi.f:77`, `f77src/ecosys_core/readi.f:98`). With `NCNG=1` both east-west and north-south faces are computed, with 2 only north-south, with 3 only vertical. The same switch gates the lateral boundary fluxes and the lateral terms of the net flux (`f77src/ecosys_core/trnsfr.f:5265`, `f77src/ecosys_core/trnsfr.f:5775`).

Cells are coupled layer index to layer index. A lateral face pairs layer `L` of the source with layer `L` of the neighbour, `N6=L` (`f77src/ecosys_core/trnsfr.f:3164`, `f77src/ecosys_core/trnsfr.f:3172`); if that layer has no soil volume the search moves down to the first layer that has (`f77src/ecosys_core/trnsfr.f:3183-3189`). Elevation does not enter the pairing. On a slope, layer 5 of an upslope cell exchanges with layer 5 of the downslope cell even though the two sit at different heights; any effect of elevation reaches the solutes only through the water fluxes that `WATSUB` computes. A face is used only if the source has volume and both layers lie between their cell's current top `NUM` and bottom `NL` (`f77src/ecosys_core/trnsfr.f:3202-3204`); otherwise all its lateral fluxes are set to zero (`f77src/ecosys_core/trnsfr.f:4738-4798`, `f77src/ecosys_core/trnsfr.f:4799-4858`).

## Internal lateral fluxes

A lateral face carries exactly what a vertical face carries, by the same code (`f77src/ecosys_core/trnsfr.f:3255-4629`):

| Process | Lateral form | Citation |
|---|---|---|
| upwind advection of every dissolved species in micropores and macropores | uses the lateral water fluxes `FLWM(M,1..2,...)`, `FLWHM(M,1..2,...)`, capped at `VFLWX=0.5` of the upwind content | `f77src/ecosys_core/trnsfr.f:3273-3341`, `f77src/ecosys_core/trnsfr.f:3582-3734` |
| aqueous diffusion and dispersion | conductance `(D*TORTL+DISP*MIN(VFLWX,ABS(FLWM/AREA)))*XDPTH`, with `XDPTH=AREA/DIST` and `DIST` half the sum of the two cell widths | `f77src/ecosys_core/trnsfr.f:3492-3550`, `f77src/ecosys_core/starts.f:688-690` |
| gas diffusion | series conductance of the two half-cells, `2*THETPM**2*POROQ/POROS*AREA(N)/DLYR(N)*Dg` each, so the half-width of each cell is the path length | `f77src/ecosys_core/trnsfr.f:4471-4504` |
| gas displacement by water | gas pushed opposite to the lateral water flux | `f77src/ecosys_core/trnsfr.f:4554-4582` |

Two lateral-specific rules. Air-water exchange and macropore-micropore exchange inside a layer are computed only on vertical faces (`f77src/ecosys_core/trnsfr.f:4167`, `f77src/ecosys_core/trnsfr.f:4644`), so a lateral face carries only transport. And `XDPTH` and `DISP` keep the geometry of start-up (`f77src/ecosys_core/starts.f:688-690` is their only assignment), whereas the gas conductance reads the current `AREA` and `DLYR` (`f77src/ecosys_core/trnsfr.f:4471-4476`). Details of each process are on [solute_advection_and_diffusion.md](solute_advection_and_diffusion.md) and [gas_phase_transport_and_soil_atmosphere_exchange.md](gas_phase_transport_and_soil_atmosphere_exchange.md).

## Overland flow and snow drift between cells

For each cell the surface loop visits the faces `N=1,2` and, for each, the east or south neighbour (`NN=1`) and the west or north neighbour (`NN=2`), skipping a neighbour that is outside the grid (`f77src/ecosys_core/trnsfr.f:2387-2409`). The cell's runoff solute `RQR*0` (from layer-0 water, see [surface_and_runoff_solute_transport.md](surface_and_runoff_solute_transport.md)) is shared in proportion to the water `WATSUB` sent to each neighbour:

| Neighbour | Share | Stored at | Citation |
|---|---|---|---|
| east or south, `(N5,N4)=(NY,NX+1)` or `(NY+1,NX)` | `FQRM=QRMN(M,N,2,N5,N4)/QRM(M,N2,N1)` | `RQR*(N,2,N5,N4)` | `f77src/ecosys_core/trnsfr.f:2422-2466` |
| west or north, `(N5B,N4B)=(NY,NX-1)` or `(NY-1,NX)` | `FQRM=QRMN(M,N,1,N5B,N4B)/QRM(M,N2,N1)` | `RQR*(N,1,N5B,N4B)` | `f77src/ecosys_core/trnsfr.f:2490-2528` |

`WATSUB` sends runoff only to neighbours whose ground elevation plus surface water is lower, `ALT1>ALT2` (`f77src/ecosys_core/watsub.f:2840-2857`, `f77src/ecosys_core/watsub.f:2873-2889`), and records with the flag `IFLBM` which stored value belongs to the cell's own outflow (`f77src/ecosys_core/watsub.f:2857`, `f77src/ecosys_core/watsub.f:2869`, `f77src/ecosys_core/watsub.f:2889`, `f77src/ecosys_core/watsub.f:2897`). The net overland flux of a cell is the sum of the two values stored at it minus its own outflows, read from the neighbours' slots under that flag (`f77src/ecosys_core/trnsfr.f:5605-5664`). Snow drift is computed once per internal face from the west or north cell and carries the top snow layer's solutes upwind of the drift (`f77src/ecosys_core/trnsfr.f:2602-2678`); its net is `RQS*(N,own)-RQS*(N,east or south)` (`f77src/ecosys_core/trnsfr.f:5671-5680`).

## Boundaries

After all cells, a second loop visits every layer `L=NU..NL` of every cell and every face that lies on the edge of the grid (`f77src/ecosys_core/trnsfr.f:4984-5097`). An edge face is stored by the same convention, so the east and south edges are stored in the slot of a cell one beyond the grid and the west and north edges in the cell's own slot.

| Edge | Selected when | Face stored at | Out of the grid when | Runoff condition | Citation |
|---|---|---|---|---|---|
| east | `NX=NHE`, `NN=1` | `(L,NY,NX+1)` | flux > 0 | `RCHQE` | `f77src/ecosys_core/trnsfr.f:5007-5018` |
| west | `NX=NHW`, `NN=2` | `(L,NY,NX)` | flux < 0 | `RCHQW` | `f77src/ecosys_core/trnsfr.f:5022-5033` |
| south | `NY=NVS`, `NN=1` | `(L,NY+1,NX)` | flux > 0 | `RCHQS` | `f77src/ecosys_core/trnsfr.f:5044-5055` |
| north | `NY=NVN`, `NN=2` | `(L,NY,NX)` | flux < 0 | `RCHQN` | `f77src/ecosys_core/trnsfr.f:5059-5070` |
| bottom | `L=NL`, `NN=1` | `(NL+1,NY,NX)` | flux > 0 | none | `f77src/ecosys_core/trnsfr.f:5082-5090` |

There is no top boundary in this loop (`f77src/ecosys_core/trnsfr.f:5094-5095`); the surface is handled by the litter and soil-surface code. The edge's subsurface factors are copied into `RCHGFU` and `RCHGFT`, and a sign into `XN` (`f77src/ecosys_core/trnsfr.f:5015-5018`, `f77src/ecosys_core/trnsfr.f:5030-5033`), but `TRNSFR` never reads them: the subsurface boundary conditions act only through the water flux `WATSUB` computes at the edge, and only the runoff factor `RCHQF` is tested here (`f77src/ecosys_core/trnsfr.f:5111`). The site-file fields are on `02_inputs_and_initialization/site_and_topography_files.md`.

| Edge process | Rule | Citation |
|---|---|---|
| runoff out | in the top layer row only (`L=NUM`, `N<3`); zero unless the aspect flag `IRCHG(NN,N)` is set, `RCHQF` is non-zero and there is runoff; otherwise the share `FQRM=QRMN/QRM` of `RQR*0` | `f77src/ecosys_core/trnsfr.f:5110-5180` |
| run-on in | only dissolved CO2, CH4, O2, N2 and N2O, at `QRMN*CCOU`, `CCHU`, `COXU`, `CNNU`, `CN2U`; no organic or mineral solute | `f77src/ecosys_core/trnsfr.f:5185-5209` |
| subsurface water out, micropores and macropores | upwind, `MAX(-VFLWX,MIN(VFLWX,FLWM/VOLWM))` of the edge cell's content | `f77src/ecosys_core/trnsfr.f:5266-5309`, `f77src/ecosys_core/trnsfr.f:5373-5416` |
| subsurface water in, micropores | NH4, NH3, NO3, HPO4, H2PO4 at `FLWM*CN4U(L)*VLNH4` and so on; no dissolved gas, no organic solute, no NO2 | `f77src/ecosys_core/trnsfr.f:5319-5353` |
| subsurface water in, macropores | nothing | `f77src/ecosys_core/trnsfr.f:5418-5444` |
| gas | only gas pushed out of the edge cell by water entering it, `-MAX(-VFLWX,MIN(VFLWX,FLGM/VOLPM))` of its gas content; no diffusion through any edge and no air drawn in | `f77src/ecosys_core/trnsfr.f:5502-5554` |
| snow drift | none | `f77src/ecosys_core/trnsfr.f:5237-5250` |

Four things about these rules are easy to miss.

1. **Inflow concentrations are start-up values.** `CN4U`, `CN3U`, `CNOU`, `CH1PU`, `CH2PU` are the per-layer soil-solution concentrations computed by `STARTE` when the run starts, and the run-on gas concentrations `CCOU` and the rest are scalars assigned inside its layer loop, so they hold the last layer and cell visited (`f77src/ecosys_core/starte.f:1650-1693`, `f77src/ecosys_core/blk2c.h:15`; see `08_soil_chemistry`). Run-on O2 is fixed at `COXU=0.0` (`f77src/ecosys_core/starte.f:1652`).
2. **Inflowing mineral N and P lack the molar-mass factor.** `STARTE` holds these concentrations in mole units and multiplies by 14 or 31 to form contents (`f77src/ecosys_core/starte.f:1730-1737`), and irrigation and rain inputs in `TRNSFR` do the same (`f77src/ecosys_core/trnsfr.f:726-735`, `f77src/ecosys_core/trnsfr.f:326-335`), but the edge inflow `RN4FLW=FLWM*CN4U*VLNH4` does not (`f77src/ecosys_core/trnsfr.f:5332-5353`). As written, water entering through an edge or the bottom brings N at 1/14 and P at 1/31 of the initial soil-solution concentration.
3. **Edge gas expulsion is applied on one gas step per water step.** The edge block, including `FLGM=(FLWM+FLWHM)*XNPT`, sits inside `IF(M.NE.MX)` (`f77src/ecosys_core/trnsfr.f:5098`, `f77src/ecosys_core/trnsfr.f:5512`), and on the other gas steps the edge gas fluxes are set to zero (`f77src/ecosys_core/trnsfr.f:5555-5587`). Interior displacement uses the same per-gas-step flux on every gas step (`f77src/ecosys_core/trnsfr.f:3255`, `f77src/ecosys_core/trnsfr.f:4554`). As written, gas pushed out through an edge totals `1/NPT` of the volume of water that entered.
4. **The lateral edges are closed to gas diffusion.** A one-column run therefore exchanges gas with the outside only through its surface.

## Net flux per cell

For each cell-layer the boundary loop also assembles the net fluxes that the working-copy update uses: overland flow and drift for the top layer row (`f77src/ecosys_core/trnsfr.f:5592-5680`), the snowpack balance for `N=3` (`f77src/ecosys_core/trnsfr.f:5688-5757`), and for every layer and direction `T*FLS`, `T*FHS` and `T*FLG` as own slot minus the east, south or lower slot (`f77src/ecosys_core/trnsfr.f:5775-5961`). The working copies are then updated for all cells together (`f77src/ecosys_core/trnsfr.f:5970-6326`), so a lateral flux is computed from both cells' states at the start of the sub-step.

## Worked example: a five-cell hillslope transect

Take a transect laid west to east, `NHW=1`, `NHE=5`, `NVN=NVS=1`, with `NCNG=1`. In each gas sub-step:

1. Cells 1 to 4 each compute, for every layer `L`, the east face to `L` of the next cell: dissolved species move with `FLWM(M,1,L,1,NX+1)` and diffuse, gases diffuse and are displaced if both layers have air (`f77src/ecosys_core/trnsfr.f:3157-3165`, `f77src/ecosys_core/trnsfr.f:3273-4629`). The results sit in the `N=1` slots of cells 2 to 5.
2. The north-south faces are not computed internally because the only row is both `NVN` and `NVS` (`f77src/ecosys_core/trnsfr.f:3167-3168`). Every cell is therefore on both the north and the south edge, and the edge rules apply there wherever `WATSUB` puts a water flux (`f77src/ecosys_core/trnsfr.f:5044-5070`).
3. Cell 5 is the east edge and cell 1 the west edge. Solutes leave cell 5 with water leaving eastward; water entering cell 1 from the west carries only the start-up mineral concentrations and no dissolved O2 (`f77src/ecosys_core/trnsfr.f:5319-5353`).
4. Runoff from layer-0 water of a cell goes to whichever neighbour is lower, so on a slope it moves downslope cell by cell, and leaves the grid at an edge only if that edge's aspect flag and `RCHQ` value allow it (`f77src/ecosys_core/trnsfr.f:2422-2548`, `f77src/ecosys_core/trnsfr.f:5110-5180`).
5. Each cell's bottom layer drains to, or receives from, below its `NL` face (`f77src/ecosys_core/trnsfr.f:5082-5090`).

For the saturated lower slope this means the dissolved O2 a downslope cell receives laterally is whatever its upslope neighbour's water holds, at the same layer index, while its gas phase, if any is left, can exchange only vertically and with its east and west neighbours. A transect laid north to south (`NHW=NHE=1`, `NVN=1`, `NVS=5`) behaves the same with `N=2`, but needs `NCNG` of 1 or 2.
