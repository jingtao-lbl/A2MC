**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Columns of the five daily plant tapes (C, water, N, P, heat) written by OUTPD, with units and temporal semantics
**Last verified:** 2026-11-27

# Daily plant columns

`OUTPD` writes one row per cell, per plant type, per output day, for each selected daily tape (f77src/ecosys_core/outpd.f:33-41). Plant columns are slots 51 to 100 of the same control file that selects the soil columns (f77src/ecosys_core/outpd.f:52), so `dc` drives both `010101800dc.txt` and `010111800dc.txt`. A row is written only while the plant type is present, `IFLGC(NZ,NY,NX)=1` (f77src/ecosys_core/outpd.f:42); see [file_naming_and_layout.md](file_naming_and_layout.md) for why the 1800 plant files start on day 74. The loop runs over `NZ=1..NP0(NY,NX)`, the number of plant types the plant management file gives that cell (f77src/ecosys_core/outpd.f:41, f77src/ecosys_core/routq.f:63).

## Temporal semantics of plant variables

| tier | reset | examples | label | evidence |
|---|---|---|---|---|
| organ and pool totals | zeroed and re-summed over branches every time `GROSUB` runs (each hour) | `WTSHT`, `WTLF`, `WTSHE`, `WTSTK`, `WTRSV`, `WTGR`, `WTSHN`, `WTLFN`, `ARLFP`, `GRNO` | `stock` (end of day) | f77src/ecosys_core/grosub.f:9479-9510 |
| annual plant accumulators | zeroed on day 1 in `DAY`, for every plant type of the cell | `CARBN` (GPP), `TCO2T`, `TCO2A` (respiration), `TCUPTK`, `TZUPTK`, `TPUPTK` (root-soil exchange), `TCSNC`, `TZSNC`, `TPSNC`, `TCSN0`, `TZSN0`, `TPSN0` (litterfall), `CTRAN`, `TZUPFX`, `TNH3C`, `HVSTC`, `HVSTN`, `HVSTP`, `VCO2F`, `VCH4F`, `VNH3F`, `VPO4F` | `cumulative_year_resetting` | f77src/ecosys_core/day.f:134-167 |
| zeroed at planting too | `STARTQ` zeroes the same accumulators when it initializes a plant type | `CARBN`, `TCO2T`, `TCUPTK`, `TCSNC`, `TZUPTK`, `HVSTC`, `CTRAN` | (same) | f77src/ecosys_core/startq.f:567-597 |
| daily minimum | reset at hour 1 of each day, minimum taken each hour | `PSILZ` (`MIN_LWP`) | `daily_min` | f77src/ecosys_core/hour1.f:577-582, f77src/ecosys_core/uptake.f:964 |
| phenology counter | counts hours, reset at phenological events, not on 1 January | `WSTR` (`WTR_STRESS`) | `cumulative_run` | f77src/ecosys_core/hfunc.f:876-880, f77src/ecosys_core/grosub.f:3659, f77src/ecosys_core/grosub.f:9007 |
| last-hour state | the value of the last hour of the day | `OSTR`, `TFN3`, `CCPOLP`, `FDBK`, `ZC`, `PP` | `instantaneous` or `stock` | per column |

Before zeroing the annual accumulators, `DAY` carries the year's C, N and P budget into `RSETC`, `RSETN`, `RSETP` and the year's harvest into `THVSTC`, `THVSTN`, `THVSTP` (f77src/ecosys_core/day.f:135-158). The balance columns `C_BALANCE`, `N_BALANCE`, `P_BALANCE` use those carried terms, so they are run-long mass-balance residuals that should stay near zero (f77src/ecosys_core/grosub.f:10185-10190).

`NPP` is not accumulated separately: it is `ZNPP=CARBN+TCO2T`, built from the two annual accumulators (f77src/ecosys_core/grosub.f:10185), and therefore also annual-cumulative. Respiration accumulators are negative (`TCO2T=TCO2T-RCO2T`, f77src/ecosys_core/grosub.f:1489), so `GPP + AUTO_RESP = NPP`.

The ecosystem columns on the soil C tape are sums over plant types of the same quantities: `TGPP` and `TRAU` are incremented by every plant type in the same statements that increment `CARBN` and `TCO2T` (f77src/ecosys_core/grosub.f:1488-1494), and `ECO_LAI` sums `ARLFP` (f77src/ecosys_core/extract.f:316).

All masses are g per grid cell divided by the cell area, so g m-2 of ground (plant masses in g: f77src/ecosys_core/startq.f:748). `PP` is plants per grid cell (f77src/ecosys_core/startq.f:371); `POPN` divides it by area. Concentrations `[SOL._C]`, `[SOL_N]`, `[SOL_P]` are g per g (f77src/ecosys_core/hfunc.f:177) and are not divided by area; nor are `CAN_HT` (m), the ratios and the stress indices.

## Daily plant carbon (entry 6, `N=26`, sample file `dc`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `SHOOT_C` | `WTSHT(NZ)/AREA` | g C m-2 | stock | cell | shoot C (all above-ground organs).  Evidence: `f77src/ecosys_core/grosub.f:10176`, `f77src/ecosys_core/grosub.f:9483` | `f77src/ecosys_core/outpd.f:55` |
| 52 | `LEAF_C` | `WTLF(NZ)/AREA` | g C m-2 | stock | cell | leaf C.  Evidence: `f77src/ecosys_core/grosub.f:7063`, `f77src/ecosys_core/grosub.f:9484` | `f77src/ecosys_core/outpd.f:56` |
| 53 | `SHTH_C` | `WTSHE(NZ)/AREA` | g C m-2 | stock | cell | petiole/sheath C.  Evidence: `f77src/ecosys_core/grosub.f:7076`, `f77src/ecosys_core/grosub.f:9485` | `f77src/ecosys_core/outpd.f:57` |
| 54 | `STALK_C` | `WTSTK(NZ)/AREA` | g C m-2 | stock | cell | stalk C.  Evidence: `f77src/ecosys_core/grosub.f:7117`, `f77src/ecosys_core/grosub.f:9486` | `f77src/ecosys_core/outpd.f:58` |
| 55 | `RESERVE_C` | `WTRSV(NZ)/AREA` | g C m-2 | stock | cell | stalk reserve C.  Evidence: `f77src/ecosys_core/grosub.f:7791`, `f77src/ecosys_core/grosub.f:9488` | `f77src/ecosys_core/outpd.f:59` |
| 56 | `REPRO_C` | `(WTHSK(NZ)+WTEAR(NZ))/AREA` | g C m-2 | stock | cell | husk + ear C.  Evidence: `f77src/ecosys_core/grosub.f:9489`, `f77src/ecosys_core/grosub.f:9490` | `f77src/ecosys_core/outpd.f:60` |
| 57 | `GRAIN_C` | `WTGR(NZ)/AREA` | g C m-2 | stock | cell | grain C.  Evidence: `f77src/ecosys_core/grosub.f:7076`, `f77src/ecosys_core/grosub.f:9491` | `f77src/ecosys_core/outpd.f:62` |
| 58 | `ROOT_C` | `WTRT(NZ)/AREA` | g C m-2 | stock | cell | root C.  Evidence: `f77src/ecosys_core/grosub.f:10176`, `f77src/ecosys_core/grosub.f:9525` | `f77src/ecosys_core/outpd.f:63` |
| 59 | `NDL_C` | `WTND(NZ)/AREA` | g C m-2 | stock | cell | nodule (N2-fixing bacteria) C.  Evidence: `f77src/ecosys_core/grosub.f:10176`, `f77src/ecosys_core/grosub.f:9556` | `f77src/ecosys_core/outpd.f:64` |
| 60 | `STORED_C` | `WTRVC(NZ)/AREA` | g C m-2 | stock | cell | storage C.  Evidence: `f77src/ecosys_core/grosub.f:10176`, `f77src/ecosys_core/grosub.f:3020` | `f77src/ecosys_core/outpd.f:65` |
| 61 | `GRAIN_NO.` | `GRNO(NZ)/AREA` | grains m-2 | stock | cell | grain number.  Evidence: `f77src/ecosys_core/grosub.f:9456`, `f77src/ecosys_core/grosub.f:9510` | `f77src/ecosys_core/outpd.f:66` |
| 62 | `LAI` | `ARLFP(NZ)/AREA` | m2 m-2 | stock | cell | leaf area index of this plant type.  Evidence: `f77src/ecosys_core/grosub.f:575`, `f77src/ecosys_core/grosub.f:9457` | `f77src/ecosys_core/outpd.f:67` |
| 63 | `GPP` | `CARBN(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | gross CO2 fixation (GPP) since 1 January. **also zeroed when STARTQ initializes the plant (planting)** Evidence: `f77src/ecosys_core/grosub.f:1479`, `f77src/ecosys_core/grosub.f:1488`, `f77src/ecosys_core/day.f:141`, `f77src/ecosys_core/startq.f:567` | `f77src/ecosys_core/outpd.f:68` |
| 64 | `EXUD_C` | `TCUPTK(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | net root-soil C exchange (exudation) since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:9581`, `f77src/ecosys_core/grosub.f:9588`, `f77src/ecosys_core/day.f:142` | `f77src/ecosys_core/outpd.f:69` |
| 65 | `LITTER_C` | `TCSNC(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | total litterfall C since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10079`, `f77src/ecosys_core/grosub.f:10082`, `f77src/ecosys_core/day.f:165` | `f77src/ecosys_core/outpd.f:70` |
| 66 | `SF_LIT_C` | `TCSN0(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | above-ground litterfall C since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10080`, `f77src/ecosys_core/grosub.f:10085`, `f77src/ecosys_core/day.f:162` | `f77src/ecosys_core/outpd.f:71` |
| 67 | `AUTO_RESP` | `TCO2T(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | total autotrophic respiration since 1 January. **negative (accumulates -RCO2T)** Evidence: `f77src/ecosys_core/grosub.f:1481`, `f77src/ecosys_core/grosub.f:1489`, `f77src/ecosys_core/day.f:143` | `f77src/ecosys_core/outpd.f:72` |
| 68 | `ABV_GRD_RESP` | `TCO2A(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | above-ground autotrophic respiration since 1 January. **negative** Evidence: `f77src/ecosys_core/grosub.f:1490`, `f77src/ecosys_core/day.f:144` | `f77src/ecosys_core/outpd.f:73` |
| 69 | `[SOL._C]` | `CCPOLP(NZ)` | g g-1 | instantaneous | none | non-structural C concentration in the canopy. **not divided by area** Evidence: `f77src/ecosys_core/hfunc.f:177`, `f77src/ecosys_core/hfunc.f:182` | `f77src/ecosys_core/outpd.f:74` |
| 70 | `HVST_C` | `HVSTC(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | C removed from the ecosystem from this plant type in the current year.  Evidence: `f77src/ecosys_core/grosub.f:9849`, `f77src/ecosys_core/grosub.f:9865`, `f77src/ecosys_core/day.f:159` | `f77src/ecosys_core/outpd.f:75` |
| 71-85 | `DNS_RT_1 .. DNS_RT_15` | `RTDNP(1,1,NZ)*PP(NZ)/AREA (layer index varies)` | m m-3 | stock | cell | root (not mycorrhizal) length density in soil layer L: RTDNP(1,1)*PP/AREA. **RTDNP is root length per plant per m of layer thickness** Evidence: `f77src/ecosys_core/grosub.f:6132`, `f77src/ecosys_core/extract.f:88` | `f77src/ecosys_core/outpd.f:76-104` |
| 86 | `C_BALANCE` | `BALC(NZ)/AREA` | g C m-2 | instantaneous | cell | plant C balance residual (stocks - NPP + litterfall - exudation - previous-year balance + harvest - fire). **diagnostic, about 0 when C is conserved; includes RSETC carried from earlier years (f77src/ecosys_core/day.f:135)** Evidence: `f77src/ecosys_core/grosub.f:10175`, `f77src/ecosys_core/grosub.f:10187` | `f77src/ecosys_core/outpd.f:106` |
| 87 | `STG_DEAD_C` | `WTSTG(NZ)/AREA` | g C m-2 | stock | cell | standing dead C.  Evidence: `f77src/ecosys_core/extract.f:40`, `f77src/ecosys_core/grosub.f:10164` | `f77src/ecosys_core/outpd.f:107` |
| 88 | `FIRE_CO2` | `VCO2F(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | CO2 emitted by disturbance (fire) from this plant.  Evidence: `f77src/ecosys_core/grosub.f:8081`, `f77src/ecosys_core/grosub.f:8125`, `f77src/ecosys_core/day.f:150` | `f77src/ecosys_core/outpd.f:108` |
| 89 | `FIRE_CH4` | `VCH4F(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | CH4 emitted by disturbance from this plant.  Evidence: `f77src/ecosys_core/grosub.f:8081`, `f77src/ecosys_core/day.f:151` | `f77src/ecosys_core/outpd.f:109` |
| 90 | `NPP` | `ZNPP(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | NPP = CARBN + TCO2T, both annual.  Evidence: `f77src/ecosys_core/grosub.f:10177`, `f77src/ecosys_core/grosub.f:10185` | `f77src/ecosys_core/outpd.f:110` |
| 91 | `CAN_HT` | `ZC(NZ)` | m | stock | none | canopy height. **not divided by area** Evidence: `f77src/ecosys_core/grosub.f:3226` | `f77src/ecosys_core/outpd.f:111` |
| 92 | `POPN` | `PP(NZ)/AREA` | plants m-2 | stock | cell | population density (PP per grid cell / cell area).  Evidence: `f77src/ecosys_core/startq.f:371`, `f77src/ecosys_core/grosub.f:6990` | `f77src/ecosys_core/outpd.f:112` |

Notes on this tape:

- `GPP` is gross fixation `CARBN` accumulated as `CARBN=CARBN+CO2F` (f77src/ecosys_core/grosub.f:1488); the comment calls it "total PFT CO2 fixation" (f77src/ecosys_core/grosub.f:1479).
- `LAI` here is leaf area only (`ARLFP`, summed from branch leaf area `ARLFB`, f77src/ecosys_core/grosub.f:9509). The hourly plant `LAI` adds stalk area (see [hourly_outputs.md](hourly_outputs.md)).
- `DNS_RT_L` is root length density of the primary roots (`RTDNP(1,L)`, index 1 = roots rather than mycorrhizae) times the population, per area: `RTDNP` is root length per plant divided by the layer thickness (f77src/ecosys_core/grosub.f:6132), so the column is m of root per m3 of soil.
- `EXUD_C` (`TCUPTK`) is the cumulative net root-soil C exchange (f77src/ecosys_core/grosub.f:9581); its sign convention follows `HCUPTK`, which `EXTRACT` subtracts from the soil-side litter transfer (f77src/ecosys_core/extract.f:318).

## Daily plant water (entry 7, `N=27`, sample file `dw`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `TRANSPN` | `-CTRAN(NZ)*1000.0/AREA` | mm | cumulative_year_resetting | cell | transpiration plus evaporation from canopy surfaces since 1 January, -CTRAN. **positive = loss; includes intercepted-water evaporation EVAPC** Evidence: `f77src/ecosys_core/extract.f:304`, `f77src/ecosys_core/day.f:145`, `f77src/ecosys_core/startq.f:597` | `f77src/ecosys_core/outpd.f:127` |
| 52 | `WTR_STRESS` | `WSTR(NZ)` | h | cumulative_run | none | number of hours with canopy water potential below the leaf-off threshold PSILY. **reset at phenology events, not on 1 January (f77src/ecosys_core/grosub.f:3659, grosub.f:9007, startq.f:419)** Evidence: `f77src/ecosys_core/hfunc.f:876`, `f77src/ecosys_core/hfunc.f:879` | `f77src/ecosys_core/outpd.f:129` |
| 53 | `OXY_STRESS` | `OSTR(NZ)` | UNKNOWN | instantaneous | none | O2 stress indicator OSTRN/OSTRD of the last hour. **dimensionless ratio as computed; values above 1 occur in the observed run (17.4), so its range is not established** Evidence: `f77src/ecosys_core/uptake.f:2742` | `f77src/ecosys_core/outpd.f:130` |

Notes on this tape:

- `TRANSPN` is `-CTRAN*1000/AREA`, and `CTRAN` sums both the water flux through the canopy `EP` and the evaporation of water held on canopy surfaces `EVAPC` (f77src/ecosys_core/extract.f:304). It is therefore transpiration plus interception evaporation since 1 January, positive for loss (observed 0.89 mm by 31 December 1800 for plant type 1).
- `WTR_STRESS` counts hours with canopy water potential below `PSILY`, the threshold for leaf-off (f77src/ecosys_core/hfunc.f:873-880); it reached 1514 hours in 1800 for plant type 1 in the observed run, so it is not reset daily or yearly.
- `OXY_STRESS` is `OSTRN/OSTRD` of the last hour (f77src/ecosys_core/uptake.f:2741-2745), called the "O2 stress indicator" in the comment (f77src/ecosys_core/uptake.f:1897). Its range is not established: the observed run has values of 17.4, so it is not bounded by 1. The registry marks its units UNKNOWN.

## Daily plant nitrogen (entry 8, `N=28`, sample file `dn`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `SHOOT_N` | `WTSHN(NZ)/AREA` | g N m-2 | stock | cell | shoot N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9493` | `f77src/ecosys_core/outpd.f:145` |
| 52 | `LEAF_N` | `WTLFN(NZ)/AREA` | g N m-2 | stock | cell | leaf N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9494` | `f77src/ecosys_core/outpd.f:146` |
| 53 | `SHTH_N` | `WTSHEN(NZ)/AREA` | g N m-2 | stock | cell | petiole/sheath N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9495` | `f77src/ecosys_core/outpd.f:147` |
| 54 | `STALK_N` | `WTSTKN(NZ)/AREA` | g N m-2 | stock | cell | stalk N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9496` | `f77src/ecosys_core/outpd.f:148` |
| 55 | `RESERVE_N` | `WTRSVN(NZ)/AREA` | g N m-2 | stock | cell | stalk reserve N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9497` | `f77src/ecosys_core/outpd.f:149` |
| 56 | `HUSK_N` | `(WTHSKN(NZ)+WTEARN(NZ))/AREA` | g N m-2 | stock | cell | husk + ear N.  Evidence: `f77src/ecosys_core/grosub.f:9498`, `f77src/ecosys_core/grosub.f:9499` | `f77src/ecosys_core/outpd.f:150` |
| 57 | `GRAIN_N` | `WTGRNN(NZ)/AREA` | g N m-2 | stock | cell | grain N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9500` | `f77src/ecosys_core/outpd.f:152` |
| 58 | `ROOT_N` | `WTRTN(NZ)/AREA` | g N m-2 | stock | cell | root N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9526` | `f77src/ecosys_core/outpd.f:153` |
| 59 | `NDL_N` | `WTNDN(NZ)/AREA` | g N m-2 | stock | cell | nodule N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:9558` | `f77src/ecosys_core/outpd.f:154` |
| 60 | `STORED_N` | `WTRVN(NZ)/AREA` | g N m-2 | stock | cell | storage N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:3823` | `f77src/ecosys_core/outpd.f:155` |
| 61 | `UPTK_N` | `TZUPTK(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | net root-soil N exchange (uptake) since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:9581`, `f77src/ecosys_core/grosub.f:9589`, `f77src/ecosys_core/day.f:146` | `f77src/ecosys_core/outpd.f:156` |
| 62 | `LITTER_N` | `TZSNC(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | litterfall N since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10083`, `f77src/ecosys_core/day.f:166` | `f77src/ecosys_core/outpd.f:157` |
| 63 | `TL_N_FIXED` | `TZUPFX(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | symbiotic N2 fixation since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:9582`, `f77src/ecosys_core/grosub.f:9593`, `f77src/ecosys_core/day.f:147` | `f77src/ecosys_core/outpd.f:158` |
| 64 | `[SOL_N]` | `CZPOLP(NZ)` | g g-1 | instantaneous | none | non-structural N concentration in the canopy.  Evidence: `f77src/ecosys_core/hfunc.f:177` | `f77src/ecosys_core/outpd.f:159` |
| 65 | `N_STRESS` | `IF(WTLF(NZ).GT.ZEROP(NZ))THEN ; HEAD(M)=(WTLFN(NZ)+ZPOOLP(NZ))/(WTLF(NZ)+CPOOLP(NZ)) ; ELSE ; HEAD(M)=0.0 ; ENDIF` | g N g-1 C | instantaneous | none | leaf N:C ratio (WTLFN+ZPOOLP)/(WTLF+CPOOLP). **HEADER MISMATCH: labelled N_STRESS but the value is a leaf N:C ratio, the same expression as LEAF_rNC (f77src/ecosys_core/outpd.f:266)** Evidence: `f77src/ecosys_core/outpd.f:160` | `f77src/ecosys_core/outpd.f:160` |
| 66 | `[SOL_P]` | `CPPOLP(NZ)` | g g-1 | instantaneous | none | non-structural P concentration in the canopy.  Evidence: `f77src/ecosys_core/hfunc.f:177` | `f77src/ecosys_core/outpd.f:168` |
| 67 | `P_STRESS` | `IF(WTLF(NZ).GT.ZEROP(NZ))THEN ; HEAD(M)=(WTLFP(NZ)+PPOOLP(NZ))/(WTLF(NZ)+CPOOLP(NZ)) ; ELSE ; HEAD(M)=0.0 ; ENDIF` | g P g-1 C | instantaneous | none | leaf P:C ratio (WTLFP+PPOOLP)/(WTLF+CPOOLP). **HEADER MISMATCH: labelled P_STRESS** Evidence: `f77src/ecosys_core/outpd.f:169` | `f77src/ecosys_core/outpd.f:169` |
| 68 | `NH3_FLUX` | `TNH3C(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | NH3 exchange between canopy and atmosphere since 1 January.  Evidence: `f77src/ecosys_core/extract.f:339`, `f77src/ecosys_core/day.f:148` | `f77src/ecosys_core/outpd.f:177` |
| 69 | `HVST_N` | `HVSTN(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | N removed from the ecosystem from this plant in the current year.  Evidence: `f77src/ecosys_core/grosub.f:9849`, `f77src/ecosys_core/day.f:160` | `f77src/ecosys_core/outpd.f:178` |
| 70 | `N_BALANCE` | `BALN(NZ)/AREA` | g N m-2 | instantaneous | cell | plant N balance residual. **diagnostic** Evidence: `f77src/ecosys_core/grosub.f:10213` | `f77src/ecosys_core/outpd.f:179` |
| 71 | `STG_DEAD_N` | `WTSTGN(NZ)/AREA` | g N m-2 | stock | cell | standing dead N.  Evidence: `f77src/ecosys_core/grosub.f:10214`, `f77src/ecosys_core/grosub.f:10166` | `f77src/ecosys_core/outpd.f:180` |
| 72 | `FIRE_N` | `VNH3F(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | NH3 emitted by disturbance from this plant.  Evidence: `f77src/ecosys_core/grosub.f:8128`, `f77src/ecosys_core/day.f:153` | `f77src/ecosys_core/outpd.f:181` |
| 73 | `SF_LIT_N` | `TZSN0(NZ)/AREA` | g N m-2 | cumulative_year_resetting | cell | above-ground litterfall N since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10147`, `f77src/ecosys_core/day.f:163` | `f77src/ecosys_core/outpd.f:182` |

Notes on this tape:

- Header mismatches: `N_STRESS` writes the leaf N:C ratio `(WTLFN+ZPOOLP)/(WTLF+CPOOLP)` (f77src/ecosys_core/outpd.f:160-167) and `P_STRESS` the leaf P:C ratio (f77src/ecosys_core/outpd.f:169-176). These are the same expressions as `LEAF_rNC` and `LEAF_rPC` on the heat tape (f77src/ecosys_core/outpd.f:266-281). Neither is a stress index; the observed `N_STRESS` of 0.043 on 31 December equals `LEAF_rNC` that day.
- `[SOL_P]` and `P_STRESS` appear on the N tape as well as on the P tape (f77src/ecosys_core/outpd.f:168, f77src/ecosys_core/outpd.f:210).
- `UPTK_N` is the cumulative net root-soil N exchange `TZUPTK` (f77src/ecosys_core/grosub.f:9581, f77src/ecosys_core/grosub.f:9589); `TL_N_FIXED` the cumulative symbiotic fixation `TZUPFX` (f77src/ecosys_core/grosub.f:9582).

## Daily plant phosphorus (entry 9, `N=29`, not used in the sample)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `SHOOT_P` | `WTSHP(NZ)/AREA` | g P m-2 | stock | cell | shoot P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9501` | `f77src/ecosys_core/outpd.f:197` |
| 52 | `LEAF_P` | `WTLFP(NZ)/AREA` | g P m-2 | stock | cell | leaf P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9502` | `f77src/ecosys_core/outpd.f:198` |
| 53 | `SHTH_P` | `WTSHEP(NZ)/AREA` | g P m-2 | stock | cell | petiole/sheath P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9503` | `f77src/ecosys_core/outpd.f:199` |
| 54 | `STALK_P` | `WTSTKP(NZ)/AREA` | g P m-2 | stock | cell | stalk P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9504` | `f77src/ecosys_core/outpd.f:200` |
| 55 | `RESERVE_P` | `WTRSVP(NZ)/AREA` | g P m-2 | stock | cell | stalk reserve P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9505` | `f77src/ecosys_core/outpd.f:201` |
| 56 | `HUSK_P` | `(WTHSKP(NZ)+WTEARP(NZ))/AREA` | g P m-2 | stock | cell | husk + ear P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9506` | `f77src/ecosys_core/outpd.f:202` |
| 57 | `GRAIN_P` | `WTGRNP(NZ)/AREA` | g P m-2 | stock | cell | grain P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9508` | `f77src/ecosys_core/outpd.f:204` |
| 58 | `ROOT_P` | `WTRTP(NZ)/AREA` | g P m-2 | stock | cell | root P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9527` | `f77src/ecosys_core/outpd.f:205` |
| 59 | `NDL_P` | `WTNDP(NZ)/AREA` | g P m-2 | stock | cell | nodule P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:9560` | `f77src/ecosys_core/outpd.f:206` |
| 60 | `STORED_P` | `WTRVP(NZ)/AREA` | g P m-2 | stock | cell | storage P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:3825` | `f77src/ecosys_core/outpd.f:207` |
| 61 | `UPTK_P` | `TPUPTK(NZ)/AREA` | g P m-2 | cumulative_year_resetting | cell | net root-soil P exchange (uptake) since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10247`, `f77src/ecosys_core/grosub.f:9591`, `f77src/ecosys_core/day.f:149` | `f77src/ecosys_core/outpd.f:208` |
| 62 | `LITTER_P` | `TPSNC(NZ)/AREA` | g P m-2 | cumulative_year_resetting | cell | litterfall P since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10246`, `f77src/ecosys_core/grosub.f:10084`, `f77src/ecosys_core/day.f:167` | `f77src/ecosys_core/outpd.f:209` |
| 63 | `[SOL_P]` | `CPPOLP(NZ)` | g g-1 | instantaneous | none | non-structural P concentration in the canopy.  Evidence: `f77src/ecosys_core/hfunc.f:177` | `f77src/ecosys_core/outpd.f:210` |
| 64 | `P_STRESS` | `IF(WTLF(NZ).GT.ZEROP(NZ))THEN ; HEAD(M)=(WTLFP(NZ)+PPOOLP(NZ))/(WTLF(NZ)+CPOOLP(NZ)) ; ELSE ; HEAD(M)=0.0 ; ENDIF` | g P g-1 C | instantaneous | none | leaf P:C ratio. **HEADER MISMATCH: labelled P_STRESS** Evidence: `f77src/ecosys_core/outpd.f:211` | `f77src/ecosys_core/outpd.f:211` |
| 65 | `HVST_P` | `HVSTP(NZ)/AREA` | g P m-2 | cumulative_year_resetting | cell | P removed from the ecosystem from this plant in the current year.  Evidence: `f77src/ecosys_core/grosub.f:10250`, `f77src/ecosys_core/day.f:161` | `f77src/ecosys_core/outpd.f:219` |
| 66 | `P_BALANCE` | `BALP(NZ)/AREA` | g P m-2 | instantaneous | cell | plant P balance residual. **diagnostic; the source comment at grosub.f:10244 calls it the N balance** Evidence: `f77src/ecosys_core/grosub.f:10244` | `f77src/ecosys_core/outpd.f:220` |
| 67 | `STG_DEAD_P` | `WTSTGP(NZ)/AREA` | g P m-2 | stock | cell | standing dead P.  Evidence: `f77src/ecosys_core/grosub.f:10245`, `f77src/ecosys_core/grosub.f:10168` | `f77src/ecosys_core/outpd.f:221` |
| 68 | `FIRE_P` | `VPO4F(NZ)/AREA` | g P m-2 | cumulative_year_resetting | cell | PO4 released by disturbance from this plant.  Evidence: `f77src/ecosys_core/grosub.f:10251`, `f77src/ecosys_core/day.f:155` | `f77src/ecosys_core/outpd.f:222` |
| 69 | `SF_LIT_P` | `TPSN0(NZ)/AREA` | g P m-2 | cumulative_year_resetting | cell | above-ground litterfall P since 1 January.  Evidence: `f77src/ecosys_core/grosub.f:10080`, `f77src/ecosys_core/day.f:164` | `f77src/ecosys_core/outpd.f:223` |

Notes on this tape:

- `P_STRESS` is again the leaf P:C ratio (f77src/ecosys_core/outpd.f:211-218).
- The source comment on the P balance says "PFT N balance" (f77src/ecosys_core/grosub.f:10244); the variable is `BALP`.

## Daily plant heat / phenology (entry 10, `N=30`, sample file `dh`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `GROWTH_STG` | `CHEAD` (stage search over `IDAY(KN,NB1(NZ),NZ)`, KN=10..1, else PLANTING) | text | instantaneous | none | highest phenological stage recorded for the main branch NB1 (EMERGENCE ... END_SEED_FILL), else PLANTING. **a text column (A16), not a number** Evidence: `f77src/ecosys_core/outpd.f:239`, `f77src/ecosys_core/outpd.f:245` | `f77src/ecosys_core/outpd.f:239` |
| 52 | `BRANCH_NO.` | `IHEAD=NBR(NZ)` | count | instantaneous | none | number of branches NBR, written as an integer (I16). **integer column; the comment at hfunc.f:241 calls NBR the primary root axis number** Evidence: `f77src/ecosys_core/outpd.f:263`, `f77src/ecosys_core/woutp.f:156` | `f77src/ecosys_core/outpd.f:263` |
| 53 | `NODE_NO.` | `VSTG(NB1(NZ),NZ)` | count | stock | none | number of leaves appeared on the main branch.  Evidence: `f77src/ecosys_core/grosub.f:3667`, `f77src/ecosys_core/outpd.f:264` | `f77src/ecosys_core/outpd.f:264` |
| 54 | `RUB_ACTVN` | `FDBK(NB1(NZ),NZ)` | dimensionless | instantaneous | none | N,P feedback inhibition on C3 CO2 fixation of the main branch. **header RUB_ACTVN** Evidence: `f77src/ecosys_core/grosub.f:720`, `f77src/ecosys_core/outpd.f:265` | `f77src/ecosys_core/outpd.f:265` |
| 55 | `LEAF_rNC` | `IF(WTLF(NZ).GT.ZEROP(NZ))THEN ; HEAD(M)=(WTLFN(NZ)+ZPOOLP(NZ))/(WTLF(NZ)+CPOOLP(NZ)) ; ELSE ; HEAD(M)=0.0 ; ENDIF` | g N g-1 C | instantaneous | none | leaf N:C ratio.  Evidence: `f77src/ecosys_core/outpd.f:266` | `f77src/ecosys_core/outpd.f:266` |
| 56 | `LEAF_rPC` | `IF(WTLF(NZ).GT.ZEROP(NZ))THEN ; HEAD(M)=(WTLFP(NZ)+PPOOLP(NZ))/(WTLF(NZ)+CPOOLP(NZ)) ; ELSE ; HEAD(M)=0.0 ; ENDIF` | g P g-1 C | instantaneous | none | leaf P:C ratio.  Evidence: `f77src/ecosys_core/outpd.f:274` | `f77src/ecosys_core/outpd.f:274` |
| 57 | `MIN_LWP` | `PSILZ(NZ)` | MPa | daily_min | none | minimum canopy water potential of the day. **reset at hour 1 (f77src/ecosys_core/hour1.f:577-582)** Evidence: `f77src/ecosys_core/hour1.f:580`, `f77src/ecosys_core/uptake.f:964`, `f77src/ecosys_core/uptake.f:950` | `f77src/ecosys_core/outpd.f:282` |
| 58 | `O2_STRESS` | `OSTR(NZ)` | UNKNOWN | instantaneous | none | O2 stress indicator OSTRN/OSTRD of the last hour. **same variable as OXY_STRESS on the water tape** Evidence: `f77src/ecosys_core/uptake.f:2742` | `f77src/ecosys_core/outpd.f:283` |
| 59 | `TEMP_STRESS` | `TFN3(NZ)` | dimensionless | instantaneous | none | temperature function for canopy growth of the last hour.  Evidence: `f77src/ecosys_core/uptake.f:956`, `f77src/ecosys_core/grosub.f:1392` | `f77src/ecosys_core/outpd.f:284` |

Notes on this tape:

- Row format: `DOY`, `DATE`, the text `GROWTH_STG`, the integer `BRANCH_NO.`, then the reals, and in the `.txt` file two extra trailing zeros (f77src/ecosys_core/outpd.f:287-288, f77src/ecosys_core/split.f:113-117). Details in [file_naming_and_layout.md](file_naming_and_layout.md).
- `GROWTH_STG` looks for the highest stage `KN` (10 down to 1) with a non-zero date `IDAY(KN,NB1)` on the main branch `NB1` and prints its name; if none is set it prints `PLANTING` (f77src/ecosys_core/outpd.f:239-261). Stage 1 is emergence and stage 10 end of seed fill (f77src/ecosys_core/outpd.f:248-257). For a perennial the stage dates persist, so the observed shrub shows `END_SEED_FILL` in winter.
- `NODE_NO.` is `VSTG`, the number of leaves that have appeared on the main branch (f77src/ecosys_core/grosub.f:3667).
- `RUB_ACTVN` is `FDBK`, the N and P feedback inhibition on C3 CO2 fixation of the main branch (f77src/ecosys_core/grosub.f:720), 1.0 meaning no inhibition (it is reset to 1.0 for new branches, f77src/ecosys_core/routp.f:314).
- `MIN_LWP` is the lowest canopy water potential of the day, the one daily extreme on the plant tapes (f77src/ecosys_core/hour1.f:577-582, f77src/ecosys_core/uptake.f:964).
- `TEMP_STRESS` is `TFN3`, the Arrhenius temperature function for canopy growth (f77src/ecosys_core/uptake.f:952-956), of the last hour; the name says stress but the value is a rate multiplier.
