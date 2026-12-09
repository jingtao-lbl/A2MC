**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Every hard-coded constant of the soil chemistry in `solute.f` and `starte.f`: solubility products, dissociation and exchange constants, the derived constants built from them, gas solubility coefficients, rate factors, caps and fertilizer constants; how far each reaction moves per hour
**Last verified:** 2026-11-27

# Equilibrium constants

None of these values is read from an input file; all are Fortran `PARAMETER` or `DATA` statements, so changing one means changing the model source (the `model-evolution` workflow), not a calibration input. The base constants have the same values in both files: `f77src/ecosys_core/solute.f:47-83` and `f77src/ecosys_core/starte.f:30-65` differ only in line wrapping. None depends on temperature.

**Units.** Concentrations are mol m-3 of water, so each constant is its mol L-1 value times 1000 raised to the number of concentrations in the numerator minus the number in the denominator. Three checks: `DPN4=5.7E-07` is 5.7E-10 mol L-1, `DPCO2=4.2E-04` is 4.2E-07 mol L-1 and `DPH2P=6.3E-05` is 6.3E-08 mol L-1. H+ is `10**(-(pH-3))` (`f77src/ecosys_core/solute.f:619`).

## Solubility products

Reaction direction is dissolution; the citation is the PARAMETER line, then the first place the constant is used directly.

| Name | Value | Mineral and product | Used at |
|---|---|---|---|
| `SPALO` | 6.5E-22 | Al(OH)3 = Al3+ + 3OH- | `solute.f:47`; `solute.f:2675` |
| `SPFEO` | 6.5E-27 | Fe(OH)3 = Fe3+ + 3OH- | `solute.f:47`; `solute.f:2680` |
| `SPCAC` | 3.8E-03 | CaCO3 = Ca2+ + CO3-- | `solute.f:48`; `solute.f:913`, `solute.f:2693` |
| `SPCAS` | 1.4E+01 | CaSO4 = Ca2+ + SO4-- | `solute.f:48`; `solute.f:947` |
| `SPALP` | 1.0E-15 | AlPO4 = Al3+ + PO4--- | `solute.f:48`; through the derived constants only |
| `SPFEP` | 1.0E-20 | FePO4 = Fe3+ + PO4--- | `solute.f:48`; derived only |
| `SPCAM` | 7.0E+07 | Ca(H2PO4)2 = Ca2+ + 2H2PO4- | `solute.f:49`; `solute.f:1272`, `solute.f:2757` |
| `SPCAD` | 1.0E-01 | CaHPO4 = Ca2+ + HPO4-- | `solute.f:49`; `solute.f:1197` |
| `SPCAH` | 2.3E-31 | Ca5(PO4)3OH = 5Ca2+ + 3PO4--- + OH- | `solute.f:49`; derived only |

## Sorption-site constants

| Name | Value | Equilibrium the code drives to | Used at |
|---|---|---|---|
| `SXOH2` | 4.5E-05 | R-OH2+ = R-OH + H+: `[R-OH][H+] = SXOH2 [R-OH2+]` | `solute.f:49`; `solute.f:1644` |
| `SXOH1` | 1.1E-06 | R-OH = R-O- + H+: `[R-O-][H+] = SXOH1 [R-OH]` | `solute.f:50`; `solute.f:1645` |
| `SXH2P` | 2.0E+07 | R-H2PO4 + OH- = R-OH + H2PO4-: `[R-OH][H2PO4-] = SXH2P [R-H2PO4][OH-]` | `solute.f:50`; `solute.f:1656`, `solute.f:2788` |
| `SPH2P=SXH2P*DPH2O` | 0.13 | R-H2PO4 = R-OH2+ + H2PO4-: `[R-OH2+][H2PO4-] = SPH2P [R-H2PO4]` | `solute.f:1654-1655`, `solute.f:2786-2787` |
| `SXH1P` | 2.0E+07 | in `SOLUTE` enters only through `SPH1P`; `STARTE` also uses it to split adsorbed P between R-H2PO4 and R-HPO4 | `solute.f:50`; `starte.f:305` |
| `SPH1P=SXH1P*DPH2O/DPH2P` | 2.06E+03 | `[R-OH][HPO4--] = SPH1P [R-HPO4]` | `solute.f:1665-1666`, `solute.f:2797-2798` |

The values of `SPH2P` and `SPH1P` are computed from the PARAMETERs above (2.0E+07 x 6.5E-09, and that divided by 6.3E-05).

## Dissociation constants of solution species

Each is the dissociation of the complex on the left; the code drives `[products] = DP*[complex]`. Constants are at `f77src/ecosys_core/solute.f:51-59`, the reactions at `f77src/ecosys_core/solute.f:1819-2080` (salt option) and, for the two used without it, `f77src/ecosys_core/solute.f:2824-2827` and `f77src/ecosys_core/solute.f:3035`.

| Name | Value | Dissociation | Name | Value | Dissociation |
|---|---|---|---|---|---|
| `DPH2O` | 6.5E-09 | H2O = H+ + OH- | `DPCAO` | 12.5 | CaOH+ = Ca2+ + OH- |
| `DPCO2` | 4.2E-04 | CO2 + H2O = H+ + HCO3- | `DPCAC` | 4.2E-02 | CaCO3(aq) = Ca2+ + CO3-- |
| `DPHCO` | 5.6E-08 | HCO3- = H+ + CO3-- | `DPCAH` | 13.5 | CaHCO3+ = Ca2+ + HCO3- |
| `DPN4` | 5.7E-07 | NH4+ = NH3 + H+ | `DPCAS` | 1.2 | CaSO4(aq) = Ca2+ + SO4-- |
| `DPAL1` | 4.6E-07 | AlOH++ = Al3+ + OH- | `DPMGO` | 0.7 | MgOH+ = Mg2+ + OH- |
| `DPAL2` | 7.3E-07 | Al(OH)2+ = AlOH++ + OH- | `DPMGC` | 0.3 | MgCO3(aq) = Mg2+ + CO3-- |
| `DPAL3` | 1.8E-05 | Al(OH)3(aq) = Al(OH)2+ + OH- | `DPMGH` | 67.0 | MgHCO3+ = Mg2+ + HCO3- |
| `DPAL4` | 1.2E-05 | Al(OH)4- = Al(OH)3(aq) + OH- | `DPMGS` | 2.1 | MgSO4(aq) = Mg2+ + SO4-- |
| `DPALS` | 0.16 | AlSO4+ = Al3+ + SO4-- | `DPNAC` | 0.45 | NaCO3- = Na+ + CO3-- |
| `DPFE1` | 4.6E-07 | FeOH++ = Fe3+ + OH- | `DPNAS` | 3.3E+02 | NaSO4- = Na+ + SO4-- |
| `DPFE2` | 7.3E-07 | Fe(OH)2+ = FeOH++ + OH- | `DPKAS` | 5.0E+01 | KSO4- = K+ + SO4-- |
| `DPFE3` | 1.8E-05 | Fe(OH)3(aq) = Fe(OH)2+ + OH- | `DPH1P` | 4.5E-10 | HPO4-- = H+ + PO4--- |
| `DPFE4` | 1.2E-05 | Fe(OH)4- = Fe(OH)3(aq) + OH- | `DPH2P` | 6.3E-05 | H2PO4- = H+ + HPO4-- |
| `DPFES` | 7.1E-02 | FeSO4+ = Fe3+ + SO4-- | `DPH3P` | 7.1 | H3PO4 = H+ + H2PO4- |
| `DPF1P` | 4.5E-02 | FeHPO4+ = Fe3+ + HPO4-- | `DPC0P` | 3.5E-04 | CaPO4- = Ca2+ + PO4--- |
| `DPF2P` | 3.7E-03 | FeH2PO4++ = Fe3+ + H2PO4- | `DPC1P` | 1.82 | CaHPO4(aq) = Ca2+ + HPO4-- |
| `DPCOH` | 1.0E-02 | R-COOH = R-COO- + H+ | `DPC2P` | 40.0 | CaH2PO4+ = Ca2+ + H2PO4- |
| `DPALO` | 6.3E+04 | R-COO-Al(OH)2 = R-COO- + Al(OH)2+ | `DPM1P` | 1.23 | MgHPO4(aq) = Mg2+ + HPO4-- |
| `DPFEO` | 6.3E+04 | R-COO-Fe(OH)2 = R-COO- + Fe(OH)2+ | | | |

The comment block naming these is at `f77src/ecosys_core/solute.f:34-45`. The four Fe hydrolysis constants `DPFE1`-`DPFE4` have exactly the values of the Al ones `DPAL1`-`DPAL4` (`f77src/ecosys_core/solute.f:52-54`), and `DPFEO` equals `DPALO` (`f77src/ecosys_core/solute.f:59`); Fe(OH)3 and FePO4 differ from their Al counterparts only through `SPFEO` and `SPFEP`.

## Derived constants

Built at compile time from the base constants (`f77src/ecosys_core/solute.f:60-83`; identical in `f77src/ecosys_core/starte.f:43-65`). The prefix says the form: `SH` writes the reaction with H+ as reactant, `SY` with OH- as product, `SP` with neither. Names with no use outside the PARAMETER block are intermediates.

| Group | Names and formulas | Reaction | Used at |
|---|---|---|---|
| carbonate | `DPCO3=DPCO2*DPHCO` | CO2 + H2O = CO3-- + 2H+ | `solute.f:2691`, `solute.f:3734`, `starte.f:203` |
| gibbsite, one per Al species | `SHALO=SPALO/DPH2O**3`; `SHAL1=SPALO/DPAL1/DPH2O**2`; `SHAL2=SPALO/DPAL1/DPAL2/DPH2O`; `SPAL3=SPALO/DPAL1/DPAL2/DPAL3`; `SHAL4=SPAL3/DPAL4*DPH2O` | Al(OH)3(s) + nH+ = Al(OH)(3-n) species + nH2O; for Al(OH)4-, Al(OH)3(s) + H2O = Al(OH)4- + H+ | `solute.f:775-811` |
| ferric hydroxide | `SHFEO`, `SHFE1`, `SHFE2`, `SPFE3`, `SHFE4`, the same formulas with `SPFEO` and `DPFE1-4` | same with Fe | `solute.f:841-877` |
| calcite | `SHCAC1=SPCAC/DPHCO`; `SHCAC2=SHCAC1/DPCO2` | CaCO3 + H+ = Ca2+ + HCO3-; CaCO3 + 2H+ = Ca2+ + CO2 + H2O | `solute.f:907-922` |
| variscite with HPO4 | `SHA0P1=SPALP/DPH1P`, then `SPA1P1`, `SHA2P1`, `SHA3P1`, `SHA4P1` through `DPH2O` and `DPAL1-4` | AlPO4 + H+ = Al species + HPO4-- (H+ and H2O balanced per species) | `solute.f:967-994` |
| variscite with H2PO4 | `SHA0P2=SHA0P1/DPH2P`, then `SHA1P2`, `SPA2P2`, `SHA3P2`, `SHA4P2` | AlPO4 + 2H+ = Al3+ + H2PO4- and the hydroxy-species forms | `solute.f:995-1023` |
| strengite | `SHF0P1` ... `SHF4P2`, the same with `SPFEP` and `DPFE1-4` | same with Fe | `solute.f:1082-1138` |
| no-salt phosphate forms | `SYA0P2=SHA0P2*DPH2O**2`: `[Al3+][H2PO4-][OH-]**2`; `SYF0P2`: same with Fe; `SYCAD2=SPCAD/DPH2P*DPH2O`: `[Ca2+][H2PO4-][OH-]`; `SYCAH2=SPCAH/(DPH2O*DPH1P**3)/DPH2P**3*DPH2O**7`: `[Ca2+]**5[H2PO4-]**3[OH-]**7` | AlPO4, FePO4, CaHPO4 and apatite dissolving to H2PO4- and OH- | `solute.f:2708`, `solute.f:2721`, `solute.f:2734`, `solute.f:2743` |
| dicalcium phosphate, salt | `SPCAD` with HPO4; `SHCAD2=SPCAD/DPH2P` with H2PO4 | CaHPO4 + H+ = Ca2+ + H2PO4- | `solute.f:1191-1202` |
| apatite, salt | `SHCAH1=SPCAH/(DPH2O*DPH1P**3)`; `SHCAH2=SHCAH1/DPH2P**3` | Ca5(PO4)3OH + 4H+ = 5Ca2+ + 3HPO4-- + H2O; + 7H+ for 3H2PO4- | `solute.f:1225-1236` |

## Gas solubility (`STARTE` only)

Dissolved concentration = atmospheric concentration x coefficient / `EXP(salting-out x I)` x temperature factor x `FH2O`, with `I` the ionic strength and `ATCA` the mean annual air temperature in °C (`f77src/ecosys_core/starte.f:198-219`, `f77src/ecosys_core/starte.f:1712-1726`). These set the starting dissolved gases only; later changes are made by transport and gas exchange outside this section.

| Gas | Coefficient | Salting-out | Temperature factor | Citation |
|---|---|---|---|---|
| CO2 | `SCO2X=7.391E-01` | `ACO2X=0.14` | `EXP(0.843-0.0281*ATCA)` | `starte.f:26`, `starte.f:28`, `starte.f:198-199` |
| CH4 | `SCH4X=3.156E-02` | `ACH4X=0.14` | `EXP(0.597-0.0199*ATCA)` | `starte.f:26`, `starte.f:28`, `starte.f:212-213` |
| O2 | `SOXYX=2.925E-02` | `AOXYX=0.31` | `EXP(0.516-0.0172*ATCA)` | `starte.f:26`, `starte.f:28`, `starte.f:214-215` |
| N2 | `SN2GX=1.510E-02` | `AN2GX=0.23` | `EXP(0.456-0.0152*ATCA)` | `starte.f:27-28`, `starte.f:216-217` |
| N2O | `SN2OX=5.241E-01` | `AN2OX=0.23` | `EXP(0.897-0.0299*ATCA)` | `starte.f:27-28`, `starte.f:218-219` |
| H2 | `SH2GX=3.156E-02` | `AH2GX=0.14` | `EXP(0.597-0.0199*ATCA)`, the CH4 factor | `starte.f:27`, `starte.f:29`, `starte.f:1725-1726` |
| NH3 | `SNH3X=2.852E+02` | `ANH3X=0.07` | defined but not used in `STARTE` | `starte.f:27`, `starte.f:29` |

## Rate factors and how far each reaction moves per hour

| Factor | `SOLUTE` | `STARTE` | Citation |
|---|---|---|---|
| passes | `MRXN=1` | `MRXN=1000` | `solute.f:88`; `starte.f:67` |
| precipitation and dissolution | `TPD=TPDX=2.5E-03` | `TPD=2.5E-02` | `solute.f:88`; `starte.f:66` |
| anion exchange, carboxyl Al and Fe | `TADA=TADAX=5.0E-02` | `TAD=5.0E-02` | `solute.f:88-89`; `starte.f:66` |
| cation exchange, carboxyl H | `TADC=TADCX=5.0E-02` | `TAD` | `solute.f:89` |
| litter NH4 exchange | `TADC0=TADC*1.0E-02=5.0E-04` | none | `solute.f:90` |
| solution speciation | `TSL=TSLX=0.5` | `TSL=0.5` | `solute.f:90`; `starte.f:66` |

The expressions come in two forms. A linear form `factor*(current-equilibrium)` moves that fraction of the excess. A quadratic form `factor*(S0-sqrt(S0**2-4*(P1*P2-K*C)))` moves twice the factor, because the square-root term is twice the exact equilibrium shift. In `SOLUTE`, per hour:

| Reaction | Form | Share of the distance to equilibrium per hour | Citation |
|---|---|---|---|
| all phosphate minerals without salts; gibbsite, Fe(OH)3 and apatite with salts | linear, `TPD` | 0.25 % | `solute.f:2709-2758`, `solute.f:821`, `solute.f:887`, `solute.f:1243` |
| calcite, gypsum, AlPO4, FePO4, CaHPO4, Ca(H2PO4)2 with salts | quadratic, `TPDX` | 0.5 % | `solute.f:932`, `solute.f:950`, `solute.f:1041`, `solute.f:1211`, `solute.f:1275` |
| NH4 and the other cations on the exchanger | linear, `TADC` | 5 % | `solute.f:1777-1790`, `solute.f:3015-3016` |
| phosphate on R-OH sites | linearized, `TADA x VOLWBK` | at most 5 % | `solute.f:1644-1666`, `solute.f:2786-2798` |
| carboxyl H, AlOH2, FeOH2 (salts) | quadratic, `TADCX`, `TADAX` | 10 % | `solute.f:1819-1827` |
| NH4/NH3 without salts | exact shift | 100 % | `solute.f:3035` |
| H2PO4/HPO4 without salts; quadratic ion pairs with salts | quadratic, `TSL` | 100 % | `solute.f:2827`, `solute.f:1845-1959` |
| hydroxy complexes, phosphoric acid steps, NH4/NH3 with salts | linear, `TSLX` | 50 % | `solute.f:1833`, `solute.f:1857-1891`, `solute.f:1967-1981` |
| litter NH4 exchange | linear, `TADC0`, unbounded | 0.05 % | `solute.f:3856` |

## Other constants

| Name | Value | Role | Citation |
|---|---|---|---|
| `A0` | 1.0 | activity coefficient of neutral species | `solute.f:99`, `starte.f:66` |
| `COOH` | 2.5E-04 in `SOLUTE`, 2.5E-02 in `STARTE` | carboxyl exchange sites per unit organic C; `SOLUTE` divides by soil mass, `STARTE` does not | `solute.f:99`, `solute.f:583`, `solute.f:3821`; `starte.f:66`, `starte.f:337` |
| `CCAMX` | 10.0 | cap on Ca2+ (mol m-3) | `solute.f:100`, `solute.f:624`, `solute.f:2693`, `starte.f:67` |
| `CALMX`, `CFEMX` | 10.0 | Al3+ and Fe3+ cap when the soil file gives a negative value | `starte.f:67`, `starte.f:234`, `starte.f:239` |
| `DUKM`, `DUKI` | 1.0, 2.5 | urea hydrolysis Km and its microbial-concentration term | `solute.f:99`, `solute.f:155` |
| `SPNHU` | 0.1 | specific urea hydrolysis rate | `solute.f:101`, `solute.f:191` |
| `SPNH4`, `SPNH3`, `SPNO3` | 1.0 each | first-order fertilizer dissolution | `solute.f:101-102`, `solute.f:244-259` |
| `SPPO4` | 5.0E-02 | largest share of Ca(H2PO4)2 dissolving per hour | `solute.f:102`, `solute.f:2758` |
| `RNHUI(0:2)` | 0.10, 0.01, 0.005 | decline of the urease inhibitor by inhibitor type | `solute.f:103`, `solute.f:164-166` |
| active biomass cap | 0.1E+06 | `COMA` upper bound in urea hydrolysis | `solute.f:151-153` |
| litter mineral caps | 4.0E-08, 2.0E-06, 5.0E-05 | AlPO4, FePO4 and the three Ca phosphates per unit litter carbon | `solute.f:3744`, `solute.f:3754`, `solute.f:3764-3784` |
| band limits | 0.025 m minimum NH4 band width; 0.999 maximum band fraction | fertilizer band geometry | `solute.f:3164-3165`, `solute.f:3196`, `solute.f:3283`, `solute.f:3365` |
| `ZERO` | 1.0E-15 | floor applied to concentrations | `starts.f:90` |
