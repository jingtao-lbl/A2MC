**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Runscript output-control entries and the grammar of output-control files (`dc`, `dw`, `dn`, `dh`)
**Last verified:** 2026-11-27

# Output-control files

What ecosys writes is decided per scene by ten file names in the runscript. Each name points to a small text file, the output-control file, that gives a date window and 100 YES/NO switches. One file drives both the soil columns and the plant columns of its tape.

## Where the ten entries sit in the runscript

`main.f` reads the runscript from standard input in this order (f77src/ecosys_driver/main.f:48-96):

| runscript line(s) | read into | meaning |
|---|---|---|
| 1 | `NHW,NVN,NHE,NVS,idispq` (f77src/ecosys_driver/main.f:48) | west column, north row, east column, south row of the grid, and a display flag; `1 1 1 1 1` is one cell |
| 2 | `DATA(1)` (f77src/ecosys_driver/main.f:52) | site file; its first two characters also name the checkpoint files (f77src/ecosys_core/reads.f:165) |
| 3 | `DATA(2)` (f77src/ecosys_driver/main.f:56) | topography file |
| 4 | `NAX,NDX` (f77src/ecosys_driver/main.f:61) | number of scenarios, and how many times the whole set repeats; `0 0` ends the run (f77src/ecosys_driver/main.f:62) |
| per scenario | `NAY,NDY` (f77src/ecosys_driver/main.f:68) | scenes in this scenario, and repeats of it |
| per scene, 1 | `DATAC(3,NE,NEX)` (f77src/ecosys_driver/main.f:78) | weather file |
| per scene, 2 | `DATAC(4,NE,NEX)` (f77src/ecosys_driver/main.f:82) | option file (dates, checkpoint switches, `JOUT`, `IOUT`, `KOUT`) |
| per scene, 3 | `DATAC(9,NE,NEX)` (f77src/ecosys_driver/main.f:86) | land management file |
| per scene, 4 | `DATAC(10,NE,NEX)` (f77src/ecosys_driver/main.f:90) | plant management file |
| per scene, 5 to 14 | `DATAC(21..30,NE,NEX)` (f77src/ecosys_driver/main.f:94-96) | the ten output-control entries |

Every name is read as `A16` (f77src/ecosys_driver/main.f:43), so a name is at most 16 characters; a tape name used in output should in practice be at most 7 (see "Name length" below).

The sample runscript `runscript_orient3` (one cell, `3 1` = three one-scene scenarios run once) gives every scene the same ten entries: `NO NO NO NO NO dc dw dn NO dh`, so the hourly tapes are all off and the daily C, water, N and heat tapes are on, daily P off.

## The ten entries

| entry | `DATAC` index `N` | tape | soil writer | plant writer | sample |
|---|---|---|---|---|---|
| 1 | 21 | hourly carbon | `OUTSH` (f77src/ecosys_core/outsh.f:49) | `OUTPH` (f77src/ecosys_core/outph.f:50) | NO |
| 2 | 22 | hourly water | f77src/ecosys_core/outsh.f:113 | f77src/ecosys_core/outph.f:72 | NO |
| 3 | 23 | hourly nitrogen | f77src/ecosys_core/outsh.f:178 | f77src/ecosys_core/outph.f:107 | NO |
| 4 | 24 | hourly phosphorus | f77src/ecosys_core/outsh.f:229 | f77src/ecosys_core/outph.f:186 | NO |
| 5 | 25 | hourly heat ("eco") | f77src/ecosys_core/outsh.f:245 | f77src/ecosys_core/outph.f:232 | NO |
| 6 | 26 | daily carbon | `OUTSD` (f77src/ecosys_core/outsd.f:48) | `OUTPD` (f77src/ecosys_core/outpd.f:50) | `dc` |
| 7 | 27 | daily water | f77src/ecosys_core/outsd.f:104 | f77src/ecosys_core/outpd.f:122 | `dw` |
| 8 | 28 | daily nitrogen | f77src/ecosys_core/outsd.f:168 | f77src/ecosys_core/outpd.f:140 | `dn` |
| 9 | 29 | daily phosphorus | f77src/ecosys_core/outsd.f:456 | f77src/ecosys_core/outpd.f:192 | NO |
| 10 | 30 | daily heat | f77src/ecosys_core/outsd.f:738 | f77src/ecosys_core/outpd.f:233 | `dh` |

A tape is on when its entry is anything other than the literal `NO` (f77src/ecosys_core/fouts.f:37, f77src/ecosys_core/foutp.f:39). The entry is then both a file to read (the control file, opened from the run directory, f77src/ecosys_core/fouts.f:38) and the suffix of every output file of that tape (f77src/ecosys_core/fouts.f:40, f77src/ecosys_core/fouts.f:55-56).

Different scenes may name different control files. Because `FOUTS` and `FOUTP` run at the start of every scene (f77src/ecosys_driver/soil.f:30, f77src/ecosys_driver/soil.f:62), the selection can change from year to year; a parser must read the header of each file rather than assume one column list for a whole run.

## Grammar of a control file

`FOUTS` reads the control file of tape `N` as follows (f77src/ecosys_core/fouts.f:59-77):

| line | content | read as | used for |
|---|---|---|---|
| 1 | first day to write, `DDMM` (e.g. `0101`) | a number `DY`; day = `INT(DY/100)`, month = the remainder (f77src/ecosys_core/fouts.f:60-62) | `IDATA(N)`, the first day of year written (f77src/ecosys_core/fouts.f:68) |
| 2 | last day to write, `DDMM` (e.g. `3112`) | same | `IDATA(N+20)`, the last day of year written (f77src/ecosys_core/fouts.f:69) |
| 3 to 52 | `YES` or `NO` for slots 1 to 50 | `A3` into `CHOICE(1..50,N-20)` (f77src/ecosys_core/fouts.f:72-75) | soil columns of this tape |
| 53 to 102 | `YES` or `NO` for slots 51 to 100 | `CHOICE(51..100,N-20)` | plant columns of this tape (f77src/ecosys_core/foutp.f:70, f77src/ecosys_core/outpd.f:52) |

Reading stops at end of file (f77src/ecosys_core/fouts.f:74), and `CHOICE` holds 102 lines per tape (f77src/ecosys_core/fouts.f:14). Only the exact upper-case `YES` switches a slot on (f77src/ecosys_core/fouts.f:86); any other text, including `yes` or a blank line, is off. The four sample files are 102 lines long and use Windows line endings; the `A3` read takes the first three characters, so the trailing carriage return does no harm.

So slot `k` is on line `k+2`. Columns appear in the output in increasing slot order, one per YES slot (the loop `DO L=1,50` in f77src/ecosys_core/fouts.f:85 and `DO K=1,50` in f77src/ecosys_core/outsd.f:50 run in the same order).

`FOUTP` does not open the control file again. It uses the `CHOICE` array that `FOUTS` already filled, which lives in the common block `/FILEC/` (f77src/ecosys_core/filec.h:2), and the same window `IDATA(N)`, `IDATA(N+20)` (f77src/ecosys_core/outpd.f:51). The window therefore applies to soil and plant columns alike, and to every cell and plant type: the control file is global to the grid.

### The date window

A row is written only when the day of year `I` satisfies `IDATA(N) <= I <= IDATA(N+20)` (daily soil: f77src/ecosys_core/outsd.f:49; daily plant: f77src/ecosys_core/outpd.f:51; hourly: f77src/ecosys_core/outsh.f:50, f77src/ecosys_core/outph.f:51).

The conversion from `DDMM` to day of year is `30*(month-1) + ICOR(month-1) + day + LPY`, with `ICOR` the month correction table (f77src/ecosys_core/fouts.f:65, f77src/ecosys_driver/main.f:20). January dates skip the formula (f77src/ecosys_core/fouts.f:64, f77src/ecosys_core/fouts.f:67). `FOUTS` sets `LPY=1` whenever the month is after February (f77src/ecosys_core/fouts.f:63) and never resets it to 0 and never tests the year; contrast `READS`, which sets `LPY=0` and tests `MOD(year,4)` (f77src/ecosys_core/reads.f:178-183). Consequences:

- `0101` to `3112` gives days 1 to 366, which covers every day of every year. This is what the sample files use.
- A bound after February, for example `0103` (1 March), becomes day 61, which is 1 March in a leap year but 2 March in other years: in non-leap years the window starts and ends one day late.
- A bound in February leaves `LPY` at whatever value the uninitialized local variable holds.

### Name length

Per-cell output names are built as column (2 characters) + row (2) + plant-type digit (1) + year (4) + the control-file name, into a `CHARACTER*16` variable (f77src/ecosys_core/fouts.f:13, f77src/ecosys_core/fouts.f:55-56). Nine characters are used before the name, so a control-file name longer than 7 characters is silently truncated in the file name and in the row labels SPLIT matches on. The landscape file name (`0` or `1`, year, name) has 5 characters before the name (f77src/ecosys_core/fouts.f:40) and also truncates at 16.

## Which slots exist on each tape

A slot has a column only if `FOUTS`/`FOUTP` give it a header and `OUTSD`/`OUTSH`/`OUTPD`/`OUTPH` give it a value. The two lists agree slot for slot at this commit (checked by parsing both). The slots without a definition are:

| tape | defined slots | undefined slots |
|---|---|---|
| hourly C (soil / plant) | 1-50 / 51-58 | none / 59-100 |
| hourly water | 1-50 / 51-71 | none / 72-100 |
| hourly N | 1-37 / 51-85 | 38-50 / 86-100 |
| hourly P | 1-2 / 51-67 | 3-50 / 68-100 |
| hourly heat | 1-35 / 51-56 | 36-50 / 57-100 |
| daily C | 1-32, 41-50 / 51-92 | 33-40 / 93-100 |
| daily water | 1-50 / 51-53 | none / 54-100 |
| daily N | 1-50 / 51-73 | none / 74-100 |
| daily P | 1-44, 47-48 / 51-69 | 45, 46, 49, 50 / 70-100 |
| daily heat | 1-50 / 51-59 | none / 60-100 |

A YES on an undefined slot is not ignored. The writer still increments the column counter `M` and writes `HEAD(M)`, which was reset to 0.0 at the start of the tape (for example f77src/ecosys_core/outsd.f:35-37, f77src/ecosys_core/outsd.f:51-52), so the column is all zeros. The header writer also increments `M` without assigning `HEAD(M)` (f77src/ecosys_core/fouts.f:86-87), so the header text is whatever the 16-character `HEAD(M)` held from the previous tape processed in the same call, or undefined for the first. Keep undefined slots at NO.

The meaning of every defined slot is in [soil_daily_columns.md](soil_daily_columns.md), [plant_daily_columns.md](plant_daily_columns.md) and [hourly_outputs.md](hourly_outputs.md), and in the YAML registry.

## The sample control files decoded

The four files in `examples/sample_run/` are identical to the ones used by the observed run. Their YES slots and the resulting header columns (confirmed against the 1800 `.txt` files of cell 01,01):

| file | tape | soil YES slots | soil columns written | plant YES slots | plant columns written |
|---|---|---|---|---|---|
| `dc` | daily C | 1, 2, 4-8, 10-25, 43-48, 50 | RESIDUE_C, HUMUS_C, LITTER_C, CO2_FLUX, O2_FLUX, AUTO_RESP, MICRO_C, CH4_FLUX, SUR_DOC_SED_FLX, SUB_DOC_FLX, SUR_DIC_FLX, SUB_DIC_FLX, ATM_CO2, NBP, FIRE_CO2, SOC_1..SOC_8, ECO_LAI, ECO_GPP, ECO_RA, ECO_NPP, ECO_RH, FIRE_CH4, STG_DEAD (30) | 51, 52, 58, 62, 63, 67-78, 87-91 | SHOOT_C, LEAF_C, ROOT_C, LAI, GPP, AUTO_RESP, ABV_GRD_RESP, [SOL._C], HVST_C, DNS_RT_1..DNS_RT_8, STG_DEAD_C, FIRE_CO2, FIRE_CH4, NPP, CAN_HT (22) |
| `dw` | daily water | 1, 2, 4, 6-10, 21-24, 35-38, 49, 50 | PRECN, ET, WATER, SNOWPACK, WTR_1..WTR_4, ICE_1..ICE_4, PSI_1..PSI_4, ACTV_LYR, WTR_TBL (18) | 51-53 | TRANSPN, WTR_STRESS, OXY_STRESS (3) |
| `dn` | daily N | 1, 2, 4-18, 30-33, 50 | RESIDUE_N, HUMUS_N, NET_PL_EXCH_N, NH4, NO3, SUR_DON_SED_FLX, SUB_DON_FLX, SUR_DIN_FLX, SUB_DIN_FLX, N2O_FLUX, NH3_FLUX, N2_FIXN, MICRO_N, NH4_1..NH4_4, NO3_1..NO3_4, N2_FLUX (22) | 51, 52, 61-68 | SHOOT_N, LEAF_N, UPTK_N, LITTER_N, TL_N_FIXED, [SOL_N], N_STRESS, [SOL_P], P_STRESS, NH3_FLUX (10) |
| `dh` | daily heat | 2, 3, 7-15, 36, 37 | TMAX_AIR, TMIN_AIR, PRECN, TMAX_SOIL_1, TMIN_SOIL_1 .. TMAX_SOIL_4, TMIN_SOIL_4, TMAX_LITTER, TMIN_LITTER (13) | 51, 52, 54-59 | GROWTH_STG, BRANCH_NO., RUB_ACTVN, LEAF_rNC, LEAF_rPC, MIN_LWP, O2_STRESS, TEMP_STRESS (8) |

All four start with `0101` and `3112`, so every day is written. Two different tapes can carry the same header name (`PRECN` is on both `dw`, as the annual cumulative, and `dh`, as the daily total; `AUTO_RESP` is on the soil and plant C tapes with different meanings), so a parser must key columns by (tape, header), not by header alone.

## Practical advice for a calibration case

- Name control files with at most 7 characters, as the sample does.
- Keep the window `0101`/`3112` unless a shorter window is needed; a window starting after February shifts by a day in non-leap years.
- For the daily plant heat tape keep slots 51 (`GROWTH_STG`) and 52 (`BRANCH_NO.`) either both YES or both NO; the writer always skips the first two numeric slots it counted (f77src/ecosys_core/outpd.f:288, see [plant_daily_columns.md](plant_daily_columns.md)).
- Never set an undefined slot to YES.
