**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_firepar.txt` (fire effects by severity class: vegetation combusted and killed, organic soil burned, the moisture limit on burning, and the retention of burned carbon and nitrogen), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-18

# cmt_firepar.txt: fire parameters

## 1. What this file is

`cmt_firepar.txt` says what a fire does to a community type. It has five severity classes (`NUM_FSEVR` = 5, include/cohortconst.h:15) and gives, for each class, the fraction of each plant type's vegetation that is combusted, the fraction that is killed, and the fraction of the organic soil that burns. Three more single values set the moisture limit on burning and the share of burned carbon and nitrogen that stays in the soil.

It is read by `CohortLookup::assignFirePar`, which expects **18 data lines** per community type (src/CohortLookup.cpp:492-494): 10 per-plant-type lines read in two loops of five, then 5 single-value lines read in a third loop of five, then 3 single-value lines (src/CohortLookup.cpp:498-512).

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_firepar.txt:258-277. The line of plant-type names at parameters/cmt_firepar.txt:259 is a comment and is not read by the model. That line also documents the layout of the trailing comment as `// name: units // description // comment // refs`; the units field is empty on every line of this block (parameters/cmt_firepar.txt:260-277).

**Label consistency across community types.** The name before the colon is identical at every one of the 18 positions in all 37 community-type blocks of the file.

All 18 members are copied into the `firpar` structure of `WildFire` by `WildFire::initializeParameter` (src/WildFire.cpp:99-113), which is called when a cohort is set up (src/Cohort.cpp:311).

## 2. Summary table

"PFT" means a per-plant-type line of 10 values; "1" means a single value. The array index is the file's severity number minus one.

| # | File line (CMT20) | Label in file | Form | `CohortLookup` member | Read at | Copied to |
|---|---|---|---|---|---|---|
| 1 | 260 | `fvcomb_sev1` | PFT | `fvcombust[0][]` | src/CohortLookup.cpp:498-500 | `firpar.fvcomb[0][]`, src/WildFire.cpp:102 |
| 2 | 261 | `fvcomb_sev2` | PFT | `fvcombust[1][]` | src/CohortLookup.cpp:498-500 | `firpar.fvcomb[1][]`, src/WildFire.cpp:102 |
| 3 | 262 | `fvcomb_sev3` | PFT | `fvcombust[2][]` | src/CohortLookup.cpp:498-500 | `firpar.fvcomb[2][]`, src/WildFire.cpp:102 |
| 4 | 263 | `fvcomb_sev4` | PFT | `fvcombust[3][]` | src/CohortLookup.cpp:498-500 | `firpar.fvcomb[3][]`, src/WildFire.cpp:102 |
| 5 | 264 | `fvcomb_sev5` | PFT | `fvcombust[4][]` | src/CohortLookup.cpp:498-500 | `firpar.fvcomb[4][]`, src/WildFire.cpp:102 |
| 6 | 265 | `fvdead_sev1` | PFT | `fvslash[0][]` | src/CohortLookup.cpp:502-504 | `firpar.fvdead[0][]`, src/WildFire.cpp:103 |
| 7 | 266 | `fvdead_sev2` | PFT | `fvslash[1][]` | src/CohortLookup.cpp:502-504 | `firpar.fvdead[1][]`, src/WildFire.cpp:103 |
| 8 | 267 | `fvdead_sev3` | PFT | `fvslash[2][]` | src/CohortLookup.cpp:502-504 | `firpar.fvdead[2][]`, src/WildFire.cpp:103 |
| 9 | 268 | `fvdead_sev4` | PFT | `fvslash[3][]` | src/CohortLookup.cpp:502-504 | `firpar.fvdead[3][]`, src/WildFire.cpp:103 |
| 10 | 269 | `fvdead_sev5` | PFT | `fvslash[4][]` | src/CohortLookup.cpp:502-504 | `firpar.fvdead[4][]`, src/WildFire.cpp:103 |
| 11 | 270 | `foslburn_sev1` | 1 | `foslburn[0]` | src/CohortLookup.cpp:506-508 | `firpar.foslburn[0]`, src/WildFire.cpp:106 |
| 12 | 271 | `foslburn_sev2` | 1 | `foslburn[1]` | src/CohortLookup.cpp:506-508 | `firpar.foslburn[1]`, src/WildFire.cpp:106 |
| 13 | 272 | `foslburn_sev3` | 1 | `foslburn[2]` | src/CohortLookup.cpp:506-508 | `firpar.foslburn[2]`, src/WildFire.cpp:106 |
| 14 | 273 | `foslburn_sev4` | 1 | `foslburn[3]` | src/CohortLookup.cpp:506-508 | `firpar.foslburn[3]`, src/WildFire.cpp:106 |
| 15 | 274 | `foslburn_sev5` | 1 | `foslburn[4]` | src/CohortLookup.cpp:506-508 | `firpar.foslburn[4]`, src/WildFire.cpp:106 |
| 16 | 275 | `vsmburn` | 1 | `vsmburn` | src/CohortLookup.cpp:510 | `firpar.vsmburn`, src/WildFire.cpp:109 |
| 17 | 276 | `r_retain_c` | 1 | `r_retain_c` | src/CohortLookup.cpp:511 | `firpar.r_retain_c`, src/WildFire.cpp:111 |
| 18 | 277 | `r_retain_n` | 1 | `r_retain_n` | src/CohortLookup.cpp:512 | `firpar.r_retain_n`, src/WildFire.cpp:112 |

The members are declared at include/CohortLookup.h:250-259.

## 3. How a severity class selects a line

The severity of a fire comes from the fire input files, either a single value for the fire-return-interval regime (`fri_severity`, src/WildFire.cpp:47) or a time series for the explicit regime (`exp_fire_severity`, src/WildFire.cpp:56, 73).

The two families of parameters turn that severity into an array index differently, and this is the main thing to know about this file:

- **Vegetation fractions subtract one.** The index is `max(severity - 1, 0)` (src/WildFire.cpp:512-513), and `firpar.fvcomb` and `firpar.fvdead` are read with it (src/WildFire.cpp:518-519, 524-525). An input severity of N reads the lines labelled `_sevN`. An input severity of 0 also reads the `_sev1` lines.
- **The organic soil fraction does not subtract one.** `firpar.foslburn` is indexed with the severity as read from the input, `firpar.foslburn[this->fri_severity]` and `firpar.foslburn[this->exp_fire_severity[year]]`, under the test `>= 0` (src/WildFire.cpp:566-567, 584-585). An input severity of N reads the line labelled `foslburn_sev(N+1)`.

So for the same fire the vegetation lines and the organic soil line are taken from labels one apart. **For one of the two families the label in the file disagrees with what the code does**, and the source itself gives two conflicting statements about which:

- One comment lists the severity categories as 0 to 4: "0 - no burning, 1 - low, 2 - moderate, 3 - high + low surface, 4 - high + high surface" (src/WildFire.cpp:502-507). Under that reading the `foslburn` index is the natural one (category 0 reads `foslburn_sev1`), and it is the vegetation index that is shifted: category 1, "low", reads the `_sev1` vegetation lines, and the `_sev5` vegetation lines are never read. The values of community type 20 fit this reading, in that every `_sev1` line is zero (parameters/cmt_firepar.txt:260, 265, 270), which is what "no burning" would be.
- The comment directly below says "The input file severities are 1-based, and must be converted to 0-based to look up the related parameter values" (src/WildFire.cpp:509-511). Under that reading the vegetation index is the natural one, the `foslburn_sev1` line is never read, and an input severity of 5 reads `firpar.foslburn[5]`, one element past the end of a five-element array (include/cohortconst.h:15).

Which reading holds depends on the values in the fire input files, which are outside this topic. The parameter reader itself is unambiguous: the Nth line of each family goes to array element N-1 (src/CohortLookup.cpp:498-508).

## 4. Per-plant-type lines

### 4.1 `fvcomb_sev1` to `fvcomb_sev5` (lines 260 to 264)

- **Form:** per plant type, 10 values each.
- **Read into:** `fvcombust[i][]` for `i` from 0 to 4, in a loop (src/CohortLookup.cpp:498-500), then `firpar.fvcomb[i][ip]` (src/WildFire.cpp:102). The label says `fvcomb`, the `CohortLookup` member is `fvcombust`, and the `WildFire` field is `fvcomb` again.
- **Units:** a dimensionless fraction. The file says "fraction of PFT vegetation combusted for severity N" (parameters/cmt_firepar.txt:260-264); the header says "fraction of burned above-ground veg." (include/CohortLookup.h:250).
- **Used:** the routine that sets the burn ratios for one plant type copies the selected value into `r_burn2ag_cn` (src/WildFire.cpp:518, 524). The live fraction is then `r_live_cn = 1.0 - r_burn2ag_cn - r_dead2ag_cn` (src/WildFire.cpp:528).

### 4.2 `fvdead_sev1` to `fvdead_sev5` (lines 265 to 269): label differs from the member

- **Form:** per plant type, 10 values each.
- **Read into:** `fvslash[i][]` for `i` from 0 to 4, in a second loop (src/CohortLookup.cpp:502-504), then `firpar.fvdead[i][ip]` (src/WildFire.cpp:103).
- **Label and member differ in name and in stated meaning.** The file label is `fvdead` and its description is "fraction of PFT vegetation killed for severity N" (parameters/cmt_firepar.txt:265-269). The `CohortLookup` member is `fvslash`, described in the header as the "fraction of slashed above-ground veg." (include/CohortLookup.h:251). The `WildFire` field it is copied to is `fvdead`. The code treats the value as the fraction that dies without burning: it becomes `r_dead2ag_cn` (src/WildFire.cpp:519, 525), which agrees with the file's description rather than the header's.
- **Units:** a dimensionless fraction.
- **Used:** as `r_dead2ag_cn`, subtracted together with the combusted fraction from one to give the surviving fraction (src/WildFire.cpp:528).
- **No sum check:** nothing verifies that the combusted and killed fractions of a plant type and severity sum to at most one, so `r_live_cn` can be negative if the file is written that way. In community type 20 the largest sum in the first five columns is 0.35 + 0.64 at severity 5 (parameters/cmt_firepar.txt:264, 269).

## 5. Single-value lines

### 5.1 `foslburn_sev1` to `foslburn_sev5` (lines 270 to 274)

- **Form:** one value each.
- **Read into:** `foslburn[i]` for `i` from 0 to 4, in a third loop (src/CohortLookup.cpp:506-508), then `firpar.foslburn[i]` (src/WildFire.cpp:106).
- **Units:** a dimensionless fraction. The file says "fraction of OS layer burned for severity N" (parameters/cmt_firepar.txt:270-274); the header quotes "fraction of the organic soil layer burned" (include/CohortLookup.h:253-254).
- **Used:** as `folb`, the fraction of the organic layer to burn, when the input files provide a severity that is zero or greater (src/WildFire.cpp:566-567, 584-585). `folb` is clamped to the range 0 to 1 (src/WildFire.cpp:600-601) and multiplied by the total thickness of moss, shallow and deep organic layers to give the burn thickness (src/WildFire.cpp:556-558, 610).
- **Index:** see section 3; the element read is at the input severity itself, not at severity minus one as for the vegetation lines.
- **When it is not used:** if the input severity is negative, `folb` comes from formulas and constants in the code instead. For the fire-return-interval regime these are the literals 0.54, 0.69, 0.80 and 0.48, chosen by drainage class, day of burn and area burned (src/WildFire.cpp:568-582). For the explicit regime they are a tundra constant for community types above 3 and regression formulas otherwise (src/WildFire.cpp:586-597). In community type 20 the four non-zero `foslburn` values, 0.48, 0.54, 0.69 and 0.80 (parameters/cmt_firepar.txt:271-274), are the same four numbers as those literals.

### 5.2 `vsmburn` (line 275)

- **Form:** one value.
- **Read into:** `vsmburn` (src/CohortLookup.cpp:510), then `firpar.vsmburn` (src/WildFire.cpp:109).
- **Units:** a dimensionless fraction of porosity, as the code uses it. The file says "volume soil moisture to define wet soil for prevent organic layer burning" (parameters/cmt_firepar.txt:275); the header says "a threshold value of VWC for burn organic layers" (include/CohortLookup.h:256).
- **Used:** an organic layer counts as dry enough to burn when its volumetric water content is at or below `vsmburn * porosity` (src/WildFire.cpp:619-624). The thickness of such layers is summed as the dry organic thickness that constrains the burn thickness (src/WildFire.cpp:614-617). The file and header describe a water content; the code multiplies the parameter by porosity, so it acts as a degree of saturation.

### 5.3 `r_retain_c` (line 276)

- **Form:** one value.
- **Read into:** `r_retain_c` (src/CohortLookup.cpp:511), then `firpar.r_retain_c` (src/WildFire.cpp:111).
- **Units:** a dimensionless fraction. The file says "ratio of burning residue C (retained into soil)" (parameters/cmt_firepar.txt:276). The header comment reads "0.1 calculated from Harden et al., 2003" (include/CohortLookup.h:258), which describes a value, not the member; the value comes from the file.
- **Used:** burned soil carbon is split into a volatilized part, `burnedsolc * (1.0 - r_retain_c)` plus the burned woody debris, and a retained part, `burnedsolc * r_retain_c` (src/WildFire.cpp:308, 310). The same fraction is applied to combusted vegetation and standing dead carbon (src/WildFire.cpp:429).

### 5.4 `r_retain_n` (line 277)

- **Form:** one value.
- **Read into:** `r_retain_n` (src/CohortLookup.cpp:512), then `firpar.r_retain_n` (src/WildFire.cpp:112).
- **Units:** a dimensionless fraction. The file says "ratio of burning residue N (retained into soil)" (parameters/cmt_firepar.txt:277).
- **Header comment and file value differ.** The header comment reads "0.3 calculated from Harden et al., 2003" (include/CohortLookup.h:259); community type 20 sets 0.10 (parameters/cmt_firepar.txt:277). The comment is not a default; the member has no value until the file is read.
- **Used:** the nitrogen counterpart of `r_retain_c`: burned soil nitrogen (src/WildFire.cpp:309, 311) and combusted vegetation nitrogen (src/WildFire.cpp:430).

## 6. Findings for this file

1. **All 18 parameters are used**, but the five `foslburn` lines are used only when the fire input supplies a non-negative severity (src/WildFire.cpp:566, 584).
2. **The `foslburn` lines are indexed one position away from the vegetation lines.** `fvcomb` and `fvdead` use severity minus one (src/WildFire.cpp:512-513); `foslburn` uses the severity itself (src/WildFire.cpp:567, 585). Two adjacent comments in the source disagree on whether input severities run from 0 to 4 or are 1-based (src/WildFire.cpp:502-507 and 509-511). Under the first, the `_sev5` vegetation lines are never read; under the second, the `foslburn_sev1` line is never read and a severity of 5 indexes outside the array. Either way one family's labels are one position off from what the code reads (section 3).
3. **`fvdead` in the file is `fvslash` in `CohortLookup`** (src/CohortLookup.cpp:503), with a header comment ("slashed") that does not match the file's description ("killed") or the use in `WildFire` (section 4.2).
4. **`vsmburn` is described as a water content but is used as a fraction of porosity** (src/WildFire.cpp:622).
5. **The header comments of `r_retain_c` and `r_retain_n` quote values, not meanings** (include/CohortLookup.h:258-259), and the nitrogen one does not equal the value in community type 20.
6. **No range or sum is enforced** on any of the 18 values. The only clamp is on the derived `folb` (src/WildFire.cpp:600-601).
7. **The units field of the comment layout is empty** on all 18 lines of the block (parameters/cmt_firepar.txt:260-277); all are fractions by their descriptions.

## 7. Reading order, for anyone writing this file by program

The 18 data lines of a block must appear in exactly this order: five `fvcomb` lines for severity 1 to 5, five `fvdead` lines for severity 1 to 5, five `foslburn` lines for severity 1 to 5, then `vsmburn`, `r_retain_c`, `r_retain_n` (src/CohortLookup.cpp:498-512). The first ten need 10 numeric values each; the last eight need one. Because the three loops each run exactly `NUM_FSEVR` times, a block cannot carry a different number of severity classes without a change to that constant (include/cohortconst.h:15) and to the expected line count (src/CohortLookup.cpp:493).

## 8. Values in community type 20, for orientation

These are the single-value lines of the block used for the line numbers on this page (parameters/cmt_firepar.txt:270-277). They are given so that a reader can recognize the block; they are not defaults, and other community types may differ.

| Label | Value | File line |
|---|---|---|
| `foslburn_sev1` | 0.00 | 270 |
| `foslburn_sev2` | 0.48 | 271 |
| `foslburn_sev3` | 0.54 | 272 |
| `foslburn_sev4` | 0.69 | 273 |
| `foslburn_sev5` | 0.80 | 274 |
| `vsmburn` | 0.50 | 275 |
| `r_retain_c` | 0.10 | 276 |
| `r_retain_n` | 0.10 | 277 |

For the per-plant-type lines of the same block, the first five columns share one value per severity. Columns 6 to 9 carry larger combusted fractions and killed fractions of 0.20 or zero, and column 10 is zero on all ten lines (parameters/cmt_firepar.txt:260-269).

| Label in file | Value in columns 1 to 5 | File line |
|---|---|---|
| `fvcomb_sev1` | 0.00 | 260 |
| `fvcomb_sev2` | 0.15 | 261 |
| `fvcomb_sev3` | 0.25 | 262 |
| `fvcomb_sev4` | 0.30 | 263 |
| `fvcomb_sev5` | 0.35 | 264 |
| `fvdead_sev1` | 0.00 | 265 |
| `fvdead_sev2` | 0.50 | 266 |
| `fvdead_sev3` | 0.60 | 267 |
| `fvdead_sev4` | 0.64 | 268 |
| `fvdead_sev5` | 0.64 | 269 |
