**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_envground.txt` (snow albedo, soil water limits, the physical properties of moss and organic soil layers, the surface temperature factors, and the initial snow and soil temperature and moisture), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-19

# cmt_envground.txt: ground environment parameters

## 1. What this file is

`cmt_envground.txt` holds the physical parameters of the snow and soil: snow albedo limits, limits on transpiration and soil evaporation, the thermal conductivity, porosity, bulk density and hydraulic conductivity of moss, fibric and humic layers, the summer and winter factors that convert air temperature to ground surface temperature, and initial temperature and moisture profiles. It is read by `CohortLookup::assignEnv4Ground`, which expects **41 data lines** per community type (src/CohortLookup.cpp:418-420). All 41 are single-value lines read with `pfll2data`: 21 single calls, then two loops of a literal 10 for the initial soil temperature and moisture profiles (src/CohortLookup.cpp:424-452). There is no per-plant-type data and no line of plant-type names.

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_envground.txt:520-561.

**Label consistency across community types.** The name before the colon is identical at every one of the 41 positions in all 37 community-type blocks of the file.

**Labels use parentheses where members use suffixes.** The file writes `tcsolid(m)`, `tcsolid(f)`, `tcsolid(h)` for moss, fibric and humic; the members are `tcsolid_moss`, `tcsolid_f`, `tcsolid_h`. The file writes `porosity(...)`; the members are `poro_...`. The file writes `nfactor(s)` and `nfactor(w)`; the members are `nfactor_s` and `nfactor_w`.

**Of the 41 lines, 25 have no effect on the simulation at this commit:** `drainmax`, the three `bulkden` lines, `initsnwtem`, the ten `initts` lines and the ten `initvwc` lines. Sections 3 to 7 give the evidence for each.

## 2. Summary table

| # | File line (CMT20) | Label in file | `CohortLookup` member | Read at | First use |
|---|---|---|---|---|---|
| 1 | 521 | `snwalbmax` | `snwalbmax` | src/CohortLookup.cpp:424 | `snowenvpar.albmax`, src/Snow_Env.cpp:232 |
| 2 | 522 | `snwalbmin` | `snwalbmin` | src/CohortLookup.cpp:425 | `snowenvpar.albmin`, src/Snow_Env.cpp:233 |
| 3 | 523 | `psimax` | `psimax` | src/CohortLookup.cpp:426 | `envpar.psimax`, src/Soil_Env.cpp:45 |
| 4 | 524 | `evapmin` | `evapmin` | src/CohortLookup.cpp:427 | `envpar.evapmin`, src/Soil_Env.cpp:46 |
| 5 | 525 | `drainmax` | `drainmax` | src/CohortLookup.cpp:428 | `envpar.drainmax`, src/Soil_Env.cpp:49 (not used further) |
| 6 | 526 | `rtdp4gdd` | `rtdp4gdd` | src/CohortLookup.cpp:429 | `envpar.rtdp4gdd`, src/Soil_Env.cpp:50 |
| 7 | 527 | `tcsolid(m)` | `tcsolid_moss` | src/CohortLookup.cpp:430 | src/MossLayer.cpp:29 |
| 8 | 528 | `tcsolid(f)` | `tcsolid_f` | src/CohortLookup.cpp:431 | src/OrganicLayer.cpp:27 |
| 9 | 529 | `tcsolid(h)` | `tcsolid_h` | src/CohortLookup.cpp:432 | src/OrganicLayer.cpp:42, 67 |
| 10 | 530 | `porosity(m)` | `poro_moss` | src/CohortLookup.cpp:433 | src/MossLayer.cpp:21 |
| 11 | 531 | `porosity(f)` | `poro_f` | src/CohortLookup.cpp:434 | src/OrganicLayer.cpp:21 |
| 12 | 532 | `porosity(h)` | `poro_h` | src/CohortLookup.cpp:435 | src/OrganicLayer.cpp:36, 61 |
| 13 | 533 | `bulkden(m)` | `bulkden_moss` | src/CohortLookup.cpp:436 | src/MossLayer.cpp:22 (not used further) |
| 14 | 534 | `bulkden(f)` | `bulkden_f` | src/CohortLookup.cpp:437 | src/OrganicLayer.cpp:22 (not used further) |
| 15 | 535 | `bulkden(h)` | `bulkden_h` | src/CohortLookup.cpp:438 | src/OrganicLayer.cpp:37, 62 (not used further) |
| 16 | 536 | `hksat(m)` | `hksat_moss` | src/CohortLookup.cpp:439 | src/MossLayer.cpp:36, 40, 44 |
| 17 | 537 | `hksat(f)` | `hksat_f` | src/CohortLookup.cpp:440 | src/OrganicLayer.cpp:29 |
| 18 | 538 | `hksat(h)` | `hksat_h` | src/CohortLookup.cpp:441 | src/OrganicLayer.cpp:45, 70 |
| 19 | 539 | `nfactor(s)` | `nfactor_s` | src/CohortLookup.cpp:442 | `envpar.nfactor_s`, src/Soil_Env.cpp:47 |
| 20 | 540 | `nfactor(w)` | `nfactor_w` | src/CohortLookup.cpp:443 | `envpar.nfactor_w`, src/Soil_Env.cpp:48 |
| 21 | 541 | `initsnwtem` | `initsnwtem` | src/CohortLookup.cpp:444 | none |
| 22 to 31 | 542 to 551 | `initts(0)` to `initts(9)` | `initts[0]` to `initts[9]` | src/CohortLookup.cpp:446-448 | src/Soil_Env.cpp:68 (unreachable) |
| 32 to 41 | 552 to 561 | `initvwc(0)` to `initvwc(9)` | `initvwc[0]` to `initvwc[9]` | src/CohortLookup.cpp:450-452 | src/Soil_Env.cpp:69 (unreachable) |

The members are declared at include/CohortLookup.h:102 and 125-156. Note that the file reads the ten temperatures before the ten moisture values, while the header declares `initvwc` before `initts` (include/CohortLookup.h:155-156); the file order is what matters.

## 3. Snow albedo

### 3.1 `snwalbmax` (line 521)

- **Read into:** `snwalbmax` (src/CohortLookup.cpp:424), then `snowenvpar.albmax` (src/Snow_Env.cpp:232).
- **Units:** dimensionless albedo; the header says "max. albedo of snow" (include/CohortLookup.h:125). The file gives no description (parameters/cmt_envground.txt:521).
- **Used:** in `Snow_Env::getAlbedoVis`. For a temperature of -10 or above, visible albedo is $alb_{max} - (alb_{max} - alb_{min})\cdot\frac{T + 10}{10}$, then limited to the range between the two parameters (src/Snow_Env.cpp:133-138). Below -10 the albedo is the literal 0.9, whatever the parameter (src/Snow_Env.cpp:131-132).

### 3.2 `snwalbmin` (line 522)

- **Read into:** `snwalbmin` (src/CohortLookup.cpp:425), then `snowenvpar.albmin` (src/Snow_Env.cpp:233).
- **Units:** dimensionless albedo; "min. albedo of snow" (include/CohortLookup.h:126).
- **Used:** the lower end of the same ramp and its lower bound (src/Snow_Env.cpp:134-137).

## 4. Soil water limits and the growing-season depth

### 4.1 `psimax` (line 523)

- **Read into:** `psimax` (src/CohortLookup.cpp:426), then `envpar.psimax` (src/Soil_Env.cpp:45).
- **Units:** not stated in source. The header says "max. soil matrical potential for transpiration (root water uptake)" (include/CohortLookup.h:128-129). It is compared with each layer's matric potential and saturated matric potential (src/Soil_Env.cpp:891-894), so it shares their units; in community type 20 it is -1.5e7 (parameters/cmt_envground.txt:523).
- **Used:** in the calculation of the soil water limit on transpiration. For a layer warmer than 0.01, the matric potential is bounded below by `psimax` and above by the saturated value, and the wilting factor is `(psimax - psi) / (psimax + psisat)`, with the comment "CLM3 Equation 8.11" (src/Soil_Env.cpp:890-896). The factor is weighted by root fraction (src/Soil_Env.cpp:902).

### 4.2 `evapmin` (line 524)

- **Read into:** `evapmin` (src/CohortLookup.cpp:427), then `envpar.evapmin` (src/Soil_Env.cpp:46).
- **Units:** dimensionless ratio. The header says "min. reduction of potential soil evaporation after rainfall" (include/CohortLookup.h:130-131).
- **Used:** soil evaporation is the potential rate times a ratio that falls with days since rain, $0.3 / dsr^2$, and `evapmin` is the floor of that ratio (src/Soil_Env.cpp:725, 733-739). The floor is not applied on a day when water reaching the ground is at least the potential evaporation; then the factor is the literal 0.6 (src/Soil_Env.cpp:728-729).

### 4.3 `drainmax` (line 525): read and copied, but not used

- **Read into:** `drainmax` (src/CohortLookup.cpp:428), then `envpar.drainmax` (src/Soil_Env.cpp:49).
- **Units:** not stated in source. The header says only "parameter for soil drainage" (include/CohortLookup.h:133-134); the file gives no description (parameters/cmt_envground.txt:525).
- **Used: nowhere.** A search of `src/` for `drainmax` finds the read, the copy, and nothing else. **This parameter does not affect the simulation at this commit.**

### 4.4 `rtdp4gdd` (line 526)

- **Read into:** `rtdp4gdd` (src/CohortLookup.cpp:429), then `envpar.rtdp4gdd` (src/Soil_Env.cpp:50).
- **Units:** a depth; metres by comparison with layer thickness (src/Soil_Env.cpp:371-373). The file says "root depth for estimating growing degree day" (parameters/cmt_envground.txt:526); the header says "active root depth criteria for determining thawing/freezing-derived growing season and degree-day" (include/CohortLookup.h:100-102).
- **Used:** in `updateDailySoilThermal4Growth`, the thickness-weighted mean soil temperature is taken over the top `rtdp4gdd` of soil (src/Soil_Env.cpp:369-374, 396-397). That mean decides the thawed fraction, 1 when it is at least 0.10 and 0 otherwise (src/Soil_Env.cpp:403-408), and the thawed fraction multiplies photosynthesis (src/Vegetation_Bgc.cpp:860, 866).

## 5. Layer physical properties

These twelve values are not copied into a parameter structure. They are read straight from `CohortLookup` each time a moss or organic layer object is built (src/MossLayer.cpp:9, src/OrganicLayer.cpp:9) or a fibric layer is converted to humic (src/OrganicLayer.cpp:57). Mineral layers do not use this file.

### 5.1 `tcsolid(m)`, `tcsolid(f)`, `tcsolid(h)` (lines 527 to 529)

- **Read into:** `tcsolid_moss`, `tcsolid_f`, `tcsolid_h` (src/CohortLookup.cpp:430-432), then the layer's `tcsolid` (src/MossLayer.cpp:29; src/OrganicLayer.cpp:27, 42, 67).
- **Units:** watts per metre per kelvin; the file says "Soil thermal conductivity for moss (W/mK)" and likewise for fibric and humic (parameters/cmt_envground.txt:527-529). The header says "Solid thermal conductivity parameters" (include/CohortLookup.h:136-137).
- **Used:** in `SoilLayer::derivePhysicalProperty`, the saturated unfrozen, saturated frozen and dry conductivities are geometric means, $tcsolid^{1 - poro} \cdot tc_x^{poro}$ with $tc_x$ the conductivity of liquid water, ice or air (src/SoilLayer.cpp:131-133).

### 5.2 `porosity(m)`, `porosity(f)`, `porosity(h)` (lines 530 to 532)

- **Read into:** `poro_moss`, `poro_f`, `poro_h` (src/CohortLookup.cpp:433-435), then the layer's `poro` (src/MossLayer.cpp:21; src/OrganicLayer.cpp:21, 36, 61).
- **Units:** dimensionless volume fraction; "porosity for moss layers" and likewise (parameters/cmt_envground.txt:530-532).
- **Used:** widely. It sets the layer's minimum and maximum liquid and maximum ice content (src/SoilLayer.cpp:127-129), the exponent of the conductivity means above (src/SoilLayer.cpp:131-133), the solid share of heat capacity (src/SoilLayer.cpp:19-30), and the saturation used throughout the hydrology (for example src/Richards.cpp:299, src/Soil_Env.cpp:1197). The fire moisture test also compares water content with `vsmburn` times porosity (src/WildFire.cpp:622).

### 5.3 `bulkden(m)`, `bulkden(f)`, `bulkden(h)` (lines 533 to 535): read and stored, but not used

- **Read into:** `bulkden_moss`, `bulkden_f`, `bulkden_h` (src/CohortLookup.cpp:436-438), then the layer's `bulkden` (src/MossLayer.cpp:22; src/OrganicLayer.cpp:22, 37, 62).
- **Units:** the file says grams per cubic metre, "bulk density for moss (g/m3)" (parameters/cmt_envground.txt:533-535), and the assignments carry the comment `// g/m3` (src/MossLayer.cpp:22, src/OrganicLayer.cpp:22). The declaration of the layer member says "the kg solid/ volume of whole layer" (include/Layer.h:50). The two comments disagree on the mass unit.
- **Used: nowhere for moss and organic layers.** A search of `src/` for `bulkden` finds, besides the reads and these assignments, only `MineralLayer`, which computes its own value from porosity, `bulkden = 2700 * (1 - poro)`, and uses it for dry thermal conductivity (src/MineralLayer.cpp:56-58, 86-101). No code reads the `bulkden` of a moss or organic layer. **These three parameters do not affect the simulation at this commit.**

### 5.4 `hksat(m)`, `hksat(f)`, `hksat(h)` (lines 536 to 538)

- **Read into:** `hksat_moss`, `hksat_f`, `hksat_h` (src/CohortLookup.cpp:439-441), then the layer's `hksat` (src/MossLayer.cpp:36, 40, 44; src/OrganicLayer.cpp:29, 45, 70).
- **Units:** millimetres per second according to the comments at the moss assignments (src/MossLayer.cpp:36). The file marks its own unit as uncertain, "hydraulic conductivity at saturation for moss (mm/s?)", and gives none for fibric and humic (parameters/cmt_envground.txt:536-538).
- **Used, for the fibric and humic values:** as the saturated conductivity in the soil water solver (src/Richards.cpp:310) and in the limit on infiltration through partly frozen surface layers (src/Soil_Env.cpp:578).
- **`hksat(m)` is stored and never read.** Those two lines are the only reads of a layer's `hksat` in `src/`, and neither reaches a moss layer: the soil water domain starts at the first fibric layer (src/Soil_Env.cpp:494), which is where the infiltration loop begins (src/Soil_Env.cpp:571-578), and the Richards routine skips moss layers before it builds its column (src/Richards.cpp:56-61).
- **The moss type does not select a conductivity.** The three branches of the `MossLayer` constructor, for moss type 1, 2 and other, all assign the same `hksat_moss`; they differ only in the saturated matric potential (src/MossLayer.cpp:35-47).

## 6. Surface temperature factors

### 6.1 `nfactor(s)` (line 539)

- **Read into:** `nfactor_s` (src/CohortLookup.cpp:442), then `envpar.nfactor_s` (src/Soil_Env.cpp:47).
- **Units:** dimensionless multiplier on the driving temperature; "Summer nfactor" (parameters/cmt_envground.txt:539, include/CohortLookup.h:139-140).
- **Used:** the daily factor is set to the summer value first (src/Cohort.cpp:501), and the ground surface temperature is the driving temperature times the factor (src/Soil_Env.cpp:252).

### 6.2 `nfactor(w)` (line 540)

- **Read into:** `nfactor_w` (src/CohortLookup.cpp:443), then `envpar.nfactor_w` (src/Soil_Env.cpp:48).
- **Units:** dimensionless multiplier; "Winter nfactor" (parameters/cmt_envground.txt:540).
- **Used:** replaces the summer value on a day when the driving temperature is at or below zero (src/Cohort.cpp:502-505). The switch between the two is therefore by the sign of the daily temperature, not by calendar season.

## 7. Initial snow and soil state: none of these 21 lines is used

### 7.1 `initsnwtem` (line 541): read, never used

- **Read into:** `initsnwtem` (src/CohortLookup.cpp:444).
- **Units:** degrees Celsius; "initial snow temperature (oC)" (parameters/cmt_envground.txt:541).
- **Used: nowhere.** A search of `src/` and `include/` for `initsnwtem` finds only the read and the declaration (include/CohortLookup.h:152). **This parameter does not affect the simulation.**

### 7.2 `initts(0)` to `initts(9)` (lines 542 to 551): read, used only in unreachable code

- **Read into:** `initts[i]` for `i` from 0 to 9 (src/CohortLookup.cpp:446-448).
- **Units:** degrees Celsius, one value per 10 cm of soil; "initial soil temperature at 10 cm interval (oC)" (parameters/cmt_envground.txt:542).
- **Used: not in practice.** The only reference is in `Soil_Env::initializeState`, inside `if (sitein)` (src/Soil_Env.cpp:56-69), and `sitein` is a local variable set to `false` two lines earlier with no other assignment (src/Soil_Env.cpp:54). The branch that runs instead sets each soil layer's temperature to the current air temperature and its water content from a field-capacity potential of -2.e6 and the layer's own hydraulic properties (src/Soil_Env.cpp:130-150). **These ten parameters do not affect the simulation at this commit.**

### 7.3 `initvwc(0)` to `initvwc(9)` (lines 552 to 561): read, used only in unreachable code

- **Read into:** `initvwc[i]` for `i` from 0 to 9 (src/CohortLookup.cpp:450-452).
- **Units:** volumetric water content, one value per 10 cm; "initial soil volume water content at every 10 cm interval" (parameters/cmt_envground.txt:552). The header says "10 soil initial input for each 10 cm thickness of layers" (include/CohortLookup.h:155).
- **Used: not in practice,** for the same reason: the one reference is src/Soil_Env.cpp:69, inside the `sitein` branch that never runs. **These ten parameters do not affect the simulation at this commit.**

| File line (CMT20) | Label in file | Member | Read at |
|---|---|---|---|
| 542 | `initts(0)` | `initts[0]` | src/CohortLookup.cpp:446-448 |
| 543 | `initts(1)` | `initts[1]` | src/CohortLookup.cpp:446-448 |
| 544 | `initts(2)` | `initts[2]` | src/CohortLookup.cpp:446-448 |
| 545 | `initts(3)` | `initts[3]` | src/CohortLookup.cpp:446-448 |
| 546 | `initts(4)` | `initts[4]` | src/CohortLookup.cpp:446-448 |
| 547 | `initts(5)` | `initts[5]` | src/CohortLookup.cpp:446-448 |
| 548 | `initts(6)` | `initts[6]` | src/CohortLookup.cpp:446-448 |
| 549 | `initts(7)` | `initts[7]` | src/CohortLookup.cpp:446-448 |
| 550 | `initts(8)` | `initts[8]` | src/CohortLookup.cpp:446-448 |
| 551 | `initts(9)` | `initts[9]` | src/CohortLookup.cpp:446-448 |
| 552 | `initvwc(0)` | `initvwc[0]` | src/CohortLookup.cpp:450-452 |
| 553 | `initvwc(1)` | `initvwc[1]` | src/CohortLookup.cpp:450-452 |
| 554 | `initvwc(2)` | `initvwc[2]` | src/CohortLookup.cpp:450-452 |
| 555 | `initvwc(3)` | `initvwc[3]` | src/CohortLookup.cpp:450-452 |
| 556 | `initvwc(4)` | `initvwc[4]` | src/CohortLookup.cpp:450-452 |
| 557 | `initvwc(5)` | `initvwc[5]` | src/CohortLookup.cpp:450-452 |
| 558 | `initvwc(6)` | `initvwc[6]` | src/CohortLookup.cpp:450-452 |
| 559 | `initvwc(7)` | `initvwc[7]` | src/CohortLookup.cpp:450-452 |
| 560 | `initvwc(8)` | `initvwc[8]` | src/CohortLookup.cpp:450-452 |
| 561 | `initvwc(9)` | `initvwc[9]` | src/CohortLookup.cpp:450-452 |

## 8. Findings for this file

1. **26 of the 41 lines are read but have no effect:** `drainmax` (section 4.3), three `bulkden` lines (section 5.3), `hksat(m)` (section 5.4), `initsnwtem` (section 7.1), ten `initts` and ten `initvwc` lines (sections 7.2 and 7.3). All are still required by the 41-line count check.
2. **The 15 lines that do act** are the two snow albedos, `psimax`, `evapmin`, `rtdp4gdd`, three `tcsolid`, three `porosity`, `hksat(f)`, `hksat(h)` and the two n-factors.
3. **Labels differ from members in form only** (parentheses versus suffixes, `porosity` versus `poro`); no label is attached to the wrong member.
4. **The unit of bulk density is stated two ways** in the source (section 5.3), and the unit of `hksat` is marked uncertain in the file itself (section 5.4).
5. **Snow albedo below -10 is a constant 0.9**, not `snwalbmax` (src/Snow_Env.cpp:131-132).
6. **Properties of moss and organic layers that are not in this file are constants in the constructors:** the four albedos, the solid heat capacity of 2.5e6, the pore-size exponent and the saturated matric potential (src/MossLayer.cpp:24-46, src/OrganicLayer.cpp:23-32, 38-47). The carbon fraction of fibric and humic material, 44.2 and 35.2 percent, is also set there (src/OrganicLayer.cpp:32, 47).
7. **No range is enforced on any of the 41 values.**

## 9. Reading order, for anyone writing this file by program

The 41 data lines of a block must appear in exactly the order of the table in section 2 (src/CohortLookup.cpp:424-452), each with one numeric value at the start of the line: 21 single lines, ten temperatures from the surface down, then ten moisture values from the surface down. The 25 lines that have no effect must still be present and numeric.
