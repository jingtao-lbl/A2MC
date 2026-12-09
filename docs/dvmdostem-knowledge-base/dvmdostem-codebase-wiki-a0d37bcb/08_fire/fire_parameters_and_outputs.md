**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every parameter of `parameters/cmt_firepar.txt` in file order (label, member, units, meaning, where used) and every output variable that carries a fire quantity, with the model variable it is written from.
**Last verified:** 2026-11-19

# Fire parameters and fire outputs

## Part 1. The parameters of `cmt_firepar.txt`

### How the block is read

`CohortLookup::assignFirePar` reads 18 data lines for the community type (src/CohortLookup.cpp:489-494) and assigns them by position: five lines into `fvcombust[i]` (src/CohortLookup.cpp:498-500), five into `fvslash[i]` (src/CohortLookup.cpp:502-504), five into `foslburn[i]` (src/CohortLookup.cpp:506-508), then `vsmburn`, `r_retain_c` and `r_retain_n` (src/CohortLookup.cpp:510-512). The first ten lines hold ten values each, one per PFT; the last eight hold one value each. The reader itself is documented in [../02_parameters/cmt_firepar.md](../02_parameters/cmt_firepar.md).

`WildFire::initializeParameter` then copies the values into the structure `firpar` of type `firepar_bgc` (include/parameters.h:262-285), renaming two of them: `chtlu->fvcombust` becomes `firpar.fvcomb` and `chtlu->fvslash` becomes `firpar.fvdead` (src/WildFire.cpp:99-113). All later uses are of `firpar`.

The labels below are taken from the `// CMT20` block (parameters/cmt_firepar.txt:258-277). The column header of that block declares the label layout as `// name: units // description // comment // refs` (parameters/cmt_firepar.txt:259). In every label the units field is empty: each reads `//name://  // description //`. Units are therefore not given by the file; where the code fixes them by use, that is stated.

### The eighteen parameters in file order

| Line | Label | Description as written in the file | `CohortLookup` member | `firpar` member | Used at |
|---|---|---|---|---|---|
| 260 | `fvcomb_sev1` | fraction of PFT vegetation combusted for severity 1 | `fvcombust[0][pft]` (include/CohortLookup.h:250) | `fvcomb[0][pft]` (src/WildFire.cpp:102) | src/WildFire.cpp:518, src/WildFire.cpp:524 |
| 261 | `fvcomb_sev2` | fraction of PFT vegetation combusted for severity 2 | `fvcombust[1][pft]` | `fvcomb[1][pft]` | same |
| 262 | `fvcomb_sev3` | fraction of PFT vegetation combusted for severity 3 | `fvcombust[2][pft]` | `fvcomb[2][pft]` | same |
| 263 | `fvcomb_sev4` | fraction of PFT vegetation combusted for severity 4 | `fvcombust[3][pft]` | `fvcomb[3][pft]` | same |
| 264 | `fvcomb_sev5` | fraction of PFT vegetation combusted for severity 5 | `fvcombust[4][pft]` | `fvcomb[4][pft]` | same |
| 265 | `fvdead_sev1` | fraction of PFT vegetation killed for severity 1 | `fvslash[0][pft]` (include/CohortLookup.h:251) | `fvdead[0][pft]` (src/WildFire.cpp:103) | src/WildFire.cpp:519, src/WildFire.cpp:525 |
| 266 | `fvdead_sev2` | fraction of PFT vegetation killed for severity 2 | `fvslash[1][pft]` | `fvdead[1][pft]` | same |
| 267 | `fvdead_sev3` | fraction of PFT vegetation killed for severity 3 | `fvslash[2][pft]` | `fvdead[2][pft]` | same |
| 268 | `fvdead_sev4` | fraction of PFT vegetation killed for severity 4 | `fvslash[3][pft]` | `fvdead[3][pft]` | same |
| 269 | `fvdead_sev5` | fraction of PFT vegetation killed for severity 5 | `fvslash[4][pft]` | `fvdead[4][pft]` | same |
| 270 | `foslburn_sev1` | fraction of OS layer burned for severity 1 | `foslburn[0]` (include/CohortLookup.h:254) | `foslburn[0]` (src/WildFire.cpp:106) | src/WildFire.cpp:567, src/WildFire.cpp:585 |
| 271 | `foslburn_sev2` | fraction of OS layer burned for severity 2 | `foslburn[1]` | `foslburn[1]` | same |
| 272 | `foslburn_sev3` | fraction of OS layer burned for severity 3 | `foslburn[2]` | `foslburn[2]` | same |
| 273 | `foslburn_sev4` | fraction of OS layer burned for severity 4 | `foslburn[3]` | `foslburn[3]` | same |
| 274 | `foslburn_sev5` | fraction of OS layer burned for severity 5 | `foslburn[4]` | `foslburn[4]` | same |
| 275 | `vsmburn` | volume soil moisture to define wet soil for prevent organic layer burning | `vsmburn` (include/CohortLookup.h:256) | `vsmburn` (src/WildFire.cpp:109) | src/WildFire.cpp:622 |
| 276 | `r_retain_c` | ratio of burning residue C (retained into soil) | `r_retain_c` (include/CohortLookup.h:258) | `r_retain_c` (src/WildFire.cpp:111) | src/WildFire.cpp:308, src/WildFire.cpp:310, src/WildFire.cpp:429 |
| 277 | `r_retain_n` | ratio of burning residue N (retained into soil) | `r_retain_n` (include/CohortLookup.h:259) | `r_retain_n` (src/WildFire.cpp:112) | src/WildFire.cpp:309, src/WildFire.cpp:311, src/WildFire.cpp:430 |

The line numbers in the first column are those of the CMT20 block. Every block of the file has the same eighteen lines in the same order; the blocks start every 21 lines except CMT05, which starts 23 lines after CMT04 (parameters/cmt_firepar.txt:88, parameters/cmt_firepar.txt:111).

### What the code does with each group

**`fvcomb_sev1` to `fvcomb_sev5`.** Dimensionless fraction, per PFT. In `getBurnAbgVegetation` the row is chosen by $i = \max(\text{severity} - 1, 0)$ and becomes the combusted fraction $r_{burn}$ of leaf and stem carbon and structural nitrogen (src/WildFire.cpp:512-525, src/WildFire.cpp:353, src/WildFire.cpp:362, src/WildFire.cpp:366, src/WildFire.cpp:370). It also sets, through $r_{live} = 1 - r_{burn} - r_{dead}$, how much root and labile nitrogen survive (src/WildFire.cpp:528, src/WildFire.cpp:337, src/WildFire.cpp:402). It does not set the combusted fraction of roots, which is the share of the PFT's fine roots that lay in burned soil (src/WildFire.cpp:236, src/WildFire.cpp:258-259, src/WildFire.cpp:375). Three comments describe the member differently: "fraction of burned above-ground veg." (include/CohortLookup.h:250), "fraction of burned total veg. by each PFT, sum of which is 1" (include/parameters.h:267-268), and the file's "fraction of PFT vegetation combusted". The code applies it per PFT to leaf and stem and never tests or uses a sum over PFTs.

**`fvdead_sev1` to `fvdead_sev5`.** Dimensionless fraction, per PFT, chosen by the same index. It is the fraction $r_{dead}$ of leaf and stem carbon and structural nitrogen moved to standing dead (src/WildFire.cpp:348-349, src/WildFire.cpp:357, src/WildFire.cpp:363, src/WildFire.cpp:367, src/WildFire.cpp:371). The lookup member is named `fvslash` with the comment "fraction of slashed above-ground veg." (include/CohortLookup.h:251). Nothing in the fire code checks that $r_{burn} + r_{dead} \le 1$; if the sum exceeds one, $r_{live}$ is negative (src/WildFire.cpp:528).

**`foslburn_sev1` to `foslburn_sev5`.** Dimensionless fraction of the total organic thickness (moss plus shallow plus deep), one value per severity for the whole community (src/WildFire.cpp:556-558, src/WildFire.cpp:610). Used only when the input severity is 0 or more, and indexed by the severity value without subtracting one (src/WildFire.cpp:566-567, src/WildFire.cpp:584-585). So input severity 1 reads `foslburn_sev2`, severity 4 reads `foslburn_sev5`, severity 0 reads `foslburn_sev1`, and severity 5 reads past the end of the array (include/parameters.h:265, include/cohortconst.h:15). The structure comment calls it "fire severity specific max. organic soil thickness fraction (0 - 1)" (include/parameters.h:265-266); the result is in any case clamped to 0 to 1 and then limited by soil moisture (src/WildFire.cpp:600-601, src/WildFire.cpp:633-634).

**`vsmburn`.** Dimensionless fraction of porosity. An organic layer counts as dry enough to burn when its volumetric water content `edall->m_soid.vwc[i]` is at most `vsmburn` times the layer porosity `cd->m_soil.por[i]` (src/WildFire.cpp:622). The label and the comments call it a volumetric soil moisture threshold (include/CohortLookup.h:256, include/parameters.h:263-264); the code multiplies it by porosity, so it acts as a saturation fraction.

**`r_retain_c`.** Dimensionless fraction of combusted carbon kept in the soil. Applied to burned soil organic carbon (src/WildFire.cpp:308, src/WildFire.cpp:310) and to combusted vegetation plus old standing dead (src/WildFire.cpp:429). Not applied to woody debris, which is emitted in full (src/WildFire.cpp:308). The retained amount goes to `somcr` of the first layer that still has carbon (src/WildFire.cpp:479). The lookup comment reads "0.1 calculated from Harden et al., 2003" (include/CohortLookup.h:258).

**`r_retain_n`.** The same for nitrogen (src/WildFire.cpp:309, src/WildFire.cpp:311, src/WildFire.cpp:430), retained into `orgn` of that layer (src/WildFire.cpp:480). The lookup comment reads "0.3 calculated from Harden et al., 2003" (include/CohortLookup.h:259), while the CMT20 block holds 0.10 (parameters/cmt_firepar.txt:277). The code uses whatever the file holds.

### Values of the CMT20 block, for orientation

The PFT columns of CMT20 are Betnan, Carex, Ericoid, Feather, Lichen, OthMoss, Rubcha, Misc1, Misc2, Misc3 (parameters/cmt_firepar.txt:259).

| Label | PFT0 | PFT1 | PFT2 | PFT3 | PFT4 | PFT5 | PFT6 | PFT7 | PFT8 | PFT9 |
|---|---|---|---|---|---|---|---|---|---|---|
| `fvcomb_sev1` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `fvcomb_sev2` | 0.15 | 0.15 | 0.15 | 0.15 | 0.15 | 0.70 | 0.70 | 0.80 | 1.00 | 0.00 |
| `fvcomb_sev3` | 0.25 | 0.25 | 0.25 | 0.25 | 0.25 | 0.80 | 0.80 | 0.90 | 1.00 | 0.00 |
| `fvcomb_sev4` | 0.30 | 0.30 | 0.30 | 0.30 | 0.30 | 0.90 | 0.90 | 1.00 | 1.00 | 0.00 |
| `fvcomb_sev5` | 0.35 | 0.35 | 0.35 | 0.35 | 0.35 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |
| `fvdead_sev1` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `fvdead_sev2` | 0.50 | 0.50 | 0.50 | 0.50 | 0.50 | 0.20 | 0.20 | 0.00 | 0.00 | 0.00 |
| `fvdead_sev3` | 0.60 | 0.60 | 0.60 | 0.60 | 0.60 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `fvdead_sev4` | 0.64 | 0.64 | 0.64 | 0.64 | 0.64 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| `fvdead_sev5` | 0.64 | 0.64 | 0.64 | 0.64 | 0.64 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

Source: parameters/cmt_firepar.txt:260-269.

| Label | Value |
|---|---|
| `foslburn_sev1` | 0.00 |
| `foslburn_sev2` | 0.48 |
| `foslburn_sev3` | 0.54 |
| `foslburn_sev4` | 0.69 |
| `foslburn_sev5` | 0.80 |
| `vsmburn` | 0.50 |
| `r_retain_c` | 0.10 |
| `r_retain_n` | 0.10 |

Source: parameters/cmt_firepar.txt:270-277. The four non-zero `foslburn` values are the same four numbers that the fallback rule for interval fires has hard-coded (0.48, 0.54, 0.69, 0.80 at src/WildFire.cpp:572-580).

### Fire constants that are not parameters

These are fixed in the code and cannot be changed from `cmt_firepar.txt`:

| Constant | Value | Location |
|---|---|---|
| Number of severity classes `NUM_FSEVR` | 5 | include/cohortconst.h:15 |
| Fallback organic fractions, interval fires | 0.54, 0.69, 0.80, 0.48 | src/WildFire.cpp:572-580 |
| Day-of-burn threshold between early and late fire | 212 | src/WildFire.cpp:570 |
| Area threshold between small and large fire year | 1.0 | src/WildFire.cpp:571 |
| Community type threshold for the tundra rule | `cmttype > 3` | src/WildFire.cpp:587 |
| Tundra fallback fraction | $0.01 \times (21.5 - 6.1)/21.5$ | src/WildFire.cpp:588 |
| Slope threshold and coefficients of the two boreal regressions | slope 2; ten coefficients | src/WildFire.cpp:590-594 |
| Period over which standing dead falls | 9 years, tested as 108 months | src/Vegetation_Bgc.cpp:287-289 |
| Woody debris combusted | all | src/WildFire.cpp:299-304 |
| Period over which emitted nitrogen returns | one fire return interval | src/WildFire.cpp:466 |

## Part 2. Output variables that carry fire quantities

### How fire values reach the output code

During each month with `dsb` on, the cohort copies the month's `FirData` into `year_fd[midx]` and then clears `fd` (src/Cohort.cpp:831-832). `clear` resets every structure except `fire_a2soi` to its default (src/FireData.cpp:37-47), and the defaults are `UIN_D`, which is 0.0 (include/fluxes.h:296-326, include/diagnostics.h:248-252, include/errorcode.h:41). Monthly output is written right after each monthly update (src/Runner.cpp:99-101), and yearly output after the twelfth month (src/Runner.cpp:116), through `output_netCDF` with the month argument fixed at 11 (src/Runner.cpp:950-953).

Two patterns follow in the table: outputs read from `year_fd[...]` see the stored monthly values, and yearly outputs read from `cohort.fd->...` read an object that was cleared at the end of December. Read that way, those yearly outputs hold 0.0 whatever fire occurred; this is a reading of the code and was not confirmed by a run.

### NetCDF outputs

Names, descriptions and units are those of `config/output_spec.csv`, whose columns are `Name,Description,Units,Yearly,Monthly,Daily,PFT,Compartments,Layers,Data Type,Placeholder` (config/output_spec.csv:1). All fire flux rows allow yearly and monthly resolution only; the other four switches are `invalid`.

| Output | Spec row and units | Monthly: written from | Yearly: written from |
|---|---|---|---|
| `BURNAIR2SOILN` | config/output_spec.csv:4, g/m2/time | `cohort.year_fd[month].fire_a2soi.orgn` (src/Runner.cpp:1249) | sum over 12 months of `year_fd[im].fire_a2soi.orgn` (src/Runner.cpp:1253-1257) |
| `BURNSOIL2AIRC` | config/output_spec.csv:5, g/m2/time | `year_fd[month].fire_soi2a.orgc` (src/Runner.cpp:1281) | sum over 12 months (src/Runner.cpp:1289-1293) |
| `BURNSOIL2AIRN` | config/output_spec.csv:6, g/m2/time | `year_fd[month].fire_soi2a.orgn` (src/Runner.cpp:1322) | sum over 12 months (src/Runner.cpp:1326-1330) |
| `BURNTHICK` | config/output_spec.csv:7, m | `year_fd[month].fire_soid.burnthick` (src/Runner.cpp:1348) | sum over 12 months (src/Runner.cpp:1356-1360) |
| `BURNVEG2AIRC` | config/output_spec.csv:8, g/m2/time | `year_fd[month].fire_v2a.orgc` (src/Runner.cpp:1381) | sum over 12 months (src/Runner.cpp:1390-1394) |
| `BURNVEG2AIRN` | config/output_spec.csv:9, g/m2/time | `year_fd[month].fire_v2a.orgn` (src/Runner.cpp:1416) | `cohort.fd->fire_v2a.orgn` (src/Runner.cpp:1420) |
| `BURNVEG2DEADC` | config/output_spec.csv:10, g/m2/time | `year_fd[month].fire_v2dead.vegC` (src/Runner.cpp:1437) | `cohort.fd->fire_v2dead.vegC` (src/Runner.cpp:1446) |
| `BURNVEG2DEADN` | config/output_spec.csv:11, g/m2/time | `year_fd[month].fire_v2dead.strN` (src/Runner.cpp:1468) | `cohort.fd->fire_v2dead.strN` (src/Runner.cpp:1472) |
| `BURNVEG2SOILABVC` | config/output_spec.csv:12, g/m2/time | `year_fd[month].fire_v2soi.abvc` (src/Runner.cpp:1489) | `cohort.fd->fire_v2soi.abvc` (src/Runner.cpp:1498) |
| `BURNVEG2SOILABVN` | config/output_spec.csv:13, g/m2/time | `year_fd[month].fire_v2soi.abvn` (src/Runner.cpp:1520) | `cohort.fd->fire_v2soi.abvn` (src/Runner.cpp:1524) |
| `BURNVEG2SOILBLWC` | config/output_spec.csv:14, g/m2/time | `year_fd[month].fire_v2soi.blwc` (src/Runner.cpp:1541) | `cohort.fd->fire_v2soi.blwc` (src/Runner.cpp:1550) |
| `BURNVEG2SOILBLWN` | config/output_spec.csv:15, g/m2/time | `year_fd[month].fire_v2soi.blwn` (src/Runner.cpp:1572) | `cohort.fd->fire_v2soi.blwn` (src/Runner.cpp:1576) |
| `ROLB` | config/output_spec.csv:78, g/g | `year_fd[month].fire_soid.rolb` (src/Runner.cpp:4765) | `cohort.fd->fire_soid.rolb` (src/Runner.cpp:4771) |

Notes on single rows:

- `BURNAIR2SOILN`. The member `fire_a2soi.orgn` is the emitted nitrogen divided by the fire return interval (src/WildFire.cpp:466), and the soil code applies one twelfth of it per month (src/Soil_Bgc.cpp:203). The monthly NetCDF value is the undivided member, and the yearly value is twelve times it when the member is constant through the year (src/Runner.cpp:1249, src/Runner.cpp:1253-1257). The calibration JSON divides by 12 (src/Runner.cpp:788, src/Runner.cpp:802).
- `BURNSOIL2AIRC` and `BURNSOIL2AIRN` have a by-layer branch that is a stub (src/Runner.cpp:1273-1277, src/Runner.cpp:1315-1318).
- `ROLB` is flagged `[CAUTION]` in its own description, "Relative organic horizon burned ratio C" (config/output_spec.csv:78), and the yearly branch carries the comment "What does yearly ROLB even mean with multiple fires?" (src/Runner.cpp:4770). The value is a thickness ratio, burn thickness over organic thickness (src/WildFire.cpp:282), not a carbon ratio. `FirData::beginOfYear` does not reset it (src/FireData.cpp:57-67).
- `BURNVEG2DEADC` and `BURNVEG2DEADN` are set from the sum over PFTs of the standing dead pools right after the fire (src/WildFire.cpp:446-449).

### Pools and clocks that fire sets

| Output | Spec row and units | Monthly: written from | Yearly: written from | Link to fire |
|---|---|---|---|---|
| `DEADC` | config/output_spec.csv:17, g/m2 | `cohort.bdall->m_vegs.deadc` (src/Runner.cpp:1614) | `cohort.bdall->y_vegs.deadc` (src/Runner.cpp:1623) | standing dead created at src/WildFire.cpp:424; accumulated into `bdall` at src/Cohort.cpp:800 |
| `DEADN` | config/output_spec.csv:18, g/m2/time | `cohort.bdall->m_vegs.deadn` (src/Runner.cpp:1645) | `cohort.bdall->y_vegs.deadn` (src/Runner.cpp:1649) | src/WildFire.cpp:425, src/Cohort.cpp:801 |
| `DWDC` | config/output_spec.csv:26, g/m2/time | `cohort.bdall->m_sois.wdebrisc` (src/Runner.cpp:1880) | `cohort.bdall->y_sois.wdebrisc` (src/Runner.cpp:1889) | zeroed by fire (src/WildFire.cpp:303); refilled by falling standing dead (src/Soil_Bgc.cpp:814) |
| `DWDN` | config/output_spec.csv:27, g/m2/time | `cohort.bdall->m_sois.wdebrisn` (src/Runner.cpp:1911) | `cohort.bdall->y_sois.wdebrisn` (src/Runner.cpp:1915) | src/WildFire.cpp:304, src/Soil_Bgc.cpp:1031 |
| `RHDWD` | config/output_spec.csv:75, g/m2/time | block at src/Runner.cpp:4528 | same block | respiration of the woody debris pool, `del_soi2a.rhwdeb` (src/Soil_Bgc.cpp:671); documented by the soil topic |
| `YSD` | config/output_spec.csv:132, Years | not available (`invalid`) | `cohort.cd.yrsdist` (src/Runner.cpp:6835) | reset to 0 by a fire (src/Cohort.cpp:818) |

`DEADN`, `DWDC` and `DWDN` are pools written from state members, yet their units in the specification read `g/m2/time`; `DEADC` reads `g/m2` (config/output_spec.csv:17-18, config/output_spec.csv:26-27).

No output variable carries the fire inputs themselves (interval, severity, day or area of burn): a search of `config/output_spec.csv` for `fire`, `FRI` and `sev` finds only the rows above.

### Calibration JSON outputs

When the calibration controller is active the same quantities are written to JSON.

| Key | Written from | Line |
|---|---|---|
| `DsbModule` | `md->get_dsbmodule()` | src/Runner.cpp:440, src/Runner.cpp:685 |
| `YearsSinceDisturb` | `cohort.cd.yrsdist` | src/Runner.cpp:527 |
| `Burnthick` | `year_fd[month].fire_soid.burnthick` | src/Runner.cpp:528 |
| `BurnVeg2AirC`, `BurnVeg2AirN` | `year_fd[month].fire_v2a.orgc`, `.orgn` | src/Runner.cpp:529-530 |
| `BurnVeg2SoiAbvVegC`, `BurnVeg2SoiBlwVegC` | `year_fd[month].fire_v2soi.abvc`, `.blwc` | src/Runner.cpp:531-532 |
| `BurnVeg2SoiAbvVegN`, `BurnVeg2SoiBlwVegN` | `year_fd[month].fire_v2soi.abvn`, `.blwn` | src/Runner.cpp:533-534 |
| `BurnSoi2AirC`, `BurnSoi2AirN` | `year_fd[month].fire_soi2a.orgc`, `.orgn` | src/Runner.cpp:535-536 |
| `BurnAir2SoilN` | `year_fd[month].fire_a2soi.orgn` | src/Runner.cpp:537 |
| `BurnAbvVeg2DeadC`, `BurnAbvVeg2DeadN` | `year_fd[month].fire_v2dead.vegC`, `.strN` | src/Runner.cpp:538-539 |
| `WoodyDebrisC`, `WoodyDebrisN` | `bdall->m_sois.wdebrisc`, `.wdebrisn` | src/Runner.cpp:481-482 |
| `D2WoodyDebrisC`, `D2WoodyDebrisN` | `bdall->m_v2soi.d2wdebrisc`, `.d2wdebrisn` | src/Runner.cpp:486-487 |

The yearly JSON holds a `Fire` block with the twelve monthly values of each flux (src/Runner.cpp:777-788) and their yearly sums accumulated from `year_fd` (src/Runner.cpp:791-802). Unlike the yearly NetCDF branch, the yearly JSON sums `year_fd` for every flux and does not read the cleared `cohort.fd`.

### Restart variables

Two fire-related states cross stage boundaries in the restart file: `firea2sorgn`, the nitrogen return flux (src/Cohort.cpp:1393, src/WildFire.cpp:120-122, include/RestartData.h:57), and `yrsdist` (src/Cohort.cpp:1396, src/Vegetation.cpp:166, include/RestartData.h:60). The standing dead start values `deadc0` and `deadn0` are declared in the vegetation state (include/states.h:82-83); whether they are in the restart file belongs to the restart topic and was not checked here.
