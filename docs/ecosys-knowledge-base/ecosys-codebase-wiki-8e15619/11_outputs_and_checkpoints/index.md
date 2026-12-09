**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Output files, output control, post-processing (SPLIT) and checkpoint/restart files of ecosys
**Last verified:** 2026-11-27

# 11. Outputs and checkpoints

This section documents every file ecosys writes during a run, how the runscript and its output-control files select what goes into them, what each column means in units and in time, and how checkpoint files let a run resume. It is the ground truth for the A2MC output parser: a wrong column, unit or temporal meaning here is a scoring bug there. All paths are relative to the ecosys source root; every claim cites the line it rests on at commit `8e15619314a09668ccac0b515783b023cdb6dab6`.

The machine-readable companion is `docs/ecosys-knowledge-base/ecosys_output_info_8e15619.yaml`: 20 tapes and 595 columns, each with its header text, the Fortran expression written, units, temporal semantics, area basis, the control-file line that switches it on, and the `file:line` it is written at.

## Pages

| page | what it answers |
|---|---|
| [output_control_files.md](output_control_files.md) | the ten output-control entries of a runscript scene; the grammar of a control file such as `dc`, `dw`, `dn`, `dh` (date window, 100 YES/NO slots); what each slot selects |
| [file_naming_and_layout.md](file_naming_and_layout.md) | the file-name grammar (column, row, plant type, year, tape), why both `.txt` and bare files exist (SPLIT), the header and row formats, the calendar, why plant files have fewer rows |
| [soil_daily_columns.md](soil_daily_columns.md) | every column of the five daily soil tapes (C, water, N, P, heat), with its temporal semantics and the reset tiers that decide them |
| [plant_daily_columns.md](plant_daily_columns.md) | every column of the five daily plant tapes |
| [hourly_outputs.md](hourly_outputs.md) | the ten hourly tapes (soil and plant), the output interval JOUT, and the hourly columns that are not hourly |
| [checkpoints_and_restart.md](checkpoints_and_restart.md) | the W, N, P, C, M, R and Q checkpoint files: what WOUTS, WOUTP, WOUTQ write, how ROUTS, ROUTP, ROUTQ read them back, how a run resumes |
| [transect_and_multicell_output.md](transect_and_multicell_output.md) | how a multi-cell grid (such as a 5-cell hillslope transect) is kept apart in the output, which columns are per landscape rather than per cell, and which lateral fluxes are and are not reported |

## The output pipeline in one pass

1. `main.f` reads, for every scene of the runscript, ten output-control file names into `DATAC(21..30,NE,NEX)` (f77src/ecosys_driver/main.f:94-96). Entries 1 to 5 are the hourly tapes C, water, N, P, heat; entries 6 to 10 are the daily tapes C, water, N, P, heat. `NO` turns a tape off.
2. At the start of every scene `soil.f` calls `FOUTS` (f77src/ecosys_driver/soil.f:30) and, after the plant files are read, `FOUTP` (f77src/ecosys_driver/soil.f:62). Each opens one landscape file per selected tape, reads the control file's YES/NO choices, and writes the header line (f77src/ecosys_core/fouts.f:36-581, f77src/ecosys_core/foutp.f:38-337).
3. Inside the hour loop, `OUTSH` and `OUTPH` write hourly rows whenever the hour `J` is a multiple of `JOUT` (f77src/ecosys_driver/soil.f:173-177).
4. After the 24 hours of a day, `WOUTS`, `WOUTP` and `WOUTQ` write checkpoint records when checkpoints are enabled (f77src/ecosys_driver/soil.f:188-200), then `OUTSD` and `OUTPD` write the daily rows when the day `I` is a multiple of `IOUT` (f77src/ecosys_driver/soil.f:204-208).
5. When the scene ends, `SPLIT` copies each cell's (and each plant type's) rows out of the landscape files into per-cell `.txt` files (f77src/ecosys_driver/soil.f:229, f77src/ecosys_core/split.f:24-127).

`JOUT`, `IOUT` and `KOUT` (hourly, daily and checkpoint frequencies) are read from the last line of the scene's option file (f77src/ecosys_core/reads.f:79, f77src/ecosys_core/reads.f:104). The sample option file `opt1800` ends `30,20,3,1,-1,2`: `JOUT=3`, `IOUT=1`, `KOUT=-1` (no checkpoints).

## Files a run produces

| kind | name example | written by | location | notes |
|---|---|---|---|---|
| landscape output, soil | `01800dc` | `FOUTS` header, `OUTSD`/`OUTSH` rows | `./outputs/` | leading `0`, year, tape name; all cells interleaved, each row labelled with its per-cell file name |
| landscape output, plant | `11800dc` | `FOUTP` header, `OUTPD`/`OUTPH` rows | `./outputs/` | leading `1`; all cells and plant types interleaved |
| per-cell output | `010101800dc.txt`, `010111800dc.txt` | `SPLIT` | `./outputs/` | the files a parser should read; see [file_naming_and_layout.md](file_naming_and_layout.md) |
| soil checkpoints | `Wst1800`, `Nst1800` | `WOUTS` | run directory | W = water, heat, gases, physical state; N = organic matter, microbes, nutrients |
| plant checkpoints | `Pst1800`, `Cst1800`, `Mst1800`, `Rst1800`, `Qst1800` | `WOUTP`, `WOUTQ` | run directory | opened at the start of every run even when unused, hence the empty files in the sample run |
| balance log | `logfile1` | `EXEC` | run directory | mass and energy balance deviations every `IOUT` days (f77src/ecosys_core/exec.f:29-40, f77src/ecosys_core/readi.f:35) |
| other logs | `logfile2`, `logfile3` | various diagnostic writes | run directory | opened in f77src/ecosys_core/readi.f:36-37; not a scoring source |

The output directory is `./outputs/`, created by `main.f` with `mkdir -p` (f77src/ecosys_driver/main.f:37, f77src/ecosys_driver/main.f:39). Checkpoint files are opened without a directory prefix, so they land in the directory the model runs in (f77src/ecosys_core/reads.f:167-168, f77src/ecosys_core/routq.f:46-50).

## The observed sample run, explained

The shipped binary ran the shipped sample case (runscript `runscript_orient3`: one cell, three one-year scenes 1800 to 1802, tapes `dc`, `dw`, `dn`, `dh`) and left 60 files in `outputs/`. That is 4 tapes x 3 years x 5 files: one soil landscape file (`01800dc`), one plant landscape file (`11800dc`), one per-cell soil file (`010101800dc.txt`) and two per-cell plant files, one per plant type (`010111800dc.txt`, `010121800dc.txt`), because the plant management file `pft_arctic_p` puts two plant types on cell (1,1). The details, including why a 1800 soil file has 367 lines (1800 is a leap year in the ecosys calendar) and a 1800 plant file 294 lines (the plants are planted on day 74), are in [file_naming_and_layout.md](file_naming_and_layout.md).

The registry was checked against this run: for each of the four 1800 soil `.txt` files and the eight 1800 plant `.txt` files of cell (1,1) the header columns match the registry's columns for that tape, selected by the YES lines of the control file, exactly and in order (12 of 12 files). The same headers recur in 1801 and 1802 and in the landscape files.

## Rules a parser must follow

1. Read the per-cell `.txt` files; their header is the column list. Do not hard-code column positions: the set and order of columns is decided by the YES lines of the control file (f77src/ecosys_core/fouts.f:84-87).
2. The first two tokens of every row are `DOY` and `DATE` (DDMMYYYY); hourly rows add `HOUR` as a third (f77src/ecosys_core/split.f:41, f77src/ecosys_core/split.f:62).
3. The daily plant heat tape is special: `GROWTH_STG` is text and `BRANCH_NO.` an integer, and each `.txt` row carries two extra trailing `0.0` values that have no header (f77src/ecosys_core/split.f:113-117, f77src/ecosys_core/outpd.f:287-288).
4. Most flux columns on the daily tapes are cumulative since 1 January, not daily values; difference consecutive rows to get daily fluxes, and treat the 1 January row as one day (f77src/ecosys_core/day.f:82-167).
5. Several columns are divided by the area of the whole grid, not the cell (`TAREA`, f77src/ecosys_core/starts.f:500); the YAML marks them `area_basis: landscape`.
6. Plant files have rows only on days the plant type is present (f77src/ecosys_core/outpd.f:42); join on `DATE`, never on row number.
7. The calendar treats every year divisible by 4 as leap, centuries included (f77src/ecosys_core/reads.f:181-184).
8. Values are `E16.8`; a magnitude outside about 1E-99 to 1E+99 loses its `E` and will not parse as a float.

## Source surprises (details on the linked pages)

- Header text and the variable written disagree for several columns: `N_STRESS` and `P_STRESS` on the plant N and P tapes are leaf N:C and P:C ratios (f77src/ecosys_core/outpd.f:160-176, f77src/ecosys_core/outpd.f:211-218); hourly plant `LAI` includes stalk area (f77src/ecosys_core/outph.f:62, f77src/ecosys_core/hour1.f:2346); daily soil `LITTER_C` is litterfall minus net root C exchange (f77src/ecosys_core/extract.f:44, f77src/ecosys_core/extract.f:318); `N2_FLUX` and `N2G_FLUX` are denitrification N2 production, not a surface flux (f77src/ecosys_core/redist.f:3651, f77src/ecosys_core/redist.f:3822); `TTL_DIC` includes CH4 (f77src/ecosys_core/redist.f:4173); `SURF_N_FLUX` holds dissolved inorganic N only (f77src/ecosys_core/outsh.f:186).
- The same header means different things on different tapes: daily `SNOWPACK` is snow depth, hourly `SNOWPACK` is snow-water equivalent (f77src/ecosys_core/outsd.f:114, f77src/ecosys_core/outsh.f:123).
- Some columns on hourly tapes are annual cumulatives: `CAN_GPP`, `CAN_RA`, `SEDIMENT`, `SURF_N_FLUX`, `SUBS_N_FLUX`, `SURF_P_FLUX`, `SUBS_P_FLUX` (f77src/ecosys_core/outph.f:56-57, f77src/ecosys_core/outsh.f:120, f77src/ecosys_core/outsh.f:186-187, f77src/ecosys_core/outsh.f:234-235).
- Two daily soil P columns read the wrong array element: `PO4_2` adds `H2POB(1)` and `PO4_12` adds `H1POB(1)` (f77src/ecosys_core/outsd.f:483, f77src/ecosys_core/outsd.f:563).
- In REDIST, the snow-drift boundary block runs outside the boundary test, with the neighbour indices left over from the last boundary face, and subtracts the water-runoff solute terms instead of its own (f77src/ecosys_core/redist.f:1076-1096). This can put spurious values into `RUNOFF` and the `SUR_DI*_FLX` columns of interior cells; it is an apparent defect that needs confirmation (see [transect_and_multicell_output.md](transect_and_multicell_output.md)).
- The output window converts dates after February as if every year were leap (f77src/ecosys_core/fouts.f:63).
- A control-file YES on a slot that has no column definition still adds a column, of zeros, under a stale header (f77src/ecosys_core/fouts.f:83-138, f77src/ecosys_core/outsd.f:35-37).

## Secondary documents

- `ecosys_output_rows.xlsx` (repository root) lists header names by slot, but from an older version: 18 of its 548 names differ from this commit, for example `SURF_DOC_FLUX` where the source writes `SUR_DOC_SED_FLX` (f77src/ecosys_core/fouts.f:312), `PSI_12` where the source writes `SEDIMENT` (f77src/ecosys_core/fouts.f:397), and `CO2_15` where the source writes `CO2_LIT` (f77src/ecosys_core/fouts.f:106). It has no units. Do not match headers against it.
- `ecosys_documentation.pdf` describes the science (decomposition, energy balance, plant growth) and does not describe output files.
- `README.md` gives the run command (`./ecosys.x < runscript_test`) and says output lands in `outputs/`.

## Not covered here

The dynamic-visualization output written by `VISUAL` when option-file line 4 is YES (f77src/ecosys_driver/soil.f:181-186) and the content of `logfile2` and `logfile3` are not documented in this section.
