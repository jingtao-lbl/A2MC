**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The four soil carbon pools per layer, the decomposition equation of each, the temperature and moisture modifiers, heterotrophic respiration, the transfer fractions between pools, surface wood debris, and how litter from vascular plants and from moss enters the soil.
**Last verified:** 2026-11-19

# Soil carbon pools and decomposition

## The pools

Every soil layer holds four carbon pools. Their code names and the meaning the source gives them are in the comments of `deltac` (src/Soil_Bgc.cpp:601-604):

| Pool | Code name | Comment in the source | Output variable |
|---|---|---|---|
| Raw litter | `rawc` | "for littering materials (in model, rawc)" (src/Soil_Bgc.cpp:601) | `SOMRAWC` (src/Runner.cpp:5563, src/Runner.cpp:5590) |
| Active | `soma` | "for active SOM (in model, soma)" (src/Soil_Bgc.cpp:602) | `SOMA` (src/Runner.cpp:5373, src/Runner.cpp:5399) |
| Physically resistant | `sompr` | "for PR SOM (in model, sompr)" (src/Soil_Bgc.cpp:603) | `SOMPR` (src/Runner.cpp:5500, src/Runner.cpp:5527) |
| Chemically resistant | `somcr` | "for CR SOM (in model, somcr)" (src/Soil_Bgc.cpp:604) | `SOMCR` (src/Runner.cpp:5436, src/Runner.cpp:5464) |

The same four names exist in three places, and the routines of this class copy between them:

- On each `Layer` object of the ground column: `rawc`, `soma`, `sompr`, `somcr` (include/Layer.h:87-90).
- In the monthly state `bd->m_sois`, as arrays indexed by soil layer (src/Soil_Bgc.cpp:61-64).
- In the integrator's work copies `tmp_sois` (trial state) and `del_sois` (derivative) (include/Soil_Bgc.h:28-29).

A fifth carbon pool, `wdebrisc`, is wood debris lying on the ground surface. It is one number, not a layer array (include/states.h:251), and is described in its own section below.

The per-layer total is `tsomc[il] = rawc + soma + sompr + somcr` (src/Soil_Bgc.cpp:234-235, and again at src/BgcData.cpp:351-352).

Units: `config/output_spec.csv` gives the pool outputs as g/m2 (config/output_spec.csv:95-98) and the fluxes as g/m2/time (config/output_spec.csv:76). No unit comment for the pools was found in `Soil_Bgc.cpp` itself, apart from the conversion comment "from gC/cm2 to gC/m2" in the initialization (src/Soil_Bgc.cpp:467).

## The rate constants: from `kdc*` to `kd*[layer]`

The four calibrated rate constants are read from `parameters/cmt_calparbgc.txt` (labels `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr`; in the CMT00 block at parameters/cmt_calparbgc.txt:21-24) into the `CohortLookup` members of the same names (src/CohortLookup.cpp:181-184), and copied into `calpar` (src/Soil_Bgc.cpp:386-389). The header comments call them respiration rates "(at 0oC)" (include/CohortLookup.h:46-50), which matches the temperature modifier below being 1 at a soil temperature of 0.

The equations do not use `calpar.kdc*` directly. Once a month, before the integration, `updateKdyrly4all` fills four per-layer arrays `bgcpar.kdrawc[il]`, `bgcpar.kdsoma[il]`, `bgcpar.kdsompr[il]`, `bgcpar.kdsomcr[il]` (src/Soil_Bgc.cpp:1126-1129), and `deltac` reads those (src/Soil_Bgc.cpp:620-623).

With `nfeed` off, the per-layer value is the calibrated value unchanged (src/Soil_Bgc.cpp:1096-1099, src/Soil_Bgc.cpp:1104).

With `nfeed` on, each rate constant is adjusted by the C:N ratio of recent litter in that layer (src/Soil_Bgc.cpp:1104-1124). The adjustment is `getKdyrly` (src/Soil_Bgc.cpp:1137):

$$k_{d,X}[il] = k_{dc,X}\,\frac{\left(\overline{CN}_{ltr}[il]\right)^{-0.784}}{\left(lcclnc\right)^{-0.784}} = k_{dc,X}\left(\frac{lcclnc}{\overline{CN}_{ltr}[il]}\right)^{0.784}$$

where $X$ is one of the four pools, $k_{dc,X}$ the calibrated value, `lcclnc` the reference litter C:N from `parameters/cmt_bgcsoil.txt` (parameters/cmt_bgcsoil.txt:10, src/CohortLookup.cpp:471, src/Soil_Bgc.cpp:399), and $\overline{CN}_{ltr}[il]$ the mean of the stored monthly litter C:N values of the layer. The exponent `-0.784` is a literal in the code.

How $\overline{CN}_{ltr}$ is built:

- Each month `prepareIntegration` sets `bd->m_soid.ltrfcn[i] = ltrflc[i]/ltrfln[i]` when both are positive, and `0.0` otherwise (src/Soil_Bgc.cpp:156-160).
- At the end of each month that value is pushed to the front of the per-layer queue `prvltrfcnque[il]`, and the queue is trimmed to 12 entries (src/BgcData.cpp:394-400).
- `updateKdyrly4all` averages every entry of the queue, dividing by the number of entries (src/Soil_Bgc.cpp:1106-1111).
- If the mean is positive the adjustment is applied; if it is zero the calibrated value is used (src/Soil_Bgc.cpp:1113-1123).

Two consequences follow from those lines. A month with no litter in a layer contributes a zero to the mean rather than being skipped, because the zero is stored (src/Soil_Bgc.cpp:159) and counted in `numrec` (src/Soil_Bgc.cpp:1107-1110). And the comment above the call says the rate "will updated based on previous 12 month accumulative littering C/N" (src/Soil_Bgc.cpp:163-164); the code computes a mean of monthly ratios, not a ratio of accumulated carbon to accumulated nitrogen.

With `nfeed` off the adjustment branch is not entered at all (src/Soil_Bgc.cpp:1104), so `lcclnc` has no effect in a stage that runs without nitrogen feedback. `getKdyrly` is the only place `bgcpar.lcclnc` is used (src/Soil_Bgc.cpp:1114-1117).

On a restart, the queue is reloaded in a loop over ten stored values, and `clear()` is called inside that loop on every pass (src/Soil_Bgc.cpp:368-375), so after the loop the queue holds at most the last of the ten values.

## The modifiers

### Moisture: `rhmoist`

For a layer whose temperature `ed->m_sois.ts[il]` is below zero, the moisture modifier is replaced by the parameter `rhmoistfrozen` (src/Soil_Bgc.cpp:609-610). The comment says "this condition allows for winter respiration (Natali et al. 2019, Nature Climate Change)" (src/Soil_Bgc.cpp:607-608).

Otherwise it is `getRhmoist` of the liquid saturation `ed->m_soid.sws[il]` (src/Soil_Bgc.cpp:614-617). `sws` is "soil liquid water saturation (liq vwc/ total porosity) for use in Soil_Bgc" (include/diagnostics.h:133-134), computed as `getVolLiq()/poro` (src/Soil_Env.cpp:1197) and averaged over the days of the month (src/EnvData.cpp:545). The function (src/Soil_Bgc.cpp:1041-1046), writing $v$ for `sws`:

$$f_M = \frac{(v - moistmin)(v - moistmax)}{(v - moistmin)(v - moistmax) - (v - moistopt)^2}, \qquad f_M \leftarrow \max(f_M, 0)$$

What the form implies, from the algebra alone:

- At $v = moistopt$ the second term of the denominator vanishes and $f_M = 1$.
- At $v = moistmin$ or $v = moistmax$ the numerator is zero and $f_M = 0$.
- Outside the interval between `moistmin` and `moistmax` the numerator is positive and the denominator can take either sign; the only guard is the clip of negative values to zero (src/Soil_Bgc.cpp:1044-1046). There is no guard against a zero denominator.

The comment "set moistlim always 1" directly above the computation (src/Soil_Bgc.cpp:1040) does not describe what the code does; the code computes the response above.

The three parameters come from `parameters/cmt_bgcsoil.txt` in the file order `moistmin`, `moistopt`, `moistmax` (parameters/cmt_bgcsoil.txt:7-9), are read in that order into members of the same names (src/CohortLookup.cpp:468-470), and are passed to the function in its own argument order `moistmin, moistmax, moistopt` (src/Soil_Bgc.cpp:615-617 against src/Soil_Bgc.cpp:1037-1038). The names match at each step, so there is no swap.

### Temperature: `rhq10`

`getRhq10` (src/Soil_Bgc.cpp:1053), with $T_s$ the layer temperature `ed->m_sois.ts[il]` (src/Soil_Bgc.cpp:619):

$$f_T = rhq10^{\,T_s/10}$$

The reference temperature is 0: $f_T = 1$ at $T_s = 0$. The modifier is applied at every temperature, including below zero, where it is smaller than 1 for `rhq10` greater than 1 and multiplies `rhmoistfrozen`. The parameter is the first line of the `cmt_bgcsoil.txt` block (parameters/cmt_bgcsoil.txt:5, src/CohortLookup.cpp:466, src/Soil_Bgc.cpp:390).

Both modifiers are stored per layer as diagnostics, `bd->m_soid.rhmoist[il]` and `bd->m_soid.rhq10[il]` (src/Soil_Bgc.cpp:610-619).

## Respiration of each pool

`deltac` computes one respiration flux per pool per layer, each first-order in the pool, with the same two modifiers. For the raw pool (src/Soil_Bgc.cpp:625-630):

$$RH_{raw}[il] = k_{d,raw}[il]\; rawc[il]\; f_M[il]\; f_T[il]$$

for the active pool (src/Soil_Bgc.cpp:632-637):

$$RH_{soma}[il] = k_{d,soma}[il]\; soma[il]\; f_M[il]\; f_T[il]$$

for the physically resistant pool (src/Soil_Bgc.cpp:639-644):

$$RH_{sompr}[il] = k_{d,sompr}[il]\; sompr[il]\; f_M[il]\; f_T[il]$$

and for the chemically resistant pool (src/Soil_Bgc.cpp:646-651):

$$RH_{somcr}[il] = k_{d,somcr}[il]\; somcr[il]\; f_M[il]\; f_T[il]$$

Each flux is set to zero when its pool is not positive (src/Soil_Bgc.cpp:628-630, 635-637, 642-644, 649-651). The pool values are the integrator's trial state `tmp_sois` (src/Integrator.cpp:561-564). The loop runs over all `cd->m_soil.numsl` layers, moss layers included (src/Soil_Bgc.cpp:606).

The role of the four calibrated parameters is therefore direct: `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr` are, after the C:N adjustment, the first-order coefficients of these four fluxes. For a given pool size and given modifiers, a larger coefficient gives a larger flux from that pool.

## Heterotrophic respiration

These four fluxes are what the model reports as heterotrophic respiration of soil organic matter. The integrator accumulates them over the month as flux variables (src/Integrator.cpp:620-623) and stores them in `bd->m_soi2a.rhrawc[]`, `rhsoma[]`, `rhsompr[]`, `rhsomcr[]` (src/Integrator.cpp:496-499). `BgcData::soil_endOfMonth` sums each over the layers (src/BgcData.cpp:296-300) and adds the four sums (src/BgcData.cpp:305-308):

$$RH_{som} = \sum_{il}\left(RH_{raw}[il] + RH_{soma}[il] + RH_{sompr}[il] + RH_{somcr}[il]\right)$$

`m_soi2a.rhsom` is the variable written as the output `RHSOM` (src/Runner.cpp:4605), and the per-layer version of `RHSOM` is the sum of the four per-pool fluxes of the layer (src/Runner.cpp:4573-4576). Wood debris respiration is not included in `rhsom`; it is the separate output `RHDWD` (src/Runner.cpp:4537). Net ecosystem production subtracts both: `nep = nppall - rhsom - rhwdeb` (src/BgcData.cpp:52).

## Transfer fractions: what decomposition produces

`deltastate` turns the respiration fluxes into pool changes. Its opening comment states the assumption (src/Soil_Bgc.cpp:771-779): following "Jenkinson et al, 1977, soil science 123: 298 - 305", "when C is respired, 1 C will produce: 0.076 microbial biomass C, 0.125 physically-resistant C, 0.0035 chemically-resistant C and the rest are released as CO2", and "In this code, those fractions can be as inputs".

Four parameters of `cmt_bgcsoil.txt` carry that scheme (src/Soil_Bgc.cpp:780-786):

| Parameter | Comment in the code | Read at |
|---|---|---|
| `som2co2` | "the ratio of SOM products per unit of CO2 respired" (src/Soil_Bgc.cpp:779) | parameters/cmt_bgcsoil.txt:14, src/CohortLookup.cpp:475, src/Soil_Bgc.cpp:398 |
| `fsoma` | "the fraction of SOMA in total SOM product" (src/Soil_Bgc.cpp:781) | parameters/cmt_bgcsoil.txt:11, src/CohortLookup.cpp:472, src/Soil_Bgc.cpp:395 |
| `fsompr` | "the fraction of SOMPR in total SOM product" (src/Soil_Bgc.cpp:783) | parameters/cmt_bgcsoil.txt:12, src/CohortLookup.cpp:473, src/Soil_Bgc.cpp:396 |
| `fsomcr` | "the fraction of SOMCR in total SOM product" (src/Soil_Bgc.cpp:785) | parameters/cmt_bgcsoil.txt:13, src/CohortLookup.cpp:474, src/Soil_Bgc.cpp:397 |

Write $s$ for `som2co2`, $L_C[il]$ for the litter carbon entering layer $il$ (`ltrflc[il]`), and $RH_\Sigma[il]$ for the sum of the four respiration fluxes of the layer (src/Soil_Bgc.cpp:791-794). For every layer that is not a moss layer (`cd->m_soil.type[il] > 0`, src/Soil_Bgc.cpp:798) the derivatives before vertical movement are:

$$\frac{d\,rawc}{dt} = L_C - RH_{raw}\,(1 + s) \qquad \text{(src/Soil\_Bgc.cpp:800)}$$

$$\frac{d\,soma}{dt} = RH_\Sigma\; s\; fsoma - RH_{soma}\,(1 + s) \qquad \text{(src/Soil\_Bgc.cpp:802-803)}$$

$$\frac{d\,sompr}{dt} = RH_\Sigma\; s\; fsompr - RH_{sompr}\,(1 + s) \qquad \text{(src/Soil\_Bgc.cpp:805-806)}$$

$$\frac{d\,somcr}{dt} = RH_\Sigma\; s\; fsomcr - RH_{somcr}\,(1 + s) \qquad \text{(src/Soil\_Bgc.cpp:808-809)}$$

Reading these equations:

- The total carbon leaving a pool is $(1+s)$ times its respiration flux: one part is released as CO2 and $s$ parts become new organic matter. The decomposition rate of a pool is therefore $(1+s)\,k_d\,f_M\,f_T$ times the pool, not $k_d\,f_M\,f_T$ times the pool.
- The new organic matter formed in a layer is $s\,RH_\Sigma$, pooled from all four sources and split among the active, physically resistant and chemically resistant pools by `fsoma`, `fsompr`, `fsomcr`. The raw pool receives none of it; its only input is litter.
- Every pool, including the three humified ones, feeds every humified pool, since the split is applied to $RH_\Sigma$ and not to each source separately.
- Adding the four derivatives gives $L_C - RH_\Sigma + s\,RH_\Sigma\,(fsoma + fsompr + fsomcr - 1)$. Carbon is conserved within the layer only if the three fractions sum to 1. The code does not check or normalize the sum. The CMT00 values in the file are 0.372, 0.611 and 0.017, which sum to 1.000 (parameters/cmt_bgcsoil.txt:11-13).
- For moss layers (`type == 0`) these derivatives are not computed, so they stay at the zero set by `clear_del_structs` (src/Soil_Bgc.cpp:267-270), even though `deltac` computes respiration for any layer whose pools are positive.

After this step `deltastate` moves part of the newly formed carbon downward between horizons. That second step changes where the carbon is, not how much there is, and is described in [layers_and_vertical_distribution.md](layers_and_vertical_distribution.md).

## The equilibrium fractions used for initialization

The initial split of a layer's carbon among the four pools does not use the rate constants. `initializeParameter` sets four fixed fractions from the pool sizes quoted from Jenkinson and Rayner (1977), "1t plant C / ha / yr for 10,000yrs, will produce: 0.48t RAWC + 0.28t SOMA + 11.3t SOMPR + 12.2t SOMCR = 24.26 tC" (src/Soil_Bgc.cpp:407-413):

$$eqrawc = \frac{0.48}{24.26},\quad eqsoma = \frac{0.28}{24.26},\quad eqsompr = \frac{11.3}{24.26},\quad eqsomcr = \frac{12.2}{24.26}$$

The comment "Alternatively these can be estimated from Ks calibrated" (src/Soil_Bgc.cpp:406) and the struct comment "can be estimated from soilpar_cal: k values" (include/parameters.h:218-220) describe an alternative the code does not implement. These fractions multiply the layer carbon in `initOslayerCarbon` (src/Soil_Bgc.cpp:478-481) and `initMslayerCarbon` (src/Soil_Bgc.cpp:556-559).

## Wood debris at the ground surface

Dead standing wood left by a fire falls to the ground as `d2wdebrisc`, set by the vegetation routine for 108 months after a disturbance at a rate of one ninth of the initial dead carbon per year (src/Vegetation_Bgc.cpp:287-289) and summed over plant functional types (src/Cohort.cpp:1256). `prepareIntegration` copies it (src/Soil_Bgc.cpp:208).

Its respiration uses the rate constant and the two modifiers of the first layer that is not moss (src/Soil_Bgc.cpp:662-669), and is computed only when the pool is positive (src/Soil_Bgc.cpp:657, src/Soil_Bgc.cpp:671):

$$RH_{wdeb} = k_{d,raw}[il_1]\; wdebrisc\; f_M[il_1]\; f_T[il_1]$$

where $il_1$ is the first layer with `type > 0`. So `kdcrawc` also controls wood debris decay. The pool derivative is (src/Soil_Bgc.cpp:814):

$$\frac{d\,wdebrisc}{dt} = d2wdebrisc - RH_{wdeb}$$

There is no $(1+s)$ factor and no transfer to any soil pool: all wood debris carbon that decomposes is released as CO2. The pool is the output `DWDC` (src/Runner.cpp:1880) and the flux is `RHDWD` (src/Runner.cpp:4537).

## How litter enters the soil

All litter input is assembled once a month in `prepareIntegration`, into the member arrays `ltrflc[]` (carbon) and `ltrfln[]` (nitrogen), "litterfall C into each soil layer" and "litterfall N into each soil layer" (include/Soil_Bgc.h:92-93). It enters only the raw pool (src/Soil_Bgc.cpp:800).

### The inputs from vegetation

| Quantity | Meaning | Where it is formed |
|---|---|---|
| `bd->m_v2soi.ltrfalcall` | Litterfall carbon of all vascular plant functional types, all compartments; the aggregation comment says "excluding moss/lichen" | src/Cohort.cpp:1239, src/Cohort.cpp:1291-1294 |
| `bd->m_v2soi.ltrfalc[I_root]` | The root part of it; summed over vascular types only | src/Cohort.cpp:1270-1273 |
| `bd->m_v2soi.mossdeathc` | Litterfall of non-vascular types (moss, lichen). Within a non-vascular type every compartment's litterfall is added to `mossdeathc` instead of `ltrfalcall` | src/Vegetation_Bgc.cpp:805-809, src/Cohort.cpp:1296-1301 |
| `bd->m_v2soi.rtlfalfrac[il]` | The fraction of root litter that goes to layer `il` | src/Cohort.cpp:1320-1342 |

`rtlfalfrac[il]` is each type's fine-root fraction in the layer, weighted by that type's root litterfall carbon, summed over the types with cover, and normalized so the layers sum to 1 (src/Cohort.cpp:1324-1328, src/Cohort.cpp:1336-1341). The fine-root fraction per layer is assigned only for non-moss layers (src/Cohort.cpp:950-954).

### The split into aboveground and belowground

`prepareIntegration` separates the vascular litter (src/Soil_Bgc.cpp:120-123):

$$L_{blw} = ltrfalc[I\_root], \qquad L_{abv} = \max\left(0,\; ltrfalcall - L_{blw}\right)$$

and the same for nitrogen with `ltrfaln[I_root]` and `ltrfalnall`. A comment proposes computing the aboveground part as stem plus leaf instead (src/Soil_Bgc.cpp:125-127); the code uses the subtraction.

### The placement

The loop over layers has two branches (src/Soil_Bgc.cpp:140-154):

- **The first shallow organic layer.** The condition is a layer of type 1 that is either layer 0 or preceded by a layer that is not type 1 (src/Soil_Bgc.cpp:140-141). The comment reads "always put the litterfall from vascular and moss in the first non-moss soil layer" (src/Soil_Bgc.cpp:142-143). It receives (src/Soil_Bgc.cpp:144):

$$L_C[il] = L_{abv} + mossdeathc + rtlfalfrac[il]\; L_{blw}$$

  and the nitrogen analogue (src/Soil_Bgc.cpp:146). `abvlfc` and `abvlfn` are then set to zero so they are used once (src/Soil_Bgc.cpp:147-148).
- **Every other non-moss layer** (`type > 0`) receives only its share of root litter (src/Soil_Bgc.cpp:149-153):

$$L_C[il] = rtlfalfrac[il]\; L_{blw}$$

So all aboveground vascular litter and all moss litter enter the raw pool of the top fibric layer, and root litter enters the raw pool of whichever layer the roots are in. The source comments on the consequence for deep layers: "root death is the reason for deep SOM increment" (src/Soil_Bgc.cpp:799).

Three things the code does not do, visible in the same lines:

- A moss layer (type 0) matches neither branch, so nothing is assigned to its `ltrflc` in this loop. Moss death carbon is added to the first fibric layer, not to the moss layer.
- If the column has no layer of type 1, the first branch never runs and the aboveground litter and moss death are assigned to no layer. The source carries a `FIX` note about this: "There *must* be a shallow layer ... else if fstshlwl==NULL and there is litterfall, ERROR" (src/Soil_Bgc.cpp:130-136). No error is raised by the code as written.
- The arrays are not zeroed inside the loop, so a layer that matches neither branch keeps the value it had from the previous month. They are initialized once, in the constructor (src/Soil_Bgc.cpp:40-44).

The litter C:N ratio of each layer, `bd->m_soid.ltrfcn[i]`, is recorded in the same loop (src/Soil_Bgc.cpp:156-160) and feeds the rate-constant adjustment described above.

## Summary: the carbon cycle of one non-moss layer

1. Litter enters `rawc` (src/Soil_Bgc.cpp:800).
2. Each pool loses $(1+s)\,RH_X$; $RH_X$ is released as CO2 and reported in `RHSOM` (src/Soil_Bgc.cpp:800-809, src/BgcData.cpp:305-308).
3. The $s\,RH_\Sigma$ of new organic matter is split by `fsoma`, `fsompr`, `fsomcr` among the three humified pools (src/Soil_Bgc.cpp:802-809).
4. Part of that new matter is then moved to lower horizons by the fixed rules of [layers_and_vertical_distribution.md](layers_and_vertical_distribution.md) (src/Soil_Bgc.cpp:815-956).
5. The integrator advances the pools with these derivatives and stores them back in `bd->m_sois` (src/Integrator.cpp:587-590, src/Integrator.cpp:456-459).
