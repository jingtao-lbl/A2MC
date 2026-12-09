**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Symbiotic N2 fixation in `grosub.f`: the `INTYP` gate, root nodules (rhizobia, `INTYP` 1 to 3, lines 6222 to 6569) and canopy cyanobacteria (`INTYP` 4 to 6, lines 4370 to 4716), the rate array `FXRN`, nodule respiration, growth, decomposition and senescence, the carbon cost of fixed N, the exchange of carbon and nutrients with the host, and where fixed N appears in the outputs
**Last verified:** 2026-11-27

# Symbiotic N2 fixation

## The gate

The plant-type field `INTYP` (record 1 of the plant-type file, see [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md)) selects one of two separate implementations of the same bacterial model, or none:

| `INTYP` | Pathway | Gate | Where the bacteria live |
|---|---|---|---|
| 0 | none | both gates false | no nodule pools are grown |
| 1, 2, 3 | root nodules (rhizobia), "rapid to slow" | `IF(INTYP.GE.1.AND.INTYP.LE.3)` at `f77src/ecosys_core/grosub.f:6230` | per soil layer: `WTNDL(L)`, `WTNDLN`, `WTNDLP` structural, `CPOOLN(L)`, `ZPOOLN`, `PPOOLN` nonstructural |
| 4, 5, 6 | canopy cyanobacteria, "rapid to slow" | `IF(INTYP.GE.4)` at `f77src/ecosys_core/grosub.f:4374`, inside the branch loop that starts at `f77src/ecosys_core/grosub.f:448` | per branch: `WTNDB(NB)`, `WTNDBN`, `WTNDBP` structural, `CPOLNB(NB)`, `ZPOLNB`, `PPOLNB` nonstructural |

The canopy pathway lies in the first half of `grosub.f`, which the sibling page set `09a_plant_growth_phenology_and_carbon` covers for phenology and carbon; it is documented here because it is the same N2-fixation model and shares every constant with the root pathway. The other places `INTYP` is tested are bookkeeping: moving nodules up when a root axis withdraws (`f77src/ecosys_core/grosub.f:6010`), harvest and tillage litterfall (`f77src/ecosys_core/grosub.f:8261`, `f77src/ecosys_core/grosub.f:8665`), death (`f77src/ecosys_core/grosub.f:9157`), totals for output (`f77src/ecosys_core/grosub.f:9547-9572`), and the legume litter chemistry at initialization (`f77src/ecosys_core/startq.f:109`).

**What "rapid to slow" means in the code.** `INTYP` indexes one array, `FXRN(6)` = 0.25, 0.125, 0.0625, 0.225, 0.075, 0.025 h-1 (`f77src/ecosys_core/grosub.f:154`), the rate constant for C, N, P exchange between host and bacteria (`f77src/ecosys_core/grosub.f:4680`, `f77src/ecosys_core/grosub.f:6539`). Nothing else about the bacteria depends on which value 1 to 3 or 4 to 6 is chosen: the fixation yield, specific respiration, decomposition rate and recycling fractions are the same hard-coded constants for all six. Choosing a "slower" symbiosis therefore throttles how fast host carbon reaches the bacteria and fixed N reaches the host.

## Root nodules, hour by hour (INTYP 1 to 3)

The loop runs over soil layers `L=NU..NIX` (`f77src/ecosys_core/grosub.f:6231`) and acts only where the layer has root C, `WTRTD(1,L) > ZEROL` (`f77src/ecosys_core/grosub.f:6232`).

| Step | Expression | Citation |
|---|---|---|
| Infection | if the layer has no nodule mass, seed it with `WTNDI*AREA` gC (`WTNDI=1.0E-03` g C m-2), N and P at the plant-type ratios `CNND`, `CPND`; there is no soil-N or carbon condition | `f77src/ecosys_core/grosub.f:6236-6243`, `f77src/ecosys_core/grosub.f:130` |
| Nonstructural status | concentrations `CCPOLN = CPOOLN/WTNDL` and likewise N, P; product-inhibition factors `CCC`, `CNC`, `CPC` with `CNKI`, `CPKI` | `f77src/ecosys_core/grosub.f:6256-6276` |
| Structural N, P status | `FCNPF = min(1, sqrt(WTNDLN/(WTNDL*CNND)), sqrt(WTNDLP/(WTNDL*CPND)))` | `f77src/ecosys_core/grosub.f:6279-6284` |
| Respiration, O2 unlimited | `RCNDLM = min(CPOOLN, VMXO*WTNDL)*FCNPF*TFN4*WFNGR(1,L)`, `VMXO=0.125` g g-1 h-1; root-zone temperature `TFN4` and root water function (`WFNGR`) | `f77src/ecosys_core/grosub.f:6298-6299`, `f77src/ecosys_core/grosub.f:128` |
| O2 limitation | `RCNDL = RCNDLM*WFR(1,L)`, the root O2 constraint from `UPTAKE` | `f77src/ecosys_core/grosub.f:6307` |
| Maintenance | `RMNDL = RMPLT*TFN6(L)*WTNDLN*SPNDLI`, `SPNDLI = CCPOLN/(CCPOLN+SPNDLK)`, `SPNDLK=0.01` | `f77src/ecosys_core/grosub.f:6285`, `f77src/ecosys_core/grosub.f:6317` |
| Surplus or deficit | `RGNDL = max(0, RCNDL-RMNDL)` drives growth and fixation; `RSNDL = max(0, RMNDL-RCNDL)` drives senescence | `f77src/ecosys_core/grosub.f:6327-6331` |
| N2 fixation | `RGN2P = max(0, WTNDL*CNND - WTNDLN)/EN2F` is the respiration needed to bring the bacteria up to their N:C; `RGN2F = RGNDL*RGN2P/(RGNDL+RGN2P)`; fixed N `RUPNF = RGN2F*EN2F`, `EN2F=0.20` g N g-1 C | `f77src/ecosys_core/grosub.f:6345-6353`, `f77src/ecosys_core/grosub.f:128` |
| Decomposition | `SPNDX = SPNDL*sqrt(TFN4*WFNGR)`, `SPNDL=5.0E-04` h-1; loss `RXNDLC = SPNDX*WTNDL`; to litter `(1-RCCC)`, N and P also `(1-RCCN)`, `(1-RCCP)`; the rest recycled to the nonstructural pools | `f77src/ecosys_core/grosub.f:6370-6382`, `f77src/ecosys_core/grosub.f:129` |
| Growth | `CGNDL = min(CPOOLN - min(RMNDL,RCNDL) - RGN2F + RCNDLC, (RGNDL-RGN2F)/(1-DMND))`; new mass `GRNDG = CGNDL*DMND`; N and P built `min(pool, GRNDG*CNND)*CZPOLN/(CZPOLN+CZKM)` and the P analog with `CPKM` | `f77src/ecosys_core/grosub.f:6403-6410`, `f77src/ecosys_core/grosub.f:130` |
| Senescence | if `RSNDL>0`, `RXNSNC = RSNDL/RCCC` of structure senesces so that its recycled part covers the deficit; litter and recycling fractions as for decomposition | `f77src/ecosys_core/grosub.f:6421-6441` |
| Respiration charged | `RCO2T = min(RMNDL,RCNDL) + RGNDG + RCNSNC` to the root respiration of layer `L` | `f77src/ecosys_core/grosub.f:6456-6459` |
| Litterfall | decomposition and senescence litter to fine-root litter (`CFOPC(4,*)`, non-woody complex) of layer `L` | `f77src/ecosys_core/grosub.f:6468-6475` |
| Pool updates | `CPOOLN -= min(RMNDL,RCNDL) + RGN2F + CGNDL - RCNDLC`; `ZPOOLN += RUPNF + recycled N - ZADDN`; structure `WTNDL += GRNDG - RXNDLC - RXNSNC` | `f77src/ecosys_core/grosub.f:6489-6505` |
| Host exchange | see below | `f77src/ecosys_core/grosub.f:6531-6565` |

The remobilization coefficients for bacteria are `RCCC = RCCZN + CCC*RCCYN`, `RCCN = CNC*RCCXN`, `RCCP = CPC*RCCQN` (`f77src/ecosys_core/grosub.f:6370-6372`), with `RCCZN=0.167`, `RCCYN=0.833`, `RCCXN=RCCQN=0.833` (`f77src/ecosys_core/grosub.f:132`).

## Host exchange: where root carbon allocation primes fixation

When root nonstructural C and root mass are present (`f77src/ecosys_core/grosub.f:6531-6532`), the nodule pool exchanges with the root pool of the same layer:

- the bacteria:root mass ratio `CCNDLR = WTNDL/WTRTD(1,L)` (`f77src/ecosys_core/grosub.f:6533`);
- the effective nodule mass `WTNDL1 = min(WTRTD, max(WTNDI*AREA, WTNDL))` (`f77src/ecosys_core/grosub.f:6535-6536`);
- the rate `FXRNX = FXRN(INTYP)/(1 + CCNDLR/CCNGR)`, `CCNGR=0.25`, so the exchange slows as nodules become large relative to roots (`f77src/ecosys_core/grosub.f:6539`, `f77src/ecosys_core/grosub.f:129`);
- C moves down the concentration gradient, `XFRC = FXRNX*(CPOOLR*WTNDL1 - CPOOLN*WTRTD1)/(WTRTD1+WTNDL1)` (`f77src/ecosys_core/grosub.f:6541-6545`);
- N and P move down the gradient of their ratio to nonstructural C, `ZPOOLD = (ZPOOLR*CPOOLN - ZPOOLN*CPOOLR)/(CPOOLR+CPOOLN)` (`f77src/ecosys_core/grosub.f:6546-6558`).

The chain that links root carbon to fixation is therefore: shoot nonstructural C reaches the root pool `CPOOLR(1,L)` through the shoot-root exchange set by `PTSHT` (`f77src/ecosys_core/grosub.f:6846-6861`); nodule nonstructural C `CPOOLN` is filled from `CPOOLR` at rate `FXRN(INTYP)`; nodule respiration is limited by `CPOOLN` (`f77src/ecosys_core/grosub.f:6298`); fixation is the part of surplus respiration claimed by the bacteria's own N deficit (`f77src/ecosys_core/grosub.f:6345-6348`). Fixation is demand-driven at the bacterial scale: when the host draws nonstructural N out of the nodule (the N gradient above), `CZPOLN` falls, less N is built into structure (`f77src/ecosys_core/grosub.f:6407-6408`), the structural N deficit `RGN2P` opens, and fixation resumes. A high root N status suppresses fixation only through this gradient; there is no explicit soil-mineral-N inhibition term in the nodule code.

## Carbon cost of fixed nitrogen

Every gram of N fixed costs `1/EN2F = 5` g C of respiration (`RGN2F = RUPNF/EN2F`, `f77src/ecosys_core/grosub.f:6352`), charged in `RCO2T` through `RGNDG = RGN2F + CGNDL*(1-DMND)` (`f77src/ecosys_core/grosub.f:6406`, `f77src/ecosys_core/grosub.f:6456`). On top of that the bacteria pay maintenance on their N (`RMPLT`), growth respiration at yield `DMND` (the plant-type nodule growth yield, record 14), and lose mass to decomposition at `SPNDL`. The full cost of a unit of fixed N is not a single parameter; it is this budget.

## Canopy cyanobacteria (INTYP 4 to 6)

The canopy pathway (`f77src/ecosys_core/grosub.f:4374-4716`) is a line-for-line copy of the root pathway with these differences:

| Aspect | Canopy | Root | Citations |
|---|---|---|---|
| Location | per branch `NB` | per soil layer `L` | `f77src/ecosys_core/grosub.f:4383`, `f77src/ecosys_core/grosub.f:6236` |
| Temperature | canopy `TFN3` for respiration and decomposition, `TFN5` for maintenance | root-zone `TFN4`, `TFN6(L)` | `f77src/ecosys_core/grosub.f:4445-4446`, `f77src/ecosys_core/grosub.f:4458`, `f77src/ecosys_core/grosub.f:4511` |
| Water | canopy water function `WFNG = exp(0.05 or 0.10 * PSILT)` | root `WFNGR(1,L)` | `f77src/ecosys_core/grosub.f:435-439`, `f77src/ecosys_core/grosub.f:4446` |
| O2 limitation | none (`RCNDL` is used directly) | `WFR(1,L)` | `f77src/ecosys_core/grosub.f:4445`, `f77src/ecosys_core/grosub.f:6307` |
| Host pool | branch `CPOOL(NB)`, `ZPOOL`, `PPOOL`; mass `WTLSB(NB)` (leaf plus petiole) | root `CPOOLR(1,L)`; mass `WTRTD(1,L)` | `f77src/ecosys_core/grosub.f:4672-4698` |
| Exchange saturation | `CCNGB=6.0E-04` | `CCNGR=0.25` | `f77src/ecosys_core/grosub.f:4680`, `f77src/ecosys_core/grosub.f:129` |
| Respiration charged to | canopy totals `TCO2T`, `TCO2A`, `CNET`, `RECO`, `TRAU` | root respiration `RCO2A(1,L)` | `f77src/ecosys_core/grosub.f:4594-4599` |
| Litter | surface (`L=0`) foliar litter `CFOPC(1,*)` | soil layer fine-root litter `CFOPC(4,*)` | `f77src/ecosys_core/grosub.f:4608-4615` |
| Fixed N total | `UPNFC` | `UPNF` | `f77src/ecosys_core/grosub.f:4490-4491`, `f77src/ecosys_core/grosub.f:6352-6353` |

`CCNGB` is about 400 times smaller than `CCNGR`, so canopy exchange is throttled much more strongly by the bacteria:host mass ratio than root-nodule exchange.

## Where fixed nitrogen goes and how it is reported

- Root-nodule fixation `UPNF` enters the plant's net soil-plant N exchange `HZUPTK` (`f77src/ecosys_core/grosub.f:9585-9586`) and the cumulative fixation `TZUPFX` (`f77src/ecosys_core/grosub.f:9593`). `UPNF` is reset each hour in `UPTAKE` (`f77src/ecosys_core/uptake.f:91`) and is the hourly output `N2_FIXN` (see [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md)).
- Canopy fixation `UPNFC` is a local array of `GROSUB` (`f77src/ecosys_core/grosub.f:39`), zeroed at each call (`f77src/ecosys_core/grosub.f:220`); it reaches only `TZUPFX` (`f77src/ecosys_core/grosub.f:9593`), so it appears in the daily column `TL_N_FIXED` (see [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md)) but not in the hourly `N2_FIXN`.
- Nodule stocks reported as `NDL_C`, `NDL_N`, `NDL_P` are `WTND`, `WTNDN`, `WTNDP`: structural plus nonstructural, summed over layers for `INTYP` 1 to 3 and over branches for 4 to 6 (`f77src/ecosys_core/grosub.f:9547-9572`).
- The plant N balance subtracts `TZUPFX` as an input (`f77src/ecosys_core/grosub.f:10224-10227`).

## Nodule fate at disturbance and death

When a primary root axis withdraws from its deepest layer, the share `FRTN` of that layer's nodule structural and nonstructural C, N, P moves to the layer above (`f77src/ecosys_core/grosub.f:6010-6031`). Harvest and tillage send `(1-XHVST)` of nodule mass and nonstructural pools to fine-root and nonstructural litter (`f77src/ecosys_core/grosub.f:8261-8279`, `f77src/ecosys_core/grosub.f:8665-8683`). When the root system dies all nodules go to litter (`f77src/ecosys_core/grosub.f:9157-9172`). Canopy bacteria go to foliar litter with their branch (`f77src/ecosys_core/grosub.f:8802-8806`, `f77src/ecosys_core/grosub.f:9222-9226`).

## Hard-coded constants

| Name | Value | Citation | Controls |
|---|---|---|---|
| `FXRN(1..6)` | 0.25, 0.125, 0.0625, 0.225, 0.075, 0.025 h-1 | `f77src/ecosys_core/grosub.f:154` | host-bacteria exchange rate, indexed by `INTYP` |
| `EN2F` | 0.20 g N g-1 C | `f77src/ecosys_core/grosub.f:128` | N fixed per C respired for fixation (5 g C per g N) |
| `VMXO` | 0.125 g g-1 h-1 | `f77src/ecosys_core/grosub.f:128` | maximum specific respiration of the bacteria |
| `SPNDLK` | 0.01 | `f77src/ecosys_core/grosub.f:128` | nonstructural C concentration at half maintenance |
| `SPNDL` | 5.0E-04 h-1 | `f77src/ecosys_core/grosub.f:129` | specific decomposition rate of bacteria |
| `CCNGR`, `CCNGB` | 0.25, 6.0E-04 | `f77src/ecosys_core/grosub.f:129` | bacteria:host ratio at which exchange halves (root, canopy) |
| `WTNDI` | 1.0E-03 g C m-2 | `f77src/ecosys_core/grosub.f:130` | inoculum at infection, and floor of the effective nodule mass in the exchange |
| `CZKM`, `CPKM` | 2.5E-03, 2.5E-04 g g-1 | `f77src/ecosys_core/grosub.f:130` | Km of nonstructural N, P incorporation into bacteria |
| `RCCZN`, `RCCYN`, `RCCXN`, `RCCQN` | 0.167, 0.833, 0.833, 0.833 | `f77src/ecosys_core/grosub.f:132` | C, N, P recycled from senescing and decomposing bacteria |
| `RMPLT` | 0.010 g C g-1 N h-1 | `f77src/ecosys_core/grosub.f:77` | maintenance per unit bacterial N |

## Plant-type fields that move fixation

| Field (record) | Effect | Citation |
|---|---|---|
| `INTYP` (1) | selects pathway; indexes `FXRN` | `f77src/ecosys_core/grosub.f:4374`, `f77src/ecosys_core/grosub.f:6230`, `f77src/ecosys_core/grosub.f:6539` |
| `CNND`, `CPND` (15, 16) | bacterial N:C and P:C: the inoculum composition, the N deficit that sets fixation demand `RGN2P`, the `FCNPF` activity constraint, the N and P built per unit growth | `f77src/ecosys_core/grosub.f:6240-6242`, `f77src/ecosys_core/grosub.f:6279-6281`, `f77src/ecosys_core/grosub.f:6345`, `f77src/ecosys_core/grosub.f:6407-6410` |
| `DMND` (14) | bacterial growth yield; growth respiration `CGNDL*(1-DMND)` | `f77src/ecosys_core/grosub.f:6403-6406` |
| `PTSHT` (9) | carbon supply from shoot to the root pool that feeds root nodules | `f77src/ecosys_core/grosub.f:6846-6861` |
| `DMRT`, `CNRT`, `CPRT`, `RRAD1M`, `RRAD2M`, `PORT`, `RTFQ` | root mass and its distribution over layers, which sets where nodules can infect (`WTRTD>ZEROL`) and the size of the host pool | [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md) |

## Source surprises

- `INTYP` values within a group differ only in `FXRN`; the comment "rapid to slow" (`f77src/ecosys_core/grosub.f:4372`) describes the exchange rate, not a fixation rate.
- Infection is unconditional: any layer with root mass and no nodules is reseeded with `WTNDI*AREA` every hour (`f77src/ecosys_core/grosub.f:6236-6243`), so nodules cannot be lost permanently from a rooted layer.
- The harvest, tillage and death blocks test `INTYP.NE.0` (`f77src/ecosys_core/grosub.f:8261`, `f77src/ecosys_core/grosub.f:8665`, `f77src/ecosys_core/grosub.f:9157`), so they also process the root-nodule arrays of canopy fixers; those arrays are never grown for `INTYP` 4 to 6, so this moves zeros.
- The comment block names `CCNKR` and `RDNDLX` (`f77src/ecosys_core/grosub.f:6362-6363`), but neither is assigned anywhere in `grosub.f` at this commit; `RDNDLX` appears only in commented-out debug writes (`f77src/ecosys_core/grosub.f:6509`).
