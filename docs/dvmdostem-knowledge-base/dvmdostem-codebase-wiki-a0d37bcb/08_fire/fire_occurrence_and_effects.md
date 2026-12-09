**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** When a fire occurs in each run stage, how severity is determined, the burn depth, combustion of soil organic layers and vegetation, emissions, standing dead, nitrogen loss and return, and the change of organic layer thickness.
**Last verified:** 2026-11-19

# Fire occurrence and effects

All statements below are readings of the pinned source. The model was not run for this page.

## 1. The switch: fire runs only where `dsb` is on

`Cohort::updateMonthly` calls the disturbance routine only when `md->get_dsbmodule()` is true (src/Cohort.cpp:403-406). The call comes after the monthly biogeochemistry (src/Cohort.cpp:395-401), so a fire acts on pools already updated for that month.

`TEM.cpp` sets the switch at the start of each stage from the per-stage configuration value:

| Stage | Stage string | Switch set at | Configuration value read at | Shipped value |
|---|---|---|---|---|
| pre-run | `pre-run` | src/TEM.cpp:654 | src/ModelData.cpp:50 | `false` (config/config.js:71) |
| equilibrium | `eq-run` | src/TEM.cpp:700 | src/ModelData.cpp:59 | `false` (config/config.js:81) |
| spin-up | `sp-run` | src/TEM.cpp:765 | src/ModelData.cpp:68 | `false` (config/config.js:91) |
| transient | `tr-run` | src/TEM.cpp:826 | src/ModelData.cpp:77 | `false` (config/config.js:101) |
| scenario | `sc-run` | src/TEM.cpp:884 | src/ModelData.cpp:86 | `false` (config/config.js:111) |

The switch defaults to off in the `ModelData` constructor (src/ModelData.cpp:172). In a calibration-controller session it can also be changed with the `dsb` command (src/CalController.cpp:80-82, src/CalController.cpp:723-725).

## 2. When a fire happens: `should_ignite`

`WildFire::should_ignite(yr, midx, stage)` (src/WildFire.cpp:139-177) has two modes chosen by the stage string. `yr` is the year index within the stage: every stage is run with `run_years(0, n, stage)` (src/TEM.cpp:661, src/TEM.cpp:729, src/TEM.cpp:795, src/TEM.cpp:853, src/TEM.cpp:916), and the loop variable is passed straight through (src/Runner.cpp:99, src/Cohort.cpp:405).

### Pre-run, equilibrium and spin-up: the fire return interval

For `pre-run`, `eq-run` and `sp-run` the member `fri_derived` is set true (src/WildFire.cpp:147-149) and a fire is due when

$$ yr \bmod \mathrm{fri} = 0 \quad\text{and}\quad yr > 0 \quad\text{and}\quad midx = \mathrm{doy2month}(\mathrm{fri\_jday\_of\_burn}) $$

(src/WildFire.cpp:152-155). The fire therefore recurs at stage years `fri`, `2*fri`, and so on, in one fixed month. `doy2month` takes a zero-based day of year, asserts it lies in 0 to 364, and returns a zero-based month (src/TEMUtilityFunctions.cpp:112-117). There is no guard in `should_ignite` against `fri` equal to zero before the modulo (src/WildFire.cpp:152).

### Transient and scenario: explicit fire years

For `tr-run` and `sc-run` the member `fri_derived` is set false (src/WildFire.cpp:159-161) and a fire is due when

$$ \mathrm{exp\_burn\_mask}[yr] = 1 \quad\text{and}\quad \mathrm{doy2month}(\mathrm{exp\_jday\_of\_burn}[yr]) = midx $$

(src/WildFire.cpp:164-167). The vectors are indexed with `operator[]`, with no check that `yr` is inside the series. The transient stage uses the series loaded by the constructor from the historic file (src/Cohort.cpp:84-85); before the scenario stage the series are replaced from the projected file (src/TEM.cpp:911, src/WildFire.cpp:70-76).

Any other stage string logs "Unknown stage!" and no fire occurs (src/WildFire.cpp:170-172).

### Can a fire occur in the equilibrium stage?

Yes, when `dsb` is `true` in the `eq` block of the configuration. Nothing else in `should_ignite` distinguishes the equilibrium stage from spin-up (src/WildFire.cpp:147). Three consequences follow in `TEM.cpp`:

- The number of equilibrium years is adjusted so the stage ends two years before a fire. With $n$ the requested years and $f$ the interval, when $n \ge f$ the stage runs $f(\lfloor n/f \rfloor + 1) - 2$ years if $n \bmod f \ne 0$, and $n - 2$ years otherwise (src/TEM.cpp:706-724). The source comment gives the reason: the transition to spin-up "must occur at the completion of a fire cycle" (src/TEM.cpp:708-711).
- When $n < f$ the years are not adjusted and a warning is logged that the model will not complete a disturbance cycle (src/TEM.cpp:712-713). Because of the `yr > 0` and modulo test, no fire then occurs in that stage.
- The second warning of the same kind, after the run, is not conditioned on the switch (src/TEM.cpp:741-743).

The pre-run stage is listed among the interval stages in `should_ignite`, and its switch is read from the configuration like the others (src/TEM.cpp:654), under a comment that says "turn off everything but env" (src/TEM.cpp:648).

## 3. How severity is determined

The model does not compute severity. It is read from input: one value for the interval fire (src/WildFire.cpp:47) and one per year for explicit fires (src/WildFire.cpp:56). The file header still describes a derivation from size, season and landscape position (src/WildFire.cpp:6-7), the comment above `should_ignite` says "how to handle fire severity, to be determined" (src/WildFire.cpp:136), and the routines `lookup_severity` and `deriveFireSeverity` exist only as commented-out declarations (include/WildFire.h:53, include/WildFire.h:144).

Severity enters in two places, with two different index conventions:

| Use | Index into the table | Location |
|---|---|---|
| Vegetation combusted and killed, `firpar.fvcomb` and `firpar.fvdead` | $\max(\text{severity} - 1,\ 0)$ | src/WildFire.cpp:512-513, src/WildFire.cpp:518-525 |
| Fraction of organic layer burned, `firpar.foslburn` | severity itself, when severity is 0 or more | src/WildFire.cpp:566-567, src/WildFire.cpp:584-585 |

The comment at the first use says the input severities "are 1-based, and must be converted to 0-based" (src/WildFire.cpp:509-511). The second use applies no conversion. An input severity $s$ therefore reads the vegetation row labelled `sev`$s$ and the organic row labelled `sev`$(s+1)$, and $s = 5$ reads `foslburn[5]`, one past the end of the five-element array (include/parameters.h:265, include/cohortconst.h:15). The reader-side page [../02_parameters/cmt_firepar.md](../02_parameters/cmt_firepar.md) reports the same inconsistency.

## 4. The burn depth: `getBurnOrgSoilthick`

The routine states three rules: only organic layers burn, the burn cannot exceed a maximum thickness, and it should not go into wet organic layers (src/WildFire.cpp:535-538).

### Fraction of the organic layer burned

With severity 0 or more, the fraction is the parameter $\mathrm{folb} = \mathrm{foslburn}[\text{severity}]$ (src/WildFire.cpp:567, src/WildFire.cpp:585). With a negative severity the code falls back to rules. Both branches carry the same comment "fire severity is available from the input files" (src/WildFire.cpp:566, src/WildFire.cpp:568); the code makes the second the not-available case.

Fallback for interval fires (src/WildFire.cpp:569-581), attributed in comments to Yi et al. 2010 and Turetsky et al. 2011:

| Drainage (`cd->drainage_type`) | Day of burn | Area of burn | folb |
|---|---|---|---|
| 0, well drained | 212 or earlier | less than 1.0 | 0.54 |
| 0, well drained | 212 or earlier | 1.0 or more | 0.69 |
| 0, well drained | later than 212 | any | 0.80 |
| other, "lowland" | any | any | 0.48 |

Fallback for explicit fires (src/WildFire.cpp:587-596). For community types with `cd->cmttype > 3`, commented as tundra after Mack et al. 2011:

$$ \mathrm{folb} = 0.01 \times \frac{21.5 - 6.1}{21.5} $$

(src/WildFire.cpp:588). Otherwise, commented as boreal forest after Genet et al. 2013, with $S$ the slope, $D$ the day of burn, $A$ the area of burn, $\alpha$ the aspect in degrees and $T_{shlw}$ the member `edall->m_soid.tshlw`. For $S < 2$:

$$ \mathrm{folb} = 0.1276966713 - 0.0319397467\,S + 0.0020914862\,D + 0.0127016155\,\ln A $$

(src/WildFire.cpp:592), and for $S \ge 2$:

$$ \mathrm{folb} = -0.2758306315 + 0.0117609336\,S - 0.0744057680\,\cos\!\left(\frac{\pi\alpha}{180}\right) + 0.0260221684\,T_{shlw} + 0.0011413114\,D + 0.0336302905\,\ln A $$

(src/WildFire.cpp:594). The result is limited to the range 0 to 1 (src/WildFire.cpp:600-601).

### Thickness and the moisture limit

$$ \mathrm{burn\_thickness} = \mathrm{folb} \times (\mathrm{mossthick} + \mathrm{shlwthick} + \mathrm{deepthick}) $$

(src/WildFire.cpp:556-558, src/WildFire.cpp:610). The dry organic thickness is the sum of the thickness `dz` of every organic layer (type 2 or lower) whose volumetric water content satisfies

$$ \mathrm{vwc}_i \le \mathrm{vsmburn} \times \mathrm{por}_i $$

(src/WildFire.cpp:619-624); the loop stops at the first mineral layer (src/WildFire.cpp:629-631). A wet organic layer is skipped and does not stop the loop, so dry layers below it still count; the source asks this question itself (src/WildFire.cpp:625-627). The burn thickness is then limited to the dry thickness (src/WildFire.cpp:633-636) and stored in `fd->fire_soid.burnthick` (src/WildFire.cpp:654).

Two further rules are present only as commented-out code: always burning all moss (src/WildFire.cpp:640-644) and always leaving 2 cm of organic material (src/WildFire.cpp:647-651).

## 5. Combustion of the soil organic layers

`burn` walks the soil layers from the top with a running depth `totbotdepth` over organic layers (src/WildFire.cpp:206-216). For each organic layer the carbon considered is `rawc + soma + sompr + somcr` and the nitrogen is `orgn + avln` (src/WildFire.cpp:218-221).

- Layer wholly above the burn depth (`totbotdepth <= burndepth`): all six pools are set to zero and added to the burned totals (src/WildFire.cpp:223-232). For each PFT with cover the fine root fraction of the layer is added to that PFT's burned root fraction and set to zero (src/WildFire.cpp:234-239).
- Layer containing the burn depth: with $p = \mathrm{totbotdepth} - \mathrm{burndepth}$ and layer thickness $dz$, when $p < dz$ the burned share is $1 - p/dz$ and every pool and root fraction is multiplied by $p/dz$ (src/WildFire.cpp:242-262).
- When $p \ge dz$ the code logs a warning beginning "The remaining soil after a burn is greater than the thickness of this layer" and leaves the layer loop (src/WildFire.cpp:263-268). By the arithmetic of the running depth, the first organic layer below a partly burned one meets this condition, since its $p$ is the previous $p$ plus its own $dz$.
- Mineral layers are not burned. If the running organic depth is still within the burn depth, `burnthick` is reduced to the organic depth (src/WildFire.cpp:270-277).

After the loop the relative organic layer burned is

$$ \mathrm{rolb} = \frac{\mathrm{burnthick}}{\mathrm{totbotdepth}} $$

(src/WildFire.cpp:282), where `totbotdepth` is the organic depth accumulated up to the point the loop ended. The root fractions of every PFT are renormalised to sum to one, with no guard against a zero sum (src/WildFire.cpp:287-297).

Woody debris burns completely: both pools are set to zero (src/WildFire.cpp:301-304).

Emitted and retained soil amounts, with $B_C$, $B_N$ the burned soil carbon and nitrogen, $W_C$, $W_N$ the woody debris, and $r_C$, $r_N$ the parameters `r_retain_c`, `r_retain_n` (src/WildFire.cpp:308-311):

$$ \mathrm{vola\_solc} = B_C (1 - r_C) + W_C, \qquad \mathrm{vola\_soln} = B_N (1 - r_N) + W_N $$

$$ \mathrm{reta\_solc} = B_C\, r_C, \qquad \mathrm{reta\_soln} = B_N\, r_N $$

Woody debris is emitted in full; no retained share is taken from it.

## 6. Combustion and mortality of vegetation

The cohort-level standing dead start values `bdall->m_vegs.deadc0` and `deadn0` are zeroed first (src/WildFire.cpp:323-324). Then, for each PFT with cover greater than zero (src/WildFire.cpp:326-328):

Above-ground fractions from `getBurnAbgVegetation`, with $i$ the severity index of section 3 (src/WildFire.cpp:518-528):

$$ r_{burn} = \mathrm{fvcomb}[i][p], \qquad r_{dead} = \mathrm{fvdead}[i][p], \qquad r_{live} = 1 - r_{burn} - r_{dead} $$

Root fractions, with $r_{burn,bg}$ the fine root fraction of PFT $p$ that lay in burned soil (section 5):

$$ r_{dead,bg} = 1 - r_{burn,bg} - r_{live} $$

(src/WildFire.cpp:337). The surviving root fraction is thus the same $r_{live}$ as above ground, as the comment says (src/WildFire.cpp:334-336).

| Pool | Combusted | Other fate | Remaining | Lines |
|---|---|---|---|---|
| Leaf C, stem C | $c \cdot r_{burn}$ | $c \cdot r_{dead}$ to standing dead | $c\,(1 - r_{burn} - r_{dead})$ | src/WildFire.cpp:353-364 |
| Leaf structural N, stem structural N | $n \cdot r_{burn}$ | $n \cdot r_{dead}$ to standing dead | $n\,(1 - r_{burn} - r_{dead})$ | src/WildFire.cpp:366-372 |
| Root C | $c \cdot r_{burn,bg}$ | $c \cdot r_{dead,bg}$ to soil `somcr`, split by the renormalised root fraction of each layer | $c \cdot r_{live}$ | src/WildFire.cpp:375-387 |
| Root structural N | $n \cdot r_{burn,bg}$ | $n \cdot r_{dead,bg}$, added to `somcr` as well | $n \cdot r_{live}$ | src/WildFire.cpp:376, src/WildFire.cpp:389-398 |
| Labile N | $labn\,(1 - r_{live})$ | none | $labn \cdot r_{live}$ | src/WildFire.cpp:401-402 |
| Existing standing dead C and N | all, into `comb_deadc`, `comb_deadn` | none | replaced, see below | src/WildFire.cpp:339-342 |

The dead root nitrogen is added to the carbon pool `somcr[il]` (src/WildFire.cpp:394); no statement in `burn` adds it to a soil nitrogen pool. It is still reported as the flux `fire_v2soi.blwn` (src/WildFire.cpp:457).

The totals `call` and `nall` of the PFT are then recomputed from the remaining pools (src/WildFire.cpp:405-411).

### Standing dead created by the fire

$$ \mathrm{veg\_2\_dead\_C} = (C_{leaf} + C_{stem})\, r_{dead}, \qquad \mathrm{veg\_2\_dead\_N} = (N_{leaf} + N_{stem})\, r_{dead} $$

computed from the pre-fire pools (src/WildFire.cpp:348-349). After the cover test closes, both the working pools `deadc`, `deadn` and the start values `deadc0`, `deadn0` of the PFT are set to these two variables (src/WildFire.cpp:418-425). Because the variables are declared outside the loop (src/WildFire.cpp:320-321) and those assignments are outside the cover test, a PFT without cover receives the values of the last PFT with cover before it.

The standing dead then falls to woody debris in the vegetation code. While `cd->mthsdist < 108` and `deadc0 > 0`, the monthly flux is

$$ \mathrm{d2wdebrisc} = \frac{\mathrm{deadc0}}{9 \times 12} $$

limited to what is left in `deadc` (src/Vegetation_Bgc.cpp:287-297), and the same for nitrogen when `nfeed` is 1 (src/Vegetation_Bgc.cpp:299-309). From 108 months after the fire, `deadc` is set to zero, and `deadn` when `nfeed` is 1 (src/Vegetation_Bgc.cpp:312-318). The soil code adds the flux to the woody debris pool net of its respiration (src/Soil_Bgc.cpp:208-211, src/Soil_Bgc.cpp:814, src/Soil_Bgc.cpp:1030-1032).

## 7. The fluxes stored in `FirData`

With $V_C$, $V_N$ the combusted live vegetation (`comb_vegc`, `comb_vegn`) and $D_C$, $D_N$ the combusted old standing dead:

$$ \mathrm{reta\_vegc} = (V_C + D_C)\, r_C, \qquad \mathrm{reta\_vegn} = (V_N + D_N)\, r_N $$

(src/WildFire.cpp:429-430).

| Member of `fd` | Value assigned | Line |
|---|---|---|
| `fire_v2dead.vegC`, `fire_v2dead.strN` | sum over all ten PFTs of `deadc`, `deadn` | src/WildFire.cpp:446-449 |
| `fire_v2a.orgc` | $V_C - \mathrm{reta\_vegc}$ | src/WildFire.cpp:452 |
| `fire_v2a.orgn` | $V_N - \mathrm{reta\_vegn}$ | src/WildFire.cpp:453 |
| `fire_v2soi.abvc`, `fire_v2soi.abvn` | `reta_vegc`, `reta_vegn` | src/WildFire.cpp:454-455 |
| `fire_v2soi.blwc`, `fire_v2soi.blwn` | dead root C and N summed over PFTs | src/WildFire.cpp:456-457 |
| `fire_soi2a.orgc`, `fire_soi2a.orgn` | `vola_solc`, `vola_soln` | src/WildFire.cpp:458-459 |
| `fire_a2soi.orgn` | $(\mathrm{fire\_soi2a.orgn} + \mathrm{fire\_v2a.orgn}) / \mathrm{fri}$ | src/WildFire.cpp:466 |
| `fire_soid.burnthick` | burn thickness of section 4 | src/WildFire.cpp:654, src/WildFire.cpp:276 |
| `fire_soid.rolb` | section 5 | src/WildFire.cpp:282 |

The vegetation emission subtracts the retained share of the old standing dead but does not add its combusted amount: expanding line 452 gives $V_C (1 - r_C) - D_C\, r_C$. The amount $D_C (1 - r_C)$ is assigned to no member of `fd`.

The retained carbon and nitrogen of soil and vegetation are placed in the first layer, from the top, that still holds soil carbon, or in the last layer if none does: `somcr` receives `reta_vegc + reta_solc` and `orgn` receives `reta_vegn + reta_soln` (src/WildFire.cpp:473-483). The comment notes this retained carbon could serve as charcoal (src/WildFire.cpp:471-472). The soil state of `bdall` is finally copied to every PFT with cover from index 1 up (src/WildFire.cpp:487-491).

## 8. Nitrogen losses and their return

Nitrogen leaves through `fire_v2a.orgn` and `fire_soi2a.orgn`. The code assumes the whole of it comes back as deposition spread evenly over one fire return interval, "this will let the system -N balanced in a long-term, if NO open-N cycle included" (src/WildFire.cpp:461-466). The interval `fri` is used for this division in all stages, including the explicit-fire stages.

The return is applied in the soil code, inside the `nfeed == 1` block (src/Soil_Bgc.cpp:167), as a monthly input

$$ \mathrm{orgninput} = \frac{\mathrm{fire\_a2soi.orgn}}{12} \quad\text{while}\quad \mathrm{yrsdist} < \mathrm{cd{\to}fri} $$

(src/Soil_Bgc.cpp:202-204), added to the organic nitrogen of the first soil layer (src/Soil_Bgc.cpp:965-968). The condition uses `cd->fri`, declared at include/CohortData.h:46; a search of `src` and `include` for the word `fri` finds no statement that assigns it. The separate reset in the cohort uses the interval that `WildFire` read: the flux is zeroed once `cd.mthsdist >= fire.getFRI()*12` (src/Cohort.cpp:770-772). `FirData::clear` deliberately leaves `fire_a2soi` alone for this reason (src/FireData.cpp:44-46), and the value is carried across stages in the restart variable `firea2sorgn` (src/Cohort.cpp:1393, src/WildFire.cpp:120-122).

When the `baseline` switch is on, the soil code sets its own derivative `del_a2soi.orgninput` to zero and re-estimates it from the soil carbon to nitrogen ratio, under the comment "this will re-estimate the fire-emission re-deposition" (src/Soil_Bgc.cpp:749-761).

## 9. Effect on the organic layer thickness

`burn` empties or scales pools and does not change layer geometry (src/WildFire.cpp:16-17). After it, `updateMonthly_Fir` adds the PFT vegetation pools to `bdall` with `+=` (src/Cohort.cpp:790-803), pushes the pools into the layer objects (src/Cohort.cpp:806) and calls `Ground::adjustSoilAfterburn` (src/Cohort.cpp:809), which does the following in order:

1. Removes all snow layers (src/Ground.cpp:1703-1714).
2. Starting at the first soil layer, removes each moss or organic layer whose total carbon is zero or less, moving the freezing and thawing fronts up by the removed thickness, and stops at the first layer that still has carbon (src/Ground.cpp:1717-1738).
3. Re-sorts the layers and updates the horizons (src/Ground.cpp:1742-1743).
4. Turns each remaining fibric layer into a humic layer: physical properties by `humify`, and all its `rawc` moved into `somcr` (src/Ground.cpp:1749-1761).
5. Recomputes the thickness of each humic layer from its carbon content with `getOslThickness5Carbon` (src/Ground.cpp:1771-1791).
6. Re-sorts, updates horizons and re-divides the soil layers (src/Ground.cpp:1793-1799).

A partly burned layer therefore becomes thinner through step 5, by its reduced carbon, and fully burned layers disappear through step 2. The routine returns the thickness adjustment `bdepthadj` (src/Ground.cpp:1801); the caller does not use the returned value (src/Cohort.cpp:809).

Back in the cohort, the disturbance clocks are reset, `cd.yrsdist = 0` and `cd.mthsdist = 0` (src/Cohort.cpp:818-819), and the snow and soil dimensions and fine root fractions are refreshed (src/Cohort.cpp:820-824). `mthsdist` is incremented each month (src/CohortData.cpp:175) and `yrsdist` each year (src/CohortData.cpp:216). `yrsdist` also sets the vegetation age of every PFT with cover, and an age of zero or less sets the maximum foliage to zero (src/Cohort.cpp:857-863). `yrsdist` is saved to and restored from the restart data (src/Cohort.cpp:1396, src/Vegetation.cpp:166); a search of `src/RestartData.cpp` and `include/RestartData.h` finds no `mthsdist`.
