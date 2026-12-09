**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Each input file of a run (climate, CO2, vegetation, drainage, soil texture, topography, fire, run mask), the NetCDF variables read from it and the code that reads it; how monthly climate is turned into daily driving data for each run stage.
**Last verified:** 2026-11-19

# Driving data and inputs

All gridded inputs are NetCDF files named in the `IO` block of the configuration file (see [config_file_reference.md](config_file_reference.md)). Apart from the run mask, every input is read one pixel at a time: when the `Cohort` object of a pixel is constructed, it opens each file and extracts the values at that pixel's `(y, x)` position (src/Cohort.cpp:34-98). Nothing is held for the whole grid except the run mask.

The readers live in the `temutil` namespace in `src/TEMUtilityFunctions.cpp`. They address the grid by the dimension names `Y` and `X`, and time series by the dimension name `time` (src/TEMUtilityFunctions.cpp:548, src/TEMUtilityFunctions.cpp:558-561). An input file whose dimensions are named differently cannot be read by this code.

## 1. Summary of the inputs

| Input | Configuration key | NetCDF variables read | Reader | Read when |
|---|---|---|---|---|
| Run mask | `IO.runmask_file` | `run` | `read_run_mask` (src/TEMUtilityFunctions.cpp:263) | Once, in `main()` (src/TEM.cpp:224), and once more by the output estimator (src/OutputEstimate.cpp:32) |
| Historic climate | `IO.hist_climate_file` | `tair`, `vapor_press`, `precip`, `nirr`, `time`, `lat`, `lon` | `Climate::load_from_file` (src/Climate.cpp:388) | Pixel construction (src/Cohort.cpp:70) |
| Projected climate | `IO.proj_climate_file` | The same variables | `Climate::load_proj_climate` (src/Climate.cpp:515) | Start of the scenario stage (src/TEM.cpp:909) |
| CO2 | `IO.co2_file` | `co2` | `get_timeseries` (src/TEMUtilityFunctions.cpp:612) | Pixel construction (src/Climate.cpp:385) |
| Projected CO2 | `IO.proj_co2_file` | `co2` | `Climate::load_proj_co2` (src/Climate.cpp:520) | Start of the scenario stage (src/TEM.cpp:910) |
| Vegetation | `IO.veg_class_file` | `veg_class`; the grid-mapping variable | `get_veg_class` (src/TEMUtilityFunctions.cpp:857) | Pixel construction, unless `--force-cmt` is used (src/Cohort.cpp:47-51) |
| Drainage | `IO.drainage_file` | `drainage_class` | `get_drainage_class` (src/TEMUtilityFunctions.cpp:894) | Pixel construction (src/Cohort.cpp:52) |
| Topography | `IO.topo_file` | `slope`, `aspect`, `elevation` | `get_scalar<double>` (src/TEMUtilityFunctions.cpp:448) | Pixel construction (src/Cohort.cpp:53-55) |
| Soil texture | `IO.soil_texture_file` | `pct_sand`, `pct_silt`, `pct_clay` | `MineralInfo` constructor (src/MineralInfo.cpp:9) | Pixel construction (src/Cohort.cpp:78) |
| Fire return interval | `IO.fri_fire_file` | `fri`, `fri_severity`, `fri_jday_of_burn`, `fri_area_of_burn` | `WildFire` constructor (src/WildFire.cpp:46-49) | Pixel construction (src/Cohort.cpp:84) |
| Historic explicit fire | `IO.hist_exp_fire_file` | `exp_burn_mask`, `exp_fire_severity`, `exp_jday_of_burn`, `exp_area_of_burn` | `WildFire` constructor (src/WildFire.cpp:55-58) | Pixel construction (src/Cohort.cpp:85) |
| Projected explicit fire | `IO.proj_exp_fire_file` | The same four variables | `WildFire::load_projected_explicit_data` (src/WildFire.cpp:70-75) | Start of the scenario stage (src/TEM.cpp:911) |

Because the files are opened per pixel inside a loop that OpenMP runs in parallel, the reads are wrapped in a named critical section, `#pragma omp critical(load_input)` (src/Climate.cpp:382, src/Climate.cpp:394, src/WildFire.cpp:43, src/WildFire.cpp:52, src/MineralInfo.cpp:11, src/TEMUtilityFunctions.cpp:740, src/TEMUtilityFunctions.cpp:862).

## 2. The run mask

`temutil::read_run_mask()` opens the file, takes the lengths of dimensions `Y` and `X`, allocates a two-dimensional integer vector of that size and fills it by reading variable `run` one row at a time with `nc_get_vara_int` (src/TEMUtilityFunctions.cpp:273-310). The grid size of the whole run is taken from this array (src/TEM.cpp:227-228); the status file, the restart files and the output files are all created with these two sizes (src/TEM.cpp:324, src/TEM.cpp:345, src/TEM.cpp:352).

In the pixel loop the value is converted to `bool` (src/TEM.cpp:470), so zero means skip and any non-zero value means run. A skipped pixel gets status code 0 (src/TEM.cpp:521). The estimator counts the non-zero cells the same way (src/OutputEstimate.cpp:44-45).

The code does not compare the size of the run mask with the sizes of the other input files. Each reader simply indexes its own file at the `(y, x)` it is given.

## 3. Pixel attributes read at construction

The `Cohort` constructor reads, in this order (src/Cohort.cpp:40-85):

1. **Latitude and longitude** from the historic climate file: variables `lat` and `lon` at `(y, x)`, read as floats (src/Cohort.cpp:40, src/TEMUtilityFunctions.cpp:752-760).
2. **Community type.** If `force_cmt` is zero or more it is used directly; otherwise variable `veg_class` at `(y, x)` is read as an integer from the vegetation file (src/Cohort.cpp:47-51, src/TEMUtilityFunctions.cpp:879-885). The community type selects the block of each parameter file (src/Cohort.cpp:58).
3. **Drainage class**: variable `drainage_class` at `(y, x)`, an integer (src/Cohort.cpp:52, src/TEMUtilityFunctions.cpp:912).
4. **Topography**: variables `slope`, `aspect` and `elevation`, read as doubles into `cd.cell_slope`, `cd.cell_aspect` and `cd.cell_elevation` (src/Cohort.cpp:53-55). The three values are passed on to the fire object (src/Cohort.cpp:84-85). Their units are not stated at these lines.
5. **Climate and CO2** (section 4).
6. **Soil texture**: variables `pct_sand`, `pct_silt` and `pct_clay`, read as floats; the single value of each is assigned to every mineral layer, `MAX_MIN_LAY` of them (src/MineralInfo.cpp:16-24). The texture input has no depth dimension in this reader: one value per pixel is used for the whole mineral profile.
7. **Fire** (section 8).

The generic scalar reader `get_scalar` looks up the variable by name and reads one value at `start = (y, x)` (src/TEMUtilityFunctions.cpp:448-475).

The vegetation file has a second use that does not depend on the pixel: when output files are created, the grid-mapping variable is located in it and copied into every output file (src/ModelData.cpp:654-678).

## 4. Loading the climate

### 4.1 What is read

The `Climate` constructor takes the climate file name, the CO2 file name and the pixel position (src/Climate.cpp:377). It calls `load_from_file()` and then reads the CO2 series (src/Climate.cpp:379-385).

`load_from_file()` reads four complete time series for the pixel, as floats (src/Climate.cpp:402-405):

| Member | NetCDF variable | Meaning as used in the code |
|---|---|---|
| `tair` | `tair` | Air temperature. Treated as degrees Celsius: the saturation vapour pressure comment says "t in [deg C]" (src/Climate.cpp:39), and the rain and snow split tests `t > 0.0` (src/Climate.cpp:98). |
| `vapo` | `vapor_press` | Vapour pressure. Subtracted from the saturation vapour pressure, which the code computes in pascals (src/Climate.cpp:24-31, src/Climate.cpp:46). The unit of the input variable is not stated in the reading code. |
| `prec` | `precip` | Monthly precipitation. The daily disaggregation comment says "comvert mm to cm, then to in." (src/Climate.cpp:180). |
| `nirr` | `nirr` | Incoming radiation at the surface. Compared with the top-of-atmosphere radiation `girr`, which the code computes in W/m^2 (src/Climate.cpp:108, src/Climate.cpp:64-67). |

The series are monthly: the code indexes them as `iy*12 + im` (src/Climate.cpp:544, src/Climate.cpp:716) and asserts that the length is a multiple of 12 (src/Climate.cpp:532). The time-series reader reads the whole `time` dimension at one `(y, x)` (src/TEMUtilityFunctions.cpp:565-574) and supports variables stored as `NC_INT`, `NC_INT64` or `NC_FLOAT`; for any other stored type it warns and returns an empty vector (src/TEMUtilityFunctions.cpp:588-606).

If the file does not exist the code logs at severity `fatal` but does not stop there (src/Climate.cpp:390-392). If the four series differ in length it logs a warning: "Very little bounds checking done, not sure what will happen." (src/Climate.cpp:418-425).

### 4.2 The calendar years of the file

Two integers are derived from the file's `time` variable (src/Climate.cpp:407-408):

- `tseries_start_year`: the first four-digit number found in the `units` attribute of `time`, for example the 2016 in "days since 2016-1-1 0:0:0" (src/TEMUtilityFunctions.cpp:658-682).
- `tseries_end_year`: the start year plus the last value of `time` divided by 365, rounded up (src/TEMUtilityFunctions.cpp:709-728, include/timeconst.h:4). The reader's comment states its assumptions: "input files have complete years" and "time units are 'days since...'" (src/TEMUtilityFunctions.cpp:686-687).

These two years are used only to place the baseline averaging window (section 5.1). They are replaced when the projected file is loaded (include/Climate.h:19-22).

### 4.3 Derived monthly variables

Three more monthly series are computed at load time.

**Top-of-atmosphere radiation `girr`.** Twelve values, one per month of the year, with no year dimension (src/Climate.cpp:428). Each is `calculate_girr(latitude, month)` (src/Climate.cpp:436-440), a sum over the days of the month and the 24 hours of the day of the solar constant times the sine of the solar elevation, averaged over the month and converted to W/m^2 (src/Climate.cpp:120-167). The latitude is read from the climate file being loaded (src/Climate.cpp:436).

**Cloudiness `cld`.** For every month of the series, from the ratio of surface to top-of-atmosphere radiation (src/Climate.cpp:445-448, src/Climate.cpp:58-76):

$$\text{cld} = \begin{cases} 0 & \text{if } \text{nirr} \ge 0.76\,\text{girr} \\ 100\left(1 - \dfrac{\text{nirr}/\text{girr} - 0.251}{0.509}\right) & \text{otherwise} \end{cases}$$

capped at 100. The result is a percentage.

**Photosynthetically active radiation `par`.** For every month of the series (src/Climate.cpp:452-454, src/Climate.cpp:79-90):

$$\text{par} = \text{nirr}\left(0.2\,\frac{\text{cld}}{100} + 0.45\right)$$

in W/m^2 (src/Climate.cpp:81).

### 4.4 The CO2 series

CO2 is "not spatially explicit" (src/Climate.cpp:381): one value per year for the whole domain. `temutil::get_timeseries(filename, "co2")` reads variable `co2` along a dimension named `year` (src/TEMUtilityFunctions.cpp:612-642). The series is indexed by the stage's year index, not by calendar year (src/Climate.cpp:669, src/Climate.cpp:683). The unit of the variable is not stated in the reading code.

## 5. Preparing climate for each stage

Daily driving data are built one year at a time by `Climate::prepare_daily_driving_data(iy, stage)` (src/Climate.cpp:662-749), called at the top of every simulated year by `Runner::run_years()` (src/Runner.cpp:64-77). The function has two branches, chosen by searching the stage string: if it contains `pre` or `eq` the averaged climate is used; otherwise the year `iy` of the loaded series is used (src/Climate.cpp:664-665, src/Climate.cpp:679).

| Stage | Stage string | `iy` passed | Monthly values used | CO2 used |
|---|---|---|---|---|
| Pre-run | `pre-run` | Year index (unused for climate) | Baseline averages `avgX_tair`, `avgX_vapo`, `avgX_nirr`, `avgX_prec` | `co2.at(0)` |
| Equilibrium | `eq-run` | Year index (unused for climate) | Baseline averages | `co2.at(0)` |
| Spin-up | `sp-run` | Year index modulo 30 | Years 0 to 29 of the historic series, cycling | `co2.at(iy % 30)` |
| Transient | `tr-run` | Year index | Year `iy` of the historic series | `co2.at(iy)` |
| Scenario | `sc-run` | Year index | Year `iy` of the projected series | `co2.at(iy)` of the projected CO2 |

Sources: src/Runner.cpp:64-77, src/Climate.cpp:664-693.

### 5.1 Pre-run and equilibrium: the baseline average

Immediately after the climate is loaded, the `Cohort` constructor copies `baseline_start` and `baseline_end` from the configuration into the `Climate` object and calls `prep_avg_climate()` (src/Cohort.cpp:72-75).

`prep_avg_climate()` first checks the window. If either year lies outside `tseries_start_year` to `tseries_end_year`, or if the end is before the start, it logs at severity `fatal` and calls `exit(EXIT_FAILURE)` (src/Climate.cpp:489-505). This ends the whole program from inside the construction of one pixel.

It then computes four twelve-value vectors with `avg_over()` (src/Climate.cpp:507-510). For each calendar month $m$, with $s$ the start year, $e$ the end year and $y_0$ the first year of the file (src/Climate.cpp:527-551):

$$\overline{x}_m = \frac{1}{e - s} \sum_{y = s}^{e - 1} x_{12\,(y - y_0) + m}$$

The loop runs over `start_idx <= iy < end_idx` (src/Climate.cpp:543) and divides by `end_yr - start_yr` (src/Climate.cpp:527, src/Climate.cpp:551). The end year itself is not included. With the shipped values 1901 and 1931 (config/config.js:128-129) the average covers the 30 years 1901 to 1930. Equal start and end years give a window length of zero and a division by zero at src/Climate.cpp:551; the validity check above rejects only an end year smaller than the start (src/Climate.cpp:500).

In these two stages every simulated year gets the same daily climate. CO2 is constant at the first value of the series: "Constant co2! Always use the first year in the input data, and use it for all days!" (src/Climate.cpp:667-669).

One variable is not averaged. Daily photosynthetically active radiation is interpolated from `eq_range(par)` (src/Climate.cpp:677), and `eq_range()` takes the first twelve elements of the vector it is given (src/Climate.cpp:615). So in the pre-run and equilibrium stages `par_d` comes from the first year of the loaded series, while temperature, vapour pressure and radiation come from the baseline average. The source carries a note in the loader on this point: "the derived variables should probably be based off the avgX containers" (src/Climate.cpp:468-470).

The comment in the header says the baseline keys do not reach the spin-up stage: "SP repeated climate is not currently affected by these" (include/Climate.h:14-16).

### 5.2 Spin-up: thirty years repeated

For the spin-up stage `run_years()` passes `iy % 30`, under the comment "FIX - 30 should not be hardcoded" (src/Runner.cpp:69-72). The climate function then takes the non-averaged branch and reads year `iy % 30` of the historic series (src/Climate.cpp:687-692). Spin-up year 0 uses the first year of the file, year 29 the thirtieth, year 30 the first again.

The same modulus applies to CO2, because the function receives the already reduced index: `co2_d = co2.at(iy)` (src/Climate.cpp:683). During spin-up CO2 therefore cycles through the first 30 values of the CO2 file; it is not held constant as in equilibrium.

The 30 years are the first 30 of the file, whatever `baseline_start` is. A declared but commented-out set of "repetitive climate" containers shows an earlier design (include/Climate.h:42-46).

### 5.3 Transient: the historic series

`iy` is the year index within the stage, starting at 0 (src/TEM.cpp:853, src/Runner.cpp:74-77). Transient year `iy` reads months `iy*12` to `iy*12+11` of the historic series and element `iy` of the CO2 series. There is no calendar-year alignment in this code: transient year 0 is the first year of both files, so the climate file and the CO2 file must start in the same year for the two to correspond. The CO2 access, which comes first, uses the bounds-checked `.at()` (src/Climate.cpp:683), which throws when the index is past the end; such an exception is caught in the pixel loop and recorded as a failed pixel (src/TEM.cpp:502-514). The twelve monthly values of temperature, vapour pressure and radiation are copied with unchecked pointer arithmetic, `&data[curr_jan]` to `&data[curr_jan+12]` (src/Climate.cpp:643), so a climate file shorter than the stage is not guaranteed to produce an exception there.

### 5.4 Scenario: the projected series

At the start of the scenario stage three calls replace the historic data (src/TEM.cpp:909-911):

- `load_proj_climate()` calls `load_from_file()` on the projected file (src/Climate.cpp:515-519). This overwrites `tair`, `vapo`, `prec`, `nirr`, the two series years, and recomputes `girr`, `cld` and `par` (src/Climate.cpp:402-454). The baseline averages are not recomputed, since `prep_avg_climate()` is not called here.
- `load_proj_co2()` overwrites `co2` with variable `co2` of the projected CO2 file (src/Climate.cpp:520-523).
- `load_proj_explicit_fire()` overwrites the explicit fire series (section 8).

Scenario year 0 is the first year of the projected files. The source marks this replacement with "Loading projected data instead of historic. FIX?" (src/TEM.cpp:908).

### 5.5 The first call, before any stage

`advance_model()` calls `prepare_daily_driving_data(0, "eq")` once before the stage blocks, with the comment "seg fault w/o preparing climate...so prepare year zero" (src/TEM.cpp:619-621). This fills the daily containers from the baseline average so that the initialization that follows has data to read.

## 6. From monthly to daily

### 6.1 Linear interpolation

Temperature, vapour pressure, surface radiation, photosynthetically active radiation and top-of-atmosphere radiation are interpolated to days by `monthly2daily()` (src/Climate.cpp:563-604). It takes 14 monthly values, the previous December, the twelve months, and the following January (src/Climate.cpp:575), places them at mid-month day positions (src/Climate.cpp:569-571), and interpolates linearly between consecutive positions with `temutil::resample` at a step of one day (src/Climate.cpp:585-591). It then trims the ends: `daily_container.begin()+16` to `daily_container.end()-14` (src/Climate.cpp:601).

The function does not account for leap years (src/Climate.cpp:562). The developers' own note on it: "mostly works, but returns a container that has 366 elements, even on non-leap years. Also when plotting, there appears to be a slight discontinutiy in the interpolation from month to month" (src/Climate.cpp:598-600).

The 14 values come from one of two helpers.

- `eq_range(data)`, used for the averaged climate and for `girr` in every stage: December of the same twelve values as the "previous" December, the twelve values, and January of the same twelve as the "next" January (src/Climate.cpp:608-621). The year wraps onto itself.
- `interpolation_range(data, year)`, used for spin-up, transient and scenario (src/Climate.cpp:627-654). With `curr_jan = year*12`:
  - previous December is `data.at(curr_jan-1)`, or element 11 when `year` is 0 (src/Climate.cpp:635-640);
  - the twelve months are `data[curr_jan]` to `data[curr_jan+11]` (src/Climate.cpp:643);
  - the last value is `data.at(curr_jan)` when this is the last year of the data, and otherwise `data.at(curr_jan+13)` (src/Climate.cpp:646-651).

The comment on the last case says "Copy in next Jan" (src/Climate.cpp:645). The next January is at index `curr_jan+12`; index `curr_jan+13` is the February after it. The code uses `curr_jan+13`. In the last-year case the value used is this year's January.

During spin-up, `interpolation_range` is called with the reduced year index, so at spin-up year 29 the "next" value comes from year 30 of the file (if the file has more than 30 years) rather than wrapping to year 0, and at spin-up year 30 (index 0) the "previous December" is December of year 0 (src/Climate.cpp:635-637).

After interpolation, negative values of daily `nirr` and `girr` are set to zero, with the explanation that the interpolation "'overshoots' when the slope is negative, and can result in negative values" (src/Climate.cpp:701-705, src/TEMUtilityFunctions.cpp:58-60).

### 6.2 Precipitation

Precipitation is not interpolated. For each month, `calculate_daily_prec(month, temperature, precipitation)` distributes the monthly total over a number of rain days (src/Climate.cpp:708-721). The function is "based on the code provided Qianlai on Feb. 19, 2007" (src/Climate.cpp:173). It converts the monthly total to inches, picks a number of storm events of three kinds from nine cases by monthly amount and temperature (src/Climate.cpp:194-283), places them at regular spacing through the month (src/Climate.cpp:304-340), and divides the monthly total among the event days in proportion to event duration (src/Climate.cpp:357-365). If no event day is found the month's daily values stay zero (src/Climate.cpp:357-358).

The monthly temperature and precipitation it is given are the baseline averages in the pre-run and equilibrium stages and the values of month `iy*12 + i` otherwise (src/Climate.cpp:711-718). The daily vector is built by appending the twelve months, each with `DINM` days (src/Climate.cpp:357, src/Climate.cpp:720), so it has 365 elements.

### 6.3 Rain and snow

Each day's precipitation is assigned entirely to rain or entirely to snow by the daily air temperature: rain if the temperature is above zero, snow otherwise (src/Climate.cpp:96-106, src/Climate.cpp:725-731). The source names this "Willmott's assumption" (src/Climate.cpp:94).

### 6.4 Vapour pressure deficit and daily cloudiness

Saturation vapour pressure is computed from daily temperature $T$ (src/Climate.cpp:44-55, src/Climate.cpp:733-734), in pascals:

$$e_s = \begin{cases} 611.2\,\exp\!\left(\dfrac{17.63\,T}{243.12 + T}\right) & T > 0 \\[2ex] 611.2\,\exp\!\left(\dfrac{17.27\,T}{272.62 + T}\right) & T \le 0 \end{cases}$$

The comment above the function quotes the reference formulas with the coefficients 17.62 over water and 22.46 over ice (src/Climate.cpp:36-42). The code uses 17.63 and 17.27 (src/Climate.cpp:49, src/Climate.cpp:51). The code's values are the ones in effect.

Vapour pressure deficit is the saturation value minus the daily vapour pressure, with negative results set to zero (src/Climate.cpp:24-32, src/Climate.cpp:736-737). Daily cloudiness is recomputed from the daily `girr` and `nirr` with the same function as the monthly one (src/Climate.cpp:739-740).

### 6.5 The daily containers

| Container | Source | Line |
|---|---|---|
| `co2_d` | One value for the whole year | src/Climate.cpp:669, src/Climate.cpp:683 |
| `tair_d`, `vapo_d`, `nirr_d`, `par_d` | Interpolated | src/Climate.cpp:672-677, src/Climate.cpp:687-692 |
| `girr_d` | Interpolated from the twelve `girr` values, in every stage | src/Climate.cpp:699 |
| `prec_d` | Disaggregated per month | src/Climate.cpp:708-721 |
| `rain_d`, `snow_d` | Split of `prec_d` by `tair_d` | src/Climate.cpp:725-731 |
| `svp_d`, `vpd_d` | From `tair_d` and `vapo_d` | src/Climate.cpp:733-737 |
| `cld_d` | From `girr_d` and `nirr_d` | src/Climate.cpp:739-740 |

The header also declares `rhoa_d`, `dersvp_d` and `abshd_d` (include/Climate.h:67-71); this function does not fill them, and the source notes "THESE MAY NEVER BE USED??" (src/Climate.cpp:742-745). The header declares several member functions that have no definition in `src/Climate.cpp`: `prepare_eq_daily_driving_data`, `split_precip`, `rpt_years` and `interpolate_daily` (include/Climate.h:75, include/Climate.h:90, include/Climate.h:93, include/Climate.h:95).

In calibration mode the daily drivers of each year are written out for inspection (src/Runner.cpp:82).

## 7. Time conventions

- A year has 365 days and February has 28: `DINY = 365` and the `DINM` table (include/timeconst.h:4, include/timeconst.h:6). There is no leap year anywhere in the driving data preparation.
- The year index `iy` handed to the processes is always the index within the current stage, starting at 0 (src/Runner.cpp:59). Calendar years appear only in the baseline window and in the time coordinate copied into transient and scenario output files.
- The yearly time coordinate written to transient and scenario output files is $365 \cdot i$, "assumes attribute calendar:'365_day'" (src/ModelData.cpp:699-702), with the units attribute copied from the climate file (src/ModelData.cpp:594, src/ModelData.cpp:615).

## 8. Fire inputs

Two kinds of fire input are read at pixel construction by the `WildFire` constructor (src/WildFire.cpp:38-62).

**Fire return interval file**, four integer scalars at `(y, x)` (src/WildFire.cpp:46-49):

| Member | Variable | Use seen in the code |
|---|---|---|
| `fri` | `fri` | The interval in years between fires (src/WildFire.cpp:152) |
| `fri_severity` | `fri_severity` | Index into the fire parameters (src/WildFire.cpp:512) |
| `fri_jday_of_burn` | `fri_jday_of_burn` | Day of year, converted to the month of the fire (src/WildFire.cpp:153) |
| `fri_area_of_burn` | `fri_area_of_burn` | Tested in the rule that sets the variable `folb` for a fire derived from the return interval (src/WildFire.cpp:565-571) |

**Explicit fire file**, four time series at `(y, x)` (src/WildFire.cpp:55-58):

| Member | Variable | Type read |
|---|---|---|
| `exp_burn_mask` | `exp_burn_mask` | int |
| `exp_fire_severity` | `exp_fire_severity` | int |
| `exp_jday_of_burn` | `exp_jday_of_burn` | int |
| `exp_area_of_burn` | `exp_area_of_burn` | 64-bit int |

The explicit series are indexed by the stage's year index: `exp_burn_mask[yr]` (src/WildFire.cpp:164). They are yearly series read along the `time` dimension by the generic time-series reader (src/TEMUtilityFunctions.cpp:548).

Which input decides ignition depends on the stage string, tested by exact comparison in `WildFire::should_ignite()` (src/WildFire.cpp:139-177):

| Stage string | Rule | Line |
|---|---|---|
| `pre-run`, `eq-run`, `sp-run` | Ignite when `yr % fri == 0` and `yr > 0`, in the month that contains `fri_jday_of_burn` | src/WildFire.cpp:147-157 |
| `tr-run`, `sc-run` | Ignite when `exp_burn_mask[yr] == 1`, in the month that contains `exp_jday_of_burn[yr]` | src/WildFire.cpp:159-169 |
| anything else | Warn "Unknown stage!" and do not ignite | src/WildFire.cpp:170-172 |

None of this runs unless the disturbance switch `dsb` of the stage is on (src/Cohort.cpp:403-405), and the shipped configuration has it off in every stage (config/config.js:71, config/config.js:81, config/config.js:91, config/config.js:101, config/config.js:111). The fire files are opened and read at pixel construction whether or not the switch is on (src/Cohort.cpp:84-85). The stage blocks for transient and scenario log a reminder at severity `warn`: "MAKE SURE YOUR FIRE INPUTS ARE SETUP CORRECTLY!" (src/TEM.cpp:850, src/TEM.cpp:913).

At the start of the scenario stage the four explicit series are replaced from the projected explicit fire file (src/WildFire.cpp:70-75). The fire return interval values are not reloaded.

Two functions in the utilities, `get_fire_years` and `get_fire_sizes`, are unfinished drafts that return placeholder vectors (src/TEMUtilityFunctions.cpp:794-852); they are not the path described above.

## 9. Inputs that are not NetCDF

- **Parameters**: the directory `IO.parameter_dir`, read by `CohortLookup` for the pixel's community type (src/Cohort.cpp:58). Documented in the parameters topic.
- **Output specification**: the CSV file `IO.output_spec_file`, read when output files are created (src/ModelData.cpp:302). See [config_file_reference.md](config_file_reference.md).
- **Restart file**: `IO.restart_from`, a NetCDF file of model state rather than a driver, read at the start of the spin-up, transient or scenario stage (src/TEM.cpp:779, src/TEM.cpp:838, src/TEM.cpp:898). See [program_flow_and_run_stages.md](program_flow_and_run_stages.md).

## 10. What to check in a set of input files

These follow from the readers above.

- All gridded files use dimensions named `Y` and `X`; time series use `time`; the CO2 files use `year` (src/TEMUtilityFunctions.cpp:548, src/TEMUtilityFunctions.cpp:558-561, src/TEMUtilityFunctions.cpp:627).
- The climate files carry `lat` and `lon` on the grid (src/TEMUtilityFunctions.cpp:752-753) and a `time` variable whose `units` attribute contains the start year as the first four-digit number (src/TEMUtilityFunctions.cpp:670-674).
- The climate series are monthly, complete years, at least 30 years long if a spin-up is run (src/Runner.cpp:71), and cover the baseline window (src/Climate.cpp:489-498).
- The CO2 series starts in the same year as the climate series it is used with, since both are indexed by the same year index (src/Climate.cpp:683, src/Climate.cpp:716).
- The transient and scenario lengths given on the command line do not exceed the number of years in the historic and projected files; the code does not check this before the run.
- Time-series variables are stored as int, 64-bit int or float (src/TEMUtilityFunctions.cpp:588-606).
