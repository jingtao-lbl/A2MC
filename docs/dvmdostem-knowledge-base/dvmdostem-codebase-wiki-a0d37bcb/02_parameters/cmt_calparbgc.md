**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_calparbgc.txt` (the calibrated carbon and nitrogen parameters), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-18

# cmt_calparbgc.txt: calibrated carbon and nitrogen parameters

## 1. What this file is

`cmt_calparbgc.txt` holds the parameters the model's developers treat as calibration targets: the maximum photosynthesis and nitrogen uptake rates, the litterfall fractions, the maintenance and growth respiration coefficients, and the soil decomposition rate constants. It is read by `CohortLookup::assignBgcCalpar`, which expects **18 data lines** per community type (src/CohortLookup.cpp:160-162): 13 per-plant-type lines followed by 5 single-value lines (src/CohortLookup.cpp:166-184).

It is the only parameter file the calibration controller can re-read on its own during a paused run: `CalController::reload_calparbgc_file` calls `assignBgcCalpar` and then re-runs `initializeParameter` for each plant type's vegetation module and for the soil module (src/CalController.cpp:612-625). It is also the only file whose values can be printed back, by `CohortLookup::calparbgc2str` (src/CohortLookup.cpp:57-153).

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_calparbgc.txt:262-281. The line of plant-type names at parameters/cmt_calparbgc.txt:263 is a comment and is not read by the model (see `parameter_file_format_and_reader.md`, section 3.3).

**Label consistency across community types.** The name before the colon is identical, at every one of the 18 positions, in all 37 community-type blocks of the file. The text after the colon varies slightly: community type 00 writes `cfall(0):leave` and `nfall(0):leave` (parameters/cmt_calparbgc.txt:9, :12) where community type 20 writes `cfall(0):leaf` and `nfall(0):leaf` (parameters/cmt_calparbgc.txt:266, :269). The model reads neither.

## 2. Summary table

"PFT" means a per-plant-type line of 10 values; "1" means a single value.

| # | File line (CMT20) | Label in file | Form | `CohortLookup` member | Read at | Copied to |
|---|---|---|---|---|---|---|
| 1 | 264 | `cmax` | PFT | `cmax[NUM_PFT]` | src/CohortLookup.cpp:166 | `calpar.cmax`, src/Vegetation_Bgc.cpp:97 |
| 2 | 265 | `nmax` | PFT | `nmax[NUM_PFT]` | src/CohortLookup.cpp:167 | `calpar.nmax`, src/Vegetation_Bgc.cpp:98 |
| 3 | 266 | `cfall(0)` | PFT | `cfall[I_leaf][]` | src/CohortLookup.cpp:168 | `calpar.cfall[0]`, src/Vegetation_Bgc.cpp:101 |
| 4 | 267 | `cfall(1)` | PFT | `cfall[I_stem][]` | src/CohortLookup.cpp:169 | `calpar.cfall[1]`, src/Vegetation_Bgc.cpp:101 |
| 5 | 268 | `cfall(2)` | PFT | `cfall[I_root][]` | src/CohortLookup.cpp:170 | `calpar.cfall[2]`, src/Vegetation_Bgc.cpp:101 |
| 6 | 269 | `nfall(0)` | PFT | `nfall[I_leaf][]` | src/CohortLookup.cpp:171 | `calpar.nfall[0]`, src/Vegetation_Bgc.cpp:102 |
| 7 | 270 | `nfall(1)` | PFT | `nfall[I_stem][]` | src/CohortLookup.cpp:172 | `calpar.nfall[1]`, src/Vegetation_Bgc.cpp:102 |
| 8 | 271 | `nfall(2)` | PFT | `nfall[I_root][]` | src/CohortLookup.cpp:173 | `calpar.nfall[2]`, src/Vegetation_Bgc.cpp:102 |
| 9 | 272 | `kra` | PFT | `kra[NUM_PFT]` | src/CohortLookup.cpp:174 | `calpar.kra`, src/Vegetation_Bgc.cpp:105 |
| 10 | 273 | `krb(0)` | PFT | `krb[I_leaf][]` | src/CohortLookup.cpp:175 | `calpar.krb[0]`, src/Vegetation_Bgc.cpp:108 |
| 11 | 274 | `krb(1)` | PFT | `krb[I_stem][]` | src/CohortLookup.cpp:176 | `calpar.krb[1]`, src/Vegetation_Bgc.cpp:108 |
| 12 | 275 | `krb(2)` | PFT | `krb[I_root][]` | src/CohortLookup.cpp:177 | `calpar.krb[2]`, src/Vegetation_Bgc.cpp:108 |
| 13 | 276 | `frg` | PFT | `frg[NUM_PFT]` | src/CohortLookup.cpp:178 | `calpar.frg`, src/Vegetation_Bgc.cpp:111 |
| 14 | 277 | `micbnup` | 1 | `micbnup` | src/CohortLookup.cpp:180 | `calpar.micbnup`, src/Soil_Bgc.cpp:385 |
| 15 | 278 | `kdcrawc` | 1 | `kdcrawc` | src/CohortLookup.cpp:181 | `calpar.kdcrawc`, src/Soil_Bgc.cpp:386 |
| 16 | 279 | `kdcsoma` | 1 | `kdcsoma` | src/CohortLookup.cpp:182 | `calpar.kdcsoma`, src/Soil_Bgc.cpp:387 |
| 17 | 280 | `kdcsompr` | 1 | `kdcsompr` | src/CohortLookup.cpp:183 | `calpar.kdcsompr`, src/Soil_Bgc.cpp:388 |
| 18 | 281 | `kdcsomcr` | 1 | `kdcsomcr` | src/CohortLookup.cpp:184 | `calpar.kdcsomcr`, src/Soil_Bgc.cpp:389 |

The members are declared at include/CohortLookup.h:32-51. The compartment indices are `I_leaf` = 0, `I_stem` = 1, `I_root` = 2 (include/cohortconst.h:9), so the file's `(0)`, `(1)`, `(2)` agree with the code.

## 3. Per-plant-type lines

### 3.1 `cmax` (line 264)

- **Form:** per plant type, 10 values.
- **Read into:** `cmax[NUM_PFT]` (src/CohortLookup.cpp:166), then `calpar.cmax` of each plant type's `Vegetation_Bgc` (src/Vegetation_Bgc.cpp:97).
- **Units:** a comment in the photosynthesis routine gives `calpar.cmax: g/m2/month` (src/Vegetation_Bgc.cpp:857). The file gives no units (parameters/cmt_calparbgc.txt:264).
- **Meaning:** the maximum rate of gross primary production, before the limiting factors are applied.
- **Used:** in the photosynthesis routine, $gpp = cmax \cdot foliage \cdot c_i / (kc + c_i)$ (src/Vegetation_Bgc.cpp:863), then multiplied by the light factor, the temperature factor and the thawed fraction (src/Vegetation_Bgc.cpp:864-866). `kc` comes from `cmt_bgcvegetation.txt`.

### 3.2 `nmax` (line 265)

- **Form:** per plant type, 10 values.
- **Read into:** `nmax[NUM_PFT]` (src/CohortLookup.cpp:167), then `calpar.nmax` (src/Vegetation_Bgc.cpp:98).
- **Units:** not stated in source.
- **Meaning:** the maximum plant nitrogen uptake rate; a multiplier on a dimensionless product of limiting factors.
- **Used:** for vascular plants it is the last argument of `getNuptake` (src/Vegetation_Bgc.cpp:498-503), which multiplies the limited uptake by it (src/Vegetation_Bgc.cpp:1062). For non-vascular plants the uptake is simply `calpar.nmax * ffoliage` (src/Vegetation_Bgc.cpp:510). Both are inside the nitrogen-feedback branch (src/Vegetation_Bgc.cpp:492).

### 3.3 `cfall(0)`, `cfall(1)`, `cfall(2)` (lines 266 to 268)

- **Form:** per plant type, 10 values each; leaf, stem, root in that order.
- **Read into:** `cfall[I_leaf]`, `cfall[I_stem]`, `cfall[I_root]` (src/CohortLookup.cpp:168-170), then `calpar.cfall[i]` (src/Vegetation_Bgc.cpp:101).
- **Units:** a fraction of the compartment's carbon lost as litter per monthly time step. The source states this in a comment that describes the simplified model, "litterfall == cfall * vegc", and says that 0.083 equals one turnover per year and that "No values should exceed 0.083" (src/Vegetation_Bgc.cpp:252-256). That limit is a comment only; no code enforces it.
- **Used:** litterfall carbon is `fmax(0.0, calpar.cfall[i] * tmp_vegs.c[i])` when the fraction is above zero, and zero otherwise (src/Vegetation_Bgc.cpp:481-487).
- **A second, inactive use:** `Ground` sums the leaf and stem `cfall` of the vascular plant types straight from `CohortLookup` into a local variable `cfall_ls_tot` (src/Ground.cpp:1319-1326). The only test of that variable is commented out (src/Ground.cpp:1336), so the sum has no effect.
- **Code that is commented out:** a block that would have forced the leaf fraction to 1.0 for deciduous woody plants and all three fractions to 1.0 for annuals is inside a comment (src/Vegetation_Bgc.cpp:252-283). The file values are used as written.

### 3.4 `nfall(0)`, `nfall(1)`, `nfall(2)` (lines 269 to 271)

- **Form:** per plant type, 10 values each; leaf, stem, root.
- **Read into:** `nfall[I_leaf]`, `nfall[I_stem]`, `nfall[I_root]` (src/CohortLookup.cpp:171-173), then `calpar.nfall[i]` (src/Vegetation_Bgc.cpp:102).
- **Units:** a fraction of the compartment's structural nitrogen lost as litter per monthly time step; the code comment calls it "the max. monthly fraction" (src/Vegetation_Bgc.cpp:542).
- **Used:** litterfall nitrogen is `fmax(0.0, calpar.nfall[i] * tmp_vegs.strn[i])` when the fraction is above zero (src/Vegetation_Bgc.cpp:540-550). This is inside the nitrogen-feedback branch (src/Vegetation_Bgc.cpp:492), so with nitrogen feedback off the values are not used.

### 3.5 `kra` (line 272)

- **Form:** per plant type, 10 values.
- **Read into:** `kra[NUM_PFT]` (src/CohortLookup.cpp:174), then `calpar.kra` (src/Vegetation_Bgc.cpp:105).
- **Units:** not stated in source. The header calls it a "parameter for maintenance resp. (rm)" (include/CohortLookup.h:38); the file calls it "coeff(0) in maintenance resp." (parameters/cmt_calparbgc.txt:272).
- **Used:** the maintenance respiration rate constant of a compartment is $kr = \exp(kra \cdot vegc + krb)$ (src/Vegetation_Bgc.cpp:952-958), where `vegc` is the carbon of that compartment (src/Vegetation_Bgc.cpp:385). One `kra` per plant type is shared by its three compartments.

### 3.6 `krb(0)`, `krb(1)`, `krb(2)` (lines 273 to 275)

- **Form:** per plant type, 10 values each; leaf, stem, root.
- **Read into:** `krb[I_leaf]`, `krb[I_stem]`, `krb[I_root]` (src/CohortLookup.cpp:175-177), then `calpar.krb[i]` (src/Vegetation_Bgc.cpp:108).
- **Units:** not stated in source. It is the intercept inside the exponential, so it is the natural logarithm of the rate constant at zero biomass.
- **Used:** in `getKr`, $kr = \exp(kra \cdot vegc + krb_{part})$ (src/Vegetation_Bgc.cpp:955-957). Maintenance respiration is then $rm = kr \cdot vegc \cdot raq10$ (src/Vegetation_Bgc.cpp:883-884), set to zero if negative (src/Vegetation_Bgc.cpp:886-888) and limited to 10 percent of the compartment's carbon (src/Vegetation_Bgc.cpp:890-892). The cap is a limit the source enforces on the result, not on the parameter.
- **Note on the label:** the file writes `(leave)` for the leaf line (parameters/cmt_calparbgc.txt:273).

### 3.7 `frg` (line 276)

- **Form:** per plant type, 10 values.
- **Read into:** `frg[NUM_PFT]` (src/CohortLookup.cpp:178), then `calpar.frg` (src/Vegetation_Bgc.cpp:111).
- **Units:** a dimensionless fraction. The header describes it as the "fraction of available NPP (GPP after rm) for growth respiration" (include/CohortLookup.h:40-41).
- **Used:** when a compartment's production after maintenance respiration is positive, net production is divided by $(1 + frg)$ and growth respiration is that net production times `frg` (src/Vegetation_Bgc.cpp:414-418). The same pattern appears in the leaf-priority allocation branch (src/Vegetation_Bgc.cpp:431-432, 456-457, 464) and in the nitrogen-limited recalculation (src/Vegetation_Bgc.cpp:619).
- **Printing defect:** `calparbgc2str` prints this row under the label `kra[2] (fraction of available NPP (GPP after rm))` (src/CohortLookup.cpp:141-145). The values are those of `frg`.

## 4. Single-value lines

### 4.1 `micbnup` (line 277)

- **Form:** one value.
- **Read into:** `micbnup` (src/CohortLookup.cpp:180), then `calpar.micbnup` of `Soil_Bgc` (src/Soil_Bgc.cpp:385).
- **Units:** not stated in source. The header calls it a "parameter related to N immobilization by soil microbial" (include/CohortLookup.h:44).
- **Used:** passed as the argument `nup` to `getNetmin` (src/Soil_Bgc.cpp:697-699), where net nitrogen mineralization is $nmin = \left(\frac{N_{org}}{C_{org}} - nup \cdot nimmob \cdot decay\right) \cdot rh$ (src/Soil_Bgc.cpp:1083). The routine returns zero unless the soil layer temperature is above zero (src/Soil_Bgc.cpp:1080). `decay` is computed from `propftos` of `cmt_bgcsoil.txt` (src/Soil_Bgc.cpp:416-418).

### 4.2 `kdcrawc` (line 278)

- **Form:** one value.
- **Read into:** `kdcrawc` (src/CohortLookup.cpp:181), then `calpar.kdcrawc` (src/Soil_Bgc.cpp:386).
- **Units:** not stated in source as a unit. The header says "calibrated soil raw C material respiration rate (at 0oC)" (include/CohortLookup.h:46); the file says "raw-material (litter) C decomposition rates at reference condition" (parameters/cmt_calparbgc.txt:278). The temperature factor is $rhq10^{T_s/10}$ (src/Soil_Bgc.cpp:1053), which equals one at 0 degrees Celsius, consistent with the header's "at 0oC".
- **Used:** `updateKdyrly4all` copies it into the per-layer rate `bgcpar.kdrawc[il]` (src/Soil_Bgc.cpp:1096, 1126). With nitrogen feedback on and a positive mean litterfall carbon-to-nitrogen ratio, the value is first rescaled by `getKdyrly` (src/Soil_Bgc.cpp:1104-1117), $kd = kdc \cdot ltrcn^{-0.784} / lcclnc^{-0.784}$ (src/Soil_Bgc.cpp:1137). The per-layer rate then gives heterotrophic respiration of the raw pool, `krawc * rawc * rhmoist * rhq10` (src/Soil_Bgc.cpp:620, 626-627). It is also used for woody debris (src/Soil_Bgc.cpp:666).

### 4.3 `kdcsoma` (line 279)

- **Form:** one value.
- **Read into:** `kdcsoma` (src/CohortLookup.cpp:182), then `calpar.kdcsoma` (src/Soil_Bgc.cpp:387).
- **Units:** not stated in source. Header: "calibrated soil active SOM respiration rate (at 0oC)" (include/CohortLookup.h:47). The file gives no description (parameters/cmt_calparbgc.txt:279).
- **Used:** same path as `kdcrawc`: `updateKdyrly4all` (src/Soil_Bgc.cpp:1097, 1115, 1127), then the active-pool respiration `ksoma * soma * rhmoist * rhq10` (src/Soil_Bgc.cpp:621, 632-634).

### 4.4 `kdcsompr` (line 280)

- **Form:** one value.
- **Read into:** `kdcsompr` (src/CohortLookup.cpp:183), then `calpar.kdcsompr` (src/Soil_Bgc.cpp:388).
- **Units:** not stated in source. Header: "calibrated soil physically-resistant SOM respiration rate (at 0oC)" (include/CohortLookup.h:48-49).
- **Used:** `updateKdyrly4all` (src/Soil_Bgc.cpp:1098, 1116, 1128), then the physically-resistant pool's respiration with `ksompr` (src/Soil_Bgc.cpp:622, 639-640).

### 4.5 `kdcsomcr` (line 281)

- **Form:** one value.
- **Read into:** `kdcsomcr` (src/CohortLookup.cpp:184), then `calpar.kdcsomcr` (src/Soil_Bgc.cpp:389).
- **Units:** not stated in source. Header: "calibrated soil chemically-resistant SOM respiration rate (at 0oC)" (include/CohortLookup.h:50-51).
- **Used:** `updateKdyrly4all` (src/Soil_Bgc.cpp:1099, 1117, 1129), then read back as `ksomcr` for the chemically-resistant pool (src/Soil_Bgc.cpp:623).

## 5. Findings for this file

1. **All 18 parameters are used.** Every member read by `assignBgcCalpar` reaches an equation, with two conditions: the three `nfall` lines and the rescaling of the four `kdc*` values by litter quality act only when nitrogen feedback is on (src/Vegetation_Bgc.cpp:492, src/Soil_Bgc.cpp:1104).
2. **No label disagrees with the code in this file.** The names before the colon match the members, and the compartment order leaf, stem, root matches the enumeration (include/cohortconst.h:9).
3. **No range is enforced on any of the 18 values.** The 0.083 ceiling for `cfall` is a comment (src/Vegetation_Bgc.cpp:256). The 10 percent cap on maintenance respiration (src/Vegetation_Bgc.cpp:890-892) limits a flux, not `kra` or `krb`.
4. **A value of zero switches litterfall off** for that compartment rather than producing a zero-rate flux through the general formula: the code tests `calpar.cfall[i] > 0.0` and `calpar.nfall[i] > 0.0` (src/Vegetation_Bgc.cpp:482, 541). A negative value has the same effect.
5. **The print-back routine mislabels `frg`** (src/CohortLookup.cpp:145).
6. **The four soil rate constants are not used directly.** What the respiration equations read is the per-layer array filled by `updateKdyrly4all` (src/Soil_Bgc.cpp:1126-1129), so a reader tracing `kdcrawc` must go through that routine. The process is documented in the soil biogeochemistry topic.

## 6. Reading order, for anyone writing this file by program

The 18 data lines of a block must appear in exactly this order, with no other data line among them: `cmax`, `nmax`, `cfall` leaf, `cfall` stem, `cfall` root, `nfall` leaf, `nfall` stem, `nfall` root, `kra`, `krb` leaf, `krb` stem, `krb` root, `frg`, `micbnup`, `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr` (src/CohortLookup.cpp:166-184). The first 13 need 10 numeric values each; the last 5 need one. A block with a different number of data lines stops the run (src/TEMUtilityFunctions.cpp:1188-1193); a block with the right number in the wrong order is accepted.

## 7. Values of the single-value lines in community type 20, for orientation

These are the five soil lines of the block used for the line numbers on this page (parameters/cmt_calparbgc.txt:277-281). They are given so that a reader can recognize the block; they are not defaults, and every community type has its own calibrated values.

| Label | Value | File line |
|---|---|---|
| `micbnup` | 0.45 | 277 |
| `kdcrawc` | 0.91 | 278 |
| `kdcsoma` | 0.67 | 279 |
| `kdcsompr` | 0.91 | 280 |
| `kdcsomcr` | 0.00025 | 281 |
