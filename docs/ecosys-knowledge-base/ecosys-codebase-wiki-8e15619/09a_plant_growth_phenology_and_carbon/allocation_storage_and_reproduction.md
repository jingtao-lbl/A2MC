**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Allocation of a branch's growth C among leaf, petiole or sheath, stalk, stalk reserve, husk, ear and grain in `GROSUB`: the stage-dependent partitioning coefficients and every rule that changes them, growth yields and organ N and P, the stalk reserve and the seasonal storage pool with all flows between them and the nonstructural pools, and seed number, seed size and grain fill
**Last verified:** 2026-11-27

# Allocation, storage and reproduction

The growth C of a branch in an hour is `CGROS` ([carbon_balance_and_respiration.md](carbon_balance_and_respiration.md)). It is split by seven partitioning fractions `PART(1..7)` for leaf, sheath or petiole, stalk, stalk reserve, husk, ear and grain (f77src/ecosys_core/grosub.f:453-456), each multiplied by that organ's growth yield. None of the partitioning constants is in the plant-type file: they are written into `GROSUB`, and the plant type changes them only through the type flags, the stage dates of `HFUNC` and the yields and stoichiometry of records 14 to 16.

## Partitioning by growth stage

| Stage (branch) | Leaf `PART(1)` | Petiole `PART(2)` | Stalk `PART(3)` | Reserve `PART(4)` | Husk, ear `PART(5)`, `PART(6)` | Grain `PART(7)` | Citation |
|---|---|---|---|---|---|---|---|
| before floral initiation (`IDAY(2)=0`) | 0.725 | 0.275 | 0 | 0 | 0 | 0 | (f77src/ecosys_core/grosub.f:469-471) |
| floral initiation to anthesis | `max(0.05, 0.725-FPART1*TGSTGI)` | `max(0.02, 0.275-FPART2*TGSTGI)` | 0.60 of the rest | 0.30 of the rest | 0.05 each of the rest | 0 | (f77src/ecosys_core/grosub.f:478-486) |
| anthesis to grain fill, determinate (`IDTYP=0`) | 0 | 0 | `0.60*(1-TGSTGF)` of the rest | `0.30*(1-TGSTGF)` of the rest | half each of what remains | 0 | (f77src/ecosys_core/grosub.f:494-507) |
| anthesis to grain fill, indeterminate | `max(0.05, (0.725-FPART1)*(1-TGSTGF))` | `max(0.02, (0.275-FPART2)*(1-TGSTGF))` | as above | as above | as above | 0 | (f77src/ecosys_core/grosub.f:498-507) |
| grain fill, determinate | 0 | 0 | 0 | 0 | 0 | 1.0 | (f77src/ecosys_core/grosub.f:515-516) |
| grain fill, indeterminate annual | 0.05 | 0.02 | 0.125 of the rest | 0 | 0.125 each of the rest | 0.625 of the rest | (f77src/ecosys_core/grosub.f:517-525) |
| grain fill, indeterminate perennial | 0.05 | 0.02 | 0.75 of the rest | 0 | 0 | 0.25 of the rest | (f77src/ecosys_core/grosub.f:526-528) |

"The rest" is `PARTS=1-PART(1)-PART(2)`. `FPART1=1.00`, `FPART2=0.40`, `PART1X=0.05`, `PART2X=0.02` (f77src/ecosys_core/grosub.f:157; f77src/ecosys_core/grosub.f:63). `TGSTGI` and `TGSTGF` are the normalized node progress after floral initiation and after anthesis from `HFUNC` ([phenology_hfunc.md](phenology_hfunc.md); f77src/ecosys_core/hfunc.f:393-400). With `FPART1>0.725` and `FPART2>0.275`, the indeterminate post-anthesis leaf and petiole fractions sit at their floors 0.05 and 0.02 while `TGSTGF<1`.

## Rules that modify the coefficients, in order of application

1. **After physiological maturity** (`IBTYP=0` and `IDAY(10)` set): annuals stop stalk, reserve and grain growth; perennials move the stalk share to the reserve and stop grain (f77src/ecosys_core/grosub.f:538-548).
2. **Low reserves** (after floral initiation, `WTRSVB < XFRX*WVSTKB`, `XFRX=0.025`): 10 % of every other organ's share moves to the reserve (f77src/ecosys_core/grosub.f:555-562; f77src/ecosys_core/grosub.f:65).
3. **High reserves** (after floral initiation, `WTRSVB > WVSTKB`): the reserve and grain shares move to the stalk (f77src/ecosys_core/grosub.f:566-570).
4. **Dense canopy** (plant-type leaf area index `ARLFP/AREA` above 5): leaf and petiole shares are scaled by `max(0, (10-LAI)/5)` and the remainder goes to the stalk, so leaf growth stops at LAI 10 (f77src/ecosys_core/grosub.f:577-583).
5. **Autumn** (perennial with `VRNF >= FVRN(IWTYP)*VRNX`, or annual after `IDAY(8)`): sets the remobilization flag `IFLGZ=1`; for perennials that are not evergreen (`IWTYP` not 0) the leaf and petiole shares go half to the stalk and half to the reserve (f77src/ecosys_core/grosub.f:599-621). `FVRN(0:5)=0.75, 0.5, 0.5, 0.5, 0.5, 0.5` (f77src/ecosys_core/grosub.f:165).
6. **No stalk** when the plant-type internode coefficient `SNL1=0` (f77src/ecosys_core/grosub.f:631-632).
7. **Normalization** of the seven fractions to sum to 1, negative values set to 0 (f77src/ecosys_core/grosub.f:630-646).

The main branch's final leaf plus petiole share is kept as `PTRT` (f77src/ecosys_core/grosub.f:584-586) and used later in `GROSUB` to scale the shoot-root exchange rate (f77src/ecosys_core/grosub.f:6847), documented in `09b_plant_growth_nutrients_roots_and_turnover`.

## Growth yields and organ stoichiometry

After emergence the leaf and petiole yields are `DMLF`, `DMSHE`; before emergence the branch grows at the root yield `DMRT` with root N:C and P:C (f77src/ecosys_core/grosub.f:664-678). The branch yield and respiration fraction are

$$DMSHT=\sum_{n}PART(n)\cdot DM_n,\qquad DMSHD=1-DMSHT$$

over `DMLF`, `DMSHE`, `DMSTK`, `DMRSV`, `DMHSK`, `DMEAR`, `DMGR` (f77src/ecosys_core/grosub.f:679-682). Each organ grows `GRO_n=PART(n)*CGROS*DM_n` with N and P at that organ's N:C and P:C (f77src/ecosys_core/grosub.f:1766-1787), with these exceptions:

| Organ | N:C used | Citation |
|---|---|---|
| leaf | `CNLF*(ZPLFM+ZPLFD*CNPG)`: between 0.33 and 1 times `CNLF`, set by the branch's nonstructural N, P status `CNPG` | (f77src/ecosys_core/grosub.f:1774; f77src/ecosys_core/grosub.f:101) |
| grain | `CNRSV` (the reserve ratio), because grain growth is first added to the stalk reserve | (f77src/ecosys_core/grosub.f:1780; f77src/ecosys_core/grosub.f:3564) |
| root (woody types) | `CNRTW`, weighted between `CNSTK` and `CNRT` by root woodiness | (f77src/ecosys_core/grosub.f:358) |

`CNLF` and `CPLF` are therefore maximum leaf ratios, not fixed ones. Leaves also lose structural N and P back to the branch pool each hour, at `1E-03` of the concentration difference, down to `ZPLFM*CNLF` (f77src/ecosys_core/grosub.f:3047-3074). Leaf, petiole, stalk, reserve, husk and ear C, N and P are added to the branch organ masses (f77src/ecosys_core/grosub.f:1789-1806); leaf, petiole and stalk growth is then placed on nodes ([branch_node_and_canopy_structure.md](branch_node_and_canopy_structure.md)).

## Two carbon stores: stalk reserve and seasonal storage

| Store | Scope | Variables |
|---|---|---|
| stalk reserve | per branch | `WTRSVB`, `WTRSBN`, `WTRSBP` |
| seasonal storage | per plant | `WTRVC`, `WTRVN`, `WTRVP`; initially the seed reserve `GRDM*PP` ([plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md), record 8) |

All flows between the stores and the nonstructural pools in lines 1 to 5267:

| Flow | When | Rate | Citation |
|---|---|---|---|
| storage to main-branch and root nonstructural C | leafout window: annual seedling not yet reinitialized, or planting-year after planting, or the main branch's `VRNS>=VRNL`, in each case while `VRNF < FVRN(IWTYP)*VRNX`; C flows only while the window counter `ATRP <= ATRPX(ISTYP)` | `CH2OH=GVMX(ISTYP)*DATRP*WTRVC`, `DATRP=TFN3*WFNSP`; share `FXSH(ISTYP)` to the branch, `FXRT(ISTYP)` to roots in proportion to root mass | (f77src/ecosys_core/grosub.f:3935-4034) |
| storage N, P to branch and roots | same window, main branch only | perennials: `FRSV(IBTYP)` times the N:C or P:C difference between storage and pool; annuals: with the C, in proportion | (f77src/ecosys_core/grosub.f:4046-4143) |
| main branch to other branches | same window, other branches while their `ATRP <= ATRPX` | 5 % h-1 times `TFN3` of the difference from the two-branch mean | (f77src/ecosys_core/grosub.f:4155-4173) |
| branch pool and reserve to storage | autumn, perennials (`IFLGZ=1`) | `FXFB(IBTYP)` h-1 of the reserve and of the branch pool, bounded by `CNMN`, `CPMN`, `CNMX`, `CPMX` stoichiometry | (f77src/ecosys_core/grosub.f:4198-4256) |
| branch pool and reserve, both ways | perennials after `IDAY(3)`; annuals after `IDAY(8)` | `FXFY(ISTYP)` times the C concentration difference over leaf plus petiole and sapwood mass; `FXFZ(ISTYP)` for N, P | (f77src/ecosys_core/grosub.f:4273-4295) |
| root pools to reserve | annuals after `IDAY(8)` | same constants, per rooted layer | (f77src/ecosys_core/grosub.f:4303-4342) |
| storage to reserve | any time the reserve is below `XFRX*WVSTKB` | `XFRY=2.5E-03` h-1 times the C concentration difference between storage (branch share) and reserve | (f77src/ecosys_core/grosub.f:4354-4368; f77src/ecosys_core/grosub.f:65) |
| reserve to grain | grain fill | `XLOCC`, below | (f77src/ecosys_core/grosub.f:3514-3569) |
| reserve, then storage, pay the C deficit | `SNCR>0` | see [senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md) | (f77src/ecosys_core/grosub.f:2287-2293; f77src/ecosys_core/grosub.f:3018-3022) |
| grain to storage (self-seeding annuals) | end-of-season litterfall, `ISTYP=0`, `IWTYP` not 0 | `FSNR` h-1 | (f77src/ecosys_core/grosub.f:3820-3826) |

Root-to-storage and root-storage exchange (`FXFR`) come later in `GROSUB` (`09b_plant_growth_nutrients_roots_and_turnover`).

**Leafout mobilization in detail.** `ATRP` is reset to 0 the first time the window opens after a leafoff (`IFLGA=0`, which leafoff sets) (f77src/ecosys_core/grosub.f:3954-3957; f77src/ecosys_core/grosub.f:3797), then on the main branch gains `DATRP=ATRPPD*TFN3*WFNSP` per hour, with `WFNSP=WFNSG` for vascular plants and 1 for bryophytes (f77src/ecosys_core/grosub.f:3970-3984). `ATRPX(0:1)=68.96, 276.9` h and `GVMX(0:1)=0.010, 0.0025` h-1 for annuals and perennials (f77src/ecosys_core/grosub.f:164). Because both the duration and the rate scale with `DATRP`, the fraction of storage C released over one window, with no storage refill during it, is `1-exp(-GVMX*ATRPX)`, about 0.50 for both annuals and perennials; temperature changes only how many days it takes. The C goes `FXSH(0:1)=0.50, 0.75` to the main branch and `FXRT(0:1)=0.50, 0.25` to roots (f77src/ecosys_core/grosub.f:158; f77src/ecosys_core/grosub.f:4016-4028). Evergreen annuals mobilize without the `ATRPX` limit (f77src/ecosys_core/grosub.f:3992-3993). The same `ATRP` drives the spring dehardening of `IWTYP` not 0, `IBTYP>=2` types in `STOMATE` (f77src/ecosys_core/stomate.f:164-167).

## Seed number, seed size and grain fill

| Quantity | Rule | Citation |
|---|---|---|
| potential seed sites `GRNXB` | `+STMX*GROSTK` per hour from the start of stem elongation `IDAY(3)` to anthesis `IDAY(6)` | (f77src/ecosys_core/grosub.f:3394-3396) |
| seed set limitation `SET` | `min(CCPOLB/(CCPOLB+SETC), CZPOLB/(CZPOLB+SETN), CPPOLB/(CPPOLB+SETP))`, `SETC=0.01`, `SETN=1E-03`, `SETP=1E-04` | (f77src/ecosys_core/grosub.f:3420-3422; f77src/ecosys_core/grosub.f:111) |
| seed loss `FGRNX` | `SSTX*(CTC-TCC)` below the chilling temperature, `SSTX*(TCC-HTC)` above `HTC`, from anthesis to `IDAY(8)`; `SSTX` 0.002 (C3) or 0.005 (C4) | (f77src/ecosys_core/grosub.f:3423-3441; f77src/ecosys_core/startq.f:286-297) |
| seed number `GRNOB` | `min(SDMX*GRNXB, GRNOB+SDMX*GRNXB*SET*DGSTGF-FGRNX*GRNOB)` from anthesis to `IDAY(8)` | (f77src/ecosys_core/grosub.f:3442-3446) |
| seed size `GRWTB` | `min(GRMX, GRWTB+GRMX*max(0.5, SET^0.25)*DGSTGF)` from grain fill `IDAY(7)` to `IDAY(9)` | (f77src/ecosys_core/grosub.f:3463-3466) |
| maximum fill rate `GROLM` | 0 once the grain sink `GRWTB*GRNOB` is full; else `GFILL*GRNOB*sqrt(TFN3)` (storage organ above ground, `IRTYP=0`) or `sqrt(TFN4(NG))` (below ground) | (f77src/ecosys_core/grosub.f:3487-3497) |
| fill stopped by low grain N or P | `GROLC=0` when grain N:C or P:C falls below `ZPGRM=0.75` of `CNGR`, `CPGR` | (f77src/ecosys_core/grosub.f:3507-3513; f77src/ecosys_core/grosub.f:101) |
| translocation | `XLOCC=min(GROLC, WTRSVB)`; N and P bounded by the reserve's N:C, P:C and by `CNGR`, `CPGR` | (f77src/ecosys_core/grosub.f:3514-3569) |
| physiological maturity `IDAY(10)` | `FLG4X=168` consecutive hours with negligible fill after `IDAY(8)` | (f77src/ecosys_core/grosub.f:3586-3596; f77src/ecosys_core/grosub.f:64) |
| annual termination | annual with `IWTYP` not 0: `VRNF=VRNX+0.5` once `FLG4 > FLG4X+FLG4Y(IWTYP)`, which ends the season; `STOMATE` ramps `FDBKX` down over `FLG4Y` | (f77src/ecosys_core/grosub.f:3607-3611; f77src/ecosys_core/stomate.f:174-180) |

For a perennial shrub this machinery runs every year: after floral initiation part of the growth goes to husk and ear, and during grain fill a quarter of the non-leaf share goes through the reserve into grain (table above). Husk, ear and grain are litter at the end of the season and at the next spring reset ([senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md)), so `STMX`, `SDMX`, `GRMX` and `GFILL` set an annual C export from the shrub.

## Hard-coded constants that act like parameters

| Name | Value | Where | Controls |
|---|---|---|---|
| vegetative leaf, petiole shares | 0.725, 0.275 | (f77src/ecosys_core/grosub.f:470-471) | allocation before floral initiation |
| `FPART1`, `FPART2` | 1.00, 0.40 | (f77src/ecosys_core/grosub.f:157) | how fast leaf, petiole shares fall after floral initiation |
| `PART1X`, `PART2X` | 0.05, 0.02 | (f77src/ecosys_core/grosub.f:63) | leaf, petiole share floors |
| stalk, reserve shares | 0.60, 0.30 | (f77src/ecosys_core/grosub.f:482-483; f77src/ecosys_core/grosub.f:503-504) | split of non-leaf growth after floral initiation |
| grain-fill shares | 0.125, 0.625; 0.75, 0.25 | (f77src/ecosys_core/grosub.f:522-528) | annual, perennial indeterminates |
| LAI limits | 5, 10 | (f77src/ecosys_core/grosub.f:578-579) | leaf-to-stalk redirection |
| `XFRX` | 0.025 | (f77src/ecosys_core/grosub.f:65) | reserve-to-sapwood ratio below which reserves are refilled |
| reserve ceiling | 1.0 times sapwood | (f77src/ecosys_core/grosub.f:566) | reserve-to-sapwood ratio above which reserve growth goes to the stalk |
| `XFRY` | 2.5E-03 h-1 | (f77src/ecosys_core/grosub.f:65) | storage-to-reserve transfer |
| `FVRN(0:5)` | 0.75, 0.5 (others) | (f77src/ecosys_core/grosub.f:165) | fraction of leafoff hours at which autumn remobilization starts |
| `ATRPX(0:1)`, `GVMX(0:1)` | 68.96, 276.9 h; 0.010, 0.0025 h-1 | (f77src/ecosys_core/grosub.f:164) | leafout storage mobilization window and rate |
| `FXSH(0:1)`, `FXRT(0:1)` | 0.50, 0.75; 0.50, 0.25 | (f77src/ecosys_core/grosub.f:158) | shoot versus root share of mobilized storage |
| `FRSV(0:3)` | 0.025, 0.025, 0.001, 0.001 h-1 | (f77src/ecosys_core/grosub.f:159) | perennial storage N, P release by `IBTYP` |
| `FXFB(0:3)` | 1E-02, 1E-02, 1E-05, 5E-05 h-1 | (f77src/ecosys_core/grosub.f:155) | autumn transfer to storage by `IBTYP` (also the phenological leaf senescence rate) |
| `FXFY(0:1)`, `FXFZ(0:1)` | 0.025, 0.005; 0.25, 0.05 h-1 | (f77src/ecosys_core/grosub.f:160) | pool-reserve exchange of C; of N, P |
| `CNMX`, `CPMX`, `CNMN`, `CPMN` | 0.20, 0.020, 0.050, 0.005 | (f77src/ecosys_core/grosub.f:113) | stoichiometric bounds on transfers to storage |
| `ZPLFM`, `ZPGRM` | 0.33, 0.75 | (f77src/ecosys_core/grosub.f:101) | minimum leaf and grain N:C, P:C relative to the plant-type maximum |
| `SETC`, `SETN`, `SETP` | 0.01, 1E-03, 1E-04 | (f77src/ecosys_core/grosub.f:111) | seed set half-saturation by nonstructural C, N, P |
| `FLG4X` | 168 h | (f77src/ecosys_core/grosub.f:64) | no-fill hours to physiological maturity |
| `FLG4Y(0:3)` | 360, 1440, 720, 720 h | (f77src/ecosys_core/grosub.f:163) | annual termination delay by `IWTYP` |
| photoperiod factor on `ATRP` | `exp(-0.0*PPDX)`, always 1 | (f77src/ecosys_core/grosub.f:3971-3974) | a photoperiod brake on leafout mobilization, disabled by its zero coefficient |

## Source surprises (this page)

1. The allocation constants are not plant-type inputs; a calibration that wants to move shrub leaf-versus-stalk allocation directly has only the growth yields, the organ stoichiometry, `SNL1`, the type flags and the stage-setting phenology fields to work with (tables above).
2. Grain growth is booked to the stalk reserve and reaches the grain only by translocation (f77src/ecosys_core/grosub.f:3564-3567).
3. All storage mobilization at leafout, C and N and P, happens on the main branch; other branches receive it by redistribution (f77src/ecosys_core/grosub.f:3970-4144; f77src/ecosys_core/grosub.f:4155-4173).
4. The photoperiod term on leafout mobilization is multiplied by 0.0 (f77src/ecosys_core/grosub.f:3974).
