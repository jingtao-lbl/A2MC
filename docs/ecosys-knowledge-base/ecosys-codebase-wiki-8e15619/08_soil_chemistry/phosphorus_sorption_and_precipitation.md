**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Hourly phosphate chemistry in `SOLUTE` (`solute.f`): band and non-band zones, precipitation and dissolution of five phosphate minerals, anion exchange on R-OH sites, H2PO4/HPO4 speciation, the surface-litter variant and the fertilizer-band geometry
**Last verified:** 2026-11-27

# Phosphorus sorption and precipitation

Phosphate is the one element whose full inorganic chemistry runs with or without the salt option: the comment at the start of the reduced branch calls it "a subset of the equilibria reactions ... mostly those for phosphorus and co-reactants" (`f77src/ecosys_core/solute.f:2649-2651`). Organic P, mineralization and immobilization are in [07_soil_biology](../07_soil_biology/index.md); the initial split of the soil-file `CPO4` between solution and sorbed P is in [initial_soil_chemistry.md](initial_soil_chemistry.md).

## Pools and zones

Each soil layer has a non-band zone and a fertilizer-band zone for phosphate, holding the fractions `VLPO4` and `VLPOB` of the layer (`f77src/ecosys_core/solute.f:116`, `f77src/ecosys_core/solute.f:123-124`). Every phosphate pool exists twice, once per zone.

| Pool | Non-band, band | Units in the state | Concentration used by `SOLUTE` | Citation |
|---|---|---|---|---|
| solution H2PO4-, HPO4-- | `H2PO4`, `H1PO4`; `H2POB`, `H1POB` | g P | mass / (31 x zone water volume), plus this hour's mineralization `XH2PS`, `XH1PS` minus root uptake `TUPH2P`, `TUPH1P` | `solute.f:333-338`, `solute.f:368-373` |
| solution PO4---, H3PO4 and the Fe, Ca, Mg phosphate pairs (salt option only) | `H0PO4`, `H3PO4`, `ZFE1P`, `ZFE2P`, `ZCA0P`, `ZCA1P`, `ZCA2P`, `ZMG1P` and band forms | mol | mass / zone water volume | `solute.f:530-567` |
| sorption sites R-O-, R-OH, R-OH2+ | `XOH0`, `XOH1`, `XOH2`; `XOH0B`, `XOH1B`, `XOH2B` | mol | / zone soil mass `BKVLPO`, `BKVLPB` | `solute.f:339-341`, `solute.f:374-376` |
| adsorbed R-HPO4, R-H2PO4 | `XH1P`, `XH2P`; `XH1PB`, `XH2PB` | mol | / zone soil mass | `solute.f:342-343`, `solute.f:377-378` |
| AlPO4, FePO4, CaHPO4, hydroxyapatite, Ca(H2PO4)2 | `PALPO`, `PFEPO`, `PCAPD`, `PCAPH`, `PCAPM`; `PALPB`, `PFEPB`, `PCPDB`, `PCPHB`, `PCPMB` | mol of mineral | / zone soil mass | `solute.f:344-348`, `solute.f:379-383` |

The precipitate pools count moles of mineral, not moles of P: hydroxyapatite removes three H2PO4 and monocalcium phosphate two per unit of rate (`f77src/ecosys_core/solute.f:3067-3068`) while the pool changes by one (`f77src/ecosys_core/solute.f:3119-3120`), and the soil-file apatite is divided by 93, three times the atomic mass of P (`f77src/ecosys_core/readi.f:570`). The soil file has no Ca(H2PO4)2 row; `PCAPM` starts at 0 (`f77src/ecosys_core/starte.f:1906`), and the comment says superphosphate and rock phosphate fertilizers are represented as monocalcium phosphate and hydroxyapatite (`f77src/ecosys_core/solute.f:223-227`). The mineralization and immobilization totals come from `NITRO` (`XH2PS=-TRIPO`, `XH1PS=-TRIP1`, `f77src/ecosys_core/nitro.f:3523-3524`).

## Precipitation and dissolution without the salt option

Al3+ and Fe3+ are the soil-file `CAL` and `CFE` capped at the hydroxide solubility at the layer pH; Ca2+ is the soil-file `CCA` capped at calcite solubility at the current dissolved CO2 (`f77src/ecosys_core/solute.f:2672-2696`). For each mineral the code computes the H2PO4 concentration in equilibrium with those fixed ions and moves `TPD` (2.5E-03, `f77src/ecosys_core/solute.f:88`) of the difference per hour, never dissolving more than the mineral present.

| Mineral | Equilibrium H2PO4 | Rate, non-band | Citation |
|---|---|---|---|
| AlPO4 (variscite) | `CH2PA=SYA0P2/(Al*OH**2)` | `max(-PALPO1, TPD*(H2PO4-CH2PA))` | `solute.f:2708-2709` |
| FePO4 (strengite) | `CH2PF=SYF0P2/(Fe*OH**2)` | `max(-PFEPO1, TPD*(H2PO4-CH2PF))` | `solute.f:2721-2722` |
| CaHPO4 (dicalcium phosphate) | `CH2PD=SYCAD2/(Ca*OH)` | `max(-PCAPD1, TPD*(H2PO4-CH2PD))` | `solute.f:2734-2735` |
| hydroxyapatite | `CH2PH=(SYCAH2/(Ca**5*OH**7))**0.333` | `max(-PCAPH1, TPD*(H2PO4-CH2PH))` | `solute.f:2743-2744` |
| Ca(H2PO4)2 (monocalcium phosphate) | `CH2PM=sqrt(SPCAM/Ca)` | `max(-PCAPM1*SPPO4, TPD*(H2PO4-CH2PM))`, so at most `SPPO4=5.0E-02` of the pool dissolves per hour | `solute.f:2757-2758`, `solute.f:102` |

The band zone repeats the five reactions with the band H2PO4 and band pools (`f77src/ecosys_core/solute.f:2849-2894`). A positive rate is precipitation. The solution H2PO4 change is `RH2P-RXH2P-RYH2P-RPALPX-RPFEPX-RPCADX-2*RPCAMX-3*RPCAHX` (`f77src/ecosys_core/solute.f:3067-3068`). The derived constants `SYA0P2`, `SYF0P2`, `SYCAD2`, `SYCAH2` and their reactions are on [equilibrium_constants.md](equilibrium_constants.md). Because Al, Fe and Ca are read from the soil file every hour in this branch, the mineral that controls H2PO4 at a given pH is decided by those three soil-file rows and the pH, and does not change as Al, Fe or Ca would be consumed.

## Precipitation and dissolution with the salt option

The same five minerals are solved against activities, and the Al, Fe and phosphate species are those currently most abundant (`f77src/ecosys_core/solute.f:701-711`):

- **AlPO4 and FePO4.** `PX` is the most active of Al3+, AlOH2+, Al(OH)2+, Al(OH)3 and Al(OH)4- (or the Fe equivalents), and `PY` the more active of HPO4-- and H2PO4-; each of the ten combinations has its own derived constant and H+ stoichiometry (`f77src/ecosys_core/solute.f:963-1023`, `f77src/ecosys_core/solute.f:1078-1138`).
- **CaHPO4 and hydroxyapatite.** Ca2+ with whichever of HPO4-- and H2PO4- is more active (`f77src/ecosys_core/solute.f:1191-1202`, `f77src/ecosys_core/solute.f:1225-1236`).
- **Ca(H2PO4)2.** Ca2+ with H2PO4- (`f77src/ecosys_core/solute.f:1268-1275`).

For the two-ion reactions the rate is `TPDX*(S0-sqrt(S0**2-4*(P1*P2-SPX)))`, where `S0=P1+P2` and `SPX` is the equilibrium product (`f77src/ecosys_core/solute.f:1038-1041`); the square-root term is twice the amount that would bring the ion product to `SPX`, so each hour moves `2*TPDX`, 0.5 %, of the way. Apatite uses the linear form `TPDX*(P2-SPX)` with `SPX=(SP*H**NR1/Ca**5)**0.333` (`f77src/ecosys_core/solute.f:1242-1243`). The band zone repeats all five (`f77src/ecosys_core/solute.f:1308-1622`). These rates also enter the Al, Fe, H+ and Ca balances (`f77src/ecosys_core/solute.f:2112-2135`), so with the salt option phosphate precipitation consumes Al, Fe and Ca, which it does not in the reduced branch.

## Anion exchange on R-OH sites

The sorbing surface has three site states, R-OH2+, R-OH and R-O-, and two adsorbed forms, R-H2PO4 and R-HPO4. Every exchange rate is multiplied by `VOLWBK=min(1, BKVL/VOLWM)` (`f77src/ecosys_core/solute.f:1637-1641`, `f77src/ecosys_core/solute.f:2772-2776`) and runs only when the layer has anion exchange capacity (`f77src/ecosys_core/solute.f:1642-1643`, `f77src/ecosys_core/solute.f:2777`).

| Reaction | Constant | Without salt | With salt |
|---|---|---|---|
| R-OH + H+ = R-OH2+ | `SXOH2` | not computed | `RXOH2=TADAX*(XOH11*H-SXOH2*XOH21)/(XOH11+SXOH2)*VOLWBK` (`solute.f:1644`) |
| R-O- + H+ = R-OH | `SXOH1` | not computed | `RXOH1` (`solute.f:1645`) |
| R-OH2+ + H2PO4- = R-H2PO4 | `SPH2P=SXH2P*DPH2O` | `RXH2P=TADA*(XOH21*H2PO4-SPH2P*XH2P1)/(XOH21+SPH2P)*VOLWBK` (`solute.f:2786-2787`) | same with activities (`solute.f:1654-1655`) |
| R-OH + H2PO4- = R-H2PO4 + OH- | `SXH2P` | `RYH2P` (`solute.f:2788`) | same with activities (`solute.f:1656`) |
| R-OH + HPO4-- = R-HPO4 | `SPH1P=SXH1P*DPH2O/DPH2P` | `RXH1P` (`solute.f:2797-2798`) | same with activities (`solute.f:1665-1666`) |

`TADA=TADAX=5.0E-02` (`f77src/ecosys_core/solute.f:88`), so each hour moves 5 % of the linearized distance to equilibrium, scaled down further where the layer holds more water than soil mass. Without the salt option the site pools change only by phosphate binding, `RXH1=-RYH2P-RXH1P` and `RXH2=-RXH2P` (`f77src/ecosys_core/solute.f:3072-3075`): the split of free sites among R-OH2+, R-OH and R-O- set by `STARTE` at the layer pH is never re-protonated. With the salt option the site balances also carry the protonation terms (`f77src/ecosys_core/solute.f:2182-2186`). The capacity `XAEC` is fixed after `STARTE` except where `REDIST` moves soil material ([index.md](index.md)).

## H2PO4/HPO4 speciation and phosphate ion pairs

Without the salt option one reaction, H2PO4- = H+ + HPO4--, is solved in quadratic form with `TSL=0.5` (`f77src/ecosys_core/solute.f:2824-2827`), which, because the quadratic gives twice the equilibrium shift, completes it within the hour. With the salt option the three acid steps are linearized with `TSLX` (`f77src/ecosys_core/solute.f:1967-1981`) and six phosphate ion pairs are added: FeHPO4, FeH2PO4, CaPO4, CaHPO4, CaH2PO4, MgHPO4 (`f77src/ecosys_core/solute.f:1985-2017`).

## Output fluxes

The hourly totals become masses for `REDIST`: solution phosphate times the zone water volume and then 31, to g P (`f77src/ecosys_core/solute.f:3102-3105`, `f77src/ecosys_core/solute.f:3570-3573`); sites, adsorbed P and precipitates times the zone water volume, in mol (`f77src/ecosys_core/solute.f:3108-3125`). With the salt option the per-iteration totals are converted after the loop (`f77src/ecosys_core/solute.f:2554-2609`). `REDIST` adds them to the state, for example `H2PO4` (`f77src/ecosys_core/redist.f:4659-4660`), `XH2P` (`f77src/ecosys_core/redist.f:4690`) and `PALPO` (`f77src/ecosys_core/redist.f:4709`).

## Surface litter

The litter layer 0 always runs a reduced form, independent of the salt option (`f77src/ecosys_core/solute.f:3684-3808`):

- Al3+ and Fe3+ are at hydroxide solubility at the litter pH `PH(0)`, and Ca2+ at calcite solubility at the litter CO2, capped at `CCAMX=10` (`f77src/ecosys_core/solute.f:3729-3735`). No litter Al, Fe or Ca input is read.
- Each of the five minerals follows the reduced-branch rate, and its precipitation is also capped by an amount proportional to litter carbon: `4.0E-08*ORGC(0)` for AlPO4, `2.0E-06*ORGC(0)` for FePO4, `5.0E-05*ORGC(0)` for CaHPO4, apatite and Ca(H2PO4)2 (`f77src/ecosys_core/solute.f:3743-3785`).
- There is no anion exchange in the litter; the comment says "NOT CALCULATED" (`f77src/ecosys_core/solute.f:3794-3797`).
- H2PO4/HPO4 is speciated as in the reduced branch (`f77src/ecosys_core/solute.f:3805-3808`), and the fluxes are converted with the litter water volume (`f77src/ecosys_core/solute.f:3908-3929`).

## Phosphate fertilizer band

When banded phosphate is flagged (`IFPOB=1` with a row width `ROWP>0`), the band occupies layers from the surface down to the band depth `DPPO4` (`f77src/ecosys_core/solute.f:3323-3324`). Its width grows by `0.5*sqrt(POSGL)*TORT`, from the H2PO4 diffusivity and tortuosity, up to the row width (`f77src/ecosys_core/solute.f:3333-3334`); its depth moves with the net vertical water flow plus the same diffusive term (`f77src/ecosys_core/solute.f:3145`, `f77src/ecosys_core/solute.f:3341-3354`). The band fraction is `VLPOB=min(0.999, WDPOB/ROWP*DPPOB/DLYR)` (`f77src/ecosys_core/solute.f:3363-3371`). When the band grows, the fractional loss of non-band volume `FVLPO4` moves that share of the non-band pools into the band: every phosphate solute, site and precipitate with the salt option (`f77src/ecosys_core/solute.f:3379-3439`); without it, H1PO4, H2PO4, R-OH, R-OH2, R-H2PO4 and the precipitates, but not R-O- or R-HPO4 (`f77src/ecosys_core/solute.f:3440-3470`). When the band no longer exists, its pools are merged into the non-band zone (`f77src/ecosys_core/solute.f:3472-3519`).

## Implications for calibration

1. Without the salt option the soil-file `PH`, `CAL`, `CFE` and `CCA` set the phosphate solubility for the whole run; `AEC` and the initial `CPO4` set the sorbing pool once. These are the soil-file levers on solution P.
2. Precipitation and sorption are slow by construction (0.25 % and 5 % of the disequilibrium per hour), so a perturbed P input relaxes over weeks to months of simulated time, not at once.
3. The litter P minerals have their own carbon-proportional caps and no sorption; litter P is not controlled by any soil-file chemistry row except the header litter pH.
