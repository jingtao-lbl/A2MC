**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Reference for the 20 thermal and permafrost output variables of `config/output_spec.csv`: active layer depth, permafrost flag, freezing and thawing fronts, soil temperature and thermal conductivity by layer, by horizon and at fixed depths, with the model variable and the line of `src/Runner.cpp` each is written from.
**Last verified:** 2026-11-19

# Reference: thermal state and permafrost

## How to read an entry

Each entry starts with the row of `config/output_spec.csv`, copied by a script from the file. A switch cell is shown as `(empty)` (available, off), `invalid` (not supported) or `forced` (always on); see [output_system.md](output_system.md), section 2.

Line numbers are of `src/Runner.cpp` unless a file is named. `cohort.edall` is the environmental data of the whole pixel and `cohort.ground` the live layer stack. `d_`, `m_`, `y_` are the daily, monthly and yearly copies of a model variable.

**Kind.** Most variables here are "state, mean": the monthly value is the mean of the daily values (each day adds `d/dinm`, src/EnvData.cpp:464-577) and the yearly value is the mean of the twelve monthly values (each month adds `m/12`, src/EnvData.cpp:779-828). The exceptions are stated in the entry.

**Daily style.** "Year-buffered" branches push each month's days and write 365 values at the end of the year. "Direct per month" branches write `dinm` values each month starting at `day_timestep = year*365`; as the code reads, each month's block starts at the first day of the year and overwrites the previous month's (src/Runner.cpp:1091-1096; [output_system.md](output_system.md), section 5.3). Daily files of the direct-per-month variables are unverified.

## Permafrost

### ALD

- **Row of `config/output_spec.csv`:** `ALD`, "Soil active layer depth"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** the yearly maximum of the monthly active layer depth, where the soil is permafrost. At the start of the year `y_soid.ald` is set to the missing value (src/EnvData.cpp:199). At the end of each month, if `y_soid.permafrost == 1`, it is raised to `m_soid.ald` when that is larger; otherwise it is set to the total soil thickness `cd->m_soil.totthick` (src/EnvData.cpp:833-842). The monthly `m_soid.ald` is formed the same way from the daily value (src/EnvData.cpp:597-607), under the comment "monthly 'ald' is for permafrost ONLY, but daily 'ald' for both seasonal and permafrost".
- **Consequence:** in a pixel that is not permafrost, `ALD` is the thickness of the soil column, not a thaw depth.
- The block does not test the time step (1163); it is buffered and written at the yearly index.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.edall->y_soid.ald` | 1163 | 1169 | buffered |

### PERMAFROST

- **Row of `config/output_spec.csv`:** `PERMAFROST`, "Soil continuously frozen for two or more years 1:true 0:false"; units `(none)`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a flag, the December value: `y_soid.permafrost = m_soid.permafrost` at the end of every month (src/EnvData.cpp:830), so the yearly file holds the last month's. The monthly flag is 1 when the count `monthsfrozen` has reached 24; on any day whose `d_soid.permafrost` is 0 the monthly flag and the count are reset to 0, otherwise the count grows by `1/dinm` per day (src/EnvData.cpp:580-592).
- The block does not test the time step (4080).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.edall->y_soid.permafrost` | 4080 | 4080 | direct |

### FRONTSDEPTH

- **Row of `config/output_spec.csv`:** `FRONTSDEPTH`, "Freezing and thawing front depths"; units `mm`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** state. Monthly and yearly values are read live from `cohort.ground.frntz` (declared at include/Ground.h:86, filled at src/Ground.cpp:2241) when the writer runs: the fronts at the end of the month or of December. The source notes "This uses the summary structs, but might be more accurate if the deque of fronts was checked directly" (2110-2111).
- **The second axis is a front number, not a soil layer.** Every branch calls `output_nc_4dim` with a count of `MAX_NUM_FNT` = 10 (include/layerconst.h:28).
- **Finding on dimensions.** The Layers cell is empty, not `forced`, and the block does not test `curr_spec.layer`. If the Layers cell is left empty the file's variable has three dimensions (src/ModelData.cpp:497-502) while the writer passes four-element start and count arrays (src/Runner.cpp:1004-1014); if it is set, the `layer` dimension has 22 entries (src/ModelData.cpp:561) of which the first 10 are written. This wiki did not run the model; set the Layers cell when enabling this variable and check the result.
- The description says the unit is `mm`. The source lines read do not state the unit of `frntz`; the state it mirrors is commented "depth from ground surface" (include/states.h:221).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_frontsdepth[0][0]` onward (filled from `d_sois.frontsz[fid]` at src/EnvData.cpp:713) | 2114 | direct per month |
| monthly | `cohort.ground.frntz[0]` onward | 2118 | direct |
| yearly | `cohort.ground.frntz[0]` onward | 2122 | direct |

### FRONTSTYPE

- **Row of `config/output_spec.csv`:** `FRONTSTYPE`, "1:freezing -1:thawing"; units `(none)`; data type `int`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** state, as `FRONTSDEPTH`, with the same second axis and the same dimension finding. The values are 1 for a freezing front and -1 for a thawing front (include/states.h:220), as the description says.

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_frontstype[0][0]` onward (filled from `d_sois.frontstype[fid]` at src/EnvData.cpp:714) | 2141 | direct per month |
| monthly | `cohort.ground.frnttype[0]` onward (filled at src/Ground.cpp:2242) | 2145 | direct |
| yearly | `cohort.ground.frnttype[0]` onward | 2149 | direct |

## Soil temperature

### TLAYER

- **Row of `config/output_spec.csv`:** `TLAYER`, "Temperature by layer"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, mean (src/EnvData.cpp:467, 784).
- The Daily cell is `invalid`, but the block has a daily branch.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.edall->daily_tlayer[id][il]` (filled from `d_sois.ts[il]` at src/EnvData.cpp:709) | 5837-5841 | 5844 | year-buffered |
| monthly | `cohort.edall->m_sois.ts[il]` | 5852 | 5857 | buffered |
| yearly | `cohort.edall->y_sois.ts[il]` | 5864 | 5869 | buffered |

### The horizon means: TSHLW, TDEEP, TMINEA, TMINEB, TMINEC

Each day the model forms a thickness-weighted mean of the layer temperature over the layers of a horizon, $\sum_l T_l\,dz_l / H$, where $H$ is the horizon thickness: fibric layers (type 1), humic layers (type 2), and the three mineral zones A, B, C, which are mineral layers 0 to 2, 3 to 6 and 7 to 14 counted from the top (src/EnvData.cpp:496-537; `MINEZONE`, include/layerconst.h:15; the comment at include/layerconst.h:17 gives the depths "minea - 0~0.3m, mineb - 0.3~1.0m, minec - 1m~").

### TSHLW

- **Row of `config/output_spec.csv`:** `TSHLW`, "Temperature in the fibric horizon"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:499; month 563; year 814).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tshlw[0]` onward (filled at src/EnvData.cpp:680) | 6046 | direct per month |
| monthly | `cohort.edall->m_soid.tshlw` | 6050 | direct |
| yearly | `cohort.edall->y_soid.tshlw` | 6054 | direct |

### TDEEP

- **Row of `config/output_spec.csv`:** `TDEEP`, "Temperature in amorphous (humic) horizon"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:504; month 564; year 815).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tdeep[0]` onward (filled at src/EnvData.cpp:681) | 5810 | direct per month |
| monthly | `cohort.edall->m_soid.tdeep` | 5814 | direct |
| yearly | `cohort.edall->y_soid.tdeep` | 5818 | direct |

### TMINEA

- **Row of `config/output_spec.csv`:** `TMINEA`, "Temperature of mineral zone A"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:511-512; month 565; year 816).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tminea[0]` onward (filled at src/EnvData.cpp:682) | 5888 | direct per month |
| monthly | `cohort.edall->m_soid.tminea` | 5892 | direct |
| yearly | `cohort.edall->y_soid.tminea` | 5896 | direct |

### TMINEB

- **Row of `config/output_spec.csv`:** `TMINEB`, "Temperature of mineral zone B"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:520-521; month 566; year 817).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tmineb[0]` onward (filled at src/EnvData.cpp:683) | 5913 | direct per month |
| monthly | `cohort.edall->m_soid.tmineb` | 5917 | direct |
| yearly | `cohort.edall->y_soid.tmineb` | 5921 | direct |

### TMINEC

- **Row of `config/output_spec.csv`:** `TMINEC`, "Temperature of mineral zone C"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:529-530; month 567; year 818).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tminec[0]` onward (filled at src/EnvData.cpp:684) | 5938 | direct per month |
| monthly | `cohort.edall->m_soid.tminec` | 5942 | direct |
| yearly | `cohort.edall->y_soid.tminec` | 5946 | direct |

### Temperature at a depth: TSOIL30CM, TSOIL100CM, TSOIL200CM, TSOIL300CM

All four call `EnvData::getTempAtDepthFromArray(depth)` with the depth in metres (src/EnvData.cpp:881-888). The function reads the monthly-mean array `m_sois.ts` (src/EnvData.cpp:895), takes each layer's temperature as located at the layer's middle ("Assumes that the layer temperature is at the middle of the layer", src/EnvData.cpp:894), and interpolates linearly between the middles of the two layers that bracket the depth (src/EnvData.cpp:900-920). The function's own comment explains the choice of arrays: "This ensures that the values used are the ones that have been averaged for the month" (src/EnvData.cpp:883-884).

The monthly and yearly branches call it identically, so **the yearly value is the December monthly mean, not an annual mean**. A user who wants the annual mean temperature at a depth must request the monthly file and average it.

The comparisons are strict (`>` and `<`), and the function returns its initial value `UIN_D` = 0.0 (src/EnvData.cpp:890; include/errorcode.h:41) when the depth falls exactly on a layer top, middle or bottom, or below the layers tested. A value of exactly 0.0 in these files can therefore mean "no bracketing layers found" as well as zero degrees.

### TSOIL30CM

- **Row of `config/output_spec.csv`:** `TSOIL30CM`, "Soil temperature at 30cm"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 0.3 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getTempAtDepthFromArray(0.3)` | 6073 | 6077 | buffered |
| yearly | the same call | 6084 | 6088 | buffered |

### TSOIL100CM

- **Row of `config/output_spec.csv`:** `TSOIL100CM`, "Soil temperature at 100cm"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 1.0 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getTempAtDepthFromArray(1.0)` | 6110 | 6114 | buffered |
| yearly | the same call | 6121 | 6125 | buffered |

### TSOIL200CM

- **Row of `config/output_spec.csv`:** `TSOIL200CM`, "Soil temperature at 200cm"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 2.0 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getTempAtDepthFromArray(2.0)` | 6146 | 6150 | buffered |
| yearly | the same call | 6157 | 6161 | buffered |

### TSOIL300CM

- **Row of `config/output_spec.csv`:** `TSOIL300CM`, "Soil temperature at 300cm"; units `degree_C`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, monthly mean interpolated to 3.0 m.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.edall->getTempAtDepthFromArray(3.0)` | 6182 | 6186 | buffered |
| yearly | the same call | 6193 | 6197 | buffered |

## Thermal conductivity

The horizon values are thickness-weighted means of the layer conductivity `d_soid.tcond[il]`, formed as for temperature (src/EnvData.cpp:496-537).

### TCLAYER

- **Row of `config/output_spec.csv`:** `TCLAYER`, "Thermal conductivity by layer"; units `W/m/K`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, mean (src/EnvData.cpp:548, 802).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| monthly | `cohort.edall->m_soid.tcond[0]` onward, `MAX_SOI_LAY` values | 5689 | direct |
| yearly | `cohort.edall->y_soid.tcond[0]` onward | 5693 | direct |

### TCSHLW

- **Row of `config/output_spec.csv`:** `TCSHLW`, "Thermal conductivity of the fibric horizon"; units `W/m/K`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:500; month 568; year 819).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tcshlw[0]` onward (filled at src/EnvData.cpp:690) | 5785 | direct per month |
| monthly | `cohort.edall->m_soid.tcshlw` | 5789 | direct |
| yearly | `cohort.edall->y_soid.tcshlw` | 5793 | direct |

### TCDEEP

- **Row of `config/output_spec.csv`:** `TCDEEP`, "Thermal conductivity of amorphous (humic) horizon"; units `W/m/K`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:505; month 569; year 820).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tcdeep[0]` onward (filled at src/EnvData.cpp:691) | 5664 | direct per month |
| monthly | `cohort.edall->m_soid.tcdeep` | 5668 | direct |
| yearly | `cohort.edall->y_soid.tcdeep` | 5672 | direct |

### TCMINEA

- **Row of `config/output_spec.csv`:** `TCMINEA`, "Thermal conductivity of mineral zone A"; units `W/m/K`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:513-514; month 570; year 821).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tcminea[0]` onward (filled at src/EnvData.cpp:692) | 5710 | direct per month |
| monthly | `cohort.edall->m_soid.tcminea` | 5714 | direct |
| yearly | `cohort.edall->y_soid.tcminea` | 5718 | direct |

### TCMINEB

- **Row of `config/output_spec.csv`:** `TCMINEB`, "Thermal conductivity of mineral zone B"; units `W/m/K`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:522-523; month 571; year 822).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tcmineb[0]` onward (filled at src/EnvData.cpp:693) | 5735 | direct per month |
| monthly | `cohort.edall->m_soid.tcmineb` | 5739 | direct |
| yearly | `cohort.edall->y_soid.tcmineb` | 5743 | direct |

### TCMINEC

- **Row of `config/output_spec.csv`:** `TCMINEC`, "Thermal conductivity of mineral zone C"; units `W/m/K`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, mean (daily value src/EnvData.cpp:531-532; month 572; year 823).

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.edall->daily_tcminec[0]` onward (filled at src/EnvData.cpp:694) | 5760 | direct per month |
| monthly | `cohort.edall->m_soid.tcminec` | 5764 | direct |
| yearly | `cohort.edall->y_soid.tcminec` | 5768 | direct |

## Summary of what "yearly" means on this page

| Variable | Yearly value | Evidence |
|---|---|---|
| `ALD` | maximum of the monthly values if permafrost, else the soil column thickness | src/EnvData.cpp:833-842 |
| `PERMAFROST` | the December flag | src/EnvData.cpp:830 |
| `FRONTSDEPTH`, `FRONTSTYPE` | the fronts present when the writer runs after December | src/Runner.cpp:2122, 2149 |
| `TLAYER`, the five `T` horizon means, `TCLAYER`, the five `TC` horizon means | mean of twelve monthly means | src/EnvData.cpp:784, 802, 814-823 |
| `TSOIL30CM` to `TSOIL300CM` | the December monthly mean | src/EnvData.cpp:895; src/Runner.cpp:6084 |
