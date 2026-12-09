**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Site file and topography file (`readi.f`), grid geometry, per-cell assignment, edge boundary conditions, and how to describe a multi-cell grid or a hillslope transect
**Last verified:** 2026-11-27

# Site and topography files

`READI` (`f77src/ecosys_core/readi.f:2`) reads both files once, on the first scene of a run (`f77src/ecosys_driver/soil.f:21-25`). The site file describes the whole grid; the topography file assigns aspect, slope, initial snow and a soil file to rectangles of cells.

## Site file (unit 1)

Six list-directed records. Values are separated by blanks or commas. The comment block that documents the variables is at `f77src/ecosys_core/readi.f:48-69`.

| Rec | Pos | Variable | Type | Units | Meaning | Read at |
|---|---|---|---|---|---|---|
| 1 | 1 | `ALATG` | real | degrees | latitude; positive is the northern hemisphere for the day-length calculation (`f77src/ecosys_core/readi.f:131-135`) | `readi.f:70-71` |
| 1 | 2 | `ALTIG` | real | m | altitude; also used to correct humidity conversions for air pressure (`f77src/ecosys_core/reads.f:377-385`) | `readi.f:70,72` |
| 1 | 3 | `ATCAG` | real | °C | mean annual air temperature; initializes air and soil temperature (see below) | `readi.f:70,73` |
| 1 | 4 | `IDTBLG` | integer, read as real then `int()` | none | water table flag: 0 none, 1 and 2 natural stationary and mobile, 3 and 4 artificial stationary and mobile | `readi.f:70,74` |
| 2 | 1-6 | `OXYEG Z2GEG CO2EIG CH4EG Z2OEG ZNH3EG` | real | ppm (comment `readi.f:53`) | atmospheric O2, N2, CO2, CH4, N2O, NH3 | `readi.f:76` |
| 3 | 1 | `IETYPG` | integer | none | Koppen climate zone; also renames plant-type files (see [management_files.md](management_files.md)) | `readi.f:77` |
| 3 | 2 | `ISALTG` | integer | none | salt option; non-zero enables the salt chemistry branches (for example `f77src/ecosys_core/hour1.f:378`, `f77src/ecosys_core/redist.f:652`) | `readi.f:77` |
| 3 | 3 | `IERSNG` | integer | none | erosion and elevation-change option: -1 no elevation change, 0 freeze-thaw only, 1 plus erosion, 2 plus SOC accumulation, 3 both (`readi.f:64-69`); the erosion model runs for 1 or 3 (`f77src/ecosys_core/erosion.f:33`) | `readi.f:77` |
| 3 | 4 | `NCNG` | integer | none | lateral connection option; comment gives 1 lateral connections, 3 none (`readi.f:55`). Used as the first flux direction in `DO N=NCN,3` where N=1 is east-west, 2 north-south, 3 vertical (`f77src/ecosys_core/watsub.f:640`, `f77src/ecosys_core/starts.f:662`), so 2 keeps north-south and vertical exchange only; on a grid of more than one cell 3 also leaves the lateral distances unset, which breaks snow drift ([lateral_flow_between_cells.md](../03_soil_water_and_energy/lateral_flow_between_cells.md)) | `readi.f:77` |
| 3 | 5 | `DTBLIG` | real | m | depth of the natural water table | `readi.f:77` |
| 3 | 6 | `DTBLDIG` | real | m | depth of the artificial water table (drainage) | `readi.f:77` |
| 3 | 7 | `DTBLGG` | real | none | slope of the natural water table relative to the land surface | `readi.f:77` |
| 4 | 1-4 | `RCHQNG RCHQEG RCHQSG RCHQWG` | real | none | surface runoff boundary condition at the north, east, south and west edges; 0 blocks runoff across that edge (`f77src/ecosys_core/watsub.f:4009-4012`) | `readi.f:78-79` |
| 4 | 5-8 | `RCHGNUG RCHGEUG RCHGSUG RCHGWUG` | real | none | subsurface flow boundary factor at the N, E, S, W edges (`RCHGFU` in `watsub.f`) | `readi.f:78-79` |
| 4 | 9-12 | `RCHGNTG RCHGETG RCHGSTG RCHGWTG` | real | m per the comment | commented as "distance to water table" (`readi.f:60`); `watsub.f` uses the value as a multiplier and as an on/off gate (`RCHGFT.NE.0.0`) on edge discharge (`f77src/ecosys_core/watsub.f:4145-4147`, `f77src/ecosys_core/watsub.f:4185-4193`) | `readi.f:78-79` |
| 4 | 13 | `RCHGDG` | real | none | lower boundary condition for water flow, used as the factor `RCHGFU` at the bottom layer with `RCHGFT=1.0` (`f77src/ecosys_core/watsub.f:3987-3988`) | `readi.f:78-79` |
| 5 | 1..`NHE` | `DHI(NX)` | real | m | width of each west-east column, read for columns 1 to `NHE` (not from `NHW`) | `readi.f:80` |
| 6 | 1..`NVS` | `DVI(NY)` | real | m | width of each north-south row, read for rows 1 to `NVS` | `readi.f:81` |

Every value except the widths is copied unchanged to every cell in `NHW..NHE` by `NVN..NVS` (`f77src/ecosys_core/readi.f:85-119`). Each cell gets `DH(NY,NX)=DHI(NX)` and `DV(NY,NX)=DVI(NY)` (`f77src/ecosys_core/readi.f:121-122`), so cell area is `DH*DV` (`f77src/ecosys_core/starts.f:494-498`). `CO2E` starts equal to `CO2EI` and `H2GE` is fixed at `1.0E-03` (`f77src/ecosys_core/readi.f:123-124`). `READI` also computes the maximum day length `DYLM` from latitude (`f77src/ecosys_core/readi.f:129-146`); `DYLM` is what a plant-type file's critical photoperiod `XDL<0` resolves to (`f77src/ecosys_core/readq.f:583-585`).

The integer fields of record 3 are read directly into integer variables, so they must be written without a decimal point. Record 1 is read into a real buffer and then converted (`f77src/ecosys_core/readi.f:70-74`), so `1.0` is acceptable for `IDTBLG`.

**Special climate-zone values.** `IETYPG=-2` is a phytotron: the hourly radiation model is skipped (`f77src/ecosys_core/wthr.f:75-81`) and the lower-boundary heat flux is turned off (`f77src/ecosys_core/watsub.f:4465`). Values below 0 also change the canopy radiation partition (`f77src/ecosys_core/uptake.f:193`) and surface roughness (`f77src/ecosys_core/hour1.f:2985`), and values below -1 change daily radiation handling (`f77src/ecosys_core/day.f:215`). Only values above 0 trigger the plant-type file rename (`f77src/ecosys_core/routq.f:74`).

**Sample `st022852`.**

```
69.1 130.0 -8.0 1.0                       ALATG ALTIG ATCAG IDTBLG
210000.0 780000.0 282.9 1.8 0.3 0.005     O2 N2 CO2 CH4 N2O NH3 (ppm)
62 0 0 1  3 100.0 0.0                     IETYPG ISALTG IERSNG NCNG DTBLIG DTBLDIG DTBLGG
0.0  1.0  1.0  0.0  0.0  0.0  0.0  0.0  0.0  1.0 1.0  0.0  0.0    RCHQ N E S W, RCHGU N E S W, RCHGT N E S W, RCHGD
1.0                                       DHI(1)
1.0                                       DVI(1)
```

The counts per line (4, 6, 7, 13, 1, 1) match the six READs. The sample has a natural stationary water table (`IDTBLG=1`) at 3 m, allows runoff out of the east and south edges, and has a single 1 m by 1 m cell. `NCNG=1` keeps lateral exchange on; for a single cell this has no neighbors to use.

## Topography file (unit 7)

The file is a sequence of two-line blocks, read until end of file (`END=20` at `f77src/ecosys_core/readi.f:158`):

| Line | Pos | Variable | Type | Units | Meaning | Read at |
|---|---|---|---|---|---|---|
| 1 | 1 | `NH1` | integer | none | west (NW corner) column of the rectangle | `readi.f:158` |
| 1 | 2 | `NV1` | integer | none | north (NW corner) row | `readi.f:158` |
| 1 | 3 | `NH2` | integer | none | east (SE corner) column | `readi.f:158` |
| 1 | 4 | `NV2` | integer | none | south (SE corner) row | `readi.f:158` |
| 1 | 5 | `ASPX` | real | degrees | aspect as a compass bearing (comment "N,E,S,W aspect", `readi.f:154`) | `readi.f:158` |
| 1 | 6 | `SL0` | real | degrees | slope, stored as `SL` | `readi.f:158`, `readi.f:171` |
| 1 | 7 | `SLX` | real | degrees (comment) | read but never used anywhere in `f77src/ecosys_core` or `f77src/ecosys_driver` (the only occurrence is the READ; checked with `git grep`) | `readi.f:158` |
| 1 | 8 | `DPTHSX` | real | m | initial snowpack depth, stored as `DPTHS` | `readi.f:158`, `readi.f:172` |
| 2 | 1 | `DATA(7)` | character, A16 | none | soil file name for every cell of this rectangle | `readi.f:159-160` |

The comment at `readi.f:155` names two slopes, `SL1,SL2=EW,NS slope`, but the code keeps only the first (`SL(NY,NX)=SL0`, `f77src/ecosys_core/readi.f:171`) and derives the east-west and north-south components from slope and aspect in `STARTS` (below). For each block, `READI` opens the named soil file on unit 9 and, for every cell of the rectangle in turn, reads the whole soil file and rewinds it (`f77src/ecosys_core/readi.f:164-166`, `f77src/ecosys_core/readi.f:346`), so all cells of a block receive identical soil.

**Sample `tp022852`:** `1 1 1 1 90.0 1.0 0.01 0.0` then `s022852`: one cell, east-facing, 1 degree slope, no initial snow, soil file `s022852`.

### Aspect convention

`READI` converts the compass bearing to a mathematical angle measured counter-clockwise from east: `ASP=450-ASPX`, minus 360 if the result is 360 or more (`f77src/ecosys_core/readi.f:176-177`). Compass 90 (east-facing) becomes 0, compass 0 (north-facing) becomes 90, compass 270 (west-facing) becomes 180 and compass 180 (south-facing) becomes 270.

### What `STARTS` derives from slope and aspect

For each cell (`f77src/ecosys_core/starts.f:238-330`):

- `SLOPE(0)=max(1.745E-04, sin(SL))` is the sine of the slope, with a floor of about 0.01 degrees (`starts.f:246`).
- `SLOPE(1)` (east-west component) and `SLOPE(2)` (north-south component) are signed projections of `SLOPE(0)` chosen by the quadrant of `ASP` (`starts.f:247-275`). For compass 90 (east-facing), `SLOPE(1)=-SLOPE(0)` and `SLOPE(2)=0`; for compass 270 (west-facing), `SLOPE(1)=+SLOPE(0)` and `SLOPE(2)=0`.
- `IRCHG(NN,N)` flags whether surface runoff can leave through an edge. `N=1` is the east-west direction and `N=2` north-south; `NN=1` is the east or south edge and `NN=2` the west or north edge, which is how `watsub.f` pairs them with `RCHQE`, `RCHQW`, `RCHQS`, `RCHQN` (`f77src/ecosys_core/watsub.f:3906-3970`). For compass 90 the flags open the east and north edges; for compass 270 they open the west and south edges (`starts.f:247-275`).
- `FSLOPE(1)` and `FSLOPE(2)` split the slope between the two directions (`starts.f:277-285`).
- `ALT`, the surface elevation, is accumulated from the NW cell along rows and columns using half-widths and the signed slope components (`starts.f:293-318`), then expressed relative to the highest cell (`starts.f:435`). Moving east along the first row, `ALT(NX)=ALT(NX-1)+0.5*DH(NX-1)*SLOPE(1,NX-1)+0.5*DH(NX)*SLOPE(1,NX)+0.5*DV(NX-1)*SLOPE(2,NX-1)+0.5*DV(NX)*SLOPE(2,NX)` (`starts.f:304-309`). A negative `SLOPE(1)` therefore makes elevation fall toward the east, which is what an east-facing slope means. The lateral surface-water exchange between neighbors uses these elevations (`f77src/ecosys_core/watsub.f:114`, `f77src/ecosys_core/watsub.f:2841-2846`).
- The natural and artificial water table depths are adjusted per cell for its elevation above the lowest cell: `DTBLZ=DTBLI-(ALTZ-ALT)*(1-DTBLG)` and `DTBLD=max(0, DTBLDI-(ALTZ-ALT)*(1-DTBLG))`, where `ALTZ` is the minimum elevation in the grid (`starts.f:645-656`). With `DTBLGG=0` the water table stays level while the surface rises, so upslope cells see a deeper water table. A cell whose surface layer has zero bulk density (standing water) gets both depths set to zero (`starts.f:653-655`).

Two code details affect only 2-D grids. In the interior branch (column after the first and row after the first) the north-south term uses `DV(NY,N)`, where `N` holds the leftover value 5 from the preceding `DO 240 N=1,4` loop, instead of `DV(NY,NX)` (`starts.f:288-292`, `starts.f:316`). And in the first column the north-south step adds a full `DH*SLOPE(1)` east-west term (`starts.f:298-301`). A single-row or single-column transect never reaches either branch.

## Edge boundary conditions

The 13 boundary values of site record 4 are grid-wide in the file, but `watsub.f` applies each one only at its own edge: the east values when the source cell is in column `NHE`, west in column `NHW`, south in row `NVS`, north in row `NVN`, and `RCHGD` at the bottom layer `NL` (`f77src/ecosys_core/watsub.f:3898-3988`). Interior cells exchange water with their neighbors instead. Surface runoff leaves through an edge only if that edge's `IRCHG` flag (from aspect) is 1, its `RCHQ` value is non-zero, and there is runoff to move (`f77src/ecosys_core/watsub.f:4009-4012`). The same pairing is used for erosion and solute transport (`f77src/ecosys_core/erosion.f:243-254`, `f77src/ecosys_core/trnsfr.f:5016-5031`).

## Describing a multi-cell grid or a transect

A 5-cell west-to-east hillslope transect in one row uses columns 1 to 5 and row 1.

1. **Runscript line 1:** `1 1 5 1 <idispq>` (`NHW=1`, `NVN=1`, `NHE=5`, `NVS=1`, `f77src/ecosys_driver/main.f:48`).
2. **Site file record 5:** five column widths, one per cell, in metres (`f77src/ecosys_core/readi.f:80`). Record 6: one row width (`f77src/ecosys_core/readi.f:81`). The cell area that converts every per-square-metre input to a per-cell amount is `DH*DV` (`f77src/ecosys_core/starts.f:498`).
3. **Site file record 3:** `NCNG=1`, so east-west exchange between the cells is computed (`f77src/ecosys_core/watsub.f:640`).
4. **Site file record 4:** set the edge values for the transect's ends: for a slope that drains east, the east values govern outflow from cell 5, and the west values govern cell 1 (`f77src/ecosys_core/watsub.f:3906-3935`). Values for the north and south edges apply to every cell, because in a one-row grid every cell is in both row `NVN` and row `NVS`.
5. **Topography file:** either one block `1 1 5 1 ASPX SL0 SLX DPTHSX` with one soil file for all five cells, or five blocks `k 1 k 1 ...`, one per cell, each with its own aspect, slope, snow depth and soil file name (`f77src/ecosys_core/readi.f:158-166`). Position along the slope is not an input: it emerges from the order of the columns, the widths and the slopes (`f77src/ecosys_core/starts.f:304-309`). Use compass aspect 90 for a slope descending to the east (cell 5 lowest) or 270 for one descending to the west.
6. **Soil management and plant management files:** one block per cell (or per rectangle) with the same `NH1 NV1 NH2 NV2` corner convention (`f77src/ecosys_core/reads.f:786`, `f77src/ecosys_core/routq.f:58`); see [management_files.md](management_files.md).
7. **Weather and options:** one file each per scene, shared by all cells (`f77src/ecosys_core/reads.f:40-41`, `f77src/ecosys_core/reads.f:695-714`).

A rectangle in any of these files may overlap a previous one; the later block simply overwrites the cells it names, because each block assigns to the cells of its rectangle in reading order (`f77src/ecosys_core/readi.f:165-172`, `f77src/ecosys_core/routq.f:61-63`). Cells inside `NHW..NHE` by `NVN..NVS` that no topography block names are never assigned a soil profile; the source has no check for this.
