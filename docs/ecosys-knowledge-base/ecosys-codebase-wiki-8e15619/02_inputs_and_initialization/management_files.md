**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Soil (land) management file and its tillage, fertilizer and irrigation files (`reads.f`); plant management file (`routq.f`); planting and harvest file (`readq.f`)
**Last verified:** 2026-11-27

# Management files

Two management files are named per scene in the runscript: the land (soil) management file `DATAC(9)` and the plant management file `DATAC(10)` (`f77src/ecosys_driver/main.f:84-90`). Each assigns further files to rectangles of cells with the same corner convention as the topography file: `NH1 NV1` is the north-west corner column and row, `NH2 NV2` the south-east corner (`f77src/ecosys_core/reads.f:782`). Both are re-read every scene (`f77src/ecosys_driver/soil.f:27`, `f77src/ecosys_driver/soil.f:53-60`).

## Dates in management files

Every management date is written `DDMMYYYY` and read as a real number (`DY` begins with `D`, so it is real under implicit typing). The reader splits it with `INT(DY/1E6)`, `INT(DY/1E4-day*100)` and the remainder (`f77src/ecosys_core/reads.f:810-812`, `f77src/ecosys_core/readq.f:659-661`) and converts day and month to a day of the year with the `ICOR` table (`f77src/ecosys_driver/main.f:20`). The leap-day correction uses the year written in the date, by `MOD(year,4)` (`f77src/ecosys_core/reads.f:813-814`). Events are stored in arrays indexed by day of the year only, for example `ITILL(IDY,NY,NX)` (`f77src/ecosys_core/reads.f:824`), so outside the plant planting and termination years described below the year part of a date does not select a year: the event happens on that day of every scene that uses the file.

## Soil (land) management file (unit 13)

Read only if the runscript entry is not `NO` (`f77src/ecosys_core/reads.f:780`). It is a sequence of two-record blocks, read until end of file (`END=200`, `reads.f:786`):

| Rec | Pos | Variable | Type | Meaning | Read at |
|---|---|---|---|---|---|
| 1 | 1-4 | `NH1 NV1 NH2 NV2` | integer | rectangle of cells | `reads.f:786` |
| 2 | 1 | `DATA(8)` | character*16 | tillage (disturbance) file, or `NO` | `reads.f:787` |
| 2 | 2 | `DATA(5)` | character*16 | fertilizer file, or `NO` | `reads.f:787` |
| 2 | 3 | `DATA(6)` | character*16 | irrigation file, or `NO`; a name beginning `auto` selects automatic irrigation | `reads.f:787`, `reads.f:922` |

Sample `sm`: `1 1 1 1` then `NO NO NO` (no management). Each named file is opened and read to its end for that block's cells (`reads.f:788-796`), then the next block is read (`reads.f:1047`). Before any block, every cell's management arrays are cleared for days 1 to 366: no tillage, no fertilizer, no irrigation, irrigation water at pH 7 with zero solutes (`f77src/ecosys_core/reads.f:736-774`).

### Tillage file (unit 10)

One record per event, list-directed, until end of file (`f77src/ecosys_core/reads.f:807-829`):

| Pos | Variable | Type | Meaning |
|---|---|---|---|
| 1 | `DY` | real | date `DDMMYYYY` |
| 2 | `IPLOW` | integer | disturbance type stored as `ITILL`: 1-20 tillage, 21 litter removal, 22 fire, 23-24 drainage (`reads.f:804`) |
| 3 | `DPLOW` | real | intensity (fire) or depth (tillage, drainage) of the disturbance, stored as `DCORP` (`reads.f:805`) |

For tillage, `DAY` derives the soil mixing fraction as `ITILL/10` for types up to 10 and `(ITILL-10)/10` for types 11 to 20 (`f77src/ecosys_core/day.f:295-300`).

### Fertilizer file (unit 8)

One record of 25 values per event (`f77src/ecosys_core/reads.f:849-851`). The comment at `reads.f:837-846` names them; it gives no units.

| Pos | Variable | Meaning | Stored as |
|---|---|---|---|
| 1 | `DY` | date `DDMMYYYY` | day index |
| 2-5 | `Z4A Z3A ZUA ZOA` | broadcast NH4, NH3, urea, NO3 | `FERT(1..4)` |
| 6-9 | `Z4B Z3B ZUB ZOB` | banded NH4, NH3, urea, NO3 | `FERT(5..8)` |
| 10 | `PMA` | broadcast monocalcium phosphate | `FERT(9)` |
| 11 | `PMB` | banded monocalcium phosphate | `FERT(10)` |
| 12 | `PHA` | broadcast hydroxyapatite | `FERT(11)` |
| 13 | `CAC` | lime (CaCO3) | `FERT(12)` |
| 14 | `CAS` | gypsum (CaSO4) | `FERT(13)` |
| 15-17 | `RSC1 RSN1 RSP1` | plant residue amendment C, N, P | `FERT(14..16)` |
| 18-20 | `RSC2 RSN2 RSP2` | animal manure amendment C, N, P | `FERT(17..19)` |
| 21 | `FDPTHI` | application depth | `FDPTH` |
| 22 | `ROWX` | band row width | `ROWI` |
| 23 | `IR0` | fertilizer type (integer) | `IYTYP(0)` |
| 24 | `IR1` | plant residue type (integer) | `IYTYP(1)` |
| 25 | `IR2` | manure type (integer) | `IYTYP(2)` |

The assignments are at `f77src/ecosys_core/reads.f:872-911`.

### Irrigation file (unit 2), scheduled

When the name does not begin `auto`, each record is one irrigation event of 17 values (`f77src/ecosys_core/reads.f:1000-1006`):

| Pos | Variable | Meaning |
|---|---|---|
| 1 | `DY` | date `DDMMYYYY` |
| 2 | `RR` | amount (mm) |
| 3 | `JST` | start hour (integer) |
| 4 | `JEN` | end hour (integer) |
| 5 | `WDPTHI` | depth at which irrigation is applied |
| 6-17 | `PHQX CN4QX CNOQX CPOQX CALQX CFEQX CCAQX CMGQX CNAQX CKAQX CSOQX CCLQX` | pH and NH4, NO3, H2PO4, Al, Fe, Ca, Mg, Na, K, SO4, Cl in irrigation water |

The amount is spread evenly over hours `JST` to `JEN` as `RR/(JEN-JST+1)/1000` per hour (`f77src/ecosys_core/reads.f:1018-1023`); the solute concentrations are divided by their atomic masses (`reads.f:1027-1038`).

### Irrigation file (unit 2), automatic

When the name begins `auto`, the file holds one record of 19 values, read once per block (`f77src/ecosys_core/reads.f:922-939`):

| Pos | Variable | Meaning |
|---|---|---|
| 1 | `DST` | start `DDMMHHHH` (day, month, hour times 100) |
| 2 | `DEN` | end `DDMMHHHH` |
| 3 | `IFLGVX` | criterion: 0 soil water content, 1 canopy water potential |
| 4 | `FIRRX` | trigger: depletion of soil water from `CIRRX` toward wilting point (criterion 0), or minimum canopy water potential (criterion 1) |
| 5 | `CIRRX` | fraction of field capacity to which irrigation raises soil water |
| 6 | `DIRRX` | depth over which depletion and rewatering are calculated |
| 7 | `WDPTHI` | depth at which irrigation is applied |
| 8-19 | `PHQX ... CCLQX` | pH and the 11 solute concentrations, as above |

The hour fields are stored as `INT(HHHH/100)` (`reads.f:972-973`). Two details are as written: the leap-day test for the start and end dates is applied to the `HHHH` part, because the code reuses the year slot for the hour (`reads.f:943-945`, `reads.f:955-957`); and the solute loop `DO 220 I=1,366` assigns to day `IDY` (a value left over from an earlier date in this routine) instead of day `I`, so the irrigation water chemistry is set on one day only (`reads.f:978-991`).

## Plant management file (unit 14)

`ROUTQ` reads it if the runscript entry is not `NO` (`f77src/ecosys_core/routq.f:55-57`); if it is `NO`, every cell gets zero plant types (`routq.f:213-220`). The file is a sequence of blocks, read until end of file (`END=1000`, `routq.f:58`):

| Rec | Content | Read at |
|---|---|---|
| 1 | `NH1 NV1 NH2 NV2 NS`, integers: rectangle of cells and the number of plant types `NS` in it | `routq.f:58` |
| 2 (only if `NS>0`) | `NS` pairs `PFTFILE_1 PLANTFILE_1 ... PFTFILE_NS PLANTFILE_NS`, list-directed character*16 | `routq.f:69-70` |

Each pair is one plant slot: the plant-type file (stored as `DATAX(NZ)`, then `DATAP(NZ,NY,NX)`) and the planting file (`DATAY(NZ)`, then `DATAM(NZ,NY,NX)`), where `NZ` is the pair's position, 1 to `NS` (`routq.f:85-90`). Slots `NS+1` to 5 are set to `NO` (`routq.f:91-94`). `NS` may not exceed `JP=5` (`f77src/ecosys_core/parameters.h:2`, the loop bound 5 at `routq.f:91`). Because the plant state is indexed by slot, the order of the pairs must stay the same in every scene's plant management file. A planting file name of `NO` means the slot keeps its existing planting date and gets a seeding depth of 1.0E-06 m (`f77src/ecosys_core/readq.f:616`, `f77src/ecosys_core/readq.f:742-744`).

**Samples.**

```
pft_arctic_p (first scene)          pft_arctic_g (later scenes)
1  1  1  1  2                       1  1  1  1  2
ndlf62  shrubp gr3s62 grassp        ndlf62  NO gr3s62 NO
```

Both put two plant types in cell (1,1): slot 1 `ndlf62` and slot 2 `gr3s62`. The first scene plants them from `shrubp` and `grassp`; later scenes name no planting file, so the plants simply continue.

### The climate-zone rename of plant-type file names

When the site's climate zone `IETYP` is greater than 0, `ROUTQ` rewrites each plant-type file name as its first four characters followed by the zone written with format `I2` (`f77src/ecosys_core/routq.f:74-77`). The zone comes from site record 3 (`f77src/ecosys_core/readi.f:77`, `f77src/ecosys_core/readi.f:97`). With the sample zone 62:

| Name in the plant management file | File actually opened |
|---|---|
| `ndlf62` | `ndlf62` |
| `gr3s62` | `gr3s62` |
| `bspruce2` | `bspr62` |
| `myvariant_017` | `myva62` |

The rename is invisible when the name already has the form `<4 characters><zone>`, which is why the shipped names end in `62`. A zone below 10 is written with a leading blank (`I2` of 5 is ` 5`), producing a name with an embedded space. For calibration, every perturbed copy of a plant-type file must be named `<4 characters><zone>`, and the 4 characters must differ between variants that share a directory; this leaves only the first four characters free to encode a variant. The planting file name (`DATAY`) is not rewritten. The first four characters are also read as meaning in one place: `soyb` selects a different grain-loss temperature threshold (`f77src/ecosys_core/startq.f:287-293`).

When resuming from checkpoints (`DATA(20)='YES'`), `ROUTQ` instead reads the plant names saved in the checkpoint and matches them by name to the current file's names, adding new ones in free slots (`f77src/ecosys_core/routq.f:97-194`).

## Planting file (unit 12)

`READQ` opens it per plant slot and cell when the slot's planting file is not `NO` (`f77src/ecosys_core/readq.f:47-48`, `f77src/ecosys_core/readq.f:616`). The first record is the planting; every following record is a harvest or disturbance event; the file is read until end of file (`END=540`, `readq.f:631`, `readq.f:651`).

### Planting record (record 1)

| Pos | Variable | Type | Units | Meaning | Read at |
|---|---|---|---|---|---|
| 1 | `DY` | real | `DDMMYYYY` | planting date | `readq.f:631` |
| 2 | `PPI` | real | plants m-2 | initial planting density | `readq.f:628`, `readq.f:631` |
| 3 | `SDPTHI` | real | m | seeding depth; floored at 1.0E-06 | `readq.f:629`, `readq.f:631-632` |

The planting day `IDAY0` and year `IYR0` are kept only if both the day and year parsed from `DY` are positive (`readq.f:670`). The year is shifted by the scenario offsets and then capped at the scene year: `IYR0=min(IYR+(NT-1)*NF+(NTX-1)*NFX-NTZX, IYRC)` (`f77src/ecosys_core/readq.f:674-676`). A year of 9999, as in all three sample planting files, therefore means "the first year of the scene that reads this file". The day, year and density are also saved in `IDAYX`, `IYRX` and `PPZ` (`readq.f:677-679`), which `STARTQ` copies back when it initializes a plant (`f77src/ecosys_core/startq.f:55-60`). `HFUNC` calls `STARTQ` for the slot at hour 1 of the day `I=IDAY0` in scene year `IYR0` (`f77src/ecosys_core/hfunc.f:73-86`). The leap-day correction of the planting day uses the written year (9999 is not a leap year).

**Samples:** `shrubp` is `15039999 1 0.001` (plant on 15 March, 1 plant m-2, 1 mm deep); `grassp` is `15039999 100 0.001` (100 plants m-2); `bsprucep` is `15059999 0.25 0.011` (15 May, 0.25 plants m-2, 11 mm). With the `ICOR` table, 15 March is day `30*2-1+15=74`.

### Harvest and disturbance records (records 2 and later)

Each has 13 values (`f77src/ecosys_core/readq.f:651-652`); the meanings are from the comment at `readq.f:637-649` and the stored-array comment at `readq.f:691-701`:

| Pos | Variable | Type | Meaning |
|---|---|---|---|
| 1 | `DY` | real | harvest date `DDMMYYYY`; for grazing, the first date, with the last date on the next record |
| 2 | `ICUT` | integer | type: 0 none, 1 grain, 2 all above ground, 3 pruning, 4 grazing, 5 fire, 6 insect herbivory |
| 3 | `JCUT` | integer | terminate the plant: 0 no, 1 yes, 2 yes and reseed |
| 4 | `HCUT` | real | harvest: cutting height if above 0, fraction of leaf area removed if below 0; grazing: grazer biomass (g FW m-2); for `ICUT=3`, reduction of the clumping factor |
| 5 | `PCUT` | real | harvest: fraction of the population removed (thinning); grazing: grazer consumption rate (g DW per g FW per day) |
| 6-9 | `ECUT11 ECUT12 ECUT13 ECUT14` | real | fractions of leaf, non-foliar, woody and standing dead biomass removed from the plant |
| 10-13 | `ECUT21 ECUT22 ECUT23 ECUT24` | real | fractions of leaf, non-foliar, woody and standing dead biomass removed from the ecosystem |

The values are stored by day of the year in `IHVST`, `JHVST`, `HVST`, `THIN` and `EHVST` (`readq.f:703-714`). For grazing types 4 and 6, the records come in pairs and every day between the first and the last date gets the same event (`readq.f:718-737`). The termination day `IDAYH` and year `IYRH` are set only for `JCUT=1`, with the same year shift and cap as the planting year (`readq.f:682-687`). Every scene resets the event arrays for all 366 days to "no event" (`IHVST=-1`, `JHVST=0`, `HVST=1.0E+06`, `THIN=-1`, all removal fractions 1) before reading (`readq.f:602-615`), and, when a planting file is present, resets the planting and termination dates to far past and far future before reading it (`readq.f:619-622`).
