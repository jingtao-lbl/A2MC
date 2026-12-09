**Source pin:** ecosys commit 8e15619 (master)
**Scope:** How the weather read by `READS` becomes the hourly atmospheric drivers: day length and solar geometry (`day.f`), daily-to-hourly interpolation, hourly pass-through, the direct, diffuse, PAR and longwave partition, precipitation phase, irrigation, climate-change modifiers and atmospheric gas concentrations (`wthr.f`, start of `hour1.f`)
**Last verified:** 2026-11-27

# Weather to hourly drivers

The weather file is decoded into day-of-year arrays by `READS` (documented in [../02_inputs_and_initialization/weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md)). Every hour the model needs air temperature, vapor pressure, wind, rain, snow, irrigation, direct and diffuse shortwave and PAR, longwave, and the solar elevation. `DAY` prepares the day-level terms once per day and `WTHR` produces the hourly values at the start of every hour, before `HOUR1` (`f77src/ecosys_driver/soil.f:101-110`). The solar elevation of hour `J` is evaluated at `J-0.5`, the middle of the hour ending at `J` (`f77src/ecosys_core/wthr.f:194`), while the daily-to-hourly sines below are evaluated at `J` itself (`f77src/ecosys_core/wthr.f:83-84`, `f77src/ecosys_core/wthr.f:95-104`); the fractional day used by other routines is `DOY=I-1+J/24` (`f77src/ecosys_core/wthr.f:52-53`, `f77src/ecosys_core/hour1.f:109-110`).

## The same weather in every cell

The weather arrays are indexed only by hour and day (`TMPX(366)`, `TMPH(24,366)`, `f77src/ecosys_core/blk2a.h:1-2`), and the site values that shape the diurnal course are copied to every cell (`ALAT`, `ALTI`, `ATCAI`, `IETYP` at `f77src/ecosys_core/readi.f:87-97`; `ZNOON` at `f77src/ecosys_core/reads.f:698`). The climate-change modifiers are per cell, but each cell's value is built from the same grid-wide options rows (`f77src/ecosys_core/day.f:253-283`). The solar terms `AZI`, `DEC`, `RMAX` and the temperature and humidity coefficients live in the scalar COMMON `/BLK6/` (`f77src/ecosys_core/blk6.h:1-2`), so `DAY` overwrites them cell by cell and `WTHR` uses the values of the last cell; this is correct only because those values are the same for all cells. For the five-cell transect every cell therefore receives identical air temperature, humidity, wind, precipitation and above-canopy radiation each hour. Cells differ in how the beam meets the ground (the per-cell slope and aspect in `HOUR1`, `f77src/ecosys_core/hour1.f:2437-2442`; see [canopy_radiation_and_management_events.md](canopy_radiation_and_management_events.md)), in irrigation (`RRIG(24,366,JY,JX)` is per cell, `f77src/ecosys_core/wthr.f:280`) and in the volume of water received, which scales with each cell's area (`f77src/ecosys_core/wthr.f:451-456`).

## Day length and solar geometry (`DAY`)

| Quantity | Statement | Citation |
|---|---|---|
| day used | `XI=I`, except `XI=365.5` on day 366 | `f77src/ecosys_core/day.f:179-180` |
| declination (degrees) | `DECLIN=SIN((XI+100)*0.9863*1.7453E-02)*(-23.47)` | `f77src/ecosys_core/day.f:181-182` |
| solar terms | `AZI=SIN(ALAT)*SIN(DECLIN)`, `DEC=COS(ALAT)*COS(DECLIN)` (degrees converted with 1.7453E-02) | `f77src/ecosys_core/day.f:183-184` |
| previous day length | `DYLX=DYLN` before the update | `f77src/ecosys_core/day.f:185` |
| day length (h) | 24 if `AZI/DEC` is at least `1-TWILGT`; 0 if at most `-1+TWILGT`; otherwise `12*(1+2/3.1416*ASIN(TWILGT+AZI/DEC))`, with `TWILGT=0.06976` | `f77src/ecosys_core/day.f:38`, `f77src/ecosys_core/day.f:186-192` |
| hourly solar elevation sine | `SSIN=MAX(0, AZI+DEC*COS(0.2618*(ZNOON-(J-0.5))))`; `SSINN` the same at `J+0.5` | `f77src/ecosys_core/wthr.f:194-195` |

`TWILGT` is added to the ratio `AZI/DEC` rather than to the elevation sine, so the day length is a twilight-extended day as written, not the hours of `SSIN>0`. Day length is computed every day whatever the weather type. The hour angle uses 0.2618 rad h-1 (15° per hour) around the solar noon `ZNOON` given in weather-file record 3, not one computed from longitude.

## Weather type

`ITYPE=IWTHR(1)` on the first scene and `IWTHR(2)` afterwards, where 1 is daily and 2 is hourly or 3-hourly data (`f77src/ecosys_core/day.f:197-201`, `f77src/ecosys_core/wthr.f:62-66`, `f77src/ecosys_core/reads.f:254`, `f77src/ecosys_core/reads.f:420`). The second clause of the test, `I.LE.ILAST`, is never true on a later scene (see [program_flow_and_time_stepping.md](program_flow_and_time_stepping.md)).

## Daily weather to hourly values (`ITYPE=1`)

`DAY` computes, from the day `I`, the previous day `I2` and the next day `I3` (with `I2=LYRX` on day 1, `I2=I` on the first weather day `IBEGIN`, and `I3=I` on the last day of the year `LYRC`), the coefficients that `WTHR` evaluates each hour (`f77src/ecosys_core/day.f:214-241`).

| Driver | Hourly value | Citation |
|---|---|---|
| shortwave `RADN` (MJ m-2 h-1) | `RMAX*SIN((J-(ZNOON-DYLN/2))*3.1416/DYLN)`, not below 0, with `RMAX=SRAD(I)/(DYLN*0.658)`; 0 if `DYLN` is not above `ZERO`; for the phytotron `IETYP=-2`, `RADN=RMAX/24` with `RMAX=SRAD(I)` | `f77src/ecosys_core/day.f:215-223`, `f77src/ecosys_core/wthr.f:81-90` |
| air temperature `TCA` (°C) | three sine segments: from the previous day's maximum to today's minimum before sunrise, rising from the minimum at sunrise `ZNOON-DYLN/2` to the maximum at `ZNOON+3`, then falling toward the next day's minimum; averages `TAVG1=(TMPX(I2)+TMPN(I))/2`, `TAVG2=(TMPX(I)+TMPN(I))/2`, `TAVG3=(TMPX(I)+TMPN(I3))/2` and amplitudes `AMP*` | `f77src/ecosys_core/day.f:229-234`, `f77src/ecosys_core/wthr.f:95-105` |
| vapor pressure `VPK` (kPa) | the same three segments built from `DWPT(1,·)` and `DWPT(2,·)`, then capped at saturation `VPS` | `f77src/ecosys_core/day.f:235-240`, `f77src/ecosys_core/wthr.f:111-123` |
| wind `UA` (m h-1) | `MAX(3600, WIND(I))`, constant through the day | `f77src/ecosys_core/wthr.f:127` |
| rain `PRECRI`, snow `PRECWI` (m h-1) | `RAIN(I)/12` in each of hours 13 to 24, as rain if `TCA>TSNOW` and as snow otherwise; 0 in hours 1 to 12 | `f77src/ecosys_core/wthr.f:132-144` |

The temperature segments put the minimum exactly at sunrise and the maximum exactly 3 hours after solar noon (substituting those hours into `f77src/ecosys_core/wthr.f:102-103` gives `TAVG2-AMP2=TMPN` and `TAVG2+AMP2=TMPX`). In the vapor-pressure decoding for relative-humidity codes, `DWPT(1,I)` is the vapor pressure at the mean daily temperature and `DWPT(2,I)` the saturation vapor pressure at the minimum temperature (`f77src/ecosys_core/reads.f:364-375`), so the night-time humidity of a daily file is saturation at the daily minimum. The shortwave sine integrates to `(2/π)*DYLN*RMAX`, about `0.637*DYLN*RMAX`, against the `0.658*DYLN*RMAX` the divisor assumes, and the hourly values are then capped by the clear-sky limit below, so the hourly sum is not forced to equal `SRAD(I)` (arithmetic on `f77src/ecosys_core/day.f:217` and `f77src/ecosys_core/wthr.f:83-84`). All daily precipitation falls in the second half of the day, which matters for interception, runoff and snow timing.

## Hourly weather (`ITYPE=2`)

The hour's record is used directly: `RADN=SRADH(J,I)`, `TCA=TMPH(J,I)`, `VPK=MIN(DWPTH(J,I),VPS)`, `UA=MAX(3600,WINDH(J,I))`, and `RAINH(J,I)` is rain or snow by the same `TSNOW` test (`f77src/ecosys_core/wthr.f:151-177`). For 3-hourly files the two hours before each record are interpolated by `READS` and the precipitation total is divided over the three hours (see [../02_inputs_and_initialization/weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md)).

Saturation vapor pressure is `VPS=0.61*EXP(5360*(3.661E-03-1/TKA))*EXP(-ALTI/7272)` in both branches (`f77src/ecosys_core/wthr.f:121-122`, `f77src/ecosys_core/wthr.f:165-166`): an exponential in `1/T` scaled by the altitude factor `EXP(-ALTI/7272)`, with `ALTI` the site altitude in m (`ALTIG`, site record 1).

## Shortwave partition, PAR and longwave (`WTHR`)

For cells with `IETYP` of -1 or more (outdoors) (`f77src/ecosys_core/wthr.f:193-226`):

1. `SSIN` is set to 0 when `RADN` is not positive (`f77src/ecosys_core/wthr.f:197`).
2. The clear-sky limit is `RADX=4.896*SSIN` MJ m-2 h-1, and `RADN=MIN(RADX,RADN)` (`f77src/ecosys_core/wthr.f:199-200`). 4.896 is 1360 W m-2 times 0.0036 MJ h-1 W-1 (arithmetic, not stated in the source).
3. Diffuse radiation on the horizontal is `RADZ=MIN(RADN, 0.5*(RADX-RADN))`, half the deficit from clear sky (`f77src/ecosys_core/wthr.f:207`).
4. The direct beam normal to the sun is `RADS=(RADN-RADZ)/SSIN`, capped at 4.167 MJ m-2 h-1, and the diffuse beam per sky zone is `RADY=RADZ/TYSIN`, where `TYSIN` is the sum of the sines of the four sky zones at 45° elevation set in `STARTS` (`f77src/ecosys_core/wthr.f:208-210`, `f77src/ecosys_core/starts.f:150-155`).
5. PAR is `RAPS=RADS*CDIR*PDIR` and `RAPY=RADY*CDIF*PDIF`, with visible fractions `CDIR=0.42`, `CDIF=0.58` and the conversion `PDIR=PDIF=1269.4` µmol s-1 per MJ h-1 (`f77src/ecosys_core/wthr.f:46-50`, `f77src/ecosys_core/wthr.f:211-212`). 1269.4 equals 277.8 W m-2 per MJ m-2 h-1 times 4.57 µmol J-1 (arithmetic).
6. Cloudiness `CLD=MIN(1, MAX(0.2, 2.33-3.33*RADN/RADX))`, or 0.2 when `RADX` is not above `ZERO` (all night hours); sky emissivity `EMM=0.625*MAX(1,(1000*VPK/TKA)**0.131)*(1+0.242*CLD**0.583)`, citing "AFM 139:171" (`f77src/ecosys_core/wthr.f:214-226`).

For the phytotron (`IETYP` of -2 or less), `SSIN` is 0 or 1 by whether `RADN` is positive, `SSINN=1`, `CLD=0`, `EMM=0.96` (`f77src/ecosys_core/wthr.f:230-239`).

Longwave from the sky is `THSX=XRADH(J,I)` when the weather file supplies it (variable code `L`) and is positive, otherwise `THSX=EMM*2.04E-10*TKA**4` MJ m-2 h-1 (`f77src/ecosys_core/wthr.f:247-253`); 2.04E-10 is the Stefan-Boltzmann constant in MJ m-2 h-1 K-4 (arithmetic). `XRADH` is zeroed only when an hourly or 3-hourly record is read (`f77src/ecosys_core/reads.f:470`), never by the daily reader.

Three behaviors to know. At night `SSIN=0` and `RADN` is capped to 0, so step 4 evaluates 0/0; nothing reads `RADS`, `RADY`, `RAPS` or `RAPY` before `HOUR1` sets all four to 0 whenever `SSIN` is not above `ZERO` (`f77src/ecosys_core/hour1.f:2406-2416`), and the daily radiation total is guarded by `SSIN>0` (`f77src/ecosys_core/wthr.f:431`). The test `IF(SSIN.LE.-TWILGT) RADN=0` (`f77src/ecosys_core/wthr.f:198`) can never be true, because `SSIN` was clipped at 0 two lines earlier. In the phytotron branch `RADS`, `RADY`, `RAPS` and `RAPY` are not assigned at all; the only statements that assign them are `f77src/ecosys_core/wthr.f:208-212`, the climate scaling at `f77src/ecosys_core/wthr.f:409-412` and the night zeroing in `HOUR1`, so a phytotron run carries whatever values those left.

## Irrigation

Surface irrigation for the hour is `PRECII=RRIG(J,I,NY,NX)` and subsurface irrigation `PRECUI=0`; the alternative that would send water below the surface when the application depth `WDPTHD` is below the first layer is commented out (`f77src/ecosys_core/wthr.f:278-285`). `RRIG` is filled by `READS` from the irrigation file or, for an automatic schedule, by `DAY` (see [canopy_radiation_and_management_events.md](canopy_radiation_and_management_events.md)).

## Climate-change modifiers (`ICLM` 1 or 2)

The season `N` is 1 for days above 334 or up to 59, 2 for 60 to 151, 3 for 152 to 243, 4 otherwise; a month-by-month alternative is commented out (`f77src/ecosys_core/wthr.f:300-336`). For each cell (`f77src/ecosys_core/wthr.f:337-423`):

- Air temperature gains `DTA+AMP*DHR`, the mean of the maximum and minimum changes plus half their difference times `DHR=SIN(0.2618*(J-(ZNOON+3))+1.5708)`, a diurnal weight that is 1 at `ZNOON+3` (`f77src/ecosys_core/wthr.f:346-351`).
- With `ICLM=2`, at hour 1 the mean annual air and soil temperatures become `ATCA=ATCAI+DTA` and `ATCS=ATCAI+DTA/2`, the microbial temperature offset `OFFSET=0.33*(12.5-MIN(25,MAX(0,ATCS)))`, and for each plant type the thermal adaptation zone `ZTYP=ZTYPI+0.30/2.667*DTA`, the offset `OFFST=2.667*(2.5-ZTYP)`, the grain-loss threshold `HTC` (27+3*ZTYP for `ICTYP=3`, else 30+3*ZTYP) and the node number to floral initiation `GROUPI=(GROUPX+0.30*DTA)` (divided by 25 if `IBTYP` is not 0) minus `XTLI` (`f77src/ecosys_core/wthr.f:363-390`).
- When the humidity modifier `DHUM(N)` is exactly 1, vapor pressure is rescaled with the new saturation pressure, which keeps relative humidity constant under warming (`f77src/ecosys_core/wthr.f:394-399`).
- Direct and diffuse SW and PAR, wind, vapor pressure (capped at saturation), rain, snow and irrigation are multiplied by their modifiers; atmospheric CO2 becomes `CO2E=CO2EI*TDCO2` and the NH4 and NO3 concentrations in rain are scaled (`f77src/ecosys_core/wthr.f:409-421`).

How the per-cell modifiers `TD*` evolve (step or transient) is set daily in `DAY` (`f77src/ecosys_core/day.f:253-283`) and documented with the options file in [../02_inputs_and_initialization/weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md). The thermal-acclimation updates change plant-type parameters at run time, so with `ICLM=2` the values of `ZTYPI`, `GROUPX` and `XTLI` in the plant-type file are starting points, not constants.

## Daily totals and the cell inputs

After the modifiers, `WTHR` accumulates the daily output totals reset by `DAY` (`f77src/ecosys_core/day.f:67-73`): `TRAD` (sum of `RADS*SSIN+RADY*TYSIN`), `TAMX`, `TAMN`, `HUDX`, `HUDN` (vapor-pressure extremes), `TWIND` (sum of hourly `UA`) and `TRAI` (precipitation plus irrigation in mm, the m h-1 values times 1000) (`f77src/ecosys_core/wthr.f:429-440`). It also sets the vapor concentration `VPA=VPK*2.173E-03/TKA` (`f77src/ecosys_core/wthr.f:438`) and converts the per-area rates to per-cell volumes by multiplying by the cell area `AREA(3,NU,NY,NX)` (m2): `PRECR`, `PRECW`, `PRECI`, `PRECU` (m3 h-1), `PRECA=PRECR+PRECI`, `PRECQ=PRECR+PRECW`, and sky longwave `THS=THSX*AREA` (MJ h-1) (`f77src/ecosys_core/wthr.f:451-457`).

## Atmospheric and precipitation gas concentrations (`HOUR1`)

At the start of every hour `HOUR1` converts the atmospheric mixing ratios to concentrations at the hour's air temperature, `C=mixing ratio*k*273.15/TKA`, with `k=5.36E-04` for CO2 and CH4, 1.43E-03 for O2, 1.25E-03 for N2 and N2O, 6.25E-04 for NH3 and 8.92E-05 for H2 (`f77src/ecosys_core/hour1.f:142-150`); these are the element masses per 22.4 L at 0 °C per µmol mol-1 (arithmetic: 12/22.4, 32/22.4, 28/22.4, 14/22.4, 2/22.4 times 1E-03). The dissolved concentrations in rain (`CCOR`, `CCHR`, `COXR`, `CNNR`, `CN2R`) and irrigation (`CCOQ`, ...) follow from these with the Ostwald solubilities `SCO2X=7.391E-01`, `SCH4X=3.156E-02`, `SOXYX=2.925E-02`, `SN2GX=1.510E-02`, `SN2OX=5.241E-01`, a salting-out term `EXP(A*ionic strength)` with the precipitation or irrigation ionic strength `CSTRR` or `CSTRQ(I)`, and a temperature factor `EXP(a-b*TCA)` (`f77src/ecosys_core/hour1.f:81-89`, `f77src/ecosys_core/hour1.f:151-170`).

## Hourly drivers produced

| Variable | Meaning | Units | Set at |
|---|---|---|---|
| `TCA`, `TKA` | air temperature | °C, K | `f77src/ecosys_core/wthr.f:95-105`, `f77src/ecosys_core/wthr.f:163-164`, `f77src/ecosys_core/wthr.f:350-351` |
| `VPK`, `VPS` | vapor pressure, saturation vapor pressure | kPa | `f77src/ecosys_core/wthr.f:111-123`, `f77src/ecosys_core/wthr.f:165-167` |
| `UA` | wind speed | m h-1 | `f77src/ecosys_core/wthr.f:127`, `f77src/ecosys_core/wthr.f:168` |
| `RADS`, `RADY` | direct SW normal to the beam, diffuse SW per sky zone | MJ m-2 h-1 | `f77src/ecosys_core/wthr.f:208-210` |
| `RAPS`, `RAPY` | direct and diffuse PAR | µmol m-2 s-1 | `f77src/ecosys_core/wthr.f:211-212` |
| `THSX`, `THS` | sky longwave per m2, per cell | MJ m-2 h-1, MJ h-1 | `f77src/ecosys_core/wthr.f:247-253`, `f77src/ecosys_core/wthr.f:457` |
| `SSIN`, `SSINN` | sine of solar elevation, this hour and next | none | `f77src/ecosys_core/wthr.f:194-197` |
| `PRECR`, `PRECW`, `PRECI`, `PRECU`, `PRECA`, `PRECQ` | rain, snow, surface and subsurface irrigation, rain plus irrigation, rain plus snow | m3 h-1 per cell | `f77src/ecosys_core/wthr.f:451-456` |
| `CO2E` | atmospheric CO2 after the climate modifier | µmol mol-1 | `f77src/ecosys_core/wthr.f:419` |

The units are those listed in the comment block for an external (CESM) weather source at `f77src/ecosys_core/wthr.f:255-271`, which documents exactly the variables an alternative weather source would have to set.

## Hard-coded constants that act like parameters

| Name | Value | File:line | Controls |
|---|---|---|---|
| `TSNOW` | -0.25 °C | `f77src/ecosys_core/wthr.f:51` | rain-snow threshold on hourly air temperature; no mixed phase |
| `TWILGT` | 0.06976 | `f77src/ecosys_core/day.f:38`, `f77src/ecosys_core/wthr.f:51` | twilight extension of the day length |
| `CDIR`, `CDIF` | 0.42, 0.58 | `f77src/ecosys_core/wthr.f:50` | visible fraction of direct and diffuse SW |
| `PDIR`, `PDIF` | 1269.4 | `f77src/ecosys_core/wthr.f:50` | SW to PAR photon conversion |
| solar constant | 4.896 MJ m-2 h-1 | `f77src/ecosys_core/wthr.f:199` | clear-sky cap on hourly SW |
| beam cap | 4.167 MJ m-2 h-1 | `f77src/ecosys_core/wthr.f:209` | maximum direct beam normal to the sun |
| diffuse rule | 0.5 of the clear-sky deficit | `f77src/ecosys_core/wthr.f:207` | direct-diffuse split |
| cloudiness bounds | 0.2 to 1, `2.33-3.33*RADN/RADX` | `f77src/ecosys_core/wthr.f:220-224` | longwave emissivity |
| emissivity | 0.625, 0.131, 0.242, 0.583 | `f77src/ecosys_core/wthr.f:225-226` | sky longwave |
| minimum wind | 3600 m h-1 (1 m s-1) | `f77src/ecosys_core/wthr.f:127`, `f77src/ecosys_core/wthr.f:168` | floor on wind speed |
| daily rain window | hours 13 to 24, 1/12 each | `f77src/ecosys_core/wthr.f:132-138` | timing of daily precipitation |
| shortwave shape divisor | 0.658 | `f77src/ecosys_core/day.f:217` | peak of the daily SW sine |
| time of maximum temperature | `ZNOON+3` h | `f77src/ecosys_core/wthr.f:98-103` | diurnal temperature and humidity course |
| altitude scale | 7272 m | `f77src/ecosys_core/wthr.f:122` | pressure correction of saturation vapor pressure |
| acclimation slopes | 0.30/2.667 per °C (`ZTYP`), 0.30 nodes per °C (`GROUPI`), 0.5 (`DTS`) | `f77src/ecosys_core/wthr.f:364-378` | transient-warming acclimation |

## Input parameters used here

| Input | Variable as read | Used at | Page |
|---|---|---|---|
| site record 1 | `ALATG` (stored `ALAT`), `ALTIG` (`ALTI`), `ATCAG` (`ATCAI`) | `f77src/ecosys_core/day.f:183-184`, `f77src/ecosys_core/wthr.f:121-122`, `f77src/ecosys_core/wthr.f:365-366` | [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| site record 3 | `IETYPG` (`IETYP`): -2 phytotron, below -1 changes the daily SW handling | `f77src/ecosys_core/day.f:215`, `f77src/ecosys_core/wthr.f:81`, `f77src/ecosys_core/wthr.f:193` | [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| weather record 3 | `ZNOONG` (`ZNOON`) | `f77src/ecosys_core/wthr.f:83`, `f77src/ecosys_core/wthr.f:95-119`, `f77src/ecosys_core/wthr.f:194` | [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
| weather data | `TMPX`, `TMPN`, `SRAD`, `DWPT`, `WIND`, `RAIN` (daily); `TMPH`, `SRADH`, `DWPTH`, `WINDH`, `RAINH`, `XRADH` (hourly) | `f77src/ecosys_core/day.f:217-240`, `f77src/ecosys_core/wthr.f:127-174`, `f77src/ecosys_core/wthr.f:247-250` | [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
| options records 7-11 | `DRAD`, `DTMPX`, `DTMPN`, `DHUM`, `DPREC`, `DIRRI`, `DWIND`, `DCO2E`, `DCN4R`, `DCNOR`, `ICLM` | `f77src/ecosys_core/day.f:253-283`, `f77src/ecosys_core/wthr.f:296-424` | [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
| plant-type file | `ZTYPI`, `GROUPX`, `XTLI`, `ICTYP`, `IBTYP` | `f77src/ecosys_core/wthr.f:368-382` | [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md) |
