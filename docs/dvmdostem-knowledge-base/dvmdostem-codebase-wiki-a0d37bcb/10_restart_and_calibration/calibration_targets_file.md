**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The structure of the calibration targets file `pyddt/src/pyddt/calibration/calibration_targets.py`: its keys, which are per plant functional type or per compartment, the units it states, the community types that have an entry, the full entry for community type 21, and the community types that have parameters but no targets
**Last verified:** 2026-11-19

# The calibration targets file

## What the file is

`pyddt/src/pyddt/calibration/calibration_targets.py` (1,151 lines) is a Python module that holds the developers' calibration targets as one literal dictionary named `calibration_targets` (`pyddt/src/pyddt/calibration/calibration_targets.py:6`), followed by a few helper functions (`calibration_targets.py:1007-1141`). The values are typed into the file by hand; nothing in the file reads observations from disk. The comment at the top says as much: "could add code here to load up calibration_targets variable from the contents of an excel file...? or just plain csv?" (`calibration_targets.py:3-4`).

The file is **not read by the C++ model**. It is Python, used by the developers' tools: the driver base class looks up a community type's targets with `ct.cmtbynumber(self.cmtnum)` (`pyddt/src/pyddt/drivers/basedriver.py:267`), and the calibration viewer prints the list of entries (`pyddt/src/pyddt/calibration/calibration-viewer.py:1019`).

Three things a reader might assume and should not:

- **The dictionary is keyed by a free-text community name, not by number.** The number is a field inside each entry, `'cmtnumber'` (for example `calibration_targets.py:376`). An entry is found by number only by scanning every entry (`calibration_targets.py:1026-1030`).
- **The targets carry no uncertainty.** Each target is a single number. There is no standard deviation, range, weight, year or site field in any entry, although the developers' guide says the standard deviation "is also important to compute and store" (`docs_src/sphinx/source/calibration.rst:79-81`).
- **The numbers in this file are the developers' targets for their sites.** They are reproduced on this page as an example of the file's structure, not as values to adopt for another site.

## Top-level structure

The dictionary has 38 top-level keys: one metadata block and 37 community entries.

| Top-level key | Lines | What it is |
|---|---|---|
| `"meta"` | `calibration_targets.py:10-31` | Units, description, short name and NetCDF output name for each target key. It has **no** `'cmtnumber'` field |
| `"BLANK"` | `calibration_targets.py:34-57` | Community type 0. Marked "WARNING: JUNK, PLACEHOLDER VALUES! USE AT YOUR OWN RISK!" (`:33`); every value is zero |
| 36 named community entries | `calibration_targets.py:59-1003` | One per community type, each with a `'cmtnumber'` |

## The keys of a community entry

A standard entry has 14 keys. The table gives each key's shape and the units the file states for it. Two places state units: the `meta` block, and the trailing comment on each line of the first entries (for example `calibration_targets.py:37-49`). Where the two differ, both are given.

| Key | Shape | Units in `meta` | Units in the line comment | Short name in comment | NetCDF name in `meta` |
|---|---|---|---|---|---|
| `'cmtnumber'` | one integer | | | | |
| `'PFTNames'` | list, one string per plant functional type | | | | |
| `'GPPAllIgnoringNitrogen'` | list, one value per plant functional type | `g/m2/year` (`:11`) | `gC/m2/year` (`:37`) | `ingpp` | `INGPP` |
| `'NPPAllIgnoringNitrogen'` | list, one value per plant functional type | `g/m2/year` (`:12`) | `gC/m2/year` (`:38`) | `innpp` | `INNPP` |
| `'NPPAll'` | list, one value per plant functional type | `g/m2/year` (`:13`) | `gC/m2/year` (`:39`) | `npp` | `NPP` |
| `'Nuptake'` | list, one value per plant functional type | `g/m2/year` (`:14`) | `gN/m2/year` (`:40`) | `nuptake` | `?` (`:14`) |
| `'VegCarbon'` | dictionary with keys `'Leaf'`, `'Stem'`, `'Root'`, each a list with one value per plant functional type | `g/m2` (`:16-18`) | `gC/m2` (`:42-44`) | `vegcl`, `vegcw`, `vegcr` | `VEGC` |
| `'VegStructuralNitrogen'` | dictionary with keys `'Leaf'`, `'Stem'`, `'Root'`, each a list with one value per plant functional type | `g/m2` (`:21-23`) | `gN/m2` (`:47-49`) | `vegnl`, `vegnw`, `vegnr` | `VEGN` |
| `'MossDeathC'` | one number for the whole community | `g/m2` (`:25`) | none | `dmossc` | `LFNVC` |
| `'CarbonShallow'` | one number for the whole community | `g/m2` (`:26`) | none | `shlwc` | `SHLWC` |
| `'CarbonDeep'` | one number for the whole community | `g/m2` (`:27`) | none | `deepc` (the `meta` comment field reads `deep`) | `DEEPC` |
| `'CarbonMineralSum'` | one number for the whole community | `g/m2` (`:28`) | none | `minec` | `MINEC` |
| `'OrganicNitrogenSum'` | one number for the whole community | **empty string** (`:29`) | none | `soln` | `ORGN` |
| `'AvailableNitrogenSum'` | one number for the whole community | **empty string** (`:30`) | none | `avln` | `AVLN` |

Reading the table:

- **Per plant functional type:** the four flux keys (`GPPAllIgnoringNitrogen`, `NPPAllIgnoringNitrogen`, `NPPAll`, `Nuptake`). Index `i` of the list is plant functional type `i` of that community, in the order of `'PFTNames'`.
- **Per plant functional type and per compartment:** `VegCarbon` and `VegStructuralNitrogen`. The compartment is the dictionary key and the plant functional type is the list index. The file's short names call the stem compartment `w` (`vegcw`, `vegnw`).
- **One value for the whole community:** the six soil and moss keys.
- **Units of the two soil nitrogen keys are not stated in the file.** `meta` holds an empty string for both (`calibration_targets.py:29-30`), and their lines carry no unit comment (`:55-56`).
- **The NetCDF output for `Nuptake` is not stated.** `meta` holds `'?'` (`calibration_targets.py:14`).
- **There is no target for GPP with nitrogen limitation.** The file has `GPPAllIgnoringNitrogen` and `NPPAll`, and no `GPPAll` key, although the developers' guide lists both GPP and NPP as targets with nitrogen limitation (`docs_src/sphinx/source/calibration.rst:98-102`) and the staged procedure tunes `nmax` against "actual GPP" (`calibration.rst:242-243`).

### How these keys line up with what the model writes in calibration mode

The key names are the same names the model uses in its calibration-mode JSON files, which is how the developers' viewer overlays targets on model output. Each line below was checked in `Runner::output_caljson_yearly`.

| Targets key | Same key in the yearly JSON | Model variable written |
|---|---|---|
| `GPPAllIgnoringNitrogen` | `PFT<n>.GPPAllIgnoringNitrogen` | `bd[pft].y_a2v.ingppall` (`src/Runner.cpp:852`) |
| `NPPAllIgnoringNitrogen` | `PFT<n>.NPPAllIgnoringNitrogen` | `bd[pft].y_a2v.innppall` (`src/Runner.cpp:853`) |
| `NPPAll` | `PFT<n>.NPPAll` | `bd[pft].y_a2v.nppall` (`src/Runner.cpp:847`) |
| `VegCarbon.Leaf/Stem/Root` | `PFT<n>.VegCarbon.Leaf/Stem/Root` | `bd[pft].y_vegs.c[I_leaf/I_stem/I_root]` (`src/Runner.cpp:827-829`) |
| `VegStructuralNitrogen.Leaf/Stem/Root` | `PFT<n>.VegStructuralNitrogen.Leaf/Stem/Root` | `bd[pft].y_vegs.strn[...]` (`src/Runner.cpp:830-832`) |
| `MossDeathC` | `MossDeathC` | `bdall->y_v2soi.mossdeathc` (`src/Runner.cpp:728`) |
| `CarbonShallow` | `CarbonShallow` | `bdall->y_soid.shlwc` (`src/Runner.cpp:717`) |
| `CarbonDeep` | `CarbonDeep` | `bdall->y_soid.deepc` (`src/Runner.cpp:718`) |
| `CarbonMineralSum` | `CarbonMineralSum` | `y_soid.mineac + y_soid.minebc + y_soid.minecc` (`src/Runner.cpp:719-721`) |
| `OrganicNitrogenSum` | `OrganicNitrogenSum` | `bdall->y_soid.orgnsum` (`src/Runner.cpp:716`) |
| `AvailableNitrogenSum` | `AvailableNitrogenSum` | `bdall->y_soid.avlnsum` (`src/Runner.cpp:715`) |
| `Nuptake` | **no key of that name.** The JSON has `StNitrogenUptake`, `InNitrogenUptake`, `LabNitrogenUptake` and `TotNitrogenUptake` per plant type (`src/Runner.cpp:873-876`) | which of them the `Nuptake` target is compared with is not stated in the targets file |

## Departures from the standard entry

Not every entry has exactly the 14 standard keys or ten-element lists. These were found by loading the module's dictionary and comparing key sets and list lengths.

| Community types | Departure | Cited at |
|---|---|---|
| 0, 1, 2, 3, 4, 6, 7, 13, 14, 15, 21, 44 | the 14 standard keys, nothing more | for example `calibration_targets.py:375-399` |
| 5 | two extra keys, `'RE'` and `'NEE'`, each marked "** JUNK VALUE FOR TESTING! **" | `calibration_targets.py:183-184` |
| 8, 9 | **no `'PFTNames'` key**: the line is commented out | `calibration_targets.py:248`, `:274` |
| 50, 51, 52, 55, 56, 57, 60, 61, 65, 66, 67, 69, 70, 71, 73, 74, 75, 76, 82, 90, 92, 93 | one extra key, `'EcosystemRespiration'`, a single number. `meta` has no entry for it, so its units are not stated | for example `calibration_targets.py:450` |
| 13 | `'GPPAllIgnoringNitrogen'` has **8** values, not 10; the other lists of this entry have 10 | `calibration_targets.py:301` |
| 14, 15 | every per-plant-type list, `'PFTNames'` included, has **9** values, not 10 | for example `calibration_targets.py:325-326` |
| 0, 61, 76 | `'PFTNames'` repeats the placeholder `'PFT0'` at index 8 where `'PFT8'` would be expected | `calibration_targets.py:36`, `:612`, `:874` |

The model has ten plant functional types per community (`NUM_PFT = 10`, `include/cohortconst.h:5`), so a consumer that indexes these lists by plant functional type 0 to 9 will run past the end of the lists of community types 13 (one key), 14 and 15.

## The helper functions

| Function | What it does | Cited at |
|---|---|---|
| `cmtbynumber(cmtnum)` | scans the entries, skipping any without a `'cmtnumber'` key, and returns `{name: entry}` for the first whose number equals `cmtnum`. Raises `RuntimeError("Can't find cmtnumber: ...")` if none matches | `calibration_targets.py:1007-1030` |
| `cmtnames()` | returns every top-level key, which includes `"meta"` | `calibration_targets.py:1033-1035` |
| `cmtnumbers()` | returns `data['cmtnumber']` for every top-level entry, with no check that the key exists | `calibration_targets.py:1037-1039` |
| `caltargets2prettystring()`, `...2()`, `...3()` | formatted lists of number and name, also reading `['cmtnumber']` from every entry without a check | `calibration_targets.py:1041-1069` |
| `toxl()` | writes the dictionary to an Excel workbook `example.xls`; described in its own docstring as "a total hack attempt" | `calibration_targets.py:1072-1133` |
| `frmxl()` | prints "NOT IMPLEMENTED" | `calibration_targets.py:1138-1139` |

**`cmtnumbers()` raises `KeyError: 'cmtnumber'` at this commit**, because the `"meta"` block has no `'cmtnumber'` field and the function does not skip it. This was confirmed by loading the module's file and calling the function (no model run is involved). The three `caltargets2prettystring` functions and `toxl()` index the same key in the same unguarded way (`calibration_targets.py:1045`, `:1052`, `:1063`, `:1098`), so by reading they fail the same way; only `cmtnumbers()` was executed. `cmtbynumber()` is the one lookup that guards the key (`calibration_targets.py:1027`) and it is the one the drivers use.

## Community types that have a targets entry

37 entries carry a `'cmtnumber'`. Listed in the order of the file.

| Community type number | Entry name in the file | `'cmtnumber'` line |
|---|---|---|
| 0 | `BLANK` (placeholder, all zeros) | `calibration_targets.py:35` |
| 1 | `black spruce forest` | `:60` |
| 2 | `white spruce forest` | `:86` |
| 3 | `deciduous forest` | `:112` |
| 4 | `shrub tundra` | `:138` |
| 5 | `tussock tundra` | `:166` |
| 6 | `wet sedge tundra` | `:194` |
| 7 | `heath tundra` | `:220` |
| 8 | `Shrubland` | `:246` |
| 9 | `Shrub tundra EML` | `:272` |
| 13 | `Black Spruce Peatland` | `:298` |
| 14 | `Boreal Birch Forest` | `:323` |
| 15 | `Boreal Black Spruce Forest` | `:350` |
| 21 | `Tussock tundra EML` | `:376` |
| 44 | `shrub tundra kougarok` | `:402` |
| 50 | `Shrub Tundra TVC` | `:428` |
| 51 | `Tussock Tundra TVC` | `:454` |
| 52 | `Heath-lichen TVC` | `:480` |
| 55 | `Arctic Fen` | `:507` |
| 56 | `Mixed Tundra` | `:533` |
| 57 | `Heath Tundra Daring Lake` | `:559` |
| 60 | `peat plateau` | `:585` |
| 61 | `scotty creek bog` | `:611` |
| 65 | `Mature Aspen` | `:637` |
| 66 | `Mature Jack Pine` | `:663` |
| 67 | `Mixed Forest-Groundhog River` | `:689` |
| 69 | `Black Spruce- BOREAS` | `:715` |
| 70 | `Dwarf Shrub-Chokurdakh` | `:741` |
| 71 | `LarchForest- Yakutsk Spasskaya Pad` | `:767` |
| 73 | `Tussock Tundra-Cherskii` | `:793` |
| 74 | `Scots Pine-Zotino` | `:819` |
| 75 | `Bog-Igarka` | `:846` |
| 76 | `Shrub Tundra-Seida` | `:873` |
| 82 | `ScotsPine-Fennosc` | `:900` |
| 90 | `Heath-Zachenberg` | `:927` |
| 92 | `Bog-Abisko` | `:954` |
| 93 | `WetSedgeTundra-Aventdalen` | `:980` |

As a plain list: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 15, 21, 44, 50, 51, 52, 55, 56, 57, 60, 61, 65, 66, 67, 69, 70, 71, 73, 74, 75, 76, 82, 90, 92, 93.

## Community types with parameters but no targets entry

`parameters/cmt_calparbgc.txt` defines 37 community types, one block per `// CMTnn //` header line. Their numbers, in file order: 0, 1, 2, 3, 4, 5, 6, 7, 12, 13, 14, 15, 20, 21, 31, 44, 50, 51, 52, 55, 56, 57, 60, 65, 66, 67, 69, 70, 71, 73, 74, 75, 76, 82, 90, 92, 93 (header lines at `parameters/cmt_calparbgc.txt:4`, `:26`, `:47`, `:68`, `:89`, `:112`, `:133`, `:154`, `:175`, `:196`, `:218`, `:240`, `:262`, `:283`, `:304`, `:325`, `:346`, `:367`, `:388`, `:409`, `:430`, `:451`, `:472`, `:493`, `:514`, `:535`, `:556`, `:577`, `:598`, `:619`, `:640`, `:661`, `:682`, `:703`, `:725`, `:746`, `:767`).

Comparing the two lists of numbers:

**Three community types have calibration parameters and no targets entry under their number:**

| Community type | Name in the parameter file | Header line |
|---|---|---|
| **12** | Lowland Boreal Wet Shrubland | `parameters/cmt_calparbgc.txt:175` |
| **20** | EML Shrub Tundra | `parameters/cmt_calparbgc.txt:262` |
| **31** | Boreal Bog | `parameters/cmt_calparbgc.txt:304` |

**Community type 20 (EML shrub tundra) is confirmed to be one of them.** No entry of the targets file has `'cmtnumber': 20`, so `cmtbynumber(20)` raises `RuntimeError` (`calibration_targets.py:1030`).

**Three targets entries have a number that no parameter block uses:**

| `'cmtnumber'` | Entry name | Line |
|---|---|---|
| 8 | `Shrubland` | `calibration_targets.py:245-246` |
| 9 | `Shrub tundra EML` | `calibration_targets.py:271-272` |
| 61 | `scotty creek bog` | `calibration_targets.py:610-611` |

### The two lists probably describe the same communities under different numbers, for two of the three

This is an observation from names in the two files, not a statement that the numbers were ever meant to match. Neither file says so.

- **Targets entry 9 and parameter block 20.** The targets entry is named "Shrub tundra EML" and its commented-out plant type names are `'Betnan', 'Carex', 'Ericoid', 'Feather', 'Lichen', 'Othmoss', 'Rubcha', 'Misc.', 'Misc.', 'Misc.'` (`calibration_targets.py:271-274`). Parameter block 20 is named "EML Shrub Tundra" and its plant type names are `Betnan Carex Ericoid Feather Lichen OthMoss Rubcha Misc1 Misc2 Misc3` (`parameters/cmt_calparbgc.txt:262-263`). The seven named plant types are the same and in the same order. The entry's own heading comment is "Prepared from EML??" (`calibration_targets.py:270`).
- **Targets entry 8 and parameter block 12.** The targets entry is named "Shrubland" with commented-out names `'D.Shrub', 'E.Shrub', 'D.Tree', 'E.Tree', 'Forbs', 'Gram', 'Feather', 'Lichen', 'Equisetum', 'Misc.'` (`calibration_targets.py:245-248`); its heading says it was prepared from work "in the Yukon Flats" (`:244`). Parameter block 12 is "Lowland Boreal Wet Shrubland" with names `DecShrub EvrShrub DecTree EvrTree Forbs Gram Feather Lichen Equisetum PFT9` (`parameters/cmt_calparbgc.txt:175-176`). Nine plant types correspond in order.
- **Targets entry 61 and parameter block 31 do not obviously correspond.** Entry 61 is "scotty creek bog" with names `'Sphagnum', 'EgreenTrees', 'Sedges', 'EricShrubs', 'Forbs', ...` (`calibration_targets.py:610-612`); block 31 is "Boreal Bog" with names `Sphagnum Sedge DecShrub EvrShrub Forbs Moss` (`parameters/cmt_calparbgc.txt:304-305`). The plant type lists differ in order and content, so no correspondence is claimed.

The practical consequence is the same either way: **a lookup by community type number finds no targets for 12, 20 or 31**, and the developers' drivers look up by number (`pyddt/src/pyddt/drivers/basedriver.py:267`). Anyone calibrating community type 20 must supply targets, or decide for themselves, with evidence from outside these two files, that entry 9 is the intended one.

## The full entry for community type 21 (EML tussock tundra)

The entry is `calibration_targets.py:374-399`. Its heading comment reads "Prepared from EML??  Need Nuptake   created from excel file sent by Helene August 2022" (`:374`). The dictionary key is `"Tussock tundra EML"` (`:375`) and `'cmtnumber'` is 21 (`:376`). It has the 14 standard keys and every list has ten values.

Per plant functional type (`calibration_targets.py:378-382`); units as stated in the entry's own line comments:

| Plant functional type | `PFTNames` (`:378`) | `GPPAllIgnoringNitrogen`, gC/m2/year (`:379`) | `NPPAllIgnoringNitrogen`, gC/m2/year (`:380`) | `NPPAll`, gC/m2/year (`:381`) | `Nuptake`, gN/m2/year (`:382`) |
|---|---|---|---|---|---|
| 0 | `Decidsh` | 21.831 | 10.915 | 7.277 | 0.043 |
| 1 | `Egreensh` | 132.247 | 66.124 | 44.082 | 0.429 |
| 2 | `Sedge` | 301.40 | 150.70 | 100.47 | 0.930 |
| 3 | `Forbs` | 1.792 | 0.896 | 0.598 | 0.011 |
| 4 | `Lichen` | 15.469 | 7.735 | 5.156 | 0.040 |
| 5 | `Omoss` | 49.072 | 24.536 | 16.357 | 0.126 |
| 6 | `Sphag` | 26.139 | 13.070 | 8.713 | 0.086 |
| 7 | `PFT7` | 0.00 | 0.00 | 0.00 | 0.00 |
| 8 | `PFT8` | 0.00 | 0.00 | 0.00 | 0.00 |
| 9 | `PFT9` | 0.00 | 0.00 | 0.00 | 0.00 |

Per plant functional type and compartment, vegetation carbon in gC/m2 (`calibration_targets.py:383-387`) and structural nitrogen in gN/m2 (`:388-392`):

| Plant functional type | `VegCarbon.Leaf` (`:384`) | `VegCarbon.Stem` (`:385`) | `VegCarbon.Root` (`:386`) | `VegStructuralNitrogen.Leaf` (`:389`) | `VegStructuralNitrogen.Stem` (`:390`) | `VegStructuralNitrogen.Root` (`:391`) |
|---|---|---|---|---|---|---|
| 0 `Decidsh` | 2.464 | 71.674 | 105.495 | 0.044 | 0.892 | 1.271 |
| 1 `Egreensh` | 33.925 | 230.388 | 169.930 | 0.660 | 1.861 | 1.609 |
| 2 `Sedge` | 118.20 | 0.00 | 205.57 | 2.189 | 0.000 | 3.180 |
| 3 `Forbs` | 0.165 | 0.000 | 2.599 | 0.006 | 0.000 | 0.092 |
| 4 `Lichen` | 24.75 | 0.00 | 0.00 | 0.19 | 0.00 | 0.00 |
| 5 `Omoss` | 133.78 | 0.00 | 0.00 | 2.065 | 0.00 | 0.00 |
| 6 `Sphag` | 7.088 | 0.00 | 0.00 | 0.139 | 0.000 | 0.000 |
| 7 `PFT7` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 8 `PFT8` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| 9 `PFT9` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |

Whole-community values (`calibration_targets.py:393-398`); units from the `meta` block, since these lines carry none:

| Key | Value | Units per `meta` | Line |
|---|---|---|---|
| `MossDeathC` | 0.00 | g/m2 | `:393` |
| `CarbonShallow` | 4365.66 | g/m2 | `:394` |
| `CarbonDeep` | 12814.11 | g/m2 | `:395` |
| `CarbonMineralSum` | 43416.95 | g/m2 | `:396` |
| `OrganicNitrogenSum` | 1998.37 | not stated | `:397` |
| `AvailableNitrogenSum` | 1.70 | not stated | `:398` |

Observations on this entry, each checkable against the numbers above:

- **`NPPAllIgnoringNitrogen` is half of `GPPAllIgnoringNitrogen` for every plant type** (for example 150.70 against 301.40 for the sedge; 66.124 against 132.247 for the evergreen shrub, to rounding). The not-nitrogen-limited NPP target is therefore a fixed fraction of the GPP target here, not an independent measurement.
- **`GPPAllIgnoringNitrogen` is about three times `NPPAll`, and `NPPAllIgnoringNitrogen` about 1.5 times `NPPAll`,** for every plant type (301.40 / 100.47 = 3.00 and 150.70 / 100.47 = 1.50 for the sedge). The factor 1.5 is the upper end of the fertilization-factor range, 1.25 to 1.5, that the developers' guide gives for sites without a fertilization experiment (`docs_src/sphinx/source/calibration.rst:150-154`). The file does not say the values were derived that way; the ratios are simply what the numbers show.
- **The `Nuptake` values are flagged as wanting by the entry's own heading**, which says "Need Nuptake" (`calibration_targets.py:374`).
- **`CarbonShallow` and `CarbonDeep` are identical, to the last digit, to those of targets entry 9, "Shrub tundra EML"** (4365.66 and 12814.11 at `calibration_targets.py:290-291` and at `:394-395`). The two entries share their organic-soil carbon targets and differ in the mineral carbon, organic nitrogen and available nitrogen targets.
- **Plant types with zero stem or root carbon have zero in the matching nitrogen slot**, so the non-vascular types (lichen and the two mosses) have a leaf compartment only.

The plant type names of this entry match the names in the parameter block of the same number: `Decidsh Egreensh Sedge Forbs Lichen OMoss Sphag PFT7 PFT8 PFT9` (`parameters/cmt_calparbgc.txt:284`), so for community type 21 the targets and the parameters are aligned by index.

## Summary for a user of this file

- One entry per community, found by scanning for `'cmtnumber'`; 37 entries, of which number 0 is a zero placeholder.
- Four flux targets per plant functional type, two pool targets per plant functional type and compartment, six whole-community soil and moss targets.
- Units are g/m2/year for fluxes and g/m2 for pools where the file states them; it does not state them for the two soil nitrogen keys or for `EcosystemRespiration`.
- No uncertainty, no observation year, no site coordinates.
- Community types **12, 20 and 31** have parameters and no targets under their number; targets entries **8, 9 and 61** have no parameter block under theirs.
- List lengths are not uniformly ten: check community types 13, 14 and 15 before indexing.
