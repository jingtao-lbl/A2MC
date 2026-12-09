**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Checkpoint writes (WOUTS, WOUTP, WOUTQ), checkpoint reads (ROUTS, ROUTP, ROUTQ), resuming a run, and chaining scenes and years
**Last verified:** 2026-11-27

# Checkpoints and restart

ecosys has two ways to carry the model state forward: inside one run, from scene to scene, in memory; and across runs, through checkpoint files that one run writes and a later run reads. The sample run uses only the first.

## Chaining scenes and years inside one run

`main.f` calls `SOIL` once per scene, looping over the repeats `NDX` of the whole set, the scenarios `NEX`, the repeats `ND(NEX)` of each scenario and its scenes `NE` (f77src/ecosys_driver/main.f:102-108). `SOIL` re-initializes the soil (`STARTS`) and the plants (`STARTQ`) only when `(DATA(20).EQ.'YES'.AND.IGO.EQ.0).OR.IDAYR.NE.IOLD` (f77src/ecosys_driver/soil.f:34, f77src/ecosys_driver/soil.f:66). `IGO` counts scenes already run (f77src/ecosys_driver/main.f:44, f77src/ecosys_driver/main.f:107) and `EXEC` sets `IDAYR=I` and `IOLD=I` at the end of every day (f77src/ecosys_core/exec.f:83-88), so from the second scene on neither condition holds and the state simply continues. This is how the sample runscript runs 1800, 1801 and 1802 as three scenes with three option files.

When a scenario is repeated, `READS` advances the scene's years: `IDATA(3)=IDATA(3)+(NT-1)*NF+(NTX-1)*NFX-NTZX`, where `NF` is the number of years in the scenario and `NFX` in the whole script (f77src/ecosys_core/reads.f:111-115, f77src/ecosys_core/reads.f:130, f77src/ecosys_core/reads.f:140). This is the mechanism for cycling a block of weather years during spin-up. The output files of each scene are named with that scene's (advanced) start year (f77src/ecosys_core/fouts.f:39).

## Checkpoint switches in the option file

The option file named in each scene (runscript scene line 2) carries the switches (f77src/ecosys_core/reads.f:82-104):

| option-file line | variable | meaning |
|---|---|---|
| 1 | `IDATA(1..3)` (`DDMMYYYY`) | start date of the scene |
| 2 | `IDATA(4..6)` | end date of the scene |
| 3 | `IDATA(7..9)` | start date of the run, used when resuming (f77src/ecosys_core/reads.f:71) |
| 4 | `DATA(18)` | `YES` = write visualization output |
| 5 | `DATA(19)` | `YES` = write checkpoint files |
| 6 | `DATA(20)` | `YES` = resume from earlier checkpoint files (f77src/ecosys_core/reads.f:72-73) |
| 11 (last) | `NPX,NPY,JOUT,IOUT,KOUT,ICLM` | `KOUT` = checkpoint interval in days (f77src/ecosys_core/reads.f:79) |

The sample `opt1800` has `NO`, `NO`, `NO` on lines 4 to 6 and `KOUT=-1`.

## Checkpoint files

The files are opened once, when the first scene starts (`IGO.EQ.0`), and never closed or renamed; every later scene writes into the same files (f77src/ecosys_core/reads.f:158-168, f77src/ecosys_core/routq.f:26-51). Their name is a letter, the first two characters of the site file name `DATA(1)`, and a year: `IDATA(9)` (the run start year) when resuming, otherwise `IDATA(3)` (the first scene's start year) (f77src/ecosys_core/reads.f:159-166, f77src/ecosys_core/routq.f:35-45). The sample site file is `st022852`, hence `Wst1800` and so on. They are written in the run directory, not in `outputs/`, and are created empty even when checkpoints are off, because the `OPEN` statements run unconditionally (the seven zero-byte files of the sample run).

| file | unit | written by | content |
|---|---|---|---|
| `W<xx><year>` | 21 | `WOUTS` (f77src/ecosys_core/wouts.f:35-338) | landscape balance totals (f77src/ecosys_core/wouts.f:35-37); per cell: climate-change factors (f77src/ecosys_core/wouts.f:40-45), flags and the annual accumulators `URAIN`, `UCO2G`, ..., `TNBP`, `TGPP`, `TRAU`, `TNPP`, `THRE` (f77src/ecosys_core/wouts.f:46-68), snowpack layers, soil physical state (layer depths `CDPTH`, bulk density, texture, water, ice, temperature, heat capacity), gases and solutes (f77src/ecosys_core/wouts.f:69-338) |
| `N<xx><year>` | 22 | `WOUTS` (f77src/ecosys_core/wouts.f:340-444) | microbial populations `OMC/OMN/OMP`, microbial residues, dissolved, sorbed and solid organic matter by complex, `ORGC`, fertilizer pools, NH4, NO3, PO4 in band and non-band, nitrification inhibitor state |
| `P<xx><year>` | 26 | `WOUTP` (f77src/ecosys_core/woutp.f:32-89) | per cell: number of plant types, living flags `IFLGC`, death flags; per living plant type: planting and harvest dates, branch and root-axis counts, the annual plant accumulators (`TCUPTK`, `CARBN`, `TCO2T`, `CTRAN`, `HVSTC`, ...), phenology stage variables per branch, the phenological dates `IDAY` |
| `C<xx><year>` | 27 | `WOUTP` (f77src/ecosys_core/woutp.f:90-155) | plant organ C, N, P masses, non-structural pools per branch, leaf and stalk area by canopy layer |
| `M<xx><year>` | 28 | `WOUTP` (f77src/ecosys_core/woutp.f:157-189) | per branch and node: C4/C3 pools, leaf, sheath and node masses, areas and heights, leaf surface areas by layer and inclination |
| `R<xx><year>` | 29 | `WOUTP` (f77src/ecosys_core/woutp.f:192-259) | per root population and layer: root water potentials, lengths, densities, volumes, masses of primary and secondary axes, root non-structural pools, nodules |
| `Q<xx><year>` | 30 | `WOUTQ` (f77src/ecosys_core/woutq.f:18-24) | per cell: day, year, number of plant types, and for each its plant file name and living flag (`FORMAT(2I4,1I3,5(A16,I4))`, f77src/ecosys_core/woutq.f:22) |

Every record starts with the day `I` and the scene start year `IDATA(3)` in `I4` fields (for example f77src/ecosys_core/wouts.f:35, f77src/ecosys_core/woutp.f:32); plant records add the plant index `NZ` (f77src/ecosys_core/woutp.f:42). Reals are `E17.8E3`, mostly 21 per line (`FORMAT(2I4,21E17.8E3)`, f77src/ecosys_core/wouts.f:449; plant formats f77src/ecosys_core/woutp.f:265-272). The files are therefore plain text, but positional: a record has meaning only by its place in the sequence, and the sequence depends on the number of layers `NLI` and plant structure (`NBR`, `NRT`, `MY`) of each cell at the time of writing (for example f77src/ecosys_core/woutp.f:40-46, f77src/ecosys_core/wouts.f:88).

## When checkpoints are written

After the 24 hours of a day, if `DATA(19)='YES'` and `KOUT>0`, `SOIL` calls `WOUTS`, `WOUTP` and `WOUTQ` when the day of year `I` is a multiple of `KOUT` or is the scene's last day `IFIN` (f77src/ecosys_driver/soil.f:188-200). This is before the day's `OUTSD`/`OUTPD` call (f77src/ecosys_driver/soil.f:204-208), and the record holds the state at the end of day `I`. Each write appends a full set of records for all cells.

## How a run resumes

Set `DATA(20)='YES'` (option line 6) and give on option line 3 the start date of the run that wrote the checkpoints, so that the same file names are opened (f77src/ecosys_core/reads.f:159-160, f77src/ecosys_core/routq.f:35-36). Then, in the first scene:

1. `READS` computes `IRUN`, the day of year of the run start date (f77src/ecosys_core/reads.f:191), and the restart day `IDAYR` from the scene's start date (f77src/ecosys_core/reads.f:722-728).
2. `SOIL` calls `STARTS`, then `ROUTS` if `(IDAYR.GE.IRUN.AND.IYRR.EQ.IDATA(9)).OR.IYRR.GT.IDATA(9)` (f77src/ecosys_driver/soil.f:34-47).
3. `ROUTS` rewinds units 21 to 25 (f77src/ecosys_core/routs.f:33-37) and reads complete record sets until one has day `>= IDAYR` and year `= IYRR`, the current year (f77src/ecosys_core/routs.f:61-479). It then sets `IDAYR` to that record's day and `ISTART=IDATE+1`, so the run restarts on the day after the checkpoint (f77src/ecosys_core/routs.f:475-478). If the file ends first, it re-initializes with `STARTS` and sets `DATA(20)='NO'`, i.e. the run starts fresh (f77src/ecosys_core/routs.f:480-486).
4. `ROUTQ` reads the Q file in the same way and matches the plant types recorded there (names and living flags) with the plant types of the new plant management file: a type still alive keeps its slot `NZ`, new types fill free slots, and the count `NP` is recomputed (f77src/ecosys_core/routq.f:102-191).
5. `SOIL` calls `STARTQ`, then `ROUTP` if `(IDAYR.GT.IRUN.AND.IYRR.EQ.IDATA(9)).OR.IYRR.GT.IDATA(9)` (f77src/ecosys_driver/soil.f:66-80). Note `GT` here where the soil test uses `GE`. `ROUTP` reads the P, C, M, R records the same way (f77src/ecosys_core/routp.f:37-275) and, for branches beyond the recorded branch count, resets their phenology and masses (f77src/ecosys_core/routp.f:286-330); it then calls `STARTQ` again (f77src/ecosys_core/routp.f:437, f77src/ecosys_core/routp.f:440). An end of file in `ROUTP` simply returns (f77src/ecosys_core/routp.f:40, f77src/ecosys_core/routp.f:451-452).

Because the annual accumulators are part of the checkpoint (f77src/ecosys_core/wouts.f:46-68, f77src/ecosys_core/woutp.f:47-60), the cumulative output columns of a resumed run continue from the checkpoint's values rather than from zero.

The record match in `ROUTS` and `ROUTP` uses `IF(IDATE.LT.IDAYR.OR.IYR.LT.IYRR) GO TO 8000` (f77src/ecosys_core/routs.f:473-474, f77src/ecosys_core/routp.f:273-274): a record from a later year with an earlier day of year is skipped as well, which is harmless only if checkpoints are read for the year they were written in.

If a resumed run also writes checkpoints (`DATA(19)='YES'`), it writes into the same files right after the last record it read. Under the Fortran rules for sequential files a record written becomes the last record of the file, so any checkpoints later than the restart point are lost.

## A dormant re-initialization hook

At the end of each day `SOIL` would call `ROUTS` and `ROUTP` again if `NYR.NE.1.AND.IDAYR.NE.IOLD` (f77src/ecosys_driver/soil.f:217-221). `EXEC` sets `IOLD=I` and `IDAYR=I` every day unless `IDAYR` is negative (f77src/ecosys_core/exec.f:83-88), and no statement at this commit sets `IDAYR` negative (the only assignments are f77src/ecosys_core/exec.f:84, f77src/ecosys_core/exec.f:86, f77src/ecosys_core/reads.f:722, f77src/ecosys_core/reads.f:726, f77src/ecosys_core/routs.f:476, f77src/ecosys_core/routs.f:481). The hook does not fire in normal runs.

## Use for A2MC

- A spin-up followed by a calibration period can be a single runscript: the in-memory chaining carries the full state between scenes, and output-control entries can be `NO` for the spin-up scenes and real names for the scored years. No checkpoint is needed.
- Checkpoints are useful to branch many calibration runs from one spun-up state. The checkpoint files hold no parameter values from the plant files, and `ROUTQ` matches plant types by file name (f77src/ecosys_core/routq.f:135), so a perturbed plant file must keep its file name for the restored plant state to be attached to it.
- Checkpoint files do not record the grid size; a resumed run must use the same `NHW..NHE`, `NVN..NVS` and the same soil layering, because the reads are positional (f77src/ecosys_core/routs.f:64-65).
