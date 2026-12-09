**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The weather file and the weather-options file (`reads.f`): header codes, time step and calendar codes, unit codes, data records, 3-hourly infill and leap-year handling; the 11 records of the options file and how climate-change modifiers act
**Last verified:** 2026-11-27

# Weather and options files

Both files are named per scene in the runscript (`f77src/ecosys_driver/main.f:78-82`) and read by `READS` at the start of every scene (`f77src/ecosys_driver/soil.f:27-28`). One weather file drives every cell of the grid: the values are stored in arrays indexed only by hour and day, for example `TMPH(J,I)` (`f77src/ecosys_core/reads.f:488-492`), and the precipitation chemistry is copied to every cell (`f77src/ecosys_core/reads.f:695-714`). The options file is read first, because its dates decide which weather records are kept.

## Options file (unit 4)

| Rec | Content | Format | Variables | Citation |
|---|---|---|---|---|
| 1 | scene start date `DDMMYYYY` | fixed `(2I2,I4)`, columns 1-8 | `IDATA(1)` day, `IDATA(2)` month, `IDATA(3)` year | `reads.f:69`, `reads.f:82` |
| 2 | scene end date `DDMMYYYY` | `(2I2,I4)` | `IDATA(4)`, `IDATA(5)`, `IDATA(6)` | `reads.f:70`, `reads.f:83` |
| 3 | run start date `DDMMYYYY` (the date a resumed run starts from) | `(2I2,I4)` | `IDATA(7)`, `IDATA(8)`, `IDATA(9)` | `reads.f:71`, `reads.f:84` |
| 4 | `YES` or `NO`: write output for dynamic visualization (`visual.f`) | `(A3)` | `DATA(18)` | `reads.f:72`, `reads.f:85` |
| 5 | `YES` or `NO`: write checkpoint files | `(A3)` | `DATA(19)` | `reads.f:72-73`, `reads.f:86` |
| 6 | `YES` or `NO`: resume from earlier checkpoint files | `(A3)` | `DATA(20)` | `reads.f:73`, `reads.f:87` |
| 7-10 | climate-change modifiers for seasons 1 to 4, ten values each: `DRAD DTMPX DTMPN DHUM DPREC DIRRI DWIND DCO2E DCN4R DCNOR` | list-directed | rows `N=1..4` | `reads.f:74-76`, `reads.f:88-91` |
| 11 | `NPX NPY JOUT IOUT KOUT ICLM` | list-directed integers | see below | `reads.f:77-80`, `reads.f:104` |

The three dates are read with a fixed format, so each must occupy exactly eight columns with leading zeros (`01011800`, not `1011800`). Rows 7 to 10 are copied into slots 5 to 12 from row 4 (`f77src/ecosys_core/reads.f:92-103`); only slots 1 to 4 are used, because the month-by-month selection in `wthr.f` is commented out (`f77src/ecosys_core/wthr.f:310-336`).

### Record 11

| Pos | Variable | Meaning | Constraint from use |
|---|---|---|---|
| 1 | `NPX` | cycles per hour for water, heat and solute fluxes (`reads.f:77`); becomes `NPH` (`starts.f:67`) | used as a divisor `1/NPH` (`starts.f:72`), so it must be at least 1 |
| 2 | `NPY` | cycles per `NPX` cycle for gas fluxes (`reads.f:78`); becomes `NPT` (`starts.f:68`) | divisor (`starts.f:73`), at least 1 |
| 3 | `JOUT` | hourly output written every `JOUT` hours (`soil.f:173`) | used as `(J/JOUT)*JOUT`, so non-zero |
| 4 | `IOUT` | daily output written every `IOUT` days (`soil.f:204`) | non-zero |
| 5 | `KOUT` | checkpoint written every `KOUT` days and on the last day, only if record 5 is `YES` and `KOUT>0` (`soil.f:188-199`) | a value of 0 or less writes no checkpoint |
| 6 | `ICLM` | climate-change mode: 0 none, 1 step, 2 transient (`reads.f:80`) | other values behave as 0 (`day.f:257-282`, `wthr.f:296`) |

### How the climate-change rows act

The season of a day is 1 for days above 334 or up to 59, 2 for 60 to 151, 3 for 152 to 243 and 4 for 244 to 334 (`f77src/ecosys_core/wthr.f:300-308`). Each day, `DAY` updates a per-cell modifier `TD*` for each of the 12 slots (`f77src/ecosys_core/day.f:253-283`):

- `ICLM=1` (step): `TDTPX=DTMPX`, `TDTPN=DTMPN` and each other modifier equals its row value (`day.f:257-267`).
- `ICLM=2` (transient, per year): temperatures grow by `DTMPX/LYRC` per day, ratios by `(D-1)/LYRC` per day, and CO2 by the factor `exp(ln(DCO2E)/LYRC)` per day, where `LYRC` is the length of the year (`day.f:271-281`). Over one year the CO2 modifier is therefore multiplied by `DCO2E`.

`WTHR` then applies them hourly: air temperature is shifted by a diurnal mix of the maximum and minimum changes (`f77src/ecosys_core/wthr.f:346-351`); radiation, wind, vapor pressure (capped at saturation), precipitation and irrigation are multiplied by their modifiers; atmospheric CO2 becomes `CO2EI*TDCO2`, and NH4 and NO3 in rain are scaled (`f77src/ecosys_core/wthr.f:409-420`). The modifiers start at 0 for temperature and 1 for the rest when `STARTS` runs (`f77src/ecosys_core/starts.f:339-350`) and are carried in checkpoints (`f77src/ecosys_core/wouts.f:40-44`), so a transient trend accumulates across scenes. With `ICLM=2`, the mean annual temperature and the plant thermal adaptation zone also drift with the temperature change (`f77src/ecosys_core/wthr.f:363-369`).

**Sample `opt1800`.**

```
01011800        scene start 1 Jan 1800
31121800        scene end 31 Dec 1800
01011800        run start date
NO              visualization
NO              write checkpoints
NO              resume from checkpoints
1.0,0.0,0.0,1.0,1.0,1.0,1.0,1.0018,1,1     season 1 modifiers (rows 7-10 are identical)
1.0,0.0,0.0,1.0,1.0,1.0,1.0,1.0018,1,1
1.0,0.0,0.0,1.0,1.0,1.0,1.0,1.0018,1,1
1.0,0.0,0.0,1.0,1.0,1.0,1.0,1.0018,1,1
30,20,3,1,-1,2  NPX NPY JOUT IOUT KOUT ICLM
```

With `ICLM=2` and `DCO2E=1.0018`, atmospheric CO2 starts at the site value (282.9 ppm in `st022852`) and grows by a factor of 1.0018 per year, all other modifiers being neutral. `KOUT=-1` writes no checkpoints. The later option files `opt1801` to `opt2010` differ only in the scene dates; their record 3 stays `01011800` (checked in `opt1801`).

### Scene dates and the model calendar

`READS` turns the three dates into days of the year with `IDY=30*(month-1)+ICOR(month-1)+day+LPY`, using the correction table `ICOR=(1,-1,0,0,1,1,2,3,3,4,4,5)` (`f77src/ecosys_driver/main.f:20`, `f77src/ecosys_core/reads.f:181-194`). It sets `ISTART` (scene start), `IFIN` (scene end) and `IRUN` (run start). The year is a leap year when `MOD(year,4)=0` (`reads.f:182-184`), with no century rule, so 1800 and 1900 are 366-day years in the model; `LYRC` is the length of the scene year and `LYRX` the length of the previous year (`reads.f:179-193`).

The year written in record 1 is shifted when a scenario or block repeats: `IDATA(3)=IDATA(3)+(NT-1)*NF+(NTX-1)*NFX-NTZX` (`f77src/ecosys_core/reads.f:112-115`). A year of `0000` on a later scene means "continue": the year becomes the previous year plus 1 if the scene starts on 1 January, or the same year otherwise (`reads.f:116-124`). The scene year becomes `IYRC` (`reads.f:115`, `reads.f:123`).

When the run is not resumed (`DATA(20)='NO'`), `IRUN` is set to the scene start (`reads.f:196`). The run start year `IDATA(9)` still matters: the first-hour reset of initial soil water and ice in `HOUR1` fires only when the current year equals `IDATA(9)` (`f77src/ecosys_core/hour1.f:812`), so option files for later scenes should keep the original run start date, as the samples do.

## Weather file (unit 3)

### Header (4 records)

| Rec | Format | Content | Citation |
|---|---|---|---|
| 1 | `(2A1,2I2,50A1)` | `TTYPE` (column 1), `CTYPE` (column 2), `NI` (columns 3-4), `NN` (columns 5-6), then `NI` one-letter time codes `IVAR`, then `NN` one-letter variable codes `VAR` | `reads.f:222-223` |
| 2 | `(50A1)` | `NN` one-letter unit codes `TYP`, one per variable, in the same order | `reads.f:224` |
| 3 | list-directed, 3 values into a real buffer | `Z0G` wind measurement height (m), `IFLGW` (converted with `int()`), `ZNOONG` time of solar noon (h) | `reads.f:213-214`, `reads.f:226-229` |
| 4 | read as text `(A)` into a 100-character line, then list-directed from that line | 12 values: pH, NH4, NO3, H2PO4, Al, Fe, Ca, Mg, Na, K, SO4, Cl in precipitation | `reads.f:215-217`, `reads.f:230-232` |

`IFLGW=1` sets the reference height for the wind profile to `Z0G` plus the canopy height; otherwise it is `max(Z0G, displacement height + 2)` (`f77src/ecosys_core/hour1.f:2980-2984`). The precipitation concentrations have no units in the comment; NH4 and NO3 are divided by 14, H2PO4 by 31, and the others by their atomic or formula masses, to convert them to mole units (`f77src/ecosys_core/reads.f:680-694`). Because record 4 is read from a 100-character buffer, the 12 values must fit in the first 100 characters of the line. `NI` is at most 20 (`IVAR(20)`, `IDAT(20)`) and `NN` at most 50 (`VAR(50)`, `TYP(50)`, `DAT(50)`) (`f77src/ecosys_core/reads.f:26-28`).

**Decoding the sample `3J0305XDHTHWPR` and `KRSMW`** (`w1980022852`, records 1 and 2):

| Columns | Value | Meaning |
|---|---|---|
| 1 | `3` | `TTYPE`: three-hourly data (see time step codes) |
| 2 | `J` | `CTYPE`: day given as day of year |
| 3-4 | `03` | `NI=3` time values per record |
| 5-6 | `05` | `NN=5` weather values per record |
| 7-9 | `X D H` | time codes: `X` (ignored, holds the year), `D` day, `H` hour |
| 10-14 | `T H W P R` | variables: temperature, humidity, wind, precipitation, radiation |
| record 2 | `K R S M W` | units: temperature Kelvin, humidity as relative humidity percent, wind m s-1, precipitation mm, radiation W m-2 |

Record 3 of the sample is `10.00,1.00,22.04` and record 4 holds 13 values of which the first 12 are read, the thirteenth ignored.

### Time step code `TTYPE` (column 1)

| Code | Branch | Citation |
|---|---|---|
| `D` | daily records; one record per day | `reads.f:248` |
| `H` | hourly records | `reads.f:416` (every code other than `D` takes the hourly branch) |
| `3` | three-hourly records; after each record the two preceding hours are filled by linear interpolation | `reads.f:589-628` |
| other | hourly branch; hour values above 24 that are not whole hundreds are averaged into the next whole hour (sub-hourly data) | `reads.f:446-453` |

### Calendar code `CTYPE` (column 2)

`J` means the `D` time value is the day of the year (`reads.f:270-271`, `reads.f:434-435`). Any other code means the record has a month `M` and a day of month `D`, converted with the same `ICOR` table; in that case the leap-day correction uses the scene year `IDATA(3)`, not a year in the record (`reads.f:272-281`, `reads.f:436-445`).

### Time variable codes `IVAR`

| Code | Meaning | Citation |
|---|---|---|
| `Y` | year | `reads.f:261-267`, `reads.f:429-431` |
| `M` | month | `reads.f:256-257`, `reads.f:422-423` |
| `D` | day (of year or of month, per `CTYPE`) | `reads.f:258-259`, `reads.f:424-425` |
| `H` | hour (hourly branch only): 1 to 24, or 0 for hour 24 of the previous day, or `HHMM` above 24 | `reads.f:426-427`, `reads.f:446-458` |
| any other letter | ignored | no branch matches in `reads.f:255-268` or `reads.f:421-432` |

Time values are read into a real buffer and converted with `int()` (`f77src/ecosys_core/reads.f:239-242`), so `1980.00,1.00,3.00` is accepted.

**Using `Y`.** In the daily branch, `Y` makes the reader skip records whose year (plus the block offset) is before the scene year and stop at day `IYRD` of the matching year (`reads.f:261-269`, `reads.f:409-411`). The leap-year test that sets `IYRD` falls through: label 175 sets `IYRD=366` and the next statement, label 170, immediately sets it back to 365 (`f77src/ecosys_core/reads.f:264-266`), so a daily file with a year column always stops at day 365 and day 366 is then copied from day 365 (`reads.f:638-646`). In the hourly branch, `Y` sets the flag `IFLGY=1` but never stores the year (`reads.f:429-431`), so the skip test `IYRX.LT.IYRC` (`reads.f:433`) compares the scene year with a stale `IYRX` (initially 0 by `DATA`, `reads.f:32`) and skips every record. An hourly or 3-hourly file must therefore not use `Y`; the shipped weather files label their year column `X`, which the reader ignores, so the weather file's own year plays no part and any year's file can drive any scene. This is how `runscript_test` drives its 179 spin-up scenes, 1800 to 1978, with the files `w1980022852` to `w1989022852` in rotation, and the 32 scenes from 1979 to 2010 with the file of their own year (checked by pairing each `opt` name with the weather name of the same scene in the runscript).

### Weather variable and unit codes

Daily branch (`f77src/ecosys_core/reads.f:303-407`); model units from the comment at `reads.f:297-301`:

| `VAR` | Variable | `TYP` codes and conversion |
|---|---|---|
| `M` | maximum temperature `TMPX` (°C) | `F` Fahrenheit, `K` Kelvin (minus 273.16), other °C |
| `N` | minimum temperature `TMPN` (°C) | same |
| `R` | solar radiation `SRAD` (MJ m-2 d-1) | `L` divided by 23.87 (langleys), `J` times 0.01, other MJ m-2 d-1; negatives set to 0 |
| `W` | wind `WIND` (m h-1) | `S` times 3600 (m s-1), `H` times 1000 (km h-1), `D` times 1000/24 (km d-1), `M` times 1600 (miles h-1), other m h-1; absolute value taken |
| `H` | vapor pressure `DWPT` (kPa) | `D` dew point °C, `F` dew point °F, `H` relative humidity fraction 0-1, `R` relative humidity percent, `S` and `G` specific humidity (factors 0.0289/18 and 28.9/18, a factor 1000 apart), `M` times 0.1, other kPa |
| `P` | precipitation `RAIN` | `M` divided by 1000, `C` divided by 100, `I` times 0.0254, other as given; negatives set to 0 |

Hourly and 3-hourly branch (`f77src/ecosys_core/reads.f:482-586`); model units from the comment at `reads.f:475-480`:

| `VAR` | Variable | `TYP` codes and conversion |
|---|---|---|
| `T` | temperature `TMPH` (°C) | `F`, `K` (minus 273.16), other °C |
| `R` | solar radiation `SRADH` (MJ m-2 h-1) | `W` times 0.0036 (W m-2), `J` times 0.01, `K` times 0.001 (kJ m-2), `P` times 0.0036*0.457, other MJ m-2 h-1 |
| `W` | wind `WINDH` (m h-1) | `S` times 3600, `H` times 1000, `M` times 1600, other m h-1 (no `D` code in this branch) |
| `H` | vapor pressure `DWPTH` (kPa) | `D`, `F`, `H`, `R`, `S`, `G`, `M` as in the daily branch, other kPa; `H` and `R` use the hour's temperature, so `T` must precede `H` in the variable list |
| `P` | precipitation `RAINH` | `M` divided by 1000, `C` divided by 100, `I` times 0.0254, `S` times 3.6 when `TTYPE='H'` and times 1.8 otherwise, other as given |
| `L` | longwave radiation `XRADH` (MJ m-2 h-1), optional | `W`, `J`, `K` as for `R`, other MJ m-2 h-1; set to 0 when absent (`reads.f:470`) |

Precipitation codes `M` and `C` divide by 1000 and 100, so the internal precipitation unit is metres although the comments say mm (`reads.f:301`, `reads.f:479`). The relative-humidity conversion in the daily branch also needs `TMPX` and `TMPN` already set on that record (`reads.f:364-375`), so the temperature columns must precede humidity there too. The `S` precipitation factor of 1.8 for non-hourly data equals a half-hour total of a rate in mm s-1; for `TTYPE='3'` the total is then divided by 3 (`reads.f:622-624`), which this factor does not account for. The radiation code `P` factor is consistent with a photon flux of photosynthetically active radiation in µmol m-2 s-1, but the source does not say so.

### Data records

From record 5 to the end of the file, each record holds `NI` time values followed by `NN` weather values, list-directed (`f77src/ecosys_core/reads.f:239`). The sample's first data record is `1980.00,1.00,3.00,241.01,76.61,2.20,0.05,0.00`: year (ignored), day 1, hour 3, 241.01 K, 76.61 % relative humidity, 2.20 m s-1, 0.05 mm in the three hours, 0 W m-2. The file `w1980022852` has 2932 lines: 4 header records and 366 days of 8 three-hourly records.

### Three-hourly infill

For `TTYPE='3'` each record gives hour `J` (3, 6, ..., 24). After converting it, `READS` fills hours `J-2` and `J-1` by linear interpolation between the previous record and this one (weights 0.667 and 0.333) for temperature, radiation, wind, vapor pressure and longwave radiation, and divides the precipitation total by 3 and assigns it to all three hours (`f77src/ecosys_core/reads.f:589-627`). The previous record of hour 3 is hour 24 of the previous day (`reads.f:590-595`); on the first day of the file the record value is copied instead of interpolated (`reads.f:599-612`). So in a 3-hourly file temperature, radiation, wind and humidity are point values at the hour written, and precipitation is the total over the three hours ending then.

### End of file, leap day and dates

The reader keeps reading until end of file (`END=110`, `reads.f:239`). If the last day read is day 365, day 366 is filled with a copy of day 365 (`reads.f:638-658`), so a 365-day weather file can drive a 366-day model year. The scene start is moved to the first day in the weather file if that is later (`reads.f:285-289`, `reads.f:462-466`); in the hourly branch that first day is taken from the raw `D` value `N` rather than the converted day of year `I` (`reads.f:463`), which is the same thing only when `CTYPE='J'`. The scene end is cut to the last full day in the file: `IEND` is the last day read, minus one if an hourly file does not end at hour 24, and `IFIN=min(IFIN, IEND)` (`reads.f:718-721`). On scenes after the first, records on or before day `ILAST=min(ISTART-1, ITERM, IEND)` are skipped, where `ITERM` and `IEND` are the previous scene's end day and last weather day (`reads.f:200-203`, `reads.f:290-292`, `reads.f:467-469`); for a scene starting on 1 January `ILAST` is 0 and nothing is skipped.
