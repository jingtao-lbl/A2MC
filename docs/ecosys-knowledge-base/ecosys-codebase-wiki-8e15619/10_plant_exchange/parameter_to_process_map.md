**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Map from every plant-type file parameter read in `uptake.f` and `stomate.f` to the derived quantity it sets, the equation it enters, the process it moves, the direction of the effect and the outputs that respond; the plant-type parameters these routines do not read; the hard-coded constants that act like parameters
**Last verified:** 2026-11-27

# Plant-type parameter to process map (plant exchange)

The plant-type file is ecosys's primary calibration surface. This page lists every plant-type parameter that reaches `uptake.f` or `stomate.f`, each linked to its row in [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md), where the reading order, units, sample values and read-time transformations are documented; the machine-readable definitions are in `../../ecosys_input_fields_8e15619.yaml` under `file_kinds.plant_type`. The plant-type file is re-read at the start of every scene (`f77src/ecosys_core/readq.f:32-75`), so a perturbed value takes effect from the next scene that reads it.

"Direction" is the sign read from the equation form, holding everything else fixed within the hour. Feedbacks through growth in later hours (more leaf area, more roots) are not included and can reverse a net effect over a season.

## Outputs that respond

| Output column | Variable | Where documented |
|---|---|---|
| `PSI_CAN` (hourly) | `PSILT`, canopy total water potential | [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md) |
| `TURG_CAN` (hourly) | `PSILG`, canopy turgor | [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md) |
| `STOM_RSC` (hourly) | `RC`, stomatal resistance | [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md) |
| `TRANSPN` (hourly `EP`, negative for loss; daily `-CTRAN` including intercepted-water evaporation, positive for loss) | `EP`, `EVAPC` | [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md), [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md) |
| `MIN_LWP` (daily) | `PSILZ`, daily minimum of `PSILT` | [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md) |
| `CAN_TEMP`, `TEMP_FN` (hourly), `TEMP_STRESS` (daily) | `TCC`, `TFN3` | `../../ecosys_output_info_8e15619.yaml` |
| `PSI_RT_1`, `PSI_RT_2`, and onward (hourly) | `PSIRT` of roots by layer | `../../ecosys_output_info_8e15619.yaml` |
| `O2_STRESS`, `OXY_STRESS` | `OSTR` | [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md) |
| `NH4_UPTK`, `NO3_UPTK`, `PO4_UPTK` (hourly) | `UPNH4`, `UPNO3`, `UPH2P`; `PO4_UPTK` excludes the HPO4 uptake `UPH1P` | `../../ecosys_output_info_8e15619.yaml` |
| `UPTK_N`, `UPTK_P` (daily, yearly totals) | `TZUPTK`, `TPUPTK`, including organic N and P exchange | [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md) |
| `CAN_CO2_FLUX`, `ECO_CO2_FLUX` | net canopy CO2 fixation, computed in `GROSUB` from this section's capacities | [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md) |

## The map

### Photosynthesis (record 2) and the stomatal resistance it sets

| Parameter | Rec | Enters as | Equation site | Process moved | Direction | Outputs |
|---|---|---|---|---|---|---|
| [`VCMX`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | file value times 2.5 (`f77src/ecosys_core/readq.f:563`); `VCGRO=VCMX*TFN1*VCDN` | `f77src/ecosys_core/stomate.f:450`, `f77src/ecosys_core/stomate.f:452-456` | C3 CO2-limited carboxylation; compensation point `COMPL` (inversely); `RSMN` | up: `VGRO`, `CBXN`, `CH2O` up; `RSMN` down (to `RSMY`); transpiration up, `PSILT` down | CAN_CO2_FLUX, STOM_RSC, TRANSPN, PSI_CAN |
| [`VOMX`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | times 2.5 (`f77src/ecosys_core/readq.f:564`); `VOGRO` | `f77src/ecosys_core/stomate.f:451-453` | photorespiration through `COMPL` | up: `COMPL` up, `VGRO` and `CBXN` down, `RSMN` up | as above, opposite sign |
| [`VCMX4`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | times 2.5 (`f77src/ecosys_core/readq.f:565`); `VCGR4` | `f77src/ecosys_core/stomate.f:254-256` | C4 PEP carboxylation; `ICTYP=4` only | up: `CH2O` up, `RSMN` down | as for `VCMX` |
| [`XKCO2`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `XKCO2L`, `XKCO2O` with temperature and O2 | `f77src/ecosys_core/stomate.f:120-122`, `f77src/ecosys_core/stomate.f:452-456` | rubisco affinity for CO2 | up: `VGRO` down, `COMPL` up, `RSMN` up | as for `VCMX`, opposite sign |
| [`XKO2`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `XKO2L` | `f77src/ecosys_core/stomate.f:121-122`, `f77src/ecosys_core/stomate.f:452-453` | O2 competition at rubisco | up: less O2 inhibition, `COMPL` down, `VGRO` up, `RSMN` down | as for `VCMX` |
| [`XKCO24`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | Km of PEP carboxylase | `f77src/ecosys_core/stomate.f:255-256` | C4 affinity; `ICTYP=4` only | up: `VGRO4` down | as for `VCMX`, opposite sign |
| [`RUBP`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `VCDN=RUBP*WSDN` | `f77src/ecosys_core/stomate.f:433`, `f77src/ecosys_core/stomate.f:450` | rubisco amount per leaf area (scales with leaf protein) | up: `VCGRO` up; `COMPL` unchanged | as for `VCMX` |
| [`PEPC`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `VCDN4=PEPC*WSDN` | `f77src/ecosys_core/stomate.f:241`, `f77src/ecosys_core/stomate.f:254` | PEP carboxylase amount; C4 only | up: `VCGR4` up | as for `VCMX` |
| [`ETMX`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | times 2.5 (`f77src/ecosys_core/readq.f:566`); `ETGRO`, `ETGR4` | `f77src/ecosys_core/stomate.f:269`, `f77src/ecosys_core/stomate.f:469`, `f77src/ecosys_core/stomate.f:501-504` | light-saturated electron transport | up: light-limited rate up, `RSMN` down | CAN_CO2_FLUX, STOM_RSC, TRANSPN |
| [`CHL`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `ETDN=CHL*WSDN` (mesophyll for C3, bundle sheath for C4) | `f77src/ecosys_core/stomate.f:434`, `f77src/ecosys_core/stomate.f:469` | chlorophyll amount | up: as `ETMX` | as `ETMX` |
| [`CHL4`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `ETDN4=CHL4*WSDN` | `f77src/ecosys_core/stomate.f:242`, `f77src/ecosys_core/stomate.f:269` | mesophyll chlorophyll; C4 only | up: as `ETMX` | as `ETMX` |
| [`FCO2`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | `CO2I=FCO2*CO2Q`; `DCO2=FMOL*(CO2Q-CO2I)` | `f77src/ecosys_core/stomate.f:77`, `f77src/ecosys_core/stomate.f:93`, `f77src/ecosys_core/stomate.f:593-598` | intercellular CO2, and the CO2 gradient that sets `RSMN` | up: `CH2O` up and `DCO2` down, both lower `RSMN`; transpiration up | STOM_RSC, TRANSPN, PSI_CAN, CAN_CO2_FLUX |

### Functional-type flags and thermal zone (record 1)

| Parameter | Rec | Enters as | Equation site | Process moved | Direction | Outputs |
|---|---|---|---|---|---|---|
| [`ICTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 4 selects C4; also `O2I` 3.96E+05 instead of 2.10E+05 | `f77src/ecosys_core/stomate.f:216`, `f77src/ecosys_core/startq.f:76-80` | carboxylation pathway; with C4 the N and P feedback and dehardening do not apply | categorical | CAN_CO2_FLUX, STOM_RSC |
| [`IWTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 0 bypasses the leaf-out and leaf-off gate; non-zero allows dehardening; indexes `FLG4Y` | `f77src/ecosys_core/stomate.f:134-136`, `f77src/ecosys_core/stomate.f:164`, `f77src/ecosys_core/stomate.f:177` | whether a branch can fix CO2 at all in a given hour | categorical | CAN_CO2_FLUX, STOM_RSC (night-like `RSMH` when no fixation) |
| [`IBTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | `IBTYP>=2` with `IWTYP` not 0 enables spring dehardening over `0.9*ATRPZ`=249 weighted hours | `f77src/ecosys_core/stomate.f:164-167` | spring ramp of evergreen photosynthesis | categorical | CAN_CO2_FLUX in spring |
| [`ISTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 0 enables termination of annuals after grain fill | `f77src/ecosys_core/stomate.f:175-181` | end of annual photosynthesis | categorical | CAN_CO2_FLUX |
| [`MY`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | upper bound of the population loops | `f77src/ecosys_core/uptake.f:354`, `f77src/ecosys_core/uptake.f:1015` | 2 adds mycorrhizae: a parallel water path with fixed hydraulics and a nutrient uptake path with the roots' uptake parameters but no internal O2 pathway | categorical | TRANSPN, NH4_UPTK, UPTK_N, UPTK_P |
| [`ZTYPI`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | `OFFST=2.667*(2.5-ZTYP)` | `f77src/ecosys_core/startq.f:282-283`, `f77src/ecosys_core/stomate.f:107`, `f77src/ecosys_core/uptake.f:952`, `f77src/ecosys_core/uptake.f:958` | shift of `TFN1`, `TFN2`, `TFNE`, `TFN3`, `TFN4` | lower `ZTYPI` gives larger `OFFST`: rates up below the temperature optimum, down above it; affects carboxylation, `RSMN`, root uptake capacity | TEMP_FN, CAN_CO2_FLUX, NH4_UPTK |

`IGTYP`, `IDTYP`, `INTYP`, `IPTYP` and `IRTYP` are not read in `uptake.f` or `stomate.f` (the only `IGTYP` and `IBTYP` text in `uptake.f` is a commented-out branch at `f77src/ecosys_core/uptake.f:933-935`). In particular the bryophyte flag `IGTYP=0` changes nothing in these two routines; it acts in `GROSUB` (`f77src/ecosys_core/grosub.f:433-435`).

### Phenology and canopy geometry (records 4 and 7)

| Parameter | Rec | Enters as | Equation site | Process moved | Direction | Outputs |
|---|---|---|---|---|---|---|
| [`VRNLI`, `VRNXI`](../02_inputs_and_initialization/plant_type_file.md#record-4-phenology-rates-readqf111-112-comments-readqf102-109) | 4 | per-branch `VRNL`, `VRNX` (`f77src/ecosys_core/readq.f:586-594`) | `f77src/ecosys_core/stomate.f:134-136` | the hours in which a non-evergreen branch may fix CO2 | larger `VRNLI` delays, larger `VRNXI` extends the active period | CAN_CO2_FLUX |
| [`CTC`](../02_inputs_and_initialization/plant_type_file.md#record-4-phenology-rates-readqf111-112-comments-readqf102-109) | 4 | threshold of the `CHILL` counter | `f77src/ecosys_core/uptake.f:971-975` | none in these routines: the chilling reduction of `FDBK` is commented out (`f77src/ecosys_core/stomate.f:157`); `CTC` acts in `GROSUB` and `HFUNC` | none here | none here |
| [`CFI`](../02_inputs_and_initialization/plant_type_file.md#record-7-canopy-geometry-readqf130-131-comments-readqf119-121) | 7 | `CF=CFI` (`f77src/ecosys_core/startq.f:61`), `CFX=CF*(1-0.025*ARLFP/AREA)` (`f77src/ecosys_core/hour1.f:2426-2427`), `SURFX=SURF*CFX` | `f77src/ecosys_core/uptake.f:173`, `f77src/ecosys_core/stomate.f:517` | leaf area weight in `CH2O`; `HOUR1` also applies `CFX` to radiation interception (`f77src/ecosys_core/hour1.f:2587`), outside this section | up: `CH2O` up for given leaf irradiance, `RSMN` down | STOM_RSC, TRANSPN |

### Roots (record 9)

| Parameter | Rec | Enters as | Equation site | Process moved | Direction | Outputs |
|---|---|---|---|---|---|---|
| [`RSRR`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | `RSRG=RSRR/RTAR2*VOLA/VOLWM`; mycorrhizal slot fixed at 1.0E+04 | `f77src/ecosys_core/uptake.f:391-393`, `f77src/ecosys_core/startq.f:346` | radial root resistance, larger in drier soil | up: soil-to-canopy resistance up, uptake down at a given gradient, `PSILT` lower, `PSIRT` closer to soil potential | PSI_CAN, MIN_LWP, TRANSPN, PSI_RT_n |
| [`RSRA`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | `RSR1`, `RSR2`; root slot also used for the stalk path of both populations; mycorrhizal slot fixed at 1.0E+12 | `f77src/ecosys_core/uptake.f:407-414`, `f77src/ecosys_core/startq.f:347` | axial resistance of primary roots (to the layer depth), secondary roots and stalk; deep layers pay more | up: as `RSRR`, weighted to deep layers | PSI_CAN, MIN_LWP, TRANSPN |
| [`RRAD1M`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | constant primary radius `RRAD1` (`f77src/ecosys_core/grosub.f:6140-6141`); `FRAD1=(RRAD1/RRAD2M)**4` | `f77src/ecosys_core/uptake.f:407-409`, `f77src/ecosys_core/uptake.f:1288-1290` | primary-root axial conductance (fourth power); root gas cross-section | up: `RSR1` down, root aeration up; in `GROSUB` also less root length per unit C (`f77src/ecosys_core/startq.f:359`) | PSI_CAN, TRANSPN, O2_STRESS |
| [`RRAD2M`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | constant secondary radius; floor of `RRADL`; reference radius of `FRAD1`, `FRAD2` | `f77src/ecosys_core/uptake.f:290-292`, `f77src/ecosys_core/uptake.f:391`, `f77src/ecosys_core/uptake.f:407`, `f77src/ecosys_core/uptake.f:412` | radial surface `RTAR2`, soil geometry `ln(PATH/RRADL)`, and the axial reference | mixed: radial and soil resistance down, primary axial resistance up through `FRAD1`; in `GROSUB` less root length per unit C (`f77src/ecosys_core/startq.f:360`) | PSI_CAN, TRANSPN |
| [`PORT`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | root gas volume `RTVLP=PORT*RTVL` (`f77src/ecosys_core/grosub.f:6138`); `PORTX=PORT**1.33`, `RRADP=ln(1/sqrt(max(0.01,PORT)))` (`f77src/ecosys_core/startq.f:356-357`); `DFGP` | `f77src/ecosys_core/uptake.f:1251-1256`, `f77src/ecosys_core/uptake.f:1320-1333`, `f77src/ecosys_core/uptake.f:1350`, `f77src/ecosys_core/uptake.f:1730-1735` | O2 supply through the root's internal gas space (aerenchyma), and CH4, N2O, NH3, H2 venting | up: internal O2 supply up, `WFR` up, nutrient uptake and root respiration less O2-limited | O2_STRESS, NH4_UPTK, UPTK_N, UPTK_P |

`PR`, `PTSHT` and `RTFQ` are not read in these routines; they reach water and nutrient uptake only through root length, density and axis numbers grown in [09b_plant_growth_nutrients_roots_and_turnover](../09b_plant_growth_nutrients_roots_and_turnover/).

### Nutrient uptake (records 10 to 12; records 15 and 16)

| Parameter | Rec | Enters as | Equation site | Process moved | Direction | Outputs |
|---|---|---|---|---|---|---|
| [`UPMXZH`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 10 | `UMXP=UPMXZH*RTARP*FWSRT*TFN4*VL*min(FCUP,FZUP)`, `UMX=UMXP*WFR` | `f77src/ecosys_core/uptake.f:1999-2001`, `f77src/ecosys_core/uptake.f:2080-2082` | NH4 uptake capacity per root area | up: NH4 uptake up where not limited by supply or competition share | NH4_UPTK, UPTK_N |
| [`UPKMZH`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 10 | Km in the coupled quadratic | `f77src/ecosys_core/uptake.f:2020`, `f77src/ecosys_core/uptake.f:2101` | NH4 affinity | up: uptake down at low concentration | NH4_UPTK, UPTK_N |
| [`UPMNZH`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 10 | gate `CNH4S>UPMNZH`; `Y=DIF*UPMNZH`; unavailable pool `UPMNZH*VOLW*VL` | `f77src/ecosys_core/uptake.f:1984-1985`, `f77src/ecosys_core/uptake.f:2019`, `f77src/ecosys_core/uptake.f:2026` | NH4 concentration below which no uptake occurs | up: uptake down, more NH4 left for microbes | NH4_UPTK, UPTK_N |
| [`UPMXZO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 11 | as `UPMXZH`, for NO3 | `f77src/ecosys_core/uptake.f:2158-2160`, `f77src/ecosys_core/uptake.f:2237-2239` | NO3 uptake capacity | up: NO3 uptake up | NO3_UPTK, UPTK_N |
| [`UPKMZO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 11 | Km | `f77src/ecosys_core/uptake.f:2179`, `f77src/ecosys_core/uptake.f:2258` | NO3 affinity | up: uptake down | NO3_UPTK |
| [`UPMNZO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 11 | gate, `Y`, unavailable pool | `f77src/ecosys_core/uptake.f:2143-2144`, `f77src/ecosys_core/uptake.f:2178`, `f77src/ecosys_core/uptake.f:2185` | NO3 threshold | up: uptake down | NO3_UPTK |
| [`UPMXPO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 12 | as `UPMXZH`, for H2PO4; `0.1*UPMXPO` for HPO4 | `f77src/ecosys_core/uptake.f:2337-2339`, `f77src/ecosys_core/uptake.f:2478-2480`, `f77src/ecosys_core/uptake.f:2553-2555` | P uptake capacity | up: P uptake up | PO4_UPTK, UPTK_P |
| [`UPKMPO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 12 | Km for both H2PO4 and HPO4 | `f77src/ecosys_core/uptake.f:2358`, `f77src/ecosys_core/uptake.f:2499` | P affinity | up: uptake down | PO4_UPTK, UPTK_P |
| [`UPMNPO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 12 | gate, `Y`, unavailable pool, both P ions | `f77src/ecosys_core/uptake.f:2322-2323`, `f77src/ecosys_core/uptake.f:2364`, `f77src/ecosys_core/uptake.f:2505` | P threshold | up: uptake down | PO4_UPTK, UPTK_P |
| [`CNRT`, `CPRT`](../02_inputs_and_initialization/plant_type_file.md#records-15-and-16-organ-nc-and-pc-ratios-readqf180-185-comment-readqf178) | 15, 16 | `CWSRT=min(2.5*CNRT, 25*CPRT)` (`f77src/ecosys_core/startq.f:72-75`), the cap on root protein in `FWSRT` | `f77src/ecosys_core/uptake.f:1040-1042` | the ceiling of every nutrient uptake capacity | up: ceiling of `FWSRT` up (only binding if root protein reaches it) | NH4_UPTK, NO3_UPTK, PO4_UPTK |

All nine uptake parameters are copied unchanged to the mycorrhizal slot (`f77src/ecosys_core/startq.f:337-345`). The Km and minimum-concentration values are applied without unit conversion against the soil solution concentrations, whatever the uM label says ([root_nutrient_and_oxygen_uptake.md](root_nutrient_and_oxygen_uptake.md)).

### Water relations (record 13)

| Parameter | Rec | Enters as | Equation site | Process moved | Direction | Outputs |
|---|---|---|---|---|---|---|
| [`OSMO`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | `PSILO=FDMP/0.16*OSMO-...` (canopy) and `PSIRO` (roots) | `f77src/ecosys_core/uptake.f:536-538`, `f77src/ecosys_core/uptake.f:856-859` | turgor at a given water potential | more negative: turgor up, `RC` down, transpiration up, `PSILT` lower; root turgor up for root extension in `GROSUB` | TURG_CAN, STOM_RSC, PSI_CAN, TRANSPN |
| [`RCS`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | `WFNC=EXP(RCS*PSILG)`, `RC=RSMN+(RSMH-RSMN)*WFNC` | `f77src/ecosys_core/uptake.f:547-548` | stomatal sensitivity to turgor | more negative: stomata reach `RSMN` at lower turgor, transpiration up | STOM_RSC, TRANSPN, PSI_CAN |
| [`RSMX`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | `RSMH=RSMX/3600` (`f77src/ecosys_core/startq.f:70`) | `f77src/ecosys_core/uptake.f:548`, `f77src/ecosys_core/stomate.f:596-600` | resistance at zero turgor, at night and the upper bound of `RSMN`; `GROSUB` also uses `RCMX=1.56*RSMX` | up: night and stressed transpiration down | STOM_RSC, TRANSPN |

## Plant-type parameters not read in these two routines

Records 3 (optics `ALBR`, `ALBP`, `TAUR`, `TAUP`), 5 (development), 6 (growth versus mass), 8 (seed), 14 (growth yields), the remaining record-15 and record-16 ratios, the record-1 flags listed above, the record-4 rates `XRNI`, `XRLA`, `WDLF`, `PB`, the record-7 inclination classes and angles, and the record-9 values `PR`, `PTSHT`, `RTFQ` do not appear in `uptake.f` or `stomate.f` (checked by searching both files for each name). They act in `HOUR1` (radiation), `HFUNC` and `GROSUB`; see [09a_plant_growth_phenology_and_carbon](../09a_plant_growth_phenology_and_carbon/) and [09b_plant_growth_nutrients_roots_and_turnover](../09b_plant_growth_nutrients_roots_and_turnover/). The planting file's seeding depth `SDPTH` enters here as the gate for the canopy solution and in the rooted fraction of each layer (`f77src/ecosys_core/uptake.f:269`, `f77src/ecosys_core/uptake.f:329`).

## Hard-coded constants that act like parameters

These are fixed in the source but shape the same processes as the plant-type parameters; each is tabled with its neighbours on the topic pages. They are listed here because a calibration that cannot reach a target with the file parameters may need one promoted to an input through the model-evolution workflow.

| Name | Value | Where | Process | Same for all plant types? |
|---|---|---|---|---|
| `QNTM` | 0.45 | `f77src/ecosys_core/stomate.f:37` | quantum efficiency of electron transport | yes |
| `CURV` | 0.70 | `f77src/ecosys_core/stomate.f:37` | light-response curvature | yes |
| `CNKI`, `CPKI` | 1.0E+02, 1.0E+03 | `f77src/ecosys_core/stomate.f:39` | sugar feedback on C3 carboxylation through N and P status | yes |
| `RSMY` | 2.78E-03 h m-1 | `f77src/ecosys_core/stomate.f:40` | floor of the minimum stomatal resistance | yes |
| `ATRPZ` | 276.9 h | `f77src/ecosys_core/stomate.f:40` | length of evergreen spring dehardening | yes |
| `OXKM` | 0.080 | `f77src/ecosys_core/starts.f:128` | Km of root O2 uptake (shared with microbes) | yes |
| `THETX` | 1.0E-03 | `f77src/ecosys_core/starts.f:93` | air-filled porosity below which soil air does not resupply dissolved O2 during uptake | yes |
| `ZCKI`, `PCKI` | 0.05, 0.005 | `f77src/ecosys_core/uptake.f:60` | down-regulation of N and P uptake by root nonstructural N and P | yes |
| `0.05` (`FWSRT` reference) | 0.05 | `f77src/ecosys_core/uptake.f:1042` | root protein at which the uptake parameters apply | yes |
| `0.1` (HPO4) | 0.1 | `f77src/ecosys_core/uptake.f:2478`, `f77src/ecosys_core/uptake.f:2553` | HPO4 capacity relative to H2PO4 | yes |
| `FEXUC`, `FEXUN`, `FEXUP` | 0.5E-03, 1.0E-02, 1.0E-02 h-1 | `f77src/ecosys_core/uptake.f:62` | root exudation and organic N, P uptake | yes |
| `EMODW` | 50.0 MPa | `f77src/ecosys_core/uptake.f:59` | loss of stalk conductance as canopy water potential falls | yes |
| `0.80` | 0.80 | `f77src/ecosys_core/uptake.f:341` | stalk path length as a fraction of canopy height | yes |
| `0.1` (release) | 0.1 | `f77src/ecosys_core/uptake.f:652` | water released by roots to dry soil | yes |
| mycorrhizal hydraulics | `RSRR(2)=1.0E+04`, `RSRA(2)=1.0E+12`, radii 5.0E-06 m | `f77src/ecosys_core/startq.f:334-335`, `f77src/ecosys_core/startq.f:346-347` | mycorrhizal water path | yes |

## Using the map for the transect targets

| Published quantity | Model variable | First parameters to examine (this section) | Coupled through |
|---|---|---|---|
| canopy water potential per cell | `PSILT` (`PSI_CAN`, `MIN_LWP`) | `RSRR`, `RSRA`, `RRAD1M`, `RRAD2M`, `OSMO`, `RCS`, `RSMX`; and the record-2 parameters through `RSMN` | soil water from [03_soil_water_and_energy](../03_soil_water_and_energy/index.md), root length from 09b |
| transpiration per cell | `EP` (`TRANSPN`) | `RCS`, `OSMO`, `RSMX`, `FCO2`, `VCMX`, `ETMX`, `CHL`, `RUBP`, `CFI` | leaf area from 09a, canopy air from `WATSUB` |
| plant N uptake per cell | `UPNH4`, `UPNO3`, `UPOMN` (`NH4_UPTK`, `NO3_UPTK`, `UPTK_N`) | `UPMXZH`, `UPKMZH`, `UPMNZH`, `UPMXZO`, `UPKMZO`, `UPMNZO`, `CNRT`, `CPRT`, `MY` | soil N from [07_soil_biology](../07_soil_biology/index.md), competition with microbes, root surface from 09b |
| lower-slope O2 limitation | `WFR`, `OSTR` (`O2_STRESS`) | `PORT`, `RRAD1M`, `RRAD2M`; `OXKM` and `THETX` are hard-coded | soil O2 and water content from 03 and [04_gas_and_solute_transport](../04_gas_and_solute_transport/index.md); root respiration from 09b |
