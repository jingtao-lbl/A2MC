**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_bgcsoil.txt` (soil carbon and nitrogen process parameters and initial soil pools), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-18

# cmt_bgcsoil.txt: soil carbon and nitrogen parameters and initial pools

## 1. What this file is

`cmt_bgcsoil.txt` holds the fixed (not calibrated) parameters of soil decomposition and soil nitrogen cycling, followed by the initial soil carbon and nitrogen pools. It is read by `CohortLookup::assignBgc4Ground`, which expects **19 data lines** per community type (src/CohortLookup.cpp:460-462). All 19 are single-value lines read with `pfll2data` (src/CohortLookup.cpp:466-484). There is no per-plant-type data in this file and no line of plant-type names.

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_bgcsoil.txt:256-275.

**Label consistency across community types.** The name before the colon is identical at every one of the 19 positions in all 37 community-type blocks of the file. Text after the colon varies; community type 20 for example carries `was36329.49` after `initminec` (parameters/cmt_bgcsoil.txt:273). The model reads none of it.

The first 14 members are copied into `Soil_Bgc`'s `bgcpar` structure by `Soil_Bgc::initializeParameter` (src/Soil_Bgc.cpp:390-403). The last 5 are read directly from `CohortLookup` by `Soil_Bgc::initializeState` (src/Soil_Bgc.cpp:284-330). The calibrated soil parameters `micbnup` and `kdc*` are in `cmt_calparbgc.txt`, not here.

## 2. Summary table

| # | File line (CMT20) | Label in file | `CohortLookup` member | Read at | First use |
|---|---|---|---|---|---|
| 1 | 257 | `rhq10` | `rhq10` | src/CohortLookup.cpp:466 | `bgcpar.rhq10`, src/Soil_Bgc.cpp:390 |
| 2 | 258 | `rhmoistfrozen` | `rhmoistfrozen` | src/CohortLookup.cpp:467 | `bgcpar.rhmoistfrozen`, src/Soil_Bgc.cpp:391 |
| 3 | 259 | `moistmin` | `moistmin` | src/CohortLookup.cpp:468 | `bgcpar.moistmin`, src/Soil_Bgc.cpp:392 |
| 4 | 260 | `moistopt` | `moistopt` | src/CohortLookup.cpp:469 | `bgcpar.moistopt`, src/Soil_Bgc.cpp:394 |
| 5 | 261 | `moistmax` | `moistmax` | src/CohortLookup.cpp:470 | `bgcpar.moistmax`, src/Soil_Bgc.cpp:393 |
| 6 | 262 | `lcclnc` | `lcclnc` | src/CohortLookup.cpp:471 | `bgcpar.lcclnc`, src/Soil_Bgc.cpp:399 |
| 7 | 263 | `fsoma` | `fsoma` | src/CohortLookup.cpp:472 | `bgcpar.fsoma`, src/Soil_Bgc.cpp:395 |
| 8 | 264 | `fsompr` | `fsompr` | src/CohortLookup.cpp:473 | `bgcpar.fsompr`, src/Soil_Bgc.cpp:396 |
| 9 | 265 | `fsomcr` | `fsomcr` | src/CohortLookup.cpp:474 | `bgcpar.fsomcr`, src/Soil_Bgc.cpp:397 |
| 10 | 266 | `som2co2` | `som2co2` | src/CohortLookup.cpp:475 | `bgcpar.som2co2`, src/Soil_Bgc.cpp:398 |
| 11 | 267 | `kn2` | `kn2` | src/CohortLookup.cpp:476 | `bgcpar.kn2`, src/Soil_Bgc.cpp:400 |
| 12 | 268 | `nmincnsoil` | `nmincnsoil` | src/CohortLookup.cpp:477 | `bgcpar.nmincnsoil`, src/Soil_Bgc.cpp:403 |
| 13 | 269 | `propftos` | `propftos` | src/CohortLookup.cpp:478 | `bgcpar.propftos`, src/Soil_Bgc.cpp:401 |
| 14 | 270 | `fnloss` | `fnloss` | src/CohortLookup.cpp:479 | `bgcpar.fnloss`, src/Soil_Bgc.cpp:402 |
| 15 | 271 | `initshlwc` | `initshlwc` | src/CohortLookup.cpp:480 | src/Soil_Bgc.cpp:287 |
| 16 | 272 | `initdeepc` | `initdeepc` | src/CohortLookup.cpp:481 | src/Soil_Bgc.cpp:288 |
| 17 | 273 | `initminec` | `initminec` | src/CohortLookup.cpp:482 | src/Soil_Bgc.cpp:289 |
| 18 | 274 | `initsoln` | `initsoln` | src/CohortLookup.cpp:483 | src/Soil_Bgc.cpp:324 |
| 19 | 275 | `initavln` | `initavln` | src/CohortLookup.cpp:484 | src/Soil_Bgc.cpp:319 |

The members are declared at include/CohortLookup.h:210-233 and 243-247.

## 3. Respiration response parameters

### 3.1 `rhq10` (line 257)

- **Form:** one value.
- **Read into:** `rhq10` (src/CohortLookup.cpp:466), then `bgcpar.rhq10` (src/Soil_Bgc.cpp:390).
- **Units:** dimensionless. The header groups it under "Q10 and soil moisture factors for Rh" (include/CohortLookup.h:209-210). The file gives no description (parameters/cmt_bgcsoil.txt:257).
- **Used:** the temperature factor of heterotrophic respiration is $rhq10^{T_s/10}$, with $T_s$ the soil layer temperature (src/Soil_Bgc.cpp:1051-1055), evaluated per layer (src/Soil_Bgc.cpp:619) and multiplied into each pool's respiration (src/Soil_Bgc.cpp:626-627, 633-634).

### 3.2 `rhmoistfrozen` (line 258)

- **Form:** one value.
- **Read into:** `rhmoistfrozen` (src/CohortLookup.cpp:467), then `bgcpar.rhmoistfrozen` (src/Soil_Bgc.cpp:391).
- **Units:** dimensionless; it takes the place of the moisture factor. Not described in the header (include/CohortLookup.h:211) or in the file (parameters/cmt_bgcsoil.txt:258).
- **Used:** for a soil layer whose temperature is below zero, the moisture factor of respiration is set to this value instead of being computed from soil moisture (src/Soil_Bgc.cpp:609-610). The code comment says the condition "allows for winter respiration" and cites Natali et al. 2019 (src/Soil_Bgc.cpp:607-608).

### 3.3 `moistmin`, `moistopt`, `moistmax` (lines 259 to 261)

- **Form:** one value each.
- **Read into:** `moistmin`, `moistopt`, `moistmax` (src/CohortLookup.cpp:468-470), then `bgcpar.moistmin`, `bgcpar.moistopt`, `bgcpar.moistmax` (src/Soil_Bgc.cpp:392, 394, 393).
- **Units:** the same units as the moisture variable they are compared with, which is the layer's `sws` (src/Soil_Bgc.cpp:614). A comment at the call says the water content is "normalized by total pore" (src/Soil_Bgc.cpp:612), so these are fractions of pore space. The file and the header give no units.
- **Used:** for an unfrozen layer, `getRhmoist` computes $f = \frac{(v - m_{min})(v - m_{max})}{(v - m_{min})(v - m_{max}) - (v - m_{opt})^2}$ and sets a negative result to zero (src/Soil_Bgc.cpp:1037-1049).
- **Order of arguments:** the file order is minimum, optimum, maximum. The call passes minimum, maximum, optimum (src/Soil_Bgc.cpp:615-617), which matches the function's signature (src/Soil_Bgc.cpp:1037-1038). There is no mismatch.

## 4. Decomposition and carbon transformation parameters

### 4.1 `lcclnc` (line 262)

- **Form:** one value.
- **Read into:** `lcclnc` (src/CohortLookup.cpp:471), then `bgcpar.lcclnc` (src/Soil_Bgc.cpp:399).
- **Units:** a carbon-to-nitrogen ratio; units not stated in source. The header describes it as the "litterfall C/N ratio criteria to adjust soil C decomposition rates annually" (include/CohortLookup.h:216-217).
- **Used:** in `getKdyrly`, each calibrated decomposition rate constant is rescaled as $kd = kdc \cdot ltrcn^{-0.784} / lcclnc^{-0.784}$, where `ltrcn` is the mean of the stored litterfall carbon-to-nitrogen ratios of the layer (src/Soil_Bgc.cpp:1105-1117, 1134-1139). This happens only when nitrogen feedback is on and that mean is positive (src/Soil_Bgc.cpp:1104, 1113); otherwise the calibrated constants are used unchanged (src/Soil_Bgc.cpp:1119-1122).

### 4.2 `fsoma` (line 263)

- **Form:** one value.
- **Read into:** `fsoma` (src/CohortLookup.cpp:472), then `bgcpar.fsoma` (src/Soil_Bgc.cpp:395).
- **Units:** dimensionless fraction. Header: "fraction of SOMA production during respiration" (include/CohortLookup.h:220); the code comment at the use site says "the fraction of SOMA in total SOM product" (src/Soil_Bgc.cpp:781).
- **Used:** the change of the active pool of a non-moss layer is $rh_{sum} \cdot som2co2 \cdot fsoma - rh_{soma}(1 + som2co2)$ (src/Soil_Bgc.cpp:802-803). It also sets the mobile fraction `fsoma * som2co2` used when carbon moves between layers (src/Soil_Bgc.cpp:818).

### 4.3 `fsompr` (line 264)

- **Form:** one value.
- **Read into:** `fsompr` (src/CohortLookup.cpp:473), then `bgcpar.fsompr` (src/Soil_Bgc.cpp:396).
- **Units:** dimensionless fraction. Header: "fraction of SOMPR production during respiration" (include/CohortLookup.h:221).
- **Used:** the change of the physically-resistant pool is $rh_{sum} \cdot som2co2 \cdot fsompr - rh_{sompr}(1 + som2co2)$ (src/Soil_Bgc.cpp:805-806).

### 4.4 `fsomcr` (line 265)

- **Form:** one value.
- **Read into:** `fsomcr` (src/CohortLookup.cpp:474), then `bgcpar.fsomcr` (src/Soil_Bgc.cpp:397).
- **Units:** dimensionless fraction. Header: "fraction of SOMCR production during respiration" (include/CohortLookup.h:222).
- **Used:** the change of the chemically-resistant pool is $rh_{sum} \cdot som2co2 \cdot fsomcr - rh_{somcr}(1 + som2co2)$ (src/Soil_Bgc.cpp:808-809).
- **No sum check:** nothing in the reader or in `Soil_Bgc` checks that `fsoma + fsompr + fsomcr` equals one. In community type 20 the three values are 0.372, 0.611 and 0.017 (parameters/cmt_bgcsoil.txt:263-265).

### 4.5 `som2co2` (line 266)

- **Form:** one value.
- **Read into:** `som2co2` (src/CohortLookup.cpp:475), then `bgcpar.som2co2` (src/Soil_Bgc.cpp:398).
- **Units:** dimensionless ratio. Header: "ratio of total SOM production and CO2 release during respiration" (include/CohortLookup.h:223); the use site says "the ratio of SOM products per unit of CO2 respired" (src/Soil_Bgc.cpp:779).
- **Used:** in all four pool-change equations (src/Soil_Bgc.cpp:800-809). For the raw pool the change is litter input minus $rh_{rawc}(1 + som2co2)$ (src/Soil_Bgc.cpp:800).

## 5. Nitrogen parameters

### 5.1 `kn2` (line 267)

- **Form:** one value.
- **Read into:** `kn2` (src/CohortLookup.cpp:476), then `bgcpar.kn2` (src/Soil_Bgc.cpp:400).
- **Units:** not stated in source. Header: "a parameter for soil N immobilization" (include/CohortLookup.h:225-226).
- **Used:** a half-saturation constant in `getNimmob`: with $x = N_{avail} \cdot k_{soil} / W_{liq}$, immobilization is $x / (kn2 + x)$ (src/Soil_Bgc.cpp:1057-1072), called per layer (src/Soil_Bgc.cpp:692-694). The result is zero unless organic carbon, organic nitrogen, liquid water and available nitrogen are all positive (src/Soil_Bgc.cpp:1065).

### 5.2 `nmincnsoil` (line 268)

- **Form:** one value.
- **Read into:** `nmincnsoil` (src/CohortLookup.cpp:477), then `bgcpar.nmincnsoil` (src/Soil_Bgc.cpp:403).
- **Units:** a carbon-to-nitrogen ratio; units not stated in source. Header: "soil C/N ratio at which net mineralization occurs" (include/CohortLookup.h:230).
- **Used in two places:** as `tcnsoil` in `getNetmin`, where a non-negative net mineralization is multiplied by $(N_{org}/C_{org}) \cdot tcnsoil$ and a negative one by $(C_{org}/N_{org}) / tcnsoil$ (src/Soil_Bgc.cpp:697-699, 1085-1089); and to set a target soil organic nitrogen, `orgneven = tsomcsum / nmincnsoil`, towards which organic nitrogen input is added when the pool is below it (src/Soil_Bgc.cpp:753-760). The comment there says this "forces the C:N ratio in all the soil layers to be equal to the C:N ratio in the parameter file" (src/Soil_Bgc.cpp:758-759).

### 5.3 `propftos` (line 269)

- **Form:** one value.
- **Read into:** `propftos` (src/CohortLookup.cpp:478), then `bgcpar.propftos` (src/Soil_Bgc.cpp:401).
- **Units:** not stated in source, and the meaning is not stated either: the header lists it under "parameters for soil net N mineralization" with no comment (include/CohortLookup.h:228-229) and the file gives no description (parameters/cmt_bgcsoil.txt:269).
- **Used:** once, at parameter set-up, to compute `decay = 0.26299 + 1.14757 * propftos - 0.42956 * propftos^2` (src/Soil_Bgc.cpp:416-418). `decay` is then a factor in net mineralization, $nmin = \left(\frac{N_{org}}{C_{org}} - nup \cdot nimmob \cdot decay\right) \cdot rh$ (src/Soil_Bgc.cpp:699, 1083).

### 5.4 `fnloss` (line 270)

- **Form:** one value.
- **Read into:** `fnloss` (src/CohortLookup.cpp:479), then `bgcpar.fnloss` (src/Soil_Bgc.cpp:402).
- **Units:** dimensionless fraction between 0 and 1; the file says "fraction N leaching (0 - 1) when drainage occurs" (parameters/cmt_bgcsoil.txt:270) and the header says "fraction of avln in soil leaching out with drainage water" (include/CohortLookup.h:232-233). The range is a comment; no code enforces it.
- **Used:** available nitrogen lost with drainage is `totdzavln / totdzliq * fnloss * qdrain` (src/Soil_Bgc.cpp:715-718), and a further loss with surface runoff is `avln[0] / liq[0] * fnloss * qover` (src/Soil_Bgc.cpp:720-723). Both are inside `if (this->avlnflg == 1)` (src/Soil_Bgc.cpp:712), so the parameter has no effect unless the open nitrogen cycle switch is on.

## 6. Initial pools

### 6.1 `initshlwc` (line 271)

- **Form:** one value.
- **Read into:** `initshlwc` (src/CohortLookup.cpp:480); read as the local `shlwc` (src/Soil_Bgc.cpp:287).
- **Units:** not stated at the declaration (include/CohortLookup.h:243). The initialization converts its own estimate "from gC/cm2 to gC/m2" (src/Soil_Bgc.cpp:467) and scales it to this value, which implies grams of carbon per square metre.
- **Used:** the carbon of the fibric (shallow organic) layers is first estimated from layer thickness with `coefshlwa` and `coefshlwb` of `cmt_dimground.txt` (src/Soil_Bgc.cpp:464-468), then every fibric layer's four pools are multiplied by `shlwc / cumcarbonshlw` so that the total equals this parameter (src/Soil_Bgc.cpp:516-531).

### 6.2 `initdeepc` (line 272)

- **Form:** one value.
- **Read into:** `initdeepc` (src/CohortLookup.cpp:481); read as the local `deepc` (src/Soil_Bgc.cpp:288).
- **Units:** as for `initshlwc`.
- **Used:** the same two-step procedure for the humic (deep organic) layers, with `coefdeepa` and `coefdeepb` (src/Soil_Bgc.cpp:469-473) and the scaling `deepc / cumcarbondeep` (src/Soil_Bgc.cpp:524-525).

### 6.3 `initminec` (line 273)

- **Form:** one value.
- **Read into:** `initminec` (src/CohortLookup.cpp:482); read as the local `minec` (src/Soil_Bgc.cpp:289).
- **Units:** as for `initshlwc`.
- **Used:** mineral-layer carbon is estimated from depth with `coefminea` and `coefmineb` (src/Soil_Bgc.cpp:545-553), limited to the top 2 metres (src/Soil_Bgc.cpp:555), then scaled by `minec / totsomc` (src/Soil_Bgc.cpp:579-583).
- **A floor enforced by the source:** a value below 0.10 is replaced by 0.10 before use (src/Soil_Bgc.cpp:432-434). This is the only source-enforced bound among the 19 parameters of this file.

### 6.4 `initsoln` (line 274)

- **Form:** one value.
- **Read into:** `initsoln` (src/CohortLookup.cpp:483).
- **Units:** not stated in source. Header: "total soil organic N" (include/CohortLookup.h:246).
- **Used:** distributed over the soil layers in proportion to each layer's share of the total initial carbon: `orgn[il] = initsoln * total_monthly_C / sum_total_C` (src/Soil_Bgc.cpp:324), where `sum_total_C` is the sum of the three initial carbon parameters (src/Soil_Bgc.cpp:297).

### 6.5 `initavln` (line 275)

- **Form:** one value.
- **Read into:** `initavln` (src/CohortLookup.cpp:484).
- **Units:** not stated in source. Header: "total soil available N" (include/CohortLookup.h:247).
- **Used:** distributed the same way, `avln[il] = initavln * total_monthly_C / sum_total_C`, but only in layers where the summed fine-root fraction of all plant types is above zero; elsewhere available nitrogen starts at zero (src/Soil_Bgc.cpp:305-322). Because layers without roots receive nothing, the initial total can be less than the parameter.

## 7. Findings for this file

1. **All 19 parameters are used.** Two are conditional: `fnloss` needs the `avlnflg` switch (src/Soil_Bgc.cpp:712), and `lcclnc` needs nitrogen feedback (src/Soil_Bgc.cpp:1104).
2. **No label disagrees with the code.** Every name before the colon is the member name.
3. **One declared member has no line in the file.** `initdmossc` is declared next to the other initial pools (include/CohortLookup.h:242) but `assignBgc4Ground` never assigns it (src/CohortLookup.cpp:466-484), and no other source file refers to it. It is an uninitialized, unused member.
4. **One source-enforced bound:** `initminec` has a floor of 0.10 (src/Soil_Bgc.cpp:432-434).
5. **No check that the three production fractions sum to one** (section 4.4).
6. **Four fractions that look like parameters are constants in the code.** The initial split of a layer's carbon among the four pools uses `eqrawc`, `eqsoma`, `eqsompr`, `eqsomcr`, which are computed from the literals 0.48, 0.28, 11.3 and 12.2 attributed to Jenkinson and Rayner (1977) (src/Soil_Bgc.cpp:405-413). They are not in any parameter file.
7. **`propftos` has no documented meaning in the source** (section 5.3). Its effect is entirely through the quadratic at src/Soil_Bgc.cpp:416-418.

## 8. Reading order, for anyone writing this file by program

The 19 data lines of a block must appear in exactly this order: `rhq10`, `rhmoistfrozen`, `moistmin`, `moistopt`, `moistmax`, `lcclnc`, `fsoma`, `fsompr`, `fsomcr`, `som2co2`, `kn2`, `nmincnsoil`, `propftos`, `fnloss`, `initshlwc`, `initdeepc`, `initminec`, `initsoln`, `initavln` (src/CohortLookup.cpp:466-484). Each needs one numeric value at the start of the line. Note that the order in which `Soil_Bgc::initializeParameter` copies them (src/Soil_Bgc.cpp:390-403) is different from the file order; only the order in `assignBgc4Ground` matters for the file.
