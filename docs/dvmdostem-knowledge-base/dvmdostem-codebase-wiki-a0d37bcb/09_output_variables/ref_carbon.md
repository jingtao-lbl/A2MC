**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Reference for the 28 carbon output variables of `config/output_spec.csv`: productivity and respiration fluxes, litterfall carbon, vegetation, dead and soil carbon pools, with the model variable and the line of `src/Runner.cpp` each is written from.
**Last verified:** 2026-11-19

# Reference: carbon fluxes and carbon pools

## How to read an entry

Each entry starts with the row of `config/output_spec.csv`, copied by a script from the file, so the description and units are exact. A switch cell is shown as `(empty)` when the cell is empty (the option is available and off), `invalid` (not supported) or `forced` (always on). The meaning of the cells is on [output_system.md](output_system.md), section 2.

The table under it has one line per branch of the variable's block in `Runner::output_netCDF`. "Axes" is what the PFT, Compartments and Layers cells select. `m_` is the monthly copy of a model variable and `y_` the yearly copy; the monthly file is written from `m_`, the yearly file from `y_`. Two line numbers are given as `monthly / yearly`: the line of the call to `output_nc_3dim`, `output_nc_4dim` or `output_nc_5dim`. All line numbers are of `src/Runner.cpp` unless a file is named.

Objects: `cohort.bd[ip]` is the biogeochemistry data of PFT `ip`; `cohort.bdall` is the same structure summed over the PFTs of the pixel (the per-PFT values are added into it at src/Cohort.cpp:1280-1300); `cohort.ground` is the live layer stack.

**Kind.** "Flux, summed" means the yearly value is the sum of the twelve monthly values (src/BgcData.cpp:113-147 for vegetation fluxes, src/BgcData.cpp:310-333 for soil fluxes). "Pool, end of period" means the monthly value is the state at the end of the month and the yearly value is the December value (src/BgcData.cpp:74-88 for vegetation, src/BgcData.cpp:403-433 for soil).

**Style.** Every branch on this page is buffered (pushed to `outhold` and written when `output_this_timestep` is true), see [output_system.md](output_system.md), section 4.4.

No variable on this page has a daily branch; the Daily cell is `invalid` for all of them.

## Productivity

### GPP

- **Row of `config/output_spec.csv`:** `GPP`, "Gross primary productivity (positive value)"; units `g/m2/time`; data type `double`. Switch cells: Yearly y; Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:117, 130). This is the only variable switched on in the shipped table (Yearly cell `y`).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_a2v.gpp[ipp]` | 2172-2173 | 2180 / 2188 |
| PFT | `cohort.bd[ip].m_a2v.gppall` | 2199-2200 | 2207 / 2215 |
| compartment | sum over `ip` of `cohort.bd[ip].m_a2v.gpp[ipp]` | 2230-2231 | 2238 / 2246 |
| none (pixel total) | `cohort.bdall->m_a2v.gppall` | 2256, 2264 | 2258 / 2266 |

### INGPP

- **Row of `config/output_spec.csv`:** `INGPP`, "Gross primary productivity without nitrogen limitation"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:115, 128).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_a2v.ingpp[ipp]` | 2465-2466 | 2474 / 2483 |
| PFT | `cohort.bd[ip].m_a2v.ingppall` | 2495-2496 | 2504 / 2513 |
| compartment | sum over `ip` of `cohort.bd[ip].m_a2v.ingpp[ipp]` | 2525-2526 | 2534 / 2543 |
| none | `cohort.bdall->m_a2v.ingppall` | 2552, 2561 | 2555 / 2564 |

### NPP

- **Row of `config/output_spec.csv`:** `NPP`, "Net primary productivity"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:118, 131).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_a2v.npp[ipp]` | 3577-3578 | 3586 / 3595 |
| PFT | `cohort.bd[ip].m_a2v.nppall` | 3606-3607 | 3615 / 3624 |
| compartment | sum over `ip` of `cohort.bd[ip].m_a2v.npp[ipp]` | 3636-3637 | 3645 / 3654 |
| none | `cohort.bdall->m_a2v.nppall` | 3663, 3672 | 3666 / 3675 |

### INNPP

- **Row of `config/output_spec.csv`:** `INNPP`, "Net primary productivity without nitrogen limitation"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:116, 129).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_a2v.innpp[ipp]` | 2590-2591 | 2599 / 2608 |
| PFT | `cohort.bd[ip].m_a2v.innppall` | 2620-2621 | 2629 / 2638 |
| compartment | sum over `ip` of `cohort.bd[ip].m_a2v.innpp[ipp]` | 2650-2651 | 2660 / 2669 |
| none | `cohort.bdall->m_a2v.innppall` | 2678, 2687 | 2681 / 2690 |

## Respiration

### RG

- **Row of `config/output_spec.csv`:** `RG`, "Growth respiration"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:119, 132).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_v2a.rg[ipp]` | 4419-4420 | 4428 / 4437 |
| PFT | `cohort.bd[ip].m_v2a.rgall` | 4448-4449 | 4457 / 4466 |
| compartment | sum over `ip` of `cohort.bd[ip].m_v2a.rg[ipp]` | 4478-4479 | 4487 / 4496 |
| none | `cohort.bdall->m_v2a.rgall` | 4505, 4514 | 4508 / 4517 |

### RM

- **Row of `config/output_spec.csv`:** `RM`, "Maintenance respiration"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:120, 133).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_v2a.rm[ipp]` | 4643-4644 | 4653 / 4663 |
| PFT | `cohort.bd[ip].m_v2a.rmall` | 4675-4676 | 4683 / 4692 |
| compartment | sum over `ip` of `cohort.bd[ip].m_v2a.rm[ipp]` | 4705-4706 | 4714 / 4723 |
| none | `cohort.bdall->m_v2a.rmall` | 4733, 4742 | 4736 / 4745 |

### RHSOM

- **Row of `config/output_spec.csv`:** `RHSOM`, "Heterotrophic respiration"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** flux, summed (src/BgcData.cpp:316, 319-322).
- The pixel total `m_soi2a.rhsom` is the sum of the four per-pool sums over layers (src/BgcData.cpp:296-308). It does not include the respiration of woody debris, which is `RHDWD`.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_soi2a.rhrawc[il] + m_soi2a.rhsoma[il] + m_soi2a.rhsompr[il] + m_soi2a.rhsomcr[il]` | 4573-4576, 4588-4591 | 4581 / 4596 |
| none | `cohort.bdall->m_soi2a.rhsom` | 4605, 4614 | 4608 / 4617 |

### RHDWD

- **Row of `config/output_spec.csv`:** `RHDWD`, "Dead woody debris heterotrophic respiration"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:311).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_soi2a.rhwdeb` | 4537, 4546 | 4540 / 4549 |

### RECO

- **Row of `config/output_spec.csv`:** `RECO`, "Summed ecosystem respiration"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed; computed in the writer as the sum of four fluxes that are each summed over the period.
- The source lists the terms as "RHSOM, RHDWD, RM, RG" and notes "Needs CH4OXID added when methane is merged" (4366-4367).

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_soi2a.rhsom + m_soi2a.rhwdeb + m_v2a.rmall + m_v2a.rgall` (yearly: the same four with `y_`) | 4371-4374, 4386-4389 | 4379 / 4394 |

## Litterfall carbon

### LFVC

- **Row of `config/output_spec.csv`:** `LFVC`, "Carbon litterfall from vascular plant functional types"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:123, 134).
- Every branch takes only PFTs with `cohort.cd.m_veg.nonvascular[ip] == 0` (3034, 3066, 3096, 3127). In the by-PFT files the entries of non-vascular PFTs are never assigned.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_v2soi.ltrfalc[ipp]` | 3036-3037 | 3046 / 3055 |
| PFT | `cohort.bd[ip].m_v2soi.ltrfalcall` | 3067-3068 | 3076 / 3085 |
| compartment | sum over vascular `ip` of `cohort.bd[ip].m_v2soi.ltrfalc[ipp]` | 3098-3099 | 3108 / 3117 |
| none | sum over vascular `ip` of `cohort.bd[ip].m_v2soi.ltrfalcall` | 3128-3129 | 3137 / 3146 |

### LFNVC

- **Row of `config/output_spec.csv`:** `LFNVC`, "Carbon litterfall from non-vascular plant functional types"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed (src/BgcData.cpp:136).
- `mossdeathc` is accumulated per PFT from that PFT's `ltrfalc` at src/Vegetation_Bgc.cpp:808 and added into `bdall` at src/Cohort.cpp:1300. The developers' calibration target `MossDeathC` is compared with this variable (see [calibration_target_variables.md](calibration_target_variables.md)).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_v2soi.mossdeathc` | 2968, 2977 | 2971 / 2980 |

## Vegetation and dead carbon pools

### VEGC

- **Row of `config/output_spec.csv`:** `VEGC`, "Total vegetation biomass carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments (empty); Layers invalid.
- **Kind:** pool, end of period; the yearly value is the December value (src/BgcData.cpp:74-83).
- The three branches that loop over PFTs take only PFTs with `cohort.cd.m_veg.vegcov[ip] > 0` (6220, 6253, 6284); other entries stay at the zero the arrays are created with (6216-6217).
- Compartment index: 0 leaf, 1 stem, 2 root (include/cohortconst.h:9).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| PFT and compartment | `cohort.bd[ip].m_vegs.c[ipp]` | 6223-6224 | 6233 / 6242 |
| PFT | `cohort.bd[ip].m_vegs.call` | 6254-6255 | 6263 / 6272 |
| compartment | sum over `ip` of `cohort.bd[ip].m_vegs.c[ipp]` | 6285-6286 | 6295 / 6304 |
| none | `cohort.bdall->m_vegs.call` | 6313, 6322 | 6316 / 6325 |

### DEADC

- **Row of `config/output_spec.csv`:** `DEADC`, "Standing dead carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:85).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_vegs.deadc` | 1614, 1623 | 1617 / 1626 |

### DWDC

- **Row of `config/output_spec.csv`:** `DWDC`, "Dead woody debris carbon"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:420). **The units cell says `g/m2/time`, but the variable is a pool:** the yearly value is assigned from the December value, not summed.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_sois.wdebrisc` | 1880, 1889 | 1883 / 1892 |

## Soil carbon by horizon

The horizon pools are sums of the total soil organic carbon of each layer, `m_soid.tsomc[il] = m_sois.rawc[il] + m_sois.soma[il] + m_sois.sompr[il] + m_sois.somcr[il]` (src/BgcData.cpp:352-353), grouped by the layer's type code in `cd->m_soil.type[il]`: 1 for the fibric (shallow) horizon, 2 for the humic (deep) horizon, 3 for mineral (src/BgcData.cpp:355-372). The moss layer, type 0, is in none of the three.

### SHLWC

- **Row of `config/output_spec.csv`:** `SHLWC`, "Fibric horizon carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:422). Sum of `tsomc` over layers of type 1 (src/BgcData.cpp:355-356).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_soid.shlwc` | 4805, 4814 | 4808 / 4817 |

### DEEPC

- **Row of `config/output_spec.csv`:** `DEEPC`, "Amorphous (humic) horizon carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:423). Sum of `tsomc` over layers of type 2 (src/BgcData.cpp:357-358).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_soid.deepc` | 1666, 1675 | 1669 / 1678 |

### MINEC

- **Row of `config/output_spec.csv`:** `MINEC`, "Mineral horizon carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, end of period (src/BgcData.cpp:424-426). Computed in the writer as the sum of three zones.
- The zones are counted over mineral layers from the top (index `mlind`): zone A is mineral layers 0 to 2, zone B 3 to 6, zone C 7 to 14 (`MINEZONE[3] = {2, 6, 14}`, include/layerconst.h:15; src/BgcData.cpp:360-370). With 15 mineral layers at most (include/layerconst.h:13) the three zones cover every mineral layer.

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.bdall->m_soid.mineac + m_soid.minebc + m_soid.minecc` (yearly: the same three with `y_`) | 3302-3304, 3314-3316 | 3308 / 3320 |

## Soil carbon by pool and by depth

### SOC

- **Row of `config/output_spec.csv`:** `SOC`, "Total soil organic carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:412-415).
- Both branches sum the four pools in the writer over all `MAX_SOI_LAY` layers, so the pixel total includes the moss layer's entries, unlike `SHLWC + DEEPC + MINEC`.

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.rawc[il] + m_sois.soma[il] + m_sois.sompr[il] + m_sois.somcr[il]` | 5052-5055, 5068-5071 | 5060 / 5076 |
| none | sum over `il` of the same expression | 5088-5091, 5106-5109 | 5097 / 5115 |

### SOMRAWC

- **Row of `config/output_spec.csv`:** `SOMRAWC`, "Raw soil organic carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:412, 427). The pixel total adds only layers whose value is not negative (src/BgcData.cpp:373-375).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.rawc[i]` | 5563, 5576 | 5568 / 5581 |
| none | `cohort.bdall->m_soid.rawcsum` | 5590, 5599 | 5593 / 5602 |

### SOMA

- **Row of `config/output_spec.csv`:** `SOMA`, "Active soil organic carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:413, 428). The pixel total adds only layers whose value is not negative (src/BgcData.cpp:376-378).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.soma[i]` | 5373, 5385 | 5378 / 5390 |
| none | `cohort.bdall->m_soid.somasum` | 5399, 5408 | 5402 / 5411 |

### SOMPR

- **Row of `config/output_spec.csv`:** `SOMPR`, "Physically resistant soil organic carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:414, 429). The pixel total adds only layers whose value is not negative (src/BgcData.cpp:379-381).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.sompr[i]` | 5500, 5513 | 5505 / 5518 |
| none | `cohort.bdall->m_soid.somprsum` | 5527, 5536 | 5530 / 5539 |

### SOMCR

- **Row of `config/output_spec.csv`:** `SOMCR`, "Chemically resistant soil organic carbon"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers (empty).
- **Kind:** pool, end of period (src/BgcData.cpp:415, 430). The pixel total adds only layers whose value is not negative (src/BgcData.cpp:382-384).

| Axes | Written from (monthly; yearly uses `y_`) | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| layer | `cohort.bdall->m_sois.somcr[i]` | 5436, 5449 | 5441 / 5454 |
| none | `cohort.bdall->m_soid.somcrsum` | 5464, 5473 | 5467 / 5476 |

### SOC0TO30CM

- **Row of `config/output_spec.csv`:** `SOC0TO30CM`, "Soil organic carbon between 0cm and 30cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, read from the live layer stack when the writer runs: the state at the end of the month, or at the end of December for the yearly file. The monthly and yearly branches call the same function with the same arguments.
- `Ground::getCarbonForDepthRange(upperz, lowerz)` takes depths in metres and starts at the first fibric layer, ignoring moss (src/Ground.cpp:2401-2414); a layer's carbon is `rawc + soma + sompr + somcr`, taken in proportion where a boundary falls inside the layer (src/Ground.cpp:2426-2436).

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.ground.getCarbonForDepthRange(0.0, 0.3)` | 5137, 5148 | 5141 / 5152 |

### SOC0TO100CM

- **Row of `config/output_spec.csv`:** `SOC0TO100CM`, "Soil organic carbon between 0cm and 100cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, read from the live layer stack, as `SOC0TO30CM`.

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.ground.getCarbonForDepthRange(0.0, 1.0)` | 5174, 5185 | 5178 / 5189 |

### SOC0TO200CM

- **Row of `config/output_spec.csv`:** `SOC0TO200CM`, "Soil organic carbon between 0cm and 200cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, read from the live layer stack, as `SOC0TO30CM`.

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.ground.getCarbonForDepthRange(0.0, 2.0)` | 5211, 5222 | 5215 / 5226 |

### SOC0TO300CM

- **Row of `config/output_spec.csv`:** `SOC0TO300CM`, "Soil organic carbon between 0cm and 300cm"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, read from the live layer stack, as `SOC0TO30CM`.

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | `cohort.ground.getCarbonForDepthRange(0.0, 3.0)` | 5248, 5259 | 5252 / 5263 |

### SOCFROZEN

- **Row of `config/output_spec.csv`:** `SOCFROZEN`, "Frozen soil organic carbon (if yearly Dec. only)"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, read from the live layer stack when the writer runs. The description's "(if yearly Dec. only)" agrees with the code: the yearly call happens once, after December (src/Runner.cpp:950-953).
- The loop walks from `cohort.ground.fstsoill` while the layer is not `cohort.ground.lstsoill` (5283-5284), so the last soil layer is not added.

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | sum over layers of `currl->frozenfrac * (currl->rawc + currl->soma + currl->sompr + currl->somcr)` | 5283-5296 | 5301 / 5308 |

### SOCUNFROZEN

- **Row of `config/output_spec.csv`:** `SOCUNFROZEN`, "Unfrozen soil organic carbon (if yearly Dec. only)"; units `g/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** pool, read from the live layer stack, as `SOCFROZEN`, with the same loop bounds (5327-5328).

| Axes | Written from | Expression at | Write at (monthly / yearly) |
|---|---|---|---|
| none | sum over layers of `(1 - currl->frozenfrac) * (currl->rawc + currl->soma + currl->sompr + currl->somcr)` | 5327-5338 | 5343 / 5351 |

## Checks a user of these files can make

- **Yearly flux equals the sum of the monthly file.** For `GPP`, `INGPP`, `NPP`, `INNPP`, `RG`, `RM`, `RHSOM`, `RHDWD`, `RECO`, `LFVC`, `LFNVC`, the yearly accumulator adds the monthly value at the end of each month (src/BgcData.cpp:113-147, 310-328).
- **Yearly pool equals the twelfth monthly value.** For `VEGC`, `DEADC`, `DWDC`, `SHLWC`, `DEEPC`, `MINEC`, `SOC`, `SOMRAWC`, `SOMA`, `SOMPR`, `SOMCR` (src/BgcData.cpp:74-88, 403-433).
- **Sum over the `pft` axis equals the pixel total** for the flux variables whose total comes from `bdall`, because `bdall` is built by adding the PFTs (src/Cohort.cpp:1280-1300). `Runner` has its own consistency checks of this kind, `check_sum_over_compartments` and `check_sum_over_PFTs` (include/Runner.h:47-48).
- **`NPP` is not written as `GPP - RG - RM` by the writer.** Each is written from its own model variable; whether they balance is a property of the vegetation code, documented in that topic, not of the output code.
