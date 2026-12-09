**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Inorganic nitrogen chemistry in `SOLUTE` (`solute.f`): urea hydrolysis and its inhibitor, fertilizer dissolution, NH4 and NH3 concentrations, Gapon cation exchange, NH4/NH3 speciation, the litter exchanger and the NH4 and NO3 fertilizer bands
**Last verified:** 2026-11-27

# Ammonium, urea and cation exchange

`SOLUTE` holds the abiotic part of the soil N cycle: it turns fertilizer and urea into dissolved NH4, NH3 and NO3, partitions NH4 between solution and the cation exchanger, and splits NH4 from NH3 at the layer pH. Mineralization, immobilization, nitrification and denitrification are microbial and are in [07_soil_biology](../07_soil_biology/index.md); this routine receives their hourly net change as `XNH4S` (`XNH4S=-TRINH-RVOXA(1)`, `f77src/ecosys_core/nitro.f:3520`). NO3 has no reaction here: it enters only the ionic strength of the salt branch (`f77src/ecosys_core/solute.f:687`) and the band transfers below.

## Zones

NH4 and NO3 each have a non-band and a fertilizer-band zone with fractions `VLNH4`, `VLNHB` and `VLNO3`, `VLNOB` of the layer (`f77src/ecosys_core/solute.f:114-115`); the zone water volumes and soil masses are those fractions of the layer's (`f77src/ecosys_core/solute.f:119-140`). With no fertilizer band, `VLNH4=VLNO3=1` (`f77src/ecosys_core/starts.f:1480-1482`).

## Urea hydrolysis

| Quantity | Formula | Citation |
|---|---|---|
| active microbial concentration | `COMA=min(0.1E+06, TOQCK/VOLQ)`, the total microbial activity and biologically active water from `NITRO`; `0.1E+06` if there is no active water | `solute.f:150-154` |
| Michaelis constant | `DUKD=DUKM*(1+COMA/DUKI)`, `DUKM=1.0`, `DUKI=2.5` (comment cites Soil Sci. 136:56) | `solute.f:155`, `solute.f:92`, `solute.f:99` |
| inhibitor activity | if both initial `ZNHU0` and current `ZNHUI` are positive, `ZNHUI` falls by `RNHUI(IUTYP)*ZNHUI*max(RNHUI(IUTYP), 1-ZNHUI/ZNHU0)` each hour; otherwise it is 0 | `solute.f:162-169` |
| decline constants by inhibitor type `IUTYP` | `RNHUI(0:2) = 0.10, 0.01, 0.005` | `solute.f:103` |
| urea concentration, non-band | `CNHUA=ZNHUFA/BKVL`, or `/VOLW` in a layer without soil | `solute.f:181-188` |
| hydrolysis rate, non-band | `RSNUA=min(ZNHUFA, SPNHU*TOQCK*CNHUA/(CNHUA+DUKD)*TFNQ)*(1-ZNHUI)`, `SPNHU=0.1` | `solute.f:189-191`, `solute.f:101` |
| hydrolysis rate, band | the same with the banded urea `ZNHUFB` | `solute.f:202-212` |

Hydrolysis needs microbial activity (`TOQCK`) and its temperature factor `TFNQ` from `NITRO`, and is the only temperature-dependent process in `SOLUTE`. Its product is counted as NH3, not NH4: it is added to the NH3 concentration (`f77src/ecosys_core/solute.f:276`) and to the NH3 flux `TRN3S` (`f77src/ecosys_core/solute.f:3556-3557`), and becomes NH4 through the speciation below. In the litter the inhibitor decline is also multiplied by `TFNQ**0.25` and the urea concentration uses the litter mass (`f77src/ecosys_core/solute.f:3607-3633`).

## Fertilizer dissolution

Fertilizer pools dissolve first-order each hour, the rate scaled by the water content `THETW` (`f77src/ecosys_core/solute.f:244-259`):

| Pool | Rate into non-band | Rate into band | Constant |
|---|---|---|---|
| broadcast NH4 `ZNH4FA` | `SPNH4*ZNH4FA*VLNH4*THETW` | `SPNH4*ZNH4FA*VLNHB*THETW` | `SPNH4=1.0` |
| broadcast NH3 `ZNH3FA` | `SPNH3*ZNH3FA*VLNH4` (no water factor) | `SPNH3*ZNH3FA*VLNHB` | `SPNH3=1.0` |
| broadcast urea | `RSNUA*VLNH4*THETW` | `RSNUA*VLNHB*THETW` | |
| broadcast NO3 `ZNO3FA` | `SPNO3*ZNO3FA*VLNO3*THETW` | `SPNO3*ZNO3FA*VLNOB*THETW` | `SPNO3=1.0` |
| banded NH4, NH3, urea, NO3 | none | `SPNH4*ZNH4FB*THETW`, `SPNH3*ZNH3FB`, `RSNUB*VLNHB*THETW`, `SPNO3*ZNO3FB*THETW` | |

The constants are at `f77src/ecosys_core/solute.f:101-102`. The pools are reduced by these rates (`f77src/ecosys_core/solute.f:3537-3544`) and the rates are added to the fluxes (`f77src/ecosys_core/solute.f:3553-3559`): NH4 to `TRN4S`, `TRN4B`; urea to the solution NH3 fluxes `TRN3S`, `TRN3B`; NO3 to `TRNO3`, `TRNOB`; and NH3 fertilizer to `TRN3G`, which `REDIST` adds to gaseous NH3 `ZNH3G` (`f77src/ecosys_core/redist.f:4773-4774`). The litter uses `THETWR=min(1, VOLW(0)/VOLWRX)` in place of `THETW` (`f77src/ecosys_core/solute.f:3654-3662`).

## NH4 and NH3 concentrations for the hour

`SOLUTE` folds this hour's other changes into the starting concentration before solving (`f77src/ecosys_core/solute.f:273-302`):

- `CN41 = ZNH4S/(14*VOLWNH) + RN4X`, with `RN4X=(-TUPNH4+XNH4S+14*RSN4AA)/(14*VOLWNH)`: root uptake, the net microbial change and NH4 fertilizer dissolution.
- `CN31 = ZNH3S/(14*VOLWNH) + RN3X`, with `RN3X=(-TUPN3S+14*RSNUAA)/(14*VOLWNH)`: root uptake of NH3 and urea hydrolysis.
- `XN41 = XN4/BKVLNH`, exchangeable NH4 per Mg of soil in the zone.

The band concentrations follow the same form with the band pools (`f77src/ecosys_core/solute.f:287-302`). Only the chemistry's own fluxes are returned; `REDIST` applies uptake and the microbial change separately (`f77src/ecosys_core/redist.f:4625-4630`).

## Gapon cation exchange

The exchanger holds `CCEC=XCEC/BKVLX` (`f77src/ecosys_core/solute.f:451-455`, `f77src/ecosys_core/solute.f:2667-2671`), the capacity fixed by `STARTE` from the soil-file `CEC` ([initial_soil_chemistry.md](initial_soil_chemistry.md)). Exchangeable Ca at equilibrium is

`XCAX = CCEC / (1 + [GKC4*NH4 (zone-weighted) + GKCH*H + GKCA*Al**(1/3) + GKCA*Fe**(1/3) + GKCM*Mg**(1/2) + GKCN*Na + GKCK*K] / Ca**(1/2))`

(`f77src/ecosys_core/solute.f:2986-2990` without the salt option, with concentrations; `f77src/ecosys_core/solute.f:1741-1745` with it, with activities). Each cation's equilibrium share is `XCAX` times its Gapon coefficient times its term, Ca's is `XCAX*Ca**(1/2)`, and all are rescaled by `FX=CCEC/XTLQ` so that they sum to the capacity (`f77src/ecosys_core/solute.f:2991-3008`, `f77src/ecosys_core/solute.f:1746-1770`); with the salt option the shares are then divided by the charge to give moles (`f77src/ecosys_core/solute.f:1765-1768`).

| Coefficient (soil-file row) | Pair | Notes |
|---|---|---|
| `GKC4` (38) | Ca-NH4 | the NH4 term is weighted by the zone fractions `VLNH4`, `VLNHB` |
| `GKCH` (39) | Ca-H | |
| `GKCA` (40) | Ca-Al | **also used for Fe**: there is no Ca-Fe coefficient (`solute.f:1744`, `solute.f:1750`, `solute.f:2989`, `solute.f:2995`) |
| `GKCM` (41) | Ca-Mg | |
| `GKCN` (42) | Ca-Na | |
| `GKCK` (43) | Ca-K | |

**Rates.** NH4 moves toward its equilibrium share by `RXN4=TADC*max(min((XN4Q-XN41)*NH4/XN4Q, NH4), -XN41)`, at most the solution NH4 adsorbed and at most the exchangeable NH4 released (`f77src/ecosys_core/solute.f:3015-3016`; `TADCX` and activities with the salt option, `f77src/ecosys_core/solute.f:1777-1778`); `TADC=5.0E-02` (`f77src/ecosys_core/solute.f:89`). Without the salt option NH4 is the only cation that moves: the other shares are computed only to fill the denominator. With it, H, Al, Fe, Ca, Mg, Na and K move by the same form, bounded above by their solution concentration (`f77src/ecosys_core/solute.f:1784-1790`).

Because Al, Fe and Ca in the reduced branch are the soil-file values at their solubility caps (`f77src/ecosys_core/solute.f:2674-2696`), and Mg, Na and K are the masses written by `STARTE` (`f77src/ecosys_core/solute.f:2684-2686`), the NH4 share of the exchanger in a no-salt run is set by the soil-file `CEC`, the six Gapon coefficients, `PH`, `CAL`, `CFE`, `CCA` and the starting `CMG`, `CNA`, `CKA`.

## NH4/NH3 speciation

NH4+ = NH3 + H+ with `DPN4=5.7E-07` mol m-3 (`f77src/ecosys_core/solute.f:51`):

- Without the salt option, `RNH4=(H*NH3-DPN4*NH4)/(DPN4+H)` (`f77src/ecosys_core/solute.f:3034-3043`), the exact shift to equilibrium at fixed H+, so the NH3 fraction is set by the soil-file pH every hour.
- With the salt option, the same expression with activities times `TSLX=0.5`, half the shift per hour (`f77src/ecosys_core/solute.f:1832-1841`), and the H+ released enters the H+ balance (`f77src/ecosys_core/solute.f:2118`) before H+ is reset to the pH value ([which_reactions_run_without_the_salt_option.md](which_reactions_run_without_the_salt_option.md)).

## Output fluxes

`RN4S=RNH4-RXN4` and `RN3S=-RNH4` (`f77src/ecosys_core/solute.f:3062-3065`, `f77src/ecosys_core/solute.f:2108-2111`) are multiplied by the zone water volume (`f77src/ecosys_core/solute.f:3098-3107`, `f77src/ecosys_core/solute.f:2517-2520`, `f77src/ecosys_core/solute.f:2574-2575`), the fertilizer terms added, and the N fluxes multiplied by 14 to g N (`f77src/ecosys_core/solute.f:3561-3569`). `REDIST` adds `TRN4S` and `TRN3S` to `ZNH4S` and `ZNH3S` (`f77src/ecosys_core/redist.f:4625-4630`) and `TRXN4` to `XN4` (`f77src/ecosys_core/redist.f:4684`).

## Surface litter exchanger

The litter has its own small exchanger and always runs the reduced form (`f77src/ecosys_core/solute.f:3664-3857`):

- capacity `CCEC0=COOH*ORGC(0)/BKVL(0)` with `COOH=2.5E-04` (`f77src/ecosys_core/solute.f:3820-3824`, `f77src/ecosys_core/solute.f:99`), carboxyl sites on litter carbon;
- the Gapon coefficients of the top soil layer `NU`, and only the NH4, H, Al, Fe and Ca terms (`f77src/ecosys_core/solute.f:3832-3841`), with Al, Fe and Ca at their solubility at the litter pH (`f77src/ecosys_core/solute.f:3729-3735`);
- `RXN4=TADC0*(XN4Q-XN41)` with `TADC0=TADC*1.0E-02=5.0E-04` and no bound (`f77src/ecosys_core/solute.f:3856`, `f77src/ecosys_core/solute.f:90`);
- NH4/NH3 by the exact shift (`f77src/ecosys_core/solute.f:3857`); the litter NH4 includes the microbial change and NH4 fertilizer but no root uptake (`f77src/ecosys_core/solute.f:3674-3677`).

## NH4 and NO3 fertilizer bands

A banded NH4 fertilizer (`IFNHB=1`, row width `ROWN>0`) occupies layers down to `DPNH4` (`f77src/ecosys_core/solute.f:3153-3154`). Its width grows by `0.5*sqrt(ZNSGL)*TORT` from at least 0.025 m up to the row width (`f77src/ecosys_core/solute.f:3163-3165`), its depth by the net vertical flow plus the same term (`f77src/ecosys_core/solute.f:3172-3185`), and its layer fraction is `VLNHB=min(0.999, WDNHB/ROWN*DPNHB/DLYR)` (`f77src/ecosys_core/solute.f:3194-3202`). When it grows, the same fraction of non-band NH4, NH3 and exchangeable NH4 moves into the band (`f77src/ecosys_core/solute.f:3209-3217`); when there is no band, the band pools are merged back (`f77src/ecosys_core/solute.f:3222-3231`). The NO3 band follows the same rules with `IFNOB`, `ROWO`, `DPNO3`, without the 0.025 m minimum, and carries NO2 with NO3 (`f77src/ecosys_core/solute.f:3241-3314`).

## Implications for calibration

1. The NH4 held on the exchanger is controlled by the soil-file `CEC` and `GKC4` against the other five Gapon coefficients and the fixed Al, Fe and Ca; none of these change during a run except where `REDIST` moves soil material between layers.
2. NH3, and therefore NH3 loss to the gas phase handled in transport, is fixed by the soil-file `PH` and `DPN4`; it does not respond to nitrification acidity, which is not computed ([index.md](index.md)).
3. Exchange moves 5 % per hour toward equilibrium, so pulses of mineral NH4 are buffered over about a day, not instantly.
