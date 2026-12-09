**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** A trace from each parameter of the plant carbon and nitrogen cycle to the flux or pool it most directly controls and to the output variables that carry it, with the direction of the effect stated only where the equation makes it unambiguous.
**Last verified:** 2026-11-19

# Parameters to outputs

## 1. How to read this page

Each parameter row gives four things: the name as written in the parameter file, the `CohortLookup` member it is read into (with the reading line), the equation line where it acts, and the output variables that carry the result.

**Direction** is given as the sign of the partial derivative of the named flux with respect to the parameter, holding the pools and the other inputs of that same equation fixed. It is stated only where the cited line makes it unambiguous. It is not a statement about the equilibrium of the model: pools respond to fluxes over many months, nitrogen limitation can cancel a change in unlimited production (section 6), and several equations have caps. Where a cap or a branch can remove the effect, the row says so. "No direction" means the equation does not give a single sign.

The parameter files are read by position, not by name (src/CohortLookup.cpp:160-184, 302-340); the `// name:` text is a label. All plant parameters are per plant functional type (PFT), one column each.

## 2. Output variables and the model variables they are written from

Found by searching each name in `src/Runner.cpp`. The monthly file is written from the `m_` variable shown; the yearly file from the `y_` counterpart on the adjacent line. "By PFT" and "by compartment" are the resolutions the writing code offers.

| Output | Model variable | Line | Meaning in the plant cycle |
|---|---|---|---|
| `GPP` | `bd[ip].m_a2v.gpp[ipp]`; `bd[ip].m_a2v.gppall`; `bdall->m_a2v.gppall` | src/Runner.cpp:2172, 2199, 2256 | GPP after nitrogen limitation |
| `INGPP` | `bd[ip].m_a2v.ingpp[ipp]`; `ingppall`; `bdall->m_a2v.ingppall` | src/Runner.cpp:2465, 2495, 2552 | GPP before nitrogen limitation |
| `NPP` | `bd[ip].m_a2v.npp[ipp]`; `nppall`; `bdall->m_a2v.nppall` | src/Runner.cpp:3577, 3606, 3663 | NPP after nitrogen limitation |
| `INNPP` | `bd[ip].m_a2v.innpp[ipp]`; `innppall`; `bdall->m_a2v.innppall` | src/Runner.cpp:2590, 2620, 2678 | NPP before nitrogen limitation |
| `RM` | `bd[ip].m_v2a.rm[ipp]`; `rmall`; `bdall->m_v2a.rmall` | src/Runner.cpp:4643, 4675, 4733 | Maintenance respiration |
| `RG` | `bd[ip].m_v2a.rg[ipp]`; `rgall`; `bdall->m_v2a.rgall` | src/Runner.cpp:4419, 4448, 4505 | Growth respiration |
| `RECO` | `bdall->m_soi2a.rhsom + rhwdeb + m_v2a.rmall + m_v2a.rgall` | src/Runner.cpp:4371-4374 | Ecosystem respiration |
| `VEGC` | `bd[ip].m_vegs.c[ipp]`; `bd[ip].m_vegs.call`; `bdall->m_vegs.call` | src/Runner.cpp:6223, 6254, 6313 | Vegetation carbon |
| `VEGNSTR` | `bd[ip].m_vegs.strn[ipp]`; `bd[ip].m_vegs.strnall` | src/Runner.cpp:6409, 6430 | Structural nitrogen |
| `VEGNLAB` | `bdall->m_vegs.labn` | src/Runner.cpp:6381 | Labile nitrogen, community total |
| `VEGNTOT` | `bdall->m_vegs.nall` | src/Runner.cpp:6347 | Total vegetation nitrogen |
| `LFVC` | `bd[ip].m_v2soi.ltrfalc[ipp]`; `ltrfalcall` (vascular PFTs) | src/Runner.cpp:3036, 3067 | Carbon litterfall of vascular plants |
| `LFVN` | `bd[ip].m_v2soi.ltrfaln[ipp]`; `ltrfalnall` (vascular PFTs) | src/Runner.cpp:3173, 3194 | Nitrogen litterfall of vascular plants |
| `LFNVC`, `LFNVN` | `bdall->m_v2soi.mossdeathc`, `mossdeathn` | src/Runner.cpp:2968, 2999 | Carbon and nitrogen litterfall of non-vascular PFTs |
| `INNUPTAKE` | `bd[ip].m_soi2v.innuptake`; `bdall->m_soi2v.innuptake` | src/Runner.cpp:2719, 2739 | Potential nitrogen uptake |
| `NUPTAKEST` | `bd[ip].m_soi2v.snuptake[ipp]`; `snuptakeall` | src/Runner.cpp:3886, 3915 | Uptake into structural nitrogen |
| `NUPTAKELAB` | `bd[ip].m_soi2v.lnuptake` | src/Runner.cpp:3820 | Uptake into labile nitrogen |
| `NRESORPTION` | `bd[ip].m_v2v.nresorb[ipp]`; `nresorball` | src/Runner.cpp:3731, 3750 | Resorption |
| `LAI` | `cd.m_veg.lai[ip]` | src/Runner.cpp:2784 | Leaf area index |
| `DEADC`, `DEADN` | `bdall->m_vegs.deadc`, `deadn` | src/Runner.cpp:1614, 1645 | Standing dead |

Two outputs that one might expect are absent. There is no output of nitrogen mobilisation (`nmobil`), and the `NREQ` branch that exists in `src/Runner.cpp` (src/Runner.cpp:3686-3699) has no row in `config/output_spec.csv`.

## 3. Calibration parameters: `cmt_calparbgc.txt`

Read by `CohortLookup::assignBgcCalpar` (src/CohortLookup.cpp:157-184); copied to `calpar` in `Vegetation_Bgc::initializeParameter` (src/Vegetation_Bgc.cpp:97-111).

| Name in file | Member, read at | Acts at | Most direct flux or pool | Outputs | Direction |
|---|---|---|---|---|---|
| `cmax` | `cmax`, src/CohortLookup.cpp:166 | $GPP = c_{max}\,f_{foliage}\,\frac{c_i}{k_c+c_i}\,f_{PAR}\,f_{temp}\,f_{thaw}$ (src/Vegetation_Bgc.cpp:863-866) | GPP before nitrogen limitation | `INGPP`, `INNPP`; then `GPP`, `NPP`, `VEGC` | Unlimited GPP is proportional to `cmax`: increases. `GPP` and `NPP` increase only while nitrogen does not limit (section 6). |
| `nmax` | `nmax`, src/CohortLookup.cpp:167 | $N^{in}_{up} = n_{max}\cdot(\ldots)$ (src/Vegetation_Bgc.cpp:1062); non-vascular: $n_{max}\,f_{foliage}$ (src/Vegetation_Bgc.cpp:510) | Potential nitrogen uptake | `INNUPTAKE`; then `NUPTAKEST`, `NUPTAKELAB`, `VEGNSTR`, `VEGNLAB`, and `GPP`, `NPP` when nitrogen limits | Potential uptake is proportional to `nmax`: increases, until the cap of 95 percent of rooted-layer available nitrogen binds for vascular PFTs (src/Vegetation_Bgc.cpp:529-531). No effect on `INGPP` or `INNPP`. |
| `cfall(0)`, `cfall(1)`, `cfall(2)` | `cfall[I_leaf]`, `[I_stem]`, `[I_root]`, src/CohortLookup.cpp:168-170 | $L_{C,i} = cfall_i\,C_i$ (src/Vegetation_Bgc.cpp:483) | Carbon litterfall of the compartment; the loss term of its pool (src/Vegetation_Bgc.cpp:747) | `LFVC` (or `LFNVC`), `VEGC` | Litterfall at a given pool: increases. The pool's loss rate increases, so at a given NPP the pool is lower. Also sets the total structural nitrogen leaving the compartment (section 5). |
| `nfall(0)`, `nfall(1)`, `nfall(2)` | `nfall[I_leaf]`, `[I_stem]`, `[I_root]`, src/CohortLookup.cpp:171-173 | $L_{N,i} = nfall_i\,N_{str,i}$, capped at $L_{C,i}/q_i$ (src/Vegetation_Bgc.cpp:546, 562-567) | Nitrogen litterfall; resorption is the complement | `LFVN` (or `LFNVN`), `NRESORPTION`, `VEGNLAB` | Below `cfall` of the same compartment: nitrogen litterfall increases and resorption decreases by the same amount. At or above `cfall`: no effect (section 5). Acts only with `nfeed` on. |
| `kra` | `kra`, src/CohortLookup.cpp:174 | $k_{r,i} = \exp(k_{ra}C_i + k_{rb,i})$ (src/Vegetation_Bgc.cpp:957) | Maintenance respiration of all three compartments | `RM`, `RECO`; then `INNPP`, `NPP` | $R_m$ increases with `kra` (a less negative value gives more respiration) until the cap of 10 percent of the pool binds (src/Vegetation_Bgc.cpp:890-892). The effect scales with the compartment's carbon. |
| `krb(0)`, `krb(1)`, `krb(2)` | `krb[I_leaf]`, `[I_stem]`, `[I_root]`, src/CohortLookup.cpp:175-177 | same line | Maintenance respiration of one compartment | `RM` by compartment, `RECO`; then `INNPP`, `NPP` | $R_{m,i}$ increases with `krb(i)`, by the factor $e^{\Delta}$ for a change $\Delta$, until the same cap binds. |
| `frg` | `frg`, src/CohortLookup.cpp:178 | $NPP_i = A/(1+f_{rg})$, $R_{g,i} = f_{rg}\,NPP_i$ (src/Vegetation_Bgc.cpp:431-432, 456-457, 619) | Split of post-maintenance carbon between NPP and growth respiration | `RG`, `INNPP`, `NPP` | For a given available carbon $A$: growth respiration increases and unlimited NPP decreases. No effect on GPP from `getGPP`. |

The remaining five lines of the block (`micbnup`, `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr`, src/CohortLookup.cpp:180-184) are soil parameters and are not used in `src/Vegetation_Bgc.cpp`.

### 3.1 Sign conventions of `kra` and `krb`

The code does not constrain the sign (src/Vegetation_Bgc.cpp:955-957). The exponential gives a monthly respired fraction below 1 only when $k_{ra}C_i + k_{rb,i} < 0$, so `krb(i)` must be negative for a compartment that holds carbon; a negative `kra` makes the fraction fall with increasing carbon. The shipped values are negative (parameters/cmt_calparbgc.txt:15-18). The derivation is in section 3.2 of [gpp_npp_and_respiration.md](gpp_npp_and_respiration.md).

## 4. Fixed parameters the equations use: `cmt_bgcvegetation.txt`

Read by `CohortLookup::assignBgc4Vegetation` (src/CohortLookup.cpp:299-340); copied to `bgcpar` (src/Vegetation_Bgc.cpp:71-95) or used as initial state (src/Vegetation_Bgc.cpp:119-128).

| Name in file | Member, read at | Acts at | Most direct flux or pool | Outputs | Direction |
|---|---|---|---|---|---|
| `kc` | `kc`, src/CohortLookup.cpp:308 | $c_i/(k_c + c_i)$ (src/Vegetation_Bgc.cpp:863) | CO2 and water response of GPP | `INGPP`, `INNPP` | Unlimited GPP decreases as `kc` increases. |
| `ki` | `ki`, src/CohortLookup.cpp:309 | $PAR/(k_i + PAR)$ (src/Vegetation_Bgc.cpp:861) | Light response of GPP | `INGPP`, `INNPP` | Unlimited GPP decreases as `ki` increases. |
| `tmin` | `tmin`, src/CohortLookup.cpp:310 | $f_{temp}$ (src/Vegetation_Bgc.cpp:932-945); also the default optimum $(T_{min}+T_{max})/2$ (src/Vegetation_Bgc.cpp:214) | Temperature response of GPP | `INGPP`, `INNPP` | No direction: sets where GPP becomes zero and changes the curve's shape. |
| `toptmin` | `toptmin`, src/CohortLookup.cpp:311 | none | none | none | Read and copied (src/Vegetation_Bgc.cpp:74) but used in no equation. |
| `toptmax` | `toptmax`, src/CohortLookup.cpp:312 | $f_{temp}$ (src/Vegetation_Bgc.cpp:935, 942) | Upper end of the plateau where $f_{temp}=1$ | `INGPP`, `INNPP` | No direction. |
| `tmax` | `tmax`, src/CohortLookup.cpp:313 | $f_{temp}$ (src/Vegetation_Bgc.cpp:932, 944-945) | Temperature response of GPP | `INGPP`, `INNPP` | No direction. |
| `raq10a0`, `raq10a1`, `raq10a2`, `raq10a3` | same names, src/CohortLookup.cpp:314-317 | $f_{raq10} = (a_0 + a_1T + a_2T^2 + a_3T^3)^{T/10}$ (src/Vegetation_Bgc.cpp:968-970) | Temperature factor of maintenance respiration (src/Vegetation_Bgc.cpp:884) and of vascular nitrogen uptake (src/Vegetation_Bgc.cpp:1057) | `RM`, `INNUPTAKE` | No direction: the sign depends on the sign of the air temperature in the exponent. One factor drives both fluxes. |
| `knuptake` | `knuptake`, src/CohortLookup.cpp:318 | $x/(k_{n1} + x)$ (src/Vegetation_Bgc.cpp:1051) | Potential nitrogen uptake of vascular PFTs | `INNUPTAKE` | Potential uptake decreases as `knuptake` increases. Not used for non-vascular PFTs (src/Vegetation_Bgc.cpp:510). |
| `cpartl`, `cpartw`, `cpartr` | `cpart[I_leaf]`, `[I_stem]`, `[I_root]`, src/CohortLookup.cpp:319-321 | Stem and root share of the carbon left after leaves (src/Vegetation_Bgc.cpp:456); share of GPP when respiration exceeds it (src/Vegetation_Bgc.cpp:414); existence test under nitrogen limitation (src/Vegetation_Bgc.cpp:615) | Allocation of NPP | `INNPP`, `NPP`, `VEGC` by compartment | In the main branch a larger `cpartw` relative to `cpartr` moves NPP from root to stem; `cpartl` does not appear there. The three must sum to one and match `initvegc*` or the run aborts (src/CohortLookup.cpp:374-391, 406-408). |
| `initcnevenl`, `initcnevenw`, `initcnevenr` | `initc2neven[i]`, src/CohortLookup.cpp:322-324 | Initial `c2neven[i]` (src/Vegetation_Bgc.cpp:91) | Nitrogen requirement until the first December | `NUPTAKEST`, `GPP`, `NPP` | Higher C:N lowers the requirement $NPP^{in}_i/c2n^{even}_i$ (src/Vegetation_Bgc.cpp:588). Superseded yearly (src/Cohort.cpp:725). |
| `cnevenbl`, `cnevenbw`, `cnevenbr` | `c2nb[i]`, src/CohortLookup.cpp:325-327 | $c2n^{even}_i = \max(c2n_{min,i},\ c2n_{b,i} + c2n_a\,EET/PET)\cdot(1 + d_{c2n}\,\mathrm{CO_2})$ (src/Vegetation_Bgc.cpp:988-998) | C:N ratio of new production from the first December on | `NUPTAKEST`, `VEGNSTR`; `GPP`, `NPP` when nitrogen limits | Higher value: lower nitrogen requirement, so a larger reduction factor $r = N_{sup}/N_{req}$ (src/Vegetation_Bgc.cpp:609); limited NPP increases while $r<1$. |
| `cnevenminl`, `cnevenminw`, `cnevenminr` | `c2nmin[i]`, src/CohortLookup.cpp:328-330 | Floor in the same equation (src/Vegetation_Bgc.cpp:993-995) | same | same | Acts only when the unfloored value is below it. |
| `cnevena` | `c2na`, src/CohortLookup.cpp:331 | Coefficient of $EET/PET$ in the same equation (src/Vegetation_Bgc.cpp:988) | same | same | For a positive ratio, a higher value raises the C:N ratio. Shipped as `0.0` (parameters/cmt_bgcvegetation.txt:29). |
| `labncon` | `labncon`, src/CohortLookup.cpp:332 | Ceiling of the labile pool as a fraction of structural nitrogen (src/Vegetation_Bgc.cpp:722-727) | Uptake into labile nitrogen | `NUPTAKELAB`, `VEGNLAB` | Higher value allows a larger labile pool; acts only in the branch where the surplus exceeds the ceiling. |
| `initvegcl`, `initvegcw`, `initvegcr` | `initvegc[i]`, src/CohortLookup.cpp:333-335 | Initial carbon pools (src/Vegetation_Bgc.cpp:120) | Starting `c[i]` | `VEGC` | Initial condition only, apart from the consistency check with `cpart`. |
| `initvegnl`, `initvegnw`, `initvegnr` | `initvegn[i]`, src/CohortLookup.cpp:336-338 | Initial structural (95 percent) and labile (5 percent) nitrogen (src/Vegetation_Bgc.cpp:122-126) | Starting `strn[i]`, `labn` | `VEGNSTR`, `VEGNLAB` | Initial condition only. |
| `initdeadc`, `initdeadn` | same names, src/CohortLookup.cpp:339-340 | Initial standing dead (src/Vegetation_Bgc.cpp:127-128) | Starting `deadc`, `deadn` | `DEADC`, `DEADN` | Initial condition only. |

## 5. Structural parameters that reach the fluxes: `cmt_dimvegetation.txt`

Read by `CohortLookup::assignVegDimension` (src/CohortLookup.cpp:189-225). Details in [phenology_and_structure.md](phenology_and_structure.md).

| Name in file | Member, read at | Acts at | Most direct quantity | Outputs | Direction |
|---|---|---|---|---|---|
| `kfoliage`, `cov` | same names, src/CohortLookup.cpp:209-210 | $f_{foliage} = 1/(1 + k_{foliage}\,e^{cov\cdot C_{veg}})$, with a running maximum (src/Vegetation.cpp:473, 485-490) | Foliage index, a multiplier of GPP (src/Vegetation_Bgc.cpp:863) and of nitrogen uptake (src/Vegetation_Bgc.cpp:1055) | `INGPP`, `INNUPTAKE` | The unratcheted index decreases as `kfoliage` increases. For `cov` the sign depends on the sign convention chosen; no direction. |
| `sla` | `sla`, src/CohortLookup.cpp:203 | $LAI = sla\cdot C_{leaf}$ in dynamic mode (src/Vegetation.cpp:244); $C^{max}_{leaf} = LAI_{max}/sla$ (src/Vegetation.cpp:368) | LAI; ceiling of leaf carbon | `LAI`, `VEGC` (leaf) | LAI per unit leaf carbon increases; the leaf carbon ceiling decreases. The two effects on LAI at the ceiling cancel. |
| `static_lai[0..11]` | `static_lai[im]`, src/CohortLookup.cpp:222-224 | LAI in static mode (src/Vegetation.cpp:241); the largest value sets $C^{max}_{leaf}$ in both modes (src/Vegetation.cpp:500-509) | LAI; leaf allocation cap `dleafc` (src/Vegetation_Bgc.cpp:230) | `LAI`, `INNPP` and `VEGC` of the leaf | A larger maximum raises the leaf carbon demand. |
| `minleaf`, `aleaf`, `bleaf`, `cleaf` | same names, src/CohortLookup.cpp:205-208 | Leaf phenology index (src/Vegetation.cpp:431-437, 454-458) | `fleaf`, which scales the leaf carbon demand (src/Vegetation_Bgc.cpp:230) | `INNPP`, `VEGC` of the leaf | `minleaf` is the floor of `fleaf`. Others: no direction (the index is normalised by its own history). |
| `klai` | `klai`, src/CohortLookup.cpp:204 | $fpc = 1 - e^{-klai\cdot LAI}$ (src/Vegetation.cpp:264) | Foliage cover, an input to canopy radiation and water (src/Cohort.cpp:563-564) | none in the plant carbon code directly | Cover increases with `klai`; the path to carbon is through evapotranspiration only. |
| `ifperenial` | `ifperenial`, src/CohortLookup.cpp:201 | Selects $f_{foliage}=1$ or the formula (src/Vegetation.cpp:469-474) | Foliage index | `INGPP` | A switch, not a rate. |
| `nonvasculartype` | `nonvascular`, src/CohortLookup.cpp:202 | Selects the nitrogen uptake formula (src/Vegetation_Bgc.cpp:495) and the litterfall total (src/Vegetation_Bgc.cpp:805-809) | Nitrogen uptake; routing of litterfall | `INNUPTAKE`; `LFVC` versus `LFNVC` | A switch. |
| `frprod[0..9]` | `frootfrac[i]`, src/CohortLookup.cpp:216-218 | Root presence per soil layer (src/Vegetation_Bgc.cpp:1034-1039, 1073) | Which layers supply nitrogen and how extraction is split | `INNUPTAKE` | No direction. |
| `m1`, `m2`, `m3`, `m4` | same names, src/CohortLookup.cpp:211-214 | none | none | none | Read but referenced only in comments (src/Vegetation.cpp:475-483). |

## 6. Why the direction on `GPP` and `NPP` is often not unambiguous

The outputs `GPP` and `NPP` are the nitrogen-limited fluxes. With `nfeed` on, they equal the unlimited values only while the reduction factor $r = N_{sup}/N_{req}$ is at least 1 (src/Vegetation_Bgc.cpp:606-612, 656-660). When $r < 1$:

$$NPP_i = NPP^{in}_i\cdot\frac{N_{sup}}{\sum_k NPP^{in}_k / c2n^{even}_k}$$

(src/Vegetation_Bgc.cpp:588, 604, 609, 616). If every $NPP^{in}_k$ is positive and all are multiplied by a common factor, the factor cancels. This is algebra on the cited lines. It means that while nitrogen limits production:

- A parameter that scales unlimited production uniformly, such as `cmax`, changes `INGPP` and `INNPP` but not, in that month, `NPP`.
- `NPP` responds instead to the nitrogen supply (`nmax`, `knuptake`, the labile pool, resorption through `cfall` and `nfall`) and to the C:N ratios (`cnevenb*`).
- `GPP` is rebuilt as $NPP_i + R_{g,i} + R_{m,i}$ (src/Vegetation_Bgc.cpp:624), so it still responds to the maintenance respiration parameters `kra` and `krb`.

With `nfeed` off, `GPP` equals `INGPP` and `NPP` equals `INNPP` (src/Vegetation_Bgc.cpp:735-738), and the directions given for the unlimited fluxes apply to both.

The developers' calibration targets include GPP and NPP both with and without nitrogen limitation, vegetation carbon and nitrogen by compartment (see the shared context of this wiki, which cites `pyddt/src/pyddt/calibration/calibration_targets.py`). The equations above show which parameter each pair responds to most directly: the unlimited pair to `cmax`, the limited pair, while nitrogen limits, to `nmax`.

## 7. How `cfall` and `nfall` act together on nitrogen

From src/Vegetation_Bgc.cpp:483, 546 and 557-568, for a compartment with structural nitrogen $N_{str,i}$:

| Quantity | Value when $nfall_i \le cfall_i$ | Value when $nfall_i > cfall_i$ |
|---|---|---|
| Structural nitrogen leaving the compartment | $cfall_i\,N_{str,i}$ | $cfall_i\,N_{str,i}$ |
| Nitrogen to the soil as litter | $nfall_i\,N_{str,i}$ | $cfall_i\,N_{str,i}$ |
| Nitrogen resorbed to the labile pool | $(cfall_i - nfall_i)\,N_{str,i}$ | 0 |

So `cfall(i)` controls the turnover of both carbon and structural nitrogen of the compartment, and `nfall(i)` controls only what share of that nitrogen is lost to the soil instead of being retained. The derivation is in section 3.2 of [nitrogen_uptake_and_limitation.md](nitrogen_uptake_and_limitation.md).

## 8. Constants in the code that act like parameters

None of these can be changed from a parameter file.

| Constant | Value | Line | Acts on |
|---|---|---|---|
| `bgcpar.dc2n` | 0.000519 | src/Vegetation_Bgc.cpp:57 | CO2 multiplier of the C:N ratio of new production |
| `initco2` argument | 0.0 | src/Cohort.cpp:725 | Reference CO2 of that multiplier |
| Maintenance respiration cap | 0.10 of the pool per month | src/Vegetation_Bgc.cpp:890-892 | `RM` |
| Water scalar coefficients | -10, 2.9, threshold 0.1, 0.1 + 0.9 r | src/Vegetation_Bgc.cpp:900-908 | GPP through `gv` |
| Uptake cap | 0.95 of rooted-layer available nitrogen | src/Vegetation_Bgc.cpp:529-530 | `INNUPTAKE` of vascular PFTs |
| Initial labile share | 0.05 of initial nitrogen | src/Vegetation_Bgc.cpp:122, 126 | Starting `labn` |
| Standing dead decay | one ninth per year, over 108 months | src/Vegetation_Bgc.cpp:287-289 | `DEADC`, woody debris |
| Emergence LAI | 0.001 | src/Vegetation.cpp:247 | Leaf regrowth in dynamic mode |
| Leaf index floor factor | 0.5 of `minleaf` | src/Vegetation.cpp:435-436 | `fleaf` |
| Soil moisture factor exponent | 3 | src/Soil_Bgc.cpp:1145 | Nitrogen uptake through `knmoist` |
| Thaw threshold and five-day rule | 0.10; 5 days | src/Soil_Env.cpp:404; src/EnvData.cpp:625, 642 | GPP through the thaw fraction; growing season |

## 9. Parameters read but not used by any plant equation

| Parameter | Evidence |
|---|---|
| `toptmin` | Read at src/CohortLookup.cpp:311 and copied at src/Vegetation_Bgc.cpp:74; a `git grep` for the name in `src` returns no other line. |
| `m1`, `m2`, `m3`, `m4` | Read at src/CohortLookup.cpp:211-214; referenced only in the commented-out block at src/Vegetation.cpp:475-483. |
| `ifwoody` (in the foliage formula) | Passed at src/Vegetation.cpp:340 and unused in `getFfoliage` (src/Vegetation.cpp:464-493). |
| `ifdeciwoody` (in litterfall) | Referenced in `src/Vegetation_Bgc.cpp` only in the commented-out block at src/Vegetation_Bgc.cpp:260. |
| `cpartl` (in the main allocation branch) | Not referenced between src/Vegetation_Bgc.cpp:424 and 466; used at src/Vegetation_Bgc.cpp:414 and 615. |
