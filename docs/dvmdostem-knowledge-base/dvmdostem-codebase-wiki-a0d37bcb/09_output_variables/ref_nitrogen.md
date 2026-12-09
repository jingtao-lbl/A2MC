**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Reference for the 18 nitrogen output variables of `config/output_spec.csv`: soil and vegetation nitrogen pools, uptake, resorption, litterfall nitrogen, mineralization, immobilization, inputs and losses, with the model variable and the line of `src/Runner.cpp` each is written from; and the one name the writer handles that is not in the table.
**Last verified:** 2026-11-20

# Reference: nitrogen

## How to read an entry

Each entry starts with the row of `config/output_spec.csv`, copied by a script from the file. A switch cell is shown as `(empty)` (available, off), `invalid` (not supported) or `forced` (always on); see [output_system.md](output_system.md), section 2.

The table under it has one line per branch of the variable's block in `Runner::output_netCDF`. `m_` is the monthly copy of a model variable and `y_` the yearly copy; the monthly file is written from `m_`, the yearly file from `y_`. Line numbers are of `src/Runner.cpp` unless a file is named; "Write at" gives the monthly and the yearly call.

Objects: `cohort.bd[ip]` is the biogeochemistry data of PFT `ip`; `cohort.bdall` is the same structure for the whole pixel.

**Kind.** "Flux, summed": the yearly value is the sum of the twelve monthly values (src/BgcData.cpp:113-147, 310-333). "Pool, end of period": the yearly value is the December value (src/BgcData.cpp:74-88, 403-433).

**Style.** "Buffered" branches push the value to `outhold` and write when `output_this_timestep` is true; "direct" branches write one period at once at index `month_timestep` or `year`. See [output_system.md](output_system.md), section 4.4. The values in the file are the same either way.

No variable on this page has a daily branch; the Daily cell is `invalid` for all of them.

## Soil nitrogen pools

### AVLN

- **Row of `config/output_spec.csv`:** `AVLN`, "Soil available nitrogen"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:417, 431). The pixel total adds only layers whose value is not negative (src/BgcData.cpp:388-390).
- **Style:** buffered.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.avln[il]` | 1192, 1204 | 1197 / 1209 |
| none (pixel total) | `cohort.bdall->m_soid.avlnsum` | 1218, 1227 | 1221 / 1230 |

### ORGN

- **Row of `config/output_spec.csv`:** `ORGN`, "Soil organic nitrogen"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:416, 432). The pixel total adds only layers whose value is not negative (src/BgcData.cpp:385-387).
- **Style:** buffered.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.orgn[il]` | 4008, 4020 | 4013 / 4025 |
| none | `cohort.bdall->m_soid.orgnsum` | 4034, 4043 | 4037 / 4046 |

## Vegetation and dead nitrogen pools

### VEGNSTR

- **Row of `config/output_spec.csv`:** `VEGNSTR`, "Vegetation biomass structural nitrogen"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** pool, end of period; the yearly value is the December value (src/BgcData.cpp:78, 82).
- **Style:** direct.
- The three branches that loop over PFTs take only PFTs with `cohort.cd.m_veg.vegcov[ip] > 0` (6406, 6429, 6450); other entries stay at zero (6403-6404, 6426-6427, 6446-6447).
- Compartment index: 0 leaf, 1 stem, 2 root (include/cohortconst.h:9).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_vegs.strn[ipp]` | 6409-6410 | 6416 / 6420 |
| PFT | `cohort.bd[ip].m_vegs.strnall` | 6430-6431 | 6436 / 6440 |
| compartment | sum over `ip` of `cohort.bd[ip].m_vegs.strn[ipp]` | 6451-6452 | 6458 / 6462 |
| none | `cohort.bdall->m_vegs.strnall` | 6469, 6473 | 6469 / 6473 |

### VEGNLAB

- **Row of `config/output_spec.csv`:** `VEGNLAB`, "Vegetation biomass labile nitrogen"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:81).
- **Style:** direct.
- The block has one branch, for neither PFT nor compartment (6378). Labile nitrogen is one value per PFT in the model (`m_vegs.labn` is a scalar, src/BgcData.cpp:81), and the writer offers only the pixel total.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_vegs.labn` | 6381, 6385 | 6381 / 6385 |

### VEGNTOT

- **Row of `config/output_spec.csv`:** `VEGNTOT`, "Total vegetation biomass nitrogen (structural and labile)"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:84).
- **Style:** buffered. The block has one branch, for neither PFT nor compartment (6344).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_vegs.nall` | 6347, 6356 | 6350 / 6359 |

### DEADN

- **Row of `config/output_spec.csv`:** `DEADN`, "Standing dead nitrogen"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:86). **The units cell says `g/m2/time`, but the variable is a pool:** the yearly value is assigned from the December value, not summed. `DEADC`, its carbon twin, has `g/m2` (config/output_spec.csv:17).
- **Style:** direct.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_vegs.deadn` | 1645, 1649 | 1645 / 1649 |

### DWDN

- **Row of `config/output_spec.csv`:** `DWDN`, "Dead woody debris nitrogen"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:421). **The units cell says `g/m2/time`, but the variable is a pool**, as for `DEADN`.
- **Style:** direct.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_sois.wdebrisn` | 1911, 1915 | 1911 / 1915 |

## Plant nitrogen fluxes

### NUPTAKEST

- **Row of `config/output_spec.csv`:** `NUPTAKEST`, "Structural nitrogen uptake by vegetation"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:125, 147).
- **Style:** buffered.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_soi2v.snuptake[ipp]` | 3886-3887 | 3895 / 3904 |
| PFT | `cohort.bd[ip].m_soi2v.snuptakeall` | 3915-3916 | 3923 / 3932 |
| compartment | sum over `ip` of `cohort.bd[ip].m_soi2v.snuptake[ipp]` | 3944-3945 | 3953 / 3962 |
| none | `cohort.bdall->m_soi2v.snuptakeall` | 3971, 3980 | 3974 / 3983 |

### NUPTAKELAB

- **Row of `config/output_spec.csv`:** `NUPTAKELAB`, "Labile nitrogen uptake by vegetation"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:146).
- **Style:** buffered.
- The two branches with a compartment are stubs that write nothing (3809-3813, 3842-3844), which agrees with the `invalid` Compartments cell. The source says labile uptake "will need to be made accessible by PFT compartment" (3811-3812).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT | `cohort.bd[ip].m_soi2v.lnuptake` | 3820-3821 | 3828 / 3836 |
| none | `cohort.bdall->m_soi2v.lnuptake` | 3849, 3858 | 3852 / 3861 |

### INNUPTAKE

- **Row of `config/output_spec.csv`:** `INNUPTAKE`, "Nitrogen uptake without limitation"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:145).
- **Style:** direct.
- The two branches with a compartment are stubs that write nothing (2709-2713, 2732-2734), which agrees with the `invalid` Compartments cell.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT | `cohort.bd[ip].m_soi2v.innuptake` | 2719-2720 | 2724 / 2728 |
| none | `cohort.bdall->m_soi2v.innuptake` | 2739, 2743 | 2739 / 2743 |

### NRESORPTION

- **Row of `config/output_spec.csv`:** `NRESORPTION`, "Nitrogen resorption"; units `??`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:122, 139). The units cell is the placeholder `??`; the source gives no unit for this variable at the lines read. It is accumulated the same way as the other nitrogen fluxes, whose unit is `g/m2/time`.
- **Style:** direct.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_v2v.nresorb[ipp]` | 3731-3732 | 3737 / 3741 |
| PFT | `cohort.bd[ip].m_v2v.nresorball` | 3750-3751 | 3755 / 3759 |
| compartment | sum over `ip` of `cohort.bd[ip].m_v2v.nresorb[ipp]` | 3770-3771 | 3776 / 3780 |
| none | `cohort.bdall->m_v2v.nresorball` | 3787, 3791 | 3787 / 3791 |

### LFVN

- **Row of `config/output_spec.csv`:** `LFVN`, "Nitrogen litterfall from vascular plant functional types"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:124, 135).
- **Style:** direct.
- Every branch takes only PFTs with `cohort.cd.m_veg.nonvascular[ip] == 0` (3171, 3193, 3214, 3236); the entries of non-vascular PFTs stay at zero (3167-3168, 3190, 3210-3211).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_v2soi.ltrfaln[ipp]` | 3173-3174 | 3180 / 3184 |
| PFT | `cohort.bd[ip].m_v2soi.ltrfalnall` | 3194-3195 | 3200 / 3204 |
| compartment | sum over vascular `ip` of `cohort.bd[ip].m_v2soi.ltrfaln[ipp]` | 3216-3217 | 3223 / 3227 |
| none | sum over vascular `ip` of `cohort.bd[ip].m_v2soi.ltrfalnall` | 3237-3238 | 3243 / 3247 |

### LFNVN

- **Row of `config/output_spec.csv`:** `LFNVN`, "Nitrogen litterfall from non-vascular plant functional types"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:137). `mossdeathn` is accumulated from the `ltrfaln` of PFTs whose `nonvascular` flag is greater than zero (src/Vegetation_Bgc.cpp:814-815).
- **Style:** buffered.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_v2soi.mossdeathn` | 2999, 3008 | 3002 / 3011 |

## Soil nitrogen fluxes

### NETNMIN

- **Row of `config/output_spec.csv`:** `NETNMIN`, "Net soil nitrogen mineralization"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** flux, summed (src/BgcData.cpp:323, 327). The monthly pixel total is the sum of the per-layer values (src/BgcData.cpp:301).
- **Style:** buffered.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_soi2soi.netnmin[il]` | 3413, 3426 | 3418 / 3431 |
| none | `cohort.bdall->m_soi2soi.netnminsum` | 3440, 3449 | 3443 / 3452 |

### NIMMOB

- **Row of `config/output_spec.csv`:** `NIMMOB`, "Soil nitrogen immobilization"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** flux, summed (src/BgcData.cpp:324, 328). The monthly pixel total is the sum of the per-layer values (src/BgcData.cpp:302).
- **Style:** direct.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_soi2soi.nimmob[0]` onward, `MAX_SOI_LAY` values | 3474, 3478 | 3474 / 3478 |
| none | `cohort.bdall->m_soi2soi.nimmobsum` | 3486, 3490 | 3486 / 3490 |

### NINPUT

- **Row of `config/output_spec.csv`:** `NINPUT`, "Soil nitrogen inputs"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:332).
- **Style:** direct.
- The by-layer branch is a stub that writes nothing (3507-3509), which agrees with the `invalid` Layers cell.
- **The value written is never computed.** No line of `src/` or `include/` assigns the monthly member `m_a2soi.avlninput`: it keeps its constructor value (include/fluxes.h:277), which is 0.0 (include/errorcode.h:41), and the yearly member only sums it (src/BgcData.cpp:332). The output is therefore a constant zero at this commit.
- The variable written is the input of available nitrogen, `avlninput`. The model also accumulates an input of organic nitrogen, `y_a2soi.orgninput` (src/BgcData.cpp:330); the writer does not add it to `NINPUT`.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_a2soi.avlninput` | 3514, 3518 | 3514 / 3518 |

### NLOST

- **Row of `config/output_spec.csv`:** `NLOST`, "Soil nitrogen losses"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed; computed in the writer as the sum of two fluxes that are each summed over the period (src/BgcData.cpp:331, 333).
- **Style:** buffered.
- **Only the `avlnlost` part leaves a pool.** The `orgnlost` part is integrated and reported (src/Integrator.cpp:506, 629) but subtracted from no pool: the block that would take it out of `orgn` is commented out (src/Soil_Bgc.cpp:970-990). It is nonzero only in a stage with the `baseline` switch on, in a month when the soil's organic nitrogen exceeds what its carbon holds at `nmincnsoil` (src/Soil_Bgc.cpp:749-763). In such a stage `NLOST` is larger than the nitrogen that leaves the soil pools, so it cannot close a budget on its own; see [soil_nitrogen.md](../05_soil_bgc/soil_nitrogen.md), section "Organic nitrogen: `orgnlost` and the `baseline` branch", and "Closing a nitrogen budget from these files" below.

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_soi2l.avlnlost + cohort.bdall->m_soi2l.orgnlost` (yearly: the same two with `y_`) | 3537-3538, 3548-3549 | 3542 / 3553 |

### NDRAIN

- **Row of `config/output_spec.csv`:** `NDRAIN`, "[UNIMPLEMENTED]Available nitrogen loss from drainage"; units `g/m2/time`; data type `double`. Switch cells: Yearly invalid; Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Finding: this variable is never written.** The block exists (3361-3395) but every branch is a stub: the by-layer monthly write is commented out (3372), the by-layer yearly branch holds only `/*** STUB ***/` (3375), and the total branches declare `double ndrain = 0` and never pass it to a write call (3381-3392). The model variable the commented line names is `cohort.soilbgc.bdall->m_soi2l.ndrain[0]`.
- The table agrees: the description begins `[UNIMPLEMENTED]` and all three time-step cells are `invalid`, so with the shipped table no file is created for it. If a user overwrote a time-step cell with other text, a file would be created (see [output_system.md](output_system.md), section 2.1) and would stay at its fill value.

## A name the writer handles that the table does not have: NREQ

`Runner::output_netCDF` looks up the name `NREQ` (3686) between the blocks for `NPP` and `NRESORPTION`. There is no `NREQ` row in `config/output_spec.csv`, so with the shipped table the block never runs. What it would do, as the code reads:

- With a compartment: it copies `cohort.vegbgc[ip].tmp_vegs.nreq[ipp]` into an array declared `[NUM_PFT][NUM_PFT_PART]` (3695-3701) and writes it with `output_nc_5dim` at `month_timestep` with counts `NUM_PFT_PART, NUM_PFT` (3702). The array is indexed PFT first, while the file's dimension order is compartment first (src/ModelData.cpp:546-550) and every other five-dimensional variable fills `[ipp][ip]`. The block does not test `monthly` or `yearly`.
- Without a compartment: it declares an array and writes nothing (3705-3708).

A user who adds an `NREQ` row to the table should not rely on the result without checking it against a run.

## Closing a nitrogen budget from these files

A whole-pixel nitrogen budget from these outputs sums the pools `AVLN` and `ORGN` (pixel totals, which add only layers whose value is not negative, src/BgcData.cpp:385-390), `VEGNTOT` (structural plus labile), `DEADN` and `DWDN`, and compares the pool sum's change with `NINPUT` minus `NLOST`. At this commit that comparison cannot close, and its residual does not identify a cause, because of the following routes. Each is documented with its lines on the page named.

| Route | Effect on the pools | In an output? | Where documented |
|---|---|---|---|
| `NINPUT` is never computed | a constant zero (`avlninput` is never assigned) | the output reads zero | `NINPUT` above |
| Organic nitrogen deposited from fire, `bd->m_a2soi.orgninput` | added to the organic pool of layer 0 (src/Soil_Bgc.cpp:965-967); its only assignment is from fire emissions, `fd->fire_a2soi.orgn/12.` (src/Soil_Bgc.cpp:202-204) | no: `NINPUT` carries `avlninput` only | `NINPUT` above |
| `orgnlost` of the `baseline` branch | none: subtracted from no pool | yes, inside `NLOST` | `NLOST` above |
| Net mineralization in a layer with no root litter | leaves `orgn` and arrives in no pool (src/Soil_Bgc.cpp:963, 1019-1025) | no: that layer's `netnmin` is set to zero before it is written | [soil_nitrogen.md](../05_soil_bgc/soil_nitrogen.md), "Available nitrogen" |
| Plant extraction assigned to a layer with no root litter | reaches the plant and is not subtracted from the layer's available nitrogen (src/Soil_Bgc.cpp:1019-1025) | no | [soil_nitrogen.md](../05_soil_bgc/soil_nitrogen.md), "Available nitrogen" |
| A non-vascular type's extraction | split over layers with `fracnuptake[]`, which the source never assigns for such a type (src/Vegetation_Bgc.cpp:495-511, 824-834), so what leaves the soil is not tied to the type's uptake | no | [nitrogen_uptake_and_limitation.md](../03_vegetation_bgc/nitrogen_uptake_and_limitation.md), section 9, note 6 |
| Nitrogen leaving with woody-debris respiration | leaves `wdebrisn` and enters no pool (src/Soil_Bgc.cpp:1030-1033) | no | [soil_nitrogen.md](../05_soil_bgc/soil_nitrogen.md), "Wood debris nitrogen" |
| The standing-dead derivative and the dead-to-debris flux | the dead pools change by private members the source never assigns, and the per-type dead-to-debris flux is not reset when it stops applying | no | [allocation_litterfall_and_pools.md](../03_vegetation_bgc/allocation_litterfall_and_pools.md), section 9, notes 1 and 2 |

Two consequences follow from the table, as arithmetic on the cited lines. With the `avlnflg` switch on, `avlnlost` is a drainage and runoff loss limited to what is available (src/Soil_Bgc.cpp:712-739), so every term of `NLOST` is zero or positive while `NINPUT` is zero: a rise in the pool sum over a period is nitrogen entering the pools through a route that no input output reports, and its size is a lower bound on that route's net gain. And because `NLOST` includes `orgnlost`, the pool change minus (`NINPUT` minus `NLOST`) overstates that gain by the period's `orgnlost` in a stage with `baseline` on.

## Checks a user of these files can make

- **Yearly flux equals the sum of the monthly file** for `NUPTAKEST`, `NUPTAKELAB`, `INNUPTAKE`, `NRESORPTION`, `LFVN`, `LFNVN`, `NETNMIN`, `NIMMOB`, `NINPUT`, `NLOST`.
- **Yearly pool equals the twelfth monthly value** for `AVLN`, `ORGN`, `VEGNSTR`, `VEGNLAB`, `VEGNTOT`, `DEADN`, `DWDN`.
- **Total plant uptake is not an output variable.** The developers' targets file has a target `Nuptake` whose NetCDF name is recorded as `'?'` (pyddt/src/pyddt/calibration/calibration_targets.py:14), and the tool that switches on the calibration variables leaves it out with the comment that the target "is the sum of sn and ln" (pyddt/src/pyddt/util/outspec.py:385-387). A user who wants it must add `NUPTAKEST` and `NUPTAKELAB`, both by PFT.
