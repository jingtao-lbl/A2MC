**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Map from each plant-type file field to the processes it moves in the second half of `grosub.f` (from line 5140: roots, mycorrhizae, N2 fixation, nutrient exchange, remobilization, storage, litterfall, death and disturbance), with the cited line where it acts, for calibration
**Last verified:** 2026-11-27

# Plant-type parameter to process map

Each row names a plant-type field by its exact variable name; the field's record, position, units and transformations on read are on [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md) and in `../../ecosys_input_fields_8e15619.yaml` (the machine-readable map). "Direction" says what raising the value does, read from the expression; it is not a model-run result. Fields that act only in the first half of `grosub.f` (photosynthesis, shoot phenology, shoot allocation) are listed at the end with a pointer to `09a_plant_growth_phenology_and_carbon`, and uptake kinetics to `10_plant_exchange`.

## Categorical flags (record 1)

| Field | Process moved here | How | Citation | Page |
|---|---|---|---|---|
| `INTYP` | symbiotic N2 fixation | 0 none; 1 to 3 root nodules; 4 to 6 canopy cyanobacteria; indexes the host-bacteria exchange rate `FXRN` (0.25, 0.125, 0.0625, 0.225, 0.075, 0.025 h-1), so within a group a larger value means slower exchange of C to bacteria and of fixed N to the host | `f77src/ecosys_core/grosub.f:6230`, `f77src/ecosys_core/grosub.f:4374`, `f77src/ecosys_core/grosub.f:6539`, `f77src/ecosys_core/grosub.f:4680`, `f77src/ecosys_core/grosub.f:154` | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) |
| `INTYP` | litter chemistry | not 0 selects the N2-fixer foliar and non-foliar litter fractions (more protein, less lignin) unless `IGTYP=0` | `f77src/ecosys_core/startq.f:109-117` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| `IBTYP` | root-to-storage transfer after leaf-off | indexes `FXFR` = 1.0E-02, 1.0E-02, 1.0E-05, 5.0E-05 h-1 for 0 to 3 | `f77src/ecosys_core/grosub.f:6732-6737`, `f77src/ecosys_core/grosub.f:156` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `IBTYP` | woody tissue and litter routing | 0 makes stalks and roots non-woody and sends dead stalks and standing dead to non-woody surface litter; 1 to 3 (with `IGTYP>=2`) gives woody roots and stalks, standing dead and coarse woody litter | `f77src/ecosys_core/grosub.f:337-349`, `f77src/ecosys_core/grosub.f:8845-8859`, `f77src/ecosys_core/grosub.f:10124-10132` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| `IBTYP` | litter chemistry | 1 or 3 "deciduous trees", 2 "coniferous trees", 0 "annuals, grasses, shrubs" | `f77src/ecosys_core/startq.f:121-153` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| `IBTYP` | tillage | tillage reduces only plants with `IBTYP=0` or `IGTYP<=1` | `f77src/ecosys_core/grosub.f:8326-8328` | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| `IGTYP` | primary root sink strength | indexes `RTSK` = 0.25, 1.0, 4.0, 4.0: larger values pull more of the layer's nonstructural C into primary roots | `f77src/ecosys_core/grosub.f:153`, `f77src/ecosys_core/grosub.f:4815-4816` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `IGTYP` | root water response | 0 (bryophyte): root growth function `exp(0.05*PSIRT)` and growth-respiration exponent 0.10, and maintenance scaled by water status; otherwise `exp(0.10*PSIRT)` and 0.25 | `f77src/ecosys_core/grosub.f:4918-4924`, `f77src/ecosys_core/grosub.f:5318-5322`, `f77src/ecosys_core/grosub.f:5351` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `IGTYP` | woodiness, litter chemistry, routing | `IGTYP<=1` forces non-woody roots and herbaceous routing; 0 selects non-vascular litter chemistry | `f77src/ecosys_core/grosub.f:337`, `f77src/ecosys_core/startq.f:97-105` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| `ISTYP` | storage and survival | 1 (perennial) enables root-to-storage transfer, death on storage exhaustion, root survival when all branches die if storage exceeds 1.0E-04 of root C, and next-day reseeding; 0 (annual) kills roots when all branches die and modifies `PTSHT` by `PTRT**0.167` | `f77src/ecosys_core/grosub.f:6720`, `f77src/ecosys_core/grosub.f:6216-6217`, `f77src/ecosys_core/grosub.f:9026-9028`, `f77src/ecosys_core/grosub.f:9409`, `f77src/ecosys_core/grosub.f:6846-6850` | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| `ISTYP` | branch exchange timing | indexes `ATRPX` (68.96, 276.9 h), the leaf-out hours after which branch pools equalize | `f77src/ecosys_core/grosub.f:6589`, `f77src/ecosys_core/grosub.f:164` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `IWTYP` | root maintenance | 2 (drought deciduous) scales root maintenance by the root water function | `f77src/ecosys_core/grosub.f:5351` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `IWTYP` | timing of root-to-storage transfer | indexes `FVRN` in the leaf-off test that sets `IFLGZ` | `f77src/ecosys_core/grosub.f:599-603` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `IWTYP` | grain of a dead annual | not 0 with `ISTYP=0` sends grain to storage instead of litter | `f77src/ecosys_core/grosub.f:8830-8844`, `f77src/ecosys_core/grosub.f:9252` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| `MY` | mycorrhizae | 2 creates the mycorrhizal population (secondary-root code only, fixed 5.0E-06 m radius) and its exchange with roots at `FMYC=0.1` h-1 | `f77src/ecosys_core/grosub.f:4881`, `f77src/ecosys_core/grosub.f:6677-6714`, `f77src/ecosys_core/startq.f:334-347` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `ZTYPI` | root and nodule temperature response | `OFFST = 2.667*(2.5-ZTYP)` shifts the maintenance temperature functions `TFN5` (canopy) and `TFN6` (root, nodule); a lower zone number raises respiration at a given temperature | `f77src/ecosys_core/startq.f:282-283`, `f77src/ecosys_core/grosub.f:398-408` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `ICTYP` | harvest of C4 pools | 4 harvests the C4 bundle-sheath and mesophyll pools with the branch | `f77src/ecosys_core/grosub.f:7644-7656` | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |

## Root fields (record 9)

| Field | Process moved here | How | Citation | Page |
|---|---|---|---|---|
| `RRAD1M` | primary root length per C, area, penetration | `RTLG1X = DMVL/(3.142*RRAD1M**2)`: a larger radius means less length per gram, so slower extension, lower length density and area, and a larger penetration resistance `RSCS*RRAD1/1E-3` | `f77src/ecosys_core/startq.f:359`, `f77src/ecosys_core/grosub.f:5316`, `f77src/ecosys_core/grosub.f:5748-5752`, `f77src/ecosys_core/grosub.f:6140-6145` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `RRAD2M` | secondary root length per C, area, sink strength | `RTLG2X = DMVL/(3.142*RRAD2M**2)`; enters `RTSK2` as `RRAD2**2` | `f77src/ecosys_core/startq.f:360`, `f77src/ecosys_core/grosub.f:5212`, `f77src/ecosys_core/grosub.f:4850-4851` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `PORT` | root volume per C, gas volume | `DMVL = 1.0E-06/(0.05*(1-PORT))` raises volume and length per gram; gas volume `PORT*RTVL` | `f77src/ecosys_core/startq.f:356-358`, `f77src/ecosys_core/grosub.f:6136-6139` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `RTFQ` | secondary root number and sink strength | `RTN2 = RTFQ*(1+RTFQ)*XRTN1*DLYR`, recomputed each hour; more secondary axes raise `RTSK2` and the layer's claim on root C | `f77src/ecosys_core/grosub.f:5239-5241` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `PTSHT` | carbon and nutrient supply between shoot and roots | rate constant of the shoot-root exchange; this exchange is the root carbon allocation and also carries root N up | `f77src/ecosys_core/grosub.f:6846-6881` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `PR` | new primary axes | canopy nonstructural C above `PR` starts a new axis (up to 10), in `HFUNC` | `f77src/ecosys_core/hfunc.f:296-305` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |

`RSRR`, `RSRA` and the nutrient-uptake records 10 to 12 (`UPMXZH`, `UPKMZH`, `UPMNZH`, `UPMXZO`, `UPKMZO`, `UPMNZO`, `UPMXPO`, `UPKMPO`, `UPMNPO`) act in `UPTAKE` (`10_plant_exchange`); here they only reach root growth through the uptake fluxes added to `ZPOOLR` and `PPOOLR` (`f77src/ecosys_core/grosub.f:4779-4784`).

## Growth yields and ratios (records 14 to 16)

| Field | Process moved here | How | Citation | Page |
|---|---|---|---|---|
| `DMRT` | root growth per unit C, N, P limit | structural C made per C consumed `GRTWTG = CGROR*DMRT`; growth respiration is `1-DMRT` of consumption; `CNRTS = CNRT*DMRT` in the N limit | `f77src/ecosys_core/grosub.f:4925`, `f77src/ecosys_core/grosub.f:5424-5427`, `f77src/ecosys_core/startq.f:332-333` | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |
| `DMND` | nodule growth | bacterial growth `GRNDG = CGNDL*DMND`, respiration `CGNDL*(1-DMND)`, both pathways | `f77src/ecosys_core/grosub.f:6403-6406`, `f77src/ecosys_core/grosub.f:4541-4544` | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) |
| `CNRT`, `CPRT` | root N and P demand, maintenance | build ratio of non-woody root (`CNRTW`, `CPRTW`), N, P growth limit through `CNRTS`, `CPRTS`; higher `CNRT` means more root N, so more maintenance respiration (`RMPLT*root N`) and less growth per unit nonstructural N | `f77src/ecosys_core/grosub.f:358-359`, `f77src/ecosys_core/grosub.f:5399-5400`, `f77src/ecosys_core/grosub.f:5429-5430`, `f77src/ecosys_core/grosub.f:5350` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `CNRT`, `CPRT` | root litter N and P split | `FWODRN(0) = FWODR(0)*CNRT/CNRTW` | `f77src/ecosys_core/grosub.f:368-369` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `CNSTK`, `CPSTK` | woody root N and P | build ratio of the woody part of roots in `CNRTW`, `CPRTW` | `f77src/ecosys_core/grosub.f:358-359` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `CNND`, `CPND` | N2 fixation demand and bacterial activity | the bacterial N deficit `WTNDL*CNND - WTNDLN` sets fixation demand; `FCNPF` scales respiration; inoculum composition | `f77src/ecosys_core/grosub.f:6345-6348`, `f77src/ecosys_core/grosub.f:6279-6281`, `f77src/ecosys_core/grosub.f:6240-6242` | [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md) |
| `CNGR`, `CPGR`, `CNLF`, `CPLF`, `CNSHE`, `CPSHE`, `CNRSV`, `CNHSK`, `CNEAR` and the `CP` analogs | shoot organ N, P | shoot growth in the first half; here they only set the woody N, P fractions of leaves and petioles | `f77src/ecosys_core/grosub.f:354-371` | `09a_plant_growth_phenology_and_carbon` |

## Phenology and seed fields acting here

| Field (record) | Process moved here | Citation | Page |
|---|---|---|---|
| `VRNLI` (4), through `VRNL` | activation of a dormant seed bank when leaf-out hours are reached | `f77src/ecosys_core/grosub.f:10103-10104` | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| `VRNXI` (4), through `VRNX` | leaf-off hours that start the root-to-storage transfer (`IFLGZ`) and that decide whether a harvested herbaceous branch resets | `f77src/ecosys_core/grosub.f:599-603`, `f77src/ecosys_core/grosub.f:8003-8004` | [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md) |
| `GROUPX` (5), through `GROUPI`; `XTLI` (5) | phenology a dead or cut branch restarts from | `f77src/ecosys_core/grosub.f:8753-8754`, `f77src/ecosys_core/grosub.f:8007` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |
| `GRDM` (8) | seed dimensions added to root geometry at germination and the seed reserve a reseeded perennial restarts from | `f77src/ecosys_core/grosub.f:6202-6215`, `f77src/ecosys_core/startq.f:304-306` (`SDVL = GRDM*5.0E-06`) | [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md) |
| `WTSTDI` (8) | initial standing dead, which falls at 1.5814E-05 h-1 times `TFN3` | `f77src/ecosys_core/startq.f:601-611`, `f77src/ecosys_core/grosub.f:10121` | [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md) |

## Fields with no direct use after line 5140

`IDTYP`, `IPTYP` and `IRTYP` are not referenced in `grosub.f` after line 5140 (checked with a search of the file); they act in phenology and shoot allocation (`09a_plant_growth_phenology_and_carbon`). The photosynthesis (record 2), optics (record 3), morphology (records 6, 7), water-relations (record 13) and shoot growth-yield fields act in the first half of `grosub.f`, in `STOMATE` and in `UPTAKE`.

## Hard-coded parameters that a calibration may need to expose

These constants move the same processes as the fields above but are not in the plant-type file; changing them needs a model-source change (the `model-evolution` workflow).

| Constant | Value | Process | Citation |
|---|---|---|---|
| `EN2F` | 0.20 g N g-1 C | carbon cost of fixed N | `f77src/ecosys_core/grosub.f:128` |
| `VMXO` | 0.125 h-1 | maximum bacterial respiration, hence fixation capacity | `f77src/ecosys_core/grosub.f:128` |
| `SPNDL` | 5.0E-04 h-1 | nodule decomposition | `f77src/ecosys_core/grosub.f:129` |
| `CCNGR`, `CCNGB` | 0.25, 6.0E-04 | saturation of host-bacteria exchange | `f77src/ecosys_core/grosub.f:129` |
| `VMXC` | 0.015 h-1 | oxidation of root (and shoot) nonstructural C | `f77src/ecosys_core/grosub.f:64` |
| `RMPLT` | 0.010 g C g-1 N h-1 | maintenance respiration of roots and nodules | `f77src/ecosys_core/grosub.f:77` |
| `CNKI`, `CPKI` | 0.1, 0.01 | N and P inhibition of growth and recycling | `f77src/ecosys_core/grosub.f:76` |
| `RCCZR`, `RCCYR`, `RCCXR`, `RCCQR` | 0.056, 0.167, 0.833, 0.833 | C, N, P recycled from senescing roots | `f77src/ecosys_core/grosub.f:131` |
| `FXFR(0:3)` | 1.0E-02, 1.0E-02, 1.0E-05, 5.0E-05 h-1 | root to storage | `f77src/ecosys_core/grosub.f:156` |
| `FMYC`, `FSNK` | 0.1 h-1, 0.05 | root-mycorrhiza exchange | `f77src/ecosys_core/grosub.f:66` |
| `XFRX`, `XFRY` | 0.025, 2.5E-03 h-1 | drawing root C into depleted storage | `f77src/ecosys_core/grosub.f:65` |
| 1.0E-04 | ratio | storage:root C at which roots die once all branches have died | `f77src/ecosys_core/grosub.f:9026` |
| 1.5814E-05 | h-1 | standing dead fall | `f77src/ecosys_core/grosub.f:10121` |
| 0.667 | ratio | root:shoot balance weights in the shoot-root exchange | `f77src/ecosys_core/grosub.f:6792`, `f77src/ecosys_core/grosub.f:6797` |
