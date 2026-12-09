**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** How `src/Vegetation_Bgc.cpp` computes gross primary production, maintenance respiration, growth respiration and net primary production, the two versions of GPP and NPP it carries, and what the `nfeed` and `avlnflg` switches select.
**Last verified:** 2026-11-18

# GPP, NPP and plant respiration

Every equation on this page is computed for one plant functional type (PFT) at a time, per unit of ground, with no scaling by foliage projective cover (src/Vegetation_Bgc.cpp:36-38, 44-45). The time step of the driver is one month (src/Cohort.cpp:719-722).

## 1. The order of the calculation

`Vegetation_Bgc::prepareIntegration` (src/Vegetation_Bgc.cpp:175) computes the three scalars that do not depend on the pools: the water scalar `gv`, the GPP temperature scalar `ftemp` and the respiration temperature factor `raq10`. `Vegetation_Bgc::delta` (src/Vegetation_Bgc.cpp:350) then computes, in this order:

1. GPP without nitrogen limitation, `gpp_all` (src/Vegetation_Bgc.cpp:373-374).
2. Maintenance respiration of each compartment, `del_v2a.rm[i]` (src/Vegetation_Bgc.cpp:382-391).
3. NPP without nitrogen limitation, `del_a2v.innpp[i]`, and growth respiration, `del_v2a.rg[i]`, by one of two branches depending on whether GPP covers maintenance respiration (src/Vegetation_Bgc.cpp:398-466).
4. GPP per compartment without nitrogen limitation, `del_a2v.ingpp[i]`, reconstructed from the three terms above (src/Vegetation_Bgc.cpp:476-478).
5. Carbon litterfall (src/Vegetation_Bgc.cpp:481-487), documented in [allocation_litterfall_and_pools.md](allocation_litterfall_and_pools.md).

`Vegetation_Bgc::deltanfeed` (src/Vegetation_Bgc.cpp:491) then produces the nitrogen-limited `del_a2v.gpp[i]` and `del_a2v.npp[i]`.

## 2. Gross primary production

### 2.1 The equation

`getGPP` (src/Vegetation_Bgc.cpp:843-877) computes

$$c_i = \mathrm{CO_2}\cdot g_v$$

(src/Vegetation_Bgc.cpp:859),

$$f_{PAR} = \frac{PAR}{k_i + PAR}$$

(src/Vegetation_Bgc.cpp:861), and

$$GPP = c_{max}\cdot f_{foliage}\cdot\frac{c_i}{k_c + c_i}\cdot f_{PAR}\cdot f_{temp}\cdot f_{thaw}$$

(src/Vegetation_Bgc.cpp:863-866), with a floor at zero (src/Vegetation_Bgc.cpp:868-870).

| Symbol | Code name | Source |
|---|---|---|
| $c_{max}$ | `calpar.cmax` | Read as `cmax` from `cmt_calparbgc.txt` (src/CohortLookup.cpp:166), copied at src/Vegetation_Bgc.cpp:97. |
| $k_c$ | `bgcpar.kc` | Read as `kc` from `cmt_bgcvegetation.txt` (src/CohortLookup.cpp:308), copied at src/Vegetation_Bgc.cpp:71. |
| $k_i$ | `bgcpar.ki` | Read as `ki` (src/CohortLookup.cpp:309), copied at src/Vegetation_Bgc.cpp:72. |
| $\mathrm{CO_2}$ | `ed->m_atms.co2` | Monthly mean atmospheric CO2 (src/Vegetation_Bgc.cpp:365; src/EnvData.cpp:365). |
| $PAR$ | `ed->m_a2l.par` | Monthly mean of the daily driving PAR (src/Vegetation_Bgc.cpp:366; src/EnvData.cpp:372, 867). |
| $g_v$ | `bd->m_vegd.gv` | Water scalar, section 2.3. |
| $f_{foliage}$ | `cd->m_vegd.ffoliage[ipft]` | Foliage index, section 2.5 (src/Vegetation_Bgc.cpp:371). |
| $f_{temp}$ | `bd->m_vegd.ftemp` | Temperature scalar, section 2.4. |
| $f_{thaw}$ | `ed->m_soid.rtdpthawpct` | Fraction of the month with a thawed root zone, section 2.6 (src/Vegetation_Bgc.cpp:860). |

### 2.2 Units

The comment block in `getGPP` gives: `par` "photosynthetically active radiation in J/m2/s", `co2` "should be ppm", `gpp` "should be gC/m2/m", and `calpar.cmax` "g/m2/month" (src/Vegetation_Bgc.cpp:846-857). The wording "should be" is the source's own. Units of `kc` and `ki` are not stated in the source; from the equation `kc` has the unit of `co2` and `ki` the unit of `par`.

### 2.3 The water scalar `gv`

`getGV` (src/Vegetation_Bgc.cpp:897-916) takes the monthly actual evapotranspiration `eet` and potential evapotranspiration `pet` of this PFT (src/Vegetation_Bgc.cpp:179-186). With $r = EET/PET$:

$$g_v = \begin{cases} \max(0,\; -10\,r^2 + 2.9\,r) & r \le 0.1 \\ 0.1 + 0.9\,r & r > 0.1 \end{cases}$$

(src/Vegetation_Bgc.cpp:900-909), capped at 1 (src/Vegetation_Bgc.cpp:911-913). A `pet` of zero or less is replaced by 0.0001 before the call (src/Vegetation_Bgc.cpp:181-183).

`eet` and `pet` are the sums of canopy evaporation, canopy sublimation, transpiration, snow sublimation and soil evaporation, actual and potential respectively (src/Cohort.cpp:1163-1169), accumulated from days to the month (src/EnvData.cpp:386-387). This is the route by which the canopy water balance of `src/Vegetation_Env.cpp` reaches the carbon code: transpiration `d_v2a.tran` and its potential counterpart `d_v2a.tran_pet` are computed in `Vegetation_Env::updateWaterBalance` (src/Vegetation_Env.cpp:83, 159, 178, 185, 190).

Water therefore acts on GPP through the CO2 term: `gv` scales the CO2 concentration into `ci`, which then saturates through `kc` (src/Vegetation_Bgc.cpp:859, 863). It is not an independent multiplier.

### 2.4 The temperature scalar `ftemp`

`getTempFactor4GPP` (src/Vegetation_Bgc.cpp:918-949) takes the monthly air temperature $T$ (`ed->m_atms.ta`) and an optimum temperature $T_{opt}$ (`prvtopt`):

$$f_{temp} = \begin{cases} 0 & T \le T_{min}\ \text{or}\ T \ge T_{max} \\ 1 & T_{opt} \le T \le T_{optmax} \\ \dfrac{(T-T_{min})(T-T_{max})}{(T-T_{min})(T-T_{max}) - (T-T_{opt})^2} & T_{min} < T < T_{opt} \\ \dfrac{(T-T_{min})(T-T_{max})}{(T-T_{min})(T-T_{max}) - (T-T_{optmax})^2} & \text{otherwise} \end{cases}$$

(src/Vegetation_Bgc.cpp:932-947).

$T_{min}$, $T_{optmax}$ and $T_{max}$ are `bgcpar.tmin`, `bgcpar.toptmax` and `bgcpar.tmax`, read as `tmin`, `toptmax` and `tmax` from `cmt_bgcvegetation.txt` (src/CohortLookup.cpp:310, 312, 313) and copied at src/Vegetation_Bgc.cpp:73, 75, 76.

$T_{opt}$ is not a parameter. It is the mean of up to ten previous yearly values held in the queue `cd->toptque[ipft]` (src/Vegetation_Bgc.cpp:206-212). When the queue is empty, which is the case in the first simulated year, it is $(T_{min}+T_{max})/2$ (src/Vegetation_Bgc.cpp:213-215). The yearly value pushed into the queue is the air temperature of the month in which the unnormalised leaf index was largest (src/Vegetation.cpp:374-389; src/CohortData.cpp:242-247); see [phenology_and_structure.md](phenology_and_structure.md).

### 2.5 Foliage and phenology

Two indices are read at the top of `delta`: `fleaf` (src/Vegetation_Bgc.cpp:369) and `ffoliage` (src/Vegetation_Bgc.cpp:371). Both are passed to `getGPP` (src/Vegetation_Bgc.cpp:373-374), but only `foliage` is used in the equation (src/Vegetation_Bgc.cpp:863). The argument `leaf` appears only in commented-out lines (src/Vegetation_Bgc.cpp:872-874).

`fleaf` nevertheless affects the carbon balance through allocation: it sets the leaf carbon demand `dleafc` (src/Vegetation_Bgc.cpp:230-234), which caps how much NPP goes to leaves (src/Vegetation_Bgc.cpp:431).

There is no LAI term and no foliage-cover term in the GPP equation. Canopy size enters only through `ffoliage`, which is a function of total vegetation carbon (src/Vegetation.cpp:340-342, 473).

### 2.6 The thaw fraction

`ed->m_soid.rtdpthawpct` is the monthly mean of a daily flag that is 1 when the mean temperature of the top root zone is at least 0.10 and 0 otherwise (src/Soil_Env.cpp:403-408; src/EnvData.cpp:669). The comment at the accumulation line calls it "growing days percentage of a month, used in monthly GPP function" (src/EnvData.cpp:669).

### 2.7 Which GPP this is

The value returned by `getGPP` is stored in a local variable named `gpp_all` and commented "GPP without N limitation" (src/Vegetation_Bgc.cpp:372-374). It is not written to any output directly; it is distributed over compartments as `ingpp[]` in step 4 of section 1.

## 3. Maintenance respiration

### 3.1 The equations

For each compartment $i$ with carbon $C_i > 0$ (src/Vegetation_Bgc.cpp:383-391):

$$k_{r,i} = \exp\left(k_{ra}\,C_i + k_{rb,i}\right)$$

(`getKr`, src/Vegetation_Bgc.cpp:957), and

$$R_{m,i} = \min\left(0.10\,C_i,\ \max\left(0,\ k_{r,i}\,C_i\,f_{raq10}\right)\right)$$

(`getRm`, src/Vegetation_Bgc.cpp:883-892). A compartment with $C_i \le 0$ has $R_{m,i} = 0$ (src/Vegetation_Bgc.cpp:387-389).

The temperature factor is

$$Q_{10} = a_0 + a_1 T + a_2 T^2 + a_3 T^3, \qquad f_{raq10} = Q_{10}^{\,T/10}$$

(`getRaq10`, src/Vegetation_Bgc.cpp:968-970), with $T$ the monthly air temperature (src/Vegetation_Bgc.cpp:221).

| Symbol | Code name | Source |
|---|---|---|
| $k_{ra}$ | `calpar.kra` | Read as `kra` from `cmt_calparbgc.txt` (src/CohortLookup.cpp:174), copied at src/Vegetation_Bgc.cpp:105. One value per PFT, shared by the three compartments. |
| $k_{rb,i}$ | `calpar.krb[i]` | Read as `krb(0)`, `krb(1)`, `krb(2)` for leaf, stem and root (src/CohortLookup.cpp:175-177), copied at src/Vegetation_Bgc.cpp:107-109. |
| $a_0..a_3$ | `bgcpar.raq10a0..raq10a3` | Read as `raq10a0` to `raq10a3` from `cmt_bgcvegetation.txt` (src/CohortLookup.cpp:314-317), copied at src/Vegetation_Bgc.cpp:77-80. |
| $C_i$ | `tmp_vegs.c[i]` | The trial state of the integrator (src/Vegetation_Bgc.cpp:385-386; src/Integrator.cpp:550). |

### 3.2 What sign the parameters must have

The code places no restriction on the sign of `kra` or `krb[]`: `getKr` evaluates the exponential of whatever it is given (src/Vegetation_Bgc.cpp:955-957), and no check on these values was found in `src/CohortLookup.cpp` (the only consistency check in the vegetation reader is on `cpart` and `initvegc`, src/CohortLookup.cpp:374-391).

What the equation implies is therefore the only constraint:

- $k_{r,i}$ is a fraction of the compartment's carbon respired per month at $f_{raq10}=1$. For it to be below 1, the exponent $k_{ra}C_i + k_{rb,i}$ must be negative. With $k_{ra}C_i$ small, this requires **`krb[i]` negative**. A `krb[i]` of zero gives $k_r = e^{k_{ra}C_i}$, close to 1 for small $k_{ra}C_i$.
- A **negative `kra`** makes $k_{r,i}$ fall as the compartment's carbon rises; a positive `kra` makes it rise without bound.
- Whatever the parameters, $R_{m,i}$ cannot exceed 10 percent of the compartment's carbon per month (src/Vegetation_Bgc.cpp:890-892). When the product $k_{r,i}\,f_{raq10}$ exceeds 0.10 the cap is active and `kra` and `krb[i]` have no effect on $R_{m,i}$.

The shipped parameter file agrees with this reading: in the first block of `parameters/cmt_calparbgc.txt`, `kra` is `-8.06e-05` for every PFT (parameters/cmt_calparbgc.txt:15) and the `krb` values of the compartments that exist are negative, for example `-3.50`, `-8.20`, `-10.2` for PFT0 (parameters/cmt_calparbgc.txt:16-18). The same lines hold `0.0` for compartments a PFT does not have; because $R_{m,i}$ is computed only for $C_i > 0$, those zeros are not evaluated as long as the compartment stays empty.

### 3.3 Direction of the effect

From $\partial k_{r,i}/\partial k_{rb,i} = k_{r,i} > 0$ and $\partial k_{r,i}/\partial k_{ra} = C_i\,k_{r,i} > 0$ (src/Vegetation_Bgc.cpp:957): raising `krb[i]` towards zero, or raising `kra` towards zero, increases maintenance respiration of that compartment until the 10 percent cap is reached. `krb[i]` acts on one compartment; `kra` acts on all three, most strongly on the one with the most carbon.

### 3.4 The stored diagnostic

`bd->m_vegd.kr[i]` is written only when $C_i > 0$ (src/Vegetation_Bgc.cpp:384-385), and its yearly value is the mean of the twelve monthly values (src/BgcData.cpp:106-108).

## 4. Growth respiration and NPP before nitrogen limitation

The carbon available after maintenance respiration is

$$C_{avail} = GPP - \sum_i R_{m,i}$$

(src/Vegetation_Bgc.cpp:395). The growth respiration parameter is `calpar.frg`, read as `frg` from `cmt_calparbgc.txt` (src/CohortLookup.cpp:178) and copied at src/Vegetation_Bgc.cpp:111. In every branch growth respiration is `frg` times the NPP of the compartment, so that a compartment receiving a carbon amount $A$ splits it as

$$NPP_i = \frac{A}{1 + f_{rg}}, \qquad R_{g,i} = f_{rg}\,NPP_i = \frac{f_{rg}}{1+f_{rg}}\,A$$

(src/Vegetation_Bgc.cpp:416-417, 431-432, 456-457).

### 4.1 Branch A: GPP covers maintenance respiration

Taken when $\sum_i R_{m,i} \le GPP$ (the `else` at src/Vegetation_Bgc.cpp:424).

Leaves are served first:

$$NPP^{in}_{leaf} = \min\left(\Delta C_{leaf},\ \frac{C_{avail}}{1+f_{rg}}\right), \qquad R_{g,leaf} = f_{rg}\,NPP^{in}_{leaf}$$

(src/Vegetation_Bgc.cpp:431-432), where $\Delta C_{leaf}$ is `dleafc`, the leaf carbon demand of the month (src/Vegetation_Bgc.cpp:230-234).

The remainder,

$$C'_{avail} = GPP - \sum_i R_{m,i} - \left(NPP^{in}_{leaf} + R_{g,leaf}\right)$$

(src/Vegetation_Bgc.cpp:436, 441), goes to stem and root in proportion to their `cpart`:

$$NPP^{in}_{j} = \frac{C'_{avail}}{1+f_{rg}}\cdot\frac{cpart_j}{cpart_{stem}+cpart_{root}}, \qquad R_{g,j} = f_{rg}\,NPP^{in}_{j}, \qquad j \in \{stem, root\}$$

(src/Vegetation_Bgc.cpp:445-459), applied only when $C'_{avail} > 0$ (src/Vegetation_Bgc.cpp:455).

When `cpart` of stem and root are both zero, which the code comment identifies as a moss or lichen, the remainder is added to the leaf: `del_a2v.innpp[I_leaf] += C_avail` and `del_v2a.rg[I_leaf] = del_a2v.innpp[I_leaf] * calpar.frg` (src/Vegetation_Bgc.cpp:460-465). See note 4 below for a consequence.

### 4.2 Branch B: maintenance respiration exceeds GPP

Taken when $\sum_i R_{m,i} > GPP$ (src/Vegetation_Bgc.cpp:398). Growth respiration is first set to zero for all compartments (src/Vegetation_Bgc.cpp:401-403). Then for each compartment with $C_i > 0$:

$$NPP^{in}_i = GPP\cdot\frac{cpart_i}{\sum_k cpart_k} - R_{m,i}$$

(src/Vegetation_Bgc.cpp:414). If this is positive it is divided by $(1+f_{rg})$ and a growth respiration of $f_{rg}\,NPP^{in}_i$ is assigned (src/Vegetation_Bgc.cpp:415-418). If it is negative it is kept as a negative NPP. A compartment with $C_i \le 0$ gets zero (src/Vegetation_Bgc.cpp:419-421).

A negative `innpp[i]` is the model's representation of a compartment respiring more than it is given: the comment says "NPP is negative in order to represent the effect of negative vegetation C balance on vegetation C pools" (src/Vegetation_Bgc.cpp:405-407), and `deltastate` subtracts it from the pool through `del_vegs.c[i] = del_a2v.npp[i] - del_v2soi.ltrfalc[i]` (src/Vegetation_Bgc.cpp:747).

### 4.3 GPP per compartment

After either branch,

$$GPP^{in}_i = NPP^{in}_i + R_{m,i} + R_{g,i}$$

(src/Vegetation_Bgc.cpp:476-478). The per-compartment GPP is thus a bookkeeping partition, in the code's words "Partition 'ingpp' based on initial NPP, Rg, and Rm" (src/Vegetation_Bgc.cpp:475), and not a statement that a compartment photosynthesises.

## 5. The two versions: `ingpp`/`innpp` versus `gpp`/`npp`

The flux structure `atm2veg_bgc` holds four arrays and four totals (include/fluxes.h:60-72):

| Member | Meaning | Where it is set |
|---|---|---|
| `ingpp[i]`, `ingppall` | GPP "not limited by nitrogen availability" (include/fluxes.h:62) | src/Vegetation_Bgc.cpp:477; total at src/Vegetation_Bgc.cpp:798 |
| `innpp[i]`, `innppall` | NPP before nitrogen limitation | src/Vegetation_Bgc.cpp:414-464; total at src/Vegetation_Bgc.cpp:799 |
| `gpp[i]`, `gppall` | GPP after nitrogen limitation, called "actual GPP" in the integrator (src/Integrator.cpp:87) | src/Vegetation_Bgc.cpp:624, 657 or 736; total at src/Vegetation_Bgc.cpp:800 |
| `npp[i]`, `nppall` | NPP after nitrogen limitation, "actual NPP" (src/Integrator.cpp:88) | src/Vegetation_Bgc.cpp:616, 658 or 737; total at src/Vegetation_Bgc.cpp:801 |

The `in` values are computed every month in every run, whatever the switches, because `delta` has no dependence on `nfeed` (src/Vegetation_Bgc.cpp:350-488). Only the pool update uses the limited values: carbon changes by `npp[i]`, not `innpp[i]` (src/Vegetation_Bgc.cpp:747).

### 5.1 What `nfeed` selects

`nfeed` is a per-stage setting of the configuration file (`stage_settings.<stage>.nfeed`, src/ModelData.cpp:47, 56, 65, 74, 83), applied at the start of each stage (src/TEM.cpp:651, 697, 762, 823, 881), and handed to the vegetation code every month (src/Cohort.cpp:719; src/Vegetation_Bgc.cpp:177).

| `nfeed` | Effect in `Vegetation_Bgc` |
|---|---|
| off | `gpp[i] = ingpp[i]` and `npp[i] = innpp[i]` for every compartment (src/Vegetation_Bgc.cpp:734-738). No nitrogen flux is computed in `deltanfeed`. `deltastate` changes carbon only (src/Vegetation_Bgc.cpp:746-750). GPP and INGPP are then identical, as are NPP and INNPP. |
| on | `deltanfeed` computes potential uptake, litterfall nitrogen, resorption and the nitrogen requirement, and derives a factor `reduction` (src/Vegetation_Bgc.cpp:606-610). If `reduction < 1`, `npp[i] = innpp[i] * reduction` and `gpp[i]` is rebuilt from it (src/Vegetation_Bgc.cpp:612-628). Otherwise `gpp = ingpp` and `npp = innpp` (src/Vegetation_Bgc.cpp:656-660). |

The nitrogen-limited case is, for a compartment with `cpart[i] > 0`:

$$NPP_i = NPP^{in}_i\cdot r, \qquad R_{g,i} = \begin{cases} f_{rg}\,NPP_i & NPP_i > 0 \\ 0 & \text{otherwise}\end{cases}, \qquad GPP_i = \max\left(0,\ NPP_i + R_{g,i} + R_{m,i}\right)$$

(src/Vegetation_Bgc.cpp:615-628), with $r$ the factor `reduction` derived in [nitrogen_uptake_and_limitation.md](nitrogen_uptake_and_limitation.md). A compartment with `cpart[i] <= 0` gets zero NPP, growth respiration and GPP in this case (src/Vegetation_Bgc.cpp:629-633).

Maintenance respiration is not changed by nitrogen limitation: `del_v2a.rm[i]` is set only in `delta` (src/Vegetation_Bgc.cpp:386-388). Growth respiration is recomputed from the limited NPP (src/Vegetation_Bgc.cpp:618-622).

### 5.2 What `avlnflg` selects

`avlnflg` does not appear in `src/Vegetation_Bgc.cpp` or `src/Vegetation.cpp`. It is read per stage (src/ModelData.cpp:48, 57, 66, 75, 84), described as "inorganic N in/out module - partial open N cycle" (include/ModelData.h:155), and passed only to the soil routine (src/Cohort.cpp:742), where it gates the loss of available nitrogen (src/Soil_Bgc.cpp:712). It therefore selects nothing in the plant equations directly. It can change plant fluxes only indirectly, by changing the soil available nitrogen that plant uptake reads (src/Vegetation_Bgc.cpp:526, 1038).

### 5.3 Summary of the switches for the plant cycle

| Switch | Read at | Plant equations it changes |
|---|---|---|
| `bgc` | src/Cohort.cpp:395 | All: with it off, `updateMonthly_Bgc` is not called. |
| `nfeed` | src/Cohort.cpp:719 | Whether `gpp`/`npp` differ from `ingpp`/`innpp`, and whether any plant nitrogen pool changes. |
| `avlnflg` | src/Cohort.cpp:742 | None directly (soil only). |
| `dyn_lai` | src/Cohort.cpp:392 | LAI source; see [phenology_and_structure.md](phenology_and_structure.md). |

## 6. Totals, yearly values and derived fluxes

`afterIntegration` sums the three compartments into `ingppall`, `innppall`, `gppall`, `nppall`, `rgall` and `rmall` (src/Vegetation_Bgc.cpp:783-803). `BgcData::veg_endOfMonth` adds each monthly flux to its yearly counterpart (src/BgcData.cpp:114-133), so a yearly GPP, NPP, RM or RG is a sum of twelve monthly values. The yearly `ftemp`, `gv` and `raq10` are means (src/BgcData.cpp:104, 110-111).

Net ecosystem production is `nppall` minus soil and woody-debris heterotrophic respiration (src/BgcData.cpp:52). Ecosystem respiration as written to the `RECO` output is `rhsom + rhwdeb + rmall + rgall` of the community total (src/Runner.cpp:4371-4374).

## 7. Notes on the source

1. **`fleaf` is passed to `getGPP` and not used.** The parameter `leaf` has an empty description in the comment (src/Vegetation_Bgc.cpp:848) and occurs only in commented-out code (src/Vegetation_Bgc.cpp:872-874). The comment above `Vegetation::getFleaf` still describes it as "f(phenology) in gpp calculation" (src/Vegetation.cpp:442-443); the active GPP equation has no such factor.
2. **`toptmin` is read and never used.** It is read from the parameter file (src/CohortLookup.cpp:311) and copied to `bgcpar.toptmin` (src/Vegetation_Bgc.cpp:74), but `getTempFactor4GPP` uses `tmin`, `tmax`, `toptmax` and the queue-derived optimum only (src/Vegetation_Bgc.cpp:932-945). A `git grep` for `toptmin` in `src` returns only those two lines.
3. **The meaning of `frg` in the comment differs from the code.** `include/parameters.h` describes it as "fraction of available GPP after rm for growth respiration" (include/parameters.h:20-21), and the label in the parameter file says the same (parameters/cmt_calparbgc.txt:19). The code sets growth respiration to `frg` times NPP after dividing the available carbon by `(1 + frg)` (src/Vegetation_Bgc.cpp:431-432, 456-457), so the fraction of available carbon respired is $f_{rg}/(1+f_{rg})$, not $f_{rg}$. With the shipped value 0.20 that is one sixth.
4. **For a PFT with no stem or root `cpart`, the reconstructed `ingpp` can exceed the GPP of `getGPP`.** In the moss branch the leftover carbon is added to leaf NPP without the division by `(1 + frg)` and growth respiration is then recomputed on the whole (src/Vegetation_Bgc.cpp:463-464). Writing $A = GPP - R_m$ and $d$ for the leaf demand, when $d < A/(1+f_{rg})$ the lines give $NPP^{in}_{leaf} = A - f_{rg}d$ and $GPP^{in}_{leaf} = GPP + f_{rg}\left(A - d(1+f_{rg})\right)$, which is larger than $GPP$. When the demand does not bind, the two are equal. This is algebra on the cited lines, not a statement found in the source.
5. **The comment on negative NPP does not match the code.** The comment says the negative balance should "first affect the stem and root compartment ... and then leaves" (src/Vegetation_Bgc.cpp:410-411). The loop that follows treats the three compartments identically, each receiving its `cpart` share of GPP minus its own maintenance respiration (src/Vegetation_Bgc.cpp:412-422).
6. **`cpart_all` is recomputed although it is checked to be one.** The comment in `delta` notes that the sum "should always be 1.0" and is checked at start-up (src/Vegetation_Bgc.cpp:352-358); the check accepts a sum of one or zero (src/CohortLookup.cpp:374-379).
7. **Hard-coded constants that act like parameters:** the 10 percent cap on maintenance respiration (src/Vegetation_Bgc.cpp:890-892); the coefficients -10, 2.9, 0.1 and 0.9 and the threshold 0.1 of the water scalar (src/Vegetation_Bgc.cpp:900-908); the PET floor 0.0001 (src/Vegetation_Bgc.cpp:181-183); the ten-year length of the optimum-temperature queue (src/CohortData.cpp:245-247); the root-zone temperature threshold 0.10 of the thaw flag (src/Soil_Env.cpp:404).
8. **Two diagnostics are declared and never set by the plant code.** `fna` ("effect of nitrogen availability on gpp") and `fca` (include/diagnostics.h:77-78) are accumulated yearly with the comment "FIX ME! (apparently never used in the code)" (src/BgcData.cpp:102-103); no assignment to `m_vegd.fna` or `m_vegd.fca` exists in `src/Vegetation_Bgc.cpp`.
