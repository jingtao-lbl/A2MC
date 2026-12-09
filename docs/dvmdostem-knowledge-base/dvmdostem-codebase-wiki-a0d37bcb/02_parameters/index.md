**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the PARAMETERS topic: what the topic covers, a table of its ten pages, the count of parameters per file, and a cross-file list of the parameters that are read but have no effect and of the labels that differ from the code.
**Last verified:** 2026-11-19

# 02 Parameters: how parameters reach the model, and a complete reference

## 1. What this topic covers

DVM-DOS-TEM takes its parameters from eight text files, `parameters/cmt_*.txt`. Each file holds one block per community type (CMT), and a pixel uses the block of its community type. This topic documents two things:

1. **The mechanism.** The file format, how a block is found, how the lines of a block are assigned to named members of the class `CohortLookup` strictly by position, what the reader checks and what it does not, and how the community type of a pixel is chosen.
2. **A complete reference.** One page per file. For every data line of the file, in file order: the label written in the file, whether the line is per plant type or a single value, the `CohortLookup` member it is read into, its units and meaning as far as the source states them, and the main place the member is used.

The source files this topic owns are the reader, `src/CohortLookup.cpp` and `include/CohortLookup.h`; the parsing helpers `parse_parameter_file`, `get_cmt_data_block`, `strip_comments`, `cmtcode2num` and `cmtnum2str` in `src/TEMUtilityFunctions.cpp` (src/TEMUtilityFunctions.cpp:181-196, 1083-1196) and `pfll2data` and `pfll2data_pft` in the matching header (include/TEMUtilityFunctions.h:281-314); and the eight parameter files.

**What this topic does not cover.** The equations in which the parameters appear are cited here with file and line and one sentence each, so that a reader can find them. Their derivation and behaviour belong to the topics that own the process code (vegetation, soil, ground structure, fire). The run configuration file and the input NetCDF files are also other topics; this topic covers them only as far as they select the parameter directory and the community type.

## 2. Pages

| Page | What it covers |
|---|---|
| [index.md](index.md) | This page. |
| [parameter_file_format_and_reader.md](parameter_file_format_and_reader.md) | The file format; how `parse_parameter_file` finds a block; how many lines each `assign*` routine reads; behaviour on a malformed file; the two consistency checks; how the community type is chosen (`veg_class` map or `--force-cmt`); when files are read and re-read. |
| [cmt_calparbgc.md](cmt_calparbgc.md) | The calibrated carbon and nitrogen parameters: 18 data lines. |
| [cmt_bgcvegetation.md](cmt_bgcvegetation.md) | Vegetation process parameters, allocation fractions, carbon-to-nitrogen ratios, initial vegetation pools: 33 data lines, and the only file with consistency checks. |
| [cmt_bgcsoil.md](cmt_bgcsoil.md) | Soil decomposition and nitrogen parameters, initial soil pools: 19 data lines. |
| [cmt_dimvegetation.md](cmt_dimvegetation.md) | Plant type presence and kind, leaf area, phenology, roots, leaf area index: 40 data lines. |
| [cmt_dimground.md](cmt_dimground.md) | Snow density, initial snow, moss and organic thickness, thickness-to-carbon coefficients: 15 data lines. |
| [cmt_envcanopy.md](cmt_envcanopy.md) | Canopy radiation, interception and conductance parameters: 12 data lines. |
| [cmt_envground.md](cmt_envground.md) | Snow albedo, soil water limits, layer physical properties, surface temperature factors, initial soil state: 41 data lines. |
| [cmt_firepar.md](cmt_firepar.md) | Fire effects by severity class: 18 data lines. |

Every reference page takes its line numbers from the block of community type 20, "EML Shrub Tundra", and states whether any label differs in another community type.

## 3. The eight files at a glance

"PFT lines" are per-plant-type lines of 10 values; "single lines" hold one value. The expected count is the third argument of each `parse_parameter_file` call.

| File | Reader routine | Data lines | PFT lines | Single lines | Count stated at | CMT20 block |
|---|---|---|---|---|---|---|
| `cmt_calparbgc.txt` | `assignBgcCalpar` | 18 | 13 | 5 | src/CohortLookup.cpp:161 | lines 262 to 281 |
| `cmt_dimvegetation.txt` | `assignVegDimension` | 40 | 40 | 0 | src/CohortLookup.cpp:193 | lines 522 to 563 |
| `cmt_dimground.txt` | `assignGroundDimension` | 15 | 0 | 15 | src/CohortLookup.cpp:233 | lines 217 to 232 |
| `cmt_envcanopy.txt` | `assignEnv4Canopy` | 12 | 12 | 0 | src/CohortLookup.cpp:277 | lines 186 to 199 |
| `cmt_bgcvegetation.txt` | `assignBgc4Vegetation` | 33 | 33 | 0 | src/CohortLookup.cpp:303 | lines 438 to 472 |
| `cmt_envground.txt` | `assignEnv4Ground` | 41 | 0 | 41 | src/CohortLookup.cpp:419 | lines 520 to 561 |
| `cmt_bgcsoil.txt` | `assignBgc4Ground` | 19 | 0 | 19 | src/CohortLookup.cpp:461 | lines 256 to 275 |
| `cmt_firepar.txt` | `assignFirePar` | 18 | 10 | 8 | src/CohortLookup.cpp:493 | lines 258 to 277 |
| **Total** | | **196** | **108** | **88** | | |

A per-plant-type line holds 10 values (`NUM_PFT`, include/cohortconst.h:5), so one community type is described by $108 \times 10 + 88 = 1168$ numbers.

Each file holds the same 37 community types at this commit. The files are read in the order of this table when a `CohortLookup` is constructed (src/CohortLookup.cpp:29-36).

## 4. The five facts to know before using the reference pages

1. **Position decides, not the label.** A data line is assigned to a member by its position in the block. The `// name:` comment is not parsed (src/TEMUtilityFunctions.cpp:1145-1157, include/TEMUtilityFunctions.h:281-314).
2. **Only the count of data lines is checked.** A block with the wrong number of data lines stops the run (src/TEMUtilityFunctions.cpp:1188-1193). A block with the right number in the wrong order is accepted.
3. **A value that cannot be converted does not stop the run.** It is logged and replaced by -999999 (single value) or -99999 (plant-type column) (include/TEMUtilityFunctions.h:286-289, 306-309).
4. **Only `cmt_bgcvegetation.txt` has value checks:** the allocation fractions must sum to one or zero, and must agree with the initial vegetation carbon to 0.1 percent (src/CohortLookup.cpp:371-410).
5. **The plant-type names line is a comment.** The model identifies a plant type by column number only (parameter_file_format_and_reader.md, section 3.3).

## 5. Parameters that are read but have no effect at this commit

This is a finding of the topic, not a gap in it. Each entry was established by searching `src/` and `include/` for the member name and for the name of every structure field it is copied to. The reference page named in the last column gives the evidence.

| File | Label in file | Lines | Why it has no effect | Page section |
|---|---|---|---|---|
| `cmt_bgcvegetation.txt` | `toptmin` | 1 | Copied to `bgcpar.toptmin` (src/Vegetation_Bgc.cpp:74), which nothing reads | cmt_bgcvegetation.md, 3.4 |
| `cmt_dimvegetation.txt` | `m1`, `m2`, `m3`, `m4` | 4 | Only use is in commented-out code (src/Vegetation.cpp:475-483) | cmt_dimvegetation.md, 5.3 |
| `cmt_dimvegetation.txt` | `ifwoody` | 1 | The test on it is commented out (src/Vegetation.cpp:468) | cmt_dimvegetation.md, 3.2 |
| `cmt_dimvegetation.txt` | `ifdeciwoody` | 1 | Only use is inside a block comment (src/Vegetation_Bgc.cpp:252-283) | cmt_dimvegetation.md, 3.3 |
| `cmt_dimground.txt` | `maxmossthick` | 1 | Copied to two fields nothing reads (src/Ground.cpp:272-273) | cmt_dimground.md, 4.1 |
| `cmt_dimground.txt` | `initsnwdense` | 1 | Copied to `snow.dense` (src/Ground.cpp:287), which is recomputed daily and read only into an unwritten diagnostic (src/Ground.cpp:918-926, 1180) | cmt_dimground.md, 3.4 |
| `cmt_envcanopy.txt` | `ircoef` | 1 | Not used by the rain interception routine, as its own comment says (src/Vegetation_Env.cpp:348-350) | cmt_envcanopy.md, 4.1 |
| `cmt_envground.txt` | `drainmax` | 1 | Copied to `envpar.drainmax` (src/Soil_Env.cpp:49), which nothing reads | cmt_envground.md, 4.3 |
| `cmt_envground.txt` | `bulkden(m)`, `bulkden(f)`, `bulkden(h)` | 3 | Stored in the layer, never read for moss or organic layers | cmt_envground.md, 5.3 |
| `cmt_envground.txt` | `hksat(m)` | 1 | Stored in the moss layer (src/MossLayer.cpp:36, 40, 44); both reads of a layer's `hksat` skip moss (src/Soil_Env.cpp:494, 571-578; src/Richards.cpp:56-61, 310) | cmt_envground.md, 5.4 |
| `cmt_envground.txt` | `initsnwtem` | 1 | Read into a member nothing references (src/CohortLookup.cpp:444) | cmt_envground.md, 7.1 |
| `cmt_envground.txt` | `initts(0)` to `initts(9)` | 10 | Only use is behind a local flag hard-coded to false (src/Soil_Env.cpp:54-56, 68) | cmt_envground.md, 7.2 |
| `cmt_envground.txt` | `initvwc(0)` to `initvwc(9)` | 10 | Same (src/Soil_Env.cpp:54-56, 69) | cmt_envground.md, 7.3 |
| **Total** | | **36** | | |

So 36 of the 196 data lines of a community type do not influence a run: 26 in `cmt_envground.txt`, 6 in `cmt_dimvegetation.txt`, 2 in `cmt_dimground.txt`, and one each in `cmt_bgcvegetation.txt` and `cmt_envcanopy.txt`. `cmt_calparbgc.txt`, `cmt_bgcsoil.txt` and `cmt_firepar.txt` have none. All 36 lines must still be present and numeric, because of the count check.

Further parameters act only under a switch or have a narrower effect than their label suggests:

| File | Label | Condition or limit | Evidence |
|---|---|---|---|
| `cmt_calparbgc.txt` | `nfall(0..2)` | Only with nitrogen feedback on | src/Vegetation_Bgc.cpp:492, 540-546 |
| `cmt_bgcvegetation.txt` | `knuptake`, `labncon`, the carbon-to-nitrogen lines | Only with nitrogen feedback on | src/Vegetation_Bgc.cpp:492 |
| `cmt_bgcvegetation.txt` | `initcnevenl/w/r` | Only until the first year ends, then recomputed | src/Cohort.cpp:724-725, src/Vegetation_Bgc.cpp:986-998 |
| `cmt_bgcsoil.txt` | `fnloss` | Only with the open nitrogen switch `avlnflg` on | src/Soil_Bgc.cpp:712-723 |
| `cmt_bgcsoil.txt` | `lcclnc` | Only with nitrogen feedback on | src/Soil_Bgc.cpp:1104-1117 |
| `cmt_dimground.txt` | `initdmossthick` | Acts as an on-off switch; the layer made is always 0.01 m | src/Ground.cpp:390, 403 |
| `cmt_dimvegetation.txt` | `static_lai[0..11]` | Monthly values used only with static leaf area; their maximum is always used | src/Vegetation.cpp:240-241, 496-511 |
| `cmt_firepar.txt` | `foslburn_sev1..5` | Only when the fire input supplies a severity of zero or more | src/WildFire.cpp:566, 584 |

## 6. Labels that differ from what the code does

| File | Label in file | Member or behaviour in code | Kind of difference | Evidence |
|---|---|---|---|---|
| `cmt_firepar.txt` | `fvcomb_sevN`, `fvdead_sevN` versus `foslburn_sevN` | The two vegetation families are indexed by severity minus one, the soil family by severity itself, so for one fire they are read from labels one apart | **Label and code disagree** for one of the two families | src/WildFire.cpp:512-513, 567, 585 |
| `cmt_firepar.txt` | `fvdead_sevN` | `fvslash[N-1]`, header comment "slashed"; used as the killed fraction | Name, and header comment | src/CohortLookup.cpp:503, include/CohortLookup.h:251 |
| `cmt_firepar.txt` | `vsmburn` (described as a water content) | Multiplied by porosity before comparison | Meaning | src/WildFire.cpp:622 |
| `cmt_dimvegetation.txt` | `kfoliage`, `cov` (described as for non-woody plants) | Applied to every perennial plant type | **Label and code disagree** on scope | src/Vegetation.cpp:468-474 |
| `cmt_dimvegetation.txt` | `vegfrac` | `vegcov` | Name | src/CohortLookup.cpp:198 |
| `cmt_dimvegetation.txt` | `nonvasculartype`, `nonvascular`, `nonvascular type` | `nonvascular`; three spellings across community types | Name, and inconsistent between blocks | src/CohortLookup.cpp:202 |
| `cmt_dimvegetation.txt` | `frprod[i]` | `frootfrac[i]` | Name | src/CohortLookup.cpp:216-218 |
| `cmt_dimground.txt` | `maxmossthick` | `maxdmossthick` | Name | src/CohortLookup.cpp:243 |
| `cmt_dimground.txt` | `initdmossthick` (a thickness) | A presence switch | Meaning | src/Ground.cpp:390-407 |
| `cmt_bgcvegetation.txt` | `cpartw`, `initcnevenw`, and other `w` lines | The `I_stem` compartment | Name | src/CohortLookup.cpp:320 |
| `cmt_bgcvegetation.txt` | `initcneven*`, `cnevenb*`, `cnevenmin*`, `cnevena` | `initc2neven`, `c2nb`, `c2nmin`, `c2na` | Name | src/CohortLookup.cpp:322-331 |
| `cmt_envground.txt` | `tcsolid(m)`, `porosity(m)`, `bulkden(m)`, `hksat(m)`, `nfactor(s)` and their siblings | `tcsolid_moss`, `poro_moss`, `bulkden_moss`, `hksat_moss`, `nfactor_s` | Form of the name | src/CohortLookup.cpp:430-443 |

The only label that differs between community-type blocks, at the same position in a file, is the non-vascular line of `cmt_dimvegetation.txt`. All other names before the colon are identical in all 37 blocks of their file; this was checked for every position of every file at this commit.

## 7. Constraints the source enforces

There are four, in the whole parameter path:

| Constraint | Where |
|---|---|
| The number of data lines in a block must equal the expected count | src/TEMUtilityFunctions.cpp:1188-1193 |
| `cpartl + cpartw + cpartr` equals one or zero, per plant type | src/CohortLookup.cpp:374-379 |
| `cpart` times total initial vegetation carbon equals `initvegc` to 0.1 percent of the total, per compartment | src/CohortLookup.cpp:383-391 |
| `initminec` below 0.10 is replaced by 0.10 | src/Soil_Bgc.cpp:432-434 |

No other parameter has a range, sign or ordering check. Limits that are stated only in comments, and are not enforced, include the 0.083 ceiling on `cfall` (src/Vegetation_Bgc.cpp:256), the 0 to 1 range of `fnloss` (parameters/cmt_bgcsoil.txt:270), and the constraint that the thickness-to-carbon exponent be at least one (src/Ground.cpp:2088-2089).

## 8. Other findings about the reader

- `cmt_dimvegetation.txt` is parsed by two readers, `CohortLookup` and the `Vegetation` constructor (src/Vegetation.cpp:52-78).
- A comment line inside a block that contains the text `CMT` ends the block early (src/TEMUtilityFunctions.cpp:1116-1119).
- A line of white space only counts as a data line (src/TEMUtilityFunctions.cpp:1153-1157).
- The count-check message is logged at severity `warn` although the program then exits (src/TEMUtilityFunctions.cpp:1189-1192).
- `CohortLookup` declares one member that no routine fills and nothing uses, `initdmossc` (include/CohortLookup.h:242).
- The header line 2 of all eight files carries the same description, which fits only the soil file (for example parameters/cmt_firepar.txt:2).
- Reloading all files during a calibration pause refreshes `CohortLookup` but not the copies the process modules hold; only the `cmt_calparbgc.txt` reload pushes values on (src/CalController.cpp:605-625).

## 9. How this topic was verified

Every member was traced from the read in `src/CohortLookup.cpp` to its uses with `git grep` on `src/` and `include/` at the pinned commit, first for the `CohortLookup` access (`chtlu->name`) and then for each structure field the value is copied to. Labels and data-line counts of all 37 blocks of all eight files were compared by script against the block of community type 20. Units are quoted from the cited line of a parameter file, the header, or the code; where none of the three states a unit the page says "not stated in source". Line numbers of use sites were read from the files, not inferred.

## 10. Where to start, by task

| If you need to | Read |
|---|---|
| Write or edit a parameter file by program | parameter_file_format_and_reader.md sections 3 to 6, then the last section, "Reading order", of the page for that file |
| Know which member a line of a file lands in | The summary table in section 2 of the page for that file |
| Choose parameters to calibrate | cmt_calparbgc.md for the developers' calibrated set; section 5 of this page for the lines that cannot matter |
| Change allocation fractions | cmt_bgcvegetation.md section 7, because `cpart` and `initvegc` must change together |
| Run one community type on a pixel whose map says another | parameter_file_format_and_reader.md section 8 (`--force-cmt`) |
| Understand a start-up failure that names a parameter file | parameter_file_format_and_reader.md sections 4.3, 6 and 7 |
| Change a fire parameter | cmt_firepar.md section 3 first, for the severity indexing |
| Set initial soil temperature or moisture | cmt_envground.md section 7: the file lines for these are not used |
