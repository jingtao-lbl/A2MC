**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Reference for the 36 water output variables of `config/output_spec.csv`: evapotranspiration, runoff and drainage, precipitation, snow, water table, soil water content and hydraulic conductivity, with the model variable and the line of `src/Runner.cpp` each is written from.
**Last verified:** 2026-11-19

# Reference: water

## How to read an entry

Each entry starts with the row of `config/output_spec.csv`, copied by a script from the file. A switch cell is shown as `(empty)` (available, off), `invalid` (not supported) or `forced` (always on); see [output_system.md](output_system.md), section 2.

Line numbers are of `src/Runner.cpp` unless a file is named. `cohort.edall` is the environmental data of the whole pixel, `cohort.ed[ip]` that of PFT `ip`, `cohort.ground` the live layer stack. `d_`, `m_`, `y_` are the daily, monthly and yearly copies of a model variable.

**Kind.** Three kinds occur on this page:

- **Flux, summed.** Daily values are added into the month and monthly values into the year (src/EnvData.cpp:374-375, 386-387, 404, 675-677 for the month; src/EnvData.cpp:730-731, 742-743, 757, 853-855 for the year).
- **State, mean.** The monthly value is the mean of the daily values (each day adds `d/dinm`) and the yearly value is the mean of the twelve monthly values (each month adds `m/12`).
- **State, live.** The value is read from the layer stack when the writer runs: the state at the end of the month, or at the end of December for a yearly file.

**Daily style.** A daily branch uses one of the three patterns of [output_system.md](output_system.md), section 5.3:

- **Year-buffered:** each month's days are pushed to `outhold` and 365 values are written at the end of the year.
- **Direct per month:** `dinm` values are written each month starting at `day_timestep = year*365`. As the code reads, each month's block starts at the first day of the year and overwrites the previous month's (src/Runner.cpp:1091-1096). Daily files of these variables are unverified.
- Monthly and yearly branches are marked buffered or direct; this does not change the values.

## Evapotranspiration

### EET

- **Row of `config/output_spec.csv`:** `EET`, "Estimated evapotranspiration"; units `mm/m2/time`; data type `(empty)`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:386, 742).
- **The Data Type cell of this row is empty**, the only such row, and the reader then leaves the NetCDF type unset; see [output_system.md](output_system.md), section 2.1.
- The by-PFT branch is commented out (1934-1976) with the reason "it erroneously includes soil and snow evaporation per PFT, which throws off results if the PFT values are summed" (1931-1933). Only the pixel-total branch (`!curr_spec.pft`, 1978) is live, which agrees with the `invalid` PFT cell.
- The daily total is built in the writer by summing the per-PFT daily arrays, while the monthly and yearly totals come from the pixel-level `edall`.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | sum over `ip` of `cohort.ed[ip].daily_eet[id]` (filled at src/EnvData.cpp:390) | 1983-1988 | 1992 | year-buffered |
| monthly | `cohort.edall->m_l2a.eet` | 1999 | 2001 | buffered |
| yearly | `cohort.edall->y_l2a.eet` | 2007 | 2009 | buffered |

### PET

- **Row of `config/output_spec.csv`:** `PET`, "Potential evapotranspiration"; units `mm/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:387, 743).
- The by-PFT branch is commented out (4098-4140) for the same stated reason as `EET` (4095-4097).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | sum over `ip` of `cohort.ed[ip].daily_pet[id]` (filled at src/EnvData.cpp:391) | 4147-4152 | 4156 | year-buffered |
| monthly | `cohort.edall->m_l2a.pet` | 4163 | 4165 | buffered |
| yearly | `cohort.edall->y_l2a.pet` | 4171 | 4173 | buffered |

### TRANSPIRATION

- **Row of `config/output_spec.csv`:** `TRANSPIRATION`, "Transpiration"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:404, 757). **The units cell is `mm/day` at every time step**; it contains no `time`, so it is not rewritten, although the monthly and yearly values are sums over the period.
- The block has a by-PFT branch (5962-6000) writing `cohort.ed[ip].d_v2a.tran`, `m_v2a.tran`, `y_v2a.tran` (5968-5970; writes at 5979, 5988, 5997), although the PFT cell is `invalid`. It runs only if a user overwrites that cell.
- **Finding: the daily branch writes one value per year.** Each monthly call pushes the current `d_v2a.tran`, which is the last day's value, and at the end of the year one time step is written (6007-6011). The source says "This will just give a single value" (5975).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->d_v2a.tran` | 6007 | 6010 | one value per year, see above |
| monthly | `cohort.edall->m_v2a.tran` | 6015 | 6018 | buffered |
| yearly | `cohort.edall->y_v2a.tran` | 6023 | 6026 | buffered |

## Runoff, infiltration and drainage

### QRUNOFF

- **Row of `config/output_spec.csv`:** `QRUNOFF`, "Runoff loss from overland flow"; units `mm/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:675, 853).
- The Daily cell is `invalid`, but the block has a daily branch.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_qover[id]` (filled at src/EnvData.cpp:705) | 4294-4295 | 4299 | year-buffered |
| monthly | `cohort.edall->m_soi2l.qover` | 4305 | 4308 | buffered |
| yearly | `cohort.edall->y_soi2l.qover` | 4314 | 4317 | buffered |

### QINFILTRATION

- **Row of `config/output_spec.csv`:** `QINFILTRATION`, "Infiltration into the soil column"; units `mm/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:677, 854).
- The Daily cell is `invalid`, but the block has a daily branch.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_qinfl[id]` (filled at src/EnvData.cpp:704) | 4252-4253 | 4257 | year-buffered |
| monthly | `cohort.edall->m_soi2l.qinfl` | 4263 | 4266 | buffered |
| yearly | `cohort.edall->y_soi2l.qinfl` | 4272 | 4275 | buffered |

### QDRAINAGE

- **Row of `config/output_spec.csv`:** `QDRAINAGE`, "Total drainage"; units `mm/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:676, 855).
- The Daily cell is `invalid`, but the block has a daily branch.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_qdrain[id]` (filled at src/EnvData.cpp:703) | 4193-4194 | 4198 | year-buffered |
| monthly | `cohort.edall->m_soi2l.qdrain` | 4204 | 4207 | buffered |
| yearly | `cohort.edall->y_soi2l.qdrain` | 4213 | 4216 | buffered |

### QDRAINLAYER

- **Row of `config/output_spec.csv`:** `QDRAINLAYER`, "Drainage per soil layer"; units `mm/time`; data type `double`. Switch cells: Yearly invalid; Monthly invalid; Daily (empty); PFT invalid; Compartments invalid; Layers forced.
- **Kind:** flux per day and layer. Daily only; the block has no monthly or yearly branch.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_layer_drain[0][0]` onward, `MAX_SOI_LAY` values per day (filled at src/EnvData.cpp:708) | 4235 | 4235 | direct per month |

### PERCOLATION

- **Row of `config/output_spec.csv`:** `PERCOLATION`, "Water percolation by layer"; units `(none)`; data type `double`. Switch cells: Yearly invalid; Monthly invalid; Daily (empty); PFT invalid; Compartments invalid; Layers forced.
- **Kind:** flux per day and layer. Daily only. The Units cell is empty, and the source gives no unit at the lines read.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_percolation[0][0]` onward, `MAX_SOI_LAY` values per day (filled from `soilenv.richards.percolation[il]` at src/Cohort.cpp:643) | 4066 | 4066 | direct per month |

### ROOTWATERUPTAKE

- **Row of `config/output_spec.csv`:** `ROOTWATERUPTAKE`, "Water uptake by roots per layer"; units `(none)`; data type `double`. Switch cells: Yearly invalid; Monthly invalid; Daily (empty); PFT invalid; Compartments invalid; Layers forced.
- **Kind:** flux per day and layer. Daily only. The Units cell is empty, and the source gives no unit at the lines read.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_root_water_uptake[0][0]` onward, `MAX_SOI_LAY` values per day (filled from `soilenv.root_water_up[il]` at src/Cohort.cpp:642) | 4788 | 4788 | direct per month |

## Precipitation

These two are the model's own partition of precipitation as seen by the land surface. The driving-data versions, `DRIVINGRAINFALL` and `DRIVINGSNOWFALL`, are on [ref_structure_fire_driving.md](ref_structure_fire_driving.md).

### RAINFALL

- **Row of `config/output_spec.csv`:** `RAINFALL`, "Total rainfall"; units `mm`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:374, 730). The daily value is set from the climate's daily rain (src/EnvData.cpp:864).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->m_a2l.rnfl` | 4336 | 4339 | buffered |
| yearly | `cohort.edall->y_a2l.rnfl` | 4345 | 4348 | buffered |

### SNOWFALL

- **Row of `config/output_spec.csv`:** `SNOWFALL`, "Total snowfall"; units `mm`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/EnvData.cpp:375, 731). The daily value is set from the climate's daily snow (src/EnvData.cpp:865).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->m_a2l.snfl` | 4877 | 4880 | buffered |
| yearly | `cohort.edall->y_a2l.snfl` | 4886 | 4889 | buffered |

## Snow

### SWE

- **Row of `config/output_spec.csv`:** `SWE`, "Snow water equivalent"; units `kg/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean. The monthly value adds each snow layer's `d_snws.swe[i]/dinm` on each day that has snow layers (src/EnvData.cpp:422-428); the yearly value adds `m_snws.swesum/12` (src/EnvData.cpp:770).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_swesum[id]` (filled from `d_snws.swesum` at src/Cohort.cpp:634) | 5622-5623 | 5627 | year-buffered |
| monthly | `cohort.edall->m_snws.swesum` | 5633 | 5636 | buffered |
| yearly | `cohort.edall->y_snws.swesum` | 5642 | 5645 | buffered |

### SNOWTHICK

- **Row of `config/output_spec.csv`:** `SNOWTHICK`, "Snow pack thickness"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, live, for the monthly and yearly files: the sum of `dz` over the snow layers at the top of the layer stack when the writer runs (4997-5002; the comment at 4996 says "This calculated value is for monthly and yearly"). So the monthly value is the snow depth on the last day of the month and the yearly value the snow depth at the end of December. It is not a mean.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_snowthick[id]` (filled from `d_snws.snowthick` at src/Cohort.cpp:635) | 5006-5007 | 5011 | year-buffered |
| monthly | sum of `currL->dz` while `currL->isSnow`, from `cohort.ground.toplayer` | 4997-5002, 5017 | 5020 | buffered |
| yearly | the same sum | 4997-5002, 5026 | 5029 | buffered |

### SNOWLAYERDZ

- **Row of `config/output_spec.csv`:** `SNOWLAYERDZ`, "Snow pack thickness by layer"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, live. Walks the snow layers from `cohort.ground.toplayer` and stores each layer's `dz` at array index `currL->indl-1` (4908-4912).
- The array has `MAX_SNW_LAY` = 6 entries (4906; include/layerconst.h:4) and the write passes that count (4918, 4926), while the file's `layer` dimension has 22 entries (src/ModelData.cpp:561). Positions 0 to 5 of the layer axis are snow layers; the rest stay at the fill value.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `currL->dz` of each snow layer | 4908-4915 | 4918 | buffered |
| yearly | the same | 4908-4912, 4923 | 4926 | buffered |

### SNOWLAYERTEMP

- **Row of `config/output_spec.csv`:** `SNOWLAYERTEMP`, "Snow temperature by layer"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, live, as `SNOWLAYERDZ`, with each layer's `tem` (4946-4950). The same six-of-22 layout applies (4956, 4964).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `currL->tem` of each snow layer | 4946-4953 | 4956 | buffered |
| yearly | the same | 4946-4950, 4961 | 4964 | buffered |

### SNOWSTART

- **Row of `config/output_spec.csv`:** `SNOWSTART`, "Day of year of first snow fall"; units `DOY`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a day of year, set once a year. Assigned `doy - 6` on the day the count of consecutive days with snow reaches 7, in the second half of the year (`doy > 182`) (src/EnvData.cpp:431, 446-449). Reset to the missing value -9999 at the start of each year (src/EnvData.cpp:140). The description's "first snow fall" is therefore the first day of the first seven-day run of snow cover after mid-year.
- The block does not test the time step (4982); it writes one value at index `year`.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.edall->y_snws.snowstart` | 4982 | 4982 | direct |

### SNOWEND

- **Row of `config/output_spec.csv`:** `SNOWEND`, "Day of year of last snow fall"; units `DOY`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a day of year, set once a year. Assigned `doy - 6` on the day the count of consecutive days without snow reaches 7, in the first half of the year (`doy < 182`) (src/EnvData.cpp:435-436, 452-455). Reset to -9999 at the start of each year (src/EnvData.cpp:143).
- The block does not test the time step (4861).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.edall->y_snws.snowend` | 4861 | 4861 | direct |

## Water table

### WATERTAB

- **Row of `config/output_spec.csv`:** `WATERTAB`, "Water table depth below surface"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (src/EnvData.cpp:472, 789).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_watertab[id]` (filled from `d_sois.watertab` at src/EnvData.cpp:701) | 6797-6798 | 6802 | year-buffered |
| monthly | `cohort.edall->m_sois.watertab` | 6808 | 6810 | buffered |
| yearly | `cohort.edall->y_sois.watertab` | 6816 | 6818 | buffered |

## Soil water content

### VWCLAYER

- **Row of `config/output_spec.csv`:** `VWCLAYER`, "Volumetric water (ice and liquid) content by layer"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, mean (src/EnvData.cpp:542, 796).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->m_soid.vwc[il]` | 6662 | 6667 | buffered |
| yearly | `cohort.edall->y_soid.vwc[il]` | 6673 | 6678 | buffered |

### LWCLAYER

- **Row of `config/output_spec.csv`:** `LWCLAYER`, "Liquid water content by layer"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, mean (src/EnvData.cpp:543, 797).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->m_soid.lwc[i]` | 3266 | 3271 | buffered |
| yearly | `cohort.edall->y_soid.lwc[i]` | 3277 | 3282 | buffered |

### IWCLAYER

- **Row of `config/output_spec.csv`:** `IWCLAYER`, "Ice water content by layer"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, mean (src/EnvData.cpp:544, 798).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->m_soid.iwc[0]` onward, `MAX_SOI_LAY` values | 2760 | 2760 | direct |
| yearly | `cohort.edall->y_soid.iwc[0]` onward | 2763 | 2763 | direct |

### The horizon means: VWCSHLW, VWCDEEP, VWCMINEA, VWCMINEB, VWCMINEC

Each day the model forms a thickness-weighted mean of the layer water content over the layers of a horizon, $\sum_l \theta_l\,dz_l / H$, where $H$ is the horizon thickness: fibric layers (type 1), humic layers (type 2), and the three mineral zones A, B, C, which are mineral layers 0 to 2, 3 to 6 and 7 to 14 counted from the top (src/EnvData.cpp:496-537; `MINEZONE`, include/layerconst.h:15). The monthly value is the mean of the daily ones and the yearly value the mean of the monthly ones.

### VWCSHLW

- **Row of `config/output_spec.csv`:** `VWCSHLW`, "Volumetric water (ice and liquid) content in fibric horizon"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:498; month 558; year 809).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_vwcshlw[0]` onward (filled at src/EnvData.cpp:685) | 6772 | direct per month |
| monthly | `cohort.edall->m_soid.vwcshlw` | 6776 | direct |
| yearly | `cohort.edall->y_soid.vwcshlw` | 6780 | direct |

### VWCDEEP

- **Row of `config/output_spec.csv`:** `VWCDEEP`, "Volumetric water (ice and liquid) content in amorphous (humic) horizon"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:503; month 559; year 810).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_vwcdeep[0]` onward (filled at src/EnvData.cpp:686) | 6636 | direct per month |
| monthly | `cohort.edall->m_soid.vwcdeep` | 6640 | direct |
| yearly | `cohort.edall->y_soid.vwcdeep` | 6644 | direct |

### VWCMINEA

- **Row of `config/output_spec.csv`:** `VWCMINEA`, "Volumetric water (ice and liquid) content in mineral zone A"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:509-510; month 560; year 811).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_vwcminea[0]` onward (filled at src/EnvData.cpp:687) | 6697 | direct per month |
| monthly | `cohort.edall->m_soid.vwcminea` | 6701 | direct |
| yearly | `cohort.edall->y_soid.vwcminea` | 6705 | direct |

### VWCMINEB

- **Row of `config/output_spec.csv`:** `VWCMINEB`, "Volumetric water (ice and liquid) content in mineral zone B"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:518-519; month 561; year 812).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_vwcmineb[0]` onward (filled at src/EnvData.cpp:688) | 6722 | direct per month |
| monthly | `cohort.edall->m_soid.vwcmineb` | 6726 | direct |
| yearly | `cohort.edall->y_soid.vwcmineb` | 6730 | direct |

### VWCMINEC

- **Row of `config/output_spec.csv`:** `VWCMINEC`, "Volumetric water (ice and liquid) content in mineral zone C"; units `m3/m3`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:527-528; month 562; year 813).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_vwcminec[0]` onward (filled at src/EnvData.cpp:689) | 6747 | direct per month |
| monthly | `cohort.edall->m_soid.vwcminec` | 6751 | direct |
| yearly | `cohort.edall->y_soid.vwcminec` | 6755 | direct |

### Water content at a depth: VWC30CM, VWC100CM, VWC200CM, VWC300CM

All four call `EnvData::getVWCAtDepthFromArray(depth)` with the depth in metres (src/EnvData.cpp:926-933). The function reads the monthly-mean array `m_soid.vwc` (src/EnvData.cpp:940), takes each layer's value as located at the layer's middle, and interpolates linearly between the middles of the two layers that bracket the depth (src/EnvData.cpp:945-965). The monthly and yearly branches call it identically, so **the yearly value is the December monthly mean, not an annual mean**. The comparisons are strict (`>` and `<`), and the function returns its initial value `UIN_D` = 0.0 (src/EnvData.cpp:935; include/errorcode.h:41) when the depth falls exactly on a layer top, middle or bottom, or below the layers tested.

**The units cell of all four is `g/m2`**, but the quantity is volumetric water content as in the other `VWC*` variables, whose units are `m3/m3`.

### VWC30CM

- **Row of `config/output_spec.csv`:** `VWC30CM`, "Volumetric water (ice and liquid) at 30cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 0.3 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getVWCAtDepthFromArray(0.3)` | 6493 | 6497 | buffered |
| yearly | the same call | 6504 | 6508 | buffered |

### VWC100CM

- **Row of `config/output_spec.csv`:** `VWC100CM`, "Volumetric water (ice and liquid) at 100cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 1.0 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getVWCAtDepthFromArray(1.0)` | 6530 | 6534 | buffered |
| yearly | the same call | 6541 | 6545 | buffered |

### VWC200CM

- **Row of `config/output_spec.csv`:** `VWC200CM`, "Volumetric water (ice and liquid) at 200cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 2.0 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getVWCAtDepthFromArray(2.0)` | 6566 | 6570 | buffered |
| yearly | the same call | 6577 | 6581 | buffered |

### VWC300CM

- **Row of `config/output_spec.csv`:** `VWC300CM`, "Volumetric water (ice and liquid) at 300cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 3.0 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getVWCAtDepthFromArray(3.0)` | 6602 | 6606 | buffered |
| yearly | the same call | 6613 | 6617 | buffered |

## Hydraulic conductivity

The horizon values are thickness-weighted means of the layer conductivity `d_soid.hcond[il]`, formed as for water content (src/EnvData.cpp:496-537).

### HKLAYER

> **The six hydraulic conductivity outputs (`HKLAYER`, `HKSHLW`, `HKDEEP`, `HKMINEA`, `HKMINEB`, `HKMINEC`) are never filled with a computed value at this commit.** They are written from a layer member that is set to the missing value in the layer's constructor (src/Layer.cpp:55) and assigned nowhere else; the daily array copies it unchanged (src/Soil_Env.cpp:1205), and the horizon outputs are thickness-weighted means of that array. The soil hydrology page, `07_soil_physics_and_environment/soil_hydrology.md`, records the same.

- **Row of `config/output_spec.csv`:** `HKLAYER`, "Hydraulic conductivity by layer"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, mean (src/EnvData.cpp:549, 803).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| monthly | `cohort.edall->m_soid.hcond[0]` onward, `MAX_SOI_LAY` values | 2337 | direct |
| yearly | `cohort.edall->y_soid.hcond[0]` onward | 2341 | direct |

### HKSHLW

- **Row of `config/output_spec.csv`:** `HKSHLW`, "Hydraulic conductivity in fibric horizon"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:501; month 573; year 824).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_hkshlw[0]` onward (filled at src/EnvData.cpp:695) | 2434 | direct per month |
| monthly | `cohort.edall->m_soid.hkshlw` | 2438 | direct |
| yearly | `cohort.edall->y_soid.hkshlw` | 2442 | direct |

### HKDEEP

- **Row of `config/output_spec.csv`:** `HKDEEP`, "Hydraulic conductivity in amorphous (humic) horizon"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:506; month 574; year 825).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_hkdeep[0]` onward (filled at src/EnvData.cpp:696) | 2312 | direct per month |
| monthly | `cohort.edall->m_soid.hkdeep` | 2316 | direct |
| yearly | `cohort.edall->y_soid.hkdeep` | 2320 | direct |

### HKMINEA

- **Row of `config/output_spec.csv`:** `HKMINEA`, "Hydraulic conductivity for mineral zone A"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:515-516; month 575; year 826).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_hkminea[0]` onward (filled at src/EnvData.cpp:697) | 2359 | direct per month |
| monthly | `cohort.edall->m_soid.hkminea` | 2363 | direct |
| yearly | `cohort.edall->y_soid.hkminea` | 2367 | direct |

### HKMINEB

- **Row of `config/output_spec.csv`:** `HKMINEB`, "Hydraulic conductivity for mineral zone B"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:524-525; month 576; year 827).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_hkmineb[0]` onward (filled at src/EnvData.cpp:698) | 2384 | direct per month |
| monthly | `cohort.edall->m_soid.hkmineb` | 2388 | direct |
| yearly | `cohort.edall->y_soid.hkmineb` | 2392 | direct |

### HKMINEC

- **Row of `config/output_spec.csv`:** `HKMINEC`, "Hydraulic conductivity for mineral zone C"; units `mm/day`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:533-534; month 577; year 828).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_hkminec[0]` onward (filled at src/EnvData.cpp:699) | 2409 | direct per month |
| monthly | `cohort.edall->m_soid.hkminec` | 2413 | direct |
| yearly | `cohort.edall->y_soid.hkminec` | 2417 | direct |
