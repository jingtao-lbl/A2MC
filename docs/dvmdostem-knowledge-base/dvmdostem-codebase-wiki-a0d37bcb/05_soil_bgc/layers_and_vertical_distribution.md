**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Soil layer types and horizons, how carbon and nitrogen are first distributed over layers, how carbon and organic nitrogen move from the shallow organic to the deep organic horizon and from the deep organic horizon to the mineral soil, and how the quantities written as SHLWC, DEEPC, MINEC, AVLN and ORGN are summed from the layers.
**Last verified:** 2026-11-19

# Layers and vertical distribution

## Layer types and horizons

Every pool of this topic is an array over soil layers. The array length is `MAX_SOI_LAY`, the sum of the maximum layer counts of the four horizons (include/layerconst.h:23):

| Horizon | Maximum layers | Constant | Layer type code |
|---|---|---|---|
| Moss | 1 | `MAX_MOS_LAY` (include/layerconst.h:6) | 0 |
| Shallow organic (fibric) | 3 | `MAX_SLW_LAY` (include/layerconst.h:8) | 1 |
| Deep organic (humic) | 3 | `MAX_DEP_LAY` (include/layerconst.h:9) | 2 |
| Mineral | 15 | `MAX_MIN_LAY` (include/layerconst.h:13) | 3 |

The type code of each layer is `cd->m_soil.type[il]`. It is assigned in `Ground::retrieveSoilDimension` from the flags of the layer object: 0 for a moss layer, 1 for an organic layer that is fibric, 2 for an organic layer that is humic, 3 for a mineral layer (src/Ground.cpp:1961-1976). A log statement in the fire code gives the same legend, "0:moss 1:shlwpeat 2:deeppeat 3:mineral" (src/WildFire.cpp:209). The number of layers actually present is `cd->m_soil.numsl`, and the loops of `Soil_Bgc` run to that number (src/Soil_Bgc.cpp:129, src/Soil_Bgc.cpp:606, src/Soil_Bgc.cpp:790). The layer type is available as the output `LAYERTYPE` (src/Runner.cpp:2920-2932).

The mineral layers are further grouped into three zones by their index counted from the top mineral layer, with `MINEZONE[3] = {2, 6, 14}` (include/layerconst.h:15). The comment gives the depths this corresponds to with the default mineral thicknesses: "minea - 0~0.3m, mineb - 0.3~1.0m, minec - 1m~" (include/layerconst.h:17, with the thicknesses at include/layerconst.h:14).

`Soil_Bgc` treats the types differently in these places:

| Code | Lines | Rule |
|---|---|---|
| Litter placement | src/Soil_Bgc.cpp:140-154 | Aboveground litter and moss death go to the first type-1 layer; root litter to any layer with type above 0. |
| Pool derivatives | src/Soil_Bgc.cpp:798 | Computed only for layers with type above 0. |
| Wood debris modifiers | src/Soil_Bgc.cpp:662-669 | Taken from the first layer with type above 0. |
| Downward movement | src/Soil_Bgc.cpp:836, src/Soil_Bgc.cpp:880, src/Soil_Bgc.cpp:931 | One branch for types 0 and 1, one for type 2, one for type 3. |

## Two copies of the layer pools

The pools live both on the linked list of `Layer` objects owned by `Ground` (include/Layer.h:87-93) and in the arrays of `bd->m_sois`. The layer object knows its array position as `solind`, used as `solind-1` (src/Soil_Bgc.cpp:61). `Soil_Bgc` keeps the two copies in step:

- `afterIntegration` copies all six pools from the arrays to the layer objects after every monthly integration (src/Soil_Bgc.cpp:219-230). The comment says this is done here "instead of Integrator::y2cstate_soi() due to variable access" (src/Soil_Bgc.cpp:217-218). The loop starts at `ground->fstmossl` and stops when the next layer is null, so the last layer of the list is not copied (src/Soil_Bgc.cpp:219-220).
- `assignCarbonBd2LayerMonthly` copies the four carbon pools from the arrays to the layers, and the two organic horizon totals to `ground->organic.shlwc` and `ground->organic.deepc` (src/Soil_Bgc.cpp:56-76). It ends with the open question "What about mineral C ??" (src/Soil_Bgc.cpp:75). It does not copy `orgn` or `avln`.
- `assignCarbonLayer2BdMonthly` copies the four carbon pools from the layers to the arrays and zeroes the array entries below the last soil layer (src/Soil_Bgc.cpp:81-106). It also does not copy nitrogen.

The second and third are called around the two operations that change the layer structure: the adjustment of the soil after a burn (src/Cohort.cpp:806-812) and the yearly re-division of organic layers in the dynamic soil layer step (src/Cohort.cpp:884, src/Cohort.cpp:911).

## The initial distribution over layers

`initializeState` builds the layer pools from three horizon totals read from `parameters/cmt_bgcsoil.txt`: `initshlwc`, `initdeepc`, `initminec` (parameters/cmt_bgcsoil.txt:19-21, src/CohortLookup.cpp:480-482, src/Soil_Bgc.cpp:287-291).

### Organic layers

`initOslayerCarbon` walks the layers from the first soil layer down to the first mineral or rock layer (src/Soil_Bgc.cpp:449-453). Within each organic horizon it uses a power function of depth for the cumulative carbon from the top of the horizon to the bottom of the layer, with $d$ the depth in metres measured from the top of the horizon. For a fibric layer (src/Soil_Bgc.cpp:464-468):

$$C_{cum}(d) = coefshlwa \cdot (100\,d)^{coefshlwb} \cdot 10000$$

and for a humic layer (src/Soil_Bgc.cpp:469-473):

$$C_{cum}(d) = coefdeepa \cdot (100\,d)^{coefdeepb} \cdot 10000$$

The factor 100 converts metres to centimetres and the factor 10000 is commented "from gC/cm2 to gC/m2" (src/Soil_Bgc.cpp:467). The coefficients belong to the ground dimension parameters (`ground->soildimpar`, filled from `chtlu` at src/Ground.cpp:275-280, read at src/CohortLookup.cpp:249-253), which another topic documents. The depth and the cumulative carbon restart at zero at the first moss, first shallow and first deep layer (src/Soil_Bgc.cpp:455-460).

The carbon of a layer is the difference between the cumulative values at its bottom and top. It is split among the four pools by the fixed equilibrium fractions (src/Soil_Bgc.cpp:476-481):

$$rawc = eqrawc \cdot \Delta C,\quad soma = eqsoma \cdot \Delta C,\quad sompr = eqsompr \cdot \Delta C,\quad somcr = eqsomcr \cdot \Delta C$$

Moss layers get zero in all four pools: "moss layers are not 'normal' soil organic layers, so contain no C in the normal soil C pools" (src/Soil_Bgc.cpp:482-489).

A second pass rescales every pool of each organic layer so that the horizon totals equal the inputs (src/Soil_Bgc.cpp:513-538): the factor is `shlwc/cumcarbonshlw` for fibric layers and `deepc/cumcarbondeep` for humic layers (src/Soil_Bgc.cpp:522-526). The power function therefore sets only the shape of the profile within a horizon, and `initshlwc` and `initdeepc` set the amounts. The divisions have no guard against a zero denominator.

### Mineral layers

`initMslayerCarbon` does the same from the first mineral layer down, with depth measured from the top of the mineral soil (src/Soil_Bgc.cpp:547-553):

$$C_{cum}(d) = coefminea \cdot (100\,d)^{coefmineb} \cdot 10000$$

A layer receives carbon only if its increment exceeds 0.01 and its bottom is no deeper than 2.0 m: "somc will not exist more than 2 m intially" (src/Soil_Bgc.cpp:555-565). Both numbers are literals. The pools are then rescaled by `minec/totsomc` when the unscaled total is positive (src/Soil_Bgc.cpp:579-596).

Before this, `initSoilCarbon` raises `initminec` to 0.10 if the input is smaller (src/Soil_Bgc.cpp:432-434).

### Nitrogen

Initial organic and available nitrogen follow the carbon: each layer gets the share of `initsoln` and `initavln` equal to its share of total carbon, with available nitrogen only in layers that hold roots (src/Soil_Bgc.cpp:296-329). The equations are in [soil_nitrogen.md](soil_nitrogen.md).

## Where inputs enter the profile

- Aboveground litter and moss litter enter the raw pool of the first fibric layer; root litter enters the raw pool of every non-moss layer in proportion to `rtlfalfrac[il]` (src/Soil_Bgc.cpp:140-154). Details are in [soil_carbon_pools_and_decomposition.md](soil_carbon_pools_and_decomposition.md).
- Organic nitrogen deposition and the available nitrogen input enter array index 0, the top soil layer of whatever type (src/Soil_Bgc.cpp:965-967, src/Soil_Bgc.cpp:995-997).
- Wood debris is not in any layer (src/Soil_Bgc.cpp:654, src/Soil_Bgc.cpp:813-814).

## How carbon moves between horizons

The second part of `deltastate`, headed "(II) moving/mixing portion of C among layers", moves carbon downward (src/Soil_Bgc.cpp:815-956). The raw pool does not take part in the first transfer: "fibric-C (rawc) will NOT to move between layers" (src/Soil_Bgc.cpp:816). Nothing moves upward, and nothing moves between two layers of the same horizon.

The step is driven by constants set as local variables, not by parameters from a file (src/Soil_Bgc.cpp:817-820):

| Local variable | Value | Meaning given in the code |
|---|---|---|
| `s2dfraction` | `1.0` | The fraction of newly formed resistant carbon in the moss and fibric layers that moves down. |
| `mobiletoco2` | `fsoma * som2co2` | The mobile fraction per unit of respiration in the deep horizon. |
| `xtopdlthick` | `fmin(0.10, cd->m_soil.deepthick)` | "the max. thickness of deep-C layers, which shallow-C can move into" |
| `xtopmlthick` | `0.20` | "the max. thickness of mineral-C layers, which deep-C can move into" |

The transfer is one pass over the layers from top to bottom (src/Soil_Bgc.cpp:832), with running totals carried downward: `s2dcarbon1`, `s2dcarbon2` (physically and chemically resistant carbon leaving the upper horizon), `d2mcarbon` (carbon leaving the deep horizon), and `s2dorgn`, `d2morgn` for the organic nitrogen that goes with them (src/Soil_Bgc.cpp:821-825).

### Step 1: out of the moss and fibric layers

For each layer of type 0 or 1 (src/Soil_Bgc.cpp:836), if the derivative of `sompr` from the decomposition step is positive, the fraction `s2dfraction` of it is added to `s2dcarbon1` and removed from the layer's derivative; the same for `somcr` and `s2dcarbon2` (src/Soil_Bgc.cpp:837-845):

$$S_1 \mathrel{+}= s2dfraction \cdot \max\left(\tfrac{d\,sompr}{dt}, 0\right), \qquad \frac{d\,sompr}{dt} \leftarrow (1 - s2dfraction)\,\frac{d\,sompr}{dt}$$

With `s2dfraction` equal to 1, any net gain of physically or chemically resistant carbon in the fibric horizon is removed from it entirely and passed down; the source flags this itself, "NOTE: may set delta sompr to zero?" (src/Soil_Bgc.cpp:839). A net loss stays where it is. The stated purpose is that "fibric horizon will be coarse-material dominated (active SOM will remain)" (src/Soil_Bgc.cpp:833-835): the raw and active pools are not moved.

**If the next layer down is mineral.** When the layer below has type above 2, the accumulated `s2dcarbon1` and `s2dcarbon2` are added back to this layer's `sompr` and `somcr` derivatives, to "Let the humified SOM C staying in the last fibrous layer, Which later on, if greater than a min. value, will form a new humic layer" (src/Soil_Bgc.cpp:862-873). The source carries a doubt about this condition: "Should this been 'cd->m_soil.type[il+1] > 1'?? Also, not sure how this code will ever execute, since we are w/in the fibric layer check" (src/Soil_Bgc.cpp:864-867). As written, the condition `type[il+1] > 2` is true when a moss or fibric layer lies directly on a mineral layer, that is, when the column has no humic layer.

### Step 2: into the top of the deep organic horizon

For each humic layer (type 2) while thickness remains in the receiving zone (`dlleft > 0`) (src/Soil_Bgc.cpp:880), the layer takes the share of the passed-down carbon equal to the share of `xtopdlthick` that it occupies (src/Soil_Bgc.cpp:883-887):

$$f_{add} = \frac{\min(dz[il],\; dlleft)}{xtopdlthick}, \qquad \frac{d\,sompr}{dt} \mathrel{+}= f_{add}\,S_1, \qquad \frac{d\,somcr}{dt} \mathrel{+}= f_{add}\,S_2$$

So the resistant carbon produced in the fibric horizon arrives in the top 0.10 m of the humic horizon (or all of it, if it is thinner), spread by thickness.

### Step 3: out of the deep organic horizon

In the same branch, so only for humic layers inside the receiving zone, a mobile part of the layer's carbon moves on toward the mineral soil (src/Soil_Bgc.cpp:893-914). With $RH_\Sigma$ the sum of the layer's four respiration fluxes and $m$ equal to `mobiletoco2`:

$$D \mathrel{+}= m\,RH_\Sigma, \qquad \frac{d\,X}{dt} \mathrel{-}= m\,RH_X \quad \text{for each of the four pools } X$$

The comments state the assumptions: "the mobilable portion is assumed to equal the SOMA production ONLY in value", and it "is assumed to be related to decomposition activity, rather than directly to the substrate itself" (src/Soil_Bgc.cpp:893-904). Unlike step 1, all four pools, the raw pool included, lose carbon here, each in proportion to its own respiration. Because the whole branch is conditioned on `dlleft > 0`, a humic layer that lies entirely below the top `xtopdlthick` neither receives from above nor exports to the mineral soil.

### Step 4: into the top of the mineral soil

For each mineral layer (type 3), the layer takes the share of `d2mcarbon` equal to the share of `xtopmlthick` (0.20 m) that it occupies (src/Soil_Bgc.cpp:931-935). The arriving carbon is divided among the active, physically resistant and chemically resistant pools in the proportions those pools already have in the layer; if the layer holds none of the three, it is divided by `fsoma`, `fsompr`, `fsomcr` (src/Soil_Bgc.cpp:936-946):

$$\frac{d\,X}{dt} \mathrel{+}= f_{add}\; D\; \frac{X}{soma + sompr + somcr} \quad \text{for } X \in \{soma, sompr, somcr\}$$

The raw pool of a mineral layer receives nothing from above; its only input is root litter. The loop stops when the 0.20 m is used up (src/Soil_Bgc.cpp:952-954).

### What reaches each horizon, in summary

| Horizon | Carbon gained from | Carbon lost to |
|---|---|---|
| Fibric (type 1) | Aboveground and moss litter (first layer), root litter, its own humification into `soma` | Respiration; all net gain of `sompr` and `somcr` to the humic horizon |
| Humic (type 2), top 0.10 m | Root litter, own humification, `sompr` and `somcr` from above | Respiration; a mobile part of every pool to the mineral soil |
| Humic below 0.10 m | Root litter, own humification | Respiration |
| Mineral (type 3), top 0.20 m | Root litter, own humification, mobile carbon from the humic horizon | Respiration |
| Mineral below 0.20 m | Root litter, own humification | Respiration |

## Organic nitrogen that travels with the carbon

When `nfeed` is on, each transfer carries organic nitrogen, held in the local array `del_orgn[]`, "soil org. N change with SOMC transformation and/or allocation" (src/Soil_Bgc.cpp:830), which is added to the organic nitrogen derivative at src/Soil_Bgc.cpp:963. The code is quoted here as written, because several of its statements are not what a mass balance would give.

- **Leaving a moss or fibric layer** (src/Soil_Bgc.cpp:847-860). With `totsomc` the layer's total carbon: if `totsomc > s2dcarbon1 + s2dcarbon2`, then `del_orgn[il] = -(s2dcarbon1+s2dcarbon2)/totsomc * tmp_sois.orgn[il]`, otherwise 0. The amount is added to `s2dorgn`. The carbon in this ratio is the running total accumulated over this layer and every layer above it, not this layer's own contribution.
- **Fibric layer on mineral** (src/Soil_Bgc.cpp:875-877): `del_orgn[il] += s2dorgn`, returning the nitrogen with the carbon.
- **Arriving in a humic layer** (src/Soil_Bgc.cpp:889-891): `del_orgn[il] += s2dorgn`. The whole of `s2dorgn` is added, without the factor `dcaddfrac` that scales the carbon two lines above.
- **Leaving a humic layer** (src/Soil_Bgc.cpp:916-927): when the layer respires, if `totsomc > totmobile` then `del_orgn[il] = -totmobile/totsomc * tmp_sois.orgn[il]`, otherwise `del_orgn[il] = 0.0`. Both are assignments, not increments, so they replace the `s2dorgn` that was added to the same element a few lines earlier. The amount is added to `d2morgn`.
- **Arriving in a mineral layer** (src/Soil_Bgc.cpp:948-950): `del_orgn[il] = d2morgn * dcaddfrac`.

Read together: in a humic layer that respires, the organic nitrogen that left the fibric horizon is subtracted there and is not added to the humic layer, because the assignment at src/Soil_Bgc.cpp:921 or src/Soil_Bgc.cpp:923 overwrites the addition at src/Soil_Bgc.cpp:890. This is a statement about what the lines do; the source has no comment on it.

## Carbon and layer structure

`Soil_Bgc` changes the amount of carbon in layers, never their thickness or number. Those are changed in `Ground`, using the pools this class maintains. The links, for orientation only:

- At the start of each year, when the dynamic soil layer module is on, the thickness of every organic layer is recomputed from its carbon (src/Cohort.cpp:887-889, src/Ground.cpp:2028-2052), through the inverse of the power function used for initialization (src/Ground.cpp:2087-2091), and the layers are re-divided (src/Cohort.cpp:909).
- A new humic layer is formed from the last fibric layer when `0.5*soma + sompr + somcr` of that layer reaches the carbon equivalent of the minimum deep thickness `MINDEPTHICK`; the new layer takes half of `soma` and all of `sompr`, `somcr`, `orgn` and `avln` (src/Ground.cpp:1465-1490, include/layerconst.h:36). This is the "later on ... will form a new humic layer" that the comment at src/Soil_Bgc.cpp:869-873 refers to.
- After these operations the layer pools are copied back to the arrays with `assignCarbonLayer2BdMonthly` (src/Cohort.cpp:911).

## How the horizon and profile totals are summed

The totals are not computed in `Soil_Bgc`. They are computed in `BgcData::soil_updatePools` (src/BgcData.cpp:336-434), which is called from `BgcData::soil_endOfMonth` right after the soil integration (src/BgcData.cpp:281-285, src/Cohort.cpp:747) and once more at the end of the cohort's month, after the disturbance step, because "This is especially important after fire, because otherwise the model enters the next month's integration with old values" (src/Cohort.cpp:410-415).

The routine zeroes every total (src/BgcData.cpp:338-348), then loops over all `MAX_SOI_LAY` array entries (src/BgcData.cpp:351). For each it forms the layer total (src/BgcData.cpp:352-353):

$$tsomc[il] = rawc[il] + soma[il] + sompr[il] + somcr[il]$$

and adds it to one horizon total according to the layer type (src/BgcData.cpp:355-372):

| Total | Rule | Lines |
|---|---|---|
| `m_soid.shlwc` | Sum of `tsomc` over layers of type 1 | src/BgcData.cpp:355-356 |
| `m_soid.deepc` | Sum of `tsomc` over layers of type 2 | src/BgcData.cpp:357-358 |
| `m_soid.mineac` | Sum of `tsomc` over mineral layers with mineral index 0 to `MINEZONE[0]` (0 to 2) | src/BgcData.cpp:360-362 |
| `m_soid.minebc` | Mineral index above `MINEZONE[0]` up to `MINEZONE[1]` (3 to 6) | src/BgcData.cpp:364-366 |
| `m_soid.minecc` | Mineral index above `MINEZONE[1]` up to `MINEZONE[2]` (7 to 14) | src/BgcData.cpp:368-370 |

The mineral index `mlind` starts at 0 and increases by one for each type-3 layer (src/BgcData.cpp:349, src/BgcData.cpp:371).

Then, for the same layer, each pool is added to its profile total if it is not negative (src/BgcData.cpp:373-390): `rawcsum`, `somasum`, `somprsum`, `somcrsum`, `orgnsum`, `avlnsum`. These six sums have no condition on layer type; they run over every array entry.

### From the totals to the outputs

| Output | Written from | Lines in `src/Runner.cpp` | Layers included |
|---|---|---|---|
| `SHLWC` | `m_soid.shlwc` (monthly), `y_soid.shlwc` (yearly) | src/Runner.cpp:4805, src/Runner.cpp:4814 | Type 1 only |
| `DEEPC` | `m_soid.deepc`, `y_soid.deepc` | src/Runner.cpp:1666, src/Runner.cpp:1675 | Type 2 only |
| `MINEC` | `m_soid.mineac + m_soid.minebc + m_soid.minecc`, and the `y_soid` equivalents | src/Runner.cpp:3302-3304, src/Runner.cpp:3314-3316 | Type 3 only; the three zones are added at output time, there is no stored `minec` total |
| `AVLN` | `m_soid.avlnsum`, `y_soid.avlnsum`; per layer `m_sois.avln[il]`, `y_sois.avln[il]` | src/Runner.cpp:1218, src/Runner.cpp:1227, src/Runner.cpp:1192, src/Runner.cpp:1204 | All layers |
| `ORGN` | `m_soid.orgnsum`, `y_soid.orgnsum`; per layer `m_sois.orgn[il]`, `y_sois.orgn[il]` | src/Runner.cpp:4034, src/Runner.cpp:4043, src/Runner.cpp:4008, src/Runner.cpp:4020 | All layers |
| `SOC` | The four pools summed at output time, per layer or over all layers | src/Runner.cpp:5052-5055, src/Runner.cpp:5088-5091 | All layers |

Three properties follow from the summing code:

- Carbon held in a moss layer (type 0) is in none of `SHLWC`, `DEEPC`, `MINEC`, because no branch of the type test adds it (src/BgcData.cpp:355-372). It is in `SOC` and in the four pool sums. Since no carbon derivative is computed for moss layers and they are initialized to zero, this matters only if a layer that holds carbon is later classified as moss.
- `SHLWC + DEEPC + MINEC` and `SOC` are therefore equal only when the moss layers hold no carbon and no pool is negative.
- The yearly value of every pool and pool total is the December value, not a mean: "Annual value should be the December value, not averaged or summed" (src/BgcData.cpp:403-433). Yearly fluxes, in contrast, are sums of the twelve months (src/BgcData.cpp:310-333).

`config/output_spec.csv` describes `SHLWC` as "Fibric horizon carbon", `DEEPC` as "Amorphous (humic) horizon carbon" and `MINEC` as "Mineral horizon carbon", all in g/m2 (config/output_spec.csv:80, config/output_spec.csv:19, config/output_spec.csv:53). The calibration targets use the same three outputs under the names `CarbonShallow`, `CarbonDeep` and `CarbonMineralSum`, and `ORGN` and `AVLN` under `OrganicNitrogenSum` and `AvailableNitrogenSum` (pyddt/src/pyddt/calibration/calibration_targets.py:26-30).

The two values `ground->organic.shlwc` and `ground->organic.deepc` that `assignCarbonBd2LayerMonthly` sets from `bd->m_soid.shlwc` and `bd->m_soid.deepc` (src/Soil_Bgc.cpp:72-73) are trackers on the `Ground` side, described in their declaration as used "to determine if a shallow Organic" or "deep Organic" horizon exists (include/Organic.h:18, include/Organic.h:23). They are copies of the totals above, not a separate computation.
