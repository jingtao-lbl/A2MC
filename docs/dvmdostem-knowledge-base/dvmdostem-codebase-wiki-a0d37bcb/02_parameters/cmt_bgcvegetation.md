**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_bgcvegetation.txt` (vegetation carbon and nitrogen process parameters, allocation fractions, carbon-to-nitrogen ratios and initial vegetation pools), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-18

# cmt_bgcvegetation.txt: vegetation carbon and nitrogen parameters and initial pools

## 1. What this file is

`cmt_bgcvegetation.txt` holds the fixed (not calibrated) parameters of photosynthesis, plant respiration, nitrogen uptake and allocation, the tissue carbon-to-nitrogen ratios, and the initial vegetation carbon and nitrogen. It is read by `CohortLookup::assignBgc4Vegetation`, which expects **33 data lines** per community type (src/CohortLookup.cpp:302-304). All 33 are per-plant-type lines of 10 values, read with `pfll2data_pft` (src/CohortLookup.cpp:308-340).

This is the only parameter file with consistency checks: after reading, the routine verifies the allocation fractions and their agreement with the initial carbon (src/CohortLookup.cpp:343-410). Section 7 gives the rules.

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_bgcvegetation.txt:438-472. The line of plant-type names at parameters/cmt_bgcvegetation.txt:439 is a comment and is not read by the model.

**Label consistency across community types.** The name before the colon is identical at every one of the 33 positions in all 37 community-type blocks of the file.

**Labels and members use different naming in this file.** The file writes the compartment as a trailing letter, `l`, `w`, `r` for leaf, wood and root; the code uses the indices `I_leaf`, `I_stem`, `I_root` (include/cohortconst.h:9), so `w` is the stem compartment. The file writes `cneven` where the code writes `c2n`. The table gives every pairing.

The first 25 members are copied into the `bgcpar` structure of each plant type's `Vegetation_Bgc` by `initializeParameter` (src/Vegetation_Bgc.cpp:69-95); the last 8 are initial states read by `initializeState` (src/Vegetation_Bgc.cpp:116-128).

## 2. Summary table

All lines are per plant type (10 values).

| # | File line (CMT20) | Label in file | `CohortLookup` member | Read at | Copied to |
|---|---|---|---|---|---|
| 1 | 440 | `kc` | `kc[]` | src/CohortLookup.cpp:308 | `bgcpar.kc`, src/Vegetation_Bgc.cpp:71 |
| 2 | 441 | `ki` | `ki[]` | src/CohortLookup.cpp:309 | `bgcpar.ki`, src/Vegetation_Bgc.cpp:72 |
| 3 | 442 | `tmin` | `tmin[]` | src/CohortLookup.cpp:310 | `bgcpar.tmin`, src/Vegetation_Bgc.cpp:73 |
| 4 | 443 | `toptmin` | `toptmin[]` | src/CohortLookup.cpp:311 | `bgcpar.toptmin`, src/Vegetation_Bgc.cpp:74 |
| 5 | 444 | `toptmax` | `toptmax[]` | src/CohortLookup.cpp:312 | `bgcpar.toptmax`, src/Vegetation_Bgc.cpp:75 |
| 6 | 445 | `tmax` | `tmax[]` | src/CohortLookup.cpp:313 | `bgcpar.tmax`, src/Vegetation_Bgc.cpp:76 |
| 7 | 446 | `raq10a0` | `raq10a0[]` | src/CohortLookup.cpp:314 | `bgcpar.raq10a0`, src/Vegetation_Bgc.cpp:77 |
| 8 | 447 | `raq10a1` | `raq10a1[]` | src/CohortLookup.cpp:315 | `bgcpar.raq10a1`, src/Vegetation_Bgc.cpp:78 |
| 9 | 448 | `raq10a2` | `raq10a2[]` | src/CohortLookup.cpp:316 | `bgcpar.raq10a2`, src/Vegetation_Bgc.cpp:79 |
| 10 | 449 | `raq10a3` | `raq10a3[]` | src/CohortLookup.cpp:317 | `bgcpar.raq10a3`, src/Vegetation_Bgc.cpp:80 |
| 11 | 450 | `knuptake` | `knuptake[]` | src/CohortLookup.cpp:318 | `bgcpar.knuptake`, src/Vegetation_Bgc.cpp:81 |
| 12 | 451 | `cpartl` | `cpart[I_leaf][]` | src/CohortLookup.cpp:319 | `bgcpar.cpart[0]`, src/Vegetation_Bgc.cpp:84 |
| 13 | 452 | `cpartw` | `cpart[I_stem][]` | src/CohortLookup.cpp:320 | `bgcpar.cpart[1]`, src/Vegetation_Bgc.cpp:84 |
| 14 | 453 | `cpartr` | `cpart[I_root][]` | src/CohortLookup.cpp:321 | `bgcpar.cpart[2]`, src/Vegetation_Bgc.cpp:84 |
| 15 | 454 | `initcnevenl` | `initc2neven[I_leaf][]` | src/CohortLookup.cpp:322 | `bgcpar.c2neven[0]`, src/Vegetation_Bgc.cpp:91 |
| 16 | 455 | `initcnevenw` | `initc2neven[I_stem][]` | src/CohortLookup.cpp:323 | `bgcpar.c2neven[1]`, src/Vegetation_Bgc.cpp:91 |
| 17 | 456 | `initcnevenr` | `initc2neven[I_root][]` | src/CohortLookup.cpp:324 | `bgcpar.c2neven[2]`, src/Vegetation_Bgc.cpp:91 |
| 18 | 457 | `cnevenbl` | `c2nb[I_leaf][]` | src/CohortLookup.cpp:325 | `bgcpar.c2nb[0]`, src/Vegetation_Bgc.cpp:90 |
| 19 | 458 | `cnevenbw` | `c2nb[I_stem][]` | src/CohortLookup.cpp:326 | `bgcpar.c2nb[1]`, src/Vegetation_Bgc.cpp:90 |
| 20 | 459 | `cnevenbr` | `c2nb[I_root][]` | src/CohortLookup.cpp:327 | `bgcpar.c2nb[2]`, src/Vegetation_Bgc.cpp:90 |
| 21 | 460 | `cnevenminl` | `c2nmin[I_leaf][]` | src/CohortLookup.cpp:328 | `bgcpar.c2nmin[0]`, src/Vegetation_Bgc.cpp:92 |
| 22 | 461 | `cnevenminw` | `c2nmin[I_stem][]` | src/CohortLookup.cpp:329 | `bgcpar.c2nmin[1]`, src/Vegetation_Bgc.cpp:92 |
| 23 | 462 | `cnevenminr` | `c2nmin[I_root][]` | src/CohortLookup.cpp:330 | `bgcpar.c2nmin[2]`, src/Vegetation_Bgc.cpp:92 |
| 24 | 463 | `cnevena` | `c2na[]` | src/CohortLookup.cpp:331 | `bgcpar.c2na`, src/Vegetation_Bgc.cpp:87 |
| 25 | 464 | `labncon` | `labncon[]` | src/CohortLookup.cpp:332 | `bgcpar.labncon`, src/Vegetation_Bgc.cpp:95 |
| 26 | 465 | `initvegcl` | `initvegc[I_leaf][]` | src/CohortLookup.cpp:333 | `bd->m_vegs.c[0]`, src/Vegetation_Bgc.cpp:120 |
| 27 | 466 | `initvegcw` | `initvegc[I_stem][]` | src/CohortLookup.cpp:334 | `bd->m_vegs.c[1]`, src/Vegetation_Bgc.cpp:120 |
| 28 | 467 | `initvegcr` | `initvegc[I_root][]` | src/CohortLookup.cpp:335 | `bd->m_vegs.c[2]`, src/Vegetation_Bgc.cpp:120 |
| 29 | 468 | `initvegnl` | `initvegn[I_leaf][]` | src/CohortLookup.cpp:336 | `bd->m_vegs.strn[0]`, src/Vegetation_Bgc.cpp:122 |
| 30 | 469 | `initvegnw` | `initvegn[I_stem][]` | src/CohortLookup.cpp:337 | `bd->m_vegs.strn[1]`, src/Vegetation_Bgc.cpp:122 |
| 31 | 470 | `initvegnr` | `initvegn[I_root][]` | src/CohortLookup.cpp:338 | `bd->m_vegs.strn[2]`, src/Vegetation_Bgc.cpp:122 |
| 32 | 471 | `initdeadc` | `initdeadc[]` | src/CohortLookup.cpp:339 | `bd->m_vegs.deadc`, src/Vegetation_Bgc.cpp:127 |
| 33 | 472 | `initdeadn` | `initdeadn[]` | src/CohortLookup.cpp:340 | `bd->m_vegs.deadn`, src/Vegetation_Bgc.cpp:128 |

The members are declared at include/CohortLookup.h:173-205 and 237-240. No line of this block carries a description after the colon except `cnevena` (parameters/cmt_bgcvegetation.txt:463), so the units below come from the code.

## 3. Photosynthesis

### 3.1 `kc` (line 440)

- **Read into:** `kc[]` (src/CohortLookup.cpp:308), then `bgcpar.kc` (src/Vegetation_Bgc.cpp:71).
- **Units:** not stated for the parameter. It is added to `ci`, which is the atmospheric carbon dioxide concentration times a factor between 0 and 1 (src/Vegetation_Bgc.cpp:859), and the routine's comment says carbon dioxide "should be ppm" (src/Vegetation_Bgc.cpp:847). The header calls it the "parameter for f(CO2) in GPP" (include/CohortLookup.h:173-174).
- **Used:** the half-saturation constant for carbon dioxide in $gpp = cmax \cdot foliage \cdot c_i / (kc + c_i)$ (src/Vegetation_Bgc.cpp:863).

### 3.2 `ki` (line 441)

- **Read into:** `ki[]` (src/CohortLookup.cpp:309), then `bgcpar.ki` (src/Vegetation_Bgc.cpp:72).
- **Units:** not stated for the parameter. It is added to `par`, described in the routine as "photosynthetically active radiation in J/m2/s" (src/Vegetation_Bgc.cpp:846). The header calls it the "parameter for f(par) in GPP" (include/CohortLookup.h:176-177).
- **Used:** the half-saturation constant for light, `fpar = par / (ki + par)` (src/Vegetation_Bgc.cpp:861), multiplied into production (src/Vegetation_Bgc.cpp:864).

### 3.3 `tmin` (line 442)

- **Read into:** `tmin[]` (src/CohortLookup.cpp:310), then `bgcpar.tmin` (src/Vegetation_Bgc.cpp:73).
- **Units:** the same as the air temperature it is compared with (src/Vegetation_Bgc.cpp:218, 932); not stated for the parameter. The header calls the group "parameter for f(tair) in GPP" (include/CohortLookup.h:179-183).
- **Used:** in `getTempFactor4GPP`. The temperature factor is zero at or below `tmin` and at or above `tmax` (src/Vegetation_Bgc.cpp:932-933), one between the previous optimum temperature and `toptmax` (src/Vegetation_Bgc.cpp:935-936), and otherwise $\frac{(T - tmin)(T - tmax)}{(T - tmin)(T - tmax) - base^2}$, where `base` is the distance from the previous optimum or from `toptmax` (src/Vegetation_Bgc.cpp:938-945).
- **Also used as a fallback:** when no previous-year record exists, both the previous optimum temperature and the previous growing-time normalizer are set to `(tmin + tmax) / 2` (src/Vegetation_Bgc.cpp:213-214, 248-249).

### 3.4 `toptmin` (line 443): read and copied, but not used

- **Read into:** `toptmin[]` (src/CohortLookup.cpp:311), then `bgcpar.toptmin` (src/Vegetation_Bgc.cpp:74).
- **Units:** not stated in source.
- **Used: nowhere.** A search of `src/` for `toptmin` finds only the read and the copy. The temperature function takes its lower optimum from the running mean of previous years' optimum temperatures, passed in as `prev_topt` (src/Vegetation_Bgc.cpp:206-218, 918-919), not from this parameter. **This parameter does not affect the simulation at this commit.**

### 3.5 `toptmax` (line 444)

- **Read into:** `toptmax[]` (src/CohortLookup.cpp:312), then `bgcpar.toptmax` (src/Vegetation_Bgc.cpp:75).
- **Units:** as for `tmin`.
- **Used:** the upper end of the range in which the temperature factor is one, and the reference point of `base` above that range (src/Vegetation_Bgc.cpp:935, 942).

### 3.6 `tmax` (line 445)

- **Read into:** `tmax[]` (src/CohortLookup.cpp:313), then `bgcpar.tmax` (src/Vegetation_Bgc.cpp:76).
- **Units:** as for `tmin`.
- **Used:** the upper temperature limit of photosynthesis (src/Vegetation_Bgc.cpp:932, 944-945), and in the fallback of section 3.3.
- **No ordering check:** nothing verifies `tmin < toptmax < tmax`. In community type 20 the third column has `tmax` of 22.0 while `toptmax` is 23.0 (parameters/cmt_bgcvegetation.txt:444-445), so for that plant type the factor is zero from 22 degrees upward and the `toptmax` value is never reached.

## 4. Respiration and nitrogen uptake

### 4.1 `raq10a0`, `raq10a1`, `raq10a2`, `raq10a3` (lines 446 to 449)

- **Read into:** `raq10a0[]` to `raq10a3[]` (src/CohortLookup.cpp:314-317), then `bgcpar.raq10a0` to `bgcpar.raq10a3` (src/Vegetation_Bgc.cpp:77-80).
- **Units:** coefficients of a cubic polynomial in air temperature; units not stated in source. The header comment above them reads "parameter for f(tair) in nuptake" (include/CohortLookup.h:185-189), which names only one of their two uses.
- **Used:** in `getRaq10`, $q_{10} = a_0 + a_1 T + a_2 T^2 + a_3 T^3$ and the factor is $q_{10}^{T/10}$ (src/Vegetation_Bgc.cpp:962-970). The factor is stored as `bd->m_vegd.raq10` (src/Vegetation_Bgc.cpp:221) and multiplies maintenance respiration (src/Vegetation_Bgc.cpp:386, 883-884) as well as nitrogen uptake (src/Vegetation_Bgc.cpp:500, 1057).

### 4.2 `knuptake` (line 450)

- **Read into:** `knuptake[]` (src/CohortLookup.cpp:318), then `bgcpar.knuptake` (src/Vegetation_Bgc.cpp:81).
- **Units:** not stated in source. Header: "parameter for root-zone water/avln in nuptake" (include/CohortLookup.h:191-192).
- **Used:** passed as `kn1` to `getNuptake` (src/Vegetation_Bgc.cpp:498-503). There the soil condition factor $x$ is the mean root-zone moisture factor times available nitrogen over liquid water, and uptake is $x / (kn1 + x)$ before the root, foliage, temperature and `nmax` factors (src/Vegetation_Bgc.cpp:1048-1062). Used for vascular plant types only (src/Vegetation_Bgc.cpp:495) and only with nitrogen feedback on (src/Vegetation_Bgc.cpp:492).

## 5. Allocation and carbon-to-nitrogen ratios

### 5.1 `cpartl`, `cpartw`, `cpartr` (lines 451 to 453)

- **Read into:** `cpart[I_leaf][]`, `cpart[I_stem][]`, `cpart[I_root][]` (src/CohortLookup.cpp:319-321), then `bgcpar.cpart[i]` (src/Vegetation_Bgc.cpp:83-85).
- **Units:** dimensionless fractions; the header says "biomass C partioning fraction" (include/CohortLookup.h:195).
- **Enforced by the reader:** the three must sum to one, or to exactly zero, for each plant type, and must be in proportion to the three `initvegc` values (section 7).
- **Used:** when production cannot cover maintenance respiration, each compartment's share of production is `gpp_all * cpart[i] / cpart_all` (src/Vegetation_Bgc.cpp:412-417). When carbon is available, leaves are served first and the remainder is split between stem and root in the ratio of their two fractions (src/Vegetation_Bgc.cpp:443-459); a plant type whose stem and root fractions are both zero sends the remainder to leaves (src/Vegetation_Bgc.cpp:460-465). A fraction of zero also switches off the compartment in the nitrogen-limited calculations (src/Vegetation_Bgc.cpp:615, 636, 673, 686).

### 5.2 `initcnevenl`, `initcnevenw`, `initcnevenr` (lines 454 to 456)

- **Read into:** `initc2neven[I_leaf][]`, `initc2neven[I_stem][]`, `initc2neven[I_root][]` (src/CohortLookup.cpp:322-324), then `bgcpar.c2neven[i]` (src/Vegetation_Bgc.cpp:91). The label says `cneven`; the member says `c2neven`.
- **Units:** a carbon-to-nitrogen ratio; units not stated in source. The header groups them as "parameters for tissue C/N ratios at optimal states ('cneven')" (include/CohortLookup.h:197-198).
- **Used:** `bgcpar.c2neven[i]` converts production into nitrogen demand, `nrequire[i] = innpp[i] / c2neven[i]` (src/Vegetation_Bgc.cpp:586-589), and sets structural nitrogen uptake (src/Vegetation_Bgc.cpp:689).
- **These values are short-lived.** `bgcpar.c2neven` is recomputed from `c2nb`, `c2na` and `c2nmin` at the end of every simulated year (section 5.3), so the `initcneven` lines govern only until the first December. They are also replaced when a run starts from restart data (src/Vegetation_Bgc.cpp:151).

### 5.3 `cnevenbl`, `cnevenbw`, `cnevenbr` (lines 457 to 459)

- **Read into:** `c2nb[I_leaf][]`, `c2nb[I_stem][]`, `c2nb[I_root][]` (src/CohortLookup.cpp:325-327), then `bgcpar.c2nb[i]` (src/Vegetation_Bgc.cpp:90).
- **Units:** a carbon-to-nitrogen ratio; units not stated in source.
- **Used:** in `adapt_c2n_ratio_with_co2`, called for each present plant type when the month index is 11 (src/Cohort.cpp:724-725). When annual potential evapotranspiration is positive, $c2neven_i = c2nb_i + c2na \cdot (EET/PET)$; otherwise $c2neven_i = c2nb_i$ (src/Vegetation_Bgc.cpp:986-991). The result is raised to `c2nmin` if below it (src/Vegetation_Bgc.cpp:993-995), then multiplied by $1 + dc2n \cdot (CO_2 - CO_{2,init})$ (src/Vegetation_Bgc.cpp:997-998).
- **Two constants in that last step are not parameters:** `dc2n` is set to 0.000519 in the constructor (src/Vegetation_Bgc.cpp:57), and the caller passes 0.0 as the initial carbon dioxide (src/Cohort.cpp:725), so the multiplier is $1 + 0.000519 \cdot CO_2$ with the current annual concentration.

### 5.4 `cnevenminl`, `cnevenminw`, `cnevenminr` (lines 460 to 462)

- **Read into:** `c2nmin[I_leaf][]`, `c2nmin[I_stem][]`, `c2nmin[I_root][]` (src/CohortLookup.cpp:328-330), then `bgcpar.c2nmin[i]` (src/Vegetation_Bgc.cpp:92).
- **Units:** a carbon-to-nitrogen ratio; units not stated in source. Header: "these 3 are for adjusting 'cneven' with atm. CO2" (include/CohortLookup.h:199-200).
- **Used:** the floor applied to the recomputed ratio before the carbon dioxide multiplier (src/Vegetation_Bgc.cpp:993-995). Because the multiplier comes after the floor, the final ratio can exceed the floor but the floor is not re-applied.

### 5.5 `cnevena` (line 463)

- **Read into:** `c2na[]` (src/CohortLookup.cpp:331), then `bgcpar.c2na` (src/Vegetation_Bgc.cpp:87). One value per plant type, shared by its three compartments.
- **Units:** not stated in source. The file says "for eet/pet adjusting (0.0 for none)" (parameters/cmt_bgcvegetation.txt:463).
- **Used:** the slope on the ratio of annual actual to potential evapotranspiration in the equation of section 5.3 (src/Vegetation_Bgc.cpp:988).
- **Order in the file:** this line comes after the three `cnevenmin` lines, although the header declares `c2na` between `c2nmin` and `c2nb` (include/CohortLookup.h:199-202). The reader follows the file order shown here (src/CohortLookup.cpp:325-331).

### 5.6 `labncon` (line 464)

- **Read into:** `labncon[]` (src/CohortLookup.cpp:332), then `bgcpar.labncon` (src/Vegetation_Bgc.cpp:95).
- **Units:** dimensionless ratio of labile to structural nitrogen, as the code uses it. Header: "a parameter to estimate plant labile N uptake" (include/CohortLookup.h:204-205).
- **Used:** caps labile nitrogen. If the nitrogen surplus is at most `labncon * nstruc`, labile uptake is whatever uptake is left after structural uptake; otherwise it is reduced to `labncon * nstruc` minus the labile nitrogen already present (src/Vegetation_Bgc.cpp:715-727).

## 6. Initial pools

### 6.1 `initvegcl`, `initvegcw`, `initvegcr` (lines 465 to 467)

- **Read into:** `initvegc[I_leaf][]`, `initvegc[I_stem][]`, `initvegc[I_root][]` (src/CohortLookup.cpp:333-335).
- **Units:** not stated at the declaration, whose comment reads "or, target value for calibration" (include/CohortLookup.h:237). The reader's comment calls them "the measured values from literature" (src/CohortLookup.cpp:346-347).
- **Used:** the starting carbon of each compartment, `bd->m_vegs.c[i]` (src/Vegetation_Bgc.cpp:119-120), and the reference for the consistency check on `cpart` (src/CohortLookup.cpp:383-391).

### 6.2 `initvegnl`, `initvegnw`, `initvegnr` (lines 468 to 470)

- **Read into:** `initvegn[I_leaf][]`, `initvegn[I_stem][]`, `initvegn[I_root][]` (src/CohortLookup.cpp:336-338).
- **Units:** not stated in source.
- **Used, with a split the label does not show:** each compartment's structural nitrogen starts at 95 percent of the file value (src/Vegetation_Bgc.cpp:121-122), and the plant's labile nitrogen starts at 5 percent of the sum of the three file values (src/Vegetation_Bgc.cpp:123, 126). The total starting plant nitrogen therefore equals the sum of the three lines.

### 6.3 `initdeadc` (line 471)

- **Read into:** `initdeadc[]` (src/CohortLookup.cpp:339).
- **Units:** not stated in source.
- **Used:** the starting standing dead carbon, `bd->m_vegs.deadc` (src/Vegetation_Bgc.cpp:127).

### 6.4 `initdeadn` (line 472)

- **Read into:** `initdeadn[]` (src/CohortLookup.cpp:340).
- **Units:** not stated in source.
- **Used:** the starting standing dead nitrogen, `bd->m_vegs.deadn` (src/Vegetation_Bgc.cpp:128).

## 7. The two checks the reader enforces on this file

Both run for every one of the ten plant types each time the file is read, and a failure of either throws `std::runtime_error("Problem with initial parameter files!")` after logging `Problem with cmt_bgcvegetation.txt!!` (src/CohortLookup.cpp:406-409).

1. **Sum of the fractions.** `cpartl + cpartw + cpartr` must be almost equal to 1.0 or to 0.0 (src/CohortLookup.cpp:374-379), where "almost equal" allows a relative difference of twice the double-precision machine epsilon (src/TEMUtilityFunctions.cpp:34-52). An unused plant type column must therefore carry three zeros, as columns 8 to 10 of community type 20 do (parameters/cmt_bgcvegetation.txt:451-453).
2. **Proportion to the initial carbon.** For each compartment, $100 \cdot \left| cpart_j \cdot C_{sum} - initvegc_j \right| / C_{sum}$ must not exceed 0.1, with $C_{sum}$ the sum of the three `initvegc` values of the plant type (src/CohortLookup.cpp:383-391).

A worked case from community type 20, first column: `initvegc` is 397.148, 1767.960 and 203.433 (parameters/cmt_bgcvegetation.txt:465-467), summing to 2368.541, and `cpart` is 0.168, 0.746 and 0.086 (parameters/cmt_bgcvegetation.txt:451-453). For the leaf, $0.168 \cdot 2368.541 = 397.915$, a difference of 0.767, which is 0.032 percent of the sum and passes.

**Practical consequence for calibration.** Because of check 2, the allocation fractions cannot be varied freely: changing a `cpart` value by more than 0.001 in absolute terms without changing the `initvegc` values breaks the 0.1 percent rule, and the run stops at start-up. The two sets of lines must be changed together.

## 8. Findings for this file

1. **One parameter is read but never used:** `toptmin` (section 3.4).
2. **Label and member names differ systematically but consistently:** `cpartw` is the stem; `initcneven*` is `initc2neven`; `cnevenb*` is `c2nb`; `cnevenmin*` is `c2nmin`; `cnevena` is `c2na` (table in section 2). No label is attached to the wrong member.
3. **The `initcneven` lines have effect only until the first year ends** (section 5.2), after which the ratio is rebuilt from `cnevenb`, `cnevena` and `cnevenmin` (src/Vegetation_Bgc.cpp:986-998). In community type 20 the `initcneven` and `cnevenb` lines hold identical values (parameters/cmt_bgcvegetation.txt:454-459).
4. **The header comment of the `raq10a*` members names only nitrogen uptake** (include/CohortLookup.h:185); the code also uses the factor for maintenance respiration (src/Vegetation_Bgc.cpp:386).
5. **The initial nitrogen lines are split 95 to 5 between structural and labile pools** (section 6.2).
6. **Source-enforced constraints:** only the two checks of section 7. No ordering of the four temperature parameters is checked, and no sign or range of any other value.
7. **`knuptake`, `labncon` and the carbon-to-nitrogen parameters act only with nitrogen feedback on**; the uptake and demand code is inside `if(nfeed)` (src/Vegetation_Bgc.cpp:492).
8. **The sensitivity of the carbon-to-nitrogen ratio to carbon dioxide, 0.000519, is a constant in the constructor** (src/Vegetation_Bgc.cpp:57), not a parameter-file value.

## 9. Reading order, for anyone writing this file by program

The 33 data lines of a block must appear in exactly the order of the table in section 2 (src/CohortLookup.cpp:308-340), each with 10 numeric values. For every plant type column, the three `cpart` values must sum to one or all be zero, and must equal the three `initvegc` values divided by their sum to within 0.1 percent of that sum (section 7); a file that fails either rule stops the run with an exception rather than with the count message used for a wrong number of lines.
