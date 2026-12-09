**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The ten hourly tapes (soil and plant C, water, N, P, heat) written by OUTSH and OUTPH
**Last verified:** 2026-11-27

# Hourly outputs

Entries 1 to 5 of a scene's output-control list switch on the hourly tapes (`N=21..25`, f77src/ecosys_driver/main.f:94-96). The sample runscript sets all five to `NO`, so the observed run has no hourly files and nothing on this page was checked against output; every statement is from source.

## When rows are written

`SOIL` calls `OUTSH` and `OUTPH` at the end of hour `J` whenever `J` is a multiple of `JOUT` (f77src/ecosys_driver/soil.f:173-177), after `REDIST` has applied the hour's fluxes (f77src/ecosys_driver/soil.f:168). `JOUT` is the third number on the last line of the option file (f77src/ecosys_core/reads.f:104); the sample `30,20,3,1,-1,2` gives `JOUT=3`, which would write hours 3, 6, ..., 24, eight rows per cell per day. The control file's date window applies as for daily tapes (f77src/ecosys_core/outsh.f:50, f77src/ecosys_core/outph.f:51).

Row layout in the per-cell `.txt` file: `DOY` (`I-1+J/24`, f77src/ecosys_core/hour1.f:110), `DATE`, `HOUR` (the hour `J`, 1 to 24, `I8`), then the columns (f77src/ecosys_core/split.f:41-42). The hour-24 row of day `I` carries `DOY=I.000`, the same `DOY` as the daily row of that day. The header adds `HOUR` after `DATE` (f77src/ecosys_core/fouts.f:576).

Plant rows are written for `NZ=1..NP(NY,NX)` (f77src/ecosys_core/outph.f:41), the current number of plant types, where the daily writer uses `NP0` (f77src/ecosys_core/outpd.f:41); both are set from the plant management file (f77src/ecosys_core/routq.f:63, f77src/ecosys_core/routq.f:85, f77src/ecosys_core/routq.f:190-191). As for daily plant rows, a row needs `IFLGC=1` (f77src/ecosys_core/outph.f:42).

## Temporal semantics on hourly tapes

| case | meaning of the value in the row for hour `J` | examples | evidence |
|---|---|---|---|
| `hourly_flux_sum` | the total over hour `J`, reset at the start of the hour; where units are per second the total was divided by 3600 s | `HCO2G`, `HCH4G`, `HOXYG`, `HN2OG`, `HNH3G`, `HVOLO`, `TEVAPG`, `HEATI`, `HEATE`, `HEATS`, `TRN`, `TLE`, `TSH`, `TGH`, `CNET`, `UPNH4`, `EP`, `RAD1` | resets f77src/ecosys_core/hour1.f:1142-1158, f77src/ecosys_core/hour1.f:3017-3021, f77src/ecosys_core/grosub.f:219, f77src/ecosys_core/uptake.f:77-91 |
| `stock` | value at the end of hour `J` | `UVOLW`, `WTR_L`, `ICE_L`, snowpack SWE | f77src/ecosys_core/redist.f:4169, f77src/ecosys_core/redist.f:9292 |
| `instantaneous`, end of hour | intensive state after hour `J` | `TCS(L)` soil temperature, `TCS(0)` residue temperature | f77src/ecosys_core/redist.f:4494, f77src/ecosys_core/redist.f:3531 |
| `instantaneous`, start of hour | computed in `HOUR1` before the hour's transport, so the state at the end of hour `J-1` | aqueous gas concentrations `CO2_L`, `CH4_L`, `O2_L`, `N2O_L`, `NH3_L`; active layer and water table depth | f77src/ecosys_core/hour1.f:1608-1612, f77src/ecosys_core/hour1.f:1645, f77src/ecosys_core/hour1.f:1994, f77src/ecosys_core/hour1.f:2039 |
| forcing | the hour's weather after the scenario changes are applied | `AIR_TEMP`, `HUM`, `WIND`, `SOL_RADN`, `PREC` | f77src/ecosys_core/wthr.f:96, f77src/ecosys_core/wthr.f:112, f77src/ecosys_core/hour1.f:2407, f77src/ecosys_core/wthr.f:451 |
| `cumulative_year_resetting` | NOT hourly: the running total since 1 January | `SEDIMENT`, `SURF_N_FLUX`, `SUBS_N_FLUX`, `SURF_P_FLUX`, `SUBS_P_FLUX`, `CAN_GPP`, `CAN_RA` | f77src/ecosys_core/outsh.f:120, f77src/ecosys_core/outsh.f:186-187, f77src/ecosys_core/outsh.f:234-235, f77src/ecosys_core/outph.f:56-57, f77src/ecosys_core/day.f:95-109, f77src/ecosys_core/day.f:141-144 |

The last row of this table is the main trap on the hourly tapes: seven columns hold the same annual accumulators as the daily tapes. Differencing consecutive hourly rows of those columns gives the flux between the two output hours.

## Unit conversions written into the hourly tapes

| factor | applied to | turns | evidence |
|---|---|---|---|
| `23.14815` | `HCO2G`, `TCNET`, `HCH4G` per area | g C m-2 h-1 into umol C m-2 s-1 (1E6/12/3600) | f77src/ecosys_core/outsh.f:54-56 |
| `23.148` | `CNET` per area | same, for the canopy | f77src/ecosys_core/outph.f:55 |
| `8.68056` | `HOXYG` per area | g O2 m-2 h-1 into umol O2 m-2 s-1 (1E6/32/3600) | f77src/ecosys_core/outsh.f:57 |
| `277.8` | `RAD`, `HEATI`, `HEATE`, `HEATS`, `HEATH-HEATV`, `TRN`, `TLE`, `TSH`, `TGH`, `RAD1`, `EFLXC`, `SFLXC`, `HFLXC` | MJ h-1 into W (1E6/3600) | f77src/ecosys_core/outsh.f:250-264, f77src/ecosys_core/outph.f:237-240 |
| `1/3600` | `UA` | m h-1 into m s-1 (UA is in m h-1, f77src/ecosys_core/wthr.f:266) | f77src/ecosys_core/outsh.f:253 |
| `3600`, `1.56*3600`, `1.34*3600` | `RC`, `RA` | h m-1 into s m-1, the factors 1.56 and 1.34 converting the water-vapour resistances to CO2 | f77src/ecosys_core/outph.f:59-60, f77src/ecosys_core/outph.f:79-80, f77src/ecosys_core/stomate.f:585 |
| `1000` | water volumes per area | m3 m-2 into mm | f77src/ecosys_core/outsh.f:118-124 |

The N fluxes `HN2OG`, `HN2GG`, `HNH3G` are not converted: they are g N m-2 per hour (f77src/ecosys_core/outsh.f:183-185).

## Hourly soil carbon (entry 1, `N=21`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 1 | `SOIL_CO2_FLUX` | `HCO2G/AREA*23.14815` | umol C m-2 s-1 | hourly_flux_sum | cell | CO2 flux into the ecosystem across the surface during the hour (g C h-1 x 23.14815). **positive into the soil** Evidence: `f77src/ecosys_core/hour1.f:1143`, `f77src/ecosys_core/redist.f:3580`, `f77src/ecosys_core/redist.f:4840`, `f77src/ecosys_core/outsh.f:54` | `f77src/ecosys_core/outsh.f:54` |
| 2 | `ECO_CO2_FLUX` | `TCNET/AREA*23.14815` | umol C m-2 s-1 | hourly_flux_sum | cell | net ecosystem CO2 exchange of the hour: canopy net fixation TCCAN plus soil surface flux HCO2G. **positive = uptake** Evidence: `f77src/ecosys_core/redist.f:8159`, `f77src/ecosys_core/extract.f:303`, `f77src/ecosys_core/hour1.f:3021` | `f77src/ecosys_core/outsh.f:55` |
| 3 | `CH4_FLUX` | `HCH4G/AREA*23.14815` | umol C m-2 s-1 | hourly_flux_sum | cell | CH4 flux into the ecosystem across the surface during the hour.  Evidence: `f77src/ecosys_core/hour1.f:1144`, `f77src/ecosys_core/redist.f:3582` | `f77src/ecosys_core/outsh.f:56` |
| 4 | `O2_FLUX` | `HOXYG/AREA*8.68056` | umol O2 m-2 s-1 | hourly_flux_sum | cell | O2 flux into the ecosystem during the hour (g O2 h-1 x 8.68056).  Evidence: `f77src/ecosys_core/hour1.f:1145`, `f77src/ecosys_core/redist.f:3596` | `f77src/ecosys_core/outsh.f:57` |
| 5-18 | `CO2_1 .. CO2_14` | `CCO2S(1) (layer index varies)` | g C m-3 | instantaneous | none | aqueous CO2 concentration in soil water, layer L. **computed in HOUR1 at the start of the hour (state after the previous hour)** Evidence: `f77src/ecosys_core/hour1.f:1608` | `f77src/ecosys_core/outsh.f:58-71` |
| 19 | `CO2_LIT` | `CCO2S(0)` | g C m-3 | instantaneous | none | aqueous CO2 concentration in surface-residue water. **computed in HOUR1 at the start of the hour** Evidence: `f77src/ecosys_core/hour1.f:2215` | `f77src/ecosys_core/outsh.f:72` |
| 20-34 | `CH4_1 .. CH4_15` | `CCH4S(1) (layer index varies)` | g C m-3 | instantaneous | none | aqueous CH4 concentration in soil water, layer L. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:1609` | `f77src/ecosys_core/outsh.f:73-87` |
| 35-49 | `O2_1 .. O2_15` | `COXYS(1) (layer index varies)` | g O2 m-3 | instantaneous | none | aqueous O2 concentration in soil water, layer L. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:1610` | `f77src/ecosys_core/outsh.f:88-102` |
| 50 | `O2_LIT` | `COXYS(0)` | g O2 m-3 | instantaneous | none | aqueous O2 concentration in surface-residue water. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:2217` | `f77src/ecosys_core/outsh.f:103` |

`ECO_CO2_FLUX` is `TCNET=TCCAN+HCO2G` (f77src/ecosys_core/redist.f:8159): the net CO2 fixed by all canopies in the hour (`TCCAN` sums `CNET`, f77src/ecosys_core/extract.f:303) plus the CO2 entering the soil surface. Positive values are ecosystem uptake. The CO2 layer series stops at layer 14 with `CO2_LIT` in slot 19, while the CH4 and O2 series run to layer 15 (f77src/ecosys_core/outsh.f:58-103).

## Hourly soil water (entry 2, `N=22`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 1 | `EVAPN` | `TEVAPG*1000.0/AREA` | mm h-1 | hourly_flux_sum | cell | evaporation at the ground surface during the hour (TEVAPG). **negative = evaporation (sign inferred from UEVAP=UEVAP-WO, redist.f:3551)** Evidence: `f77src/ecosys_core/hour1.f:1158`, `f77src/ecosys_core/redist.f:3549` | `f77src/ecosys_core/outsh.f:118` |
| 2 | `RUNOFF` | `-WQRH*1000.0/TAREA` | mm h-1 | hourly_flux_sum | landscape | surface runoff through the external boundary during the hour (-WQRH). **landscape area basis; boundary cells only** Evidence: `f77src/ecosys_core/redist.f:201`, `f77src/ecosys_core/redist.f:585` | `f77src/ecosys_core/outsh.f:119` |
| 3 | `SEDIMENT` | `USEDOU*1000.0/TAREA` | UNKNOWN | cumulative_year_resetting | landscape | sediment lost by erosion since 1 January (USEDOU). **annual cumulative even on the hourly tape; landscape area basis** Evidence: `f77src/ecosys_core/redist.f:722`, `f77src/ecosys_core/day.f:95` | `f77src/ecosys_core/outsh.f:120` |
| 4 | `TTL_SWC` | `UVOLW*1000.0/AREA` | mm | stock | cell | total water+ice in snowpack, canopy, residue and soil.  Evidence: `f77src/ecosys_core/hour1.f:1130`, `f77src/ecosys_core/redist.f:4169`, `f77src/ecosys_core/redist.f:4282`, `f77src/ecosys_core/redist.f:4936` | `f77src/ecosys_core/outsh.f:121` |
| 5 | `DISCHG` | `HVOLO*1000.0/TAREA` | mm h-1 | hourly_flux_sum | landscape | water lost through subsurface boundaries during the hour (HVOLO). **landscape area basis** Evidence: `f77src/ecosys_core/hour1.f:1142`, `f77src/ecosys_core/redist.f:862`, `f77src/ecosys_core/redist.f:3553` | `f77src/ecosys_core/outsh.f:122` |
| 6 | `SNOWPACK` | `AMAX1(1.0E-64,(VOLSS+VOLIS*DENSI+VOLWS)*1000.0/AREA)` | mm | stock | cell | snowpack water equivalent (snow + ice*DENSI + liquid), floored at 1E-64. **SWE, unlike the daily SNOWPACK (depth)** Evidence: `f77src/ecosys_core/redist.f:3298`, `f77src/ecosys_core/outsh.f:123` | `f77src/ecosys_core/outsh.f:123` |
| 7-26 | `WTR_1 .. WTR_20` | `THETWZ(1) (layer index varies)` | m3 m-3 | stock | none | volumetric water content of soil layer L.  Evidence: `f77src/ecosys_core/redist.f:9292` | `f77src/ecosys_core/outsh.f:125-144` |
| 27 | `SURF_WTR` | `THETWZ(0)` | m | stock | none | water on the surface residue in excess of retention, as depth.  Evidence: `f77src/ecosys_core/redist.f:9281` | `f77src/ecosys_core/outsh.f:145` |
| 28-47 | `ICE_1 .. ICE_20` | `THETIZ(1) (layer index varies)` | m3 m-3 | stock | none | volumetric ice content of soil layer L.  Evidence: `f77src/ecosys_core/redist.f:9294` | `f77src/ecosys_core/outsh.f:146-165` |
| 48 | `SURF_ICE` | `THETIZ(0)` | m | stock | none | ice on the surface residue in excess of retention, as depth.  Evidence: `f77src/ecosys_core/redist.f:9283` | `f77src/ecosys_core/outsh.f:166` |
| 49 | `ACTV_LYR` | `-(DPTHA-CDPTH(NU-1))` | m | instantaneous | none | active layer depth, negative downward. **set in HOUR1** Evidence: `f77src/ecosys_core/hour1.f:1994` | `f77src/ecosys_core/outsh.f:167` |
| 50 | `WTR_TBL` | `-(DPTHT-CDPTH(NU-1))` | m | instantaneous | none | water table depth, negative downward. **set in HOUR1** Evidence: `f77src/ecosys_core/hour1.f:2039` | `f77src/ecosys_core/outsh.f:168` |

`RUNOFF` is `-WQRH`: `WQRH` is zeroed at the start of every `REDIST` call (f77src/ecosys_core/redist.f:201) and accumulates the surface runoff across external boundary faces only (f77src/ecosys_core/redist.f:584-585). `SNOWPACK` here is snow-water equivalent in mm, unlike the daily `SNOWPACK` (snow depth). The hourly water tape has layers 1 to 20, the daily one 1 to 13.

## Hourly soil nitrogen (entry 3, `N=23`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 1 | `N2O_FLUX` | `HN2OG/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | N2O flux into the ecosystem across the surface during the hour. **not converted to a per-second rate, unlike the C tape** Evidence: `f77src/ecosys_core/hour1.f:1147`, `f77src/ecosys_core/redist.f:3654`, `f77src/ecosys_core/redist.f:4859` | `f77src/ecosys_core/outsh.f:183` |
| 2 | `N2G_FLUX` | `HN2GG/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | N2 produced by denitrification during the hour (RN2G). **not a surface N2 flux (f77src/ecosys_core/redist.f:3652 is commented out)** Evidence: `f77src/ecosys_core/hour1.f:1146`, `f77src/ecosys_core/redist.f:3823`, `f77src/ecosys_core/redist.f:4680` | `f77src/ecosys_core/outsh.f:184` |
| 3 | `NH3_FLUX` | `HNH3G/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | NH3 flux into the ecosystem across the surface during the hour.  Evidence: `f77src/ecosys_core/hour1.f:1148`, `f77src/ecosys_core/redist.f:3656`, `f77src/ecosys_core/redist.f:4861` | `f77src/ecosys_core/outsh.f:185` |
| 4 | `SURF_N_FLUX` | `UDINQ/TAREA` | g N m-2 | cumulative_year_resetting | landscape | DIN (only) lost in runoff/sediment since 1 January (UDINQ). **annual cumulative on the hourly tape; DON not included despite the header; landscape area basis** Evidence: `f77src/ecosys_core/redist.f:623`, `f77src/ecosys_core/day.f:102` | `f77src/ecosys_core/outsh.f:186` |
| 5 | `SUBS_N_FLUX` | `UDIND/TAREA` | g N m-2 | cumulative_year_resetting | landscape | DIN (only) lost through subsurface boundaries since 1 January (UDIND). **annual cumulative; landscape area basis** Evidence: `f77src/ecosys_core/redist.f:921`, `f77src/ecosys_core/day.f:103` | `f77src/ecosys_core/outsh.f:187` |
| 6-20 | `N2O_1 .. N2O_15` | `CZ2OS(1) (layer index varies)` | g N m-3 | instantaneous | none | aqueous N2O concentration, soil layer L. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:1612` | `f77src/ecosys_core/outsh.f:188-202` |
| 21-35 | `NH3_1 .. NH3_15` | `CNH3S(1) (layer index varies)` | g N m-3 | instantaneous | none | aqueous NH3 concentration, soil layer L. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:1645` | `f77src/ecosys_core/outsh.f:203-217` |
| 36 | `N2O_LIT` | `CZ2OS(0)` | g N m-3 | instantaneous | none | aqueous N2O concentration in surface-residue water. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:2219` | `f77src/ecosys_core/outsh.f:218` |
| 37 | `NH3_LIT` | `CNH3S(0)` | g N m-3 | instantaneous | none | aqueous NH3 concentration in surface-residue water. **start of hour** Evidence: `f77src/ecosys_core/hour1.f:2147` | `f77src/ecosys_core/outsh.f:219` |

`N2G_FLUX` is the N2 produced by denitrification in the hour, not a surface flux: the surface-exchange lines are commented out (f77src/ecosys_core/redist.f:3652, f77src/ecosys_core/redist.f:4857) and the active lines add `RN2G` (f77src/ecosys_core/redist.f:3823, f77src/ecosys_core/redist.f:4680). `SURF_N_FLUX` and `SUBS_N_FLUX` are the annual dissolved inorganic N losses `UDINQ` and `UDIND`; dissolved organic N is not in them.

## Hourly soil phosphorus (entry 4, `N=24`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 1 | `SURF_P_FLUX` | `UDIPQ/TAREA` | g P m-2 | cumulative_year_resetting | landscape | DIP (only) lost in runoff/sediment since 1 January (UDIPQ). **annual cumulative on the hourly tape; landscape area basis** Evidence: `f77src/ecosys_core/redist.f:625`, `f77src/ecosys_core/day.f:108` | `f77src/ecosys_core/outsh.f:234` |
| 2 | `SUBS_P_FLUX` | `UDIPD/TAREA` | g P m-2 | cumulative_year_resetting | landscape | DIP (only) lost through subsurface boundaries since 1 January (UDIPD). **annual cumulative; landscape area basis** Evidence: `f77src/ecosys_core/redist.f:923`, `f77src/ecosys_core/day.f:109` | `f77src/ecosys_core/outsh.f:235` |

Both columns are annual cumulatives of dissolved inorganic P losses through the external boundary, per m2 of the whole grid.

## Hourly soil heat (entry 5, `N=25`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 1 | `SOL_RADN` | `RAD*277.8` | W m-2 | instantaneous | none | shortwave radiation of the hour (RAD, MJ m-2 h-1, x 277.8). **hour-mean rate** Evidence: `f77src/ecosys_core/hour1.f:2407`, `f77src/ecosys_core/outsh.f:250` | `f77src/ecosys_core/outsh.f:250` |
| 2 | `AIR_TEMP` | `TCA` | oC | instantaneous | none | air temperature of the hour.  Evidence: `f77src/ecosys_core/wthr.f:96` | `f77src/ecosys_core/outsh.f:251` |
| 3 | `HUM` | `VPK` | kPa | instantaneous | none | ambient vapour pressure of the hour. **header HUM, value is vapour pressure** Evidence: `f77src/ecosys_core/wthr.f:112`, `f77src/ecosys_core/wthr.f:107` | `f77src/ecosys_core/outsh.f:252` |
| 4 | `WIND` | `UA/3600.0` | m s-1 | instantaneous | none | wind speed (UA m h-1 / 3600).  Evidence: `f77src/ecosys_core/wthr.f:266` | `f77src/ecosys_core/outsh.f:253` |
| 5 | `PREC` | `(PRECR+PRECW)*1000.0/AREA` | mm h-1 | hourly_flux_sum | cell | rain + snow of the hour (PRECR+PRECW). **irrigation excluded** Evidence: `f77src/ecosys_core/wthr.f:451` | `f77src/ecosys_core/outsh.f:254` |
| 6 | `SOIL_RN` | `HEATI*277.8/AREA` | W m-2 | hourly_flux_sum | cell | net radiation at the ground surface (HEATI). **hour-mean rate** Evidence: `f77src/ecosys_core/hour1.f:1153`, `f77src/ecosys_core/watsub.f:2988` | `f77src/ecosys_core/outsh.f:256` |
| 7 | `SOIL_LE` | `HEATE*277.8/AREA` | W m-2 | hourly_flux_sum | cell | latent heat flux at the ground surface (HEATE).  Evidence: `f77src/ecosys_core/hour1.f:1155` | `f77src/ecosys_core/outsh.f:257` |
| 8 | `SOIL_H` | `HEATS*277.8/AREA` | W m-2 | hourly_flux_sum | cell | sensible heat flux at the ground surface (HEATS).  Evidence: `f77src/ecosys_core/hour1.f:1154` | `f77src/ecosys_core/outsh.f:258` |
| 9 | `SOIL_G` | `-(HEATH-HEATV)*277.8/AREA` | W m-2 | hourly_flux_sum | cell | ground heat flux, -(HEATH-HEATV).  Evidence: `f77src/ecosys_core/hour1.f:1156`, `f77src/ecosys_core/hour1.f:1157` | `f77src/ecosys_core/outsh.f:259` |
| 10 | `ECO_RN` | `TRN*277.8/AREA` | W m-2 | hourly_flux_sum | cell | ecosystem net radiation: canopy RAD1 sum + ground HEATI.  Evidence: `f77src/ecosys_core/extract.f:299`, `f77src/ecosys_core/redist.f:8153`, `f77src/ecosys_core/hour1.f:3017` | `f77src/ecosys_core/outsh.f:261` |
| 11 | `ECO_LE` | `TLE*277.8/AREA` | W m-2 | hourly_flux_sum | cell | ecosystem latent heat: canopy EFLXC + ground HEATE.  Evidence: `f77src/ecosys_core/extract.f:300`, `f77src/ecosys_core/redist.f:8154`, `f77src/ecosys_core/hour1.f:3018` | `f77src/ecosys_core/outsh.f:262` |
| 12 | `ECO_H` | `TSH*277.8/AREA` | W m-2 | hourly_flux_sum | cell | ecosystem sensible heat: canopy SFLXC + ground HEATS.  Evidence: `f77src/ecosys_core/extract.f:301`, `f77src/ecosys_core/redist.f:8155`, `f77src/ecosys_core/hour1.f:3019` | `f77src/ecosys_core/outsh.f:263` |
| 13 | `ECO_G` | `TGH*277.8/AREA` | W m-2 | hourly_flux_sum | cell | ecosystem storage heat: canopy HFLXC + ground -(HEATH-HEATV).  Evidence: `f77src/ecosys_core/extract.f:302`, `f77src/ecosys_core/redist.f:8156`, `f77src/ecosys_core/hour1.f:3020` | `f77src/ecosys_core/outsh.f:264` |
| 14-33 | `TEMP_1 .. TEMP_20` | `TCS(1) (layer index varies)` | oC | instantaneous | none | soil temperature, layer L. **end of hour** Evidence: `f77src/ecosys_core/redist.f:4494`, `f77src/ecosys_core/hour1.f:1860` | `f77src/ecosys_core/outsh.f:265-284` |
| 34 | `TEMP_LITTER` | `TCS(0)` | oC | instantaneous | none | surface residue temperature. **end of hour** Evidence: `f77src/ecosys_core/redist.f:3531` | `f77src/ecosys_core/outsh.f:285` |
| 35 | `TEMP_SNOW` | `TCW(1)` | oC | instantaneous | none | temperature of snowpack layer 1.  Evidence: `f77src/ecosys_core/redist.f:3333`, `f77src/ecosys_core/redist.f:3257` | `f77src/ecosys_core/outsh.f:286` |

The `SOIL_*` columns are the ground-surface energy fluxes and the `ECO_*` columns the ecosystem totals, canopy plus ground: `TRN` sums `RAD1` over plant types in `EXTRACT` (f77src/ecosys_core/extract.f:299) and adds `HEATI` in `REDIST` (f77src/ecosys_core/redist.f:8153). `HUM` is vapour pressure in kPa (f77src/ecosys_core/wthr.f:107). `TEMP_SNOW` is the temperature of the top snowpack layer `TCW(1)` (f77src/ecosys_core/outsh.f:286).

## Hourly plant carbon (entry 1, `N=21`, slots 51..)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `CAN_CO2_FLUX` | `CNET(NZ)/AREA*23.148` | umol C m-2 s-1 | hourly_flux_sum | cell | net canopy CO2 fixation of the hour (CNET x 23.148).  Evidence: `f77src/ecosys_core/grosub.f:219`, `f77src/ecosys_core/grosub.f:1491` | `f77src/ecosys_core/outph.f:55` |
| 52 | `CAN_GPP` | `CARBN(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | GPP since 1 January (CARBN). **annual cumulative on the hourly tape, despite the CAN_ prefix** Evidence: `f77src/ecosys_core/grosub.f:1488`, `f77src/ecosys_core/day.f:141` | `f77src/ecosys_core/outph.f:56` |
| 53 | `CAN_RA` | `TCO2A(NZ)/AREA` | g C m-2 | cumulative_year_resetting | cell | above-ground autotrophic respiration since 1 January (TCO2A). **annual cumulative on the hourly tape; negative** Evidence: `f77src/ecosys_core/grosub.f:1490`, `f77src/ecosys_core/day.f:144` | `f77src/ecosys_core/outph.f:57` |
| 54 | `[TNC]` | `CCPOLP(NZ)` | g g-1 | instantaneous | none | non-structural C concentration in the canopy.  Evidence: `f77src/ecosys_core/hfunc.f:177` | `f77src/ecosys_core/outph.f:58` |
| 55 | `STOML_RSC` | `RC(NZ)*1.56*3600.0` | s m-1 | instantaneous | none | canopy stomatal resistance to CO2 (RC h m-1 x 1.56 x 3600).  Evidence: `f77src/ecosys_core/uptake.f:543`, `f77src/ecosys_core/stomate.f:585` | `f77src/ecosys_core/outph.f:59` |
| 56 | `BLYR_RSC` | `RA(NZ)*1.34*3600.0` | s m-1 | instantaneous | none | canopy boundary-layer resistance to CO2 (RA x 1.34 x 3600).  Evidence: `f77src/ecosys_core/uptake.f:512`, `f77src/ecosys_core/uptake.f:47` | `f77src/ecosys_core/outph.f:60` |
| 57 | `[CAN_CO2]` | `CO2Q(NZ)` | ppm | instantaneous | none | canopy air CO2 concentration.  Evidence: `f77src/ecosys_core/grosub.f:723`, `f77src/ecosys_core/stomate.f:65` | `f77src/ecosys_core/outph.f:61` |
| 58 | `LAI` | `ARLFS(NZ)/AREA` | m2 m-2 | stock | cell | leaf + STALK area of this plant type (ARLFS). **HEADER MISMATCH: labelled LAI but includes stalk area; the daily LAI (ARLFP) is leaf only** Evidence: `f77src/ecosys_core/hour1.f:2346`, `f77src/ecosys_core/hour1.f:2372`, `f77src/ecosys_core/hour1.f:2375` | `f77src/ecosys_core/outph.f:62` |

`LAI` on this tape is `ARLFS`, leaf plus stalk area: `HOUR1` adds every leaf-layer area `ARLFL` and every stalk-layer area `ARSTK` into it (f77src/ecosys_core/hour1.f:2366-2375), and the comment says so (f77src/ecosys_core/hour1.f:2346). It is larger than the daily `LAI`, which is leaf area `ARLFP` alone.

## Hourly plant water (entry 2, `N=22`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `PSI_CAN` | `PSILT(NZ)` | MPa | instantaneous | none | canopy total water potential.  Evidence: `f77src/ecosys_core/startq.f:619` | `f77src/ecosys_core/outph.f:77` |
| 52 | `TURG_CAN` | `PSILG(NZ)` | MPa | instantaneous | none | canopy turgor potential.  Evidence: `f77src/ecosys_core/uptake.f:538` | `f77src/ecosys_core/outph.f:78` |
| 53 | `STOM_RSC` | `RC(NZ)*3600.0` | s m-1 | instantaneous | none | canopy stomatal resistance to water vapour (RC x 3600).  Evidence: `f77src/ecosys_core/uptake.f:543` | `f77src/ecosys_core/outph.f:79` |
| 54 | `BLYR_RSC` | `RA(NZ)*3600.0` | s m-1 | instantaneous | none | canopy boundary-layer resistance (RA x 3600).  Evidence: `f77src/ecosys_core/uptake.f:512` | `f77src/ecosys_core/outph.f:80` |
| 55 | `TRANSPN` | `EP(NZ)*1000.0/AREA` | mm h-1 | hourly_flux_sum | cell | water flux to/from inside the canopy during the hour (EP). **sign: transpiration enters CTRAN with the sign of EP and the daily TRANSPN is -CTRAN, so transpiration is negative here** Evidence: `f77src/ecosys_core/uptake.f:560`, `f77src/ecosys_core/uptake.f:577` | `f77src/ecosys_core/outph.f:81` |
| 56 | `O2_STRESS` | `OSTR(NZ)` | UNKNOWN | instantaneous | none | O2 stress indicator.  Evidence: `f77src/ecosys_core/uptake.f:2742` | `f77src/ecosys_core/outph.f:82` |
| 57-71 | `PSI_RT_1 .. PSI_RT_15` | `PSIRT(1,1,NZ) (layer index varies)` | MPa | instantaneous | none | root total water potential in soil layer L. **N=1 (roots, not mycorrhizae)** Evidence: `f77src/ecosys_core/startq.f:637` | `f77src/ecosys_core/outph.f:83-97` |

`PSI_RT_L` is the root (not mycorrhizal) water potential in layer `L`, `PSIRT(1,L)` (f77src/ecosys_core/outph.f:83-97).

## Hourly plant nitrogen (entry 3, `N=23`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `NH4_UPTK` | `UPNH4(NZ)/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | root NH4 uptake of the hour.  Evidence: `f77src/ecosys_core/uptake.f:87`, `f77src/ecosys_core/uptake.f:2724` | `f77src/ecosys_core/outph.f:112` |
| 52 | `NO3_UPTK` | `UPNO3(NZ)/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | root NO3 uptake of the hour.  Evidence: `f77src/ecosys_core/uptake.f:88`, `f77src/ecosys_core/uptake.f:2726` | `f77src/ecosys_core/outph.f:113` |
| 53 | `N2_FIXN` | `UPNF(NZ)/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | N2 fixation of the hour.  Evidence: `f77src/ecosys_core/uptake.f:91`, `f77src/ecosys_core/grosub.f:6353` | `f77src/ecosys_core/outph.f:114` |
| 54 | `[TNN]` | `CZPOLP(NZ)` | g g-1 | instantaneous | none | non-structural N concentration in the canopy.  Evidence: `f77src/ecosys_core/hfunc.f:177` | `f77src/ecosys_core/outph.f:115` |
| 55 | `NH3_FLUX` | `RNH3C(NZ)/AREA` | g N m-2 h-1 | hourly_flux_sum | cell | canopy NH3 exchange of the hour.  Evidence: `f77src/ecosys_core/extract.f:336`, `f77src/ecosys_core/extract.f:338` | `f77src/ecosys_core/outph.f:116` |
| 56-70 | `UP_NH4_1 .. UP_NH4_15` | `(RUPNH4(1,1,NZ)+RUPNH4(2,1,NZ)+RUPNHB(1,1,NZ)+RUPNHB(2,1,NZ))/AREA(3,1) (layer index varies)` | g N m-2 h-1 | hourly_flux_sum | cell | NH4 uptake (non-band+band, roots+mycorrhizae) from soil layer L. **divided by AREA(3,L) of the layer** Evidence: `f77src/ecosys_core/outph.f:117`, `f77src/ecosys_core/grosub.f:4735` | `f77src/ecosys_core/outph.f:117-145` |
| 71-85 | `UP_NO3_1 .. UP_NO3_15` | `(RUPNO3(1,1,NZ)+RUPNO3(2,1,NZ)+RUPNOB(1,1,NZ)+RUPNOB(2,1,NZ))/AREA(3,1) (layer index varies)` | g N m-2 h-1 | hourly_flux_sum | cell | NO3 uptake (non-band+band, roots+mycorrhizae) from soil layer L.  Evidence: `f77src/ecosys_core/outph.f:147` | `f77src/ecosys_core/outph.f:147-175` |

The per-layer uptakes add the root and mycorrhizal populations (first index 1 and 2) and the non-band and band pools, and divide by the area of that layer, `AREA(3,L,NY,NX)` (f77src/ecosys_core/outph.f:117-176).

## Hourly plant phosphorus (entry 4, `N=24`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `PO4_UPTK` | `UPH2P(NZ)/AREA` | g P m-2 h-1 | hourly_flux_sum | cell | root H2PO4 uptake of the hour (UPH2P only). **HPO4 uptake UPH1P is not included** Evidence: `f77src/ecosys_core/uptake.f:89`, `f77src/ecosys_core/uptake.f:2728` | `f77src/ecosys_core/outph.f:191` |
| 52 | `[TNP]` | `CPPOLP(NZ)` | g g-1 | instantaneous | none | non-structural P concentration in the canopy.  Evidence: `f77src/ecosys_core/hfunc.f:177` | `f77src/ecosys_core/outph.f:192` |
| 53-67 | `UP_PO4_1 .. UP_PO4_15` | `(RUPH2P(1,1,NZ)+RUPH2P(2,1,NZ)+RUPH2B(1,1,NZ)+RUPH2B(2,1,NZ))/AREA(3,1) (layer index varies)` | g P m-2 h-1 | hourly_flux_sum | cell | H2PO4 uptake (non-band+band) from soil layer L. **HPO4 not included** Evidence: `f77src/ecosys_core/outph.f:193`, `f77src/ecosys_core/grosub.f:4736` | `f77src/ecosys_core/outph.f:193-221` |

Only H2PO4 uptake (`UPH2P`, `RUPH2P`, `RUPH2B`) is written; HPO4 uptake (`UPH1P`, `RUPH1P`, `RUPH1B`, f77src/ecosys_core/uptake.f:2730-2731) has no column (f77src/ecosys_core/outph.f:191-222).

## Hourly plant heat (entry 5, `N=25`)

| slot | header | variable written | units | semantics | area | meaning, evidence | written at |
|---|---|---|---|---|---|---|---|
| 51 | `CAN_RN` | `277.8*RAD1(NZ)/AREA` | W m-2 | hourly_flux_sum | cell | net SW+LW radiation absorbed by this plant's canopy.  Evidence: `f77src/ecosys_core/uptake.f:77`, `f77src/ecosys_core/uptake.f:502` | `f77src/ecosys_core/outph.f:237` |
| 52 | `CAN_LE` | `277.8*EFLXC(NZ)/AREA` | W m-2 | hourly_flux_sum | cell | canopy latent heat flux.  Evidence: `f77src/ecosys_core/uptake.f:78`, `f77src/ecosys_core/uptake.f:561` | `f77src/ecosys_core/outph.f:238` |
| 53 | `CAN_H` | `277.8*SFLXC(NZ)/AREA` | W m-2 | hourly_flux_sum | cell | canopy sensible heat flux.  Evidence: `f77src/ecosys_core/uptake.f:824` | `f77src/ecosys_core/outph.f:239` |
| 54 | `CAN_G` | `277.8*HFLXC(NZ)/AREA` | W m-2 | hourly_flux_sum | cell | canopy storage heat flux.  Evidence: `f77src/ecosys_core/uptake.f:824` | `f77src/ecosys_core/outph.f:240` |
| 55 | `CAN_TEMP` | `TCC(NZ)` | oC | instantaneous | none | canopy temperature.  Evidence: `f77src/ecosys_core/uptake.f:617` | `f77src/ecosys_core/outph.f:241` |
| 56 | `TEMP_FN` | `TFN3(NZ)` | dimensionless | instantaneous | none | temperature function for canopy growth.  Evidence: `f77src/ecosys_core/uptake.f:956` | `f77src/ecosys_core/outph.f:242` |
