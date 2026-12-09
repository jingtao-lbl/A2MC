# ecosys plant-type parameters: the model's literature record

**Date:** November 28, 2026
**Author:** Jing Tao with Claude on Perlmutter
**Scope:** every real field of the ecosys plant-type file (records 2 to 16, 91 fields), the surface an ecosys parameter list samples. The ten integer type flags of record 1 are switches and carry no bound.
**Model:** ecosys (R. F. Grant), source at commit `8e15619` (`f77src/ecosys_core/`), with Grant's model description `ecosys_documentation.pdf` at the root of the source tree.
**Method:** the repository skill `literature-review`, parameter-bounds mode, after EcoSIM's method: trace each parameter's definition and units in the model's own code and documentation first, then take a literature window where the model's units map onto a published measurement, and otherwise keep it provisional with the definition recorded.

## How a case uses this record

This record is a seed for a case's parameter list, not its evidence (`onboard-case` Step 4b). It is model-level: its windows span plant functional types, with a cold-biome window where the data allowed one. A case's list has one row per plant slot, for its own plant types, and its bounds come from its own review (`use_cases/<Model>_<Case>/parameters/bounds_literature_review_<date>.md`), which starts here.

- Every window is in plant-type FILE units, the number typed in the file, before any transformation on read (section 1).
- `ecosys_plant_parameter_reference.csv` holds one row per field: the documentation's value, the range of the eight shipped plant types, the window, its `bound_source` and a note. `shipped_plant_type_values.tsv` holds the eight types' values field by field.
- Four joint checks (section 2) apply to a sampled set as a whole, and several pairs of parameters are confounded in the code: vary one member of each.

The detail is in five parts, each in the skill's per-parameter form (meaning and units, how the measurement maps with the arithmetic, a table of reported values, the derived window):

| part | file | parameters |
|---|---|---|
| A | `bounds_literature_review_20261128_A_optics_canopy.md` | leaf optics `ALBR` `ALBP` `TAUR` `TAUP`, leaf-angle classes `CLASS(1..4)`, clumping `CFI`, leaf shape `WDLF` |
| B | `bounds_literature_review_20261128_B_photosynthesis.md` | `VCMX` `VOMX` `VCMX4` `XKCO2` `XKO2` `XKCO24` `RUBP` `PEPC` `ETMX` `CHL` `CHL4` |
| C | `bounds_literature_review_20261128_C_root_uptake.md` | the nine root uptake maxima, Michaelis constants and minimum concentrations of records 10 to 12 |
| D | `bounds_literature_review_20261128_D_stoichiometry_yields_seed.md` | petiole, stalk, reserve, grain and nodule N:C and P:C; growth yields `DMSHE` `DMRSV` `DMGR` `DMND`; seed `GRMX` `GRDM` |
| E | `bounds_literature_review_20261128_E_ecosim_citation_audit.md` | an audit, paper by paper, of the 21 literature claims behind the EcoSIM bounds this record considered reusing |

**What the record holds.** 43 of the 91 fields have a literature window and 48 are provisional, each with the reason. Every DOI in the five parts was validated in Crossref on 2026-11-28 (title, first author and year), and ten of the most relied-on were validated again independently when the record was assembled. Values read from an abstract only are marked so in the parts.

## 1. What a value in the file means: the checks made in ecosys's code

A plant-type file value is often not the model value, and a parameter's name or comment can mislead. Each item below was read in ecosys's source at commit `8e15619` (`f77src/ecosys_core/`), and it decides which published measurement a parameter can be compared with.

| parameter | what the code does with the file value | consequence for a bound |
|---|---|---|
| `VCMX`, `VOMX`, `VCMX4`, `ETMX` | each is multiplied by 2.5 on read (`readq.f:563-566`); carboxylation is `VCGRO=VCMX*TFN1*VCDN`, with `VCDN=RUBP*WSDN` the rubisco density from leaf protein (`stomate.f:433`, `stomate.f:450`) | the file value is a specific activity per gram of enzyme mass, and the factor converts it to per gram of enzyme carbon. EcoSIM scales the same four fields by 1.92, 1.92, 1.92 and 1.35 (EcoSIM `f90src/IOutils/PlantInfoMod.F90:507-510`, since its commit `45e85e6a`, 2025-09-12), so the same file number is a different model value in the two models and EcoSIM's bounds for these four are not reused |
| `CNLF`, `CPLF` | leaf N and P demand is split into `ZPLFM*CNLFB` and `ZPLFD*CNLFB` (`grosub.f:683-686`) with `ZPLFM=0.33`, `ZPLFD=0.67` (`grosub.f:101`) | the file value is the MAXIMUM leaf ratio; the realized ratio runs from 0.33 to 1 times it, so a measured leaf N:C bounds the realized value, not the file value |
| `CNSTK`, `CNRT`, `CPRT` and the other non-leaf ratios | multiply organ growth directly (`grosub.f:687-698`); root demand uses `CNRTW`, a woody-weighted mix of `CNSTK` and `CNRT` (`grosub.f:358-359`, `grosub.f:5053-5054`) | realized ratios, comparable with measured tissue concentrations |
| `SLA1`, `SSL1`, `SNL1` | `SLA=ETOL*SLA1*(leaf mass per plant per node)**SLA2*WFNS` (`grosub.f:1877-1878`), with `SLA2=-0.33`, `SSL2=-0.50`, `SNL2=-0.67` (`grosub.f:112`) | power-law coefficients, not specific leaf area: a measured SLA does not map onto them |
| `XKCO2`, `XKO2` | multiplied by `exp(16.136-40000/RT)` and `exp(8.067-20000/RT)` (`stomate.f:120-121`), each 1 at 298.15 K of `TKCO=TKCZ+OFFST` (`stomate.f:107`), where `OFFST=2.667*(2.5-ZTYPI)` (`startq.f:283`) | aqueous Michaelis constants in µM at 25 °C of the thermally shifted temperature: for an arctic type with `ZTYPI=1` the file value applies at a canopy temperature of 21 °C |
| `UPKMZH`, `UPKMZO`, `UPKMPO`, `UPMNZH`, `UPMNZO`, `UPMNPO` | compared directly with the soil-solution concentrations in the uptake quadratic (for P, `uptake.f:2356-2360`) | the reader's comment says µM, but the true units are g N or g P per m3 of water, as the documentation states (0.40, 0.35, 0.125 g m-3, Barber and Silberbush 1984): 1 µM N is 0.014007 g N m-3 and 1 µM P is 0.030974 g P m-3 |
| `OSMO` | canopy osmotic potential `PSILO=FDMP/0.16*OSMO-8.3143*TKC1*FDMP*CCPOLT/OSWT` (`uptake.f:536-537`), with `FDMP=0.16` at zero water potential | the osmotic potential at full hydration WITHOUT the solute contribution of the leaf's nonstructural carbon, which the second term adds: a measured full-turgor osmotic potential includes every solute and so should be more negative than `OSMO` |
| `FCO2` | `CO2I=FCO2*CO2Q` (`stomate.f:77`) | a direct intercellular-to-canopy CO2 ratio; the documentation gives 0.70 for C3 and 0.45 for C4 (Larcher 2001) |
| `RSMX` | `RSMH=RSMX/3600` and `RCMX=1.56*RSMX` (`startq.f:70-71`); for `IGTYP=0` (bryophytes) it is the whole CO2 resistance (`grosub.f:1125-1126`) | for vascular plants the cuticular resistance at full closure, comparable with a measured minimum conductance; for moss and lichen a different quantity |
| `XRNI`, `XRLA`, `GROUPX`, `XTLI` | divided by 25 on read when `IBTYP` is not 0 (`readq.f:576-582`) | the file value of a woody or perennial-turnover type is 25 times its model rate |
| `XDL` | a negative value is replaced by the site's maximum day length (`readq.f:583-585`) | -1 is a switch, not a day length, and must not be sampled |
| `VRNLI`, `VRNXI` | spread to ten branches as `min(4380, value+144*ZTYPI*(branch-1))` for evergreen perennials (`readq.f:586-594`) | the file value is the first branch's requirement only for those types |
| `ALBR`, `ALBP`, `TAUR`, `TAUP` | divided by the band's absorptivity `1-ALB-TAU` on read (`readq.f:567-572`) | the file value is the physical single-leaf reflectance or transmittance; the two of a band must sum to less than 1 |

**What is a model value, what is a measurement.** The values the documentation tables give (for example `Vb'` 45, `Kc` 12.5 µM, `KNH4` 0.40 g N m-3) are Grant's parameter choices, each citing the work it was taken from; they are recorded here as the model's documented value, never as literature evidence for a range. The values of the eight shipped plant types (the five of the first ecosys case's deck and the model's three sample files) are likewise the model's own choices.

## 2. Joint checks on a sampled set

Each of these holds a set of parameters to measured behaviour together. The shipped values pass their single windows and fail some of these.

| check | parameters | measured | shipped plant types | source |
|---|---|---|---|---|
| photorespiratory compensation point at 25 °C, `0.5*O2L*(VOMX/VCMX)*(XKCO2/XKO2)` (`stomate.f:452-453`) in gas-phase units | `VCMX` `VOMX` `XKCO2` `XKO2` | 37 to 43 µmol mol-1 in vivo; Rubisco specificity 80 to 120 | 20.7 µmol mol-1 and specificity 189: about half the measured value in every shipped type | part B section 2.1 |
| ratio of maximum electron transport to maximum carboxylation, `(ETMX*CHL)/(VCMX*RUBP)` | `ETMX` `CHL` `VCMX` `RUBP` | 2.53 for seven Arctic tundra species, about 2.85 in ecosys's electron-requirement form | 1.8 to 2.0 | part B section 2.2 |
| leaf single-scattering in the shortwave band, `ALBR+TAUR` | `ALBR` `TAUR` | 0.32 to 0.55 | 0.30 (black spruce 0.20): the shipped leaves absorb more sunlight than measured ones, mostly in the near-infrared | part A |
| NO3 against NH4 uptake capacity | `UPMXZO` `UPMXZH` | NO3 capacity below NH4 capacity in every woody study found | equal in every type | part C section 3.2 |

**Confounded in the code.** `RUBP` scales `VCMX` and `VOMX` together, `CHL` scales `ETMX`, and `CHL4` scales `ETMX` for the C4 mesophyll; the compensation point depends on `VOMX/VCMX` only (part B section 1.6). A sensitivity design should vary one member of each pair and sample `VOMX` as a ratio to `VCMX`. The four leaf-angle classes should be sampled as one mean leaf angle, so that they keep summing to 1 (part A).

**Inactive in the shipped types.** All eight shipped types are C3 (`ICTYP` 3), so `VCMX4`, `XKCO24`, `PEPC` and `CHL4` are never read and belong in no sensitivity design for them.

## 3. What was and was not taken from EcoSIM

EcoSIM, which inherits the plant-type dictionary of ecosys, has a reviewed record of its own (`models/ecosim/reference_bounds/`). EcoSIM has been diverging from ecosys, so nothing was taken from it on the strength of the shared names: each candidate was checked against ecosys's code, and each claim behind it against the paper cited (part E).

| parameter | EcoSIM window | same meaning in ecosys's code? | the evidence, checked (part E) | in this record |
|---|---|---|---|---|
| `VCMX` `VOMX` `VCMX4` `ETMX` | 50 to 125; 11.8 to 15.1; provisional; provisional | no: ecosys scales the file values by 2.5 on read, EcoSIM by 1.92 (1.35 for `ETMX`) | not needed | derived again on ecosys's basis (part B) |
| `CNLF` `CPLF` | maxima 0.08 to 0.20; 0.005 to 0.02 | yes, maxima with a floor of 0.33 (`grosub.f:101`) | leaf N and P and leaf C fraction supported (claims 1 and 2) | windows rebuilt from the verified measurements with ecosys's 0.33 floor |
| `CNRT` `CPRT` | 0.013 to 0.030; 0.0011 to 0.0033 | yes, realized | global means supported, the spread across groups not verifiable (claim 4) | provisional, centred on the verified means |
| `CNSTK` | 0.005 to 0.05 | yes, realized | not verifiable: no stem data in the abstract cited (claim 6) | provisional |
| `DMLF` `DMRT` `DMSTK` | 0.60 to 0.80; 0.75 to 0.92; 0.60 to 0.85 | yes, growth yields | not verifiable (claim 7) | `DMRT` from measured root construction costs (part D); `DMLF` and `DMSTK` provisional |
| `FCO2` | 0.60 to 0.85 | yes, a direct Ci:Ca (`stomate.f:77`) | C3 values supported in part; the global C3 value is 0.67, not 0.7 to 0.8 (claims 8 and 9) | 0.67 to 0.90 |
| `XKCO2` | 9 to 40 | yes, aqueous Kc at 25 °C of the shifted temperature | not reused | derived again (part B) |
| `UPKMPO` | 0.046 to 1.08 g P m-3 | yes, g P m-3 | not reused | 0.028 to 0.51, dropping assays started at very high P (part C) |
| `RSMX` | 4,000 to 41,000 s m-1 | for vascular plants; for moss and lichen it is the whole CO2 resistance | 221 species with a mean minimum conductance of 4.9 mmol m-2 s-1; no range stated (claims 10 and 11) | provisional, centred on 8,300 s m-1 |
| `RUBP` | 0.08 to 0.35 | yes, and through ecosys's protein of 6.25 times leaf N it equals the fraction of leaf N in Rubisco | the cited figures are not in the abstract (claim 19) | derived again from other papers (part B) |
| `RRAD1M` `RRAD2M` | 1e-4 to 5e-4; 5e-5 to 3e-4 m | yes, radii | NOT supported: the root-database paper gives no diameter range (claim 12) | provisional |
| `PORT` | 0.05 to 0.50 | yes | the wetland ceiling of 55 percent supported, the non-wetland half not verifiable (claim 15) | 0 to 0.55 |
| `OSMO` | -2.5 to -1.0 MPa | no: ecosys's value excludes the nonstructural-C solutes the code adds | the values cited are turgor-loss points, not full-turgor osmotic potentials (claims 17 and 18) | provisional |
| `SLA1` | first 0.010 to 0.030 as bulk SLA, then a provisional coefficient | a power-law coefficient in both | not needed | provisional |
| `DMRSV` `CNRSV` | 0.67 to 0.92; 0.01 to 0.04 | yes | the numbers attributed are not in the sources (part D) | `DMRSV` 0.85 to 0.95 from compound construction costs; `CNRSV` provisional |

## 4. What the record says about the shipped plant types

These are findings about the eight shipped types (the five of the first ecosys case's deck and the model's three samples), for whoever chooses a case's starting values. None is a change to the model.

- Photorespiration is about half the measured rate (section 2): any one of `VOMX` (17 to 20 at the other three shipped values), `XKCO2` or `XKO2` restores it.
- The leaves scatter too little shortwave (section 2), and black spruce's PAR absorptance of 0.90 is above the measured 0.75 to 0.86 (part A).
- The graminoid's leaf length-to-width ratio of 5 is below the measured 14 or more; because leaf length sets canopy height, raising it lengthens the canopy, so check height first (part A).
- Grain N and P are low: at most 1.8 percent N and 0.18 percent P by dry mass, against means of 2.9 and 0.43 percent across 446 grassland species (part D, abstract only).
- The nodule bacteria's N:C of 0.10 is below measured bacterial biomass, 0.14 to 0.24, and caps the N2 fixation the model demands (part D).
- `GRDM` is not a seed mass for perennials: times plant density it is the whole initial plant carbon, and a dead perennial reseeds from it (part D).
- Lichen has zero N uptake maxima but the full vascular P maximum (part C).
- The `UPMXZO` set equal to `UPMXZH` is contradicted for woody types (section 2).

## 5. Gaps, and where they likely close

- Measurements for tundra shrub and sedge clumping, tundra leaf shape, and the optics of lichen and moss were not found (part A).
- Arctic seed mass, petiole P and storage-organ N; TRY trait requests would supply them (part D).
- Per-area uptake kinetics of cryptogams (part C).
- Root radius by functional type: a measured mean root diameter for the plant types of a case, or a root tissue density to convert specific root length (section 3).
- The full texts of Farquhar et al. 1980 and Barber and Silberbush 1984, which the documentation cites for its photosynthesis and uptake values, were not read.

## 6. Parameters with no measurable counterpart

These keep a provisional bound. Each is a model-specific rate, threshold, switch or composite with no published measurement in its units, or an initial condition rather than a trait. For each the record gives the definition, the values the shipped types use and the documentation's value where it has one, so a case can choose a provisional window knowingly. Values in brackets are the eight shipped types (arctic deciduous shrub, graminoid, lichen, moss, evergreen shrub; the samples black spruce, grass, needleleaf).

| parameter | definition and units | shipped values | documented value | why no literature window |
|---|---|---|---|---|
| `ICTYP`, `IGTYP`, `ISTYP`, `IDTYP`, `INTYP`, `IWTYP`, `IPTYP`, `IBTYP`, `IRTYP`, `MY` | integer type flags (record 1) that select processes | per type | none | categorical switches: never sampled continuously; `scripts/model_generate_bounds.py` gives them no row |
| `ZTYPI` | thermal adaptation zone, 1 arctic and boreal to 5 tropical, used continuously: `OFFST=2.667*(2.5-ZTYPI)` shifts every temperature function by 2.667 K per unit (`startq.f:283`) | 0.5, 1.5, 0, 0, 0.4; 1, 1.2, 1 | none | a model index; the first case's types use 0 to 1.5, below the documented scale's arctic value of 1 for four of them |
| `XRNI`, `XRLA` | node initiation and leaf appearance rates at 25 °C, h-1, divided by 25 when `IBTYP` is not 0 | 0.015 and 0.009 in all | none | the inverse is a plastochron or phyllochron, but integrated over the model's temperature function in real hours, not the thermal time field studies report |
| `CTC` | chilling temperature for CO2 fixation and seed loss, °C | -10 in all but black spruce (0) | none | a model threshold |
| `VRNLI`, `VRNXI` | hours required for spring leaf-out and autumn leaf-off | 720, 420, 60, 60, 750; 600, 24, 60 and 150, 720, 720, 450, 720; 720, 720, 720 | none | accumulated favourable or unfavourable hours under the model's own counting rules (`hfunc.f:645-868`) |
| `PB`, `PR` | nonstructural C concentration needed for a new branch (`IBTYP=0` only) and for a new primary root axis, g C g C-1 | 0.10 in all | none | thresholds of a discrete event; a measured nonstructural carbon concentration is a plausibility check only |
| `GROUPX`, `XTLI`, `XPPD` | nodes to floral initiation and at planting (both divided by 25 when `IBTYP` is not 0), photoperiod sensitivity, node h-1 | per type | none | development-stage counters of the model |
| `XDL` | critical photoperiod, h; -1 means the site's maximum day length | -1 in all | none | a switch at -1; if set positive, bounded by 0 and the site's maximum day length |
| `SLA1`, `SSL1`, `SNL1` | coefficients of the leaf area, petiole length and internode length power laws (exponents -0.33, -0.50, -0.67) | `SLA1` 0.00625, 0.00333, 0.00167, 0.00167, 0.00417; 0.0083, 0.00333, 0.00333 | `c` 0.0125, "area:mass ratio of leaf growth" (Grant and Hesketh 1992): the value equals the sample `SSL1`, but the definition is a leaf area term, so which field it documents is not settled | coefficients of an allometry whose mass term has no published counterpart; their product with the mass term is checkable against measured SLA only after a run |
| `ANGBR`, `ANGSH` | stem and petiole angle from horizontal, degrees (sine taken on read) | per type | none | geometry choices of the model's canopy |
| `STMX`, `SDMX`, `GFILL` | seed sites per stalk growth, seeds per site, grain fill rate at 25 °C | per type | none | crop-derived reproductive sink terms |
| `WTSTDI` | dead standing biomass at planting, g C m-2, used on the first scene of a run that does not resume | per type | none | an initial condition of a run, not a trait |
| `RSRR` | radial root resistivity, m2 MPa-1 h-1 in the reader's comment | 1.0E+04 in all | `W'r` 1.0E+04 MPa h m-2 ([Doussan 1998](https://doi.org/10.1006/anbo.1997.0540)) | a model normalization by root and soil geometry (`uptake.f:391-393`) |
| `RSRA` | axial root resistivity | 4.0E+09 (shrub, graminoid, moss, lichen, grass) and 4.0E+10 (evergreen shrub, black spruce, needleleaf) | `W'a` 4.0E+09 deciduous, 1.0E+10 coniferous, MPa h m-4 (Larcher 2001) | a Poiseuille-form resistivity per root length with no tabulated measurement; note that the evergreen and conifer types use four times the documented coniferous value |
| `PTSHT` | rate constant of shoot-root nonstructural exchange | 0.01, 0.05, 0.001, 0.01, 0.01; 0.00375, 0.05, 0.01 | none | a phenomenological exchange rate (`grosub.f:6846-6881`) |
| `RTFQ` | root branching frequency, m-1, generating secondary axes as `RTFQ*(1+RTFQ)` (`grosub.f:5239-5241`) | 250 in all | none | a composite generator term |
| the ninth value of record 9 | present in every shipped file, 250.0, not read at this commit | 250 | none | the reader stops at eight values |
| `RCS` | shape parameter of stomatal resistance against leaf turgor, `WFNC=exp(RCS*PSILG)`, MPa-1 | -5 for vascular types, 0 for moss and lichen | `b` -5.0 MPa-1 ([Grant and Flanagan 2007](https://doi.org/10.1029/2006jg000302)) | a model shape parameter, fitted in the cited study |
| `DMHSK`, `DMEAR`, `CNHSK`, `CNEAR`, `CPHSK`, `CPEAR` | growth yield, N:C and P:C of husk and ear, the crop reproductive organs | per type | none | organs of grain crops; for the tundra types these partitions carry no measured counterpart |

## References

The references of each part are listed in that part. This file cites the works the documentation gives for its values, and the papers named in sections 2 to 4.

- Barber, S. A. and Silberbush, M. (1984). Plant root morphology and nutrient uptake. *ASA Special Publications* 49:65-87. [Barber 1984](https://doi.org/10.2134/asaspecpub49.c4)
- Doussan, C., Pagès, L. and Vercambre, G. (1998). Modelling of the hydraulic architecture of root systems: an integrated approach to water absorption. Model description. *Annals of Botany* 81:213-223. [Doussan 1998](https://doi.org/10.1006/anbo.1997.0540)
- Farquhar, G. D., von Caemmerer, S. and Berry, J. A. (1980). A biochemical model of photosynthetic CO2 assimilation in leaves of C3 species. *Planta* 149:78-90. [Farquhar 1980](https://doi.org/10.1007/bf00386231)
- Grant, R. F. and Flanagan, L. B. (2007). Modeling stomatal and nonstomatal effects of water deficits on CO2 fixation in a semiarid grassland. *Journal of Geophysical Research: Biogeosciences* 112:G03011. [Grant and Flanagan 2007](https://doi.org/10.1029/2006jg000302)
- Hu, N. et al. (2026). Scaling and stoichiometry of seed nitrogen and phosphorus across Chinese grasslands. *Plant Diversity* 48:782-790. [Hu 2026](https://doi.org/10.1016/j.pld.2026.03.006)
- Majasalmi, T. and Bright, R. M. (2019). Evaluation of leaf-level optical properties employed in land surface models. *Geoscientific Model Development* 12:3923-3938. [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019)
- Rogers, A. et al. (2017). Terrestrial biosphere models underestimate photosynthetic capacity and CO2 assimilation in the Arctic. *New Phytologist* 216:1090-1103. [Rogers 2017](https://doi.org/10.1111/nph.14740)
- Larcher, W. (2001), Lawlor, D. W. (1993) and Waring, R. H. and Running, S. W. (1998) are books the documentation cites for values recorded here as documented values; they are not used as literature evidence.

DOIs validated via Crossref on 2026-11-28.
