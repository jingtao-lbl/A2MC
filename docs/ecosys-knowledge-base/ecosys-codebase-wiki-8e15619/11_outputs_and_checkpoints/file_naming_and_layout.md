**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Output file names, header and row formats, the SPLIT post-processing step, the calendar and row counts
**Last verified:** 2026-11-27

# File naming and layout

## Two kinds of output file

Every selected tape produces, per scene, one landscape file holding all cells, and then, at the end of the scene, one per-cell file per cell (soil) or per cell and plant type (plant).

| kind | name | built at | opened/written at |
|---|---|---|---|
| soil landscape file | `'0' // year // tape`, e.g. `01800dc` | `OUTS(N-20)=CHARO//CHARR//DATAC(N,NE,NEX)` with `CHARO='0'` (f77src/ecosys_core/fouts.f:26, f77src/ecosys_core/fouts.f:40) | unit `N+10` = 31..40 (f77src/ecosys_core/fouts.f:78-79) |
| plant landscape file | `'1' // year // tape`, e.g. `11800dc` | same with `CHARO='1'` (f77src/ecosys_core/foutp.f:28, f77src/ecosys_core/foutp.f:41) | unit `N+20` = 41..50 (f77src/ecosys_core/foutp.f:63-64) |
| soil per-cell file | `XX YY '0' year tape '.txt'`, e.g. `010101800dc.txt` | `OUTFILS(N-20,NY,NX)=CHARX//CHARY//CHARZ//CHARR//DATAC` with `CHARZ='0'` (f77src/ecosys_core/fouts.f:27, f77src/ecosys_core/fouts.f:55-56) | `SPLIT` appends `.txt`, unit `N+30` (f77src/ecosys_core/split.f:29-33, f77src/ecosys_core/split.f:55) |
| plant per-cell file | `XX YY Z year tape '.txt'`, e.g. `010111800dc.txt` | `OUTFILP(N-20,NZ,NY,NX)=CHARX//CHARY//CHARZ//CHARR//DATAC` with `CHARZ` = plant-type index `NZ` (f77src/ecosys_core/foutp.f:57-59) | unit `N+40` (f77src/ecosys_core/split.f:74-78, f77src/ecosys_core/split.f:100) |

The fields of a per-cell name, left to right:

| characters | field | source |
|---|---|---|
| 1-2 | `XX` = column `NX`, zero-padded to 2 digits | `CHARX`, f77src/ecosys_core/fouts.f:43-48 |
| 3-4 | `YY` = row `NY`, zero-padded | `CHARY`, f77src/ecosys_core/fouts.f:49-54 |
| 5 | `0` for a soil file; `1`..`5` = plant-type slot `NZ` for a plant file | f77src/ecosys_core/fouts.f:27, f77src/ecosys_core/foutp.f:57 |
| 6-9 | scene start year `IYRC` | `WRITE(CHARR,'(I4)')IYRC`, f77src/ecosys_core/fouts.f:39; `IYRC=IDATA(3)`, f77src/ecosys_core/reads.f:115 |
| 10- | the control-file name from the runscript (`dc`, `dw`, ...) | `DATAC(N,NE,NEX)` |

The column comes first: `NX` is the column (west to east, `NHW..NHE`) and `NY` the row (north to south, `NVN..NVS`), as read from runscript line 1 (f77src/ecosys_driver/main.f:48). The grid is at most 10 x 10 (`JX=10`, `JY=10`) with at most 5 plant types per cell (`JP=5`), so the two-digit and one-digit fields always suffice (f77src/ecosys_core/parameters.h:1-2). The plant digit is the slot of that plant type in that cell's list in the plant management file, not a global species code; see [transect_and_multicell_output.md](transect_and_multicell_output.md).

All output files go to `./outputs/` (`outdir`, f77src/ecosys_driver/main.f:37; landscape files f77src/ecosys_core/fouts.f:79, f77src/ecosys_core/foutp.f:64; per-cell files f77src/ecosys_core/split.f:32).

## Why both `.txt` and bare files exist

During the scene, `OUTSD`, `OUTSH`, `OUTPD` and `OUTPH` write one row per cell (and per plant type) per output time into the landscape file, each row starting with the per-cell file name as a 16-character label, for example `010101800dc` (f77src/ecosys_core/outsd.f:97-98, f77src/ecosys_core/outpd.f:115-116). At the end of the scene `SOIL` calls `SPLIT` (f77src/ecosys_driver/soil.f:229). For each cell and each tape, `SPLIT` rewinds the landscape file, copies the header, reads every row, and writes those whose label equals that cell's name to `<name>.txt`, dropping the label (f77src/ecosys_core/split.f:24-69 soil, f77src/ecosys_core/split.f:70-125 plant).

The landscape files are not deleted. The alternative `SPLITC`, which calls the C routines `splits_` and `splitp_` and then runs `rm -f` on the landscape files (f77src/ecosys_core/splitc.f:22-39), is compiled (f77src/ecosys_core/CMakeLists.txt:82, f77src/ecosys_core/CMakeLists.txt:96-97) but its call is commented out (f77src/ecosys_driver/soil.f:231). The lines around it (`Cifdef _WIN_`, `Celse`, `Cendif`, f77src/ecosys_driver/soil.f:228-232) are comments too, so the Fortran `SPLIT` path runs on every platform. Had `SPLITC` run, its per-cell files would have had no `.txt` suffix (f77src/ecosys_core/splits.c:49, f77src/ecosys_core/splitp.c:140) and its `rm -f` would have looked for the landscape file in the run directory rather than `outputs/` (f77src/ecosys_core/splitc.f:30-31).

So the observed 60 files are 4 tapes x 3 years x {1 soil landscape, 1 plant landscape, 1 soil `.txt`, 2 plant `.txt`}.

## Header line

Written once per landscape file by `FOUTS`/`FOUTP` and copied by `SPLIT`:

- hourly tapes (`N<=25`): `WRITE(LUN,'(A12,2A8,50A16)')CDOY,DATE,HOUR,(HEAD(K),K=1,M)` (f77src/ecosys_core/fouts.f:576-577, f77src/ecosys_core/foutp.f:332-333);
- daily tapes (`N>=26`): `WRITE(LUN,'(A12,A8,50A16)')CDOY,DATE,(HEAD(K),K=1,M)` (f77src/ecosys_core/fouts.f:578-579, f77src/ecosys_core/foutp.f:334-335).

`CDOY`, `DATE`, `HOUR` are the literals `DOY`, `DATE`, `HOUR` (f77src/ecosys_core/fouts.f:22-24). So a header is `DOY DATE [HOUR]` followed by the names of the selected columns in slot order, each in a 16-character field. There are at most 50 columns per tape. Header names contain no blanks, so splitting on whitespace yields the column names; the names `[TNC]`, `[SOL._C]`, `GRAIN_NO.`, `BRANCH_NO.` and `NODE_NO.` contain brackets and dots and must be matched literally.

## Data rows

| file | format | where |
|---|---|---|
| landscape, daily | `A16` label, `F8.3` DOY, `4X`, `A8` DATE, `50E16.7E3` values | f77src/ecosys_core/outsd.f:97, f77src/ecosys_core/outpd.f:115 |
| landscape, hourly | `A16`, `F8.3`, `4X`, `A8`, `I8` hour `J`, `50E16.7E3` | f77src/ecosys_core/outsh.f:106, f77src/ecosys_core/outph.f:65 |
| landscape, daily plant heat | `A16`, `F8.3`, `4X`, `A8`, `A16` stage text, `I16` branch count, `50E16.7E3` | f77src/ecosys_core/outpd.f:287-288 |
| per-cell `.txt`, daily | `F8.3`, `4X`, `A8`, `50E16.8` | f77src/ecosys_core/split.f:62-63, f77src/ecosys_core/split.f:108-109 |
| per-cell `.txt`, hourly | `F8.3`, `4X`, `A8`, `I8`, `50E16.8` | f77src/ecosys_core/split.f:41-42, f77src/ecosys_core/split.f:86-87 |
| per-cell `.txt`, daily plant heat | `F8.3`, `4X`, `A8`, `A16`, `I16`, `50E16.8` | f77src/ecosys_core/split.f:116-117 |

`SPLIT` reads the `E16.7E3` fields of the landscape file with an `E16.8` edit descriptor and writes `E16.8` (f77src/ecosys_core/split.f:59-63), so the `.txt` file shows 8 significant digits with a two-digit exponent (`0.89419700E+03`) where the landscape file shows 7 digits with a three-digit exponent (`0.8941970E+003`). The values carry no extra precision; the eighth digit is a reformatting artifact.

The fields are fixed width and every value field is 16 characters, so the file can be read either by column positions or by splitting on whitespace. A two-digit exponent field cannot hold a magnitude below 1E-99 or above 1E+99; Fortran then drops the letter `E` (`0.12345678-100`). None of the 60 observed files contains such a value, but a parser should treat a token matching `[0-9][+-][0-9]{3}` as a float with exponent rather than fail. One writer floors its value at `1.0E-64` (snow water equivalent, f77src/ecosys_core/outsh.f:123), safely inside the range.

### The daily plant heat tape

Its first two selectable columns are not numbers: slot 51 `GROWTH_STG` is the text `CHEAD` and slot 52 `BRANCH_NO.` is the integer `IHEAD=NBR` (f77src/ecosys_core/outpd.f:235-263). Both still increment the column counter `M`, and the row is written as `CHEAD, IHEAD, (HEAD(K),K=3,M)` (f77src/ecosys_core/outpd.f:288): `M-2` reals. `SPLIT` reads that row with `(A16,F8.3,4X,A8,A16,I16,50E16.8)` and asks for `NOUTP(10)` reals, where `NOUTP(10)` counts every YES slot including the two non-numeric ones (f77src/ecosys_core/foutp.f:330, f77src/ecosys_core/split.f:113-114). The read runs past the end of the record, the missing fields are taken as blank and read as zero, and `SPLIT` writes `NOUTP(10)` reals (f77src/ecosys_core/split.f:116-117). Every `.txt` row of this tape therefore ends with two `0.00000000E+00` values that have no header. The observed `010111800dh.txt` has 10 header tokens and 12 tokens per data row, while the landscape file `11800dh` has exactly the 6 numeric values per row.

Further consequences: if only one of slots 51 and 52 is YES, the `K=3` start drops the first real column and shifts the rest; if 51 is NO, `CHEAD` stays blank (f77src/ecosys_core/outpd.f:235) and is written as 16 blanks, so whitespace splitting loses a token. Keep both YES or both NO. `CHEAD` values are `PLANTING`, `EMERGENCE`, `FLORAL_INIT.`, `JOINTING`, `ELONGATION`, `HEADING`, `ANTHESIS`, `SEED_FILL`, `SEED_NO._SET`, `SEED_MASS_SET`, `END_SEED_FILL`, each with two leading blanks (f77src/ecosys_core/outpd.f:242-257).

## Time columns and the calendar

- `DOY` is set every hour in `HOUR1` as `DOY=I-1+J/24` (f77src/ecosys_core/hour1.f:109-110). An hourly row for hour `J` of day `I` shows `I-1+J/24` (e.g. 1.125 for hour 3 of day 1) and also `J` in the `HOUR` column; the row for `J=24` shows `I.000`. A daily row is written after hour 24 (f77src/ecosys_driver/soil.f:102-208) and shows `I.000`.
- `DATE` is `CDATE`, built once per day in `DAY` as `DDMMYYYY` (f77src/ecosys_core/day.f:42-57). Its year is `IDATA(3)`, the start year of the scene (f77src/ecosys_core/day.f:53).
- Leap years: `READS` sets the length of the year `LYRC` to 366 when `MOD(year,4)=0` (f77src/ecosys_core/reads.f:181-184) and `DAY` adds 29 February under the same test (f77src/ecosys_core/day.f:47-48). There is no century rule, so 1800 has 366 days in ecosys although it has 365 in the Gregorian calendar.

## The observed line counts, explained

| file | lines | why |
|---|---|---|
| `010101800dw.txt` (soil, 1800) | 367 | header + 366 days: 1800 is leap in ecosys, and the window is `0101`..`3112` |
| `010101801dw.txt` (soil, 1801) | 366 | header + 365 days |
| `010111800dc.txt` (plant type 1, 1800) | 294 | header + 293 days: rows start on day 74 |
| `010111801dc.txt` (plant type 1, 1801) | 366 | header + 365 days: the perennial plant exists all year |
| `11800dc` (plant landscape, 1800) | 587 | header + 2 plant types x 293 days |

Plant rows are written only when `IFLGC(NZ,NY,NX)=1` (f77src/ecosys_core/outpd.f:42, hourly f77src/ecosys_core/outph.f:42), the flag that `HFUNC` sets once the day reaches the planting day `IDAY0` (f77src/ecosys_core/hfunc.f:76-88). The sample plant management files `shrubp` and `grassp` give the planting date `15039999`. `READQ` turns it into a day of year with its own leap test on the year in the file (f77src/ecosys_core/readq.f:659-666); 9999 is not divisible by 4, so 15 March becomes day 74. In the leap year 1800, day 74 is 14 March, which is the `DATE` of the first plant row (`14031800`). A plant file therefore starts and stops with the plant's presence; a plant that dies or is harvested out stops producing rows, and a parser must align plant rows to soil rows by `DATE`.

`IOUT` and `JOUT` thin the rows further: daily rows are written only when `I` is a multiple of `IOUT` (f77src/ecosys_driver/soil.f:204), hourly rows only when `J` is a multiple of `JOUT` (f77src/ecosys_driver/soil.f:173). With `IOUT=1` every day appears.

## One file per scene, and scenes that span years

`FOUTS` and `FOUTP` reopen every unit with a new name at the start of each scene (f77src/ecosys_driver/soil.f:30, f77src/ecosys_driver/soil.f:62), and `SPLIT` runs at each scene's end (f77src/ecosys_driver/soil.f:229). The file names and the `DATE` year both use the scene's start year (f77src/ecosys_core/fouts.f:39, f77src/ecosys_core/day.f:53). The sample runscript uses one scene per calendar year, each with its own option file (`opt1800`, `opt1801`, ...), which gives one file per year. A scene whose option file spans more than one calendar year would put several years into a single file named after the first, with `DATE` still showing the first year; this layout is not exercised by the sample and is not recommended for A2MC cases.

## Parsing recipe

1. List `outputs/*.txt`; parse the name with `^(\d{2})(\d{2})(\d)(\d{4})(.+)\.txt$` into column, row, plant digit (0 = soil), year, tape.
2. Read the first line as the header; split on whitespace.
3. For the daily plant heat tape, read `DOY`, `DATE`, the text `GROWTH_STG`, the integer `BRANCH_NO.`, then as many reals as there are remaining header names, and ignore the two trailing zeros.
4. Look each (tape, header) up in `ecosys_output_info_8e15619.yaml` for units, semantics and area basis; convert cumulative columns to per-day or per-period values before scoring (see [soil_daily_columns.md](soil_daily_columns.md)).
