**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The soil file (`readi.f`): header record, the 53 per-layer rows, units, unknown-value sentinels and how they are filled, layer-count rules, and the unit conversions applied on read
**Last verified:** 2026-11-27

# Soil file

The soil file is named per rectangle of cells by the topography file (`f77src/ecosys_core/readi.f:159-164`) and read by `READI` once per cell, then rewound (`f77src/ecosys_core/readi.f:165-166`, `f77src/ecosys_core/readi.f:346`). It has one header record followed by 53 rows, each row holding one variable across soil layers. All reads are list-directed, so values may be separated by blanks or commas, and each READ starts a new line and ignores any values left over on the line it consumed.

## Header record (record 1, 20 values)

The header is read into a real buffer `datav(1:20)` and then distributed (`f77src/ecosys_core/readi.f:196-216`); integer fields are converted with `int()`, so they may be written as `1.00`. The meanings come from the comment block at `f77src/ecosys_core/readi.f:181-188`.

| Pos | Variable | Type after conversion | Units | Meaning |
|---|---|---|---|---|
| 1 | `PSIFC` | real | MPa | water potential at field capacity; overwritten with -0.033 if any layer's FC is unknown (`readi.f:358-360`) |
| 2 | `PSIWP` | real | MPa | water potential at wilting point; overwritten with -1.5 if any layer's WP is unknown (`readi.f:364-366`) |
| 3 | `ALBS` | real | none | wet soil albedo |
| 4 | `PH(0)` | real | pH | surface litter pH |
| 5 | `RSC(1,0)` | real | g m-2 | C in fine (non-woody) surface litter; floored at 1.0E-06 (`readi.f:348`) |
| 6 | `RSN(1,0)` | real | g m-2 | N in fine surface litter; floored at 0.04E-06 (`readi.f:349`) |
| 7 | `RSP(1,0)` | real | g m-2 | P in fine surface litter; floored at 0.004E-06 (`readi.f:350`) |
| 8 | `RSC(0,0)` | real | g m-2 | C in woody surface litter |
| 9 | `RSN(0,0)` | real | g m-2 | N in woody surface litter |
| 10 | `RSP(0,0)` | real | g m-2 | P in woody surface litter |
| 11 | `RSC(2,0)` | real | g m-2 | C in surface manure |
| 12 | `RSN(2,0)` | real | g m-2 | N in surface manure |
| 13 | `RSP(2,0)` | real | g m-2 | P in surface manure |
| 14 | `IXTYP(1)` | integer | none | plant residue type code for the surface litter chemistry (see below) |
| 15 | `IXTYP(2)` | integer | none | manure type code: 1 ruminant, 2 non-ruminant, other values the default (`f77src/ecosys_core/starts.f:926-947`) |
| 16 | `NUI` | integer | none | index of the soil surface layer; the first layer read |
| 17 | `NJ` | integer | none | maximum rooting layer |
| 18 | `NL1` | integer | none | number of additional layers below `NJ` that have data in the file |
| 19 | `NL2` | integer | none | number of additional layers below those that have no data (generated) |
| 20 | `ISOILR` | integer | none | 0 natural, 1 reconstructed soil profile; changes how humus is split into fractions (`f77src/ecosys_core/starts.f:964-1011`) |

The comment describes `IXTYP` as "surface litter type:1=plant,2=manure" (`readi.f:185`), but the code uses the two elements as two separate type codes. `IXTYP(1)` selects the protein, carbohydrate, cellulose and lignin fractions of the fine surface litter: 1 maize, 2 wheat, 3 soybean, 4 new straw, 5 old straw, 6 compost, 7 green manure, 8 new deciduous forest, 9 new coniferous forest, 10 old deciduous forest, 11 old coniferous forest, any other value a default (`f77src/ecosys_core/starts.f:812-907`).

## Layer-count rules

From the header (`f77src/ecosys_core/readi.f:218-222`):

- `NU=NUI` is the first layer with data; `NK=NJ+1`.
- `NM=NJ+NL1` is the last layer with data. Every per-layer row is read as `(X(L), L=NU..NM)`, so **each row must supply `NM-NU+1` values**. Extra values on a line are ignored; fewer values make the READ continue onto the next line and misalign every later row.
- `NL=NLI=NM+NL2` is the number of active layers. Layers `NM+1` to `NL` are generated (below).
- `NM` and `NL` must not exceed `JZ=20` (`f77src/ecosys_core/parameters.h:1`); the generation loop runs to `JZ` (`readi.f:455`).

**Sample `s022852`** has header `NUI=1`, `NJ=6`, `NL1=0`, `NL2=0`, `ISOILR=1`, so 6 layers are read and simulated (`NM=NL=6`) although every row of the file holds 19 values. The 7th and later values are present but never read; for example the depth row continues `1.16,1.52,0.00,...` beyond layer 6 (row 2 of the file).

## The 53 per-layer rows

Each row holds the variable for layers `NU..NM`. "Unknown" means the source treats a negative value as missing and estimates it.

| File row | Variable | Units on input | Unknown if | Meaning | Read at |
|---|---|---|---|---|---|
| 2 | `CDPTH` | m | not allowed | depth to the bottom of the layer; must be positive (`readi.f:230-236` stops with "not sufficient input data in line 2") and increasing (`starts.f:517-523` stops on a negative thickness) | `readi.f:229` |
| 3 | `BKDSI` | Mg m-3 | not allowed | initial bulk density; 0 means a water layer (`readi.f:227`) | `readi.f:237` |
| 4 | `FC` | m3 m-3 | `<0` | field capacity | `readi.f:244` |
| 5 | `WP` | m3 m-3 | `<0` | wilting point | `readi.f:245` |
| 6 | `SCNV` | mm h-1 | `<0` | vertical saturated hydraulic conductivity | `readi.f:246` |
| 7 | `SCNH` | mm h-1 | `<0` | lateral saturated hydraulic conductivity | `readi.f:247` |
| 8 | `CSAND` | kg Mg-1 | no | sand content | `readi.f:254` |
| 9 | `CSILT` | kg Mg-1 | no | silt content; clay is `1000-sand-silt` (`readi.f:542-543`) | `readi.f:255` |
| 10 | `FHOL` | fraction | no | macropore fraction | `readi.f:256` |
| 11 | `ROCK` | fraction | no | rock fraction | `readi.f:257` |
| 12 | `PH` | pH | no | soil pH | `readi.f:264` |
| 13 | `CEC` | cmol kg-1 | `<0` | cation exchange capacity | `readi.f:265` |
| 14 | `AEC` | cmol kg-1 | no | anion exchange capacity | `readi.f:266` |
| 15 | `CORGC` | kg Mg-1 | no | total soil organic C | `readi.f:273` |
| 16 | `CORGR` | kg Mg-1 | no | particulate organic C (part of total SOC) | `readi.f:274` |
| 17 | `CORGN` | g Mg-1 | `<0` | soil organic N | `readi.f:275` |
| 18 | `CORGP` | g Mg-1 | `<0` | soil organic P | `readi.f:276` |
| 19 | `CNH4` | g Mg-1 | no | soluble plus exchangeable NH4 (as N) | `readi.f:282` |
| 20 | `CNO3` | g Mg-1 | no | soluble plus exchangeable NO3 (as N) | `readi.f:283` |
| 21 | `CPO4` | g Mg-1 | no | soluble plus exchangeable H2PO4 (as P) | `readi.f:284` |
| 22 | `CAL` | g Mg-1 | `<0` | soluble Al (saturated paste extract) | `readi.f:291` |
| 23 | `CFE` | g Mg-1 | `<0` | soluble Fe | `readi.f:292` |
| 24 | `CCA` | g Mg-1 | `<0` | soluble Ca; a negative value is unknown and is replaced by `AMIN1(CCAMX, SPCAC/(CCO31*A2**2))`, the lesser of `CCAMX` and the calcite solubility (`starte.f:243-244`), as `CAL` and `CFE` are | `readi.f:293` |
| 25 | `CMG` | g Mg-1 | no | soluble Mg | `readi.f:294` |
| 26 | `CNA` | g Mg-1 | no | soluble Na | `readi.f:295` |
| 27 | `CKA` | g Mg-1 | no | soluble K | `readi.f:296` |
| 28 | `CSO4` | g Mg-1 | no | soluble SO4 (as S) | `readi.f:297` |
| 29 | `CCL` | g Mg-1 | no | soluble Cl | `readi.f:298` |
| 30 | `CALPO` | g Mg-1 | no | precipitated AlPO4 (as P, from the divisor) | `readi.f:305` |
| 31 | `CFEPO` | g Mg-1 | no | precipitated FePO4 | `readi.f:306` |
| 32 | `CCAPD` | g Mg-1 | no | precipitated CaHPO4 | `readi.f:307` |
| 33 | `CCAPH` | g Mg-1 | no | precipitated apatite | `readi.f:308` |
| 34 | `CALOH` | g Mg-1 | no | precipitated Al(OH)3 | `readi.f:309` |
| 35 | `CFEOH` | g Mg-1 | no | precipitated Fe(OH)3 | `readi.f:310` |
| 36 | `CCACO` | g Mg-1 | no | precipitated CaCO3 | `readi.f:311` |
| 37 | `CCASO` | g Mg-1 | no | precipitated CaSO4 | `readi.f:312` |
| 38 | `GKC4` | none | no | Gapon selectivity coefficient Ca-NH4 | `readi.f:319` |
| 39 | `GKCH` | none | no | Gapon Ca-H | `readi.f:320` |
| 40 | `GKCA` | none | no | Gapon Ca-Al | `readi.f:321` |
| 41 | `GKCM` | none | no | Gapon Ca-Mg | `readi.f:322` |
| 42 | `GKCN` | none | no | Gapon Ca-Na | `readi.f:323` |
| 43 | `GKCK` | none | no | Gapon Ca-K | `readi.f:324` |
| 44 | `THW` | code or m3 m-3 | see codes | initial water content | `readi.f:328` |
| 45 | `THI` | code or m3 m-3 | see codes | initial ice content | `readi.f:329` |
| 46 | `RSC(1,L)` | g m-2 | no | C in fine litter (non-woody residue) in the layer | `readi.f:337` |
| 47 | `RSN(1,L)` | g m-2 | no | N in fine litter | `readi.f:338` |
| 48 | `RSP(1,L)` | g m-2 | no | P in fine litter | `readi.f:339` |
| 49 | `RSC(0,L)` | g m-2 | no | C in woody litter | `readi.f:340` |
| 50 | `RSN(0,L)` | g m-2 | no | N in woody litter | `readi.f:341` |
| 51 | `RSP(0,L)` | g m-2 | no | P in woody litter | `readi.f:342` |
| 52 | `RSC(2,L)` | g m-2 | no | C in manure | `readi.f:343` |
| 53 | `RSN(2,L)` | g m-2 | no | N in manure | `readi.f:344` |
| 54 | `RSP(2,L)` | g m-2 | no | P in manure | `readi.f:345` |

The units are those stated in the comments next to the READs (`f77src/ecosys_core/readi.f:226-335`). The comment for the precipitated minerals lists `CCACO,CCASO` as "CaSO4,CaCO3" (`readi.f:303`) in the opposite order to the variable names; the divisors used later (`CCACO/40`, `CCASO/40`, `readi.f:573-574`) do not distinguish them, so the variable names (`CACO` carbonate, `CASO` sulfate) are the better guide. The sample `s022852` has exactly 54 lines, matching one header plus 53 rows.

### Initial water and ice codes (rows 44 and 45)

The comment gives the code set: greater than 1 saturated, exactly 1 field capacity, exactly 0 wilting point, less than 0 zero, between 0 and 1 a volumetric fraction (`f77src/ecosys_core/readi.f:331`). How the codes are resolved, and the cases where they behave unexpectedly, are on [initialization.md](initialization.md). The sample uses `THW=1.00` (field capacity) and `THI=0.00` in every layer.

## How unknown values are filled

| Variable | Flag set at | Filled at | Rule |
|---|---|---|---|
| `FC`, `WP` | `ISOIL(1)` and `ISOIL(2)` set to 1 when negative (`readi.f:358-369`) | `hour1.f:771-811` | if either flag is set, **both** FC and WP are re-estimated from sand, clay and SOC for mineral soils (SOC below `FORGW=0.25E+06` g Mg-1, `f77src/ecosys_core/hour1.f:100`), or from bulk density classes for organic soils, then divided by `1-FHOL` and capped (FC at 0.75 porosity, WP at 0.75 FC) (`f77src/ecosys_core/hour1.f:772-803`). A supplied FC is discarded when WP is unknown, and the reverse. |
| `SCNV`, `SCNH` | `ISOIL(3)` and `ISOIL(4)` (`readi.f:370-379`) | `hour1.f:867-891` | estimated from porosity and the water content at -0.033 MPa for mineral soils, or from bulk density for organic soils |
| `CORGN` | negative | `readi.f:579-583` | `min(0.125*SOC, 890*(SOC/1e4)**0.80)` with SOC in g Mg-1 |
| `CORGP` | negative | `readi.f:584-588` | `min(0.0125*SOC, 120*(SOC/1e4)**0.52)` |
| `CEC` | negative | `readi.f:589-593` | `10*(200*2*SOC/1e6 + 80*clay + 20*silt + 5*sand)` in mol Mg-1, with texture as mass fractions |
| `CAL`, `CFE` | negative (the sign survives the conversion at `readi.f:559-560`) | `solute.f:2674-2683` | replaced by the Al(OH)3 or Fe(OH)3 solubility limit at the layer pH; a non-negative value is capped by the same limit |

The sample marks FC, WP, SCNV, SCNH (rows 4 to 7), CORGN, CORGP (rows 17 and 18) and CAL, CFE (rows 22 and 23) as unknown with `-1.00`. Other rows have no sentinel handling: a negative sand content, for example, is used as given.

## Conversions applied on read

After reading, `READI` converts the inputs to internal units for layers 1 to `NL` (`f77src/ecosys_core/readi.f:533-594`):

| Variable | Conversion | Citation |
|---|---|---|
| `BKDS` | `BKDS=BKDSI`; if 0, macropores are set to 0 | `readi.f:535-536` |
| `FMPR` | micropore fraction `(1-ROCK)*(1-FHOL)` | `readi.f:537` |
| `SCNV`, `SCNH` | `0.098*K*FMPR`, from mm h-1 to m2 MPa-1 h-1 (comment `readi.f:527`) | `readi.f:540-541` |
| `CCLAY` | `max(0, 1000-(sand+silt))` | `readi.f:542-543` |
| `CORGC`, `CORGR` | times 1000, from kg Mg-1 to g Mg-1 | `readi.f:544-545` |
| `CSAND`, `CSILT`, `CCLAY` | times 1.0E-03 and times `max(0, 1-SOC/0.55E+06)`, so texture becomes a mass fraction of the mineral part | `readi.f:548-553` |
| `CEC`, `AEC` | times 10, from cmol kg-1 to mol Mg-1 | `readi.f:554-555` |
| N, P and ion concentrations | divided by the atomic or formula mass (14, 31, 27, 56, 40, 24.3, 23, 39.1, 32, 35.5) to mol Mg-1; apatite by 93 | `readi.f:556-574` |

`CORGCI` and `FHOLI` keep the initial SOC and macropore fraction (`readi.f:546-547`). The surface litter layer gets `CORGC(0)=0.55E+06` and `FMPR(0)=1` (`readi.f:595-596`), and its vertical conductivity is fixed at `SCNV(0)=10*0.098` (`readi.f:351`).

## Layers outside the file

**Layers above `NU`.** If `NUI>1`, layers `NU-1` down to 0 are filled from the layer below: depth reduced by 0.01 m (or 0.02 m over a low-density layer), every property copied, and litter set to zero (`f77src/ecosys_core/readi.f:384-451`). The comment calls these boundary layers "(NOT USED)" (`readi.f:382`).

**Layers below `NM`.** Every layer from `NM+1` to `JZ` is generated (`f77src/ecosys_core/readi.f:455-521`): its bottom depth extends the last thickness (`CDPTH(L)=2*CDPTH(L-1)-CDPTH(L-2)`), physical and chemical properties and the water and ice codes are copied from the layer above, organic C, POC, N and P are each multiplied by 0.25 per layer (`readi.f:471-474`), and litter is zero. Only layers up to `NL=NM+NL2` are simulated. The depth rule uses the two layers above, so with `NM=1` it reads `CDPTH(0)`, which `READI` has not assigned at that point when `NUI=1` (it is set later, at `f77src/ecosys_core/starts.f:539`).

**Grid neighbors.** After all blocks, `NL` is copied to the phantom row `NVS+1` and column `NHE+1` (`f77src/ecosys_core/readi.f:603-612`), so boundary code can index one cell past the grid.
