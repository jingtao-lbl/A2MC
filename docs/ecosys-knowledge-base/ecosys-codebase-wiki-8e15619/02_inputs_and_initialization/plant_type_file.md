**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The plant-type (plant functional type) file read by `readq.f`: every field in reading order with variable, meaning, units, source-enforced ranges and categorical codes, the transformations applied on read, and the field-count check against the shipped sample files
**Last verified:** 2026-11-27

# Plant-type file

One plant-type file describes one plant functional type. `READQ` opens it on unit 11 for every occupied plant slot `NZ` of every cell (`f77src/ecosys_core/readq.f:32-45`) at the start of every scene (`f77src/ecosys_driver/soil.f:59-60`), under the name produced by the plant management file and the climate-zone rename (see [management_files.md](management_files.md), `f77src/ecosys_core/routq.f:74-77`). The file is 16 list-directed READ statements (`f77src/ecosys_core/readq.f:72-185`).

## Rules a parser and a perturbation tool must follow

1. **Locate fields by READ statement, not by token position on a line.** Each READ starts a new line; a READ that finds fewer values than it needs continues onto the next line, and values left over on the last line it touched are discarded. The shipped files place exactly one READ per line, but record 9 of every shipped file carries 9 values where the READ consumes 8 (table below).
2. **Record 1 holds ten integers and one real.** Under implicit typing the ten flags (`ICTYP` to `MY`) are integers and `ZTYPI` is real; there is no type declaration overriding this (checked: no `INTEGER` or `REAL` statement in `blk9a.h`, `blk9b.h`, `blk9c.h`, and `readq.f` has `implicit none` only inside its two internal write helpers at `readq.f:759` and `readq.f:772`). An integer flag written as `3.0` is a read error. Every field in records 2 to 16 is real.
3. **Several values are transformed after reading**, so the file value is not the model value (section "Transformations applied on read").
4. **Separators** may be blanks or commas. The shipped files `ndlf62` and `bspruce2` use CRLF line endings; the run's trait echo shows they parse correctly (`examples/sample_run/plant_trait.1800.desc`, lines 18-119 for `ndlf62`).

## Field-by-field map

"Ex." is the value in the sample `ndlf62`. Meanings and units are from the comment block above each READ (`readq.f:57-185`); where that block gives no unit, a unit from the label of the trait-description writer, which prints each field when `idispq=1` (`readq.f:336-555`), is marked "(writer)".

### Record 1: functional type flags (`readq.f:72-75`, comments `readq.f:57-70`)

| Pos | Variable | Type | Ex. | Meaning and codes | Range enforced by use |
|---|---|---|---|---|---|
| 1 | `ICTYP` | int | 3 | photosynthesis: 3 C3, 4 C4 | categorical; `ICTYP.EQ.3` selects the C3 internal O2 and grain-loss threshold, anything else the C4 values (`f77src/ecosys_core/startq.f:76-80`, `startq.f:286-297`) |
| 2 | `IGTYP` | int | 2 | root profile: 0 shallow (bryophytes), 1 intermediate (herbs), 2 deep (trees) | indexes `RCCZ(0:3)`, `RCCY`, `RCCX`, `RCCQ`, `PSILY(0:3)` (`f77src/ecosys_core/grosub.f:612`, `grosub.f:2056-2058`), so 0 to 3; 0 also selects non-vascular litter chemistry (`startq.f:97`) |
| 3 | `ISTYP` | int | 1 | growth habit: 0 annual, 1 perennial | indexes `GVMX(0:1)`, `FXSH(0:1)`, `FXRT(0:1)`, `ATRPX(0:1)`, `FXFY(0:1)`, `FXFZ(0:1)` (`grosub.f:3992`, `grosub.f:4007`, `grosub.f:4018`, `grosub.f:4280`), so 0 or 1 |
| 4 | `IDTYP` | int | 1 | growth habit: 0 determinate, 1 indeterminate | tested as `.EQ.0` and `.NE.0` (`grosub.f:495`, `f77src/ecosys_core/hfunc.f:466`, `hfunc.f:502`) |
| 5 | `INTYP` | int | 0 | N2 fixation: 0 none; 1, 2, 3 rapid to slow root-nodule symbiosis (legumes); 4, 5, 6 rapid to slow canopy symbiosis (cyanobacteria) | gates root nodules for 1 to 3 (`grosub.f:6010`, `grosub.f:6230`) and canopy fixation for 4 and above (`grosub.f:4374`); indexes the rate array `FXRN(6)` (`grosub.f:4680`, `grosub.f:6539`), so 0 to 6; non-zero also selects legume litter chemistry (`startq.f:109`) |
| 6 | `IWTYP` | int | 1 | phenology trigger: 0 evergreen, 1 cold deciduous, 2 drought deciduous, 3 both | indexes `FVRN(0:5)` (`grosub.f:600`) and `FLG4Y(0:3)` (`grosub.f:3608`), so 0 to 3 |
| 7 | `IPTYP` | int | 2 | photoperiod: 0 day neutral, 1 short day, 2 long day | categorical (`hfunc.f:442-458`, `grosub.f:3971`) |
| 8 | `IBTYP` | int | 2 | biomass turnover; comment: herbs 0 or 1 rapid, 2 very slow (evergreen), 3 slow (semi-deciduous); trees 1 rapid (deciduous), 2 very slow (coniferous), 3 slow (semi-deciduous) (`readq.f:65-66`) | indexes `FXFB(0:3)`, `FXFR(0:3)`, `FRSV(0:3)` (`grosub.f:2312`, `grosub.f:4053`), so 0 to 3; non-zero divides `XRNI`, `XRLA`, `GROUPX`, `XTLI` by 25 (`readq.f:576-581`) |
| 9 | `IRTYP` | int | 0 | storage organ: 0 above ground, 1 below ground | tested `.EQ.0` (`grosub.f:3491`) |
| 10 | `MY` | int | 2 | mycorrhizae: 1 no, 2 yes | upper bound of the loop over root (1) and mycorrhizal (2) populations (`grosub.f:307`, `f77src/ecosys_core/extract.f:82`), so 1 or 2 |
| 11 | `ZTYPI` | real | 1.00 | thermal adaptation zone: 1 arctic and boreal, 2 cool temperate, 3 warm temperate, 4 subtropical, 5 tropical | used continuously (below); rounding happens only in the description writer |

**What decides "evergreen".** The `IWTYP` comment lists 0 as evergreen (`readq.f:63`), but the spring dehardening applied to evergreens is selected by `IWTYP.NE.0.AND.IBTYP.GE.2` (`f77src/ecosys_core/stomate.f:159-167`), and the litter chemistry treats `IBTYP` 1 and 3 as deciduous trees and every other woody value as coniferous (`startq.f:133-153`). The sample `ndlf62` is `IWTYP=1` (cold-triggered phenology) with `IBTYP=2` (very slow turnover), and `bspruce2` is `IWTYP=0`, `IBTYP=2`. A tool that labels a plant type evergreen or deciduous should read `IBTYP`, not `IWTYP`.

**`IBTYP` codes 4 and 5.** The description writer prints tree codes 4 "semi-deciduous" and 5 "semi-evergreen" and code 3 "broadleaf evergreen" (`readq.f:274-290`), which disagrees with the comment's code 3 "slow (semi-deciduous)" (`readq.f:66`). The arrays indexed by `IBTYP` are dimensioned `0:3` (`grosub.f:37-39`), so 4 and 5 index past them; at this commit only 0 to 3 are usable.

**`ZTYPI` is used two ways.** The writer rounds it with `INT(ZTYPI+0.5005)` to print a zone name (`readq.f:319-332`); this affects only the `plant_trait.<year>.desc` text. The simulation uses the unrounded value: it sets the Arrhenius shift `OFFST=2.667*(2.5-ZTYP)`, the leaf-out and leaf-off thresholds `TCZ=5.0-OFFST` and `TCX=min(15, 12-OFFST)`, and the grain-loss threshold `HTC=27+3*ZTYP` (`startq.f:280-297`); for evergreen-phenology perennials it stretches the per-branch leaf-out and leaf-off hour requirements by `144*ZTYPI` per branch (`readq.f:586-594`); and with transient climate change it drifts as `ZTYPI+0.30/2.667*DTA` (`f77src/ecosys_core/wthr.f:369`). A fractional zone such as 1.5 is therefore meaningful.

### Record 2: photosynthesis (`readq.f:88-91`, comments `readq.f:79-86`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1 | `VCMX` | 45.0 | umol C g-1 s-1 | specific rubisco carboxylase activity; multiplied by 2.5 on read (`readq.f:563`) |
| 2 | `VOMX` | 9.5 | umol O g-1 s-1 | specific rubisco oxygenase activity; times 2.5 (`readq.f:564`) |
| 3 | `VCMX4` | 0.0 | umol g-1 s-1 | specific PEP carboxylase activity; times 2.5 (`readq.f:565`) |
| 4 | `XKCO2` | 12.5 | uM | Km for `VCMX` |
| 5 | `XKO2` | 500.0 | uM | Km for `VOMX` |
| 6 | `XKCO24` | 0.0 | uM | Km for `VCMX4` |
| 7 | `RUBP` | 0.125 | fraction | fraction of leaf protein in rubisco |
| 8 | `PEPC` | 0.0 | fraction | fraction of leaf protein in PEP carboxylase |
| 9 | `ETMX` | 405.0 | umol e- g-1 s-1 | specific chlorophyll activity; times 2.5 (`readq.f:566`) |
| 10 | `CHL` | 0.025 | fraction | fraction of leaf protein in mesophyll chlorophyll (C3) or bundle-sheath chlorophyll (C4) |
| 11 | `CHL4` | 0.0 | fraction | fraction of leaf protein in mesophyll chlorophyll (C4) |
| 12 | `FCO2` | 0.70 | ratio | intercellular to atmospheric CO2 concentration ratio |

### Record 3: optics (`readq.f:97-98`, comment `readq.f:95`)

| Pos | Variable | Ex. | Meaning |
|---|---|---|---|
| 1 | `ALBR` | 0.150 | leaf shortwave albedo |
| 2 | `ALBP` | 0.075 | leaf PAR albedo |
| 3 | `TAUR` | 0.150 | leaf shortwave transmission |
| 4 | `TAUP` | 0.075 | leaf PAR transmission |

The comment's first name is a typo (`ALBP,ALBP,TAUR,TAUP`, `readq.f:95`); the READ order is `ALBR ALBP TAUR TAUP`. On read the code forms the absorptivities `ABSR=1-ALBR-TAUR` and `ABSP=1-ALBP-TAUP` and divides all four values by them (`readq.f:567-572`), so `ALBR+TAUR<1` and `ALBP+TAUP<1` are required (equality divides by zero).

### Record 4: phenology rates (`readq.f:111-112`, comments `readq.f:102-109`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1 | `XRNI` | 0.015 | h-1 | rate of node initiation at 25 °C; divided by 25 when `IBTYP` is not 0 (`readq.f:576-577`) |
| 2 | `XRLA` | 0.009 | h-1 | rate of leaf appearance at 25 °C; divided by 25 when `IBTYP` is not 0 (`readq.f:578`) |
| 3 | `CTC` | -10.0 | °C | chilling temperature for CO2 fixation and seed loss |
| 4 | `VRNLI` | 60.0 | h | hour requirement for spring leaf-out; read into a scalar and spread to the per-branch array `VRNL(1..10)`, capped at 4380 (`readq.f:586-594`) |
| 5 | `VRNXI` | 720.0 | h | hour requirement for autumn leaf-off; spread to `VRNX(1..10)` the same way |
| 6 | `WDLF` | 2.5 | ratio | leaf length to width ratio |
| 7 | `PB` | 0.10 | not stated | nonstructural C concentration needed for branching |

### Record 5: development (`readq.f:113-114`, comments `readq.f:107-109`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1 | `GROUPX` | 6.5 | nodes | node number required for floral initiation (maturity group); the model value is `GROUPI=GROUPX` (divided by 25 when `IBTYP` is not 0) minus `XTLI` (`readq.f:575-582`) |
| 2 | `XTLI` | 2.5 | nodes | node number at planting; divided by 25 when `IBTYP` is not 0 (`readq.f:580`) |
| 3 | `XDL` | -1.0 | h | critical photoperiod; a negative value is replaced by the site's maximum day length `DYLM` (`readq.f:583-585`, `f77src/ecosys_core/readi.f:129-146`) |
| 4 | `XPPD` | 0.5 | node h-1 | photoperiod sensitivity |

### Record 6: morphology, growth versus mass (`readq.f:129`, comment `readq.f:118`)

| Pos | Variable | Ex. | Units (writer) | Meaning |
|---|---|---|---|---|
| 1 | `SLA1` | 0.00333 | m2 g-1 (`readq.f:405-406`) | growth in leaf area versus mass |
| 2 | `SSL1` | 0.0125 | m g-1 (`readq.f:407-408`) | growth in petiole length versus mass |
| 3 | `SNL1` | 0.015 | m g-1 (`readq.f:409-410`) | growth in internode length versus mass |

### Record 7: canopy geometry (`readq.f:130-131`, comments `readq.f:119-121`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1-4 | `CLASS(1..4)` | 0.25 0.25 0.25 0.25 | fraction | fraction of leaf area in the 0-22.5, 45, 67.5 and 90 degree inclination classes; the source does not check that they sum to 1 |
| 5 | `CFI` | 0.475 | none | initial clumping factor, copied to `CF` when the plant is initialized (`startq.f:61`) |
| 6 | `ANGBR` | 90.0 | degrees | stem angle from horizontal; replaced by its sine (`readq.f:573`) |
| 7 | `ANGSH` | 0.0 | degrees | petiole angle from horizontal; replaced by its sine (`readq.f:574`) |

### Record 8: seed and standing dead (`readq.f:132-133`, comments `readq.f:122-127`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1 | `STMX` | 1.0 | number | maximum potential seed number from pre-anthesis stalk growth |
| 2 | `SDMX` | 1.0 | number | maximum seed number per `STMX` |
| 3 | `GRMX` | 0.10 | g | maximum seed size per `SDMX` |
| 4 | `GRDM` | 1.0 | g (gC in the writer, `readq.f:426-427`) | seed size at planting; sets the seed C reserve `GRDM*PP` and the seed geometry (`startq.f:304-306`, `startq.f:759`) |
| 5 | `GFILL` | 2.0E-04 | g seed-1 h-1 | grain filling rate at 25 °C |
| 6 | `WTSTDI` | 100.0 | gC m-2 (writer, `readq.f:430-431`) | mass of dead standing biomass at planting; used only on the first scene of a run that does not resume (`startq.f:566`, `startq.f:601-611`) |

### Record 9: roots (`readq.f:144-146`, comments `readq.f:137-142`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1 | `RRAD1M` | 2.5E-04 | m (writer) | radius of primary roots; stored in slot 1 (roots); the mycorrhizal slot 2 is fixed at 5.0E-06 (`startq.f:334`) |
| 2 | `RRAD2M` | 1.0E-04 | m (writer) | radius of secondary roots; mycorrhizal slot fixed at 5.0E-06 (`startq.f:335`) |
| 3 | `PORT` | 0.05 | m3 m-3 (writer) | root porosity; copied to the mycorrhizal slot (`startq.f:336`) |
| 4 | `PR` | 0.10 | gC gC-1 (writer) | nonstructural C concentration needed for root branching |
| 5 | `RSRR` | 1.0E+04 | m2 MPa-1 h-1 | radial root resistivity; mycorrhizal slot fixed at 1.0E+04 (`startq.f:346`) |
| 6 | `RSRA` | 4.0E+10 | m2 MPa-1 h-1 | axial root resistivity; mycorrhizal slot fixed at 1.0E+12 (`startq.f:347`) |
| 7 | `PTSHT` | 1.0E-02 | not stated | rate constant for equilibrating shoot and root nonstructural C concentrations |
| 8 | `RTFQ` | 250.0 | m-1 | root branching frequency |
| (9) | none | 250.0 | | present in every shipped file but not read: the READ consumes 8 values and the rest of the line is discarded. Meaning UNKNOWN. |

The run's trait echo confirms that the ninth value is discarded rather than carried into record 10: it prints `RTFQ=250` and then the record-10 to record-16 values of `ndlf62` exactly as written, for example `UPMNPO=0.002` and `CPND=0.01` (`examples/sample_run/plant_trait.1800.desc`, lines 72, 83 and 119).

### Records 10 to 12: nutrient uptake (`readq.f:154-156`, comments `readq.f:150-152`)

| Rec | Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|---|
| 10 | 1 | `UPMXZH` | 5.0E-03 | g m-2 h-1 | NH4 maximum uptake rate |
| 10 | 2 | `UPKMZH` | 0.40 | uM | NH4 uptake Km |
| 10 | 3 | `UPMNZH` | 0.0125 | uM | NH4 minimum concentration for uptake |
| 11 | 1 | `UPMXZO` | 5.0E-03 | g m-2 h-1 | NO3 maximum uptake rate |
| 11 | 2 | `UPKMZO` | 0.35 | uM | NO3 uptake Km |
| 11 | 3 | `UPMNZO` | 0.030 | uM | NO3 minimum concentration |
| 12 | 1 | `UPMXPO` | 1.0E-03 | g m-2 h-1 | H2PO4 maximum uptake rate |
| 12 | 2 | `UPKMPO` | 0.075 | uM | H2PO4 uptake Km |
| 12 | 3 | `UPMNPO` | 0.002 | uM | H2PO4 minimum concentration |

All nine are stored in slot 1 (roots) and copied unchanged to slot 2 (mycorrhizae) (`startq.f:337-345`).

### Record 13: water relations (`readq.f:164`, comments `readq.f:160-162`)

| Pos | Variable | Ex. | Units | Meaning |
|---|---|---|---|---|
| 1 | `OSMO` | -1.25 | MPa | leaf osmotic potential at zero leaf water potential; sets the initial canopy and root osmotic and turgor potentials (`startq.f:629-631`, `startq.f:650-653`) |
| 2 | `RCS` | -5.0 | none | shape parameter for stomatal resistance versus leaf turgor potential |
| 3 | `RSMX` | 2.5E+03 | s m-1 | cuticular resistance; converted to `RSMH=RSMX/3600` (h m-1) and `RCMX=1.56*RSMX` for CO2 (`startq.f:70-71`) |

### Record 14: organ growth yields (`readq.f:172-174`, comments `readq.f:168-170`)

Nine values, g dry-matter C produced per g nonstructural C consumed, for leaf `DMLF`, petiole `DMSHE`, stalk `DMSTK`, stalk reserve `DMRSV`, husk `DMHSK`, ear `DMEAR`, grain `DMGR`, root `DMRT`, and nodule bacteria (root or canopy) `DMND`, in that order. Ex.: 0.76 0.76 0.80 0.88 0.76 0.76 0.88 0.76 0.72. `DMRT` also scales the root N and P growth yields `CNRTS=CNRT*DMRT`, `CPRTS=CPRT*DMRT` (`startq.f:332-333`).

### Records 15 and 16: organ N:C and P:C ratios (`readq.f:180-185`, comment `readq.f:178`)

Record 15 is `CNLF CNSHE CNSTK CNRSV CNHSK CNEAR CNGR CNRT CNND` and record 16 is `CPLF CPSHE CPSTK CPRSV CPHSK CPEAR CPGR CPRT CPND`, the same nine organs as record 14, in gN gC-1 and gP gC-1 (writer, `readq.f:520-555`). Ex. record 15: 0.04 0.02 0.004 0.02 0.02 0.02 0.04 0.02 0.10. The grain ratios `CNGR` and `CPGR` set the N and P of the seed and of the first leaf, root and nonstructural pools (`startq.f:761-785`); the stalk ratios `CNSTK` and `CPSTK` set the N and P of the initial standing dead (`startq.f:604-607`); `CNRT` and `CPRT` set the maximum root protein concentration `CWSRT=min(2.5*CNRT, 25*CPRT)` (`startq.f:74-75`).

## Transformations applied on read

| Field | Model value | Citation |
|---|---|---|
| `VCMX`, `VOMX`, `VCMX4`, `ETMX` | file value times 2.5 | `readq.f:563-566` |
| `ALBR`, `ALBP`, `TAUR`, `TAUP` | divided by `1-ALB-TAU` of the same band; `ABSR`, `ABSP` derived | `readq.f:567-572` |
| `ANGBR`, `ANGSH` | sine of the angle | `readq.f:573-574` |
| `XRNI`, `XRLA`, `XTLI` | divided by 25 if `IBTYP` is not 0 | `readq.f:576-581` |
| `GROUPI` | `GROUPX` (divided by 25 if `IBTYP` is not 0) minus model `XTLI` | `readq.f:575-582` |
| `XDL` | replaced by `DYLM` if negative | `readq.f:583-585` |
| `VRNL(NB)`, `VRNX(NB)` | `min(4380, VRNLI or VRNXI + 144*ZTYPI*(NB-1))` for `IWTYP=0` perennials, otherwise the file value, for branches 1 to 10 | `readq.f:586-594` |

Because the file is re-read every scene, these transformations are applied to the file value each time, not compounded.

## Field-count check against the shipped files

The map above consumes 101 values in 16 records: 11, 12, 4, 7, 4, 3, 7, 6, 8, 3, 3, 3, 3, 9, 9, 9. Counting the values on each line of the shipped files (after removing carriage returns):

| Record | Map | `ndlf62` | `gr3s62` | `bspruce2` |
|---|---|---|---|---|
| 1 | 11 | 11 | 11 | 11 |
| 2 | 12 | 12 | 12 | 12 |
| 3 | 4 | 4 | 4 | 4 |
| 4 | 7 | 7 | 7 | 7 |
| 5 | 4 | 4 | 4 | 4 |
| 6 | 3 | 3 | 3 | 3 |
| 7 | 7 | 7 | 7 | 7 |
| 8 | 6 | 6 | 6 | 6 |
| 9 | 8 | **9** | **9** | **9** |
| 10 | 3 | 3 | 3 | 3 |
| 11 | 3 | 3 | 3 | 3 |
| 12 | 3 | 3 | 3 | 3 |
| 13 | 3 | 3 | 3 | 3 |
| 14 | 9 | 9 | 9 | 9 |
| 15 | 9 | 9 | 9 | 9 |
| 16 | 9 | 9 | 9 | 9 |

All 16 records match except record 9, where each file carries one value more than the READ consumes; the extra value is 250.0 in all three. A writer that regenerates a plant-type file from the map should emit 8 values on record 9; a reader that maps tokens to fields must stop at the eighth.
