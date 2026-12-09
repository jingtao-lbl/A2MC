**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The runscript (standard input to `main.f`), scenario and scene loops, file-name handling, Fortran unit map, and when each input reader runs
**Last verified:** 2026-11-27

# Runscript and file roles

The ecosys executable takes no command-line arguments on Unix. It reads a runscript from standard input, collects file names into character arrays, and then runs the model scene by scene. This page documents that grammar exactly as `f77src/ecosys_driver/main.f` reads it, and the rules that every file name in a deck obeys.

## How the program finds its files

`main.f` calls `GETCWD` and inspects the first characters of the working directory (`f77src/ecosys_driver/main.f:21-26`). If the path looks like a DOS path (second character `:` and first character not `/` or `~`), it opens the runscript named by command-line argument 1 on unit 5, changes directory to argument 2, and uses the prefix `.\` (`f77src/ecosys_driver/main.f:25-33`). Otherwise (Unix) it sets the prefix `./` and the output directory `./outputs/` (`f77src/ecosys_driver/main.f:34-38`), and unit 5 is the process's standard input, because no `OPEN(5,...)` is executed on that branch. The program then runs `mkdir -p` on the output directory (`f77src/ecosys_driver/main.f:39`). A Unix run is therefore launched from inside the deck folder as `ecosys.x < runscript`.

Every reader opens its input as `TRIM(PREFIX)//<name>` with `STATUS='OLD'` (for example `f77src/ecosys_core/readi.f:38-39`, `f77src/ecosys_core/reads.f:40-44`, `f77src/ecosys_core/readq.f:45-48`, `f77src/ecosys_core/routq.f:57`), so every input file must sit in the working directory and must already exist, or the OPEN fails.

### The 16-character name limit

Every file name held by the driver is `CHARACTER*16`: the runscript arrays `DATA(30)`, `DATAC(30,250,250)`, and the plant arrays `DATAP`, `DATAM`, `DATAX`, `DATAY` (`f77src/ecosys_driver/main.f:13-15`, `f77src/ecosys_core/routq.f:13-14`). The runscript lines are read with `FORMAT(A16)` (`f77src/ecosys_driver/main.f:43`), so only the first 16 characters of each line are kept. The soil file name in the topography file is also read with `A16` (`f77src/ecosys_core/readi.f:159-160`). Names that appear inside other files (plant management, soil management) are read list-directed into the same 16-character variables (`f77src/ecosys_core/routq.f:70`, `f77src/ecosys_core/reads.f:787`). A name longer than 16 characters is silently truncated and then opened under the truncated name. Because the prefix is `./` and there is no path handling, a name cannot usefully contain a directory.

### The literal name `NO`

Many slots accept the string `NO` to mean "no file". The checks are on the full 16-character value, which Fortran pads with blanks, so the slot must contain exactly `NO` (`f77src/ecosys_core/reads.f:42`, `f77src/ecosys_core/routq.f:55`, `f77src/ecosys_core/readq.f:42-53`, `f77src/ecosys_core/fouts.f:37`). One slot only looks optional: the weather file is opened unconditionally with `STATUS='OLD'` (`f77src/ecosys_core/reads.f:40`) before the code tests it against `NO` (`f77src/ecosys_core/reads.f:220`), so a weather slot set to `NO` fails at the OPEN unless a file literally named `NO` exists. The defaults written for the no-weather case (`f77src/ecosys_core/reads.f:659-678`) are therefore reachable only in that odd circumstance.

## Runscript grammar

All reads are from unit 5. "List-directed" means `READ(5,*)`, which accepts values separated by blanks or commas and continues onto the next line if a line holds fewer values than the READ wants; "A16" means the line is taken as text and cut at 16 characters.

| Record | Content | Read as | Citation |
|---|---|---|---|
| 1 | `NHW NVN NHE NVS idispq` | list-directed integers | `f77src/ecosys_driver/main.f:48` |
| 2 | site file name, stored in `DATA(1)` | A16 | `f77src/ecosys_driver/main.f:52` |
| 3 | topography file name, stored in `DATA(2)` | A16 | `f77src/ecosys_driver/main.f:56` |
| 4 | `NAX NDX` (a script block header; `0 0` ends the run) | list-directed integers | `f77src/ecosys_driver/main.f:61-62` |
| then, for each of the `NAX` scenarios | `NAY NDY` (number of scenes in this scenario, times the scenario repeats) | list-directed integers | `f77src/ecosys_driver/main.f:67-70` |
| then, for each of the `NAY` scenes, 14 lines | weather file `DATAC(3)`, weather-options file `DATAC(4)`, land (soil) management file `DATAC(9)`, plant management file `DATAC(10)`, then ten output-control names `DATAC(21)` to `DATAC(30)` | A16 each | `f77src/ecosys_driver/main.f:74-97` |

After the `NAX` scenarios of a block have been read, the block is executed and the program reads the next `NAX NDX` record (`f77src/ecosys_driver/main.f:112`, back to label 100 at `f77src/ecosys_driver/main.f:61`). A record `0 0` stops the program (`f77src/ecosys_driver/main.f:62`, `f77src/ecosys_driver/main.f:113`). An end of file while reading a scene's weather name also stops it (`END=1000` at `f77src/ecosys_driver/main.f:78`).

### Record 1 fields

| Field | Meaning | Source evidence |
|---|---|---|
| `NHW` | westernmost grid column index | used as the lower bound of every column loop, for example `f77src/ecosys_core/readi.f:85` and the west-boundary test `NX.EQ.NHW` at `f77src/ecosys_core/watsub.f:3922` |
| `NVN` | northernmost grid row index | lower bound of every row loop (`f77src/ecosys_core/readi.f:86`); north boundary test (`f77src/ecosys_core/watsub.f:3959`) |
| `NHE` | easternmost grid column index | upper bound of column loops; east boundary test `NX.EQ.NHE` (`f77src/ecosys_core/watsub.f:3907`); also the number of column widths read from the site file (`f77src/ecosys_core/readi.f:80`) |
| `NVS` | southernmost grid row index | upper bound of row loops; south boundary test (`f77src/ecosys_core/watsub.f:3944`); number of row widths read (`f77src/ecosys_core/readi.f:81`) |
| `idispq` | `1` writes a human-readable echo of every plant-type file to `plant_trait.<year>.desc`; any other value writes nothing | `f77src/ecosys_core/readq.f:27-31`, `f77src/ecosys_core/readq.f:187-557` |

`idispq` lives in COMMON `/FILEC/` (`f77src/ecosys_core/filec.h:1-2`). Because the record is list-directed, a runscript with only four values on line 1 would make the READ continue onto line 2 and try to read the site file name as an integer, which is a read error. The fifth value is therefore mandatory at this commit. The grid indices are bounded by the array sizes `JX=10` columns and `JY=10` rows (`f77src/ecosys_core/parameters.h:1-2`); the readers index cells directly with these numbers, so `NHE` must not exceed 10 and `NVS` must not exceed 10.

### Loop semantics and limits

The execution loops are, from outermost to innermost (`f77src/ecosys_driver/main.f:102-108`):

```
DO NTX = 1, NDX          ! repeat the whole block
  DO NEX = 1, NAX        ! scenario
    DO NT = 1, ND(NEX)   ! repeat this scenario (NDY)
      DO NE = 1, NA(NEX) ! scene (NAY)
        CALL SOIL(...)
```

Each `CALL SOIL` is one scene. A scene's dates come from its options file (see [weather_and_options_files.md](weather_and_options_files.md)); when a scenario or block repeats, the readers shift years by the scenario and block lengths `NF` and `NFX` (`f77src/ecosys_core/reads.f:111-146`, `f77src/ecosys_core/readq.f:674`). The arrays in `main.f` hold up to 250 scenes per scenario and 250 scenarios (`DATAC(30,250,250)` and `NA(250)`, `ND(250)`, `f77src/ecosys_driver/main.f:12-14`). The readers declare the same dummy arrays as `NA(10)`, `ND(10)` (`f77src/ecosys_core/readi.f:18`, `f77src/ecosys_core/reads.f:18`, `f77src/ecosys_core/readq.f:16`) and still index them with `NEX` (for example `NA(NEX)` at `f77src/ecosys_core/reads.f:128`); with the sample's 211 scenarios this works only because Fortran 77 passes the address of the caller's array and the build does not check bounds.

## The ten output-control entries

Entries `DATAC(21)` to `DATAC(25)` select hourly output and `DATAC(26)` to `DATAC(30)` select daily output: the hourly writers loop `N=21,25` (`f77src/ecosys_core/outsh.f:34`, `f77src/ecosys_core/outph.f:33`) and the daily writers loop `N=26,30` (`f77src/ecosys_core/outsd.f:33`, `f77src/ecosys_core/outpd.f:33`). Each non-`NO` entry names an output-control file that `FOUTS` opens from the working directory (`f77src/ecosys_core/fouts.f:36-38`); its first two records are start and end dates written `DDMM` (`f77src/ecosys_core/fouts.f:59-70`). The content of those files belongs to the outputs section of this wiki. In `runscript_test` every scene sets the five hourly entries to `NO` and the daily entries to `dc dw dn NO dh` (checked in the file).

## Fortran unit map for inputs

| Unit | File | Opened at |
|---|---|---|
| 5 | runscript (standard input on Unix) | `f77src/ecosys_driver/main.f:28` (DOS only) |
| 1 | site file `DATA(1)` | `f77src/ecosys_core/readi.f:38` |
| 7 | topography file `DATA(2)` | `f77src/ecosys_core/readi.f:39` |
| 9 | soil file `DATA(7)`, one per topography block | `f77src/ecosys_core/readi.f:164` |
| 3 | weather file `DATAC(3)` | `f77src/ecosys_core/reads.f:40` |
| 4 | options file `DATAC(4)` | `f77src/ecosys_core/reads.f:41` |
| 13 | soil management file `DATAC(9)` | `f77src/ecosys_core/reads.f:43` |
| 10 | tillage file `DATA(8)` | `f77src/ecosys_core/reads.f:789` |
| 8 | fertilizer file `DATA(5)` | `f77src/ecosys_core/reads.f:792` |
| 2 | irrigation file `DATA(6)` | `f77src/ecosys_core/reads.f:795` |
| 14 | plant management file `DATAC(10)` | `f77src/ecosys_core/routq.f:57` |
| 11 | plant-type file `DATAP(NZ,NY,NX)` | `f77src/ecosys_core/readq.f:45` |
| 12 | planting file `DATAM(NZ,NY,NX)` | `f77src/ecosys_core/readq.f:48` |
| 15 | output-control files `DATAC(21..30)` | `f77src/ecosys_core/fouts.f:38` |
| 18, 19, 20 | log files `logfile1`, `logfile2`, `logfile3` (written) | `f77src/ecosys_core/readi.f:35-37` |

## Names the run creates from the site file name

Checkpoint files are named from the first two characters of the site file name plus a 4-digit year: `W` and `N` files for soil water and nutrients (`f77src/ecosys_core/reads.f:164-168`) and `P`, `C`, `M`, `R`, `Q` files for plants (`f77src/ecosys_core/routq.f:40-50`). The year is the run start year from the options file when resuming (`DATA(20)='YES'`) and the scene start year otherwise (`f77src/ecosys_core/reads.f:159-163`, `f77src/ecosys_core/routq.f:35-39`). The sample run's leftovers `Wst1800`, `Nst1800`, `Pst1800`, `Cst1800`, `Mst1800`, `Rst1800` and `Qst1800` (untracked files in `examples/sample_run/`) follow this rule for site file `st022852` and year 1800. Two decks whose site file names share their first two characters will overwrite each other's checkpoint files if run in the same directory, so each A2MC case needs its own working directory.

## When each reader runs, and what that means for edits

| Reader | Condition | Effect of editing its input |
|---|---|---|
| `READI` (site, topography, soil) | first scene only, `IGO.EQ.0` (`f77src/ecosys_driver/soil.f:21-25`); `IGO` is incremented after each scene (`f77src/ecosys_driver/main.f:107`) | initial condition only |
| `READS` (options, weather, soil management) | every scene (`f77src/ecosys_driver/soil.f:27-28`) | each scene reads its own named files |
| `ROUTQ`, `READQ` (plant management, plant-type, planting) | every scene (`f77src/ecosys_driver/soil.f:53-60`) | plant parameters are reloaded at every scene boundary |
| `STARTS` | when `DATA(20)='YES'` on the first scene, or when the day counter `IDAYR` set by `READS` differs from the last simulated day `IOLD` (`f77src/ecosys_driver/soil.f:34`) | soil state is rebuilt from the inputs |
| `STARTQ` | same condition (`f77src/ecosys_driver/soil.f:66-68`), plus per plant on its planting day (`f77src/ecosys_core/hfunc.f:81-84`, `f77src/ecosys_core/hfunc.f:100-103`) | plant state is rebuilt for plants not yet active |

`IOLD` is set to 0 by `READI` (`f77src/ecosys_core/readi.f:613`) and to the current day at the end of every simulated day (`f77src/ecosys_core/exec.f:88`). `READS` sets `IDAYR` to the day before the scene start, or to the length of the previous year when the scene starts on day 1 (`f77src/ecosys_core/reads.f:722-729`). On the first scene `IOLD=0` differs from `IDAYR`, so both initializers run; on a later scene that begins on 1 January right after a scene that ended on 31 December, `IDAYR` equals the previous year's last day, which is the `IOLD` left by the previous scene, so neither initializer runs and the state carries over. Arithmetic check on `runscript_test`: 211 scenes of 15 runscript lines each (one `NAY NDY` line plus 14 names), plus the 3 header lines, the `211 1` block header and the closing `0 0`, gives 3170 lines, which matches `wc -l runscript_test`.
