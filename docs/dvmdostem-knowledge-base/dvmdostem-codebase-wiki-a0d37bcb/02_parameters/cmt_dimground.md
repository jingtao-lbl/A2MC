**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every data line of `parameters/cmt_dimground.txt` (snow, moss and soil structure: densities, initial thicknesses and the thickness-to-carbon coefficients), in file order: its label, its form, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and where the member is used.
**Last verified:** 2026-11-18

# cmt_dimground.txt: snow, moss and soil structure

## 1. What this file is

`cmt_dimground.txt` describes the vertical structure of the ground: snow density limits, the initial snow, moss and organic layer thicknesses, the moss type, and three pairs of coefficients that relate soil carbon to layer thickness. It is read by `CohortLookup::assignGroundDimension`, which expects **15 data lines** per community type (src/CohortLookup.cpp:232-234). All 15 are single-value lines read with `pfll2data` (src/CohortLookup.cpp:238-254). There is no per-plant-type data and no line of plant-type names.

The line numbers below are those of community type 20, "EML Shrub Tundra", whose block is parameters/cmt_dimground.txt:217-232.

**Label consistency across community types.** The name before the colon is identical at every one of the 15 positions in all 37 community-type blocks of the file.

The values reach the model through two routines of `Ground`: `initParameter` fills `snowdimpar` and `soildimpar` (src/Ground.cpp:267-282), and `initDimension` sets the starting thicknesses (src/Ground.cpp:285-292). They are called in that order when a cohort is set up (src/Cohort.cpp:255, 261).

## 2. Summary table

| # | File line (CMT20) | Label in file | `CohortLookup` member | Read at | Copied to |
|---|---|---|---|---|---|
| 1 | 218 | `snwdenmax` | `snwdenmax` | src/CohortLookup.cpp:238 | `snowdimpar.denmax`, src/Ground.cpp:269 |
| 2 | 219 | `snwdennew` | `snwdennew` | src/CohortLookup.cpp:239 | `snowdimpar.newden`, src/Ground.cpp:270 |
| 3 | 220 | `initsnwthick` | `initsnwthick` | src/CohortLookup.cpp:240 | `snow.thick`, src/Ground.cpp:286 |
| 4 | 221 | `initsnwdense` | `initsnwdense` | src/CohortLookup.cpp:241 | `snow.dense`, src/Ground.cpp:287 |
| 5 | 222 | `maxmossthick` | `maxdmossthick` | src/CohortLookup.cpp:243 | `soildimpar.maxmossthick` and `minmossthick`, src/Ground.cpp:272-273 |
| 6 | 223 | `initdmossthick` | `initdmossthick` | src/CohortLookup.cpp:244 | `moss.thick`, src/Ground.cpp:289 |
| 7 | 224 | `mosstype` | `mosstype` (an `int`) | src/CohortLookup.cpp:245 | `moss.type`, src/Ground.cpp:290 |
| 8 | 225 | `initfibthick` | `initfibthick` | src/CohortLookup.cpp:247 | `organic.shlwthick`, src/Ground.cpp:291 |
| 9 | 226 | `inithumthick` | `inithumthick` | src/CohortLookup.cpp:248 | `organic.deepthick`, src/Ground.cpp:292 |
| 10 | 227 | `coefshlwa` | `coefshlwa` | src/CohortLookup.cpp:249 | `soildimpar.coefshlwa`, src/Ground.cpp:275 |
| 11 | 228 | `coefshlwb` | `coefshlwb` | src/CohortLookup.cpp:250 | `soildimpar.coefshlwb`, src/Ground.cpp:276 |
| 12 | 229 | `coefdeepa` | `coefdeepa` | src/CohortLookup.cpp:251 | `soildimpar.coefdeepa`, src/Ground.cpp:278 |
| 13 | 230 | `coefdeepb` | `coefdeepb` | src/CohortLookup.cpp:252 | `soildimpar.coefdeepb`, src/Ground.cpp:279 |
| 14 | 231 | `coefminea` | `coefminea` | src/CohortLookup.cpp:253 | `soildimpar.coefminea`, src/Ground.cpp:280 |
| 15 | 232 | `coefmineb` | `coefmineb` | src/CohortLookup.cpp:254 | `soildimpar.coefmineb`, src/Ground.cpp:281 |

The members are declared at include/CohortLookup.h:75-98.

## 3. Snow

### 3.1 `snwdenmax` (line 218)

- **Form:** one value.
- **Read into:** `snwdenmax` (src/CohortLookup.cpp:238), then `snowdimpar.denmax` (src/Ground.cpp:269).
- **Units:** kilograms per cubic metre. The file says "max. snow density (kg/m3)" (parameters/cmt_dimground.txt:218); the header says "max. snow bulk density: kg snow /m3" (include/CohortLookup.h:75); the copy carries the comment `//kg/m3` (src/Ground.cpp:269).
- **Used:** the maximum ice content of a snow layer is its thickness times this density, `maxice = dz * snowdimpar.denmax` (src/Snow_Env.cpp:245, 278).

### 3.2 `snwdennew` (line 219)

- **Form:** one value.
- **Read into:** `snwdennew` (src/CohortLookup.cpp:239), then `snowdimpar.newden` (src/Ground.cpp:270).
- **Units:** kilograms per cubic metre; the file says "new (min.) snow density (kg/m3)" (parameters/cmt_dimground.txt:219).
- **Comment in the header is a copy of the line above:** the header describes this member as "max. snow bulk density: kg snow /m3" (include/CohortLookup.h:76), word for word the comment of `snwdenmax` (include/CohortLookup.h:75). The code uses it as the density of new snow, which agrees with the file and not with the header comment.
- **Used:** as the density of a newly built snow layer (src/Ground.cpp:939, 945, 958), and as the snow density and in the coverage estimate when there is snow mass too small to form a layer (src/Ground.cpp:922-924).

### 3.3 `initsnwthick` (line 220)

- **Form:** one value.
- **Read into:** `initsnwthick` (src/CohortLookup.cpp:240), then `snow.thick` (src/Ground.cpp:286).
- **Units:** metres; the file says "initial snow thickness (m)" (parameters/cmt_dimground.txt:220) and the header agrees (include/CohortLookup.h:78).
- **Used:** as the starting value of the snow pack thickness in `Ground::initDimension` (src/Ground.cpp:286). The snow layer set-up that follows belongs to the ground structure topic.

### 3.4 `initsnwdense` (line 221)

- **Form:** one value.
- **Read into:** `initsnwdense` (src/CohortLookup.cpp:241), then `snow.dense` (src/Ground.cpp:287).
- **Units:** kilograms per cubic metre; the file says "initial snow density (kg/m3)" (parameters/cmt_dimground.txt:221) and the header agrees (include/CohortLookup.h:79).
- **Used:** nowhere that reaches an equation or an output. It is copied to `snow.dense` (src/Ground.cpp:287), which is recomputed from the snow layers every day (src/Ground.cpp:918-926) and whose only reader copies it to a diagnostic field (src/Ground.cpp:1180) that is averaged (src/CohortData.cpp:167, 203) and not written. No snow layer takes it as its density.

## 4. Moss

### 4.1 `maxmossthick` (line 222): label differs from the member, and the value has no effect

- **Form:** one value.
- **Read into:** `maxdmossthick` (src/CohortLookup.cpp:243). The label in the file is `maxmossthick`; the member has an extra `d`. The header declares the member with no comment (include/CohortLookup.h:83).
- **Units:** metres; the file says "max. moss thickness (m)" (parameters/cmt_dimground.txt:222).
- **Copied to:** `soildimpar.maxmossthick`, and, multiplied by 0.050, `soildimpar.minmossthick` (src/Ground.cpp:272-273).
- **Used: nowhere.** A search of `src/` and `include/` for `maxmossthick` and `minmossthick` finds only the two assignments (src/Ground.cpp:272-273) and the declaration and initializer list of the structure (include/parameters.h:158-159, 173). No equation reads either field. **This parameter is read and stored but does not affect the simulation at this commit.**

### 4.2 `initdmossthick` (line 223)

- **Form:** one value.
- **Read into:** `initdmossthick` (src/CohortLookup.cpp:244), then `moss.thick` (src/Ground.cpp:289).
- **Units:** metres; the file says "initial dead moss thickness (m)" (parameters/cmt_dimground.txt:223).
- **Used as a switch, not as a thickness.** When the soil structure is first built, a moss layer is created only if `moss.thick > 0.0` (src/Ground.cpp:390) and at least one plant type has a cover fraction above zero (src/Ground.cpp:392-400). The layer that is created has a hard-coded thickness of 0.01 m, under the comment "This is wrong - FIX. Should be related to living moss C pool" (src/Ground.cpp:402-407). So a positive value of any size produces the same 1 cm starting moss layer, and a value of zero produces none.
- **Comment and code disagree at the gate.** The comment says "if ANY of the nonvascular PFTs have vegcov" (src/Ground.cpp:393), but the loop tests `chtlu->vegcov[ii] > 0.0` for every plant type, vascular or not (src/Ground.cpp:394-397). The code creates the moss layer when any plant type at all is present.

### 4.3 `mosstype` (line 224)

- **Form:** one value, read into an `int` (include/CohortLookup.h:85).
- **Read into:** `mosstype` (src/CohortLookup.cpp:245), then `moss.type` (src/Ground.cpp:290).
- **Units:** a category code. The file says "moss type (1: sphagnum; 2: feathermoss; 3: other)" (parameters/cmt_dimground.txt:224).
- **Used:** passed to every `MossLayer` that is built (src/Ground.cpp:411, 523, 1210). In the constructor it selects the saturated matric potential: -10 mm for type 1, -120 mm for type 2, and -50 mm for any other value (src/MossLayer.cpp:35-47). The saturated hydraulic conductivity and the pore-size exponent are the same in all three branches (src/MossLayer.cpp:36-46). It is also tested in `Cohort`, where a cohort that has a non-vascular plant type and `moss.type <= 0` enters a branch that sets `ground.moss.type` from the `nonvascular` code of a non-vascular plant type (src/Cohort.cpp:895-904).
- **Note:** these codes are not the same coding as the `nonvascular` flag of `cmt_dimvegetation.txt`, where 1 is sphagnum, 2 is feathermoss and 3 is lichen (include/CohortLookup.h:66-67).

## 5. Organic soil thickness

### 5.1 `initfibthick` (line 225)

- **Form:** one value.
- **Read into:** `initfibthick` (src/CohortLookup.cpp:247), then `organic.shlwthick` (src/Ground.cpp:291).
- **Units:** metres; the file says "meters" (parameters/cmt_dimground.txt:225), and the code comment at the use says "fibthick in m, which needs input" (src/Ground.cpp:374).
- **Used:** the initial thickness of the fibric (shallow organic) horizon, divided into layers by `organic.ShlwThickScheme` (src/Ground.cpp:374).

### 5.2 `inithumthick` (line 226)

- **Form:** one value.
- **Read into:** `inithumthick` (src/CohortLookup.cpp:248), then `organic.deepthick` (src/Ground.cpp:292).
- **Units:** the file gives none (parameters/cmt_dimground.txt:226); the code comment at the use says "humthick in m, which needs input" (src/Ground.cpp:375).
- **Used:** the initial thickness of the humic (deep organic) horizon, divided into layers by `organic.DeepThickScheme` (src/Ground.cpp:375).

## 6. Thickness-to-carbon coefficients

The three pairs share one functional form. `Ground::carbonFromThickness` computes $C = a \cdot (100\,T)^{b} \cdot 10000$, with thickness $T$ in metres converted to centimetres and the result converted from grams of carbon per square centimetre to grams per square metre (src/Ground.cpp:2110-2124). `Ground::thicknessFromCarbon` is the inverse, $T = \left(\frac{C}{10000\,a}\right)^{1/b} / 100$ (src/Ground.cpp:2087-2104). The comments attribute the relation to Yi et al. 2009 (src/Ground.cpp:2106) and note that the paper constrains $b \ge 1$; the assertion and the warning that would enforce it are commented out (src/Ground.cpp:2088-2089, 2111-2112). In community type 20, `coefshlwb`, `coefdeepb` and `coefmineb` are all below one (parameters/cmt_dimground.txt:228, :230, :232).

### 6.1 `coefshlwa` and `coefshlwb` (lines 227 and 228)

- **Form:** one value each.
- **Read into:** `coefshlwa`, `coefshlwb` (src/CohortLookup.cpp:249-250), then `soildimpar.coefshlwa`, `soildimpar.coefshlwb` (src/Ground.cpp:275-276).
- **Units:** not stated in the file (parameters/cmt_dimground.txt:227-228). The header says "carbon vs thick" (include/CohortLookup.h:91-92). From the conversion comments, `a` gives grams of carbon per square centimetre for a thickness in centimetres (src/Ground.cpp:2116-2117).
- **Used:** for the fibric horizon. Initial carbon of fibric layers from their depth (src/Soil_Bgc.cpp:464-467); the thickness of a new fibric layer from above-ground litterfall carbon (src/Ground.cpp:1339) and the minimum carbon of such a layer (src/Ground.cpp:1328); and the conversions between cumulative carbon and layer boundaries when organic layers are re-divided (src/Ground.cpp:2145-2146, 2193-2194).

### 6.2 `coefdeepa` and `coefdeepb` (lines 229 and 230)

- **Form:** one value each.
- **Read into:** `coefdeepa`, `coefdeepb` (src/CohortLookup.cpp:251-252), then `soildimpar.coefdeepa`, `soildimpar.coefdeepb` (src/Ground.cpp:278-279).
- **Units:** as for the shallow pair; header "carbon vs thick" (include/CohortLookup.h:94-95).
- **Used:** for the humic horizon. Initial carbon of humic layers (src/Soil_Bgc.cpp:469-472); the minimum carbon of a humic layer (src/Ground.cpp:1465); and the same two conversions for humic layers (src/Ground.cpp:2150-2151, 2198-2199).

### 6.3 `coefminea` and `coefmineb` (lines 231 and 232)

- **Form:** one value each.
- **Read into:** `coefminea`, `coefmineb` (src/CohortLookup.cpp:253-254), then `soildimpar.coefminea`, `soildimpar.coefmineb` (src/Ground.cpp:280-281).
- **Units:** not stated in the file. The header says "carbon density vs ham" (include/CohortLookup.h:97-98); the source does not expand "ham".
- **Used:** only at initialization, in `Soil_Bgc::initMslayerCarbon`: cumulative mineral-soil carbon to depth `dbm` is `ca * pow(dbm*100, cb) * 10000` (src/Soil_Bgc.cpp:545-553). Each mineral layer receives the increment, down to 2 metres (src/Soil_Bgc.cpp:555-559), and the profile is then scaled to `initminec` of `cmt_bgcsoil.txt` (src/Soil_Bgc.cpp:579-583). Because of that scaling, `coefminea` cancels out of the initial mineral carbon whenever the estimated total is above zero: it sets the shape with depth only together with `coefmineb`, and the amount comes from `initminec`.

The same cancellation applies to `coefshlwa` and `coefdeepa` at initialization, where the layer carbon is scaled to `initshlwc` and `initdeepc` (src/Soil_Bgc.cpp:516-531). It does not apply to their later uses in `Ground`, which are not rescaled.

## 7. Findings for this file

1. **One parameter is read but never used:** `maxmossthick`, stored in `maxdmossthick` and copied to two structure fields that nothing reads (section 4.1).
2. **One label differs from its member:** `maxmossthick` in the file, `maxdmossthick` in the code (src/CohortLookup.cpp:243).
3. **One parameter acts as an on-off switch although its label describes a thickness:** `initdmossthick` (section 4.2).
4. **One header comment is wrong:** `snwdennew` is described as a maximum density (include/CohortLookup.h:76); the code uses it as the new-snow density.
5. **Two minimum thicknesses that sit beside these parameters are constants in the code:** `soildimpar.minshlwthick = 0.010` and `soildimpar.mindeepthick = 0.005`, both in metres (src/Ground.cpp:274, 277). The second carries the note "FIX: Unused???" at its declaration (include/parameters.h:166).
6. **A removed block.** `assignGroundDimension` contains a commented-out loop that read a mineral texture per layer, with a note that the file has no such lines (src/CohortLookup.cpp:256-268). The matching uses in `Ground` are also commented out (src/Ground.cpp:303-321), and a comment in `Cohort` says soil texture is reset from the grid-level soil input "rather than 'chtlu'" (src/Cohort.cpp:264). Mineral soil texture is therefore not a parameter-file quantity.
7. **No range is enforced on any of the 15 values.** The constraint $b \ge 1$ of the cited paper exists only as commented-out code (src/Ground.cpp:2088-2089).
8. **The trailing `//None` on most lines** (for example parameters/cmt_dimground.txt:218) is free text in the comment and has no meaning to the reader.

## 8. Reading order, for anyone writing this file by program

The 15 data lines of a block must appear in exactly this order: `snwdenmax`, `snwdennew`, `initsnwthick`, `initsnwdense`, `maxmossthick`, `initdmossthick`, `mosstype`, `initfibthick`, `inithumthick`, `coefshlwa`, `coefshlwb`, `coefdeepa`, `coefdeepb`, `coefminea`, `coefmineb` (src/CohortLookup.cpp:238-254). Each needs one numeric value at the start of the line. `mosstype` is read as an integer (include/CohortLookup.h:85), so a value written with a decimal part is truncated at the decimal point by the stream extraction.
