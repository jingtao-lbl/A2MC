**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The output variables the developers' calibration uses, mapped from the names of the calibration targets file to the NetCDF output variable, its dimensions, its units and the model expression it is written from; and what must be switched on for those files to exist.
**Last verified:** 2026-11-19

# The calibration target variables

## 1. Where the list comes from

Two files of the developers' Python package define the link between calibration targets and output variables.

- **The targets file**, `pyddt/src/pyddt/calibration/calibration_targets.py`. Its `"meta"` block names each target and records units, a short comment and the NetCDF variable name under the key `ncname` (pyddt/src/pyddt/calibration/calibration_targets.py:10-31). Below it, one block per community type holds the target values: per-PFT lists of ten numbers for the productivity and vegetation targets, single numbers for the soil targets (for example pyddt/src/pyddt/calibration/calibration_targets.py:60-82).
- **The output-table tool**, `pyddt/src/pyddt/util/outspec.py`. Its option `--enable-cal-vars`, described as "Enable netcdf outputs for all the calibration target variables" (pyddt/src/pyddt/util/outspec.py:280-281), edits `config/output_spec.csv` to switch on twelve variables plus `CMTNUM` (pyddt/src/pyddt/util/outspec.py:379-411).

The twelve variables are `GPP`, `INGPP`, `NPP`, `INNPP`, `VEGC`, `VEGNSTR`, `LFNVC`, `SHLWC`, `DEEPC`, `MINEC`, `ORGN`, `AVLN`.

## 2. What `--enable-cal-vars` switches on

The tool sets cells of the table in three groups (pyddt/src/pyddt/util/outspec.py:400-409):

| Group | Variables | Cells switched on | Line |
|---|---|---|---|
| Soil pools and moss litterfall | `LFNVC`, `SHLWC`, `DEEPC`, `MINEC`, `ORGN`, `AVLN` | Yearly | pyddt/src/pyddt/util/outspec.py:400-401 |
| Productivity | `INGPP`, `INNPP`, `NPP`, `GPP` | Yearly, PFT | pyddt/src/pyddt/util/outspec.py:403-404 |
| Vegetation pools | `VEGC`, `VEGNSTR` | Yearly, PFT, Compartments | pyddt/src/pyddt/util/outspec.py:406-407 |
| Identifier | `CMTNUM` | Yearly | pyddt/src/pyddt/util/outspec.py:409 |

Given how the model reads the table ([output_system.md](output_system.md), section 2), this produces, per stage whose NetCDF output is on, these files and shapes:

| File name (stage `eq` shown) | Variable dimensions | Rule |
|---|---|---|
| `LFNVC_yearly_eq.nc`, `SHLWC_yearly_eq.nc`, `DEEPC_yearly_eq.nc`, `MINEC_yearly_eq.nc`, `ORGN_yearly_eq.nc`, `AVLN_yearly_eq.nc`, `CMTNUM_yearly_eq.nc` | `(time, y, x)` | src/ModelData.cpp:497-502 |
| `GPP_yearly_eq.nc`, `INGPP_yearly_eq.nc`, `NPP_yearly_eq.nc`, `INNPP_yearly_eq.nc` | `(time, pft, y, x)`, `pft` of length 10 | src/ModelData.cpp:510-518 |
| `VEGC_yearly_eq.nc`, `VEGNSTR_yearly_eq.nc` | `(time, pftpart, pft, y, x)`, `pftpart` of length 3, `pft` of length 10 | src/ModelData.cpp:542-552 |

`ORGN` and `AVLN` also allow a layer axis in the table (their Layers cell is empty), but the tool does not switch it on, so the pixel totals are written.

**Two settings outside the table are also needed.**

- The equilibrium stage writes NetCDF only if `output_nc_eq` is 1 in `config/config.js`; it ships as 0 (config/config.js:27; src/TEM.cpp:351; src/Runner.cpp:166). The spin-up switch `output_nc_sp` also ships as 0 (config/config.js:28).
- The length of `time` in a yearly equilibrium file is the number of equilibrium years given on the command line (src/TEM.cpp:352; src/ModelData.cpp:480-481, 492). The value to compare with a target is the last one, or a mean of the last years, a choice the comparison code makes, not the model.

## 3. The mapping table

Every yearly value below is written by `Runner::output_netCDF` from the `y_` copy of a model variable. For the four productivity fluxes and the moss litterfall that copy is the sum of the twelve monthly values of the year (src/BgcData.cpp:113-147). For the seven pools it is the December value (src/BgcData.cpp:74-88 for vegetation, src/BgcData.cpp:403-433 for soil). `cohort.bd[ip]` is the data of PFT `ip`; `cohort.bdall` is the pixel aggregate. Line numbers in the last two columns are of `src/Runner.cpp`.

| Target name in the targets file | `ncname` there | Output variable | Shape as enabled | Units in `config/output_spec.csv` (yearly file attribute) | Units in the targets file | Yearly source expression | Expression at | Write at |
|---|---|---|---|---|---|---|---|---|
| `GPPAllIgnoringNitrogen` | `INGPP` | `INGPP` | per PFT | `g/m2/time` (`g/m2/year`) | `g/m2/year` | `cohort.bd[ip].y_a2v.ingppall` | 2496 | 2513 |
| `NPPAllIgnoringNitrogen` | `INNPP` | `INNPP` | per PFT | `g/m2/time` (`g/m2/year`) | `g/m2/year` | `cohort.bd[ip].y_a2v.innppall` | 2621 | 2638 |
| `NPPAll` | `NPP` | `NPP` | per PFT | `g/m2/time` (`g/m2/year`) | `g/m2/year` | `cohort.bd[ip].y_a2v.nppall` | 3607 | 3624 |
| (no key `GPPAll` in the targets file; see section 4) | none | `GPP` | per PFT | `g/m2/time` (`g/m2/year`) | none | `cohort.bd[ip].y_a2v.gppall` | 2200 | 2215 |
| `VegCarbon` : `Leaf`, `Stem`, `Root` | `VEGC` | `VEGC` | per compartment and PFT; `pftpart` 0, 1, 2 | `g/m2` | `g/m2` | `cohort.bd[ip].y_vegs.c[ipp]` for PFTs with cover | 6224 | 6242 |
| `VegStructuralNitrogen` : `Leaf`, `Stem`, `Root` | `VEGN` | `VEGNSTR` | per compartment and PFT | `g/m2` | `g/m2` | `cohort.bd[ip].y_vegs.strn[ipp]` for PFTs with cover | 6410 | 6420 |
| `MossDeathC` | `LFNVC` | `LFNVC` | pixel | `g/m2/time` (`g/m2/year`) | `g/m2` | `cohort.bdall->y_v2soi.mossdeathc` | 2977 | 2980 |
| `CarbonShallow` | `SHLWC` | `SHLWC` | pixel | `g/m2` | `g/m2` | `cohort.bdall->y_soid.shlwc` | 4814 | 4817 |
| `CarbonDeep` | `DEEPC` | `DEEPC` | pixel | `g/m2` | `g/m2` | `cohort.bdall->y_soid.deepc` | 1675 | 1678 |
| `CarbonMineralSum` | `MINEC` | `MINEC` | pixel | `g/m2` | `g/m2` | `cohort.bdall->y_soid.mineac + y_soid.minebc + y_soid.minecc` | 3314-3316 | 3320 |
| `OrganicNitrogenSum` | `ORGN` | `ORGN` | pixel | `g/m2` | empty | `cohort.bdall->y_soid.orgnsum` | 4043 | 4046 |
| `AvailableNitrogenSum` | `AVLN` | `AVLN` | pixel | `g/m2` | empty | `cohort.bdall->y_soid.avlnsum` | 1227 | 1230 |
| `Nuptake` | `?` | none | not an output variable | none | `g/m2/year` | see section 4 | | |

Sources of the first, second and sixth columns: pyddt/src/pyddt/calibration/calibration_targets.py:11-30. Source of the third: the pairs at pyddt/src/pyddt/util/outspec.py:380-396. Source of the fifth: `config/output_spec.csv` lines 40 (`INGPP`), 41 (`INNPP`), 60 (`NPP`), 31 (`GPP`), 117 (`VEGC`), 120 (`VEGNSTR`), 48 (`LFNVC`), 80 (`SHLWC`), 19 (`DEEPC`), 53 (`MINEC`), 64 (`ORGN`), 3 (`AVLN`), with the `time` substitution of src/ModelData.cpp:628-639.

### How the axes line up with the targets

- **PFT.** A per-PFT target is a list of ten numbers, one per PFT slot, PFT0 to PFT9 (pyddt/src/pyddt/calibration/calibration_targets.py:36-40). The `pft` axis of the file has the same ten slots, index `ip` (src/ModelData.cpp:511; src/Runner.cpp:2198-2200).
- **Compartment.** The targets `Leaf`, `Stem`, `Root` are indices 0, 1, 2 of the `pftpart` axis: `enum VPARTKEY {I_leaf = 0, I_stem, I_root}` (include/cohortconst.h:9).
- **Order of the two axes.** For `VEGC` and `VEGNSTR` the variable is `(time, pftpart, pft, y, x)`: compartment first, then PFT (src/ModelData.cpp:546-550). The writer fills `[ipp][ip]` accordingly (src/Runner.cpp:6223-6224, 6409-6410). To read the leaf carbon of PFT 2 of a one-pixel run at the last year: index `[-1, 0, 2, 0, 0]`.
- **PFTs without cover.** For `VEGC` and `VEGNSTR` only PFTs with `cohort.cd.m_veg.vegcov[ip] > 0` are assigned; the others stay 0 (src/Runner.cpp:6216-6220, 6403-6406). For the four productivity variables every PFT slot is assigned from its `bd[ip]` (src/Runner.cpp:2198-2200).
- **Soil targets.** `CarbonShallow`, `CarbonDeep`, `CarbonMineralSum`, `OrganicNitrogenSum`, `AvailableNitrogenSum` and `MossDeathC` are single numbers per community type (pyddt/src/pyddt/calibration/calibration_targets.py:51-56) and compare with the pixel-total files.

### What each soil pool contains

- `SHLWC` is the sum over layers of type 1 (fibric) of the layer's total organic carbon `rawc + soma + sompr + somcr`; `DEEPC` the same over layers of type 2 (humic) (src/BgcData.cpp:352-358).
- `MINEC` is the sum of three mineral zones, which together cover mineral layers 0 to 14, all the mineral layers the model can have (src/BgcData.cpp:359-371; include/layerconst.h:13, 15).
- `ORGN` and `AVLN` are sums over all soil layers of the layer's organic and available nitrogen, taking only layers whose value is not negative (src/BgcData.cpp:385-390).
- `LFNVC` is the litterfall carbon of the PFTs flagged non-vascular (src/Vegetation_Bgc.cpp:807-808), summed into the pixel aggregate (src/Cohort.cpp:1300) and over the year (src/BgcData.cpp:136).

## 4. Findings: where the two Python files and the model disagree

| Finding | Evidence | Consequence |
|---|---|---|
| The targets file names the NetCDF variable for `VegStructuralNitrogen` as `VEGN`, but there is no output variable `VEGN` | pyddt/src/pyddt/calibration/calibration_targets.py:21-23; `config/output_spec.csv` has `VEGNSTR` (line 120), `VEGNLAB` (line 119) and `VEGNTOT` (line 118), and no `VEGN` | The output-table tool maps the target to `VEGNSTR` (pyddt/src/pyddt/util/outspec.py:389), which is the variable the model writes from the structural pool `strn` (src/Runner.cpp:6409-6410). Use `VEGNSTR`; code that reads `ncname` from the targets file will look for a file that does not exist. |
| The tool maps a target `GPPAll` to `GPP`, but the targets file has no key `GPPAll` | pyddt/src/pyddt/util/outspec.py:383; the meta block lists `GPPAllIgnoringNitrogen`, `NPPAllIgnoringNitrogen`, `NPPAll`, `Nuptake` and no `GPPAll` (pyddt/src/pyddt/calibration/calibration_targets.py:11-14), and the community blocks have the same four per-PFT flux keys (pyddt/src/pyddt/calibration/calibration_targets.py:37-40) | `GPP` is switched on by `--enable-cal-vars` and written, but the targets file as pinned has no observed value to compare it with. |
| The target `Nuptake` has no output variable | `'ncname': '?'` (pyddt/src/pyddt/calibration/calibration_targets.py:14); the tool leaves it out, commenting that the target "is the sum of sn and ln" (pyddt/src/pyddt/util/outspec.py:385-387) | To compare with `Nuptake`, enable `NUPTAKEST` and `NUPTAKELAB` by PFT and add them (see [ref_nitrogen.md](ref_nitrogen.md)). The model's calibration JSON does this sum itself: `TotNitrogenUptake = y_soi2v.snuptakeall + y_soi2v.lnuptake` (src/Runner.cpp:876). |
| `MossDeathC` is a flux in the model and has a pool unit in the targets file | Units `g/m2` at pyddt/src/pyddt/calibration/calibration_targets.py:25; the yearly value is accumulated month by month (src/BgcData.cpp:136) and the table's unit is `g/m2/time` (config/output_spec.csv:48) | The yearly `LFNVC` value is grams per square metre per year. |
| The targets file gives no units for the two soil nitrogen targets | `'units': ''` at pyddt/src/pyddt/calibration/calibration_targets.py:29-30 | The table gives `g/m2` for both (config/output_spec.csv:3, 64). |

## 5. The same quantities in the calibration JSON files

In calibration mode the model also writes JSON files each year and month, through `Runner::output_caljson_yearly` and `Runner::output_caljson_monthly` (include/Runner.h:60-61; called at src/Runner.cpp:132, 157-161). Their keys are the target names of the targets file, and they are filled from the same model variables as the NetCDF files, which is a check on the mapping above:

| JSON key (yearly file) | Filled from | Line of src/Runner.cpp | NetCDF variable from the same expression |
|---|---|---|---|
| `AvailableNitrogenSum` | `cohort.bdall->y_soid.avlnsum` | 715 | `AVLN` |
| `OrganicNitrogenSum` | `cohort.bdall->y_soid.orgnsum` | 716 | `ORGN` |
| `CarbonShallow` | `cohort.bdall->y_soid.shlwc` | 717 | `SHLWC` |
| `CarbonDeep` | `cohort.bdall->y_soid.deepc` | 718 | `DEEPC` |
| `CarbonMineralSum` | `cohort.bdall->y_soid.mineac` plus the two terms on the following lines | 719 | `MINEC` |
| `MossDeathC` | `cohort.bdall->y_v2soi.mossdeathc` | 728 | `LFNVC` |
| `PFT<n>` : `VegCarbon` : `Leaf`, `Stem`, `Root` | `cohort.bd[pft].y_vegs.c[I_leaf]`, `[I_stem]`, `[I_root]` | 827-829 | `VEGC` |
| `PFT<n>` : `VegStructuralNitrogen` : `Leaf`, `Stem`, `Root` | `cohort.bd[pft].y_vegs.strn[I_leaf]`, `[I_stem]`, `[I_root]` | 830-832 | `VEGNSTR` |
| `PFT<n>` : `GPPAll` | `cohort.bd[pft].y_a2v.gppall` | 842 | `GPP` |
| `PFT<n>` : `NPPAll` | `cohort.bd[pft].y_a2v.nppall` | 847 | `NPP` |
| `PFT<n>` : `GPPAllIgnoringNitrogen` | `cohort.bd[pft].y_a2v.ingppall` | 852 | `INGPP` |
| `PFT<n>` : `NPPAllIgnoringNitrogen` | `cohort.bd[pft].y_a2v.innppall` | 853 | `INNPP` |

So the name `GPPAll` that the output-table tool uses is the key of the calibration JSON, not a key of the targets file. The JSON files are a separate output channel, controlled by calibration mode and `output_monthly` (src/Runner.cpp:127-133), and are outside this topic.

## 6. Checklist for reading calibration targets from NetCDF

1. Run `outspec.py --enable-cal-vars` on the table the run will use, or set the same cells by hand (section 2). Confirm afterwards that each of the twelve rows has text in Yearly and nothing in Monthly: the model takes the finest time step requested, so a leftover Monthly entry turns the file into a monthly one (src/ModelData.cpp:391-397).
2. Set `output_nc_eq` to 1 in `config/config.js` if the comparison is made at equilibrium (config/config.js:27).
3. Keep `CMTNUM` on, so every output directory records which community type was run (src/TEM.cpp:367-381).
4. Read fluxes (`GPP`, `INGPP`, `NPP`, `INNPP`, `LFNVC`) as annual sums and pools (`VEGC`, `VEGNSTR`, `SHLWC`, `DEEPC`, `MINEC`, `ORGN`, `AVLN`) as December values (section 3).
5. Index `VEGC` and `VEGNSTR` as `[time, compartment, pft, y, x]`.
6. Use `VEGNSTR`, not the `VEGN` of the targets file's `ncname`.
7. Give each run its own output directory, or pass `--no-output-cleanup`: the model deletes the output directory at start (src/TEM.cpp:260-268).
