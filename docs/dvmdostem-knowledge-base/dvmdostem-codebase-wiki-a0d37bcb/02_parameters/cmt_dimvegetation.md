**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_dimvegetation.txt` (which plant types are present and of what kind, leaf area and phenology parameters, the fine-root depth distribution, and the initial and static leaf area index), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-19

# cmt_dimvegetation.txt: vegetation structure, phenology, roots and leaf area

## 1. What this file is

`cmt_dimvegetation.txt` defines the plant functional types of a community: which of the ten columns are in use, whether each is woody, deciduous, perennial or non-vascular, how leaf carbon converts to leaf area and to cover, the coefficients of two growth indices, how fine roots are distributed with depth, and the leaf area index at the start and, optionally, for every month. It is read by `CohortLookup::assignVegDimension`, which expects **40 data lines** per community type (src/CohortLookup.cpp:192-194). All 40 are per-plant-type lines of 10 values, read with `pfll2data_pft`: 17 single calls, a loop of `MAX_ROT_LAY` = 10 root lines, one call, and a loop of `MINY` = 12 monthly lines (src/CohortLookup.cpp:198-224; constants at include/layerconst.h:30 and include/timeconst.h:5).

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_dimvegetation.txt:522-563. The line of plant-type names at parameters/cmt_dimvegetation.txt:523 is a comment and is not read by the model.

**This file is parsed twice.** Besides `CohortLookup`, the `Vegetation` constructor parses the same block with the same 40-line expectation (src/Vegetation.cpp:52-54), reads the first line (the cover fraction) into `vegdimpar.cov`, skips four lines, reads seven, then reads `vegdimpar.cov` again from the correct line, then `m1` to `m4` (src/Vegetation.cpp:61-78). Its values are superseded when `Vegetation::initializeParameter` copies the same members from `CohortLookup` (src/Vegetation.cpp:103-120). Section 9 of `parameter_file_format_and_reader.md` gives the detail.

**Label consistency across community types.** The name before the colon is identical in all 37 community-type blocks at 39 of the 40 positions. The exception is the fifth data line: community type 20 writes `nonvasculartype` (parameters/cmt_dimvegetation.txt:528), community type 13 writes `nonvascular` (parameters/cmt_dimvegetation.txt:399), and community types 14, 15, 75, 76, 82, 90, 92 and 93 write `nonvascular type` with a space (parameters/cmt_dimvegetation.txt:442, 485, 1345, 1388, 1431, 1474, 1517, 1561). The model reads none of these labels, so the three spellings behave identically, but a tool that matches labels as text must accept all three.

## 2. Summary table

All lines are per plant type (10 values). Four members are `int` (include/CohortLookup.h:62-66); the rest are `double`.

| # | File line (CMT20) | Label in file | `CohortLookup` member | Read at | First use |
|---|---|---|---|---|---|
| 1 | 524 | `vegfrac` | `vegcov[]` | src/CohortLookup.cpp:198 | src/Vegetation.cpp:106, 134-135 |
| 2 | 525 | `ifwoody` | `ifwoody[]` (int) | src/CohortLookup.cpp:199 | `cd->m_veg.ifwoody`, src/Vegetation.cpp:136 |
| 3 | 526 | `ifdeciwoody` | `ifdeciwoody[]` (int) | src/CohortLookup.cpp:200 | `cd->m_veg.ifdeciwoody`, src/Vegetation.cpp:137 |
| 4 | 527 | `ifperenial` | `ifperenial[]` (int) | src/CohortLookup.cpp:201 | `cd->m_veg.ifperenial`, src/Vegetation.cpp:138 |
| 5 | 528 | `nonvasculartype` | `nonvascular[]` (int) | src/CohortLookup.cpp:202 | `cd->m_veg.nonvascular`, src/Vegetation.cpp:139 |
| 6 | 529 | `sla` | `sla[]` | src/CohortLookup.cpp:203 | `vegdimpar.sla`, src/Vegetation.cpp:107 |
| 7 | 530 | `klai` | `klai[]` | src/CohortLookup.cpp:204 | `vegdimpar.klai`, src/Vegetation.cpp:108 |
| 8 | 531 | `minleaf` | `minleaf[]` | src/CohortLookup.cpp:205 | `vegdimpar.minleaf`, src/Vegetation.cpp:109 |
| 9 | 532 | `aleaf` | `aleaf[]` | src/CohortLookup.cpp:206 | `vegdimpar.aleaf`, src/Vegetation.cpp:110 |
| 10 | 533 | `bleaf` | `bleaf[]` | src/CohortLookup.cpp:207 | `vegdimpar.bleaf`, src/Vegetation.cpp:111 |
| 11 | 534 | `cleaf` | `cleaf[]` | src/CohortLookup.cpp:208 | `vegdimpar.cleaf`, src/Vegetation.cpp:112 |
| 12 | 535 | `kfoliage` | `kfoliage[]` | src/CohortLookup.cpp:209 | `vegdimpar.kfoliage`, src/Vegetation.cpp:113 |
| 13 | 536 | `cov` | `cov[]` | src/CohortLookup.cpp:210 | `vegdimpar.cov`, src/Vegetation.cpp:114 |
| 14 | 537 | `m1` | `m1[]` | src/CohortLookup.cpp:211 | `vegdimpar.m1`, src/Vegetation.cpp:115 |
| 15 | 538 | `m2` | `m2[]` | src/CohortLookup.cpp:212 | `vegdimpar.m2`, src/Vegetation.cpp:116 |
| 16 | 539 | `m3` | `m3[]` | src/CohortLookup.cpp:213 | `vegdimpar.m3`, src/Vegetation.cpp:117 |
| 17 | 540 | `m4` | `m4[]` | src/CohortLookup.cpp:214 | `vegdimpar.m4`, src/Vegetation.cpp:118 |
| 18 to 27 | 541 to 550 | `frprod[0]` to `frprod[9]` | `frootfrac[0][]` to `frootfrac[9][]` | src/CohortLookup.cpp:216-218 | `cd->m_veg.frootfrac`, src/Vegetation.cpp:153-155 |
| 28 | 551 | `initial_lai` | `initial_lai[]` | src/CohortLookup.cpp:220 | `cd->m_veg.lai`, src/Vegetation.cpp:151 |
| 29 to 40 | 552 to 563 | `static_lai[0]` to `static_lai[11]` | `static_lai[0][]` to `static_lai[11][]` | src/CohortLookup.cpp:222-224 | src/Vegetation.cpp:241, 503 |

The members are declared at include/CohortLookup.h:54-72 and 160-171. Note that the header declares `sla` and `klai` before `vegcov`; the file order, which is what matters, is the order of this table.

## 3. Which plant types exist, and of what kind

### 3.1 `vegfrac` (line 524): label differs from the member

- **Read into:** `vegcov[]` (src/CohortLookup.cpp:198). The file label is `vegfrac`; the member, and the name used everywhere else in the code, is `vegcov`.
- **Units:** a dimensionless fraction. The file says "vegetation coverage on land - 0 indicates that PFT doesn't exist" (parameters/cmt_dimvegetation.txt:524); the header says "actual veg. covered fraction", and that it differs from the foliage cover `fpc` (include/CohortLookup.h:58-60).
- **Used as the switch that turns a plant type on.** Parameters are copied into `vegdimpar` only for a plant type with `vegcov > 0.0` (src/Vegetation.cpp:106), and the state of a plant type is initialized only under the same test (src/Vegetation.cpp:134). The initialized cover is `cd->m_veg.vegcov[i]` (src/Vegetation.cpp:135), and the per-plant-type loops of the cohort test that copy (for example src/Cohort.cpp:718). It is also the test for whether a moss layer is created at start-up, for any plant type (src/Ground.cpp:394-397).
- **The value does not stay fixed.** `updateVegcov` raises `cd->m_veg.vegcov` to the foliage cover $1 - e^{-klai \cdot LAI}$ whenever that is larger (src/Vegetation.cpp:296-302). In community type 20 the seven plant types in use all have 1.00 (parameters/cmt_dimvegetation.txt:524), so the file value acts as on or off.

### 3.2 `ifwoody` (line 525): read, carried, but not used in any equation

- **Read into:** `ifwoody[]`, an `int` (src/CohortLookup.cpp:199), then `cd->m_veg.ifwoody` (src/Vegetation.cpp:136, 305).
- **Units:** a flag; "woody plants (1) or not (0)" (parameters/cmt_dimvegetation.txt:525, include/CohortLookup.h:62).
- **Used:** it is passed to `getFfoliage` (src/Vegetation.cpp:340), but the test on it inside that function is commented out (src/Vegetation.cpp:468) together with the woody branch (src/Vegetation.cpp:475-483). The only other references store it in and restore it from restart data (src/Cohort.cpp:1400, src/Vegetation.cpp:171). It is forced to 0 for a non-vascular plant type at initialization (src/Vegetation.cpp:141-142). **The flag has no effect on the simulated fluxes at this commit.**

### 3.3 `ifdeciwoody` (line 526): read, carried, but not used in any equation

- **Read into:** `ifdeciwoody[]`, an `int` (src/CohortLookup.cpp:200), then `cd->m_veg.ifdeciwoody` (src/Vegetation.cpp:137, 306).
- **Units:** a flag; "deciduous woodland (1) or not (0)" (parameters/cmt_dimvegetation.txt:526).
- **Used:** its one use in process code, forcing the leaf litterfall fraction to 1.0 for deciduous woody plants (src/Vegetation_Bgc.cpp:260-265), is inside a block comment that runs from src/Vegetation_Bgc.cpp:252 to 283. Otherwise it is only written to and read from restart data (src/Cohort.cpp:1401, src/Vegetation.cpp:172). **The flag has no effect at this commit.** In community type 20 it is 0 in every column (parameters/cmt_dimvegetation.txt:526).

### 3.4 `ifperenial` (line 527)

- **Read into:** `ifperenial[]`, an `int` (src/CohortLookup.cpp:201), then `cd->m_veg.ifperenial` (src/Vegetation.cpp:138, 307).
- **Units:** a flag; "perenial (1) or not (0)" (parameters/cmt_dimvegetation.txt:527).
- **Used:** in `getFfoliage`. A plant type that is not perennial gets a foliage index of 1.0; a perennial one gets the biomass-dependent function of section 5.1 (src/Vegetation.cpp:469-474).
- **Overridden for non-vascular plant types, inconsistently.** At initialization the flag is forced to 0 whenever `nonvascular > 0` (src/Vegetation.cpp:141-145). `updateVegcov` later copies the file value back without that reset (src/Vegetation.cpp:304-308). In community type 20 the moss and lichen columns are written as perennial (parameters/cmt_dimvegetation.txt:527-528), so which value applies depends on whether `updateVegcov` has run; the call sequence belongs to the vegetation topic.

### 3.5 `nonvasculartype` (line 528): label differs from the member

- **Read into:** `nonvascular[]`, an `int` (src/CohortLookup.cpp:202), then `cd->m_veg.nonvascular` (src/Vegetation.cpp:139, 308). The label has three spellings across community types (section 1).
- **Units:** a category code: "vascular (0), sphagnum (1), feathermoss (2), lichen (3)" (parameters/cmt_dimvegetation.txt:528, include/CohortLookup.h:66-67).
- **Used:** only the distinction between zero and non-zero matters in most places. Nitrogen uptake takes the vascular formula for 0 and `nmax * ffoliage` otherwise (src/Vegetation_Bgc.cpp:495-511), and only vascular uptake is limited by soil available nitrogen (src/Vegetation_Bgc.cpp:519-536). Any non-zero value sets `cd->hasnonvascular` (src/Vegetation.cpp:147-149). The code value itself is used once, to set the ground's moss type when that is not already positive (src/Cohort.cpp:895-904).

## 4. Leaf area and cover

### 4.1 `sla` (line 529)

- **Read into:** `sla[]` (src/CohortLookup.cpp:203), then `vegdimpar.sla` (src/Vegetation.cpp:107).
- **Units:** square metres of leaf per gram of carbon; the file says "specific leaf area (m2/gC)" (parameters/cmt_dimvegetation.txt:529).
- **Used:** with dynamic leaf area, `lai = sla * leaf carbon` (src/Vegetation.cpp:243-244). In the other direction, the yearly maximum leaf carbon is the yearly maximum leaf area index divided by `sla` (src/Vegetation.cpp:368), and that maximum sets the leaf carbon demand that drives allocation (src/Vegetation_Bgc.cpp:230-234).

### 4.2 `klai` (line 530)

- **Read into:** `klai[]` (src/CohortLookup.cpp:204), then `vegdimpar.klai` (src/Vegetation.cpp:108).
- **Units:** dimensionless, per unit leaf area index. The file says "extinction coeff for conversion from lai to fpc" (parameters/cmt_dimvegetation.txt:530); the header says "a coefficient to convert LAI to FPC (foliage percentage coverage)" (include/CohortLookup.h:55-56).
- **Used:** foliar projected cover is $fpc = 1 - e^{-klai \cdot LAI}$ (src/Vegetation.cpp:263-264); if the covers of all plant types sum to more than one they are scaled down to sum to one (src/Vegetation.cpp:275-283). The same expression updates the vegetation cover (src/Vegetation.cpp:297-298).

## 5. Growth indices

### 5.1 `minleaf`, `aleaf`, `bleaf`, `cleaf` (lines 531 to 534)

- **Read into:** `minleaf[]`, `aleaf[]`, `bleaf[]`, `cleaf[]` (src/CohortLookup.cpp:205-208), then the same names in `vegdimpar` (src/Vegetation.cpp:109-112).
- **Units:** dimensionless; not stated in source. The file says "this and the following 4 parameters are for EET/PET controlled phenology - f(leaf)" (parameters/cmt_dimvegetation.txt:531), although only three lines follow before the next group begins (parameters/cmt_dimvegetation.txt:532-535). The header says "EET determined leaf phenology parameters" (include/CohortLookup.h:159-163).
- **Used:** `getUnnormleaf` computes $u = aleaf \cdot \frac{EET}{EET_{max,prev}} + bleaf \cdot u_{prev} + cleaf$, with the evapotranspiration ratio capped at one, and raises the result to `0.5 * minleaf` if below it (src/Vegetation.cpp:415-440). `getFleaf` normalizes $u$ by the previous maximum and bounds the phenology index between `minleaf` and 1.0 (src/Vegetation.cpp:444-461).

### 5.2 `kfoliage` and `cov` (lines 535 and 536)

- **Read into:** `kfoliage[]`, `cov[]` (src/CohortLookup.cpp:209-210), then `vegdimpar.kfoliage`, `vegdimpar.cov` (src/Vegetation.cpp:113-114).
- **Units:** not stated in source. The file says "this and the following 1 parameters are for non-woody plant's f(foliage)" (parameters/cmt_dimvegetation.txt:535); the header says "for non-woody plants" (include/CohortLookup.h:165-167).
- **Used:** for a perennial plant type, $ffoliage = \frac{1}{1 + kfoliage \cdot e^{cov \cdot vegc}}$ with `vegc` the plant type's total carbon (src/Vegetation.cpp:473, called at src/Vegetation.cpp:340-342). The index is not allowed to fall within a growth cycle: it is held at its running maximum (src/Vegetation.cpp:485-490).
- **Label and code disagree on scope.** The file and the header say these two are for non-woody plants. The code applies them to **every perennial plant type, woody or not**, because the woody test is commented out (src/Vegetation.cpp:468-474).
- **Do not confuse `cov` with cover.** `cov` is the exponent coefficient of this function. The cover fraction is the `vegfrac` line, member `vegcov`. The `Vegetation` constructor does briefly read the cover line into `vegdimpar.cov` before overwriting it (src/Vegetation.cpp:61, 74).

### 5.3 `m1`, `m2`, `m3`, `m4` (lines 537 to 540): read and copied, but not used

- **Read into:** `m1[]` to `m4[]` (src/CohortLookup.cpp:211-214), then `vegdimpar.m1` to `vegdimpar.m4` (src/Vegetation.cpp:115-118).
- **Units:** not stated in source. The file says "this and the following 3 parameters are for woody plant's f(foliage)" (parameters/cmt_dimvegetation.txt:537).
- **Used: nowhere.** The only code that reads them is the commented-out woody branch of `getFfoliage`, which would have computed $fcv = m3 \cdot vegc / (1 + m4 \cdot vegc)$ and $ffoliage = 1 / (1 + m1 \cdot e^{m2 \sqrt{fcv}})$, attributed to Zhuang et al., 2003 (src/Vegetation.cpp:475-483). **These four parameters do not affect the simulation at this commit.**

## 6. Fine roots

### 6.1 `frprod[0]` to `frprod[9]` (lines 541 to 550): label differs from the member

- **Read into:** `frootfrac[i][]` for `i` from 0 to 9, in a loop (src/CohortLookup.cpp:216-218). The file label is `frprod`; the member is `frootfrac`.
- **Units:** percent, per 10 cm layer. The file says "fine root allocation percentage vertically in soils (every 10 cm)" (parameters/cmt_dimvegetation.txt:541); the header says "percentage" (include/CohortLookup.h:71-72); the layer thickness of 0.1 m for each of the ten root layers is the constant `ROOTTHICK` (include/layerconst.h:31).
- **Used:** divided by 100 on the way into `cd->m_veg.frootfrac` (src/Vegetation.cpp:153-155). `updateFrootfrac` then normalizes the ten values of each present plant type by their sum (src/Vegetation.cpp:523-536), so a column that does not add to 100 is rescaled rather than rejected.
- **A defect in the all-zero case:** when the sum is not positive, the loop that zeroes the values starts at layer index 1, not 0 (src/Vegetation.cpp:537-541).
- **The mapping from these ten layers to the model's soil layers** is done elsewhere and belongs to the ground and soil topics; the per-soil-layer result, `cd->m_soil.frootfrac`, is what nitrogen uptake reads (src/Vegetation_Bgc.cpp:1033-1040).

| File line (CMT20) | Label | Member |
|---|---|---|
| 541 | `frprod[0]` | `frootfrac[0][]` |
| 542 | `frprod[1]` | `frootfrac[1][]` |
| 543 | `frprod[2]` | `frootfrac[2][]` |
| 544 | `frprod[3]` | `frootfrac[3][]` |
| 545 | `frprod[4]` | `frootfrac[4][]` |
| 546 | `frprod[5]` | `frootfrac[5][]` |
| 547 | `frprod[6]` | `frootfrac[6][]` |
| 548 | `frprod[7]` | `frootfrac[7][]` |
| 549 | `frprod[8]` | `frootfrac[8][]` |
| 550 | `frprod[9]` | `frootfrac[9][]` |

## 7. Leaf area index

### 7.1 `initial_lai` (line 551)

- **Read into:** `initial_lai[]` (src/CohortLookup.cpp:220).
- **Units:** leaf area index, dimensionless; the file says "starting value for Leaf Area Index" (parameters/cmt_dimvegetation.txt:551).
- **Used:** sets `cd->m_veg.lai` when the state is initialized (src/Vegetation.cpp:151), before the first call to `updateFpc` (src/Vegetation.cpp:159).

### 7.2 `static_lai[0]` to `static_lai[11]` (lines 552 to 563)

- **Read into:** `static_lai[im][]` for `im` from 0 to 11, in a loop (src/CohortLookup.cpp:222-224). The index is the month, 0 for the first month of the year.
- **Units:** leaf area index. The file says "monthly lai for a year, used for static input of LAI" (parameters/cmt_dimvegetation.txt:552); the header says "A year's worth of LAI values for use when dynamic LAI is turned off" (include/CohortLookup.h:69).
- **Used in two ways, and the second applies even with dynamic leaf area.**
  - When `update_LAI_from_vegc` is false, leaf area index is set to the month's value every month (src/Vegetation.cpp:240-241). That flag is the run configuration's `model_settings.dynamic_lai` when the stage's dynamic-LAI module is on, and false otherwise (src/Cohort.cpp:844-852, src/ModelData.cpp:119).
  - In every case, `getYearlyMaxLAI` takes the largest of the twelve values and multiplies it by the foliage index (src/Vegetation.cpp:496-511). The result divided by `sla` is the yearly maximum leaf carbon (src/Vegetation.cpp:368), which is the target that leaf allocation grows towards (src/Vegetation_Bgc.cpp:230-234). **So the largest of the twelve `static_lai` values of a plant type controls its leaf carbon ceiling in a dynamic-LAI run**; the other eleven matter only in a static-LAI run.
- A commented-out line shows the maximum was once scaled by the cover fraction (src/Vegetation.cpp:502).

| File line (CMT20) | Label | Member |
|---|---|---|
| 552 | `static_lai[0]` | `static_lai[0][]` |
| 553 | `static_lai[1]` | `static_lai[1][]` |
| 554 | `static_lai[2]` | `static_lai[2][]` |
| 555 | `static_lai[3]` | `static_lai[3][]` |
| 556 | `static_lai[4]` | `static_lai[4][]` |
| 557 | `static_lai[5]` | `static_lai[5][]` |
| 558 | `static_lai[6]` | `static_lai[6][]` |
| 559 | `static_lai[7]` | `static_lai[7][]` |
| 560 | `static_lai[8]` | `static_lai[8][]` |
| 561 | `static_lai[9]` | `static_lai[9][]` |
| 562 | `static_lai[10]` | `static_lai[10][]` |
| 563 | `static_lai[11]` | `static_lai[11][]` |

## 8. Findings for this file

1. **Six of the 40 lines are read but have no effect:** `m1`, `m2`, `m3`, `m4` (section 5.3), `ifwoody` (section 3.2) and `ifdeciwoody` (section 3.3). All six are still required by the 40-line count check.
2. **Three labels differ from their members:** `vegfrac` is `vegcov`, `nonvasculartype` is `nonvascular`, and `frprod[i]` is `frootfrac[i]`.
3. **One label is spelled three ways across community types:** the non-vascular line (section 1).
4. **`kfoliage` and `cov` are labelled as non-woody parameters but apply to every perennial plant type** (section 5.2).
5. **The `static_lai` maximum matters in dynamic-LAI runs** through the leaf carbon ceiling (section 7.2).
6. **The root percentages are normalized, not checked** (section 6.1), with a loop that skips layer 0 in the all-zero case (src/Vegetation.cpp:538).
7. **The file's own group comments miscount:** "this and the following 4 parameters" for a group of four in total (parameters/cmt_dimvegetation.txt:531-534).
8. **No range is enforced on any of the 40 values.**
9. **The file is parsed by two readers** (section 1), so a malformed block is reported by whichever runs first, which is `CohortLookup` (src/Cohort.cpp:58, 61).

## 9. Reading order, for anyone writing this file by program

The 40 data lines of a block must appear in exactly the order of the table in section 2 (src/CohortLookup.cpp:198-224), each with 10 numeric values: 17 single lines, 10 root lines from the shallowest 10 cm down, `initial_lai`, then 12 monthly lines. The four flag lines are read as integers (include/CohortLookup.h:62-66). A plant type is switched off by a cover fraction of 0 on the first line, but that file's checks still run on the column: its three `cpart` values in `cmt_bgcvegetation.txt` must sum to one or to zero whether or not the plant type is switched on (src/CohortLookup.cpp:371-379).
