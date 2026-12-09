**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `STARTE` (`starte.f`): initial chemistry of rain, irrigation water and soil; the soil-file rows it reads, the equilibrium it starts from, and the state variables it writes
**Last verified:** 2026-11-27

# Initial soil chemistry (`starte.f`)

`STARTE` is called once per scene by `SOIL`, after the plant initialization and before the first day (`f77src/ecosys_driver/soil.f:82-85`). It takes the concentrations stored by the readers, relaxes them toward a set of solubility, exchange and speciation equilibria, and writes the result as solute masses, exchangeable ions, precipitates and gases. Its parameter block is the same set of equilibrium constants as `SOLUTE` (`f77src/ecosys_core/starte.f:30-65`), plus gas solubility coefficients and its own rate factors (`f77src/ecosys_core/starte.f:26-29`, `f77src/ecosys_core/starte.f:66-67`); all are tabulated on [equilibrium_constants.md](equilibrium_constants.md).

## Loop structure and the three branches

The routine loops over cells (`f77src/ecosys_core/starte.f:73-74`), over days `I=1..366` and layers `L=NU..NL` (`f77src/ecosys_core/starte.f:80-81`), and over a water-source index `K=1..3` (`f77src/ecosys_core/starte.f:82`). Each `K` runs only under its own condition; otherwise the step is skipped (`f77src/ecosys_core/starte.f:162-163`).

| `K` | Water | Runs when | Inputs | Citation |
|---|---|---|---|---|
| 1 | rain | `I=1` and `L=1`, every scene | `PHR` and the rain concentrations `CN4R`, `CNOR`, `CPOR`, `CALR`, `CFER`, `CCAR`, `CMGR`, `CNAR`, `CKAR`, `CSOR`, `CCLR` | `starte.f:86-100` |
| 2 | irrigation | `L=1`, for each of the 366 days, every scene | `PHQ(I)` and the same 11 concentrations of day `I` (`CN4Q(I)` to `CCLQ(I)`) | `starte.f:104-118` |
| 3 | soil | `I=1`, `DATA(20).EQ.'NO'` and `IGO.EQ.0`, that is the first scene of a run that does not restart from checkpoint files | the soil-file rows below, for every layer | `starte.f:122-161` |

The rain values are re-read from the weather file each scene (`f77src/ecosys_core/reads.f:699-713`), so recomputing `K=1` every scene is consistent. For a restart (`DATA(20).EQ.'YES'`) the soil chemistry comes from the checkpoint read by `ROUTS` (`f77src/ecosys_driver/soil.f:41-46`), and `STARTE` changes only the rain and irrigation chemistry. Because `IGO` is incremented after every scene (`f77src/ecosys_driver/main.f:107`), a later scene that re-runs `STARTS` (`f77src/ecosys_driver/soil.f:34`) does not re-equilibrate the soil chemistry.

## Soil inputs (`K=3`)

For each layer the routine copies the soil-file arrays into scalars (`f77src/ecosys_core/starte.f:128-146`): `CNH4`, `CNO3`, `CPO4`, `CAL`, `CFE`, `CCA`, `CMG`, `CNA`, `CKA`, `CSO4`, `CCL` and the eight precipitates `CALPO`, `CFEPO`, `CCAPD`, `CCAPH`, `CALOH`, `CFEOH`, `CCACO`, `CCASO`, all already in mol Mg-1 ([soil_file.md](../02_inputs_and_initialization/soil_file.md)). The soil mass `BKVLX` is `BKVL`, or the pore volume `VOLA` for a layer of zero bulk density (`f77src/ecosys_core/starte.f:123-127`). It then sets the two exchange capacities, which `SOLUTE` uses for the rest of the run:

- `XCEC=max(CNH4,CEC)*BKVLX` (`f77src/ecosys_core/starte.f:147`): the CEC is raised to the NH4 content if the file gives more NH4 than CEC.
- `XAEC=max(CPO4,AEC)*BKVLX` (`f77src/ecosys_core/starte.f:148`): likewise for phosphate and the AEC.

H+ is `10**(-(PH-3))` from the soil-file pH and OH- is `DPH2O/H+` (`f77src/ecosys_core/starte.f:149-150`).

## Step 1: ionic strength and activity coefficients

Starting totals are grouped by charge: trivalent cations Al plus Fe (negative inputs counted as zero), divalent Ca plus Mg and SO4, univalent NH4, Na, K and NO3, Cl, H2PO4 (`f77src/ecosys_core/starte.f:168-176`). Ionic strength is `CSTR1=0.5E-03*(9*(CC3+CA3)+4*(CC2+CA2)+CC1+CA1)` (`f77src/ecosys_core/starte.f:181`), the factor `0.5E-03` converting the mol m-3 sum to mol L-1. A second strength `CSTRZ` replaces the divalent and univalent anion totals by `CX2` and `CX1`, the totals without carbonate and bicarbonate, and is used only for the salting-out of CO2 (`f77src/ecosys_core/starte.f:182`, `f77src/ecosys_core/starte.f:349-350`). `FH2O=5.56E+04/(5.56E+04+CION2)` is the mole fraction of water (`f77src/ecosys_core/starte.f:185`).

With the salt option the activity coefficients for charge 1, 2 and 3 are `A_z=min(1, 10**(-0.509*z**2*sqrt(I)/(1+sqrt(I)) + 0.20*sqrt(I)))` (`f77src/ecosys_core/starte.f:186-189`); without it all three are 1 (`f77src/ecosys_core/starte.f:190-194`). The neutral-species coefficient `A0` is the constant 1.0 (`f77src/ecosys_core/starte.f:66`).

## Step 2: dissolved gases

Each gas concentration starts from its atmospheric value (`f77src/ecosys_core/starte.f:75-79`), multiplied by a solubility coefficient, divided by a salting-out factor `EXP(A*I)`, multiplied by a temperature factor in the mean annual air temperature `ATCA` and by `FH2O` (`f77src/ecosys_core/starte.f:198-219`). For CO2 a 25-step iteration corrects the dissolved CO2 for the salting-out contributed by the carbonate and bicarbonate it forms at the given pH (`f77src/ecosys_core/starte.f:200-211`), and carbonate and bicarbonate are then `CO2*DPCO3/H**2` and `CO2*DPCO2/H` with their activity coefficients (`f77src/ecosys_core/starte.f:220-221`). The coefficients and temperature terms are in [equilibrium_constants.md](equilibrium_constants.md).

## Step 3: starting solution species

| Species | Rain and irrigation (`K=1,2`) | Soil (`K=3`) | Citation |
|---|---|---|---|
| NH4, NH3 | total NH4 split by the NH4 dissociation constant at the given pH | both set to `ZERO` (1.0E-15, `f77src/ecosys_core/starts.f:90`); all NH4 starts on the exchanger | `starte.f:226-232` |
| Al3+, Fe3+ | `min(input, SPALO/(OH**3*A3))` or `SPFEO`; a negative input uses the cap `CALMX=10` or `CFEMX=10` instead of the input | same | `starte.f:233-242` |
| Ca2+ | `min(input, SPCAC/(CO3*A2**2))` (calcite at the CO2 of step 2); a negative input uses `CCAMX=10` | same | `starte.f:243-247` |
| Mg, Na, K, SO4, Cl | the input | the input | `starte.f:248-252` |
| Al and Fe hydroxy complexes, CaOH, CaCO3, CaHCO3, MgOH, MgCO3, MgHCO3, NaCO3 | from the free ion and OH-, CO3 or HCO3 through the dissociation constants | same | `starte.f:253-271` |
| sulfate and phosphate ion pairs | 0 | 0 | `starte.f:257-279` |
| H3PO4, H2PO4, HPO4, PO4 | the total P split by the three phosphoric acid constants at the given pH | from the sorption equilibrium below | `starte.f:284-289`, `starte.f:317-320` |

Negative `CAL`, `CFE` and `CCA` are the "unknown" convention of the soil file. `CCA` is handled here and in `SOLUTE` (`f77src/ecosys_core/solute.f:2692-2693`) although the soil-file page lists only `CAL` and `CFE` as accepting the sentinel.

## Step 4: phosphate sorption in closed form (soil only)

The soil file's `CPO4` is soluble plus adsorbed phosphate. `STARTE` splits it with one closed-form equilibrium instead of iterating (`f77src/ecosys_core/starte.f:291-320`):

- `XHP=CPO4` is the total and `XOH=XAEC/BKVLX` the site total, both mol Mg-1 (`f77src/ecosys_core/starte.f:291-292`).
- `FHP3..FHP0` are the fractions of solution P as H3PO4, H2PO4, HPO4 and PO4 at the pH (`f77src/ecosys_core/starte.f:293-297`). `FXH2`, `FXH1`, `FXH0` are the fractions of free sites as R-OH2+, R-OH and R-O-, from the protonation constants `SXOH2` and `SXOH1` (`f77src/ecosys_core/starte.f:298-304`). `FXP2`, `FXP1` are the fractions of adsorbed P as R-H2PO4 and R-HPO4 (`f77src/ecosys_core/starte.f:305-306`).
- The adsorbed total `XPT` (`f77src/ecosys_core/starte.f:308-311`) is the smaller root of `FXH1*FHPA*(XOH-XPT)*(XHP-XPT) = SXH2P*FXP2*COH1*XPT`, the mass-balanced form of R-OH + H2PO4- = R-H2PO4 + OH- with constant `SXH2P`, where `FHPA=FHP2*A1` (`f77src/ecosys_core/starte.f:307`).
- Free sites `XOH-XPT` are split into R-OH2+, R-OH and R-O- and adsorbed P into R-HPO4 and R-H2PO4 (`f77src/ecosys_core/starte.f:312-316`); solution P is `XHP-XPT` split by `FHP3..FHP0` (`f77src/ecosys_core/starte.f:317-320`).

The equation adds and subtracts amounts in mol Mg-1 and uses the solution part directly as a concentration in mol m-3, so the split conserves P exactly only at one cubic metre of water per megagram of soil. The stored masses then multiply the solution part by the water volume and the adsorbed part by the soil mass (`f77src/ecosys_core/starte.f:1736-1739`, `f77src/ecosys_core/starte.f:1888-1889`). The same holds for NH4 in step 5.

## Step 5: exchangeable cations and the precipitates (soil only)

`XN4Q=CNH4` and every other exchangeable cation starts at 0; the carboxyl site pool is `XCOOH=max(0, COOH*ORGC)` with `COOH=2.5E-02` (`f77src/ecosys_core/starte.f:325-337`, `f77src/ecosys_core/starte.f:66`). The precipitate pools are copied from the soil file, the phosphates multiplied by the non-band fraction `VLPO4` (`f77src/ecosys_core/starte.f:355-362`).

The initial exchangeable partition follows the Gapon form used every hour, with three differences from the hourly code (compare `f77src/ecosys_core/starte.f:368-379` with `f77src/ecosys_core/solute.f:1741-1754`):

- the Mg term of the denominator uses `GKCA*CMG1` instead of `GKCM*sqrt(CMG1)` (`f77src/ecosys_core/starte.f:370`);
- the exchangeable H, Al, Fe, Mg, Na and K are `XCAX` times their Gapon coefficient only, without their solution concentration (`f77src/ecosys_core/starte.f:373-379`), so the starting partition is proportional to the coefficients;
- exchangeable NH4 is the whole soil-file `CNH4` (`f77src/ecosys_core/starte.f:386`), while the others are scaled by `FX=CCEC/XTLQ` and divided by their charge (`f77src/ecosys_core/starte.f:380-393`).

With the salt option the relaxation in step 6 moves all of these toward the hourly Gapon equilibrium. Without it only NH4 is relaxed, so the stored `XHY`, `XAL`, `XFE`, `XCA`, `XMG`, `XNA`, `XKA` keep this starting partition (`f77src/ecosys_core/starte.f:1463-1491`, `f77src/ecosys_core/starte.f:1875-1881`).

## Step 6: relaxation toward equilibrium

Both branches run a fixed `MRXN=1000` passes (`f77src/ecosys_core/starte.f:67`) with no convergence test; each pass clamps every concentration at `ZERO` and moves each reaction by a fixed fraction of its distance from equilibrium: `TPD=2.5E-02` for precipitation and dissolution, `TAD=5.0E-02` for exchange, `TSL=0.5` for solution speciation (`f77src/ecosys_core/starte.f:66`). Precipitation, dissolution and exchange run only for soil (`f77src/ecosys_core/starte.f:530`, `f77src/ecosys_core/starte.f:1423`).

| Reaction group | With salt option (`starte.f:405-1399`) | Without (`starte.f:1404-1535`) |
|---|---|---|
| activity coefficients | recomputed every pass (`starte.f:454-474`) | not used; concentrations only |
| Al(OH)3, Fe(OH)3, CaCO3, CaSO4 | yes, each against its most abundant solution species (`starte.f:530-714`) | no |
| AlPO4, FePO4, CaHPO4, hydroxyapatite | yes, against the most abundant Al, Fe and phosphate species (`starte.f:721-1015`) | yes, as H2PO4 against fixed Al3+, Fe3+, Ca2+ and OH- (`starte.f:1424-1435`) |
| Ca(H2PO4)2 | no; `PCAPM` set to 0 (`starte.f:1906`) | no |
| phosphate exchange | site protonation, H2PO4 on R-OH2+ and R-OH, HPO4 (`starte.f:1019-1047`) | H2PO4 on R-OH2+ and R-OH, HPO4 (`starte.f:1439-1459`) |
| cation exchange | NH4, H, Al, Fe, Ca, Mg, Na, K (`starte.f:1051-1107`) | NH4 only (`starte.f:1463-1491`) |
| carboxyl H, AlOH2 and FeOH2 complexes | direct equilibrium (`starte.f:1116-1120`) | no |
| ion pairs and hydrolysis | 31 dissociation reactions: NH4, four Al and four Fe hydroxy steps, AlSO4, FeSO4, the Ca, Mg, Na and K pairs, the three phosphoric acid steps and the Fe, Ca and Mg phosphate pairs (`starte.f:1180-1272`); carbonate and bicarbonate are recomputed from CO2 instead (`starte.f:1339-1340`) | NH4/NH3 and H2PO4/HPO4 (`starte.f:1505-1513`) |
| dissolved CO2 | recomputed each pass from the atmospheric value (`starte.f:1308-1321`) | held from step 2 |

In the Al(OH)2+ dissociation of the salt branch the sum `S0` adds concentrations (`CALO2+COH1`) while the product term uses activities (`f77src/ecosys_core/starte.f:1189-1191`); every other reaction uses activities in both.

## Step 7: what is written

| Target | Variables | Citation |
|---|---|---|
| rain (`K=1`) | `CCOR`, `CCHR`, `COXR`, `CNNR`, `CN2R` (gases); `CN4R`, `CN3R`, `CALR` to `CCLR`; `CC3R`, `CHCR`; every ion pair; `CH0PR`, `CH1PR`, `CPOR`, `CH3PR`; `CSTRR` | `starte.f:1539-1590` |
| irrigation (`K=2`) | the same set with suffix `Q`, per day `I` | `starte.f:1594-1645` |
| soil solution (`K=3`) | per-layer concentrations with suffix `U` | `starte.f:1649-1700` |
| soil gases | gaseous amounts `CO2G` to `H2GG` from the atmospheric concentration times the air-filled pore volume `VOLP`; dissolved `CO2S`, `CH4S`, `Z2GS`, `Z2OS`, `H2GS`; dissolved `OXYS` only in layers whose top is above the water table `DTBLZ`, 0 below | `starte.f:1704-1726` |
| mineral N and P | `ZNH4S`, `ZNH3S`, `ZNO3S`, `H2PO4`, `H1PO4` in non-band (`VLNH4`, `VLNO3`, `VLPO4`) and band (`VLNHB`, `VLNOB`, `VLPOB`) zones, as concentration times water volume times 14 or 31; `ZNO2S=ZNO2B=0` | `starte.f:1730-1741` |
| other solutes | `ZAL` to `ZKAS` as concentration times water volume (mol); phosphate ion pairs times `VLPO4` or `VLPOB` | `starte.f:1749-1797` |
| macropores | every solute set to 0 | `starte.f:1801-1869` |
| exchangers | `XN4`, `XNB` (by NH4 zone fraction), `XHY` to `XKA`, `XHC`, `XALO2`, `XFEO2`, sites `XOH0`, `XOH1`, `XOH2` and adsorbed `XH1P`, `XH2P` (by phosphate zone fraction), all times `BKVL` | `starte.f:1873-1894` |
| precipitates | `PALOH`, `PFEOH`, `PCACO`, `PCASO`, `PALPO`, `PFEPO`, `PCAPD`, `PCAPH` and their band forms; `PCAPM=PCPMB=0` | `starte.f:1898-1911` |
| salinity diagnostics | `ECND`, `CSTR`, `CION` set to 0 | `starte.f:1912-1914` |
| manure N | `ZNH4S` gains half of `OSN(1,2,L)` and `OSN(1,2,L)` loses it | `starte.f:1915-1916` |

`OSN(1,2,L)` is the N of kinetic component 1, protein, of organic complex 2, manure (`f77src/ecosys_core/hour1.f:1327-1328`, `f77src/ecosys_core/starts.f:802-803`, `f77src/ecosys_core/starts.f:1358-1359`); with no manure in the soil file it is zero. The dissolved `CO2S` uses the atmospheric concentration and `CSTR1` (`f77src/ecosys_core/starte.f:1717-1718`), not the iterated `CCO21`. At the start of a run the band fractions are 0 and `VLNH4=VLPO4=1` (`f77src/ecosys_core/starts.f:1480-1482`), so the band pools start empty and multiplying the phosphate precipitates by `VLPO4` twice (`f77src/ecosys_core/starte.f:359-362`, `f77src/ecosys_core/starte.f:1902-1905`) has no effect.

## Surface litter and snow (first scene, no restart)

The mineral N and P, exchangeable and precipitated pools of the litter layer 0 are set to 0 (`f77src/ecosys_core/starte.f:1930-1965`). Each snowpack layer holding water takes the rain chemistry of `K=1` times its water content (`f77src/ecosys_core/starte.f:1969-1981`); the major ions and ion pairs are carried in the snow only with the salt option (`f77src/ecosys_core/starte.f:1985-2027`). Empty snow layers are zeroed (`f77src/ecosys_core/starte.f:2028-2085`).

## Implications for a parameter perturbation

1. Changing a soil-file chemistry row changes the run only through this routine and, without the salt option, through the hourly reads of `PH`, `CAL`, `CFE` and `CCA` ([which_reactions_run_without_the_salt_option.md](which_reactions_run_without_the_salt_option.md)). It has no effect on a restart run, whose soil chemistry comes from the checkpoint.
2. The starting state is the end of 1000 rate-limited passes, not a solved equilibrium; reactions with a small rate factor (2.5 % per pass for precipitation) may still be moving when the run starts, and the hourly code then continues at a rate ten times smaller (`TPD=2.5E-03`, `f77src/ecosys_core/solute.f:88`).
3. `STARTE` and `SOLUTE` use different carboxyl site densities: `COOH*ORGC` with `COOH=2.5E-02` (`f77src/ecosys_core/starte.f:337`) against `COOH*ORGC/BKVLX` with `COOH=2.5E-04` (`f77src/ecosys_core/solute.f:99`, `f77src/ecosys_core/solute.f:583`). Only the salt branch uses this pool.
