**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The text format of the eight `parameters/cmt_*.txt` files, how `temutil::parse_parameter_file` finds a community-type block, how many lines each `CohortLookup::assign*` routine reads, what happens on a malformed file, the consistency checks the reader enforces, and how the community type of a pixel is chosen.
**Last verified:** 2026-11-18

# Parameter file format and reader

## 1. Summary

The model's parameters live in eight plain text files in one directory. Each file holds one block per community type (CMT). A block is found by searching for the text `CMTnn`, its comment-only lines are dropped, and the remaining lines are consumed **strictly by position**: the reader pops line 1 into one named member, line 2 into the next, and so on. The `// name:` text at the end of a data line is never parsed. A wrong count of data lines stops the program; a wrong order of data lines does not, and nothing can detect it.

The reader is the class `CohortLookup` (include/CohortLookup.h:16, src/CohortLookup.cpp). The text-handling helpers are in the `temutil` namespace (src/TEMUtilityFunctions.cpp:1083-1196 and include/TEMUtilityFunctions.h:281-314).

## 2. Where the files come from

The directory is the `IO.parameter_dir` entry of the run configuration (src/ModelData.cpp:91). A trailing `/` is appended unconditionally (src/ModelData.cpp:127), and every reader builds the file name by plain string concatenation, for example `dircmt + "cmt_calparbgc.txt"` (src/CohortLookup.cpp:161). The eight file names are fixed in the code:

| File | Reader routine | Expected data lines | Call |
|---|---|---|---|
| `cmt_calparbgc.txt` | `assignBgcCalpar` | 18 | src/CohortLookup.cpp:160-162 |
| `cmt_dimvegetation.txt` | `assignVegDimension` | 40 | src/CohortLookup.cpp:192-194 |
| `cmt_dimground.txt` | `assignGroundDimension` | 15 | src/CohortLookup.cpp:232-234 |
| `cmt_envcanopy.txt` | `assignEnv4Canopy` | 12 | src/CohortLookup.cpp:276-278 |
| `cmt_bgcvegetation.txt` | `assignBgc4Vegetation` | 33 | src/CohortLookup.cpp:302-304 |
| `cmt_envground.txt` | `assignEnv4Ground` | 41 | src/CohortLookup.cpp:418-420 |
| `cmt_bgcsoil.txt` | `assignBgc4Ground` | 19 | src/CohortLookup.cpp:460-462 |
| `cmt_firepar.txt` | `assignFirePar` | 18 | src/CohortLookup.cpp:492-494 |

That is 196 data lines per community type in total. The order of the table is the order in which the constructor calls the routines (src/CohortLookup.cpp:29-36). `CohortLookup::init()` calls the same eight in the same order (src/CohortLookup.cpp:44-51).

All eight files start with the same three header lines, and the second line reads `// soil microbial activity (BGC) parameters and default initial conditions` in every one of them (for example parameters/cmt_dimvegetation.txt:2 and parameters/cmt_firepar.txt:2). That description is only correct for the soil file; it is a copied header, and since it is a comment the model does not read it.

## 3. The file format

### 3.1 A block

A block starts at a line that contains the text `CMT` followed by a two-digit number, and runs until the next line that contains `CMT`. The shipped files write the header as `// CMT20 // EML Shrub Tundra //` (parameters/cmt_calparbgc.txt:262) and separate blocks with a line of `=` characters inside a comment (parameters/cmt_calparbgc.txt:282). Each of the eight shipped files holds the same 37 community types, numbered 00, 01, 02, 03, 04, 05, 06, 07, 12, 13, 14, 15, 20, 21, 31, 44, 50, 51, 52, 55, 56, 57, 60, 65, 66, 67, 69, 70, 71, 73, 74, 75, 76, 82, 90, 92 and 93 (counted from the files at this commit, for example parameters/cmt_calparbgc.txt:4, :26, :262).

### 3.2 Comment lines and data lines

A line is a **comment line** if nothing precedes its first `//`; it is dropped. Every other non-empty line is a **data line**. The rule is implemented in `strip_comments`: the line is split at the first `//`, and the line is kept only if the part before it has a size other than zero (src/TEMUtilityFunctions.cpp:1145-1157). The whole original line, comment included, is what is kept (src/TEMUtilityFunctions.cpp:1156); the numbers are extracted later with a string stream that stops reading when it has what it needs.

Three consequences follow directly from that test and are easy to get wrong:

- An empty line is dropped, because the part before a missing `//` is the whole empty line, of size zero (src/TEMUtilityFunctions.cpp:1146, 1153).
- A line that holds only spaces or a tab, or spaces followed by `//`, is **kept as a data line**, because the part before `//` has a non-zero size. The test is on size, not on content (src/TEMUtilityFunctions.cpp:1153). Such a line raises the data-line count by one and trips the count check of section 4.3.
- The block header line itself starts with `//`, so it is dropped as a comment even though `get_cmt_data_block` puts it at the front of the block (src/TEMUtilityFunctions.cpp:1112).

### 3.3 The plant-type names line

Five of the eight files have per-plant-type data: `cmt_calparbgc.txt`, `cmt_dimvegetation.txt`, `cmt_envcanopy.txt`, `cmt_bgcvegetation.txt` and `cmt_firepar.txt`. In those files the line after the block header names the ten plant functional types, for example `//Betnan     Carex       Ericoid      Feather       Lichen      OthMoss   Rubcha     Misc1    Misc2   Misc3      // names: comments` (parameters/cmt_calparbgc.txt:263). It begins with `//`, so by the rule above it is a comment line and is dropped. **The C++ model never reads the plant-type names.** A plant type is identified in the model only by its column position, 0 to 9. The file's own first block states that more comment lines may sit between the header and the names line (parameters/cmt_calparbgc.txt:5), which is consistent with the reader: any number of comment lines is dropped.

The three files with no per-plant-type data, `cmt_dimground.txt`, `cmt_envground.txt` and `cmt_bgcsoil.txt`, have no names line (parameters/cmt_dimground.txt:217-218, parameters/cmt_envground.txt:520-521, parameters/cmt_bgcsoil.txt:256-257). `cmt_calparbgc.txt` and `cmt_firepar.txt` mix both kinds of data line and do have a names line (parameters/cmt_firepar.txt:259).

### 3.4 Per-plant-type lines and single-value lines

There are two kinds of data line, and the file does not mark which is which. The reader decides, by calling one of two functions for each position:

| Kind | Function | What it reads | Definition |
|---|---|---|---|
| Per plant type | `pfll2data_pft` | `NUM_PFT` = 10 whitespace-separated values into `data[0]` to `data[9]` | include/TEMUtilityFunctions.h:299-314; `NUM_PFT` at include/cohortconst.h:5 |
| Single value | `pfll2data` | one value | include/TEMUtilityFunctions.h:281-292 |

Both build a string stream on the front line of the list, extract with `>>`, and then pop that line off the list (include/TEMUtilityFunctions.h:284-291 and 302-312). Because extraction is by `>>`, the column widths and the amount of white space do not matter, and everything after the last value read, which is where the `// name:` comment sits, is ignored.

The values are read into whatever type the member has. Most members are `double`; five are `int`: `ifwoody`, `ifdeciwoody`, `ifperenial`, `nonvascular` (include/CohortLookup.h:62-66) and `mosstype` (include/CohortLookup.h:85).

### 3.5 The `// name:` label

The comment on a data line conventionally reads `// name: description`, and the fire file uses a longer `// name: units // description // comment // refs` layout (parameters/cmt_firepar.txt:259-260). None of it is read by the model. The label and the member the value lands in can differ, and several do: `vegfrac` is read into `vegcov`, `frprod[i]` into `frootfrac[i]`, `fvdead_sevN` into `fvslash[N-1]`, `maxmossthick` into `maxdmossthick`, `cnevena` into `c2na`. Each reference page of this topic lists every such difference.

## 4. How a block is found: `parse_parameter_file`

`parse_parameter_file(fname, cmtnumber, linesofdata)` (src/TEMUtilityFunctions.cpp:1169-1196) does three things in order.

### 4.1 The community code becomes a number, then a string again

`CohortLookup` stores the community type as a five-character string such as `CMT20` (include/CohortLookup.h:24). Each reader converts it to an integer with `cmtcode2num`, which finds the first `CMT` in the string and converts the two characters that follow with `atoi` (src/TEMUtilityFunctions.cpp:1083-1087). `get_cmt_data_block` turns the integer back into a string with `cmtnum2str`, which prefixes `CMT0` for numbers below 10 and `CMT` otherwise (src/TEMUtilityFunctions.cpp:181-196). Its comment states the supported range as 0 to 99 (src/TEMUtilityFunctions.cpp:178-180).

### 4.2 Collecting the block

`get_cmt_data_block` (src/TEMUtilityFunctions.cpp:1092-1129) opens the file; if it cannot be opened it logs a fatal message and calls `exit(-1)` (src/TEMUtilityFunctions.cpp:1097-1100). It then reads the file line by line:

1. For each line, it looks for the community string anywhere in the line with `line.find(cmtstr)` (src/TEMUtilityFunctions.cpp:1108). The match is a plain substring search. It is not anchored to the start of the line and not restricted to header lines.
2. On a match it stores that line, then reads on, storing each following line until it meets one that contains the three characters `CMT` anywhere, at which point it stops collecting (src/TEMUtilityFunctions.cpp:1112-1124).
3. The outer loop then continues to the end of the file (src/TEMUtilityFunctions.cpp:1107, 1126-1127). If the community string appears again later, a second run of lines is appended to the same vector.

Consequences worth knowing:

- A comment line inside a block that mentions any community code, such as a note reading "copied from CMT04", **ends the block early**, because the stop test is `block_line.find("CMT")` on every line (src/TEMUtilityFunctions.cpp:1116-1119). The block then has too few data lines and the count check stops the program.
- A file with two blocks for the same community type yields both sets of lines concatenated, which the count check also rejects.
- The line that ends a block is consumed by the inner loop and is not re-examined by the outer loop (src/TEMUtilityFunctions.cpp:1114-1119). This matters only if two headers for the same community were adjacent.

### 4.3 The count check

After `strip_comments`, the number of data lines must equal the `linesofdata` argument. If not, the function logs `Expected N. Found M. (file, community n)` and calls `exit(-1)` (src/TEMUtilityFunctions.cpp:1188-1193). Two details:

- The message is logged at severity `warn`, not `fatal`, although the program exits on the next line (src/TEMUtilityFunctions.cpp:1189-1192). A run with the log level above `warn` ends with no message from this check.
- A community type that is absent from the file produces an empty block, so the same check fires with `Found 0` (src/TEMUtilityFunctions.cpp:1105, 1128, 1188). There is no separate "community not found" message.

This count is the **only** structural check on a block. Nothing compares a label with a member name, and nothing checks the order of lines.

## 5. Reading the values: what each routine pops

Each routine pops lines in a fixed order. The tables of the eight reference pages give the member for every line; this section gives the shape of each routine.

| Routine | Per-plant-type lines | Single-value lines | Loops | Lines |
|---|---|---|---|---|
| `assignBgcCalpar` | 13 | 5 | none | src/CohortLookup.cpp:166-184 |
| `assignVegDimension` | 40 | 0 | `frootfrac[i]` for `i` below `MAX_ROT_LAY` = 10; `static_lai[im]` for `im` below `MINY` = 12 | src/CohortLookup.cpp:198-224 |
| `assignGroundDimension` | 0 | 15 | none | src/CohortLookup.cpp:238-254 |
| `assignEnv4Canopy` | 12 | 0 | none | src/CohortLookup.cpp:282-293 |
| `assignBgc4Vegetation` | 33 | 0 | none | src/CohortLookup.cpp:308-340 |
| `assignEnv4Ground` | 0 | 41 | `initts[i]` and `initvwc[i]` for `i` below a literal 10 | src/CohortLookup.cpp:424-452 |
| `assignBgc4Ground` | 0 | 19 | none | src/CohortLookup.cpp:466-484 |
| `assignFirePar` | 10 | 8 | `fvcombust[i]`, `fvslash[i]`, `foslburn[i]` for `i` below `NUM_FSEVR` = 5 | src/CohortLookup.cpp:498-512 |

The loop bounds are `MAX_ROT_LAY` (include/layerconst.h:30), `MINY` (include/timeconst.h:5) and `NUM_FSEVR` (include/cohortconst.h:15). Compartment indices are `I_leaf` = 0, `I_stem` = 1, `I_root` = 2 (include/cohortconst.h:9).

`assignGroundDimension` carries a commented-out loop that once read mineral texture, with a note that `cmt_dimground.txt` has no such lines (src/CohortLookup.cpp:256-268). No `minetexture` member exists in the class at this commit (include/CohortLookup.h has no such name).

## 6. What happens on a malformed file

| Problem | What the code does | Where |
|---|---|---|
| File cannot be opened | Logs fatal, `exit(-1)` | src/TEMUtilityFunctions.cpp:1097-1100 |
| Community type not in the file | Count check reports `Found 0` at severity `warn`, `exit(-1)` | src/TEMUtilityFunctions.cpp:1188-1193 |
| Too many or too few data lines in the block | Same count check, `exit(-1)` | src/TEMUtilityFunctions.cpp:1188-1193 |
| A single-value line whose first token is not a number | Logs fatal, stores `-999999.0`, **continues** | include/TEMUtilityFunctions.h:286-289 |
| A per-plant-type line with a non-numeric token, or fewer than 10 tokens before the comment | Logs fatal for that column, stores `-99999.0`, **continues** | include/TEMUtilityFunctions.h:306-309 |
| A per-plant-type line with more than 10 values | The extra values are never extracted; no message | include/TEMUtilityFunctions.h:304-310 |
| A single-value line with several values | Only the first is extracted; no message | include/TEMUtilityFunctions.h:284-286 |
| Two data lines swapped | Not detected | no check exists |

Three points on the conversion failures. First, the two sentinel values differ by a factor of ten: `-999999.0` for a single value (include/TEMUtilityFunctions.h:288) and `-99999.0` for a plant-type column (include/TEMUtilityFunctions.h:308). Second, a failed `>>` leaves the stream in a failed state, and the loop keeps using the same stream (include/TEMUtilityFunctions.h:302-310), so every column after the first bad one on that line also takes the sentinel. Third, the message is logged at `fatal` but the function returns normally: **a line that cannot be converted does not stop the run**, and the sentinel becomes the parameter value, unless a later check happens to reject it. The only later checks are the two of section 7, which cover only `cpart` and `initvegc`.

A short per-plant-type line whose comment begins directly after the values behaves as described in the table: with seven numbers followed by `//cmax:`, columns 0 to 6 are read and column 7 fails on the `/`, so columns 7, 8 and 9 take `-99999.0`.

## 7. Consistency checks the reader enforces

There are exactly two, both at the end of `assignBgc4Vegetation`, and both apply to `cmt_bgcvegetation.txt` only (src/CohortLookup.cpp:343-410). No other routine checks a range, a sign or a sum.

### 7.1 The partitioning fractions sum to one or to zero

For each plant type, the sum `cpart[I_leaf] + cpart[I_stem] + cpart[I_root]` must be almost equal to 1.0 or almost equal to 0.0 (src/CohortLookup.cpp:374-379). "Almost equal" is `temutil::AlmostEqualRelative`, which accepts a difference of at most the larger magnitude times $2\epsilon$, with $\epsilon$ the double-precision machine epsilon (src/TEMUtilityFunctions.cpp:34-52). With one argument equal to 0.0 the bound is the other magnitude times $2\epsilon$, so the zero case passes only for a sum that is exactly zero. The tolerance is at the level of floating-point rounding error, not a user-facing tolerance such as one percent: the three fractions as written in the file must add to one.

### 7.2 The initial vegetation carbon is in proportion to the partitioning fractions

For each plant type and each compartment, with $C_{sum}$ the sum of `initvegc` over the three compartments:

$$\text{percent error} = 100 \cdot \frac{\left| cpart_j \cdot C_{sum} - initvegc_j \right|}{C_{sum}}$$

The check fails if the percent error exceeds 0.1 (src/CohortLookup.cpp:383-391). The comment above the check gives the intent: `initvegc` values are measured values and `cpart` should be their fractional make-up, and the two drift apart when the file is edited by hand (src/CohortLookup.cpp:343-352).

For a plant type that is absent, all three `initvegc` are zero, so $C_{sum}$ is zero and the expression is a division of zero by zero. The code has no guard for that case (src/CohortLookup.cpp:383-388); the comparison `percent_error > 0.1` on such a value is false, so the check passes.

### 7.3 Outcome

Both checks set a flag and log at `fatal` for each failing plant type (src/CohortLookup.cpp:377-378, 389-390). A table of every plant type and compartment is logged at severity `debug` (src/CohortLookup.cpp:358-366, 394-404). If the flag is set, the routine logs `Problem with cmt_bgcvegetation.txt!!` and throws `std::runtime_error("Problem with initial parameter files!")` (src/CohortLookup.cpp:406-409). `Vegetation_Bgc::delta` relies on this check and still recomputes the sum of `cpart` itself (src/Vegetation_Bgc.cpp:352-362).

## 8. How the community type is chosen

The choice is made once per pixel, in the `Cohort` constructor (src/Cohort.cpp:47-51):

- If `force_cmt` is zero or greater, the community type is that number (src/Cohort.cpp:47-48).
- Otherwise it is the value of the variable `veg_class` at the pixel in the vegetation map file (src/Cohort.cpp:50; the read is `temutil::get_veg_class`, src/TEMUtilityFunctions.cpp:857-890, variable name at src/TEMUtilityFunctions.cpp:879).

The vegetation map file is the `IO.veg_class_file` entry of the run configuration (src/ModelData.cpp:94). `force_cmt` is the command-line option `--force-cmt`, an integer with default -1 (src/ArgHandler.cpp:24-25); its help text says that all cells are forced to the same type when several are run (src/ArgHandler.cpp:26-30). The value is copied into `ModelData` only when it is zero or greater (src/ModelData.cpp:160-163; the member defaults to -1 at src/ModelData.cpp:29). Using the option logs a warning (src/ArgHandler.cpp:173-175). A comment in the header calls it "calibration mode only" (include/ModelData.h:38), but the code that applies it has no such condition (src/Cohort.cpp:47-48).

Nothing checks that the chosen number has a block in every parameter file before the readers run; the argument handler has only a comment asking whether it should (src/ArgHandler.cpp:176). A number with no block ends the run at the first reader with the `Found 0` count message of section 4.3.

The number is turned into the `CMTnn` string and handed, with the parameter directory, to the `CohortLookup` constructor, which reads all eight files at once (src/Cohort.cpp:58, src/CohortLookup.cpp:23-38).

## 9. When the files are read, and re-read

| Occasion | What is read | Where |
|---|---|---|
| A `Cohort` is built for a pixel | All eight files, by the `CohortLookup` constructor | src/Cohort.cpp:58 |
| The same `Cohort` constructor, next statement | `cmt_dimvegetation.txt` a second time, by the `Vegetation` constructor | src/Cohort.cpp:61, src/Vegetation.cpp:52-54 |
| Calibration controller, reload all | All eight, through `CohortLookup::init()` | src/CalController.cpp:605-610 |
| Calibration controller, reload calibrated parameters | `cmt_calparbgc.txt` only, then the values are pushed into each plant type's vegetation module and the soil module | src/CalController.cpp:612-625 |

Two details on these.

**The second read of the vegetation dimension file.** The `Vegetation` constructor parses `cmt_dimvegetation.txt` itself, also expecting 40 lines (src/Vegetation.cpp:52-54). It reads the first line, which is the vegetation cover fraction, into `vegdimpar.cov` (src/Vegetation.cpp:61), discards the next four lines (src/Vegetation.cpp:62-65), reads seven lines into `sla`, `klai`, `minleaf`, `aleaf`, `bleaf`, `cleaf`, `kfoliage` (src/Vegetation.cpp:66-72), then reads the following line into `vegdimpar.cov` again, which overwrites the first assignment with the correct line (src/Vegetation.cpp:74), then `m1` to `m4` (src/Vegetation.cpp:75-78). The rest is commented out (src/Vegetation.cpp:80-88). The constructor's own comments call this brittle and ask whether it is needed (src/Vegetation.cpp:39-40, 48-49). It is superseded later, when `Vegetation::initializeParameter` copies the same twelve members from `CohortLookup` for every plant type whose cover is above zero (src/Vegetation.cpp:103-120, called at src/Cohort.cpp:239). The practical effect is that `cmt_dimvegetation.txt` is subject to the 40-line count check twice.

**Reloading all files does not, by itself, change the running model.** `reload_all_cmt_files` only refreshes the members of `CohortLookup` (src/CalController.cpp:608). The process modules hold their own copies in structures such as `bgcpar`, `calpar`, `envpar` and `vegdimpar`, filled by `initializeParameter` and similar routines when the cohort is set up (src/Cohort.cpp:238-261, 311). Only `reload_calparbgc_file` re-runs those copies, and only for the vegetation and soil biogeochemistry modules (src/CalController.cpp:619-624).

## 10. From `CohortLookup` to the process code

`CohortLookup` only stores values. Each process module receives a pointer to it (src/Cohort.cpp:154-189) and copies what it needs into its own parameter structure:

| Module | Copy routine | Destination | Where |
|---|---|---|---|
| Vegetation dimensions | `Vegetation::initializeParameter`, `initializeState` | `vegdimpar`, `cd->m_veg` | src/Vegetation.cpp:99-121, 124-161 |
| Canopy environment | `Vegetation_Env::initializeParameter`, `initializeState` | `envpar`, `ed->d_vegs` | src/Vegetation_Env.cpp:36-53 |
| Vegetation carbon and nitrogen | `Vegetation_Bgc::initializeParameter`, `initializeState` | `bgcpar`, `calpar`, `bd->m_vegs` | src/Vegetation_Bgc.cpp:69-128 |
| Ground structure | `Ground::initParameter`, `initDimension` | `snowdimpar`, `soildimpar`, `snow`, `moss`, `organic` | src/Ground.cpp:267-292 |
| Snow | `Snow_Env::initializeParameter` | `snowenvpar` | src/Snow_Env.cpp:231-234 |
| Soil environment | `Soil_Env::initializeParameter` | `envpar` | src/Soil_Env.cpp:44-51 |
| Soil carbon and nitrogen | `Soil_Bgc::initializeParameter`, `initializeState` | `bgcpar`, `calpar`, `bd->m_sois` | src/Soil_Bgc.cpp:284-330, 384-403 |
| Fire | `WildFire::initializeParameter` | `firpar` | src/WildFire.cpp:99-113 |
| Moss and organic soil layers | the `MossLayer` and `OrganicLayer` constructors, and `OrganicLayer::humify` | the layer's own `poro`, `bulkden`, `tcsolid`, `hksat` | src/MossLayer.cpp:21-44, src/OrganicLayer.cpp:21-45, 61-70 |

The vegetation modules are per plant type: each of the ten instances copies column `ipft` (for example `bgcpar.kc = chtlu->kc[ipft]`, src/Vegetation_Bgc.cpp:71). The copy in `Vegetation::initializeParameter` is skipped for a plant type whose cover fraction is not above zero (src/Vegetation.cpp:106), so the cover fraction on the first data line of `cmt_dimvegetation.txt` is what switches a column on.

## 11. Things that are not in the source

- No schema, no list of expected names, and no check of a label against a member. The label is free text.
- No range checks on any parameter, other than the two checks of section 7.
- No default values. Every one of the 196 lines must be present for every community type that is run.
- No per-pixel parameter input. Parameters vary only by community type; the parameter directory is one path for the whole run (src/ModelData.cpp:91).
- The helper `read_cmt_code` (src/TEMUtilityFunctions.cpp:1076-1079) is declared (include/TEMUtilityFunctions.h:193) and is not called by any reader in `src/CohortLookup.cpp`.
- `CohortLookup::calparbgc2str` (src/CohortLookup.cpp:57-153) prints the calibrated parameters back for the calibration controller (src/CalController.cpp:634-639). It labels the `frg` row as `kra[2] (fraction of available NPP (GPP after rm))` (src/CohortLookup.cpp:141-145); the values printed are those of `frg`, and the label is wrong.
