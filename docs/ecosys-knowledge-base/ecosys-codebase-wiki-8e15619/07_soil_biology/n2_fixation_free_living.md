**Source pin:** ecosys commit 8e15619 (master)
**Scope:** free-living (non-symbiotic) N2 fixation by soil and litter microbes in `NITRO`: which groups fix, the rate equation, its C cost, what limits it, where the fixed N goes and how it reaches the output files
**Last verified:** 2026-11-27

# Free-living N2 fixation

Two of the seven heterotrophic functional groups fix N2: group 6, the aerobic N2 fixers, and group 7, the acetogenic (anaerobic) N2 fixers (f77src/ecosys_core/nitro.f:696-698, f77src/ecosys_core/nitro.f:781-782, f77src/ecosys_core/nitro.f:2111). Both exist in every heterotrophic substrate-microbe complex (`K=0..4`: woody litter, non-woody litter, manure, POC, humus) of every soil layer, and in complexes 0 to 2 of the surface residue layer (see [organic_matter_pools_and_decomposition.md](organic_matter_pools_and_decomposition.md) for the complexes). Symbiotic fixation in root nodules is a different process, computed by the plant routines and summed by `EXTRACT` as `TUPNF` (f77src/ecosys_core/extract.f:263-270; see [extract_plant_soil_exchange.md](extract_plant_soil_exchange.md) and `09b_plant_growth_nutrients_roots_and_turnover/` (symbiotic_n2_fixation.md) and `10_plant_exchange/`).

## Gate: microbial only, no plant flag

The fixation block runs under `IF(K.LE.4.AND.(N.EQ.6.OR.N.EQ.7))` (f77src/ecosys_core/nitro.f:2127), inside the branch taken only when the group has active biomass, `OMA(N,K)>0` (f77src/ecosys_core/nitro.f:539; the zeroing branch for no biomass is at f77src/ecosys_core/nitro.f:2386-2404). No plant variable, PFT flag or nodule state appears in the condition or the rate. Re-verified at this commit: the fixation code is at f77src/ecosys_core/nitro.f:2111-2148 and accumulates to `XN2GS` at f77src/ecosys_core/nitro.f:3530 (comment at f77src/ecosys_core/nitro.f:3516). Line 146 of this commit is the comment naming the aerobic and anaerobic fixation efficiencies `N2X`, `N2Y`, not the `XN2GS` assignment.

## Rate equation

For group `N` in complex `K` (f77src/ecosys_core/nitro.f:2128-2137):

$$\mathrm{RGN2P}=\frac{\max\left(0,\ \mathrm{OMC}(3)\cdot\mathrm{CNOMC}(3)-\mathrm{OMN}(3)\right)}{\mathrm{EN2F}(N)}$$

$$\mathrm{RGN2F}=\min\left(\frac{\mathrm{RGOMT}\cdot\mathrm{RGN2P}}{\mathrm{RGOMT}+\mathrm{RGN2P}}\cdot\frac{\mathrm{CZ2GS}}{\mathrm{CZ2GS}+\mathrm{ZFKM}},\ \mathrm{OMGR}\cdot\mathrm{OMC}(3)\right)\quad\text{if }\mathrm{RGOMT}>0,\ \text{else }0$$

$$\mathrm{RN2FX}=\mathrm{RGN2F}\cdot\mathrm{EN2F}(N)$$

| Symbol | Meaning (source comment) | Value | Source |
|---|---|---|---|
| `RGN2P` | respiration needed to meet the N2 fixation demand | computed | f77src/ecosys_core/nitro.f:2116, f77src/ecosys_core/nitro.f:2128-2129 |
| `OMC(3)`, `OMN(3)` | nonstructural microbial C, N of the group | state | f77src/ecosys_core/nitro.f:2117 |
| `CNOMC(3)` | maximum microbial N:C of the nonstructural pool | 0.1755 (groups 6, 7 are not fungi) | f77src/ecosys_core/starts.f:219-225 |
| `EN2F(N)` | N2 fixation yield per unit C respired | 0 for groups 1-5, `EN2X` for 6, `EN2Y` for 7 | f77src/ecosys_core/nitro.f:181 |
| `EN2X` | aerobic fixation, `GO2X/GN2X` | 37.5/187.5 = 0.200 g N g-1 C | f77src/ecosys_core/nitro.f:146, f77src/ecosys_core/nitro.f:152-154 |
| `EN2Y` | anaerobic fixation, `GCHX/GN2X` | 4.50/187.5 = 0.024 g N g-1 C | f77src/ecosys_core/nitro.f:146, f77src/ecosys_core/nitro.f:152-154 |
| `GN2X` | free energy needed to reduce N2 to NH3 | 187.5 kJ g-1 N | f77src/ecosys_core/nitro.f:144, f77src/ecosys_core/nitro.f:154 |
| `RGOMT` | growth respiration, total respiration above maintenance | computed | f77src/ecosys_core/nitro.f:2108 |
| `CZ2GS` | aqueous N2 concentration | state | f77src/ecosys_core/nitro.f:2122 |
| `ZFKM` | Km for N2 uptake by diazotrophs | 0.14 g N m-3 | f77src/ecosys_core/nitro.f:114, f77src/ecosys_core/nitro.f:131 |
| `OMGR` | rate constant for nonstructural to structural C; here the cap on fixation respiration | 0.25 h-1 | f77src/ecosys_core/nitro.f:74-75, f77src/ecosys_core/nitro.f:89, f77src/ecosys_core/nitro.f:2124 |

Reading the equation: the fixation demand is the group's own nonstructural N deficit relative to its maximum N:C, converted to the respiration it would cost. Fixation respiration is the "parallel" combination `RGOMT*RGN2P/(RGOMT+RGN2P)` of what the group can spend (its growth respiration) and what it needs, which is always below both, scaled by N2 availability and capped at one quarter of the nonstructural C per hour. With `EN2X=0.2`, an aerobic fixer gains 0.2 g N for each g C respired for fixation; the fermentative fixer gains 0.024, so it fixes about eight times less N per unit C.

## The C cost

`RGOMT` is computed before fixation (f77src/ecosys_core/nitro.f:2108), and fixation respiration is then treated as respiration in addition to `RGOMO`. Substrate uptake counts `RGN2F` one to one and grosses up only the remainder of growth respiration by the growth efficiency (f77src/ecosys_core/nitro.f:2169-2170):

$$\mathrm{CGOMX}=\min(\mathrm{RMOMT},\mathrm{RGOMO})+\mathrm{RGN2F}+\frac{\mathrm{RGOMT}-\mathrm{RGN2F}}{\mathrm{ECHZ}}$$

The net C added to the nonstructural pool is `CGOMC-RGOMO-RGOMD-RGN2F`, and `RGN2F` is added to the group's CO2 emission `RCO2X` (f77src/ecosys_core/nitro.f:3274-3275). Compared with the same `RGOMO` and no fixation, the algebra gives: uptake changes by `RGN2F*(1-1/ECHZ)` (a decrease, since `ECHZ<1`), CO2 rises by `RGN2F`, and the net C gain falls by `RGN2F/ECHZ`. The growth efficiencies of the fixers already include a higher growth energy requirement, `EOMN=75.0` kJ g-1 C against 25.0 for aerobic bacteria, so `ENFX=0.667` for group 6 (f77src/ecosys_core/nitro.f:151-157, f77src/ecosys_core/nitro.f:711-712), and group 7's fermentation efficiency is bounded below by `ENFX` (f77src/ecosys_core/nitro.f:801-803).

## What limits fixation

Fixation needs `RGOMT>0`, respiration above maintenance (f77src/ecosys_core/nitro.f:2130), so every control on the group's respiration controls fixation:

| Control | How it enters | Source |
|---|---|---|
| DOC and acetate supply | `COQC/(COQC+OQKM)`, `COQA/(COQA+OQKA)` and the group's competitive share `FOQC`, `FOQA` of last hour's demand | f77src/ecosys_core/nitro.f:629-641, f77src/ecosys_core/nitro.f:728-737 |
| temperature | `TFNX` in respiration; `TFNY` in the maintenance subtracted from it | f77src/ecosys_core/nitro.f:243-249, f77src/ecosys_core/nitro.f:732, f77src/ecosys_core/nitro.f:2097 |
| water potential | `WFNG=exp(0.2*PSISM)` in respiration capacity | f77src/ecosys_core/nitro.f:527, f77src/ecosys_core/nitro.f:731 |
| O2, group 6 | actual respiration `RGOMO=RGOMP*WFN`, with `WFN` the achieved fraction of O2 demand | f77src/ecosys_core/nitro.f:1243, f77src/ecosys_core/nitro.f:1340, f77src/ecosys_core/nitro.f:1372 |
| O2, group 7 | respiration multiplied by the O2 inhibition `OXYI=1-1/(1+exp(-COXYS+2.5))`, no `WFN` | f77src/ecosys_core/nitro.f:256, f77src/ecosys_core/nitro.f:821, f77src/ecosys_core/nitro.f:1382-1384 |
| N and P status | `FCNP=min(FCN,FCP)` multiplies respiration capacity, so an N-poor fixer respires down to half its N-replete rate | f77src/ecosys_core/nitro.f:382-384, f77src/ecosys_core/nitro.f:731 |
| pH | maintenance multiplier `FPH=1+max(0,0.25*(6.5-pH))` raises the maintenance subtracted before `RGOMT` | f77src/ecosys_core/nitro.f:2096-2098 |
| N2 | `CZ2GS/(CZ2GS+ZFKM)` | f77src/ecosys_core/nitro.f:2132 |
| biomass | rate scales with active biomass `OMA=OMC(1)/FL(1)` through respiration, and with `OMC(3)` through the cap | f77src/ecosys_core/nitro.f:381, f77src/ecosys_core/nitro.f:2133 |

The environmental functions are defined on [environmental_controls_and_rate_constants.md](environmental_controls_and_rate_constants.md).

Fixers also take up NH4 and NO3 like every other group. Their mineral N uptake and their fixation demand are both computed from the same nonstructural N deficit at the start of the hour (f77src/ecosys_core/nitro.f:1750, f77src/ecosys_core/nitro.f:2128-2129), and the fixation demand does not subtract the mineral N taken in the same hour; a debug line that prints both is commented out (f77src/ecosys_core/nitro.f:2138-2144). In a soil with available NH4 the two supplies therefore overlap within one hour, and the deficit of the next hour is smaller. Fixers start with 2.5 percent each of heterotrophic biomass in every complex (`OMCF(6)=OMCF(7)=0.025`, f77src/ecosys_core/starts.f:50), and their share afterwards is set by their own growth.

## Where the fixed N goes

| Step | Code | Source |
|---|---|---|
| into the group's nonstructural N | `OMN(3)=OMN(3)+CGOMN+RINH4+RINB4+RINO3+RINB3+RN2FX` | f77src/ecosys_core/nitro.f:3286-3287 |
| layer total | `TRN2F=TRN2F+RN2FX(N,K)` over all groups and complexes | f77src/ecosys_core/nitro.f:3374, f77src/ecosys_core/nitro.f:3387 |
| export | `XN2GS(L)=TRN2F`, "total N2 fixation" | f77src/ecosys_core/nitro.f:3516-3518, f77src/ecosys_core/nitro.f:3530 |
| aqueous N2 sink during transport | `RNGSK2=(RN2G+XN2GS+TUPNF)*XNPG` per gas sub-step | f77src/ecosys_core/trnsfr.f:232, f77src/ecosys_core/trnsfr.f:645, f77src/ecosys_core/trnsfr.f:670 |
| aqueous N2 state | `Z2GS` decreases by `XN2GS` | f77src/ecosys_core/redist.f:3796, f77src/ecosys_core/redist.f:4607-4609 |
| annual accumulator | `UN2GS=UN2GS+XN2GS(L)`, residue layer and every soil layer | f77src/ecosys_core/redist.f:3657, f77src/ecosys_core/redist.f:4497 |
| reset | day 1 of each year | f77src/ecosys_core/day.f:82-83, f77src/ecosys_core/day.f:116 |
| output | daily soil N column `N2_FIXN`, `UN2GS/AREA` | f77src/ecosys_core/fouts.f:422, f77src/ecosys_core/outsd.f:185 |

So the `N2_FIXN` column of the daily soil N output is cumulative free-living fixation since 1 January, in g N m-2; it does not include symbiotic fixation, which leaves the aqueous N2 pool through `TUPNF` (f77src/ecosys_core/trnsfr.f:670). Fixed N becomes available to plants only after the fixers' own nonstructural N exceeds `CNOMC(3)*OMC(3)` and is released as NH4 (see [nitrogen_and_phosphorus_transformations.md](nitrogen_and_phosphorus_transformations.md)) or after their biomass dies and decomposes.

## Calibration note

Every constant in this process is hard-coded: `EN2F` in a DATA statement, `GN2X`, `GO2X`, `GCHX`, `ZFKM`, `OMGR`, `EOMN` in PARAMETER statements (f77src/ecosys_core/nitro.f:86-91, f77src/ecosys_core/nitro.f:126-133, f77src/ecosys_core/nitro.f:151-158, f77src/ecosys_core/nitro.f:181), and the initial group shares `OMCF` in a DATA statement (f77src/ecosys_core/starts.f:50). None is read from an input file (the input readers are documented in `02_inputs_and_initialization/`). Changing free-living fixation is therefore a source change, not a parameter-file edit. The input-side levers that move it are those that move DOC supply, temperature, water and O2 in the layers where the fixers live: litter and soil organic matter inputs, texture and the site's mean annual temperature through the thermal offset (`02_inputs_and_initialization/`, and [environmental_controls_and_rate_constants.md](environmental_controls_and_rate_constants.md)).
