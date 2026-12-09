**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** How the DVM-DOS-TEM developers calibrate the model, as their own documents describe it: the staged order of parameters and targets, the module switches at each stage, the run lengths, and how equilibrium is judged
**Last verified:** 2026-11-19

# The developers' calibration procedure

## What this page is, and what it is not

**This page reports the developers' documentation.** It is a summary of what the DVM-DOS-TEM team wrote about how they calibrate, not a procedure derived from the C++ source. The documents are:

| Document | Path | What it contributes |
|---|---|---|
| Conceptual guide | `docs_src/sphinx/source/calibration.rst` (279 lines) | The definition of calibration, the targets, the parameters, and the staged order |
| Manual calibration tutorial | `docs_src/sphinx/source/examples_and_tutorials/manual_calibration.rst` (31 lines) | A stub: an outline of intended topics only |
| MADS assisted calibration tutorial | `docs_src/sphinx/source/examples_and_tutorials/mads_assisted_calibration.rst` (141 lines) | The automated workflow: sensitivity analysis, then optimization |
| MADS README | `mads_calibration/README.md` (107 lines) | The parameter and target lists of the automated workflow, and its command lines |
| Optimization demo config | `mads_calibration/ca-config-demo.yaml` (98 lines) | A worked first stage: `cmax` against GPP without nitrogen limitation |
| Sensitivity demo config | `mads_calibration/sa-demo-config.yaml` (78 lines) | The matching sensitivity-analysis stage |
| Equilibrium check script | `mads_calibration/equilibrium_check.py` (137 lines) | The numeric equilibrium criteria the README points to |

Citations of the form `docs_src/...:NNN` and `mads_calibration/...:NNN` are to those documents. Where the documentation names a mechanism, the source line that implements it is added as `(src/File.cpp:NNN)`. **Where the two disagree, the source decides**, and the disagreement is listed in the last section of this page.

Three negative statements, so that nobody infers more than the documents hold:

- **The manual calibration tutorial contains no procedure.** Its whole body is one sentence saying it "should be a description of using the dynamic plotter and manually adjusting parameters with the `--cal-mode` flag" (`docs_src/sphinx/source/examples_and_tutorials/manual_calibration.rst:12-13`) and a six-item topic list (`manual_calibration.rst:22-27`). The mechanics of `--cal-mode` are therefore documented in this wiki from the source, on the page `calibration_mode.md`.
- **No document gives a numeric acceptance tolerance** for "model matches target". `calibration.rst` says parameters are adjusted "until model values of C and N fluxes and stocks match field-based estimates" (`docs_src/sphinx/source/calibration.rst:21-24`) and gives no percentage.
- **No document gives a fixed number of iterations or a stopping rule** for the manual procedure.

## What calibration means to the developers

The documentation defines calibration as "the estimation and adjustment of model parameters and constants to improve the agreement between model output and a data set" (`docs_src/sphinx/source/calibration.rst:16-18`). It is focused on the carbon and nitrogen cycles: rate-limiting parameters are adjusted until modeled fluxes and stocks match "target values" (`calibration.rst:20-24`).

Calibration is done **at the site level**, on "sentinel sites representing typical mature ecosystems" (`calibration.rst:36-38`), and **once per vegetation community type**; the documentation adds that several calibrations can exist for one community type in different eco-climatic regions (`calibration.rst:55-60`).

**The comparison is made at equilibrium**: "a simulation under constant environment (climate, atmospheric CO2, and vegetation), when all fluxes and stocks have reach a steady state" (`calibration.rst:65-67`). The procedure is carried out "in equilibrium simulation and in calibration mode" (`calibration.rst:222`).

Parameters are chosen for calibration on two grounds: the sensitivity of the carbon and nitrogen stocks and fluxes to them, and the uncertainty of their values (`calibration.rst:40-44`).

## The parameters, as the documentation names them, and where the source uses them

The documentation's table pairs each process with its rate-limiting parameter (`docs_src/sphinx/source/calibration.rst:27-34`). All of them live in `parameters/cmt_calparbgc.txt` (`calibration.rst:140-141`). The table below adds the name in that file, the `CohortLookup` member copied into the process class, and the line where the value enters an equation.

| Documentation name (`calibration.rst`) | Process it limits | Name in `cmt_calparbgc.txt` | Copied into | Used in |
|---|---|---|---|---|
| Cmax (`:146`) | GPP | `cmax` | `calpar.cmax = chtlu->cmax[ipft]` (`src/Vegetation_Bgc.cpp:97`) | `gpp = calpar.cmax * foliage * ci / (bgcpar.kc + ci)` (`src/Vegetation_Bgc.cpp:863`) |
| Nmax (`:180`) | maximum plant nitrogen uptake | `nmax` | `calpar.nmax = chtlu->nmax[ipft]` (`src/Vegetation_Bgc.cpp:98`) | `getNuptake(..., calpar.nmax)` for vascular plants (`src/Vegetation_Bgc.cpp:498-503`); `calpar.nmax * ffoliage` for non-vascular plants (`src/Vegetation_Bgc.cpp:510`) |
| Kr, with $Kr_a$ and $Kr_b$ (`:156-171`) | maintenance respiration | `kra`, `krb(0..2)` | `calpar.kra`, `calpar.krb[i]` (`src/Vegetation_Bgc.cpp:105-108`) | `kr = exp((kra*vegc)+krb)` (`src/Vegetation_Bgc.cpp:957`), then `rm = kr * vegc` times a temperature factor (`src/Vegetation_Bgc.cpp:883-884`) |
| Cfall (`:173`) | carbon litterfall | `cfall(0..2)` | `calpar.cfall[i]` (`src/Vegetation_Bgc.cpp:101`) | `ltrfalc[i] = fmax(0.0, calpar.cfall[i] * tmp_vegs.c[i])` (`src/Vegetation_Bgc.cpp:483`) |
| Nfall (`:184`) | nitrogen litterfall | `nfall(0..2)` | `calpar.nfall[i]` (`src/Vegetation_Bgc.cpp:102`) | `ltrfaln[i] = fmax(0.0, calpar.nfall[i]*tmp_vegs.strn[i])` (`src/Vegetation_Bgc.cpp:546`) |
| $Nup_{mic}$, `micbnup` (`:196`) | microbial nitrogen uptake, hence immobilization and net mineralization | `micbnup` | `calpar.micbnup = chtlu->micbnup` (`src/Soil_Bgc.cpp:385`) | argument of `getNetmin(...)` (`src/Soil_Bgc.cpp:697-699`) |
| Kdc for four pools (`:202-207`) | soil carbon decomposition | `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr` | `calpar.kdcrawc` to `calpar.kdcsomcr` (`src/Soil_Bgc.cpp:386-389`) | yearly rates in `updateKdyrly4all()` (`src/Soil_Bgc.cpp:1096-1099`), adjusted by litterfall C:N when nitrogen feedback is on (`src/Soil_Bgc.cpp:1104-1117`) |

The equations the documentation writes, in its own notation (`calibration.rst:158`, `:163`, `:175`, `:186`):

$$Rm = Kr \cdot VEGC, \qquad Kr = e^{(Kr_a \cdot VEGC) + Kr_b}$$

$$Cltr = Cfall \cdot VEGC, \qquad Nltr = Nfall \cdot VEGN$$

The source matches the form of each: `getKr` and `getRm` for the first pair (`src/Vegetation_Bgc.cpp:952-958`, `:879-884`; the source multiplies $Rm$ by a temperature factor `raq10` that the documentation's equation omits), and the two litterfall lines cited in the table for the second pair.

The documentation states three expectations about parameter values:

- $Kr_b$ "should be negative", because the relation between biomass and maintenance respiration is not linear and decreases as biomass increases (`calibration.rst:169-171`).
- $Kr_a$ is "usually set" to a fixed value and is not calibrated (`calibration.rst:168`). The parameter file labels it "don't touch" (`parameters/cmt_calparbgc.txt:293`). See the discrepancy section for the value.
- The decomposition rates are ordered $Kdc_{raw} > Kdc_{active} > Kdc_{pr} > Kdc_{cr}$ (`calibration.rst:207`), since a higher rate is a faster turnover (`calibration.rst:204-205`).

One parameter of `cmt_calparbgc.txt` is **not mentioned anywhere in the calibration documentation**: `frg`, the fraction of available NPP used for growth respiration (`parameters/cmt_calparbgc.txt:297`; used at `src/Vegetation_Bgc.cpp:416-417`). The documents neither list it as calibrated nor say it is fixed.

## The targets, as the documentation names them

Target values represent "the typical state of a mature ecosystem" for the community type (`docs_src/sphinx/source/calibration.rst:71-74`), computed where possible as the mean of a multi-year series of observations at the sentinel site, with the standard deviation kept for a later uncertainty analysis (`calibration.rst:76-81`). They are stored in `calibration_targets.py` (`calibration.rst:83-84`); the structure of that file is the subject of the page `calibration_targets_file.md`.

| Target (`calibration.rst`) | Meaning there | Resolution asked for | How the developers obtain it |
|---|---|---|---|
| INGPP, INNPP (`:89-96`) | GPP and NPP of vegetation **not limited by nutrient availability** | every plant functional type | fertilization experiments; otherwise a fertilization factor from the literature |
| GPP, NPP (`:98-102`) | GPP and NPP of mature vegetation under natural conditions | every plant functional type | multi-year observations; split between plant types by aboveground NPP from biomass |
| NUPTAKE (`:104-106`) | rate of nitrogen uptake by vegetation | by plant functional type | usually literature review |
| VEGC (`:108-113`) | vegetation carbon pools | every compartment (leaf, stem, root) of every plant type | biomass estimates, partitioning from literature where missing |
| VEGN (`:115-120`) | vegetation nitrogen pools | every compartment of every plant type | biomass estimates and C:N ratios |
| SOILC (`:125-126`) | soil carbon pools | separately for the fibric layer, the humic layer, and the top 1 m of mineral soil | not stated |
| ORGN (`:128-130`) | soil organic nitrogen | the organic layer and the top 1 m of mineral soil together | from soil carbon pools and C:N ratios |
| AVLN (`:132-134`) | soil available nitrogen | across the rooting depth only | not stated |

The fertilization factor, for sites without a fertilization experiment, "can vary from 1.25 to 1.5" according to the documentation (`calibration.rst:150-154`). It is the multiplier applied to observed GPP in control plots to estimate GPP without nitrogen limitation.

## The staged order

**The documentation prescribes three stages, in this order: vegetation without nitrogen limitation, vegetation with nitrogen limitation, soil** (`docs_src/sphinx/source/calibration.rst:230-269`). It calls this "a general description of the modeling steps that have been most successfully used for finding optimal parameter sets" (`calibration.rst:213-215`).

| Stage | Step | Module switches the documentation sets | Parameter adjusted | Target it is adjusted against | Direction stated | Cited at |
|---|---|---|---|---|---|---|
| 1. Vegetation, no N limitation | 1.1 | `NFEED=OFF`, `AVLN=OFF` | (none: setup) | | | `calibration.rst:232` |
| | 1.2 | same | Cmax | INGPP, for every plant functional type | increasing Cmax increases GPP | `calibration.rst:234-235` |
| 2. Vegetation, with N limitation | 2.1 | `NFEED=ON`, `AVLN=ON` | (none: setup) | | | `calibration.rst:240` |
| | 2.2 | same | Nmax and $Nup_{mic}$ (`micbnup`) | GPP and AVLN | increasing Nmax should increase GPP; increasing $Nup_{mic}$ should decrease both GPP and AVLN | `calibration.rst:242-244` |
| | 2.3 | same | Krb | NPP (the ratio of GPP to NPP) | increasing Krb increases respiration and decreases NPP | `calibration.rst:246-249` |
| | 2.4 | same | Cfall | VEGC | "with minimal adjustment to Krb", because VEGC depends on both | `calibration.rst:251-254` |
| | 2.5 | same | Nfall | VEGN | vegetation N is uptake minus litterfall | `calibration.rst:256-257` |
| 3. Soil | 3.1 | not stated | the four Kdc rates | soil carbon stocks | see the pool-to-layer mapping below | `calibration.rst:262-269` |

For the soil stage the documentation maps decomposition rates to the layer each one mostly moves (`calibration.rst:263-269`):

| Rate | Parameter file name | Soil carbon target it mostly affects |
|---|---|---|
| Kdc of raw material | `kdcrawc` | the fibric layer, "dominated by raw and active carbon pools" |
| Kdc of active organic matter | `kdcsoma` | "primarily fibric and humic carbon pools" |
| Kdc of the physically resistant pool | `kdcsompr` | "primarily the humic and mineral pools" |
| Kdc of the chemically resistant pool | `kdcsomcr` | not stated; the mineral layer is described as "dominated by pools of slower turnover" |

Why stage 1 comes first, in the documentation's words: maximum assimilation "is reached when plants are exposed to no significant limitation in nutrient availability. For this reason, Cmax is calibrated with nitrogen feedback off" (`calibration.rst:146-149`).

### What the two switches do in the source

- **`nfeed`.** With nitrogen feedback off, the model sets actual GPP and NPP equal to their not-nitrogen-limited values: `del_a2v.gpp[i] = del_a2v.ingpp[i]` and `del_a2v.npp[i] = del_a2v.innpp[i]` (`src/Vegetation_Bgc.cpp:734-738`). The nitrogen uptake, resorption and limitation code runs only inside `if(nfeed)` (`src/Vegetation_Bgc.cpp:491-492`), and vegetation nitrogen pools change only inside `if(nfeed)` (`src/Vegetation_Bgc.cpp:750-760`). So in stage 1 the quantity called GPP and the quantity called INGPP are the same number, which is why Cmax can be fitted to INGPP alone.
- **`avlnflg`.** It is passed, with `nfeed` and `baseline`, to `soilbgc.prepareIntegration(...)` each month (`src/Cohort.cpp:742-743`). Its effect inside the soil nitrogen code belongs to the soil biogeochemistry topic of this wiki and is not restated here.

Both can be changed per stage in `config/config.js` (`stage_settings`, where the shipped `eq` block has `"nfeed": true` and `"avlnflg": true`, `config/config.js:75-84`), or during a run in calibration mode with the commands `nfeed on|off` and `avln on|off` (`src/CalController.cpp:77-79`, `:89-91`), or at a given simulation year from the directives file (`config/calibration_directives.txt:9`).

## Run lengths

| Statement | Value | Cited at |
|---|---|---|
| Equilibrium run while vegetation parameters are calibrated | "e.g. 200 to 500 years" | `docs_src/sphinx/source/calibration.rst:225-226` |
| Equilibrium run for soil calibration | "typically requires several thousand years" | `calibration.rst:227-228` |
| Reason for the difference | "biogeochemical turn-overs in the vegetation are faster than in the soil" | `calibration.rst:222-225` |
| Optimization demo (stage 1, `cmax` against INGPP, community type 6) | `--pr-yrs 100 --eq-yrs 200 --sp-yrs 0 --tr-yrs 0 --sc-yrs 0` | `mads_calibration/ca-config-demo.yaml:52` |
| Sensitivity demo (same stage) | `--pr-yrs 100 --eq-yrs 200 --sp-yrs 0 --tr-yrs 0 --sc-yrs 0` | `mads_calibration/sa-demo-config.yaml:77` |
| Example in the directives file | `"quitat": 1500`, and module switches at year 530 | `config/calibration_directives.txt:8-9` (both commented out, given as examples) |

So the only fully specified run length in the documents is the demo's: 100 pre-run years followed by 200 equilibrium years, with spin-up, transient and scenario stages off. No document gives an exact length for the soil stage beyond "several thousand years".

## How equilibrium is judged

The conceptual guide gives only the definition, steady state under a constant environment (`docs_src/sphinx/source/calibration.rst:65-67`). The numeric criteria are in the automated workflow.

The README says: "After sensitivity is finished, it is important to check for equilibrium. The `equilibrium_check.py` is under development to check for it. This script filters model outputs that do not satisfy the equilibrium criteria defined in the script" (`mads_calibration/README.md:69-71`). That script does the following for each sample run:

| Step | What the script does | Cited at |
|---|---|---|
| Window | keeps the last 30 years of the equilibrium-stage yearly output (`neqy = 30`) | `mads_calibration/equilibrium_check.py:40`, `:84` |
| Aggregation | sums the variable over plant functional types for each year | `equilibrium_check.py:88` |
| Variability | coefficient of variation in percent, $cv = 100\,\sigma/\mu$, over the window | `equilibrium_check.py:90` |
| Trend | linear regression of the yearly sums on year: slope and p-value | `equilibrium_check.py:92` |
| "Equilibrium check" | **fails if $|cv| > 15$** | `equilibrium_check.py:93-95` |
| "Stability check" | if $p < 0.1$, **fails if $|slope| > 0.001 \times$ the sum of the target values** | `equilibrium_check.py:96-108` |
| Distance to target | mean of the last 10 years per plant type (`ncaly = 10`), then RMSE and a target-weighted RMSE against the targets | `equilibrium_check.py:41`, `:111-116` |
| Filtering | drops the failed samples from the parameter and result tables | `equilibrium_check.py:126-131` |

The same three statistics are computed by the Python package: `pyddt.util.metrics.eq_quality` takes the last 30 equilibrium years of yearly output and returns slope, p-value and coefficient of variation per variable, per plant type, or per plant type and compartment (`pyddt/src/pyddt/util/metrics.py:19-34`, `:40-72`). It is labelled "Draft ... experimenting with measuring eq state" (`pyddt/src/pyddt/util/metrics.py:15-17`). The post-hoc analysis tool applies thresholds with the same default numbers, `cv_lim=15`, `p_lim=0.1`, `slope_lim=0.001` (`mads_calibration/SA_post_hoc_analysis.py:1252`).

**The comparison value is a multi-year mean, not the last year.** The script averages the last decade (`equilibrium_check.py:111`), in line with the conceptual guide's description of a target as "the mean of a multi-year time series" (`calibration.rst:78-79`). In calibration mode the option `--last-n-json` exists for the same purpose: its help text says it lets the model write several yearly files "in case we need to do some averaging over the last few years" (`src/ArgHandler.cpp:51-58`).

## The automated workflow (MADS assisted calibration)

The tutorial calls this "a new and evolving approach" that "generally follows the conceptual outline" above "but with some portions being done iteratively and or in an automated fashion" (`docs_src/sphinx/source/examples_and_tutorials/mads_assisted_calibration.rst:12-15`). It has two parts: a sensitivity analysis, then an optimization by the MADS library (`mads_assisted_calibration.rst:47-50`, `:116`).

**A full calibration is many passes, one per stage of the staged order.** The tutorial says a new site "will involve going through this flow chart many times with different config files and settings that increase the ecosystem complexity" (`mads_assisted_calibration.rst:50-53`). The README gives the coarse order: "First, we calibrate above-ground carbon and nitrogen fluxes, and then we calibrate below-ground stocks" (`mads_calibration/README.md:39`).

| Element | What the documents say | Cited at |
|---|---|---|
| Objective | match "mean annual observed values during the equilibrium run period" of above- and below-ground carbon and nitrogen stocks and fluxes | `mads_calibration/README.md:4` |
| Above-ground parameters | `cmax`, `nmax`, `krb` (leaf, stem, root), `cfall` (leaf, stem, root), `nfall` (leaf, stem, root) | `README.md:6-12` |
| Below-ground parameters | `micbnup`, `kdcraw`, `kdcactive`, `kdcpr`, `kdccr` | `README.md:15-21` |
| Above-ground targets | GPP, NPP, VegC (leaf, stem, root), VegN (leaf, stem, root) | `README.md:24-29` |
| Below-ground targets | Shallow C, Deep C, MineralSumC, AvailSumN | `README.md:32-37` |
| Initial guess | "usually comes from the previous values for a similar vegetation community type"; the sensitivity analysis can improve it | `README.md:39` |
| Purpose of the sensitivity analysis | "to see if targets are included in the range of modeled target values" | `README.md:39` |
| Sensitivity outputs | `sample_matrix.csv`, `targets.csv`, `param_props.csv`, `results.csv` | `mads_assisted_calibration.rst:91-97` |
| Equilibrium check | done on the sensitivity samples before optimization | `mads_assisted_calibration.rst:99-102`; `README.md:69-71` |
| Optimization | minimize the discrepancy between model outputs and targets; result is an optimal parameter set plus metadata | `mads_assisted_calibration.rst:111-122` |
| Convergence test | several optimizations from randomly perturbed initial guesses (10 in the example, `tolOF=0.01`, `tolOFcount=4`) | `README.md:39`, `:96-107` |

### How a stage is selected: `calib_mode`

Both demo configs carry a key `calib_mode` that sets the module switches of the equilibrium stage (`mads_calibration/ca-config-demo.yaml:24-29`, `mads_calibration/sa-demo-config.yaml:44-49`):

| `calib_mode` value | Effect stated in the config comment | What the driver code does |
|---|---|---|
| `False`, `None` or `0` | the model default, "dsl and nfeed on for eq, sp, tr, sc stages" | no change to the config |
| `GPPAllIgnoringNitrogen` | "turns dsl and nfeed OFF for eq stage" | sets `stage_settings.eq.dsl = False` and `stage_settings.eq.nfeed = False` (`pyddt/src/pyddt/drivers/madstem.py:198-200`; same in `pyddt/src/pyddt/drivers/sensitivity.py:858-861`) |
| `VEGC` or `NPPAll` | "turns dsl and nfeed ON for eq (and subsequent) stages" | sets both to `True` for the `eq` stage (`madstem.py:203-205`; `sensitivity.py:864-866`) |

The comparison is case-insensitive (`madstem.py:198`). Both drivers also force `output_nc_eq = 1`, so the equilibrium stage writes NetCDF output for the comparison (`madstem.py:192`; `sensitivity.py:855`). **The automated workflow therefore reads NetCDF output of the equilibrium stage, not the calibration-mode JSON files.**

### The worked first stage in the demo configs

The demo is stage 1 of the staged order for community type 6 (`cmtnum: 6`, `ca-config-demo.yaml:49`):

| Setting | Value | Cited at |
|---|---|---|
| Parameters | `cmax` for plant functional types 0 to 6 (seven values) | `ca-config-demo.yaml:56`, `:61` |
| Target | `GPPAllIgnoringNitrogen` | `ca-config-demo.yaml:33-34` |
| Module mode | `calib_mode: GPPAllIgnoringNitrogen` | `ca-config-demo.yaml:29` |
| Run | 100 pre-run years, 200 equilibrium years, nothing else | `ca-config-demo.yaml:52` |
| Initial guess and prior | one value and one `Uniform(lower, upper)` per parameter, "generally suggested by the preceding sensitivity analysis" | `ca-config-demo.yaml:63-82` |
| Sensitivity sampling | Latin hypercube (`sampling_method: lhc`), each parameter perturbed by 10 percent around its seed value (`percent_diffs`), or explicit bounds (`p_bounds`) as a mutually exclusive alternative | `sa-demo-config.yaml:29-35`, `:53` |
| Sample count in the demo | `N_samples: 5` | `sa-demo-config.yaml:11` |
| Seed parameters | read from the `parameters` directory named by `seed_path` | `sa-demo-config.yaml:4`; `ca-config-demo.yaml:15` |

The README shows the result format of a successful run of this stage: an objective function value and eight fitted `cmax` values (`mads_calibration/README.md:87-92`).

## Where the documentation and the source disagree, or the documentation is out of date

Reported plainly, with what the source at this commit does.

1. **The value of $Kr_a$.** The guide prints it as "$-8.06e10^5$" (`docs_src/sphinx/source/calibration.rst:168`). The parameter file holds `-8.06e-05` (`parameters/cmt_calparbgc.txt:293`, for community type 21). The file is what the model reads, so the value is $-8.06 \times 10^{-5}$; the guide's rendering is a typographical error.
2. **Two decomposition-rate names are misspelled in the guide's table.** It lists "kdscoma, kdcsomapr" (`calibration.rst:33`); the names in the parameter file and the source are `kdcsoma` and `kdcsompr` (`parameters/cmt_calparbgc.txt:300-301`; `src/Soil_Bgc.cpp:387-388`). The README uses a third set of names, `kdcraw`, `kdcactive`, `kdcpr`, `kdccr` (`mads_calibration/README.md:18-21`), which are not the file's names either.
3. **The location of the targets file.** The guide says it is "in the calibration directory" (`calibration.rst:83-84`), the README links `calibration/calibration_targets.py` (`README.md:4`), and `equilibrium_check.py` adds `/work/calibration` to its import path (`mads_calibration/equilibrium_check.py:17-18`). At this commit there is no top-level `calibration/` directory in the repository; the file is `pyddt/src/pyddt/calibration/calibration_targets.py`.
4. **Scripts the README names that are not in the repository.** `run_mads_sensitivity.py` (`README.md:63-65`) and `post_run.py` (`README.md:107`) are not tracked files at this commit; the tracked files are `mads_calibration/SA_setup_and_run.py`, which the tutorial names instead (`mads_assisted_calibration.rst:86-87`), and `mads_calibration/post_runs.py`. `equilibrium_check.py` imports a module `TEM` from `/work/mads_calibration` (`equilibrium_check.py:20-21`) and no `TEM.py` is tracked there. The equilibrium criteria on this page are therefore read from a script that, as committed, depends on a file that is absent; the README itself calls it "under development" (`README.md:71`).
5. **Which switches stage 1 turns off.** The guide says `NFEED=OFF` and `AVLN=OFF` (`calibration.rst:232`). The automated drivers turn off `nfeed` and `dsl` for the equilibrium stage and do not touch `avlnflg` (`pyddt/src/pyddt/drivers/madstem.py:199-200`). The two descriptions of stage 1 are not the same configuration.
6. **The sense of the p-value test differs between two tools.** In `equilibrium_check.py` a low p-value ($p < 0.1$) is the condition for applying the slope test, and the run fails only if the slope is also too large (`equilibrium_check.py:96-108`). In `SA_post_hoc_analysis.equilibrium_check` a sample passes only if `p < p_lim`, and the coefficient of variation is multiplied by 100 before the comparison with `cv_lim` (`mads_calibration/SA_post_hoc_analysis.py:1311-1318`), although `eq_quality` already returns it in percent (`pyddt/src/pyddt/util/metrics.py:27`). Both are stated here as the code reads; neither was run.
7. **"NPP" in the README.** The README's target table expands NPP as "Nitrogen Primary Productivity" (`README.md:27`); the targets file describes it as NPP with nitrogen limitation, in g/m2/year (`pyddt/src/pyddt/calibration/calibration_targets.py:13`).

## What an adapter should take from this page

- The developers' procedure is **sequential and conditional on module switches**: `cmax` is fitted with nitrogen feedback off against the not-nitrogen-limited GPP target, and only then are `nmax`, `micbnup`, `krb`, `cfall`, `nfall` fitted with it on, and the four `kdc*` rates last. A single joint sweep of all 18 lines of `cmt_calparbgc.txt` against all targets is not what their documents describe.
- The **targets are equilibrium-stage means** over the last years of a run under constant climate, not transient-stage values.
- The **run length depends on the stage**: a few hundred equilibrium years for vegetation parameters, several thousand for soil pools.
- **Equilibrium is checked before a run is scored**, with a coefficient of variation limit of 15 percent and a slope limit of 0.1 percent of the target per year over the last 30 years in the developers' script.
