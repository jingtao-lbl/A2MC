**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** A trace from each soil parameter of `parameters/cmt_calparbgc.txt` and `parameters/cmt_bgcsoil.txt` to the flux or pool it most directly controls and to the output variables that carry it, with the direction of the effect stated only where the equation fixes it.
**Last verified:** 2026-11-19

# Soil parameters to outputs

## How to read this page

Each parameter is traced through three steps, each with a file and line:

1. **File and reader.** The label in the parameter file, the line of the CMT00 block where it sits (the file is read by position, so the line within a block is what matters), and the `CohortLookup` member it is read into.
2. **Equation.** The member of `Soil_Bgc` it is copied to and the line where that member is used.
3. **Output.** The model variable the flux or pool is stored in and the output name written from it in `src/Runner.cpp`.

"Direction" means the sign of the immediate effect on the named flux with every other quantity in the equation held fixed. It is stated only when the equation makes it unambiguous. It is a statement about one evaluation of one equation, not about the equilibrium the model reaches: a larger decomposition coefficient raises the respiration flux at a given pool size and, over a long run, lowers the pool, so the long-run effect on a flux such as `RHSOM` is not fixed by the equation and is not claimed here.

The explanations of the equations are on the other pages of this topic; this page is the index from parameter to output.

## Where the outputs come from

The soil outputs relevant to these parameters, each with the model variable it is written from. Monthly output uses the `m_` variable and yearly output the `y_` variable of the same name. A yearly pool is the December value and a yearly flux is the sum of twelve months (src/BgcData.cpp:403-433, src/BgcData.cpp:310-333).

| Output | Model variable | Line in `src/Runner.cpp` | Description in `config/output_spec.csv` |
|---|---|---|---|
| `RHSOM` | `bdall->m_soi2a.rhsom`; per layer the sum of `rhrawc[il]`, `rhsoma[il]`, `rhsompr[il]`, `rhsomcr[il]` | src/Runner.cpp:4605, src/Runner.cpp:4573-4576 | "Heterotrophic respiration" (config/output_spec.csv:76) |
| `RHDWD` | `bdall->m_soi2a.rhwdeb` | src/Runner.cpp:4537 | "Dead woody debris heterotrophic respiration" (config/output_spec.csv:75) |
| `RECO` | `rhsom + rhwdeb + rmall + rgall` | src/Runner.cpp:4371-4374 | not looked up |
| `SOMRAWC` | `bdall->m_soid.rawcsum`; per layer `m_sois.rawc[i]` | src/Runner.cpp:5590, src/Runner.cpp:5563 | "Raw soil organic carbon" (config/output_spec.csv:98) |
| `SOMA` | `bdall->m_soid.somasum`; per layer `m_sois.soma[i]` | src/Runner.cpp:5399, src/Runner.cpp:5373 | "Active soil organic carbon" (config/output_spec.csv:95) |
| `SOMPR` | `bdall->m_soid.somprsum`; per layer `m_sois.sompr[i]` | src/Runner.cpp:5527, src/Runner.cpp:5500 | "Physically resistant soil organic carbon" (config/output_spec.csv:97) |
| `SOMCR` | `bdall->m_soid.somcrsum`; per layer `m_sois.somcr[i]` | src/Runner.cpp:5464, src/Runner.cpp:5436 | "Chemically resistant soil organic carbon" (config/output_spec.csv:96) |
| `SHLWC` | `bdall->m_soid.shlwc` | src/Runner.cpp:4805 | "Fibric horizon carbon" (config/output_spec.csv:80) |
| `DEEPC` | `bdall->m_soid.deepc` | src/Runner.cpp:1666 | "Amorphous (humic) horizon carbon" (config/output_spec.csv:19) |
| `MINEC` | `bdall->m_soid.mineac + minebc + minecc` | src/Runner.cpp:3302-3304 | "Mineral horizon carbon" (config/output_spec.csv:53) |
| `SOC` | the four pools summed over layers at output time | src/Runner.cpp:5088-5091 | "Total soil organic carbon" (config/output_spec.csv:88) |
| `DWDC` | `bdall->m_sois.wdebrisc` | src/Runner.cpp:1880 | "Dead woody debris carbon" (config/output_spec.csv:26) |
| `DWDN` | `bdall->m_sois.wdebrisn` | src/Runner.cpp:1911 | "Dead woody debris nitrogen" (config/output_spec.csv:27) |
| `AVLN` | `bdall->m_soid.avlnsum`; per layer `m_sois.avln[il]` | src/Runner.cpp:1218, src/Runner.cpp:1192 | "Soil available nitrogen" (config/output_spec.csv:3) |
| `ORGN` | `bdall->m_soid.orgnsum`; per layer `m_sois.orgn[il]` | src/Runner.cpp:4034, src/Runner.cpp:4008 | "Soil organic nitrogen" (config/output_spec.csv:64) |
| `NETNMIN` | `bdall->m_soi2soi.netnminsum`; per layer `m_soi2soi.netnmin[il]` | src/Runner.cpp:3440, src/Runner.cpp:3413 | "Net soil nitrogen mineralization" (config/output_spec.csv:56) |
| `NIMMOB` | `bdall->m_soi2soi.nimmobsum`; per layer `m_soi2soi.nimmob[0]` onward | src/Runner.cpp:3486, src/Runner.cpp:3474 | "Soil nitrogen immobilization" (config/output_spec.csv:57) |
| `NLOST` | `bdall->m_soi2l.avlnlost + m_soi2l.orgnlost` | src/Runner.cpp:3537-3538 | "Soil nitrogen losses" (config/output_spec.csv:59) |
| `NINPUT` | `bdall->m_a2soi.avlninput` | src/Runner.cpp:3514 | "Soil nitrogen inputs" (config/output_spec.csv:58) |
| `NDRAIN` | none; the writing statement is commented out | src/Runner.cpp:3372 | "[UNIMPLEMENTED]Available nitrogen loss from drainage" (config/output_spec.csv:55) |

There is no NetCDF output named `RH`. The name `RH` exists only as a key of the calibration JSON, written from the same `rhsom` (src/Runner.cpp:504 monthly, src/Runner.cpp:747 yearly). The horizon and profile sums are formed in `BgcData::soil_updatePools` (src/BgcData.cpp:336-390) and the flux sums in `BgcData::soil_endOfMonth` (src/BgcData.cpp:296-308); see [layers_and_vertical_distribution.md](layers_and_vertical_distribution.md).

## Calibrated parameters: `parameters/cmt_calparbgc.txt`

These five are the last five of the 18 lines of a block. In the CMT00 block they are at parameters/cmt_calparbgc.txt:20-24. They are copied into `calpar` (type `soipar_cal`, include/parameters.h:141-149) by `initializeParameter` (src/Soil_Bgc.cpp:385-389).

| Label in file | `CohortLookup` member (read at) | Used in equation | Most direct flux or pool | Output variables | Direction fixed by the equation |
|---|---|---|---|---|---|
| `micbnup` | `micbnup` (src/CohortLookup.cpp:180) | `calpar.micbnup` is the `nup` argument of `getNetmin` (src/Soil_Bgc.cpp:699); `nmin = ((soilorgn/soilorgc) - (nup*nimmob*decay))*rh` (src/Soil_Bgc.cpp:1083) | Net nitrogen mineralization of each layer, `del_soi2soi.netnmin[i]` (src/Soil_Bgc.cpp:697) | `NETNMIN`; through it the pools `AVLN` and `ORGN` (src/Soil_Bgc.cpp:963, src/Soil_Bgc.cpp:1020) | Larger `micbnup` gives smaller (or more negative) `netnmin` in a layer when `rh`, `nimmob` and `decay` are positive; both sign branches scale by a positive factor (src/Soil_Bgc.cpp:1085-1089). No effect when `nfeed` is off (src/Soil_Bgc.cpp:677) or in a layer at or below 0 degrees (src/Soil_Bgc.cpp:1080). |
| `kdcrawc` | `kdcrawc` (src/CohortLookup.cpp:181) | `calpar.kdcrawc` gives `bgcpar.kdrawc[il]` (src/Soil_Bgc.cpp:1096, src/Soil_Bgc.cpp:1114, src/Soil_Bgc.cpp:1126); `rhrawc = krawc*rawc*rhmoist*rhq10` (src/Soil_Bgc.cpp:626-627); also the coefficient of wood debris respiration (src/Soil_Bgc.cpp:666, src/Soil_Bgc.cpp:671) | Respiration of the raw pool, `del_soi2a.rhrawc[il]`; loss of the raw pool at $(1+som2co2)$ times that (src/Soil_Bgc.cpp:800); respiration of wood debris `rhwdeb` | `RHSOM`, `RHDWD`, `RECO`; pools `SOMRAWC`, `DWDC`; through $RH_\Sigma$ the formation of `SOMA`, `SOMPR`, `SOMCR` (src/Soil_Bgc.cpp:802-809) | Larger `kdcrawc` gives larger `rhrawc` and `rhwdeb` at a given pool size and given modifiers, and a more negative raw-pool derivative. |
| `kdcsoma` | `kdcsoma` (src/CohortLookup.cpp:182) | `calpar.kdcsoma` gives `bgcpar.kdsoma[il]` (src/Soil_Bgc.cpp:1097, src/Soil_Bgc.cpp:1115, src/Soil_Bgc.cpp:1127); `rhsoma = ksoma*soma*rhmoist*rhq10` (src/Soil_Bgc.cpp:633-634) | Respiration of the active pool, `del_soi2a.rhsoma[il]`; loss of the active pool (src/Soil_Bgc.cpp:803) | `RHSOM`, `RECO`; pool `SOMA` | Larger `kdcsoma` gives larger `rhsoma` at a given pool size and modifiers. |
| `kdcsompr` | `kdcsompr` (src/CohortLookup.cpp:183) | `calpar.kdcsompr` gives `bgcpar.kdsompr[il]` (src/Soil_Bgc.cpp:1098, src/Soil_Bgc.cpp:1116, src/Soil_Bgc.cpp:1128); `rhsompr = ksompr*sompr*rhmoist*rhq10` (src/Soil_Bgc.cpp:640-641) | Respiration of the physically resistant pool, `del_soi2a.rhsompr[il]`; loss of that pool (src/Soil_Bgc.cpp:806) | `RHSOM`, `RECO`; pool `SOMPR` | Larger `kdcsompr` gives larger `rhsompr` at a given pool size and modifiers. |
| `kdcsomcr` | `kdcsomcr` (src/CohortLookup.cpp:184) | `calpar.kdcsomcr` gives `bgcpar.kdsomcr[il]` (src/Soil_Bgc.cpp:1099, src/Soil_Bgc.cpp:1117, src/Soil_Bgc.cpp:1129); `rhsomcr = ksomcr*somcr*rhmoist*rhq10` (src/Soil_Bgc.cpp:647-648) | Respiration of the chemically resistant pool, `del_soi2a.rhsomcr[il]`; loss of that pool (src/Soil_Bgc.cpp:809) | `RHSOM`, `RECO`; pool `SOMCR` | Larger `kdcsomcr` gives larger `rhsomcr` at a given pool size and modifiers. |

Notes on the four `kdc*` parameters:

- None of them maps to one horizon. `SHLWC`, `DEEPC` and `MINEC` are sums of all four pools over the layers of one type (src/BgcData.cpp:352-370), and all four pools exist in every non-moss layer. The developers' calibration compares these three horizon totals with targets (pyddt/src/pyddt/calibration/calibration_targets.py:26-28); the code offers no one-to-one link from a `kdc*` parameter to one of them.
- Because every pool's respiration enters $RH_\Sigma$, and $RH_\Sigma$ drives both the formation of the three humified pools (src/Soil_Bgc.cpp:802-809) and net mineralization (src/Soil_Bgc.cpp:687-699), each `kdc*` parameter also reaches `NETNMIN`, `AVLN` and `ORGN`. The sign of that indirect effect depends on the sign of the bracket in the mineralization equation and is not fixed.
- When `nfeed` is on the value used is the calibrated value times $(lcclnc/\overline{CN}_{ltr})^{0.784}$ (src/Soil_Bgc.cpp:1137); see `lcclnc` below.
- The calibration controller can reload these from the file during a run and calls `soilbgc.initializeParameter()` to propagate them (src/CalController.cpp:616-624). The per-layer arrays are refreshed at the next `prepareIntegration` (src/Soil_Bgc.cpp:165).

## Soil parameters: `parameters/cmt_bgcsoil.txt`

A block is 19 lines (src/CohortLookup.cpp:460-461), read in file order at src/CohortLookup.cpp:466-484. In the CMT00 block they are at parameters/cmt_bgcsoil.txt:5-23. The first fourteen are copied into `bgcpar` (type `soipar_bgc`, include/parameters.h:197-227) at src/Soil_Bgc.cpp:390-403; the last five are initial conditions used directly from `chtlu` in `initializeState`.

### Decomposition modifiers

| Label in file (line) | `CohortLookup` member (read at) | Used in equation | Most direct flux or pool | Output variables | Direction fixed by the equation |
|---|---|---|---|---|---|
| `rhq10` (parameters/cmt_bgcsoil.txt:5) | `rhq10` (src/CohortLookup.cpp:466) | `rhq10 = pow(bgcpar.rhq10, tsoil/10.0)` (src/Soil_Bgc.cpp:1053), multiplying all four respiration fluxes (src/Soil_Bgc.cpp:627, 634, 641, 648) and wood debris respiration (src/Soil_Bgc.cpp:665, src/Soil_Bgc.cpp:671) | The temperature modifier `bd->m_soid.rhq10[il]` (src/Soil_Bgc.cpp:619) | `RHSOM`, `RHDWD`, `RECO`; all four pool outputs | For a layer above 0 degrees, larger `rhq10` gives a larger modifier and larger fluxes at given pools; for a layer below 0 degrees, a smaller modifier; at exactly 0 the modifier is 1 whatever the value. |
| `rhmoistfrozen` (parameters/cmt_bgcsoil.txt:6) | `rhmoistfrozen` (src/CohortLookup.cpp:467) | `bd->m_soid.rhmoist[il] = bgcpar.rhmoistfrozen` when `ed->m_sois.ts[il] < 0.0` (src/Soil_Bgc.cpp:609-610) | The moisture modifier of layers below 0 degrees | `RHSOM`, `RHDWD`, `RECO`; all four pool outputs | Larger value gives proportionally larger respiration of every pool in every layer below 0 degrees; no effect on layers at or above 0. |
| `moistmin` (parameters/cmt_bgcsoil.txt:7) | `moistmin` (src/CohortLookup.cpp:468) | `rhmoist = (vsm - moistmin)*(vsm - moistmax); rhmoist /= rhmoist - (vsm-moistopt)*(vsm-moistopt);` (src/Soil_Bgc.cpp:1041-1042), called for layers at or above 0 degrees (src/Soil_Bgc.cpp:614-617) | The moisture modifier `bd->m_soid.rhmoist[il]` | `RHSOM`, `RHDWD`, `RECO`; all four pool outputs | Not monotone; the modifier is 0 at a saturation equal to `moistmin`. |
| `moistopt` (parameters/cmt_bgcsoil.txt:8) | `moistopt` (src/CohortLookup.cpp:469) | same lines | same | same | Not monotone; the modifier is 1 at a saturation equal to `moistopt`. |
| `moistmax` (parameters/cmt_bgcsoil.txt:9) | `moistmax` (src/CohortLookup.cpp:470) | same lines | same | same | Not monotone; the modifier is 0 at a saturation equal to `moistmax`. |
| `lcclnc` (parameters/cmt_bgcsoil.txt:10) | `lcclnc` (src/CohortLookup.cpp:471) | `kd = kdc * pow((yrltrcn),-0.784) / pow(lcclnc,-0.784)` (src/Soil_Bgc.cpp:1137), applied to all four rate constants (src/Soil_Bgc.cpp:1114-1117) | The per-layer rate constants `bgcpar.kdrawc[il]` and the other three | `RHSOM`, `RECO`; all four pool outputs | With `nfeed` on and a positive mean litter C:N in the layer, larger `lcclnc` gives larger rate constants in that layer. No effect with `nfeed` off (src/Soil_Bgc.cpp:1104) or where the mean litter C:N is zero (src/Soil_Bgc.cpp:1118-1123). |

The file lists the three moisture parameters in the order minimum, optimum, maximum. Note that the saturation passed in is liquid water over total porosity (include/diagnostics.h:133-134), a number between 0 and 1.

### Transfer fractions

| Label in file (line) | `CohortLookup` member (read at) | Used in equation | Most direct flux or pool | Output variables | Direction fixed by the equation |
|---|---|---|---|---|---|
| `fsoma` (parameters/cmt_bgcsoil.txt:11) | `fsoma` (src/CohortLookup.cpp:472) | `del_sois.soma[il] = (rhsum*somtoco2*fsoma) - del_soi2a.rhsoma[il]*(1.0+somtoco2)` (src/Soil_Bgc.cpp:802-803); `mobiletoco2 = fsoma*som2co2` (src/Soil_Bgc.cpp:818); fallback split in mineral layers (src/Soil_Bgc.cpp:943) | Formation of the active pool; the mobile carbon leaving the top of the humic horizon for the mineral soil (src/Soil_Bgc.cpp:909-914) | `SOMA`; `DEEPC` and `MINEC` through the mobile transfer | Larger `fsoma` gives a larger active-pool derivative at given fluxes, and a larger transfer `d2mcarbon` out of the humic horizon at given fluxes. |
| `fsompr` (parameters/cmt_bgcsoil.txt:12) | `fsompr` (src/CohortLookup.cpp:473) | `del_sois.sompr[il] = (rhsum*somtoco2*fsompr) - del_soi2a.rhsompr[il]*(1.0+somtoco2)` (src/Soil_Bgc.cpp:805-806); fallback split (src/Soil_Bgc.cpp:944) | Formation of the physically resistant pool; in moss and fibric layers a positive result is moved to the humic horizon (src/Soil_Bgc.cpp:837-840) | `SOMPR`; `SHLWC` and `DEEPC` through that transfer | Larger `fsompr` gives a larger physically-resistant derivative at given fluxes. |
| `fsomcr` (parameters/cmt_bgcsoil.txt:13) | `fsomcr` (src/CohortLookup.cpp:474) | `del_sois.somcr[il] = rhsum*somtoco2*fsomcr - del_soi2a.rhsomcr[il]*(1.0+somtoco2)` (src/Soil_Bgc.cpp:808-809); fallback split (src/Soil_Bgc.cpp:945) | Formation of the chemically resistant pool; moved down from moss and fibric layers when positive (src/Soil_Bgc.cpp:842-845) | `SOMCR`; `SHLWC` and `DEEPC` through that transfer | Larger `fsomcr` gives a larger chemically-resistant derivative at given fluxes. |
| `som2co2` (parameters/cmt_bgcsoil.txt:14) | `som2co2` (src/CohortLookup.cpp:475) | The factor `(1.0+somtoco2)` on every pool's loss and the factor `somtoco2` on every humified pool's gain (src/Soil_Bgc.cpp:800-809); `mobiletoco2` (src/Soil_Bgc.cpp:818) | The total decomposition loss of each pool per unit of respiration, and the amount of new organic matter formed | All four pool outputs; `SHLWC`, `DEEPC`, `MINEC` | Larger `som2co2` gives a more negative raw-pool derivative at given fluxes (src/Soil_Bgc.cpp:800). For the three humified pools the gain and loss terms both grow, so the sign is not fixed. It does not appear in any respiration equation (src/Soil_Bgc.cpp:625-651), so it does not change `RHSOM` at given pool sizes. |

The three fractions are not normalized by the code. Carbon is conserved in the decomposition step only if they sum to 1; see [soil_carbon_pools_and_decomposition.md](soil_carbon_pools_and_decomposition.md). The header comments describe them as the "fraction of SOMA production during respiration" and so on, and `som2co2` as the "ratio of total SOM production and CO2 release during respiration" (include/CohortLookup.h:220-223).

### Nitrogen

| Label in file (line) | `CohortLookup` member (read at) | Used in equation | Most direct flux or pool | Output variables | Direction fixed by the equation |
|---|---|---|---|---|---|
| `kn2` (parameters/cmt_bgcsoil.txt:15) | `kn2` (src/CohortLookup.cpp:476) | `nimmob = (availn*ksoil)/soilh2o; nimmob /= (tempkn2 + nimmob);` (src/Soil_Bgc.cpp:1066-1068), called at src/Soil_Bgc.cpp:692-694 | The immobilization factor `del_soi2soi.nimmob[i]` (src/Soil_Bgc.cpp:696) | `NIMMOB`; `NETNMIN` through the bracket at src/Soil_Bgc.cpp:1083 | Larger `kn2` gives a smaller `nimmob` at a given available nitrogen concentration, and so a larger (or less negative) `netnmin` when `rh`, `micbnup` and `decay` are positive. |
| `nmincnsoil` (parameters/cmt_bgcsoil.txt:16) | `nmincnsoil` (src/CohortLookup.cpp:477) | The `tcnsoil` argument of `getNetmin` (src/Soil_Bgc.cpp:698): `nmin *= (soilorgn/soilorgc)*tcnsoil` when positive, `nmin *= (soilorgc/soilorgn)/tcnsoil` when negative (src/Soil_Bgc.cpp:1085-1089). Also `orgneven = tsomcsum/bgcpar.nmincnsoil` in the `baseline` branch (src/Soil_Bgc.cpp:755) | Net mineralization per layer; the reported organic nitrogen loss when `baseline` is on (src/Soil_Bgc.cpp:757-763) | `NETNMIN`, `AVLN`, `ORGN`; `NLOST` through `orgnlost` | Larger `nmincnsoil` gives a larger `netnmin` in both branches: more mineralization where it is positive, less immobilization where it is negative. In the `baseline` branch, larger `nmincnsoil` gives a smaller `orgneven`, hence a larger `orgnlost` whenever the loss branch is taken. |
| `propftos` (parameters/cmt_bgcsoil.txt:17) | `propftos` (src/CohortLookup.cpp:478) | `decay = 0.26299 + (1.14757*bgcpar.propftos) - (0.42956*pow(bgcpar.propftos, 2.0))` (src/Soil_Bgc.cpp:416-418); `decay` multiplies `nup*nimmob` (src/Soil_Bgc.cpp:1083) | The member `decay`, a coefficient of the microbial uptake term of net mineralization | `NETNMIN`, `AVLN`, `ORGN` | `decay` increases with `propftos` while `propftos` is below about 1.336 (where the derivative $1.14757 - 0.85912\,propftos$ is zero); in that range a larger `propftos` gives a smaller `netnmin` when `rh`, `micbnup` and `nimmob` are positive. The meaning of the name is not stated in the source (include/CohortLookup.h:229, include/parameters.h:207). |
| `fnloss` (parameters/cmt_bgcsoil.txt:18) | `fnloss` (src/CohortLookup.cpp:479) | `del_soi2l.avlnlost = totdzavln/totdzliq*bgcpar.fnloss*ed->m_soi2l.qdrain` and `+= tmp_sois.avln[0]/ed->m_sois.liq[0]*bgcpar.fnloss*ed->m_soi2l.qover` (src/Soil_Bgc.cpp:716-722) | The available nitrogen loss `del_soi2l.avlnlost`, and through `ndrain` the available nitrogen of the layers above the drainage depth (src/Soil_Bgc.cpp:1006-1021) | `NLOST`, `AVLN` | With `nfeed` and `avlnflg` both on, larger `fnloss` gives a larger loss before the two limits of src/Soil_Bgc.cpp:725-739 are applied. Not used when `avlnflg` is off, where the loss is the budget closure (src/Soil_Bgc.cpp:742-743). The file's label reads "fractionNleaching(0-1)whendrainageoccurs" (parameters/cmt_bgcsoil.txt:18). |

### Initial conditions

These five are not rate parameters. They set the state at the start of a run that is not started from restart data (src/Cohort.cpp:300 against src/Cohort.cpp:1358), and their influence on later outputs is through the initial pools only.

| Label in file (line) | `CohortLookup` member (read at) | Used in equation | Pool set | Output variables | Direction |
|---|---|---|---|---|---|
| `initshlwc` (parameters/cmt_bgcsoil.txt:19) | `initshlwc` (src/CohortLookup.cpp:480) | `adjfactor = shlwc/cumcarbonshlw` applied to the four pools of every fibric layer (src/Soil_Bgc.cpp:522-531); also in the denominator of the nitrogen shares (src/Soil_Bgc.cpp:297) | Initial carbon of the shallow organic horizon | `SHLWC`, and the four pool outputs, at the first time step | The initial fibric-horizon total equals `initshlwc` by construction. |
| `initdeepc` (parameters/cmt_bgcsoil.txt:20) | `initdeepc` (src/CohortLookup.cpp:481) | `adjfactor = deepc/cumcarbondeep` for humic layers (src/Soil_Bgc.cpp:524-531) | Initial carbon of the deep organic horizon | `DEEPC` | The initial humic-horizon total equals `initdeepc` by construction. |
| `initminec` (parameters/cmt_bgcsoil.txt:21) | `initminec` (src/CohortLookup.cpp:482) | Raised to 0.10 if smaller (src/Soil_Bgc.cpp:432-434); `adjfactor = minec/totsomc` for mineral layers (src/Soil_Bgc.cpp:581-592) | Initial carbon of the mineral soil, within the top 2 m (src/Soil_Bgc.cpp:555) | `MINEC` | The initial mineral total equals `initminec` (or 0.10) when the unscaled profile is positive. |
| `initsoln` (parameters/cmt_bgcsoil.txt:22) | `initsoln` (src/CohortLookup.cpp:483) | `bd->m_sois.orgn[il] = chtlu->initsoln * total_monthly_C/sum_total_C` (src/Soil_Bgc.cpp:324) | Initial organic nitrogen of each layer | `ORGN` | Proportional. |
| `initavln` (parameters/cmt_bgcsoil.txt:23) | `initavln` (src/CohortLookup.cpp:484) | `bd->m_sois.avln[il] = chtlu->initavln * total_monthly_C/sum_total_C` in layers with roots (src/Soil_Bgc.cpp:318-322) | Initial available nitrogen of each rooted layer | `AVLN` | Proportional; the profile total is below `initavln` when rootless layers hold carbon. |

The split of each layer's initial carbon among the four pools is fixed by the hard-coded fractions `eqrawc`, `eqsoma`, `eqsompr`, `eqsomcr` (src/Soil_Bgc.cpp:410-413), not by any parameter of either file.

## Parameters by output: the reverse lookup

For a given output, the parameters of these two files that appear in the equations feeding it directly.

| Output | Parameters in the direct equations |
|---|---|
| `RHSOM` | `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr`, `rhq10`, `rhmoistfrozen`, `moistmin`, `moistopt`, `moistmax`, `lcclnc` (src/Soil_Bgc.cpp:609-651, src/Soil_Bgc.cpp:1137) |
| `RHDWD` | `kdcrawc`, `rhq10`, `rhmoistfrozen`, `moistmin`, `moistopt`, `moistmax`, `lcclnc` (src/Soil_Bgc.cpp:657-671) |
| `SOMRAWC` | `kdcrawc`, `som2co2`, and the modifiers (src/Soil_Bgc.cpp:800) |
| `SOMA`, `SOMPR`, `SOMCR` | All four `kdc*` through $RH_\Sigma$, `som2co2`, the pool's own fraction `fsoma`, `fsompr` or `fsomcr`, and the modifiers (src/Soil_Bgc.cpp:802-809) |
| `SHLWC`, `DEEPC`, `MINEC` | Everything above, plus the hard-coded transfer constants `s2dfraction`, `xtopdlthick`, `xtopmlthick` (src/Soil_Bgc.cpp:817-820) and `fsoma * som2co2` for the humic-to-mineral transfer (src/Soil_Bgc.cpp:818); the initial values `initshlwc`, `initdeepc`, `initminec` |
| `NIMMOB` | `kn2` (src/Soil_Bgc.cpp:1068) |
| `NETNMIN` | `micbnup`, `kn2`, `nmincnsoil`, `propftos`, and every parameter of `RHSOM` through `rh` (src/Soil_Bgc.cpp:1083-1089) |
| `AVLN` | The parameters of `NETNMIN`; `fnloss` when `avlnflg` is on (src/Soil_Bgc.cpp:1020-1021); `initavln` |
| `ORGN` | The parameters of `NETNMIN` (src/Soil_Bgc.cpp:963); `initsoln` |
| `NLOST` | `fnloss` (`avlnflg` on); the parameters of `NETNMIN` (`avlnflg` off, src/Soil_Bgc.cpp:742-743); `nmincnsoil` (`baseline` on, src/Soil_Bgc.cpp:755-763) |
| `NINPUT` | None. It is written from `m_a2soi.avlninput`, which no statement assigns (see [soil_nitrogen.md](soil_nitrogen.md)). |

## Constants that act like parameters but are not in a file

A calibration that varies only the two parameter files cannot reach these. Each is a literal in the source.

| Constant | Value | Where | What it controls |
|---|---|---|---|
| `s2dfraction` | 1.0 | src/Soil_Bgc.cpp:817 | The share of newly formed resistant carbon that leaves the fibric horizon; directly shapes `SHLWC` against `DEEPC`. |
| `xtopdlthick` | min(0.10, deep horizon thickness), metres | src/Soil_Bgc.cpp:819 | The thickness of the humic horizon that receives carbon from above and exports mobile carbon. |
| `xtopmlthick` | 0.20, metres | src/Soil_Bgc.cpp:820 | The thickness of mineral soil that receives carbon from the humic horizon; shapes `DEEPC` against `MINEC`. |
| Litter C:N exponent | -0.784 | src/Soil_Bgc.cpp:1137 | The strength of the litter-quality adjustment of all four rate constants. |
| Moisture exponent | 3.0 | src/Soil_Bgc.cpp:1145 | `knmoist`, used in immobilization and plant uptake. |
| `decay` coefficients | 0.26299, 1.14757, 0.42956 | src/Soil_Bgc.cpp:416-418 | The microbial uptake term of net mineralization. |
| Equilibrium pool sizes | 0.48, 0.28, 11.3, 12.2 | src/Soil_Bgc.cpp:410-413 | The initial split of every layer's carbon among the four pools. |
| Initial mineral carbon limits | increment above 0.01, depth at most 2.0 m, floor 0.10 | src/Soil_Bgc.cpp:555, src/Soil_Bgc.cpp:432-434 | Which mineral layers hold carbon at the start. |
| Negative available nitrogen reset | 0.001 | src/Integrator.cpp:461-464 | The floor of `AVLN` per layer after integration, taken from `ORGN`. |
| Plant uptake cap | 0.95 of rooted-layer available nitrogen | src/Vegetation_Bgc.cpp:529-531 | Outside this topic's files; listed because it bounds the drawdown of `AVLN`. |

## Switches that decide whether a parameter matters

| Parameter | Needs `nfeed` on | Needs `avlnflg` on | Needs `baseline` on |
|---|---|---|---|
| `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr`, `rhq10`, `rhmoistfrozen`, `moistmin`, `moistopt`, `moistmax`, `fsoma`, `fsompr`, `fsomcr`, `som2co2` | No (src/Soil_Bgc.cpp:600-673, src/Soil_Bgc.cpp:790-811) | No | No |
| `lcclnc` | Yes (src/Soil_Bgc.cpp:1104) | No | No |
| `micbnup`, `kn2`, `propftos` | Yes (src/Soil_Bgc.cpp:677) | No | No |
| `nmincnsoil` | Yes (src/Soil_Bgc.cpp:677) | No | Its second use, at src/Soil_Bgc.cpp:755, runs only with `baseline` on (src/Soil_Bgc.cpp:746-749) |
| `fnloss` | Yes (src/Soil_Bgc.cpp:677) | Yes (src/Soil_Bgc.cpp:712) | No |
| `initshlwc`, `initdeepc`, `initminec`, `initsoln`, `initavln` | No; used once at initialization (src/Soil_Bgc.cpp:284-331) | No | No |

The switches are set per run stage from `config/config.js` (src/ModelData.cpp:47-49 and the four following stage blocks). In the shipped configuration all three are off in the first stage block and on in the others (config/config.js:68-70, config/config.js:78-80), so the nitrogen parameters have no effect on the soil during a stage where `nfeed` is off.
