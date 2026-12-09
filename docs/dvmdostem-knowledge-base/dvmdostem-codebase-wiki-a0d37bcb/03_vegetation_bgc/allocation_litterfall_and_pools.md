**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** How NPP is partitioned among leaf, stem and root, how carbon and nitrogen leave the plant as litterfall, the standing dead pools, the names of every vegetation pool and flux in the code, and the order in which they are updated within a monthly time step.
**Last verified:** 2026-11-18

# Allocation, litterfall and the vegetation pools

## 1. The pools a PFT carries

Each plant functional type (PFT) has one `BgcData` object (include/Cohort.h:83). Its vegetation state is the structure `vegstate_bgc` (include/states.h:67-94), held twice: `m_vegs` for the current month and `y_vegs` for the year (include/BgcData.h:30, 46).

| Pool | Code name | Comment in the source | Integrated as |
|---|---|---|---|
| Carbon of leaf, stem, root | `c[I_leaf]`, `c[I_stem]`, `c[I_root]` | include/states.h:69 | `I_VEGC+i` (src/Integrator.cpp:236) |
| Total vegetation carbon | `call` | include/states.h:68 | a sum, not integrated (src/Vegetation_Bgc.cpp:771) |
| Structural nitrogen of leaf, stem, root | `strn[i]` | "part structural-N" (include/states.h:74) | `I_STRN+i` (src/Integrator.cpp:237) |
| Total structural nitrogen | `strnall` | "total structural-N" (include/states.h:73) | a sum (src/Vegetation_Bgc.cpp:774) |
| Labile nitrogen | `labn` | "labile N in vegetation" (include/states.h:72) | `I_LABN` (src/Integrator.cpp:240) |
| Total vegetation nitrogen | `nall` | "total N in vegetation" (include/states.h:71) | `strnall + labn` (src/Vegetation_Bgc.cpp:779) |
| Standing dead carbon and nitrogen | `deadc`, `deadn` | "C in the dead vegetation", "N in the dead vegetation" (include/states.h:79-80) | `I_DEADC`, `I_DEADN` (src/Integrator.cpp:241-242) |
| Standing dead at the time of the fire | `deadc0`, `deadn0` | "Initial value of C in standing dead post-fire" (include/states.h:82-83) | not integrated |
| Nitrogen requirement | `nreq[i]`, `nreqall` | include/states.h:76-77 | diagnostic, written only in `tmp_vegs` (src/Vegetation_Bgc.cpp:595-598) |

The compartment indices are `I_leaf = 0`, `I_stem = 1`, `I_root = 2` (include/cohortconst.h:9). The parameter files label the same three compartments with different suffixes: `(0)`, `(1)`, `(2)` in `cmt_calparbgc.txt` (parameters/cmt_calparbgc.txt:9-11) and `l`, `w`, `r` in `cmt_bgcvegetation.txt` (parameters/cmt_bgcvegetation.txt:17-19). "Stem" in the code and "w" (wood) in that file are the same compartment (src/CohortLookup.cpp:320).

There is no separate carbon storage or reserve pool: the only labile pool is nitrogen. Units of the pools are not stated in `include/states.h`; the GPP that feeds them is described as "gC/m2/m" (src/Vegetation_Bgc.cpp:856).

### 1.1 Initial values

On a cold start `initializeState` sets `c[i]` from `initvegc[i]`, `strn[i]` to 95 percent of `initvegn[i]`, `labn` to 5 percent of the summed `initvegn`, and `deadc`, `deadn` from `initdeadc`, `initdeadn` (src/Vegetation_Bgc.cpp:119-128). These are read as `initvegcl`, `initvegcw`, `initvegcr`, `initvegnl`, `initvegnw`, `initvegnr`, `initdeadc` and `initdeadn` from `cmt_bgcvegetation.txt` (src/CohortLookup.cpp:333-340). On a restart the pools come from the restart data instead (src/Vegetation_Bgc.cpp:147-156).

In both routines the structural total `strnall` and the vegetation total `nall` are formed only when `nfeed` is true (src/Vegetation_Bgc.cpp:136-143, 164-171).

## 2. Partition of NPP among leaf, stem and root

### 2.1 The parameter

`bgcpar.cpart[i]` is "biomass partioning" of new production (include/parameters.h:97-98). It is read as `cpartl`, `cpartw`, `cpartr` (src/CohortLookup.cpp:319-321) and copied at src/Vegetation_Bgc.cpp:83-85.

The reader enforces two conditions at start-up and aborts the run if either fails (src/CohortLookup.cpp:406-408):

- The three values of a PFT sum to one, or to zero for an absent PFT (src/CohortLookup.cpp:374-379).
- Each `cpart[i]` times the summed `initvegc` matches `initvegc[i]` to within 0.1 percent of the sum (src/CohortLookup.cpp:384-391). The comment explains the intent: "the cpart values should be ... the fractional make up of the components" of the initial vegetation carbon (src/CohortLookup.cpp:346-352).

The second condition couples the allocation fractions to the initial pools: changing `cpart` alone, without a matching change of `initvegc*`, stops the model.

### 2.2 How `cpart` is used when GPP covers maintenance respiration

`cpart` is not applied to the whole of NPP. Leaves are served first, up to a demand, and only the remainder is split by `cpart` between stem and root (src/Vegetation_Bgc.cpp:424-459). The equations are in section 4.1 of [gpp_npp_and_respiration.md](gpp_npp_and_respiration.md); in summary, with $A$ the carbon left after maintenance respiration and $f_{rg}$ the growth respiration parameter:

$$NPP_{leaf} = \min\left(\Delta C_{leaf},\ \frac{A}{1+f_{rg}}\right)$$

(src/Vegetation_Bgc.cpp:431), and for stem and root

$$NPP_j = \frac{A - (1+f_{rg})\,NPP_{leaf}}{1+f_{rg}}\cdot\frac{cpart_j}{cpart_{stem}+cpart_{root}}$$

(src/Vegetation_Bgc.cpp:436-457).

Two consequences:

- `cpart[I_leaf]` does not appear in this branch at all. The leaf share is set by the demand $\Delta C_{leaf}$, not by `cpartl`. `cpartl` matters here only through the constraint that the three sum to one.
- Only the ratio of `cpartw` to `cpartr` matters for stem and root.

### 2.3 The leaf carbon demand `dleafc`

`prepareIntegration` computes (src/Vegetation_Bgc.cpp:230-234):

$$\Delta C_{leaf} = \max\left(0,\ C^{max}_{leaf}\cdot f_{leaf} - C_{leaf}\right)$$

| Symbol | Code name | Source |
|---|---|---|
| $C^{max}_{leaf}$ | `cd->m_vegd.maxleafc[ipft]` | "max. leaf C limited by plant state itself" (include/diagnostics.h:26). Set in January as the largest of the twelve `static_lai` values times `ffoliage`, divided by the specific leaf area `sla` (src/Vegetation.cpp:362-368, 496-511). |
| $f_{leaf}$ | `cd->m_vegd.fleaf[ipft]` | The leaf phenology index (src/Vegetation.cpp:353-359). |
| $C_{leaf}$ | `bd->m_vegs.c[I_leaf]` | Leaf carbon at the start of the month. |

The demand is computed once per month from the start-of-month leaf carbon. It is not refreshed from the trial state at each derivative evaluation, unlike the pools used for respiration and litterfall (src/Vegetation_Bgc.cpp:233 against 385-386, 483).

Because $C^{max}_{leaf}$ is derived from the `static_lai` table even when LAI itself is computed from leaf carbon, the static LAI values cap leaf growth in a dynamic-LAI run. See [phenology_and_structure.md](phenology_and_structure.md).

### 2.4 How `cpart` is used when maintenance respiration exceeds GPP

In this branch every compartment that has carbon receives its `cpart` share of GPP and pays its own maintenance respiration (src/Vegetation_Bgc.cpp:412-422):

$$NPP^{in}_i = GPP\cdot\frac{cpart_i}{\sum_k cpart_k} - R_{m,i}$$

Here all three `cpart` values are used, including the leaf's, and the leaf demand is not consulted.

### 2.5 PFTs with no stem or root

When `cpart` of stem and root sum to zero, the code comment identifies the PFT as "a moss or lichen" and all remaining carbon goes to the leaf compartment (src/Vegetation_Bgc.cpp:460-465). A non-vascular PFT is thus represented by a single compartment stored in the leaf slot.

### 2.6 `cpart` under nitrogen limitation

`deltanfeed` uses `cpart[i] > 0` as the test for whether a compartment exists: only such compartments receive NPP, nitrogen mobilisation or structural uptake (src/Vegetation_Bgc.cpp:615, 636, 673, 686). The fractions themselves are not used again there; the limited NPP of a compartment is the unlimited one times the common reduction factor (src/Vegetation_Bgc.cpp:616).

## 3. Litterfall

### 3.1 Carbon

At the end of `delta`, for each compartment (src/Vegetation_Bgc.cpp:481-487):

$$L_{C,i} = \begin{cases} \max\left(0,\ cfall_i\cdot C_i\right) & cfall_i > 0 \\ 0 & \text{otherwise} \end{cases}$$

`calpar.cfall[i]` is read as `cfall(0)`, `cfall(1)`, `cfall(2)` from `cmt_calparbgc.txt` (src/CohortLookup.cpp:168-170) and copied at src/Vegetation_Bgc.cpp:101. $C_i$ is the trial state `tmp_vegs.c[i]`.

`cfall[i]` is therefore a first-order turnover rate per monthly time step: the fraction of the compartment's carbon that falls each month. There is no seasonal modulation in the active code. A comment dated February 2015 records that an earlier scheme, which varied litterfall by plant type and season, was disabled: "For now, simplifying model so that litterfall == cfall * vegc ... No values should exceed 0.083" (src/Vegetation_Bgc.cpp:252-256). The value 0.083 is given there as "= 1 per year". The code does not enforce this limit.

### 3.2 Nitrogen

Nitrogen litterfall is computed in `deltanfeed`, only when `nfeed` is on (src/Vegetation_Bgc.cpp:540-550):

$$L_{N,i} = \max\left(0,\ nfall_i\cdot N_{str,i}\right)\quad\text{if } nfall_i > 0,\ \text{else } 0$$

and is then capped at the nitrogen content of the carbon litterfall at the compartment's current C:N ratio, the difference being resorbed into the labile pool (src/Vegetation_Bgc.cpp:554-576). The details and their consequences for `nfall` are in section 3 of [nitrogen_uptake_and_limitation.md](nitrogen_uptake_and_limitation.md). `calpar.nfall[i]` is read as `nfall(0)`, `nfall(1)`, `nfall(2)` (src/CohortLookup.cpp:171-173).

### 3.3 Vascular litterfall versus moss and lichen death

`afterIntegration` routes the same per-compartment flux to one of two totals according to the PFT's `nonvascular` flag (src/Vegetation_Bgc.cpp:805-816):

| PFT type | Carbon total | Nitrogen total |
|---|---|---|
| `nonvascular == 0` | `ltrfalcall` | `ltrfalnall` |
| `nonvascular > 0` | `mossdeathc` | `mossdeathn` |

The flux structure names them "excluding moss/lichen mortality" and "moss/lichen mortality" (include/fluxes.h:139-140, 145-146). The community total keeps the two apart in the same way (src/Cohort.cpp:1270-1274, 1292-1301).

### 3.4 Where litterfall goes

The soil routine reads the community totals at the start of its own monthly step: root litterfall `ltrfalc[I_root]` is treated as below-ground input and distributed over layers, and the rest of `ltrfalcall` as above-ground input, together with `mossdeathc` (src/Soil_Bgc.cpp:116-146). The soil side is documented in another topic.

## 4. Standing dead material

Standing dead carbon and nitrogen are created by fire: `WildFire` sets both `deadc0` and `deadc` of a PFT to a fraction `r_dead2ag_cn` of its leaf plus stem carbon (src/WildFire.cpp:348, 418, 424), and likewise for nitrogen (src/WildFire.cpp:349, 419, 425).

`prepareIntegration` moves it to woody debris at a constant rate (src/Vegetation_Bgc.cpp:285-318). While fewer than 108 months have passed since the disturbance (`cd->mthsdist < 108`) and `deadc0 > 0`:

$$D_C = \frac{deadc0}{9\times 12}$$

per month (src/Vegetation_Bgc.cpp:289), limited to what remains in `deadc` (src/Vegetation_Bgc.cpp:291-297). The flux is stored in `bd->m_v2soi.d2wdebrisc`, described as "dead standing C to ground debris" (include/fluxes.h:138). Nitrogen follows the same rule from `deadn0` when `nfeed` is on (src/Vegetation_Bgc.cpp:299-310). From month 108 on, `deadc` (and `deadn` when `nfeed` is on) is set to zero (src/Vegetation_Bgc.cpp:312-318).

The pool is decremented directly in `prepareIntegration`, before the integrator runs. The fluxes are summed over PFTs (src/Cohort.cpp:1256-1257) and picked up by the soil routine (src/Soil_Bgc.cpp:208-212), which adds them to woody debris (src/Soil_Bgc.cpp:814, 1031).

## 5. Rates of change of the pools

`deltastate` (src/Vegetation_Bgc.cpp:743-762) assembles the derivatives from the fluxes of `delta` and `deltanfeed`:

$$\frac{dC_i}{dt} = NPP_i - L_{C,i}$$

(src/Vegetation_Bgc.cpp:747), and, when `nfeed` is on,

$$\frac{dN_{str,i}}{dt} = N^{s}_{up,i} + N_{mob,i} - L_{N,i} - N_{res,i}$$

(src/Vegetation_Bgc.cpp:755-756),

$$\frac{dN_{lab}}{dt} = N^{l}_{up} + \sum_i\left(N_{res,i} - N_{mob,i}\right)$$

(src/Vegetation_Bgc.cpp:752, 759).

The NPP in the carbon equation is the nitrogen-limited `del_a2v.npp[i]`. Maintenance and growth respiration do not appear because NPP is already net of both.

| Symbol | Code name (in `del_` structures) | Meaning |
|---|---|---|
| $NPP_i$ | `del_a2v.npp[i]` | NPP after nitrogen limitation |
| $L_{C,i}$, $L_{N,i}$ | `del_v2soi.ltrfalc[i]`, `del_v2soi.ltrfaln[i]` | litterfall carbon and nitrogen |
| $N^{s}_{up,i}$ | `del_soi2v.snuptake[i]` | uptake from soil into structural nitrogen |
| $N^{l}_{up}$ | `del_soi2v.lnuptake` | uptake from soil into labile nitrogen |
| $N_{mob,i}$ | `del_v2v.nmobil[i]` | "N allocation from labile-N pool to tissue pool when needed" (include/fluxes.h:186) |
| $N_{res,i}$ | `del_v2v.nresorb[i]` | "N resorbation into labile-N pool when litter-falling" (include/fluxes.h:189) |

## 6. Order of updates within one monthly time step

The sequence for the whole cohort, with the lines that establish it:

| Step | What happens | Line |
|---|---|---|
| 1 | Environmental module: daily water and energy balance, accumulated to monthly `eet`, `pet`, air temperature, PAR, thaw fraction, transpiration. | src/Cohort.cpp:377-383 |
| 2 | Structure: phenology (`ffoliage`, `fleaf`, and in January `maxleafc`), then LAI, foliage cover, vegetation cover, root fractions. These read the pools left by the previous month. | src/Cohort.cpp:392, 868-874 |
| 3 | Per PFT, `prepareIntegration`: scalars `gv`, `ftemp`, `raq10`; leaf demand `dleafc`; standing dead moved towards debris (pool changed directly); pools copied to `tmp_vegs`. | src/Cohort.cpp:719; src/Vegetation_Bgc.cpp:175-347 |
| 4 | Per PFT, integration. The pools are copied into the state vector (src/Integrator.cpp:204), and at each derivative evaluation: `delta` (GPP, respiration, unlimited NPP, carbon litterfall), `deltanfeed` (nitrogen uptake, nitrogen litterfall, resorption, limited GPP and NPP, nitrogen distribution), `deltastate` (derivatives). | src/Cohort.cpp:720; src/Integrator.cpp:517-520 |
| 5 | Per PFT, the integrated pools and the month's accumulated fluxes are copied back to `bd->m_vegs` and the monthly flux structures. A negative labile nitrogen is reset to 0.001 at the expense of leaf structural nitrogen. | src/Integrator.cpp:208-209, 438-452, 474-491 |
| 6 | Per PFT, `afterIntegration`: totals over compartments; litterfall routed to vascular or moss totals; nitrogen extraction per soil layer. | src/Cohort.cpp:721; src/Vegetation_Bgc.cpp:765-836 |
| 7 | Per PFT, `veg_endOfMonth`: NaN guard on compartment carbon, December copy of pools to yearly, monthly fluxes added to yearly sums. | src/Cohort.cpp:722; src/BgcData.cpp:64-148 |
| 8 | Per PFT, in December only: C:N ratios of new production recomputed. | src/Cohort.cpp:724-725 |
| 9 | PFT values summed to the community total `bdall`, then its own `veg_endOfMonth`. | src/Cohort.cpp:732-733 |
| 10 | Soil carbon and nitrogen integrated, reading the litterfall, moss death, dead-to-debris flux and nitrogen extraction just computed. | src/Cohort.cpp:742-746 |
| 11 | Disturbance (fire), if the module is on. | src/Cohort.cpp:403-405 |

Three points about this order matter for interpreting the pools:

- **All pools of a PFT are advanced together.** The three carbon pools, three structural nitrogen pools, labile nitrogen and the two dead pools are components of one state vector integrated in one call (src/Integrator.cpp:234-243). There is no fixed sub-order such as "allocate, then shed litter"; within the month NPP and litterfall act simultaneously on the trial state.
- **Vegetation is integrated before soil.** Plant nitrogen uptake in month $m$ reads the soil available nitrogen left by month $m-1$ (src/Vegetation_Bgc.cpp:526, 1038), and the soil sees this month's litterfall and extraction in the same month.
- **PFTs are processed one after another against the same soil.** The loop at src/Cohort.cpp:717-730 runs each PFT's uptake against the soil state before any extraction is subtracted, since the soil is only updated at step 10.

## 7. Yearly values

`BgcData::veg_endOfMonth` treats pools and fluxes differently. The yearly pools `y_vegs.c[]`, `strn[]`, `labn`, `strnall`, `call`, `nall`, `deadc`, `deadn` are the December values, copied when `currmind==11` (src/BgcData.cpp:74-88); the comment says "annual values of the pools are meaningful only at the end of the year" (src/BgcData.cpp:91-92). In the other eleven months they hold the zero written by `veg_beginOfYear` (src/BgcData.cpp:152-174). The yearly fluxes are sums of the twelve monthly values (src/BgcData.cpp:114-147).

## 8. Output variables for pools and litterfall

| Output | Model variable | Line |
|---|---|---|
| `VEGC` | `bd[ip].m_vegs.c[ipp]` (by PFT and compartment); `bd[ip].m_vegs.call` (by PFT); `bdall->m_vegs.call` (total) | src/Runner.cpp:6223-6224, 6254-6255, 6313-6322 |
| `VEGNSTR` | `bd[ip].m_vegs.strn[ipp]`; `bd[ip].m_vegs.strnall` | src/Runner.cpp:6409-6410, 6430-6431 |
| `VEGNLAB` | `bdall->m_vegs.labn` | src/Runner.cpp:6381-6385 |
| `VEGNTOT` | `bdall->m_vegs.nall` | src/Runner.cpp:6347-6356 |
| `DEADC`, `DEADN` | `bdall->m_vegs.deadc`, `bdall->m_vegs.deadn` | src/Runner.cpp:1614-1623, 1645-1649 |
| `LFVC` | `bd[ip].m_v2soi.ltrfalc[ipp]`, `ltrfalcall`, for PFTs with `nonvascular == 0` | src/Runner.cpp:3034-3037, 3066-3068 |
| `LFVN` | `bd[ip].m_v2soi.ltrfaln[ipp]`, `ltrfalnall`, for PFTs with `nonvascular == 0` | src/Runner.cpp:3171-3174, 3193-3195 |
| `LFNVC`, `LFNVN` | `bdall->m_v2soi.mossdeathc`, `bdall->m_v2soi.mossdeathn` | src/Runner.cpp:2968-2977, 2999-3008 |
| `NPP`, `INNPP` | `bd[ip].m_a2v.npp[ipp]`, `bd[ip].m_a2v.innpp[ipp]` and their totals | src/Runner.cpp:3577-3578, 2590-2591 |

For each of these the yearly file is written from the `y_` counterpart on the following line of `src/Runner.cpp`.

## 9. Notes on the source

1. **`del_vegs.deadc` is set from a member that is never assigned.** `deltastate` writes `del_vegs.deadc = d2wdebrisc` and `del_vegs.deadn = d2wdebrisn` (src/Vegetation_Bgc.cpp:744, 751). These are the class's private members (include/Vegetation_Bgc.h:76-77). Every other use of the name in the file is the differently located `bd->m_v2soi.d2wdebrisc` (src/Vegetation_Bgc.cpp:289-307), and the constructor does not initialise the private members (src/Vegetation_Bgc.cpp:56-62). The integrator adds this derivative to the dead pools (src/Integrator.cpp:581-582), on top of the direct decrement in `prepareIntegration`. The source gives the private members no value; what they contain is whatever the object's memory held. Note also the sign: a transfer out of the dead pool would be a negative derivative.
2. **The dead-to-debris flux is not reset when it stops applying.** `bd->m_v2soi.d2wdebrisc` is assigned only inside `if(bd->m_vegs.deadc0 > 0)` within the first 108 months (src/Vegetation_Bgc.cpp:287-289). In the branch from month 108 on, the pool is zeroed but the flux member is left as it was (src/Vegetation_Bgc.cpp:312-318). A `git grep` for `d2wdebris` over `src` finds no other assignment to the per-PFT member, while the community sum and the soil routine read it every month (src/Cohort.cpp:1256; src/Soil_Bgc.cpp:208). Whether this adds carbon to woody debris after month 108 was not traced beyond these lines.
3. **`cpartl` has no role in the main allocation branch** (section 2.2). The comment on `dleafc` describes it as "the default C allocation (from parameter files) to leaves affected by drought" (src/Vegetation_Bgc.cpp:429-430); in the code it is derived from `static_lai`, `sla`, `ffoliage` and `fleaf`, not from `cpart`.
4. **The comment says litterfall rates should not exceed 0.083; the shipped file does.** The first block of `parameters/cmt_calparbgc.txt` has `cfall(0)` of `0.110` and `cfall(2)` of `0.128` for PFT3 (parameters/cmt_calparbgc.txt:9, 11). That block is labelled "##THESE ARE JUNK VALUES###" (parameters/cmt_calparbgc.txt:4). No check exists in the code.
5. **`fltrfall` is dead.** The seasonal litterfall fraction is declared (include/Vegetation_Bgc.h:74), set only inside the commented-out block (src/Vegetation_Bgc.cpp:278-282), and referenced only in a commented-out line (src/Vegetation_Bgc.cpp:544-545). The ten-year mean of growing degree-days `prvttime` is still computed every month for it (src/Vegetation_Bgc.cpp:239-250) and is used by no active line.
6. **The type flags that the disabled litterfall scheme used are otherwise unused in this file.** `ifdeciwoody` appears in `src/Vegetation_Bgc.cpp` only inside the commented block (src/Vegetation_Bgc.cpp:260).
7. **The community total is an unweighted sum.** The comment above `getBd4allveg_monthly` says "integrating (vegfrac weighted) 'veg' portion" (src/Cohort.cpp:1207); the body adds each PFT's values with no factor (src/Cohort.cpp:1259-1290). This is consistent with the per-ground-area convention of `Vegetation_Bgc` (src/Vegetation_Bgc.cpp:44-45), and inconsistent with the comment.
8. **Hard-coded constants:** the nine-year, 108-month period of standing dead decay (src/Vegetation_Bgc.cpp:287, 289); the 95/5 split of initial nitrogen (src/Vegetation_Bgc.cpp:122, 126); the 0.1 percent tolerance of the `cpart` check (src/CohortLookup.cpp:388).
