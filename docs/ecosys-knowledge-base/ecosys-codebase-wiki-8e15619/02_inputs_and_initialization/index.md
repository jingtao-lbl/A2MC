**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Inputs and initialization: topic map (runscript, site, topography, soil, weather, options, soil management, plant management, planting and plant-type files; soil and plant initialization)
**Last verified:** 2026-11-27

# 02 Inputs and initialization

This section documents every input file that the ecosys driver reads before and during a run, in the order the source reads them, and what the two initialization routines (`STARTS` for soil, `STARTQ` for plants) derive from those inputs. All paths are relative to the ecosys source root, and every line number refers to commit `8e15619314a09668ccac0b515783b023cdb6dab6`. The machine-readable field map built from these pages is `../../ecosys_input_fields_8e15619.yaml` (one directory above this wiki), and it is the file the A2MC parsers are generated from.

## Pages in this section

| Page | What it covers |
|---|---|
| [runscript_and_file_roles.md](runscript_and_file_roles.md) | The runscript read from standard input by `main.f`, the scenario and scene loops, the 16-character file-name limit, which reader opens which file on which Fortran unit, and when each reader runs |
| [site_and_topography_files.md](site_and_topography_files.md) | The site file (latitude, gases, climate zone, boundary conditions, water table, grid cell widths) and the topography file (per-cell aspect, slope, snow depth and soil file name); how a multi-cell grid and a hillslope transect are described |
| [soil_file.md](soil_file.md) | The soil file row by row: the 20-value header record and the 53 per-layer rows, units, the negative "unknown" sentinels and how each is filled, and the layer-count rules |
| [weather_and_options_files.md](weather_and_options_files.md) | The weather file header codes (for example `3J0305XDHTHWPR` and `KRSMW`), time-step and calendar codes, unit codes, the 3-hourly infill, the leap-year fill; the 11-record options file |
| [management_files.md](management_files.md) | The soil management file and its tillage, fertilizer and irrigation files; the plant management file (pairs of plant-type file and planting file per cell) and the Koppen-code rename of plant-type file names; the planting file grammar `DDMMYYYY density depth` and harvest records |
| [plant_type_file.md](plant_type_file.md) | Every field of the plant-type file in reading order (16 records, 101 values), with meaning, units, source-enforced ranges and categorical codes, and the field-count check against the shipped samples |
| [initialization.md](initialization.md) | What `starts.f` and `startq.f` (and the first hour of `hour1.f`) derive from the inputs: layer geometry, elevation, water table, soil organic matter pools, initial water and ice, initial plant population, seed carbon, root placement, thermal adaptation; what a parameter perturbation must respect |

## Call sequence that consumes the inputs

`PROGRAM main` (`f77src/ecosys_driver/main.f:1`) reads the runscript from standard input (unit 5) and stores file names; it then calls `SOIL` once per scene (`f77src/ecosys_driver/main.f:102-108`). `SOIL` (`f77src/ecosys_driver/soil.f:1`) calls the readers and initializers in this order:

| Order | Routine | Reads | Runs | Citation |
|---|---|---|---|---|
| 1 | `READI` | site file (unit 1), topography file (unit 7), one soil file per topography block (unit 9) | only on the first scene of the run (`IGO.EQ.0`) | `f77src/ecosys_driver/soil.f:21-25` |
| 2 | `READS` | options file (unit 4), weather file (unit 3), soil management file (unit 13) and the tillage (unit 10), fertilizer (unit 8) and irrigation (unit 2) files it names | every scene | `f77src/ecosys_driver/soil.f:27-28`, `f77src/ecosys_core/reads.f:40-44` |
| 3 | `FOUTS` | the soil output-control files named in runscript entries 21 to 30 | every scene | `f77src/ecosys_driver/soil.f:30`, `f77src/ecosys_core/fouts.f:36-38` |
| 4 | `STARTS` | none (derives soil state) | first scene, or when the scene does not continue the previous day | `f77src/ecosys_driver/soil.f:34-36` |
| 5 | `ROUTQ` | the plant management file (unit 14) | every scene | `f77src/ecosys_driver/soil.f:53`, `f77src/ecosys_core/routq.f:55-58` |
| 6 | `READQ` | one plant-type file (unit 11) and one planting file (unit 12) per plant slot per cell | every scene | `f77src/ecosys_driver/soil.f:59-60`, `f77src/ecosys_core/readq.f:42-49` |
| 7 | `FOUTP` | plant output-control names | every scene | `f77src/ecosys_driver/soil.f:62` |
| 8 | `STARTQ` | none (derives plant state) | same condition as `STARTS`; also called by `HFUNC` on a planting day | `f77src/ecosys_driver/soil.f:66-68`, `f77src/ecosys_core/hfunc.f:81-84` |
| 9 | `STARTE` | none (soil chemistry) | every scene | `f77src/ecosys_driver/soil.f:85` |

Two consequences matter for calibration. First, the site, topography and soil files are read once per run, so a change to them takes effect only as an initial condition (`f77src/ecosys_driver/soil.f:21-25`). Second, the plant-type file is re-read at the start of every scene (`f77src/ecosys_core/readq.f:32-75`), so a perturbed plant-type file must be present under the same name for every scene that names it, and an edit between scenes takes effect from the next scene.

## Grid-wide versus per-cell inputs

A deck can hold one cell or a rectangle of cells, columns `NHW..NHE` (west to east) and rows `NVN..NVS` (north to south), with at most `JX=10` columns and `JY=10` rows (`f77src/ecosys_core/parameters.h:1-2`).

| Input | Scope | How the cell assignment is written | Citation |
|---|---|---|---|
| Site file | grid-wide: every value is copied to every cell, except the per-column widths `DHI` and per-row widths `DVI` | none | `f77src/ecosys_core/readi.f:85-122` |
| Topography file | per rectangle of cells: a block `NH1 NV1 NH2 NV2 ASPX SL0 SLX DPTHSX` plus a soil file name, repeated until end of file | NW corner column and row, SE corner column and row | `f77src/ecosys_core/readi.f:158-166` |
| Soil file | per rectangle (named by the topography block) | inherited from the topography block | `f77src/ecosys_core/readi.f:164-166` |
| Weather file | grid-wide, one file per scene | none | `f77src/ecosys_core/reads.f:40`, `f77src/ecosys_core/reads.f:695-714` |
| Options file | grid-wide, one file per scene | none | `f77src/ecosys_core/reads.f:41` |
| Soil management file | per rectangle: block `NH1 NV1 NH2 NV2` plus three file names | NW and SE corners | `f77src/ecosys_core/reads.f:786-787` |
| Plant management file | per rectangle: block `NH1 NV1 NH2 NV2 NS` plus `NS` pairs of plant-type and planting file names | NW and SE corners | `f77src/ecosys_core/routq.f:58-70` |

## Hazards a parser or perturbation tool must know

These are behaviors read directly in the source that are easy to get wrong. Each is documented in detail on the page named.

1. **Every file name is truncated to 16 characters** and opened relative to the working directory (`./` prefix on Unix): runscript names are read with format `A16` (`f77src/ecosys_driver/main.f:43`, `f77src/ecosys_driver/main.f:52-95`) and stored in `CHARACTER*16` arrays (`f77src/ecosys_driver/main.f:13-15`). See [runscript_and_file_roles.md](runscript_and_file_roles.md).
2. **Plant-type file names are rewritten**: when the site climate zone `IETYP` is greater than zero, the name given in the plant management file is cut to its first 4 characters and the 2-digit zone is appended (`f77src/ecosys_core/routq.f:74-77`). With the sample zone 62, a file named `bspruce2` would be opened as `bspr62`. A perturbed plant-type file must therefore be named `<4 chars><zone>`. See [management_files.md](management_files.md).
3. **The first four characters of a plant-type file name also carry meaning**: a name starting `soyb` changes the high-temperature threshold for grain loss (`f77src/ecosys_core/startq.f:287-293`). See [initialization.md](initialization.md).
4. **List-directed reads skip extra values and continue onto the next line when values are short.** Every sample plant-type file carries 9 values on record 9 but the READ consumes 8 (`f77src/ecosys_core/readq.f:144-146`); the sample weather file carries 13 values on its precipitation-chemistry record but 12 are read (`f77src/ecosys_core/reads.f:230-232`). A parser must locate fields by READ statement, not by counting tokens on a line. See [plant_type_file.md](plant_type_file.md).
5. **Integer slots must be written as integers.** The source uses implicit typing (names beginning `I` to `N` are integer) and no header declares types (checked: no `INTEGER` or `REAL` statement in `blkc.h`, `blk2a.h` to `blk2c.h`, `blk8a.h`, `blk8b.h`, `blk9a.h` to `blk9c.h`, `blk11a.h`). The plant-type record 1 flags (`f77src/ecosys_core/readq.f:72-75`) and the site record 3 options (`f77src/ecosys_core/readi.f:77`) are read straight into integers, so `3.0` in such a slot is a read error; a few integer fields are instead read as reals and converted with `int()` (`f77src/ecosys_core/readi.f:70-74`, `f77src/ecosys_core/readi.f:196-216`).
6. **Negative values are sentinels for "unknown" in the soil file** and are filled by estimation, at different times by different routines: field capacity, wilting point, saturated conductivity (`f77src/ecosys_core/readi.f:357-380`, `f77src/ecosys_core/hour1.f:758-891`), organic N and P and CEC (`f77src/ecosys_core/readi.f:579-593`), soluble Al and Fe (`f77src/ecosys_core/solute.f:2674-2683`). Supplying field capacity while leaving wilting point unknown discards the supplied field capacity (`f77src/ecosys_core/hour1.f:758-803`). See [soil_file.md](soil_file.md).
7. **Initial water and ice are codes, not only values**: `>1` saturated, `1` field capacity, `0` wilting point, `<0` zero, otherwise a volumetric fraction (`f77src/ecosys_core/readi.f:331`). An ice code of `0` means ice at wilting point bounded by porosity minus the water code, not zero ice (`f77src/ecosys_core/starts.f:1111-1113`). See [initialization.md](initialization.md).
8. **Weather time code `Y` (year) breaks hourly files**: in the hourly branch the year flag is set but the stored year is never updated, so every record is skipped when the flag is on (`f77src/ecosys_core/reads.f:429-433`). The sample uses `X`, a code the reader ignores. See [weather_and_options_files.md](weather_and_options_files.md).
9. **Boundary conditions in the site file act only at the grid edges**: east values at column `NHE`, west at `NHW`, south at `NVS`, north at `NVN` (`f77src/ecosys_core/watsub.f:3898-3970`). Surface runoff across an edge also requires the aspect-derived flag `IRCHG` (`f77src/ecosys_core/starts.f:247-275`, `f77src/ecosys_core/watsub.f:4009`). See [site_and_topography_files.md](site_and_topography_files.md).

## Format evidence used

The sample deck `examples/sample_run/` is the format evidence for every page. Its runscript `runscript_test` drives a single cell (`1 1 1 1 1`) through 211 one-year scenes from 1800 to 2010, using the site file `st022852`, topography `tp022852`, soil `s022852`, weather `w1979022852` to `w2010022852` (the 1980s files recycled for the spin-up years), options `opt1800` to `opt2010`, soil management `sm`, plant management `pft_arctic_p` for the first scene and `pft_arctic_g` thereafter, and plant-type files `ndlf62` and `gr3s62` with planting files `shrubp` and `grassp`. The plant-type file `bspruce2` and planting file `bsprucep` ship in the same folder but are not named by `runscript_test` (checked by listing the names the runscript uses). Several sample files use Windows (CRLF) line endings (`ndlf62`, `bspruce2`, `pft_arctic_p`, `pft_arctic_g`, `w1980022852`, by `file`), and the shipped run's trait echo `plant_trait.1800.desc` shows the CRLF file `ndlf62` was parsed into the expected values, so the built binary tolerates CRLF.
