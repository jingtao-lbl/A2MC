**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Organic and available nitrogen per soil layer, the immobilization factor and net mineralization (the role of `micbnup`), nitrogen inputs and losses, how available nitrogen is supplied to plant uptake, and what the `nfeed`, `avlnflg` and `baseline` switches change.
**Last verified:** 2026-11-20

# Soil nitrogen

## The pools

Each soil layer holds two nitrogen pools (include/Layer.h:92-93, src/Soil_Bgc.cpp:226-227):

| Pool | Code name | Profile sum | Output variable |
|---|---|---|---|
| Organic nitrogen | `orgn[il]` | `m_soid.orgnsum` (src/BgcData.cpp:385-387) | `ORGN` (src/Runner.cpp:4008 per layer, src/Runner.cpp:4034 total) |
| Available (inorganic) nitrogen | `avln[il]` | `m_soid.avlnsum` (src/BgcData.cpp:388-390) | `AVLN` (src/Runner.cpp:1192 per layer, src/Runner.cpp:1218 total) |

Organic nitrogen is one pool per layer. It is not split among the four carbon pools; wherever the code needs the nitrogen that travels with some carbon it assumes one C:N ratio for the whole layer ("assuming C/N same for all SOM components", src/Soil_Bgc.cpp:853-854).

A third nitrogen pool, `wdebrisn`, is the nitrogen of surface wood debris (include/Soil_Bgc.h:89, src/Soil_Bgc.cpp:242).

## The three switches

`Soil_Bgc` holds three integer members that shadow the model-wide switches (include/Soil_Bgc.h:76-86). They are set every month from `ModelData` through `prepareIntegration` (src/Cohort.cpp:742-743, src/Soil_Bgc.cpp:111-113). `ModelData` holds one value of each switch per run stage, read from `stage_settings` of the configuration file (src/ModelData.cpp:47-49 for the pre-run, src/ModelData.cpp:56-58 for equilibrium, and likewise to src/ModelData.cpp:83-85). In the shipped `config/config.js` all three are `false` in the first stage block and `true` in the four later ones (config/config.js:68-70, config/config.js:78-80, config/config.js:108-110).

| Switch | Comment in `ModelData.h` | What it gates in `Soil_Bgc.cpp` |
|---|---|---|
| `nfeed` | "when true, allows N uptake to be limited by soil conditions which then controls plant growth. Basically its a switch for soil-plant N process module." (include/ModelData.h:157-159) | Everything about soil nitrogen: see the list below. |
| `avlnflg` | "inorganic N in/out module - partial open N cycle" (include/ModelData.h:155) | Which of two formulas gives the available nitrogen loss `avlnlost` (src/Soil_Bgc.cpp:712-744). |
| `baseline` | "When true allowing ninput and nlost to be used for adjusting c/n of soil - partial open N cycle" (include/ModelData.h:161-162) | Which of two branches sets the organic nitrogen loss `orgnlost` (src/Soil_Bgc.cpp:746-764). |

The comment on `baseline` in `Soil_Bgc.h` is a copy of the `avlnflg` comment, "open-N cycle switch; otherwise, N budget method used to balance the N I/O from the ecosystem" (include/Soil_Bgc.h:82-86); the `ModelData.h` comment above is the one that describes it.

`avlnflg` and `baseline` are read only inside the `if (this->nfeed == 1)` block of `deltan` (src/Soil_Bgc.cpp:677, src/Soil_Bgc.cpp:712, src/Soil_Bgc.cpp:746, src/Soil_Bgc.cpp:765). With `nfeed` off they change nothing in this class.

### What `nfeed` turns on

With `nfeed` off, `Soil_Bgc` computes carbon only. Each of the following runs only when `nfeed` is 1:

1. The litter C:N adjustment of the four decomposition rate constants (src/Soil_Bgc.cpp:1104-1124). See [soil_carbon_pools_and_decomposition.md](soil_carbon_pools_and_decomposition.md).
2. The copy of root nitrogen extraction into `rtnextract[]` (src/Soil_Bgc.cpp:167-171).
3. The moisture factor `knmoist[]` (src/Soil_Bgc.cpp:175-177).
4. The drainage-zone totals `totdzliq` and `totdzavln` (src/Soil_Bgc.cpp:183-200).
5. The organic nitrogen input from fire redeposition (src/Soil_Bgc.cpp:202-204).
6. The copy of the debris nitrogen input `d2wdebrisn` (src/Soil_Bgc.cpp:210-212).
7. All of `deltan`: immobilization, net mineralization, losses (src/Soil_Bgc.cpp:677-765).
8. The organic nitrogen that travels with carbon moved between horizons (src/Soil_Bgc.cpp:847-860, src/Soil_Bgc.cpp:875-877, src/Soil_Bgc.cpp:889-891, src/Soil_Bgc.cpp:916-927, src/Soil_Bgc.cpp:948-950).
9. The derivatives of `orgn`, `avln` and `wdebrisn` (src/Soil_Bgc.cpp:959-1034).

With `nfeed` off the nitrogen derivatives keep the zero written by `clear_del_structs` (src/Soil_Bgc.cpp:271-272), so `orgn` and `avln` do not change. The integrator also tests the nitrogen pools for negative values and for convergence only when `nfeed` is on (src/Integrator.cpp:694-702, src/Integrator.cpp:919-931).

## The moisture factor `knmoist`

Once a month, for every layer (src/Soil_Bgc.cpp:175-177), from the liquid saturation `sws` (include/diagnostics.h:133-134):

$$k_{n,moist}[il] = sws[il]^3 \quad\text{if } sws[il] > 0, \text{ else } 0 \qquad \text{(src/Soil\_Bgc.cpp:1144-1146)}$$

The exponent 3 is a literal. The factor is used here for immobilization and, in the vegetation routine, for plant nitrogen uptake; the comment there says "'bd->m_soid.knmoist' is updated in Soil_bgc.cpp" (src/Vegetation_Bgc.cpp:1036).

## The immobilization factor `nimmob`

`deltan` calls `getNimmob` for each layer with the layer's liquid water, total carbon, organic nitrogen, available nitrogen, `knmoist` and the parameter `kn2` (src/Soil_Bgc.cpp:692-694). The function (src/Soil_Bgc.cpp:1065-1069), with $liq$ the liquid water of the layer (`ed->m_sois.liq`, "soil liquid water content kg/m2 (or 1 mm liq. H2O)", include/states.h:215):

$$x = \frac{avln \cdot k_{n,moist}}{liq}, \qquad nimmob = \frac{x}{kn2 + x}$$

It is computed only when the layer's total carbon, organic nitrogen, liquid water and available nitrogen are all positive; otherwise it is 0 (src/Soil_Bgc.cpp:1060, src/Soil_Bgc.cpp:1065).

Two things about this quantity:

- It is a saturating function with values between 0 and 1, the same form as a Michaelis-Menten term with half-saturation constant `kn2`. It is not multiplied by any pool or rate, so it is a dimensionless factor, not an amount of nitrogen. The local variable `tempnimmob` is assigned and never read (src/Soil_Bgc.cpp:1061, src/Soil_Bgc.cpp:1067).
- It is nevertheless stored in `del_soi2soi.nimmob[i]` (src/Soil_Bgc.cpp:696), passed to the integrator as a flux and accumulated over the month (src/Integrator.cpp:624, src/Integrator.cpp:500), summed over layers into `nimmobsum` (src/BgcData.cpp:302), and written as the output `NIMMOB` (src/Runner.cpp:3474, src/Runner.cpp:3486), whose listed units are g/m2/time (config/output_spec.csv:57). The source does not convert it to a mass flux anywhere along that path.

`nimmob` does not appear in the derivative of `orgn` or `avln` as a separate term (src/Soil_Bgc.cpp:963, src/Soil_Bgc.cpp:1020-1021). Its only effect on the pools is through net mineralization, below.

`kn2` is "used in N immmobilization" (include/parameters.h:199), read from `parameters/cmt_bgcsoil.txt` (parameters/cmt_bgcsoil.txt:15, src/CohortLookup.cpp:476, src/Soil_Bgc.cpp:400).

## Net mineralization and the role of `micbnup`

`deltan` then calls `getNetmin` for the layer (src/Soil_Bgc.cpp:697-699) with these arguments, in the order of the signature (src/Soil_Bgc.cpp:1074-1078):

| Argument | Bound to | Meaning |
|---|---|---|
| `nimmob` | the factor above | |
| `soilorgc` | `totc`, the sum of the four carbon pools of the layer (src/Soil_Bgc.cpp:682-685) | $C$ |
| `soilorgn` | `tmp_sois.orgn[i]` | $N$ |
| `rh` | `rhsum`, the sum of the four respiration fluxes of the layer (src/Soil_Bgc.cpp:687-690) | $RH_\Sigma$ |
| `tcnsoil` | `bgcpar.nmincnsoil` | the parameter C:N |
| `decay` | the member `decay` | see below |
| `nup` | `calpar.micbnup` | the calibrated parameter |
| `soilts` | `ed->m_sois.ts[i]` | layer temperature |

The function (src/Soil_Bgc.cpp:1079-1092): net mineralization is zero unless the layer temperature is above 0 and both $C$ and $N$ are positive. Otherwise

$$nmin_0 = \left(\frac{N}{C} - micbnup \cdot nimmob \cdot decay\right) RH_\Sigma \qquad \text{(src/Soil\_Bgc.cpp:1083)}$$

and then one of two scalings, chosen by the sign:

$$netnmin = \begin{cases} nmin_0 \cdot \dfrac{N}{C} \cdot nmincnsoil & nmin_0 \ge 0 \quad \text{(src/Soil\_Bgc.cpp:1085-1086)} \\[2ex] nmin_0 \cdot \dfrac{C}{N} \cdot \dfrac{1}{nmincnsoil} & nmin_0 < 0 \quad \text{(src/Soil\_Bgc.cpp:1087-1088)} \end{cases}$$

Reading the equation:

- The first term, $(N/C)\,RH_\Sigma$, is the nitrogen released if nitrogen leaves organic matter in proportion to the carbon respired. The second term, $micbnup \cdot nimmob \cdot decay \cdot RH_\Sigma$, is the nitrogen taken up by microbes per unit of respiration. `micbnup` is the coefficient of that second term; the file labels it "parameter for soil microbial immobialization of N" (parameters/cmt_calparbgc.txt:20) and it is read at src/CohortLookup.cpp:180 and copied at src/Soil_Bgc.cpp:385.
- A positive result is net mineralization (organic to available). A negative result is net immobilization (available to organic); the same variable carries both signs.
- With $RH_\Sigma$, $nimmob$ and $decay$ positive, a larger `micbnup` gives a smaller (or more negative) `netnmin` in the layer. Both scalings multiply by a positive number, so the direction holds in both branches.
- The scaling compares the layer's C:N with `nmincnsoil`: in the positive branch the factor is $nmincnsoil / (C/N)$, in the negative branch its inverse. A larger `nmincnsoil` gives a larger `netnmin` in both branches (more mineralization, or less immobilization). The header comment calls `nmincnsoil` the "soil C/N ratio at which net mineralization occurs" (include/CohortLookup.h:230); in the code it is a multiplier, not a threshold.
- Net mineralization is forced to zero in a layer at or below 0 degrees (src/Soil_Bgc.cpp:1080), although respiration continues there through `rhmoistfrozen`.

`decay` is computed once, in `initializeParameter`, from the parameter `propftos` (src/Soil_Bgc.cpp:416-418):

$$decay = 0.26299 + 1.14757\,propftos - 0.42956\,propftos^2$$

The three coefficients are literals. `propftos` is read from `parameters/cmt_bgcsoil.txt` (parameters/cmt_bgcsoil.txt:17, src/CohortLookup.cpp:478, src/Soil_Bgc.cpp:401). No comment in `Soil_Bgc.cpp`, `parameters.h` or `CohortLookup.h` says what `propftos` stands for (include/parameters.h:207, include/CohortLookup.h:229). This is its only use.

The per-layer values are stored in `del_soi2soi.netnmin[i]` and summed into the member `totnetnmin` (src/Soil_Bgc.cpp:697-701). After integration they become `bd->m_soi2soi.netnmin[]` (src/Integrator.cpp:501, src/Integrator.cpp:625), are summed into `netnminsum` (src/BgcData.cpp:301), and are written as the output `NETNMIN` (src/Runner.cpp:3413 per layer, src/Runner.cpp:3440 total).

## Nitrogen inputs

| Input | Variable | Where it is set | Where it enters a pool |
|---|---|---|---|
| Litter nitrogen | `ltrfln[il]` | From `ltrfalnall`, `ltrfaln[I_root]`, `mossdeathn` and `rtlfalfrac[]`, by the same placement rule as litter carbon (src/Soil_Bgc.cpp:122-123, src/Soil_Bgc.cpp:146, src/Soil_Bgc.cpp:153) | `orgn[il]` (src/Soil_Bgc.cpp:963) |
| Organic nitrogen deposition | `bd->m_a2soi.orgninput` | `fd->fire_a2soi.orgn/12.` when `nfeed` is on and `cd->yrsdist < cd->fri` (src/Soil_Bgc.cpp:202-204) | `orgn[0]` only (src/Soil_Bgc.cpp:965-967) |
| Available nitrogen input | `bd->m_a2soi.avlninput` | Not assigned anywhere in `src` or `include`; see below | `avln[0]` only (src/Soil_Bgc.cpp:995-997, src/Soil_Bgc.cpp:1020) |
| Wood debris nitrogen | `d2wdebrisn` | From `bd->m_v2soi.d2wdebrisn` (src/Soil_Bgc.cpp:210-212) | `wdebrisn` (src/Soil_Bgc.cpp:1031) |

**Fire redeposition.** After a fire, the nitrogen volatilized from soil and vegetation is returned at a constant rate: `fire_a2soi.orgn = (fire_soi2a.orgn + fire_v2a.orgn) / fri` (src/WildFire.cpp:466), described there as "depositing into soil evenly in one FRI" so that the system is nitrogen-balanced in the long term "if NO open-N cycle included" (src/WildFire.cpp:461-464). `prepareIntegration` divides that yearly rate by 12 for the month. The assignment has no `else` branch: when the condition `yrsdist < fri` is false the monthly value is left as it was. Whether it is reset elsewhere was looked for with `git grep orgninput`; the only other statements are the yearly accumulation (src/BgcData.cpp:330) and the constructor default.

**Available nitrogen input is always the default.** `git grep -n avlninput -- src include` returns the declaration and constructor (include/fluxes.h:276-277), the yearly reset and accumulation (src/BgcData.cpp:276, src/BgcData.cpp:332), the four reads in `Soil_Bgc.cpp`, the zeroing of the unused `del_a2soi.avlninput` (src/Soil_Bgc.cpp:264) and the output statements (src/Runner.cpp:497, src/Runner.cpp:741, src/Runner.cpp:3514, src/Runner.cpp:3518). None assigns `m_a2soi.avlninput`. Its constructor value is `UIN_D` (include/fluxes.h:277), which is `0.0` (include/errorcode.h:41). So at this commit there is no atmospheric deposition or fixation input to available nitrogen, and the output `NINPUT`, which is written from this variable alone (src/Runner.cpp:3514), is zero.

## Nitrogen losses

### Available nitrogen: `avlnlost`

Before the integration, `prepareIntegration` sums the liquid water and the available nitrogen of the layers above the drainage depth `ed->m_sois.draindepth`, taking the fraction of a layer that the depth cuts through (src/Soil_Bgc.cpp:183-200). The comment states the simplification: "N leaching loss is assumed to with drainage flow from all above-drainage profile as the drainage zone - needs improvement here!" (src/Soil_Bgc.cpp:179-182). The two totals, `totdzliq` and `totdzavln`, are fixed for the month; they are not recomputed from the integrator's trial state.

`deltan` also sums the root extraction over layers into `totnextract` (src/Soil_Bgc.cpp:706-710).

**With `avlnflg` on** (src/Soil_Bgc.cpp:712-739), the loss is leaching with drainage plus loss with surface runoff:

$$avlnlost = \frac{totdzavln}{totdzliq}\; fnloss\; q_{drain} \;+\; \frac{avln[0]}{liq[0]}\; fnloss\; q_{over}$$

The first term is computed when `totdzliq > 0` (src/Soil_Bgc.cpp:715-718) and the second when the top layer has liquid water (src/Soil_Bgc.cpp:720-723). $q_{drain}$ and $q_{over}$ are `ed->m_soi2l.qdrain` and `ed->m_soi2l.qover` (include/fluxes.h:203-204). `fnloss` is the "fraction of N leaching with drainage water" (include/parameters.h:210), read from `parameters/cmt_bgcsoil.txt` (parameters/cmt_bgcsoil.txt:18, src/CohortLookup.cpp:479, src/Soil_Bgc.cpp:402). `fnloss` multiplies both terms, so with the other quantities fixed a larger `fnloss` gives a larger loss before the limits below, and `fnloss = 0` (the value in the CMT00 and CMT01 blocks, parameters/cmt_bgcsoil.txt:18) gives none.

The loss is then limited from above to what the budget can supply (src/Soil_Bgc.cpp:725-729):

$$avlnlost \le totdzavln - totnextract + totnetnmin + avlninput$$

If after that it is negative, it is set to zero and every layer's net mineralization is rescaled (src/Soil_Bgc.cpp:731-739):

$$netnmin[i] \leftarrow netnmin[i]\;\frac{totnextract - avlninput - totdzavln}{totnetnmin}$$

The division by `totnetnmin` has no guard against zero.

**With `avlnflg` off** (src/Soil_Bgc.cpp:740-744), the loss is not a process but the closure of the budget, "N budget estimation of inorganic N loss":

$$avlnlost = avlninput - totnextract + totnetnmin$$

This is whatever mineralization and input exceed plant extraction by, and it is negative when plants extract more than is mineralized.

In both cases `avlnlost` is integrated as a flux (src/Integrator.cpp:630, src/Integrator.cpp:505).

### Organic nitrogen: `orgnlost` and the `baseline` branch

**With `baseline` off**, `orgnlost` is set to 0. The comment: "Dynamic Organic N lost - not yet done. this is the portal for future development." (src/Soil_Bgc.cpp:746-748).

**With `baseline` on** (src/Soil_Bgc.cpp:749-764), the code computes the organic nitrogen the profile would hold at the parameter C:N:

$$orgn_{even} = \frac{rawcsum + somasum + somprsum + somcrsum}{nmincnsoil}$$

from the profile sums of the previous month end (src/Soil_Bgc.cpp:753-755). If that is at least the current `orgnsum`, the difference is added to `del_a2soi.orgninput`; otherwise the difference is added to `del_soi2l.orgnlost` (src/Soil_Bgc.cpp:757-763). The comment says "This forces the C:N ratio in all the soil layers to be equal to the C:N ratio in the parameter file" (src/Soil_Bgc.cpp:758-759).

What the code does with the two results does not match that comment:

- `del_a2soi.orgninput` is not read anywhere. `git grep del_a2soi` finds only its declaration (include/Soil_Bgc.h:35), its zeroing (src/Soil_Bgc.cpp:262-264) and these two assignments (src/Soil_Bgc.cpp:751, src/Soil_Bgc.cpp:760). The organic nitrogen derivative uses `bd->m_a2soi.orgninput`, a different variable (src/Soil_Bgc.cpp:967). The integrator copies no `del_a2soi` member (src/Integrator.cpp:619-630).
- `del_soi2l.orgnlost` is integrated and stored as `bd->m_soi2l.orgnlost` (src/Integrator.cpp:629, src/Integrator.cpp:506), so it reaches the `NLOST` output. But it is not subtracted from any pool: the block that would distribute it over layers and subtract it from `del_sois.orgn` is commented out (src/Soil_Bgc.cpp:970-990), with the note that "When orgn ends up negative, the Integrator has a hard time converging!" (src/Soil_Bgc.cpp:984-985).

So within `Soil_Bgc` at this commit, turning `baseline` on changes the reported organic nitrogen loss and nothing in the organic nitrogen pool. Whether `baseline` has effects in other classes is outside this topic's files.

The two losses together are the output `NLOST = avlnlost + orgnlost` (src/Runner.cpp:3537-3538). The output `NDRAIN` is marked "[UNIMPLEMENTED]" (config/output_spec.csv:55) and its writing code is commented out (src/Runner.cpp:3372, src/Runner.cpp:3385).

## The derivatives of the nitrogen pools

Both are set in the nitrogen block of `deltastate`, in one loop over layers (src/Soil_Bgc.cpp:959-1026).

### Organic nitrogen

$$\frac{d\,orgn[il]}{dt} = L_N[il] - netnmin[il] + \Delta N_{move}[il] \; (+\; orgninput \text{ if } il = 0) \qquad \text{(src/Soil\_Bgc.cpp:963-968)}$$

$L_N$ is the litter nitrogen `ltrfln[il]`. $\Delta N_{move}$ is `del_orgn[il]`, the organic nitrogen that accompanies carbon moved between horizons, described in [layers_and_vertical_distribution.md](layers_and_vertical_distribution.md). The deposition goes to layer index 0, "the first soil layer" (src/Soil_Bgc.cpp:965-966), whatever its type.

### Available nitrogen

For a layer that receives root litter (`bd->m_v2soi.rtlfalfrac[il] > 0`) (src/Soil_Bgc.cpp:1019-1021):

$$\frac{d\,avln[il]}{dt} = N_{in}[il] + netnmin[il] - ndrain[il] - rtnextract[il]$$

with $N_{in}$ equal to `avlninput` for layer 0 and zero otherwise (src/Soil_Bgc.cpp:993-997), and `rtnextract[il]` the plant extraction from the layer.

For a layer that receives no root litter, the derivative of `avln` is set to 0 and the layer's `netnmin` is set to 0 (src/Soil_Bgc.cpp:1022-1025). The order of the statements matters here: the organic nitrogen derivative of the same layer was already computed with the original `netnmin` at src/Soil_Bgc.cpp:963, before the reset at src/Soil_Bgc.cpp:1024. So in a rootless layer the mineralized nitrogen leaves `orgn`, does not arrive in `avln`, and is not counted in the `NETNMIN` output.

The plant extraction of such a layer, `rtnextract[il]`, is not subtracted either, since it appears only in the branch that is skipped (src/Soil_Bgc.cpp:1019-1021). Nitrogen the vegetation step assigns to that layer therefore reaches the plant without leaving the soil. Which layers count as receiving root litter is decided by the community's root-litter fraction, each plant type's root profile weighted by its root carbon litterfall and normalized over layers (src/Cohort.cpp:1318-1342). A vascular type extracts only where its own root fraction is positive (src/Vegetation_Bgc.cpp:1067-1079), so its extraction is skipped in a layer only when no plant type rooted there has positive root litterfall, for example when the root carbon of every type rooted in it is zero. A non-vascular type's split over layers is never assigned by the source (`03_vegetation_bgc/nitrogen_uptake_and_limitation.md`, section 9, note 6).

The drainage term distributes the loss over the layers above the drainage depth in proportion to their liquid water (src/Soil_Bgc.cpp:1004-1018):

$$ndrain[il] = avlnlost \cdot \frac{liq[il]}{totdzliq}\cdot q_{drain} \cdot f_{dz}[il]$$

where $f_{dz}$ is 1 for a layer wholly above the drainage depth and the fraction above it for the layer the depth cuts through, and the term is computed only when `totdzliq > 0.01`. As coded, the share is multiplied by `ed->m_soi2l.qdrain` (src/Soil_Bgc.cpp:1009, src/Soil_Bgc.cpp:1015) although `avlnlost` already contains `qdrain` in its leaching term (src/Soil_Bgc.cpp:716-717). The comment acknowledges the approximation: "the internal N transport not estimated ... This is not good for daily N process, but shall be reasonble for longer intervals, e.g. monthly" (src/Soil_Bgc.cpp:999-1003). The same `ndrain` formula is used whichever way `avlnlost` was computed, including the budget closure of `avlnflg` off.

### Wood debris nitrogen

Only when the debris carbon pool is positive (src/Soil_Bgc.cpp:1030-1033):

$$\frac{d\,wdebrisn}{dt} = d2wdebrisn - RH_{wdeb}\,\frac{wdebrisn}{wdebrisc}$$

The nitrogen leaving with debris respiration is not added to any soil pool.

### The integrator's correction of negative available nitrogen

When the integrated `avln` of a layer is negative, the integrator sets it to 0.001 and takes the difference from the organic pool of the same layer: `y[I_L_ORGN+il] += y[I_L_AVLN+il] - 0.001; y[I_L_AVLN+il] = 0.001;` (src/Integrator.cpp:461-464). This happens outside `Soil_Bgc` but it is part of what determines the two pools.

## How available nitrogen is supplied to plant uptake

`Soil_Bgc` does not compute plant uptake. The coupling to the vegetation routine has four points of contact, all through shared data:

1. **The pool the plants see.** `Vegetation_Bgc::getNuptake` sums `bd->m_sois.avln[il]`, the liquid water and `knmoist` over the layers in which the plant functional type has fine roots, and forms the uptake rate from the root-zone concentration: `nuptake = meanrzksoil*(totrzavln/totrzliq); nuptake /= (kn1 + nuptake);` (src/Vegetation_Bgc.cpp:1033-1051). So the amount of `avln` in rooted layers, and the `knmoist` that this class computes, are the soil's control on uptake.
2. **A cap.** For a vascular type, the uptake is limited to 95 percent of the available nitrogen in its rooted layers (src/Vegetation_Bgc.cpp:519-531).
3. **The split over layers.** The same routine sets `fracnuptake[il]` proportional to root fraction times `avln[il]` times liquid water, normalized over layers (src/Vegetation_Bgc.cpp:1065-1085), and after integration sets the extraction per layer `bd->m_soi2v.nextract[il] = (snuptakeall + lnuptake) * fracnuptake[il]` (src/Vegetation_Bgc.cpp:825-833). The cohort sums it over plant functional types (src/Cohort.cpp:1308-1310).
4. **The subtraction.** `prepareIntegration` copies `bd->m_soi2v.nextract[i]` into `rtnextract[i]` (src/Soil_Bgc.cpp:169-171), and `deltastate` subtracts it from the layer's available nitrogen (src/Soil_Bgc.cpp:1020-1021).

The extraction is therefore a fixed monthly amount per layer decided by the vegetation step; it does not respond to the soil integrator's trial state within the month. The uptake equations themselves are documented in the vegetation topic of this wiki (`03_vegetation_bgc/nitrogen_uptake_and_limitation.md`).

## Initial nitrogen

`initializeState` distributes the two profile totals `initsoln` ("total soil organic N", include/CohortLookup.h:246) and `initavln` ("total soil available N", include/CohortLookup.h:247) over layers in proportion to each layer's share of the total initial carbon (src/Soil_Bgc.cpp:296-329):

$$orgn[il] = initsoln \cdot \frac{C[il]}{initshlwc + initdeepc + initminec} \qquad \text{(src/Soil\_Bgc.cpp:324)}$$

$$avln[il] = initavln \cdot \frac{C[il]}{initshlwc + initdeepc + initminec} \quad \text{if any plant type has roots in the layer, else } 0 \qquad \text{(src/Soil\_Bgc.cpp:318-322)}$$

Root presence is the sum over plant functional types of `cd->m_soil.frootfrac[il][ipft]` being positive (src/Soil_Bgc.cpp:307-314); the comment explains that "Available N should only be calculated where roots are actively turning over (ie, root zone)" (src/Soil_Bgc.cpp:305-306). Because rootless layers that hold carbon receive no available nitrogen and the shares are not renormalized, the initial profile total of `avln` is smaller than `initavln` whenever such layers exist. Both are read from `parameters/cmt_bgcsoil.txt` (parameters/cmt_bgcsoil.txt:22-23, src/CohortLookup.cpp:483-484).
