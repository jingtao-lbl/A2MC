**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Plant nitrogen in `src/Vegetation_Bgc.cpp`: potential uptake, the nitrogen requirement set by the C:N ratios, how a shortfall reduces GPP and NPP, structural and labile nitrogen, resorption, extraction from soil layers, and the yearly adjustment of the C:N ratios.
**Last verified:** 2026-11-18

# Nitrogen uptake and limitation

Everything on this page happens in `Vegetation_Bgc::deltanfeed` (src/Vegetation_Bgc.cpp:491-740) and its helper `getNuptake` (src/Vegetation_Bgc.cpp:1024-1088), and only when the class's `nfeed` switch is true (src/Vegetation_Bgc.cpp:492). With `nfeed` false the routine does one thing: it copies `ingpp` to `gpp` and `innpp` to `npp` (src/Vegetation_Bgc.cpp:734-738). The switch is set every month from the run configuration (src/Cohort.cpp:719; src/Vegetation_Bgc.cpp:177).

`deltanfeed` runs after `delta` at every derivative evaluation of the integrator (src/Integrator.cpp:517-518), so it starts from the unlimited NPP `del_a2v.innpp[]` and the carbon litterfall `del_v2soi.ltrfalc[]` that `delta` has just computed.

## 1. The nitrogen pools involved

| Pool | Code name | Definition |
|---|---|---|
| Structural nitrogen of a compartment | `strn[i]` | "part structural-N" (include/states.h:74) |
| Total structural nitrogen | `strnall` | "total structural-N" (include/states.h:73); the sum of `strn[i]` (src/Vegetation_Bgc.cpp:774) |
| Labile nitrogen | `labn` | "labile N in vegetation" (include/states.h:72). One pool per PFT, not per compartment. |
| Total vegetation nitrogen | `nall` | `strnall + labn` (src/Vegetation_Bgc.cpp:779) |
| Nitrogen in standing dead | `deadn` | "N in the dead vegetation" (include/states.h:80) |

At a cold start, 95 percent of each compartment's initial nitrogen (`initvegn`, read at src/CohortLookup.cpp:336-338) becomes structural and 5 percent of the total becomes labile (src/Vegetation_Bgc.cpp:120-126). The 0.95 and 0.05 are literals in the code.

## 2. Potential nitrogen uptake, `innuptake`

### 2.1 Vascular plants

For a PFT with `nonvascular == 0` (src/Vegetation_Bgc.cpp:495), `getNuptake` is called with the foliage index, the respiration temperature factor, `bgcpar.knuptake` and `calpar.nmax` (src/Vegetation_Bgc.cpp:498-503).

The routine first sums over the soil layers in which this PFT has roots, that is layers with `cd->m_soil.frootfrac[il][ipft] > 0` (src/Vegetation_Bgc.cpp:1033-1041):

| Quantity | Code name | Sum of |
|---|---|---|
| Root-zone thickness $Z$ | `totrz` | layer thickness `dz[il]` |
| Thickness-weighted moisture factor | `meanrzksoil` | `knmoist[il] * dz[il]`, then divided by $Z$ (src/Vegetation_Bgc.cpp:1043-1045) |
| Root-zone liquid water $W$ | `totrzliq` | `ed->m_sois.liq[il]` |
| Root-zone available nitrogen $N_{av}$ | `totrzavln` | `bd->m_sois.avln[il]` |
| Root factor $F_{root}$ | `totfrootfrac` | `cd->m_soil.frootfrac[il][ipft]` |

With $\bar{k}_{s}$ the mean moisture factor, the soil term is

$$x = \bar{k}_{s}\cdot\frac{N_{av}}{W}$$

(src/Vegetation_Bgc.cpp:1050), and the potential uptake is

$$N^{in}_{up} = n_{max}\cdot\frac{x}{k_{n1} + x}\cdot F_{root}\cdot f_{foliage}\cdot f_{raq10}$$

(src/Vegetation_Bgc.cpp:1050-1062). If any of $W$, $N_{av}$ or $\bar{k}_{s}$ is not positive, the uptake is zero (src/Vegetation_Bgc.cpp:1048, 1058-1060).

| Symbol | Code name | Source |
|---|---|---|
| $n_{max}$ | `calpar.nmax` | Read as `nmax` from `cmt_calparbgc.txt` (src/CohortLookup.cpp:167), copied at src/Vegetation_Bgc.cpp:98. |
| $k_{n1}$ | `bgcpar.knuptake` | The half-saturation constant. Read as `knuptake` from `cmt_bgcvegetation.txt` (src/CohortLookup.cpp:318), copied at src/Vegetation_Bgc.cpp:81. Described as "constant for N uptake equation" (include/parameters.h:125). |
| $f_{foliage}$ | `cd->m_vegd.ffoliage[ipft]` | The same foliage index that scales GPP (src/Vegetation_Bgc.cpp:499, 1055). |
| $f_{raq10}$ | `bd->m_vegd.raq10` | The same air-temperature factor that scales maintenance respiration (src/Vegetation_Bgc.cpp:500, 1057), from `getRaq10` (src/Vegetation_Bgc.cpp:962-976). |
| $k_s$ per layer | `bd->m_soid.knmoist[il]` | The cube of the layer's `sws` value (src/Soil_Bgc.cpp:176, 1141-1149). |

Units of `nmax` and `knuptake` are not stated in the source.

The half-saturation term saturates in $x$, the moisture factor times a concentration-like ratio of available nitrogen to liquid water. It does not saturate in the amount of available nitrogen alone.

**The moisture factor is one month old.** `knmoist[]` is written in `Soil_Bgc::prepareIntegration` (src/Soil_Bgc.cpp:108, 167-177), which the monthly driver calls after the vegetation of every PFT has been integrated (src/Cohort.cpp:717-730 then 742). The comment at the reading line says the same: "'bd->m_soid.knmoist' is updated in Soil_Bgc.cpp" (src/Vegetation_Bgc.cpp:1036). The assignment is also inside `if (this->nfeed == 1)` (src/Soil_Bgc.cpp:167).

**The root factor.** `cd->m_soil.frootfrac[il][ip]` is this PFT's own root profile, read as percentages per 10 cm (`frprod[0..9]`, parameters/cmt_dimvegetation.txt:23-32; src/CohortLookup.cpp:216-218), divided by 100 (src/Vegetation.cpp:153-155), normalised to sum to one (src/Vegetation.cpp:533-536), and mapped onto the actual soil layers below the moss (src/Cohort.cpp:949-956). The step that would have normalised it across PFTs by root biomass is commented out (src/Cohort.cpp:957-958, 964-976). So $F_{root}$ is the share of this PFT's own root profile that falls in existing soil layers. The comment in `getNuptake` that calls it "root fraction of current PFT over all PFTs" (src/Vegetation_Bgc.cpp:1052) describes the disabled version.

### 2.2 Non-vascular plants

For a PFT with `nonvascular > 0`, soil conditions are not consulted:

$$N^{in}_{up} = n_{max}\cdot f_{foliage}$$

(src/Vegetation_Bgc.cpp:504-511). The comment states "we are not sure of the best algorithm yet" and "For now simply scale with a calibrated parameter and foliage" (src/Vegetation_Bgc.cpp:505-509).

### 2.3 Limits applied to the potential uptake

The value is floored at zero (src/Vegetation_Bgc.cpp:513-516). For vascular plants it is then capped at 95 percent of the available nitrogen summed over the rooted layers (src/Vegetation_Bgc.cpp:519-531). For non-vascular plants no cap is applied; the comment says "innuptake is not influenced by soil available Nitrogen" (src/Vegetation_Bgc.cpp:533-536).

This capped value is `del_soi2v.innuptake`, the flux written to the `INNUPTAKE` output (src/Runner.cpp:2719-2720).

### 2.4 Extraction fractions per soil layer

`getNuptake` also sets the private array `fracnuptake[il]`: for each layer with roots, available nitrogen and liquid water all positive, the product `frootfrac * avln * liq` (src/Vegetation_Bgc.cpp:1067-1079), normalised to sum to one (src/Vegetation_Bgc.cpp:1081-1085). `afterIntegration` uses it to split the actual uptake among layers (section 7).

## 3. Nitrogen litterfall and resorption

### 3.1 Litterfall nitrogen

For each compartment,

$$L_{N,i} = \max\left(0,\ nfall_i \cdot N_{str,i}\right)$$

when `nfall[i] > 0`, else zero (src/Vegetation_Bgc.cpp:540-550). `calpar.nfall[i]` is read as `nfall(0)`, `nfall(1)`, `nfall(2)` (src/CohortLookup.cpp:171-173) and copied at src/Vegetation_Bgc.cpp:102.

### 3.2 Resorption

For each compartment with structural nitrogen, the current C:N ratio is $q_i = C_i / N_{str,i}$ (src/Vegetation_Bgc.cpp:557-559). The nitrogen contained in the carbon litterfall $L_{C,i}$ at that ratio is $L_{C,i}/q_i$. Then (src/Vegetation_Bgc.cpp:561-568):

$$\text{if } L_{N,i} \le \frac{L_{C,i}}{q_i}: \quad N_{res,i} = \frac{L_{C,i}}{q_i} - L_{N,i}$$

$$\text{otherwise:} \quad L_{N,i} = \frac{L_{C,i}}{q_i}, \quad N_{res,i} = 0$$

If the ratio is zero (no structural nitrogen), both the litterfall nitrogen and the resorption are zero (src/Vegetation_Bgc.cpp:571-575).

Because $L_{C,i} = cfall_i\,C_i$ (src/Vegetation_Bgc.cpp:483), $L_{C,i}/q_i = cfall_i\,N_{str,i}$. Substituting gives, as algebra on the cited lines:

- The structural nitrogen leaving a compartment, litterfall plus resorption, is always $cfall_i\,N_{str,i}$. It is set by the carbon litterfall parameter.
- Of that, $nfall_i\,N_{str,i}$ goes to the soil as litter and $(cfall_i - nfall_i)\,N_{str,i}$ is resorbed, as long as $nfall_i \le cfall_i$.
- If $nfall_i > cfall_i$, resorption is zero and litter nitrogen is $cfall_i\,N_{str,i}$. `nfall[i]` has no further effect above `cfall[i]`.

The resorbed nitrogen moves from the structural pool to the labile pool: it is subtracted in `del_vegs.strn[i]` and added in `del_vegs.labn` (src/Vegetation_Bgc.cpp:755-759). The comment there reads "'nresorb' - N transfer from dead/falling tissues to 'labn', 'nmobil' in reverse direction" (src/Vegetation_Bgc.cpp:757-758).

## 4. The nitrogen requirement and the C:N ratios

The nitrogen needed to build the unlimited NPP of a compartment is

$$N_{req,i} = \begin{cases} \dfrac{NPP^{in}_i}{c2n^{even}_i} & NPP^{in}_i > 0 \\ 0 & \text{otherwise} \end{cases}$$

(src/Vegetation_Bgc.cpp:586-593), and $N_{req} = \sum_i N_{req,i}$. The values are also stored in `tmp_vegs.nreq[]` and `tmp_vegs.nreqall` (src/Vegetation_Bgc.cpp:595-598).

`bgcpar.c2neven[i]` is "C:N ratio in new production at current CO2, and adjsted by eet/pet" (include/parameters.h:101-102). It is the C:N ratio of new tissue, not the ratio of the standing pool; the standing ratio $q_i$ of section 3.2 is computed from the pools and is used only for resorption.

### 4.1 Where `c2neven` comes from

| When | Value | Source |
|---|---|---|
| Cold start | `initc2neven[i]`, read as `initcnevenl`, `initcnevenw`, `initcnevenr` | src/CohortLookup.cpp:322-324; src/Vegetation_Bgc.cpp:91 |
| Restart | the saved value `vegC2N[i]` | src/Vegetation_Bgc.cpp:151; saved at src/Cohort.cpp:1418 |
| Every December | recomputed by `adapt_c2n_ratio_with_co2` | src/Cohort.cpp:724-725 |

The December recomputation is (src/Vegetation_Bgc.cpp:986-999):

$$c2n^{even}_i = \max\left(c2n_{min,i},\ c2n_{b,i} + c2n_a\cdot\frac{EET_{yr}}{PET_{yr}}\right)\cdot\left(1 + d_{c2n}\,(\mathrm{CO_2} - \mathrm{CO_{2,init}})\right)$$

with the ratio term dropped when $PET_{yr} \le 0$ (src/Vegetation_Bgc.cpp:987-991).

| Symbol | Code name | Source |
|---|---|---|
| $c2n_{b,i}$ | `bgcpar.c2nb[i]` | Read as `cnevenbl`, `cnevenbw`, `cnevenbr` (src/CohortLookup.cpp:325-327), copied at src/Vegetation_Bgc.cpp:90. |
| $c2n_{min,i}$ | `bgcpar.c2nmin[i]` | Read as `cnevenminl`, `cnevenminw`, `cnevenminr` (src/CohortLookup.cpp:328-330), copied at src/Vegetation_Bgc.cpp:92. |
| $c2n_a$ | `bgcpar.c2na` | Read as `cnevena` (src/CohortLookup.cpp:331), copied at src/Vegetation_Bgc.cpp:87. |
| $d_{c2n}$ | `bgcpar.dc2n` | Not a file parameter. Set to `0.000519` in the constructor (src/Vegetation_Bgc.cpp:57). |
| $\mathrm{CO_{2,init}}$ | argument `initco2` | The only call passes the literal `0.0` (src/Cohort.cpp:725). |
| $\mathrm{CO_2}$ | argument `currentco2` | `ed->y_atms.co2`, the yearly mean (src/Cohort.cpp:725; src/EnvData.cpp:721). |

Two consequences follow from the call as written. First, the initial values `initcneven*` govern only the months before the first December; from then on the ratio is rebuilt from `cnevenb*` every year. Second, because `initco2` is `0.0`, the CO2 multiplier is $1 + 0.000519\cdot\mathrm{CO_2}$ and so exceeds 1 at any positive CO2 concentration; at 400 ppm it is about 1.21. The effective C:N ratio of new production is therefore higher than `cnevenb*` by that factor.

In the same call, the evapotranspiration arguments are `ed->y_l2a.eet` and `ed->y_l2a.pet` (src/Cohort.cpp:725). In `Cohort`, `ed` is the array `EnvData ed[NUM_PFT]` (include/Cohort.h:82), so `ed->` addresses its first element: the yearly values of PFT 0 are used for every PFT. The community total would be `edall` (include/Cohort.h:84).

## 5. Supply against requirement: the reduction of GPP and NPP

The nitrogen supply of the month is the potential uptake plus the labile pool plus what is being resorbed:

$$N_{sup} = N^{in}_{up} + \left(N_{lab} + \sum_i N_{res,i}\right)$$

(src/Vegetation_Bgc.cpp:601-604). The bracket is the local variable `templabn`; the comment says "resorbed N is portion of available 'labile N'" (src/Vegetation_Bgc.cpp:602-603).

The reduction factor is

$$r = \begin{cases} \max\left(0,\ \dfrac{N_{sup}}{N_{req}}\right) & N_{req} > 0 \\ 1 & \text{otherwise} \end{cases}$$

(src/Vegetation_Bgc.cpp:606-610).

### 5.1 Case $r < 1$: nitrogen limits production

For each compartment with `cpart[i] > 0` (src/Vegetation_Bgc.cpp:613-628):

$$NPP_i = r\cdot NPP^{in}_i, \qquad R_{g,i} = f_{rg}\,NPP_i\ \ (\text{if } NPP_i > 0,\ \text{else } 0), \qquad GPP_i = \max\left(0,\ NPP_i + R_{g,i} + R_{m,i}\right)$$

A compartment with `cpart[i] <= 0` gets zero for all three (src/Vegetation_Bgc.cpp:629-633).

This is the whole of the nitrogen feedback on carbon: one scalar per PFT multiplies the unlimited NPP of every compartment, and GPP is rebuilt from the reduced NPP, the recomputed growth respiration and the unchanged maintenance respiration. There is no separate nitrogen scalar inside the GPP equation of `getGPP`.

The factor also multiplies a negative `innpp[i]` (src/Vegetation_Bgc.cpp:616), which makes a negative NPP smaller in magnitude.

The whole supply is used. Each compartment receives the share $s_i = N_{req,i}/N_{req}$, clamped to $[0,1]$ with a floor of $10^{-8}$ on the denominator (src/Vegetation_Bgc.cpp:636-647):

$$N_{mob,i} = s_i\cdot\left(N_{lab} + \sum_k N_{res,k}\right), \qquad N^{s}_{up,i} = s_i\cdot N^{in}_{up}$$

`nmobil[i]` is the transfer from the labile pool to the structural pool of compartment $i$; `snuptake[i]` is the uptake from soil into that structural pool (include/fluxes.h:168-169, 186-187).

A property of this case that follows from the equations: since $NPP_i = NPP^{in}_i\,N_{sup}/\sum_k (NPP^{in}_k/c2n^{even}_k)$, multiplying every $NPP^{in}_k$ by a common factor leaves $NPP_i$ unchanged when all are positive. While nitrogen limits production, the limited NPP is set by the nitrogen supply and the C:N ratios, and a change that scales the unlimited NPP uniformly does not change it. This is algebra on src/Vegetation_Bgc.cpp:586-616, not a statement found in the source.

### 5.2 Case $r \ge 1$: nitrogen does not limit production

`gpp[i] = ingpp[i]` and `npp[i] = innpp[i]` (src/Vegetation_Bgc.cpp:656-660). The uptake is then scaled down from its potential value. With $P = \sum_i NPP_i$ and $c = P/N_{sup}$ (`inprodcn`, src/Vegetation_Bgc.cpp:662):

$$\phi = c\cdot\left(c - \frac{2P}{\max(10^{-8},\,N_{req})}\right), \qquad N_{up} = \max\left(0,\ N^{in}_{up}\cdot\frac{\phi}{\phi - \left(P/N_{req}\right)^2}\right)$$

(src/Vegetation_Bgc.cpp:663-668). The line carries the comment "Tucker: corrected from E.E. 2009 paper and tem-dvm code" (src/Vegetation_Bgc.cpp:664); the paper is not otherwise identified in the source.

The distribution then depends on whether the labile pool alone covers the requirement:

| Condition | `nmobil[i]` | `snuptake[i]` | Lines |
|---|---|---|---|
| $N_{lab} + \sum N_{res} \ge N_{req}$ | $N_{req,i}$ | 0 | src/Vegetation_Bgc.cpp:671-680 |
| otherwise | $s_i\cdot(N_{lab} + \sum N_{res})$ | $\max\left(0,\ NPP_i/c2n^{even}_i - N_{mob,i}\right)$ | src/Vegetation_Bgc.cpp:684-700 |

Both rows apply to compartments with `cpart[i] > 0`; others get zero (src/Vegetation_Bgc.cpp:676-679, 695-698). In the second row the labile pool is emptied first ("empty all available labile N first", src/Vegetation_Bgc.cpp:687) and the soil supplies the rest.

## 6. Uptake into the labile pool, `lnuptake`

After the structural uptake is settled, the routine decides how much additional uptake refills the labile pool (src/Vegetation_Bgc.cpp:703-731). With the possibly reduced $N_{up}$ (`tempnuptake`):

$$N_{surplus} = \left(N_{up} + N_{lab} + \sum_i N_{res,i}\right) - \sum_i N^{s}_{up,i} - \sum_i N_{mob,i}$$

(src/Vegetation_Bgc.cpp:704, 717), and the structural nitrogen after the month's changes is estimated as

$$N'_{str} = N_{str} + \sum_i N^{s}_{up,i} + \sum_i N_{mob,i} - \sum_i L_{N,i} - \sum_i N_{res,i}$$

(src/Vegetation_Bgc.cpp:719-720). Then

$$N^{l}_{up} = \begin{cases} N_{up} - \sum_i N^{s}_{up,i} & N_{surplus} \le labncon\cdot N'_{str} \\ labncon\cdot N'_{str} - \left(N_{lab} + \sum_i N_{res,i} - \sum_i N_{mob,i}\right) & \text{otherwise} \end{cases}$$

(src/Vegetation_Bgc.cpp:722-727), set to zero when below $10^{-10}$ (src/Vegetation_Bgc.cpp:729-731).

`bgcpar.labncon` is read as `labncon` from `cmt_bgcvegetation.txt` (src/CohortLookup.cpp:332) and copied at src/Vegetation_Bgc.cpp:95. In the code it acts as the ceiling of the labile pool as a fraction of structural nitrogen: in the second branch the uptake is exactly what brings the labile pool to `labncon` times $N'_{str}$. The header describes it differently, as "max. fraction of labile-N change over total veg structural N change" (include/parameters.h:108-109).

$N_{str}$ in the estimate is `tmp_vegs.strnall`, which is set once in `prepareIntegration` (src/Vegetation_Bgc.cpp:329-340). The integrator refreshes `tmp_vegs.c[]`, `strn[]`, `labn`, `deadc` and `deadn` at each derivative evaluation, but not `strnall` (src/Integrator.cpp:548-556), so the start-of-month total is used throughout the month.

## 7. From fluxes to pools and to the soil

`deltastate` (src/Vegetation_Bgc.cpp:750-761) gives the rates of change:

$$\frac{dN_{str,i}}{dt} = N^{s}_{up,i} + N_{mob,i} - L_{N,i} - N_{res,i}$$

$$\frac{dN_{lab}}{dt} = N^{l}_{up} + \sum_i\left(N_{res,i} - N_{mob,i}\right)$$

Adding the two, total vegetation nitrogen changes by $\sum_i N^{s}_{up,i} + N^{l}_{up} - \sum_i L_{N,i}$: uptake in, litterfall out. Mobilisation and resorption are internal transfers.

After the integration, a negative labile pool is repaired by setting it to 0.001 and subtracting the difference from the leaf structural pool (src/Integrator.cpp:444-447; the index `I_STRN` without offset is the leaf, include/cohortconst.h:9).

`afterIntegration` sums `snuptake[i]`, `nmobil[i]` and `nresorb[i]` into `snuptakeall`, `nmobilall` and `nresorball` (src/Vegetation_Bgc.cpp:811-821), and computes the actual extraction from each soil layer:

$$N_{ext}(il) = \left(\sum_i N^{s}_{up,i} + N^{l}_{up}\right)\cdot frac_{up}(il)$$

(src/Vegetation_Bgc.cpp:824-834). The soil routine takes these as `rtnextract[]` (src/Soil_Bgc.cpp:167-171) and subtracts them from the available nitrogen of each layer (src/Soil_Bgc.cpp:1021). The potential uptake `innuptake` is a diagnostic; what leaves the soil is the actual uptake.

## 8. Output variables of the plant nitrogen cycle

| Output | Model variable | Line |
|---|---|---|
| `INNUPTAKE` | `bd[ip].m_soi2v.innuptake` (by PFT); `bdall->m_soi2v.innuptake` (total) | src/Runner.cpp:2719-2720, 2739-2743 |
| `NUPTAKEST` | `bd[ip].m_soi2v.snuptake[ipp]`, `snuptakeall`; `bdall->m_soi2v.snuptakeall` | src/Runner.cpp:3886-3887, 3915-3916, 3971-3980 |
| `NUPTAKELAB` | `bd[ip].m_soi2v.lnuptake`; `bdall->m_soi2v.lnuptake` | src/Runner.cpp:3820-3821, 3849-3858 |
| `NRESORPTION` | `bd[ip].m_v2v.nresorb[ipp]`, `nresorball`; `bdall->m_v2v.nresorball` | src/Runner.cpp:3731-3732, 3750-3751, 3787-3791 |
| `VEGNSTR` | `bd[ip].m_vegs.strn[ipp]`, `strnall` | src/Runner.cpp:6409-6410, 6430-6431 |
| `VEGNLAB` | `bdall->m_vegs.labn` | src/Runner.cpp:6381-6385 |
| `VEGNTOT` | `bdall->m_vegs.nall` | src/Runner.cpp:6347-6356 |
| `LFVN` | `bd[ip].m_v2soi.ltrfaln[ipp]`, `ltrfalnall`, vascular PFTs only | src/Runner.cpp:3171-3174, 3193-3195 |
| `LFNVN` | `bdall->m_v2soi.mossdeathn` | src/Runner.cpp:2999-3008 |

`src/Runner.cpp` also contains a branch for an output named `NREQ`, written from `vegbgc[ip].tmp_vegs.nreq[ipp]` (src/Runner.cpp:3686-3699). No row named `NREQ` exists in `config/output_spec.csv` at this commit, so that branch cannot be switched on from the shipped specification file.

## 9. Notes on the source

1. **`avlnflg` plays no part here.** The string does not occur in `src/Vegetation_Bgc.cpp`. See section 5.2 of [gpp_npp_and_respiration.md](gpp_npp_and_respiration.md).
2. **`dc2n` is a hard-coded constant that acts like a parameter.** `0.000519` at src/Vegetation_Bgc.cpp:57, with a comment that speaks of both "0.176" and "0.15" as the increase in C:N per doubling of CO2 (src/Vegetation_Bgc.cpp:58-61).
3. **`initco2` is passed as zero.** See section 4.1. The parameter list of `adapt_c2n_ratio_with_co2` implies a reference concentration (src/Vegetation_Bgc.cpp:982-984); the single caller does not supply one (src/Cohort.cpp:725).
4. **The yearly evapotranspiration of PFT 0 is used for all PFTs** in the same call (section 4.1). With the shipped `cnevena` of `0.0` (parameters/cmt_bgcvegetation.txt:29) the ratio term is multiplied by zero, so this has no numerical effect unless `cnevena` is changed.
5. **A division is guarded on one line and not on the next.** Line 664 divides by `fmax(1.e-8, nrequireall)`; line 665 divides by `nrequireall` directly, and line 662 divides by `nsupply` directly (src/Vegetation_Bgc.cpp:662-665). This branch is reached with a zero requirement whenever no compartment has positive `innpp` (src/Vegetation_Bgc.cpp:606-610, 652).
6. **`fracnuptake[]` is assigned only for vascular PFTs.** It is written only inside `getNuptake` (src/Vegetation_Bgc.cpp:1068-1085), which is not called for a non-vascular PFT (src/Vegetation_Bgc.cpp:495-511), and the constructor does not initialise it (src/Vegetation_Bgc.cpp:56-62). `afterIntegration` reads it for every PFT when `nfeed` is on (src/Vegetation_Bgc.cpp:828-833). For a non-vascular PFT the source therefore never gives the array a value; what it contains is whatever the object's memory held.
7. **The 95 percent cap, the 5 percent labile start, the 0.001 repair value and the $10^{-10}$ threshold** are literals (src/Vegetation_Bgc.cpp:122, 126, 529-530, 729; src/Integrator.cpp:445-446).
8. **The file's opening note** says the cycle is treated as closed and that non-vascular plants should be given "priority in N uptake over soil" (src/Vegetation_Bgc.cpp:13-14). The code implements this only in the sense that non-vascular uptake ignores soil availability (section 2.2).
9. **The comment on `nfeed` in `ModelData`** reads "when true, allows N uptake to be limited by soil conditions" (include/ModelData.h:157). In the plant code the switch does more than that: with it off, no plant nitrogen flux is computed at all (src/Vegetation_Bgc.cpp:734-739, 750).
