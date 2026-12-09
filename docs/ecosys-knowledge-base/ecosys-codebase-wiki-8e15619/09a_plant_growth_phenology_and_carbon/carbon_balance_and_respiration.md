**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The hourly carbon budget of each branch in `GROSUB` (`f77src/ecosys_core/grosub.f` lines 1 to 5267): temperature and water-stress functions, gross CO2 fixation per leaf node, nonstructural-C respiration, maintenance, growth and N-assimilation respiration, the carbon-deficit term that drives remobilization, canopy N2-fixing bacteria, and secondary-root and mycorrhizal respiration and growth
**Last verified:** 2026-11-27

# Carbon balance and respiration

## The branch budget in one line

Every hour, for each living branch, `GROSUB` adds the fixed carbohydrate `CH2O` to the branch nonstructural C pool `CPOOL` and removes what was respired and what was built (f77src/ecosys_core/grosub.f:1663-1666):

$$CPOOL \mathrel{+}= CH2O-\min(RMNCS,RCO2C)-CGROS-CNRDA$$

`RCO2C` is the oxidation capacity of the pool, `RMNCS` maintenance respiration, `CGROS` the nonstructural C consumed by growth (organ C plus growth respiration), `CNRDA` respiration for N assimilation. When maintenance exceeds capacity, the shortfall `SNCR=max(0, RMNCS-RCO2C)` is respired but not taken from `CPOOL`; it is paid by remobilizing stalk reserves, leaves, stalks and seasonal storage, and if those run out a perennial branch dies ([senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md); f77src/ecosys_core/grosub.f:1424; f77src/ecosys_core/grosub.f:2287-2293; f77src/ecosys_core/grosub.f:3018-3025). This is the carbon-limitation path: a plant whose nonstructural C runs low loses structure, not only growth.

## Temperature functions

All are Arrhenius functions with high- and low-temperature inactivation, evaluated at the organ temperature plus the thermal-adaptation shift `OFFST=2.667*(2.5-ZTYP)` (f77src/ecosys_core/startq.f:283), equal to 1 at 25 °C.

| Function | Use | Temperature | Constants (ln A, Ea, high, low inactivation) | Citation |
|---|---|---|---|---|
| `TFNP` | node initiation, leaf appearance | `TKG+OFFST` | 24.269, 60000, 197500, 218500 | (f77src/ecosys_core/hfunc.f:343-347) |
| `TFN3` | canopy growth: nonstructural-C oxidation, grain fill, storage mobilization, oldest-leaf turnover, nodule activity | `TKG+OFFST` (soil surface before emergence, canopy after) | 25.229, 62500, 197500, 222500 | (f77src/ecosys_core/uptake.f:952-956; f77src/ecosys_core/uptake.f:932-939) |
| `TFN4(L)` | root growth and pre-emergence shoot oxidation | `TKS(L)+OFFST` | 25.229, 62500, 197500, 222500 | (f77src/ecosys_core/uptake.f:957-962) |
| `TFN5` | shoot maintenance respiration, canopy nodule maintenance | `TKC+OFFST` (canopy temperature) | 25.214, 62500, 195000, 232500 | (f77src/ecosys_core/grosub.f:398-402) |
| `TFN6(L)` | root maintenance respiration, pre-emergence shoot maintenance | `TKS(L)+OFFST` | 25.214, 62500, 195000, 232500 | (f77src/ecosys_core/grosub.f:403-409) |

`ZTYPI` (plant-type record 1) is the only plant-type lever on all five; with `ZTYPI=1` every rate runs as if the organ were 4 K warmer.

## Water-stress functions

Computed once per plant per hour from the previous hour's canopy water potentials (f77src/ecosys_core/grosub.f:432-441):

| Function | Bryophytes (`IGTYP=0`) | Vascular plants | Used for |
|---|---|---|---|
| `WFNS` | `min(1, max(0, PSILG-PSILM))` | same | leaf and petiole expansion per mass (f77src/ecosys_core/grosub.f:1878; f77src/ecosys_core/grosub.f:1938) |
| `WFNC` | 1.0 | `exp(RCS*PSILG)` | stomatal closure fraction in the CO2 resistance (f77src/ecosys_core/grosub.f:809) |
| `WFNG` | `exp(0.05*PSILT)` | `exp(0.10*PSILT)` | nonstructural-C oxidation, maintenance of bryophytes and drought-deciduous types, nodule activity, bryophyte non-stomatal limitation |
| `WFNSG` | `WFNS^0.10` | `WFNS^0.25` | growth respiration (f77src/ecosys_core/grosub.f:1423) and storage mobilization (f77src/ecosys_core/grosub.f:3978-3983) |

`RCS` is the plant-type shape parameter for stomatal resistance versus turgor (record 13); `PSILM=0.1` MPa (f77src/ecosys_core/grosub.f:77).

## Gross CO2 fixation

Fixation is computed for each emerged branch whose photosynthetic feedback `FDBK` is not zero, when the sun is up and the canopy absorbs PAR (f77src/ecosys_core/grosub.f:725-740). `STOMATE` sets `FDBK=0` while a deciduous branch is dormant ([phenology_hfunc.md](phenology_hfunc.md); f77src/ecosys_core/stomate.f:134-136; f77src/ecosys_core/stomate.f:572-573), and otherwise sets it from the branch's nonstructural N and P status and, for annuals, the termination ramp `FDBKX` (f77src/ecosys_core/stomate.f:145-181). The per-node capacities `VCGRO` (rubisco, from `VCMX`), `ETGRO` (electron transport, from `ETMX`), the carboxylation efficiency `CBXN`, the compensation point `COMPL` and the effective Km `XKCO2O` come from `STOMATE` (f77src/ecosys_core/stomate.f:122; f77src/ecosys_core/stomate.f:399-418), which is documented in `10_plant_exchange`.

For a C3 plant (`ICTYP` not 4), for each leaf node `K=1..25` with leaf area, each canopy layer from top to bottom, each of 4 azimuths and 4 inclinations, separately for sunlit leaves under direct PAR and shaded leaves under diffuse PAR (f77src/ecosys_core/grosub.f:1068-1092; f77src/ecosys_core/grosub.f:1210):

1. Light-limited electron transport by a non-rectangular hyperbola, `ETLF=(PARJ-sqrt(PARJ^2-4*CURV*PARX*ETGRO))/(2*CURV)` with `PARX=QNTM*PAR`, `PARJ=PARX+ETGRO`, `QNTM=0.45`, `CURV=0.70`; light-limited rate `EGRO=ETLF*CBXN`; first estimate `VL=min(VGRO,EGRO)*FDBK` (f77src/ecosys_core/grosub.f:1108-1112; f77src/ecosys_core/grosub.f:90).
2. Stomatal resistance from demand, `RS=min(RCMX, max(RCMN, DCO2/VL))`, relaxed toward the cuticular resistance by turgor, `RSL=RS+(RCMX-RS)*WFNC`, conductance `GSL=FMOL/RSL` (f77src/ecosys_core/grosub.f:1124-1127). `RCMN=15.6` s m-1 (f77src/ecosys_core/grosub.f:77); `RCMX=1.56*RSMX` from the plant-type cuticular resistance (f77src/ecosys_core/startq.f:71).
3. Non-stomatal water limitation `WFNB=sqrt(RS/RSL)` for vascular plants, `WFNG` for bryophytes (f77src/ecosys_core/grosub.f:1134-1138).
4. Up to 100 iterations on the intercellular CO2 `CO2X` until carboxylation `VL=min(VGROX,EGROX)*WFNB*FDBK` and diffusion `VG=(CO2Q-CO2X)*GSL` agree within 0.5 %, with `VGROX=VCGRO*(CO2C-COMPL)/(CO2C+XKCO2O)` and `EGROX=ETLF*(CO2C-COMPL)/(ELEC3*CO2C+10.5*COMPL)`, `ELEC3=4.5` (f77src/ecosys_core/grosub.f:1157-1175; f77src/ecosys_core/grosub.f:91).
5. The node's fixation `CH2O3(K)` gains `VL` times the unshaded leaf area `SURFX` times the transmitted fraction `TAUS` (sunlit) or `TAU0` (shaded) of the layer above (f77src/ecosys_core/grosub.f:1183-1184; f77src/ecosys_core/grosub.f:1300-1301).

Branch totals `CO2F` (gross fixation) and `CH2O` (carbohydrate added to the pool) are converted from umol m-2 s-1 to g C h-1 by 0.0432 (12E-06 g umol-1 times 3600 s) (f77src/ecosys_core/grosub.f:1321-1337). For C4 plants (`ICTYP=4`) the mesophyll PEP-carboxylase step (`VCGR4`, `ETGR4`, `ELEC4=3.0`, `COMP4=0.5` uM, f77src/ecosys_core/grosub.f:758-868; f77src/ecosys_core/grosub.f:91-92) feeds `CO2F` while the bundle-sheath rubisco step feeds `CH2O` (f77src/ecosys_core/grosub.f:1063-1064), with mesophyll-to-sheath transfer, decarboxylation and CO2 leakage tracked per node (f77src/ecosys_core/grosub.f:1675-1749). The first A2MC case has no C4 plant type.

**Bryophytes have a fixed CO2 conductance.** With `WFNC=1.0` for `IGTYP=0` (f77src/ecosys_core/grosub.f:433-434), step 2 gives `RSL=RCMX` whatever the demand, so the CO2 conductance of an `IGTYP=0` type (a moss, or a lichen given `IGTYP=0`) is `FMOL/(1.56*RSMX)` and its water limitation is `WFNG=exp(0.05*PSILT)`. For these types `RSMX` (record 13) is a direct, strong lever on gross fixation, and `RCS` has no effect on fixation.

## Shoot respiration after emergence

Per emerged branch (f77src/ecosys_core/grosub.f:1377-1494):

| Term | Equation | Citation |
|---|---|---|
| N, P constraint `CNPG` | `min(CZPOLB/(CZPOLB+CCPOLB*CNKI), CPPOLB/(CPPOLB+CCPOLB*CPKI))`, `CNKI=0.1`, `CPKI=0.01` g g-1 | (f77src/ecosys_core/grosub.f:1377-1384; f77src/ecosys_core/grosub.f:76) |
| oxidation capacity `RCO2C` | `VMXC*CPOOL*TFN3*CNPG*FDBKX*WFNG`, `VMXC=0.015` h-1 | (f77src/ecosys_core/grosub.f:1397-1398; f77src/ecosys_core/grosub.f:64) |
| maintenance `RMNCS` | `RMPLT*TFN5*WTSHXN`, `RMPLT=0.010` g C g-1 N h-1; times `WFNG` if `IGTYP=0` or `IWTYP=2` | (f77src/ecosys_core/grosub.f:1409-1412; f77src/ecosys_core/grosub.f:77) |
| structural N `WTSHXN` | leaf N + petiole N + `CNSTK*WVSTKB` (sapwood only), plus husk, ear and grain N until physiological maturity | (f77src/ecosys_core/grosub.f:707-712) |
| growth respiration, N, P unlimited `RCO2Y` | `max(0, RCO2C-RMNCS)*WFNSG` | (f77src/ecosys_core/grosub.f:1422-1423) |
| deficit `SNCR` | `max(0, RMNCS-RCO2C)` | (f77src/ecosys_core/grosub.f:1424) |
| growth respiration `RCO2G` | `min(RCO2Y, ZPOOL*DMSHD/(CNSHX+CNLFM+CNLFX*CNPG), PPOOL*DMSHD/(CPSHX+CPLFM+CPLFX*CNPG))` | (f77src/ecosys_core/grosub.f:1438-1445) |
| growth C use `CGROS` | `RCO2G/DMSHD`, with `DMSHD=1-DMSHT` and `DMSHT` the partition-weighted growth yield | (f77src/ecosys_core/grosub.f:1463; f77src/ecosys_core/grosub.f:679-682) |
| N, P built in `ZADDB`, `PADDB` | `CGROS*(CNSHX+CNLFM+CNLFX*CNPG)`, bounded by the pools | (f77src/ecosys_core/grosub.f:1464-1467) |
| N assimilation `CNRDA` | `max(0, 1.70*ZADDB-0.025*CH2O)` | (f77src/ecosys_core/grosub.f:1468) |
| total `RCO2T` | `min(RMNCS,RCO2C)+RCO2G+SNCR+CNRDA` | (f77src/ecosys_core/grosub.f:1487) |

So `CGROS*DMSHT` becomes organ C (`GROSHT`, f77src/ecosys_core/grosub.f:1773) and `CGROS*DMSHD=RCO2G` is respired; the growth yields `DM*` of record 14 set this split ([allocation_storage_and_reproduction.md](allocation_storage_and_reproduction.md)). Growth needs N and P in proportion to the organ N:C and P:C ratios of records 15 and 16, so a branch short of nonstructural N or P respires and grows less, and its leaf N:C falls toward `ZPLFM=0.33` of `CNLF` through `CNPG` (f77src/ecosys_core/grosub.f:683-686; f77src/ecosys_core/grosub.f:1774). The N-assimilation cost is reduced by 2.5 % of the same hour's photosynthate.

**Before emergence** the same terms are computed with root-zone temperature functions `TFN4(NG)` and `TFN6(NG)` at the seeding layer, the oxidation and growth terms are limited by the root O2 constraint `WFR`, the N-assimilation cost has no photosynthate offset, the respiration is booked to the seeding-layer root respiration arrays `RCO2M`, `RCO2N`, `RCO2A`, and `CH2O=0` (f77src/ecosys_core/grosub.f:1508-1648).

## Flux accumulators

| Variable | Meaning | Updated at |
|---|---|---|
| `CARBN` | plant-type gross CO2 fixation | (f77src/ecosys_core/grosub.f:1488) |
| `TCO2T`, `TCO2A` | plant-type total and above-ground respiration (negative) | (f77src/ecosys_core/grosub.f:1489-1490; f77src/ecosys_core/grosub.f:4595-4596) |
| `CNET` | plant-type net CO2 fixation, zeroed each hour | (f77src/ecosys_core/grosub.f:219; f77src/ecosys_core/grosub.f:1491) |
| `TGPP`, `RECO`, `TRAU` | cell GPP, ecosystem respiration, autotrophic respiration | (f77src/ecosys_core/grosub.f:1492-1494) |

C4 bundle-sheath leakage and canopy-nodule respiration are booked to the same accumulators (f77src/ecosys_core/grosub.f:1742-1746; f77src/ecosys_core/grosub.f:4594-4599). The daily and annual output of these accumulators is documented in `11_outputs_and_checkpoints`.

## Canopy N2-fixing bacteria (`INTYP` 4 to 6)

For plant types with canopy symbiosis (`INTYP>=4`, f77src/ecosys_core/grosub.f:4374), each branch carries a bacterial population `WTNDB` with its own nonstructural pools `CPOLNB`, `ZPOLNB`, `PPOLNB`, seeded at `WTNDI=1E-03` g C m-2 of ground with the plant-type N:C and P:C `CNND`, `CPND` (f77src/ecosys_core/grosub.f:4383-4390; f77src/ecosys_core/grosub.f:130).

| Term | Equation | Citation |
|---|---|---|
| activity limit `FCNPF` | `min(1, sqrt(WTNDBN/(WTNDB*CNND)), sqrt(WTNDBP/(WTNDB*CPND)))` | (f77src/ecosys_core/grosub.f:4425-4431) |
| oxidation `RCNDL` | `min(CPOLNB, VMXO*WTNDB)*FCNPF*TFN3*WFNG`, `VMXO=0.125` h-1 | (f77src/ecosys_core/grosub.f:4445-4446; f77src/ecosys_core/grosub.f:128) |
| maintenance `RMNDL` | `RMPLT*TFN5*WTNDBN*CCPOLN/(CCPOLN+SPNDLK)`, `SPNDLK=0.01` | (f77src/ecosys_core/grosub.f:4432; f77src/ecosys_core/grosub.f:4458) |
| fixation demand `RGN2P` | `max(0, WTNDB*CNND-WTNDBN)/EN2F`, `EN2F=0.20` g N g-1 C | (f77src/ecosys_core/grosub.f:4483-4484; f77src/ecosys_core/grosub.f:128) |
| fixation respiration `RGN2F` | `RGNDL*RGN2P/(RGNDL+RGN2P)`, `RGNDL=max(0,RCNDL-RMNDL)` | (f77src/ecosys_core/grosub.f:4467-4489) |
| N2 fixed `RUPNFB` | `RGN2F*EN2F`, added to `ZPOLNB` and to `UPNFC` | (f77src/ecosys_core/grosub.f:4490-4491; f77src/ecosys_core/grosub.f:4631-4632) |
| bacterial growth `GRNDG` | `CGNDL*DMND`, `CGNDL=min(CPOLNB-min(RMNDL,RCNDL)-RGN2F+RCNDLC, (RGNDL-RGN2F)/(1-DMND))` | (f77src/ecosys_core/grosub.f:4541-4543) |
| decomposition `RXNDLC` | `SPNDL*sqrt(TFN3*WFNG)*WTNDB`, `SPNDL=5E-04` h-1; recycled share from `RCCZN`, `RCCYN`, `RCCXN`, `RCCQN` | (f77src/ecosys_core/grosub.f:4508-4520; f77src/ecosys_core/grosub.f:129-132) |
| senescence | `RSNDL/RCCC` when maintenance exceeds oxidation | (f77src/ecosys_core/grosub.f:4559-4569) |
| plant-bacteria exchange | `FXRN(INTYP)/(1+CCNDLB/CCNGB)` times the concentration difference between branch and bacteria; `FXRN(4..6)=0.225, 0.075, 0.025` h-1, `CCNGB=6E-04` | (f77src/ecosys_core/grosub.f:4672-4698; f77src/ecosys_core/grosub.f:154; f77src/ecosys_core/grosub.f:129) |

So the canopy fixer converts branch nonstructural C into fixed N at 0.20 g N per g C respired for fixation, but only as fast as the bacteria are below their own N:C `CNND`; the fixed N reaches the plant through the concentration-driven exchange whose rate `INTYP` selects. Bacterial litter goes to the foliar litter class (f77src/ecosys_core/grosub.f:4608-4615). Root-nodule fixation (`INTYP` 1 to 3) is in the root code of `09b_plant_growth_nutrients_roots_and_turnover`.

## Secondary-root and mycorrhizal respiration and growth (to line 5267)

After the branch loop ends (f77src/ecosys_core/grosub.f:4717), for roots (`N=1`) and mycorrhizae (`N=2`, when `MY=2`) in each rooted layer (f77src/ecosys_core/grosub.f:4726-4727):

1. **Uptake cost and exchange.** Ion uptake from `UPTAKE` costs `CUPRL=0.86*(NH4+NO3+H2PO4+HPO4 uptake)` of root nonstructural C, booked to root respiration; exudation and uptake of organic C, N, P (`RDFOMC` and its N, P versions) and the mineral N and P uptake are added to the root pools (f77src/ecosys_core/grosub.f:4743-4784).
2. **Sink strengths.** Each primary axis has sink strength `RTSK(IGTYP)*XRTN1*RRAD1^2/RTDPP` in the layer holding its tip, with `RTSK(0:3)=0.25, 1, 4, 4` (shallow to deep root profiles); secondary roots in series with the primary path, `RTSKP*RTSKS/(RTSKP+RTSKS)` with `RTSKS=RTN2*RRAD2^2/RTLGA` (f77src/ecosys_core/grosub.f:4811-4865; f77src/ecosys_core/grosub.f:153). `XRTN1=max(1, WTRTA^0.667)*PP` scales with root mass per plant (f77src/ecosys_core/grosub.f:418-420). The fraction `FRTN` of the layer's sink held by an axis apportions the layer's root nonstructural C among axes (f77src/ecosys_core/grosub.f:4946-4950). The sink strengths also partition shoot-to-root C later in `GROSUB` (`09b`).
3. **Respiration.** Maintenance `RMNCR=RMPLT*WTRT2N*TFN6(L)` (times `WFNGR` for bryophytes and drought-deciduous types); oxidation `RCO2RM=VMXC*FRTN*CPOOLR*TFN4(L)*CNPG*FDBKX(NB1)*WFNGR`, limited by O2 as `RCO2R=RCO2RM*WFR`; growth respiration `max(0, RCO2R-RMNCR)*WFNRG`, limited by root nonstructural N and P through the root growth yields `CNRTS=CNRT*DMRT`, `CPRTS=CPRT*DMRT` (f77src/ecosys_core/grosub.f:4978-5035; f77src/ecosys_core/startq.f:332-333). `WFNGR=exp(0.05 or 0.10*PSIRT)` and `WFNRG=WFNR^0.10 or ^0.25`, where `WFNR=min(1, max(0, PSIRG-PSILM-RSCS2))` subtracts soil penetration resistance scaled by root radius (f77src/ecosys_core/grosub.f:4916-4924).
4. **Growth.** C use `CGROR=RCO2G/(1-DMRT)`, growth `GRTWTG=CGROR*DMRT`, N and P at `CNRTW`, `CPRTW` (the woody-weighted root ratios), N-assimilation cost `1.70*ZADD2` with no photosynthate offset (f77src/ecosys_core/grosub.f:5048-5056). Length grows by `GRTWTG*RTLG2X*WFNR*FWODR(1)` where `RTLG2X=DMVL/(pi*RRAD2M^2)` is the specific secondary-root length set at initialization from the root porosity `PORT` and radius `RRAD2M` (f77src/ecosys_core/grosub.f:5212-5213; f77src/ecosys_core/startq.f:356-360).
5. **Deficit.** If maintenance exceeds oxidation, the deficit, up to the remobilizable C `RCCC*WTRT2`, is met by senescing that fraction of the secondary root, with `RCCC=RCCZR+CCC*RCCYR` (0.056 plus up to 0.167) and N, P recovered at up to `RCCXR`, `RCCQR`=0.833; the rest goes to root litter in the same soil layer (f77src/ecosys_core/grosub.f:5069-5163; f77src/ecosys_core/grosub.f:131).
6. **Axis number.** Secondary axes per primary axis per layer `RTN2=(RTFQ*XRTN1+RTFQ^2*XRTN1)*DLYR`, so the branching frequency `RTFQ` (record 9) enters quadratically (f77src/ecosys_core/grosub.f:5239-5241).

This page stops at line 5267, the end of the secondary-root update. Primary-root extension (from f77src/ecosys_core/grosub.f:5268) and the rest of root growth, root-shoot exchange, harvest and tillage are in `09b_plant_growth_nutrients_roots_and_turnover`.

## Hard-coded constants used on this page

| Name | Value | Where | Controls |
|---|---|---|---|
| `VMXC` | 0.015 h-1 | (f77src/ecosys_core/grosub.f:64) | nonstructural C oxidation capacity of shoots and roots; also caps stalk-reserve use for the deficit (f77src/ecosys_core/grosub.f:2289) |
| `RMPLT` | 0.010 g C g-1 N h-1 | (f77src/ecosys_core/grosub.f:77) | maintenance respiration per structural N, shoots, roots, canopy bacteria |
| `CNKI`, `CPKI` | 0.1, 0.01 | (f77src/ecosys_core/grosub.f:76) | N, P constraint on respiration and growth; also remobilization coefficients and etiolation |
| `PSILM` | 0.1 MPa | (f77src/ecosys_core/grosub.f:77) | turgor threshold for expansion and root extension |
| `RCMN` | 15.6 s m-1 | (f77src/ecosys_core/grosub.f:77) | minimum stomatal resistance to CO2 |
| `QNTM`, `CURV` | 0.45, 0.70 | (f77src/ecosys_core/grosub.f:90) | quantum yield and curvature of electron transport |
| `ELEC3`, `ELEC4` | 4.5, 3.0 | (f77src/ecosys_core/grosub.f:91) | electrons per CO2, rubisco and PEP carboxylase |
| `COMP4`, `CO2KI`, `FCO2B` | 0.5 uM, 1000 uM, 0.02 | (f77src/ecosys_core/grosub.f:91-92) | C4 compensation point, sheath leakage inhibition, CO2 versus HCO3 split |
| `FDML`, `FBS`, `FMP` | 6.0, 1.2, 4.8 g H2O g-1 C | (f77src/ecosys_core/grosub.f:92) | C4 leaf water volumes |
| 1.70, 0.025 | g C g-1 N; fraction of `CH2O` | (f77src/ecosys_core/grosub.f:1468) | N-assimilation respiration and its photosynthate offset |
| 0.86 | g C per g N or P taken up | (f77src/ecosys_core/grosub.f:4743) | root respiration for ion uptake |
| `EN2F`, `VMXO`, `SPNDLK`, `SPNDL`, `CCNGB`, `WTNDI`, `CZKM`, `CPKM` | 0.20, 0.125, 0.01, 5E-04, 6E-04, 1E-03, 2.5E-03, 2.5E-04 | (f77src/ecosys_core/grosub.f:128-130) | canopy N2-fixing bacteria |
| `RTSK(0:3)` | 0.25, 1, 4, 4 | (f77src/ecosys_core/grosub.f:153) | primary root sink strength by `IGTYP` |
| `WTRTA` decay | 0.999992087 h-1 | (f77src/ecosys_core/grosub.f:418-419) | memory of the maximum root mass per plant used for axis number |
| exponents 0.05, 0.10 and 0.10, 0.25 | MPa-1; dimensionless | (f77src/ecosys_core/grosub.f:433-441; f77src/ecosys_core/grosub.f:4918-4924) | water-stress functions, bryophytes versus vascular plants |

## Source surprises (this page)

1. Bryophyte CO2 conductance is the cuticular conductance alone, `FMOL/(1.56*RSMX)`, because `WFNC=1` forces `RSL=RCMX` (f77src/ecosys_core/grosub.f:433-434; f77src/ecosys_core/grosub.f:808-809).
2. The deficit `SNCR` is counted in respiration (f77src/ecosys_core/grosub.f:1487) but never debited from `CPOOL` (f77src/ecosys_core/grosub.f:1663-1664); remobilized structure pays it later in the same branch pass.
3. Secondary-root oxidation uses the main branch's annual-termination factor `FDBKX(NB1)` (f77src/ecosys_core/grosub.f:4994-4996), so a dying annual's roots slow with its shoot.
4. Root branching frequency enters secondary-axis number as `RTFQ+RTFQ^2` (f77src/ecosys_core/grosub.f:5239-5241).
5. Before emergence the shoot's total respiration is `RMNCS+RCO2G+SNCR+CNRDA` (f77src/ecosys_core/grosub.f:1639-1640), where after emergence it is `min(RMNCS,RCO2C)+RCO2G+SNCR+CNRDA` (f77src/ecosys_core/grosub.f:1487) and for secondary roots `min(RMNCR,RCO2R)+...` (f77src/ecosys_core/grosub.f:5193-5194). Since `SNCR=RMNCS-RCO2C` when positive, the pre-emergence form appears to count the deficit twice in the respiration booked to the seeding layer; the pool debit is the same `min(RMNCS,RCO2C)` in both cases (f77src/ecosys_core/grosub.f:1663-1664). Not verified by a run.
