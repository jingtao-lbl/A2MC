**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The salt switch `ISALTG` in `solute.f` and `starte.f`: which reactions run with and without it, how pH is held at the soil-file value, carbonate chemistry, activity coefficients, ion pairs, Al and Fe hydroxides, calcite and gypsum
**Last verified:** 2026-11-27

# Which reactions run without the salt option

## The switch

`ISALTG` is the second value of record 3 of the site file (`f77src/ecosys_core/readi.f:77`; [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)). It is a single scalar in the common block (`f77src/ecosys_core/blkc.h:10`), so the whole grid, every cell of a transect included, runs one chemistry. Any non-zero value selects the full set of equilibria: the comment is "IF SALT OPTION SELECTED IN SITE FILE THEN SOLVE FULL SET OF EQUILIBRIA REACTIONS" (`f77src/ecosys_core/solute.f:401-406`). Zero selects the reduced set, "MOSTLY THOSE FOR PHOSPHORUS AND CO-REACTANTS" (`f77src/ecosys_core/solute.f:2649-2653`). In the chemistry the switch is tested at `f77src/ecosys_core/solute.f:406`, `f77src/ecosys_core/solute.f:3379` and `f77src/ecosys_core/starte.f:186`, `f77src/ecosys_core/starte.f:405`, `f77src/ecosys_core/starte.f:1985`, `f77src/ecosys_core/starte.f:2042`. It also gates the extra solute transport in `TRNSFRS` and many updates in `REDIST` and `HOUR1` ([05_salt_transport_and_erosion](../05_salt_transport_and_erosion/index.md)). The shipped sample site file sets it to 0.

## Reaction table (hourly, soil layers)

| Process | `ISALTG=0` | `ISALTG≠0` | Citation (off; on) |
|---|---|---|---|
| urea hydrolysis, fertilizer dissolution | yes | yes | `solute.f:143-259` (before the switch) |
| NH4/NH3 speciation | exact shift at fixed pH | half shift per hour with activities | `solute.f:3034-3043`; `solute.f:1832-1841` |
| cation exchange (Gapon) | NH4 only | NH4, H, Al, Fe, Ca, Mg, Na, K | `solute.f:2960-3020`; `solute.f:1723-1805` |
| AlPO4, FePO4, CaHPO4, apatite, Ca(H2PO4)2 | against H2PO4 and fixed Al3+, Fe3+, Ca2+, OH- | against the most active Al, Fe and phosphate species, with activities | `solute.f:2700-2766`; `solute.f:957-1306` |
| same in the fertilizer band | yes | yes | `solute.f:2849-2894`; `solute.f:1308-1622` |
| phosphate exchange on R-OH sites | H2PO4 (two reactions) and HPO4 | plus site protonation R-OH2+ and R-O- | `solute.f:2767-2803`; `solute.f:1624-1718` |
| H2PO4/HPO4 | quadratic, completes in the hour | linearized, plus HPO4/PO4 and H3PO4/H2PO4 | `solute.f:2818-2827`; `solute.f:1965-1981` |
| phosphate ion pairs FeHPO4, FeH2PO4, CaPO4, CaHPO4, CaH2PO4, MgHPO4 | no | yes | `solute.f:1983-2017` |
| Al(OH)3 (gibbsite), Fe(OH)3 | no; Al3+, Fe3+ held at their solubility from the soil-file `CAL`, `CFE` | precipitation and dissolution | `solute.f:2674-2683`; `solute.f:773-903` |
| CaCO3 (calcite), CaSO4 (gypsum) | no; Ca2+ held at calcite solubility from the soil-file `CCA` | precipitation and dissolution | `solute.f:2690-2696`; `solute.f:905-950` |
| CO2/HCO3/CO3 | CO3 computed for the Ca cap only | two dissociation reactions, carbonate and bicarbonate as state variables | `solute.f:2690-2691`; `solute.f:1843-1853` |
| Al and Fe hydrolysis (4 steps each), AlSO4, FeSO4 | no | yes | `solute.f:1855-1897` |
| CaOH, CaCO3, CaHCO3, CaSO4, MgOH, MgCO3, MgHCO3, MgSO4, NaCO3, NaSO4, KSO4 pairs | no | yes | `solute.f:1899-1959` |
| carboxyl dissociation, AlOH2+ and FeOH2+ on carboxyl sites | no | yes | `solute.f:1813-1827` |
| ionic strength and activity coefficients | not computed; concentrations used | from all ions, every hour | `solute.f:674-699` |
| H+ and OH- | from `PH` | from `PH`, reset after the fluxes | `solute.f:2672-2673`; `solute.f:619-620`, `solute.f:2277-2282` |
| band growth transfer | H1PO4, H2PO4, R-OH, R-OH2, R-H2PO4, precipitates | every phosphate solute, site and precipitate | `solute.f:3440-3470`; `solute.f:3379-3439` |
| surface litter | reduced form | reduced form (no switch in that code) | `solute.f:3580-3929` |

`STARTE` follows the same division for the starting state; its branch table is on [initial_soil_chemistry.md](initial_soil_chemistry.md).

## pH is held at the soil-file value

Neither branch computes pH:

- Without the salt option H+ is `10**(-(PH-3))` and OH- is `DPH2O/H+` at the start of the hourly chemistry (`f77src/ecosys_core/solute.f:2672-2673`), and nothing changes them.
- With the salt option H+ is first taken from the solute mass `ZHY` plus the microbial H+ source `XZHYS` (`f77src/ecosys_core/solute.f:442-443`) and OH- from `ZOH` (`f77src/ecosys_core/solute.f:457`), but both are overwritten from `PH` at the start of the pass (`f77src/ecosys_core/solute.f:619-620`). The reactions then change H+ by `RHY` and OH- by `ROH` (`f77src/ecosys_core/solute.f:2118-2143`, `f77src/ecosys_core/solute.f:2223-2228`), and `RHHY`, `RHOH` restore them to the `PH` value (`f77src/ecosys_core/solute.f:2277-2282`). Both corrections are part of the returned H+ and OH- fluxes (`f77src/ecosys_core/solute.f:2401`, `f77src/ecosys_core/solute.f:2406`), so the H+ and OH- masses track a solution buffered at the input pH.
- `XZHYS` is zeroed every hour (`f77src/ecosys_core/hour1.f:1277`) and its accumulation in `NITRO` is commented out (`f77src/ecosys_core/nitro.f:3533-3536`).
- The only other writers of `PH` are the soil reader (`f77src/ecosys_core/readi.f:264`, `f77src/ecosys_core/readi.f:402`, `f77src/ecosys_core/readi.f:467`) and `REDIST` when it moves matter between layers whose boundaries change (`f77src/ecosys_core/redist.f:7028`, `f77src/ecosys_core/redist.f:7131`).

So for any calibration the soil-file `PH`, and the litter `PH(0)` in the header, are fixed boundary conditions of the chemistry, with or without salts.

## Carbonate

With the salt option dissolved CO2 is the soil CO2 mass over the water volume (`f77src/ecosys_core/solute.f:468`), carbonate and bicarbonate are their own solute masses `ZCO3`, `ZHCO3` (`f77src/ecosys_core/solute.f:466-467`), the two dissociation steps relax with `TSLX` (`f77src/ecosys_core/solute.f:1843-1853`), and calcite precipitates against whichever of CO3--, HCO3- and CO2 is most active (`f77src/ecosys_core/solute.f:907-939`). The net CO2 change `TRCO2`, times 12 to g C (`f77src/ecosys_core/solute.f:2410`, `f77src/ecosys_core/solute.f:2532`, `f77src/ecosys_core/solute.f:3560`), is added to dissolved CO2 by `REDIST` (`f77src/ecosys_core/redist.f:4582-4584`). Without the salt option carbonate is computed only to cap Ca2+: `CO3=CO2*DPCO3/H**2` from the dissolved CO2 concentration `CCO2S` of `HOUR1` (`f77src/ecosys_core/solute.f:2690-2691`, `f77src/ecosys_core/hour1.f:1608`), with no activity coefficient, and `TRCO2` stays at the zero set by `HOUR1` (`f77src/ecosys_core/hour1.f:1404`). Dissolved inorganic C is then CO2 only.

## Activity coefficients

With the salt option the ionic strength sums every solution ion by charge, weighting the NH4, NO3 and phosphate species by their zone fractions (`f77src/ecosys_core/solute.f:679-691`). The coefficients for charge 1, 2 and 3 are `min(1, 10**(-0.509*z**2*sqrt(I)/(1+sqrt(I)) + 0.20*sqrt(I)))` (`f77src/ecosys_core/solute.f:692-699`), and neutral species have `A0=1.0` (`f77src/ecosys_core/solute.f:99`). The `+0.20*sqrt(I)` term is not multiplied by `z**2`. Without the salt option no coefficient is computed; every equilibrium uses concentrations.

## Al and Fe hydroxides, calcite and gypsum (salt option only)

For gibbsite, `PX` is the most active of Al3+, AlOH2+, Al(OH)2+, Al(OH)3 and Al(OH)4-, and the dissolution product of that species sets the equilibrium concentration `SPX=SP*H**NR1/OH**NP2` with the matching derived constant (`f77src/ecosys_core/solute.f:775-820`); the rate is `max(-PALOH1, TPDX*(P1-SPX))` (`f77src/ecosys_core/solute.f:821`). Fe(OH)3 is the same with the Fe species (`f77src/ecosys_core/solute.f:841-887`). Calcite and gypsum use the quadratic form for two ions, `TPDX*(S0-sqrt(S0**2-4*(P1*P2-SPX)))` (`f77src/ecosys_core/solute.f:929-932`, `f77src/ecosys_core/solute.f:947-950`). The four precipitates are per Mg of soil (`f77src/ecosys_core/solute.f:587-590`), are updated per pass (`f77src/ecosys_core/solute.f:2350-2353`) and returned as `TRALOH`, `TRFEOH`, `TRCACO`, `TRCASO` (`f77src/ecosys_core/solute.f:2474-2477`, `f77src/ecosys_core/solute.f:2596-2599`). In the gibbsite block the guards that clamp `R1`, `P1` and `P2` at zero are commented out (`f77src/ecosys_core/solute.f:817-819`), unlike every other mineral.

## Carboxyl sites (salt option only)

Carboxyl sites `XCOOH=COOH*ORGC/BKVLX`, `COOH=2.5E-04` (`f77src/ecosys_core/solute.f:583`, `f77src/ecosys_core/solute.f:99`), bind H+ (constant `DPCOH`, rate `TADCX`) and the Al(OH)2+ and Fe(OH)2+ complexes (activities `AALO2`, `AFEO2`; constants `DPALO`, `DPFEO`; rate `TADAX`) (`f77src/ecosys_core/solute.f:1816-1827`). The free sites are `XCOOH-XHC1-XALO21-XFEO21` (`f77src/ecosys_core/solute.f:672`). The H+ bound is part of the H+ balance (`f77src/ecosys_core/solute.f:2119`).

## Mass bookkeeping in the salt branch

Inside the pass the fluxes are concentration changes; after the pass they are multiplied by the zone or layer water volume (`f77src/ecosys_core/solute.f:2517-2609`). Three totals are passed to `REDIST` for its balance check: `TBCO2`, the inorganic C moved among species; `TRH2O`, the water formed from H+ and OH-; `TBION`, the net change in the count of solute ions (`f77src/ecosys_core/solute.f:2611-2639`, used at `f77src/ecosys_core/redist.f:4889`).

## Comment errors to ignore

The species code comment gives wrong charges for several complexes: AlOH and Al(OH)2 both as `AlOH2-`, Al(OH)4 as `AlOH4+`, FeOH as `FeOH2-`, Fe(OH)2 as `F3OH2-`, Fe(OH)4 as `FeOH4+` (`f77src/ecosys_core/solute.f:410-412`), CaHCO3 and MgHCO3 as anions (`f77src/ecosys_core/solute.f:413-414`), and FeHPO4 and FeH2PO4 as `FeHPO42-` and `F1H2PO4-` (`f77src/ecosys_core/solute.f:415`). The ionic-strength sums use the correct charges: AlOH, FeOH and FeH2PO4 as divalent cations; Al(OH)2, Fe(OH)2, CaHCO3, MgHCO3 and FeHPO4 as univalent cations; Al(OH)3 and Fe(OH)3 as neutral; Al(OH)4 and Fe(OH)4 as univalent anions (`f77src/ecosys_core/solute.f:679-689`, `f77src/ecosys_core/starte.f:339-348`). The comment's `AlSO4+`, `FeSO4+`, `NaCO3-`, `NaSO4-`, `KSO4-`, `CaPO4-` and `CaH2PO4+` are correct. The comment for `RFEO4` says "ALOH4-ALOH3" though the line computes the Fe step (`f77src/ecosys_core/solute.f:1889-1891`).

## What turning the salt option on changes for a calibration

1. Al, Fe and Ca become state variables that are consumed by phosphate precipitation, exchanged and transported, instead of being re-read from the soil file every hour.
2. Every cation on the exchanger evolves; without salts only NH4 does.
3. Calcite and carbonate exchange C with dissolved CO2.
4. pH does not change: it stays the soil-file value in both cases.
5. The cost is the full reaction set per layer per hour, twice for phosphate (non-band and band), plus the extra transport in `TRNSFRS`.
