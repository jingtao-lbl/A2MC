**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Output of multi-cell grids (for example a 5-cell hillslope transect): per-cell separation, plant-type numbering, landscape-area columns, boundary and lateral fluxes
**Last verified:** 2026-11-27

# Transect and multi-cell output

A run's grid is the rectangle of columns `NHW..NHE` and rows `NVN..NVS` given on runscript line 1 (f77src/ecosys_driver/main.f:48), at most 10 by 10 cells (`JX=10`, `JY=10`, f77src/ecosys_core/parameters.h:1). The sample run is one cell, `1 1 1 1`. A 5-cell west-to-east transect is `1 1 5 1`: five columns, one row. This page says how the output of such a grid is kept apart and which numbers in it are not what a per-cell reading suggests. The sample run has one cell, so the multi-cell statements here are from source only.

## One file per cell, one row per cell

Every writer loops over columns, then rows: `DO NX=NHW,NHE` outside, `DO NY=NVN,NVS` inside (daily soil f77src/ecosys_core/outsd.f:39-40, daily plant f77src/ecosys_core/outpd.f:39-41, hourly f77src/ecosys_core/outsh.f:40-41, f77src/ecosys_core/outph.f:39-41). Each row in a landscape file carries its cell's file name as a label, and `SPLIT` separates the rows by that label into one `.txt` file per cell (f77src/ecosys_core/split.f:24-69). For the transect `1 1 5 1` and the daily C tape `dc` in 1800 the soil files are:

| cell (column, row) | soil file | plant files |
|---|---|---|
| (1,1) | `010101800dc.txt` | `010111800dc.txt`, `010121800dc.txt`, ... |
| (2,1) | `020101800dc.txt` | `020111800dc.txt`, ... |
| (3,1) | `030101800dc.txt` | `030111800dc.txt`, ... |
| (4,1) | `040101800dc.txt` | `040111800dc.txt`, ... |
| (5,1) | `050101800dc.txt` | `050111800dc.txt`, ... |

The first two digits are the column `NX`, the next two the row `NY` (f77src/ecosys_core/fouts.f:43-55). If the transect were laid out as one column and five rows (`1 1 1 5`), the files would be `010101800dc.txt`, `010201800dc.txt`, ..., `010501800dc.txt`. A parser should take the cell coordinates from the file name, not from the order of files.

The column selection is the same for every cell: there is one control file per tape and its `CHOICE` array is not indexed by cell (f77src/ecosys_core/filec.h:2, f77src/ecosys_core/fouts.f:14). Every cell's file of a tape has the same header.

## Plant-type numbering is per cell

The fifth digit of a plant file name is the slot `NZ` of the plant type in that cell's list (f77src/ecosys_core/foutp.f:57-58). The list comes from the plant management file named in the runscript. `ROUTQ` reads it as records of `NH1,NV1,NH2,NV2,NS`, a rectangle of cells and its number of plant types, followed by `NS` pairs of plant file and plant management file names, and gives those plant types to every cell in the rectangle in that order (f77src/ecosys_core/routq.f:58-96). The sample `pft_arctic_p` is `1 1 1 1 2` / `ndlf62 shrubp gr3s62 grassp`: in cell (1,1), slot 1 is the plant file `ndlf62` and slot 2 is `gr3s62`.

So slot 1 of cell (1,1) and slot 1 of cell (3,1) are the same species only if the plant management file lists the same species first for both rectangles. To attach a species to a plant output file, map (cell, slot) through the plant management file, or through the Q checkpoint file when there is one (f77src/ecosys_core/woutq.f:20-21). When a cell's Koppen climate zone `IETYP` is positive, characters 5 and 6 of the plant file name are replaced by the zone code before use (f77src/ecosys_core/routq.f:74-77), so the effective plant file name can differ between cells that list the same name.

`NP0(NY,NX)`, the number of plant files per cell, sets how many plant files `FOUTP` names and `SPLIT` writes for that cell (f77src/ecosys_core/foutp.f:44, f77src/ecosys_core/split.f:70); a cell with fewer plant types simply has fewer plant files.

## Columns per m2 of the whole grid

Most columns divide a per-cell amount by the cell's own surface area `AREA(3,NU(NY,NX),NY,NX)`. A group of columns divides by `TAREA` instead, which `STARTS` builds as the sum of the surface areas of all cells (f77src/ecosys_core/starts.f:92, f77src/ecosys_core/starts.f:498-500), the cell area being the column width times the row width read from the site file (`DHI`, `DVI`, f77src/ecosys_core/readi.f:62-63, f77src/ecosys_core/readi.f:80-81, f77src/ecosys_core/readi.f:121-122):

| tape | columns divided by `TAREA` |
|---|---|
| daily soil C | `SUR_DOC_SED_FLX`, `SUB_DOC_FLX`, `SUR_DIC_FLX`, `SUB_DIC_FLX` (f77src/ecosys_core/outsd.f:63-66) |
| daily soil water | `RUNOFF`, `DISCHG`, `SEDIMENT` (f77src/ecosys_core/outsd.f:111, f77src/ecosys_core/outsd.f:113, f77src/ecosys_core/outsd.f:154) |
| daily soil N | `SUR_DON_SED_FLX`, `SUB_DON_FLX`, `SUR_DIN_FLX`, `SUB_DIN_FLX` (f77src/ecosys_core/outsd.f:179-182) |
| daily soil P | `SUR_DOP_SED_FLX`, `SUB_DOP_FLX`, `SUR_DIP_FLX`, `SUB_DIP_FLX` (f77src/ecosys_core/outsd.f:466-469) |
| daily soil heat | `TTL_SALT_DISCHG` (f77src/ecosys_core/outsd.f:793) |
| hourly soil water | `RUNOFF`, `SEDIMENT`, `DISCHG` (f77src/ecosys_core/outsh.f:119-122) |
| hourly soil N | `SURF_N_FLUX`, `SUBS_N_FLUX` (f77src/ecosys_core/outsh.f:186-187) |
| hourly soil P | `SURF_P_FLUX`, `SUBS_P_FLUX` (f77src/ecosys_core/outsh.f:234-235) |

Each of these rows still belongs to one cell: the variable is that cell's own accumulator (for example `URUN(NY,NX)`), but expressed per m2 of the grid. For one cell, `TAREA` is the cell's area and nothing changes. For five equal cells each value is one fifth of the per-cell-area value. To recover the per-cell value multiply by `TAREA/AREA`; to get the grid total per m2 of grid, sum the column over cells. The registry marks these columns `area_basis: landscape`.

## Which lateral fluxes the output reports

No output column reports a flux between two cells. Every column is a pool of one cell, an exchange of one cell with the atmosphere, or a loss of one cell across the outer boundary of the grid. Water, solutes and sediment moving from one cell to its neighbour show up only indirectly, as changes in the receiving cell's stocks (`WATER`, `WTR_L`, `NH4`, ...).

The boundary-loss accumulators are filled in `REDIST`. For each cell and layer, it tests the six faces and treats a face as an external boundary only when the cell is on that edge of the grid: east if `NX.EQ.NHE`, west if `NX.EQ.NHW`, south if `NY.EQ.NVS`, north if `NY.EQ.NVN`, bottom if `L.EQ.NL` (f77src/ecosys_core/redist.f:509-575); all other faces are skipped. Across an external face it adds the surface runoff to `URUN`, `WQRH` and the `U*Q` solute and sediment losses, and the subsurface flow to `UVOLO`, `HVOLO` and the `U*D` losses (f77src/ecosys_core/redist.f:579-626, f77src/ecosys_core/redist.f:850-923). Whether any water actually crosses an external face is decided upstream by the boundary conditions read from the site file for the north, east, south and west faces (f77src/ecosys_core/readi.f:58-59, f77src/ecosys_core/readi.f:78). Lateral subsurface flow is also skipped when the site file sets `NCNG=3`, "no connections" (f77src/ecosys_core/readi.f:55, f77src/ecosys_core/readi.f:98, f77src/ecosys_core/redist.f:856); the bottom face is always included.

For a one-row transect `1 1 5 1` this means:

| cell | external faces | what `RUNOFF`, `DISCHG`, `SUR_*`, `SUB_*` can contain |
|---|---|---|
| (1,1) | west, north, south, bottom | runoff and subsurface flow out of the west end, out of the north and south faces, and drainage through the bottom |
| (2,1), (3,1), (4,1) | north, south, bottom | north and south faces and bottom drainage only; the transfer to or from cells 1 and 3 (and so on) is never counted |
| (5,1) | east, north, south, bottom | east end, north and south faces, bottom |

Because there is only one row, every cell is on both the north and the south edge, and every cell has a bottom face. Interior cells can therefore report non-zero `DISCHG` and `SUB_*_FLX` from deep drainage and any flow across their north and south faces; the downslope water movement along the transect is not in any column.

### An apparent defect in the snow-drift boundary block

After the face loop closes (`9975 CONTINUE`, f77src/ecosys_core/redist.f:1076), a block handles "water, heat, solutes in snow drift" (f77src/ecosys_core/redist.f:1077-1122). It sits outside the boundary tests, inside the loop over the directions `N=1,2`, and uses `N4`, `N5` and `XN`, which are set only when a face passes the boundary test (f77src/ecosys_core/redist.f:524-561). For an interior cell they keep the values of the last boundary face processed, possibly in another cell, and for an edge cell they hold the last face tested. The block adds the snow-drift flux at that face, `QS+QW+QI`, to the cell's `URUN` (f77src/ecosys_core/redist.f:1081-1084). It also subtracts `CXR`, `ZXR+ZGR` and `PXR` from `UDICQ`, `UDINQ`, `UDIPQ` (f77src/ecosys_core/redist.f:1094-1096); those are the dissolved inorganic C, N and P of the water-runoff block above (f77src/ecosys_core/redist.f:621-625), not the snow-drift terms `CXS`, `ZXS+ZGS`, `PXS` computed just before (f77src/ecosys_core/redist.f:1087-1090). Read as written, interior cells can receive snow-drift runoff and solute losses belonging to another cell's boundary face, and boundary losses of dissolved inorganic C, N and P can be counted twice. This has not been confirmed in a run (the sample has one cell and, if there is no snow drift across a boundary, the block adds nothing because of the `ABS(WQRS).GT.ZEROS` test, f77src/ecosys_core/redist.f:1082). Until it is, treat `RUNOFF` and the `SUR_DI*_FLX` columns of a multi-cell run with caution, especially in winter.

## Other landscape-wide outputs

- The mass-balance check in `logfile1` sums the whole grid and divides by `TAREA` (f77src/ecosys_core/exec.f:30-39).
- The checkpoint files hold all cells in loop order (for example f77src/ecosys_core/wouts.f:38-39, f77src/ecosys_core/woutp.f:30-31).
- Weather and output timing (`JOUT`, `IOUT`) are per scene, not per cell; all cells write rows at the same times.

## Recommendations for the 5-cell transect case

1. Score each cell from its own `.txt` files; take the cell from the name.
2. Convert `landscape` columns to per-cell values with `TAREA/AREA` before comparing a cell with an observation, and record the cell widths from the site file alongside the run.
3. Do not use `RUNOFF`, `DISCHG` or the `SUR_*`/`SUB_*` columns as a measure of flow between hillslope positions; they are losses across the outer edge of the grid only. Lateral redistribution along the transect would need an added output (a model-evolution change).
4. Map plant output files to species through the plant management file per cell; do not assume slot numbers are species codes.
