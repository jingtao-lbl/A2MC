**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Root and mycorrhizal growth in `grosub.f` from line 5140: the hourly carbon budget of each root axis in each soil layer (maintenance, growth, remobilization-driven senescence), secondary and primary root extension, primary root descent and withdrawal across layers, the draw of root nonstructural carbon into seasonal storage, the root geometry handed to `UPTAKE`, and the mycorrhizal population
**Last verified:** 2026-11-27

# Root growth and mycorrhizae

## Where this code sits

`GROSUB` runs every hour for every plant type (`f77src/ecosys_core/grosub.f:2-4`). Root growth is one nested loop: populations `N=1` (roots) and `N=2` (mycorrhizae), the second only when the plant-type flag `MY=2` (`f77src/ecosys_core/grosub.f:4881`); soil layers `L=NU..NI` (`f77src/ecosys_core/grosub.f:4882`); and root axes `NR=1..NRT` (`f77src/ecosys_core/grosub.f:4933`). The loop closes at `f77src/ecosys_core/grosub.f:6196-6197`. The sibling page set `09a_plant_growth_phenology_and_carbon` covers the loop header, the sink-strength calculation (`f77src/ecosys_core/grosub.f:4719-4880`) and the first half of the secondary-root budget (`f77src/ecosys_core/grosub.f:4881-5139`); this page starts at the first section boundary after line 5100, the comment `SECONDARY ROOT LITTERFALL CAUSED BY REMOBILIZATION` (`f77src/ecosys_core/grosub.f:5140`). The primary-root budget from line 5269 repeats the secondary-root budget term for term, so the equations are written out once below, for the primary root, and the secondary-root line numbers are given beside them.

New primary axes are started in `HFUNC`, not here: `NRT` increases by one (to at most 10) when the root turgor in the seeding layer exceeds `PSILM` and either the plant has no axis yet and has storage carbon, or the canopy nonstructural C concentration exceeds the plant-type field `PR` (`f77src/ecosys_core/hfunc.f:296-305`).

## State variables

| Variable | Meaning (source comment) | Declared or described |
|---|---|---|
| `RTWT1(N,NR)` | primary root C, N, P mass of a whole axis (`RTWT1N`, `RTWT1P`) | `f77src/ecosys_core/grosub.f:5778` |
| `WTRT1(N,L,NR)` | primary root C, N, P mass of an axis in soil layer `L` (`WTRT1N`, `WTRT1P`) | `f77src/ecosys_core/grosub.f:5781` |
| `WTRT2(N,L,NR)` | secondary root C mass of an axis in layer `L` (`WTRT2N`, `WTRT2P`) | `f77src/ecosys_core/grosub.f:5096` |
| `RTLG1`, `RTLG2` | primary, secondary root length in a layer | `f77src/ecosys_core/grosub.f:5741`, `f77src/ecosys_core/grosub.f:5207` |
| `RTDP1(N,NR)` | primary root depth from the soil surface | `f77src/ecosys_core/grosub.f:5272` |
| `NINR(NR)` | deepest root layer of an axis | `f77src/ecosys_core/grosub.f:5814` |
| `RTN1`, `RTN2`, `RTNL` | number of primary axes in a layer; number of secondary axes per axis; total secondary axes in a layer | `f77src/ecosys_core/grosub.f:5275`, `f77src/ecosys_core/grosub.f:5228` |
| `CPOOLR`, `ZPOOLR`, `PPOOLR` | nonstructural C, N, P in the root (`N=1`) or mycorrhizae (`N=2`) of layer `L` | `f77src/ecosys_core/grosub.f:5167` |
| `WTRTD`, `WTRTL` | actual and active root C mass of a layer; both are rebuilt from the axes after the loop (`f77src/ecosys_core/grosub.f:6760-6777`) | `f77src/ecosys_core/grosub.f:5884`, `f77src/ecosys_core/grosub.f:5672` |
| `WSRTL` | root protein C mass, `min(CNWS*N, CPWS*P)` with `CNWS=2.5`, `CPWS=25` | `f77src/ecosys_core/grosub.f:5234-5236`, `f77src/ecosys_core/startq.f:72-73` |

`RTN1`, `RTNL`, `WSRTL` and the sink totals `RTNT`, `RLNT` are zeroed at the start of every hour (`f77src/ecosys_core/grosub.f:312-320`) and rebuilt by this loop.

## The hourly budget of one axis in one layer

The budget is a carbon balance: nonstructural carbon is oxidized at a rate set by its concentration, temperature and the N and P status; maintenance is paid first; a surplus becomes growth, and a deficit is met by remobilizing structural root, which is how roots senesce. There is no root turnover rate in the plant-type file or in this code: root litterfall is the outcome of this balance.

| Step | Primary root | Secondary root | What it computes |
|---|---|---|---|
| Sink share of the axis | `f77src/ecosys_core/grosub.f:5302-5306` | `f77src/ecosys_core/grosub.f:4946-4950` | `FRTN = RTSK1/RLNT` (primary) or `RTSK2/RLNT` (secondary): the fraction of the layer's nonstructural pool this axis may use |
| N, P constraint | `f77src/ecosys_core/grosub.f:5331-5337` | `f77src/ecosys_core/grosub.f:4959-4965` | `CNPG = min(CZPOLR/(CZPOLR+CCPOLR*CNKI), CPPOLR/(CPPOLR+CCPOLR*CPKI))` from root nonstructural concentrations |
| Maintenance | `f77src/ecosys_core/grosub.f:5350-5353` | `f77src/ecosys_core/grosub.f:4978-4981` | `RMNCR = RMPLT*RTWT1N*TFN6(L)`; multiplied by the root water function (`WFNGR`) when `IGTYP=0` (bryophyte) or `IWTYP=2` (drought deciduous) |
| C oxidation, O2 unlimited | `f77src/ecosys_core/grosub.f:5366-5368` | `f77src/ecosys_core/grosub.f:4994-4996` | `RCO2RM = VMXC*FRTN*CPOOLR*TFN4*CNPG*FDBKX*WFNGR` |
| Bottom of profile | `f77src/ecosys_core/grosub.f:5369-5371` | none | when the tip has reached the bottom of the deepest layer, `RCO2RM` is capped at maintenance, so no growth |
| O2 limitation | `f77src/ecosys_core/grosub.f:5381-5385` | `f77src/ecosys_core/grosub.f:5006-5010` | `RCO2R = RCO2RM*WFR` (`WFR` from `UPTAKE`); surplus over maintenance `RCO2X = RCO2R-RMNCR`; growth respiration before N, P `RCO2Y = max(0,RCO2X)*WFNRG` |
| N, P limit on growth | `f77src/ecosys_core/grosub.f:5396-5410` | `f77src/ecosys_core/grosub.f:5021-5035` | `FNP = min(ZPOOLB*DMRTR/CNRTS, PPOOLB*DMRTR/CPRTS)`, `DMRTR = (1-DMRT)*FRTN`; `RCO2G = min(RCO2Y, FNP*WFR)` |
| Growth | `f77src/ecosys_core/grosub.f:5424-5432` | `f77src/ecosys_core/grosub.f:5048-5056` | C consumed `CGROR = RCO2G/(1-DMRT)`; new structural C `GRTWTG = CGROR*DMRT`; N and P built in `ZADD1 = min(FRTN*ZPOOLR, GRTWTG*CNRTW)`, `PADD1 = min(FRTN*PPOOLR, GRTWTG*CPRTW)`; N-assimilation respiration `CNRDA = 1.70*ZADD1` |
| Remobilization coefficients | `f77src/ecosys_core/grosub.f:5445-5465` | `f77src/ecosys_core/grosub.f:5069-5089` | after emergence (`IDAY(1,NB1)` set), `RCCC = RCCZR+CCC*RCCYR`, `RCCN = CNC*RCCXR`, `RCCP = CPC*RCCQR` (see [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md)) |
| Senescence on C deficit | `f77src/ecosys_core/grosub.f:5478-5512` | `f77src/ecosys_core/grosub.f:5102-5138` | if `RCO2X<0`, the deficit `SNCR = -RCO2X` (capped at `RCCC*RTWT1`, times `WFR` when capped) is met from structure: `RCCR = RCCC*RTWT1` recyclable C, `RCZR`, `RCPR` recyclable N, P, and `FSNC1 = SNCR/RCCR` the fraction of the axis that senesces |
| Litterfall | `f77src/ecosys_core/grosub.f:5526-5539` | `f77src/ecosys_core/grosub.f:5150-5163` | `FSNC1*(RTWT1-RCCR)` goes to soil layer `L`, the woody share `FWODR(0)` as coarse woody litter (`CFOPC(5,*)`, litter complex `K=0`) and the rest as fine-root litter (`CFOPC(4,*)`, `K=1`); N and P the same with `FWODRN`, `FWODRP` |
| Pool update | `f77src/ecosys_core/grosub.f:5553-5556` | `f77src/ecosys_core/grosub.f:5177-5180` | `CPOOLR -= min(RMNCR,RCO2R)+CGROR+CNRDA+SNCR-FSNC1*RCCR`; `ZPOOLR -= ZADD1-FSNC1*RCZR`; `PPOOLR -= PADD1-FSNC1*RCPR` |
| Respiration total | `f77src/ecosys_core/grosub.f:5569-5605` | `f77src/ecosys_core/grosub.f:5193-5197` | `RCO2T = min(RMNCR,RCO2R)+RCO2G+SNCR+CNRDA`, charged to `RCO2A`; for a primary root deeper than the seeding layer it is spread over the layers the axis crosses in proportion `FRCO2 = RTLG1(LL)/(RTDP1-SDPTH)` (`f77src/ecosys_core/grosub.f:5585-5603`) |

Primary-root litter from remobilization is placed in the layer `L` that holds the root tip, because the primary-root budget runs only for that layer (the block opened at `f77src/ecosys_core/grosub.f:5286` closes at `f77src/ecosys_core/grosub.f:6037`), although `RTWT1` is the mass of the whole axis.

## Secondary roots (lines 5140 to 5243)

Secondary-root extension is `GRTLGL = GRTWTG*RTLG2X*WFNR*FWODR(1) - FSNC2*RTLG2` (`f77src/ecosys_core/grosub.f:5212-5213`), where `RTLG2X` is the specific length set from the root radius and porosity at initialization (`f77src/ecosys_core/startq.f:358-360`) and `WFNR` the turgor and penetration-resistance function of the sibling section (`f77src/ecosys_core/grosub.f:4916-4917`). Net C, N, P growth subtracts the senescing fraction (`f77src/ecosys_core/grosub.f:5214-5216`), and the state is updated at `f77src/ecosys_core/grosub.f:5230-5238`.

The number of secondary axes is not a state that grows: it is recomputed every hour as `RTN2 = (RTFQ*XRTN1 + RTFQ*RTFQ*XRTN1)*DLYR` (`f77src/ecosys_core/grosub.f:5239-5241`), where `RTFQ` is the plant-type root branching frequency and `XRTN1 = max(1, WTRTA**0.667)*PP` the primary-axis multiplier from the root mass per plant (`f77src/ecosys_core/grosub.f:418-420`). It enters the secondary-root sink strength `RTSK2` (`f77src/ecosys_core/grosub.f:4849-4862`), so `RTFQ` sets how strongly secondary roots in each layer compete for the layer's nonstructural carbon.

## Primary root extension and descent (lines 5269 to 6070)

The primary-root block runs for `N=1` only (`f77src/ecosys_core/grosub.f:5278`), so mycorrhizae have no primary axes. For every layer from the surface down to the tip it counts the axis in `RTN1` (`f77src/ecosys_core/grosub.f:5284-5285`); the growth budget runs in the tip layer (`f77src/ecosys_core/grosub.f:5286-5287`).

- **Turgor and penetration.** `RSCS1 = RSCS*RRAD1/1.0E-03` scales the soil penetration resistance by the primary root radius, and `WFNR = min(1, max(0, PSIRG-PSILM-RSCS1))` (`f77src/ecosys_core/grosub.f:5316-5317`); the growth-respiration function is `WFNRG = WFNR**0.10` for bryophytes and `WFNR**0.25` otherwise (`f77src/ecosys_core/grosub.f:5318-5322`).
- **Extension.** `GRTLGL = GRTWTG*RTLG1X/PP*WFNR*FWODR(1)`, plus a shortening term `GRTWTL*(RTDP1-SDPTH)/RTWT1` when net growth is negative (`f77src/ecosys_core/grosub.f:5746-5753`). Above the deepest layer the hourly extension is capped at the thickness of the next layer `L1` (`f77src/ecosys_core/grosub.f:5754-5756`).
- **Crossing a layer boundary.** `FGROL` is the fraction of the extension that stays in the current layer; if any of it crosses the boundary, `FGROL` is set to 0 and all of the hour's extension and growth go to the next layer (`f77src/ecosys_core/grosub.f:5765-5772`). The axis then receives its share `FRTN` of the current layer's nonstructural C, N, P, inherits the radius and water potentials of the layer above, and `NINR` becomes `L+1` (`f77src/ecosys_core/grosub.f:5816-5844`).
- **State update.** `RTWT1`, `RTDP1`, `WTRT1`, `RTLG1` and `WSRTL` at `f77src/ecosys_core/grosub.f:5787-5797`.
- **Negative growth.** When senescence exceeds growth, the loss is taken first from the secondary roots of the same axis in the tip layer and the layer above (`f77src/ecosys_core/grosub.f:5622-5665`); with each such loss the mycorrhizae of that layer lose the same fraction of their structural mass, `FSNCM = |loss|/WTRT2(1,LL)`, and the fraction `FSNCP = |loss|/WTRTL(1,LL)` of their nonstructural pool, all to litter (`f77src/ecosys_core/grosub.f:5680-5726`).
- **Withdrawal.** In the deepest layer of the axis, if the tip has retreated above the layer's top, the axis's primary and secondary C, N, P, length, its `FRTN` share of nonstructural pools, protein and gases move to the layer above, the secondary axes are reassigned, root nodules of `INTYP` 1 to 3 move up with it, and `NINR` decreases (`f77src/ecosys_core/grosub.f:5887-6037`).
- **Negative mass.** Any negative `WTRT1` or `WTRT2` is returned to `CPOOLR` (`f77src/ecosys_core/grosub.f:6042-6049`).

## Draw of root carbon into seasonal storage (lines 6072 to 6097)

For layers down to `NIX`, when storage C `WTRVC` is below `XFRX=0.025` of total root C, root nonstructural C moves into storage at rate `XFRY=2.5E-03` h-1 times the concentration difference between the layer's root pool and the layer's share of storage (`f77src/ecosys_core/grosub.f:6080-6093`). The transfer is `min(0, XFRY*CPOOLD)` added to `CPOOLR` (`f77src/ecosys_core/grosub.f:6091-6093`), so it only ever moves carbon from roots to storage. The seasonal transfer of root nonstructural C, N, P into storage after leaf-off is on [nutrient_limitation_and_remobilization.md](nutrient_limitation_and_remobilization.md).

## Root geometry handed to UPTAKE (lines 6098 to 6215)

| Quantity | Expression | Citation |
|---|---|---|
| Effective lengths | primary `RTLGZ` and secondary `RTLGL` are multiplied by the non-woody fraction `FWODR(1)` for roots; the primary length is per plant, so `RTLGX = RTLGZ*PP` | `f77src/ecosys_core/grosub.f:6121-6126` |
| Length per plant, length density | `RTLGP = RTLGT/PP`, `RTDNP = RTLGP/DLYR` (length per plant per m of layer) | `f77src/ecosys_core/grosub.f:6130-6135` |
| Volume, porosity | `RTVL = max(RTAR1X*RTLGX + RTAR2X*RTLGL, WTRTT*DMVL*PSIRG)`; gas volume `PORT*RTVL`, water volume `(1-PORT)*RTVL` | `f77src/ecosys_core/grosub.f:6136-6139` |
| Radius | `RRAD1 = max(RRAD1X, (1+PSIRT/EMODR)*RRAD1M)`, the same for `RRAD2`, with root modulus `EMODR=5` MPa | `f77src/ecosys_core/grosub.f:6140-6143`, `f77src/ecosys_core/grosub.f:78` |
| Surface area | `RTAR = 6.283*(RRAD1*RTLGX + RRAD2*RTLGL)`, per plant `RTARP = RTAR/PP` | `f77src/ecosys_core/grosub.f:6144-6151` |
| Mean secondary length | `RTLGA = max(RTLGAX, RTLGL/RTNL)`, `RTLGAX=1.0E-03` m | `f77src/ecosys_core/grosub.f:6146-6150` |
| Empty layer | all geometry reset, root gases released to the atmosphere-exchange totals | `f77src/ecosys_core/grosub.f:6161-6193` |
| Seed | seed length, volume and area added to the seeding layer `NG` (important at germination) | `f77src/ecosys_core/grosub.f:6202-6215` |

The specific constants come from initialization: `DMVL = 1.0E-06/(0.05*(1-PORT))` m3 g-1, `RTLG1X = DMVL/(3.142*RRAD1M**2)` and `RTLG2X = DMVL/(3.142*RRAD2M**2)` m g-1 (`f77src/ecosys_core/startq.f:356-366`). The plant-type root radii `RRAD1M`, `RRAD2M` and porosity `PORT` therefore set root length per gram of carbon, which sets root length density and absorbing area for nutrient uptake (`10_plant_exchange`).

## Mycorrhizae (N=2)

The mycorrhizal population exists only when `MY=2` and uses the secondary-root code alone (`f77src/ecosys_core/grosub.f:4881`, `f77src/ecosys_core/grosub.f:5278`). Its radius is fixed at 5.0E-06 m for both orders, its porosity is copied from roots, its radial and axial resistivities are fixed at 1.0E+04 and 1.0E+12, and its uptake kinetics are copied from the root values (`f77src/ecosys_core/startq.f:334-347`); none of these is read from the plant-type file for `N=2`. It has no carbon supply of its own: root and mycorrhizal nonstructural C move between the two pools of a layer at `FMYC=0.1` h-1 times the concentration difference, with the mycorrhizal mass floored at `FSNK=0.05` of root mass for the calculation, and N and P follow the C:N and C:P gradient (`f77src/ecosys_core/grosub.f:6677-6714`). Its sink strength in a layer is `RTN2*RRAD2**2/RTLGA` with no primary term (`f77src/ecosys_core/grosub.f:4860-4862`).

## Plant death decided at the end of root growth

After the root loop the plant is marked dead (shoot and root flags `IDTHP`, `IDTHR`) when `IDTHRN` equals `NRT` or when a perennial's storage C is at or below `ZEROL` (`f77src/ecosys_core/grosub.f:6216-6220`); `IDTHRN` is set to 0 at `f77src/ecosys_core/grosub.f:4722` and never incremented, so the first test fires only for a plant with no root axes. See [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md).

## Hard-coded constants

| Name | Value | Citation | Controls |
|---|---|---|---|
| `VMXC` | 0.015 h-1 | `f77src/ecosys_core/grosub.f:64` | specific oxidation rate of root nonstructural C |
| `RMPLT` | 0.010 g C g-1 N h-1 | `f77src/ecosys_core/grosub.f:77` | specific maintenance respiration per unit root N |
| `PSILM` | 0.1 MPa | `f77src/ecosys_core/grosub.f:77` | minimum turgor for root extension |
| `RTDPX` | 0.00 m | `f77src/ecosys_core/grosub.f:77` | distance behind the tip without secondary roots |
| `RTLGAX` | 1.0E-03 m | `f77src/ecosys_core/grosub.f:78` | minimum mean secondary-root length |
| `EMODR` | 5.0 MPa | `f77src/ecosys_core/grosub.f:78` | root elastic modulus (radius change with water potential) |
| 1.70 | g C g-1 N | `f77src/ecosys_core/grosub.f:5432` | respiration for assimilating root N |
| 0.10, 0.25 | exponent | `f77src/ecosys_core/grosub.f:5318-5322` | growth-respiration sensitivity to turgor, bryophyte versus vascular |
| `XFRX`, `XFRY` | 0.025, 2.5E-03 h-1 | `f77src/ecosys_core/grosub.f:65` | storage threshold and rate for drawing root C into storage |
| `FMYC`, `FSNK` | 0.1 h-1, 0.05 | `f77src/ecosys_core/grosub.f:66` | root-mycorrhiza exchange rate and minimum sink ratio |
| `RTSK` | 0.25, 1.0, 4.0, 4.0 by `IGTYP` | `f77src/ecosys_core/grosub.f:153` | relative primary-root sink strength (shallow to deep) |
| 0.667 | exponent | `f77src/ecosys_core/grosub.f:420` | primary-axis multiplier from root mass per plant |
| 5.0E-06 m; 1.0E+04, 1.0E+12 | mycorrhizal radius; radial, axial resistivity | `f77src/ecosys_core/startq.f:334-347` | mycorrhizal geometry and conductance |

## Plant-type fields that move root growth

Every field below is a row of [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md); the full map is [parameter_to_process_map.md](parameter_to_process_map.md).

| Field (record) | Where it acts here |
|---|---|
| `MY` (record 1) | whether the mycorrhizal population exists (`f77src/ecosys_core/grosub.f:4881`, `f77src/ecosys_core/grosub.f:6677`) |
| `IGTYP` (record 1) | primary sink strength `RTSK`, turgor exponents, maintenance tied to water status for bryophytes, whether roots can be woody (`f77src/ecosys_core/grosub.f:337-346`, `f77src/ecosys_core/grosub.f:5318-5322`, `f77src/ecosys_core/grosub.f:5351`) |
| `IWTYP` (record 1) | maintenance tied to water status for drought-deciduous types (`f77src/ecosys_core/grosub.f:5351`) |
| `ZTYPI` (record 1) | shifts the root temperature function (`TFN6`) through `OFFST` (`f77src/ecosys_core/grosub.f:404-408`; `OFFST=2.667*(2.5-ZTYP)`, `f77src/ecosys_core/startq.f:282-283`) |
| `RRAD1M`, `RRAD2M`, `PORT` (record 9) | specific length and area, volume, penetration resistance (`f77src/ecosys_core/startq.f:356-366`, `f77src/ecosys_core/grosub.f:5316`, `f77src/ecosys_core/grosub.f:6136-6143`) |
| `RTFQ` (record 9) | number of secondary axes, hence secondary sink strength (`f77src/ecosys_core/grosub.f:5239-5241`) |
| `PR` (record 9) | carbon threshold for starting a new primary axis (`f77src/ecosys_core/hfunc.f:300-302`) |
| `DMRT` (record 14) | root growth yield in `GRTWTG` and `FNP` (`f77src/ecosys_core/grosub.f:5396`, `f77src/ecosys_core/grosub.f:5425-5427`) |
| `CNRT`, `CPRT` (records 15, 16), with `CNSTK`, `CPSTK` | root N and P built per unit C (`CNRTW`, `CPRTW`), the N, P growth limit (`CNRTS`, `CPRTS`), maintenance through root N (`f77src/ecosys_core/grosub.f:358-359`, `f77src/ecosys_core/startq.f:332-333`, `f77src/ecosys_core/grosub.f:5429-5430`) |
| `PTSHT` (record 9) | carbon supply to roots from the shoot (`f77src/ecosys_core/grosub.f:6846-6861`) |

## Source surprises

- **Primary root length and mass may be counted twice in the uptake geometry.** For `N=1`, in every layer from the surface to the tip, `RTLGZ` and `WTRTZ` are incremented inside the primary-root block (`f77src/ecosys_core/grosub.f:6059-6060`) and again after it (`f77src/ecosys_core/grosub.f:6065-6066`); a commented `C ENDIF` sits between them (`f77src/ecosys_core/grosub.f:6067`). In the layer crossed by a growing tip, the next layer's primary length is also added to the current layer's total (`f77src/ecosys_core/grosub.f:5830-5831`). These totals set root length density and area for uptake (`f77src/ecosys_core/grosub.f:6125-6151`). Whether the doubling is intended is not stated in the source.
- **All-or-nothing layer crossing.** `IF(FGROL.LT.1.0)FGROL=0.0` (`f77src/ecosys_core/grosub.f:5768`) sends the whole hour's primary growth to the next layer as soon as any of it crosses the boundary.
- **"Concurrent loss of mycorrhizae and nodules".** The comment above `f77src/ecosys_core/grosub.f:5666-5667` names nodules, but the block that follows (`f77src/ecosys_core/grosub.f:5680-5726`) changes only mycorrhizal pools; nodules are moved, not lost, on withdrawal (`f77src/ecosys_core/grosub.f:6010-6031`).
- **Withdrawal moves protein from the wrong layer index.** `XFRW = FRTN*WSRTL(NN,L,...)` uses `L` where every neighbouring transfer uses `LL` (`f77src/ecosys_core/grosub.f:5922`).
- **The mycorrhizal loss fraction is computed against root mass.** `FSNCM` divides by the root (`N=1`) secondary mass and is applied to the mycorrhizal (`N=2`) mass (`f77src/ecosys_core/grosub.f:5682`, `f77src/ecosys_core/grosub.f:5711-5718`).
