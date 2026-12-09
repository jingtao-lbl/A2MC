**Source pin:** ecosys commit 8e15619 (master)
**Scope:** What `trnsfrs.f` adds to solute transport when the salt option is on: the 49 salt and phosphate species, the compartments they live in, every transport pathway within and between cells and across the grid edge, the flux rules, the constants, and the hand-off to `REDIST`
**Last verified:** 2026-11-27

# Salt solute fluxes (`trnsfrs.f`)

`TRNSFRS` "calculates 3-dimensional fluxes of all soil salt solutes" (`f77src/ecosys_core/trnsfrs.f:1-4`). It runs only when the site file's `ISALTG` is non-zero and does nothing otherwise ([when_salt_and_erosion_run.md](when_salt_and_erosion_run.md)). It is the salt counterpart of `TRNSFR`, which always runs and moves the gases, the dissolved organic matter and the nutrient solutes (NH4, NH3, NO3, NO2, HPO4 and H2PO4, `f77src/ecosys_core/trnsfr.f:206`); that routine is documented in [04_gas_and_solute_transport](../04_gas_and_solute_transport/index.md). The two share one design: an hourly preparation, then `NPH` sub-steps per hour (`DO 30 M=1,NPH`, `f77src/ecosys_core/trnsfrs.f:1435`), with the water fluxes of each sub-step taken from `WATSUB`. This page documents what `TRNSFRS` adds rather than each of its 8,261 lines, because almost every block repeats one rule 41 or 49 times, once per species. The reactions that create and consume these species are in `SOLUTE`, documented in [08_soil_chemistry](../08_soil_chemistry/index.md).

## Which species it moves

The species are named by a code stem in the variable names; the legend is a comment repeated before each block (`f77src/ecosys_core/trnsfrs.f:340-348`). The labels below are copied from that comment as written, including its charge signs, some of which do not match the usual charge of the ion (for example `AlOH4+` for the aluminate ion); read charges from `SOLUTE`, not from this comment.

| Group | Code stems (soil micropore arrays) | Comment labels | Count |
|---|---|---|---|
| free ions | `ZAL2 ZFE2 ZHY2 ZCA2 ZMG2 ZNA2 ZKA2 ZOH2 ZSO42 ZHCO32 ZCL2 ZCO32` | Al3+, Fe3+, H+, Ca2+, Mg2+, Na+, K+, OH-, SO42-, HCO3-, Cl-, CO32- | 12 |
| Al and Fe hydroxy and sulfate complexes | `ZAL12 ZAL22 ZAL32 ZAL42 ZALS2 ZFE12 ZFE22 ZFE32 ZFE42 ZFES2` | AlOH2-, AlOH2-, AlOH3, AlOH4+, AlSO4+, FeOH2-, F3OH2-, FeOH3, FeOH4+, FeSO4+ | 10 |
| Ca, Mg, Na, K ion pairs | `ZCAO2 ZCAC2 ZCAH2 ZCAS2 ZMGO2 ZMGC2 ZMGH2 ZMGS2 ZNAC2 ZNAS2 ZKAS2` | CaOH, CaCO3, CaHCO3-, CaSO4, MgOH, MgCO3, MgHCO3-, MgSO4, NaCO3-, NaSO4-, KSO4- | 11 |
| phosphate species, non-band | `H0PO42 H3PO42 ZFE1P2 ZFE2P2 ZCA0P2 ZCA1P2 ZCA2P2 ZMG1P2` | PO43-, H3PO4, FeHPO42-, F1H2PO4-, CaPO4-, CaHPO4, CaH2PO4+, MgHPO4 | 8 |
| the same phosphate species, band | `H0POB2 H3POB2 ZF1PB2 ZF2PB2 ZC0PB2 ZC1PB2 ZC2PB2 ZM1PB2` | as above, in the fertilizer band | 8 |

The soil micropore arrays are declared at `f77src/ecosys_core/trnsfrs.f:35-51`, the snowpack arrays (41 species, no band) at `f77src/ecosys_core/trnsfrs.f:69-82` and the macropore arrays (49 species) at `f77src/ecosys_core/trnsfrs.f:83-99`. The "band" is the fraction of a soil layer occupied by banded fertilizer: each phosphate flux into the soil is split between the non-band and band pools by the layer's volume fractions `VLPO4` and `VLPOB` (comment at `f77src/ecosys_core/trnsfrs.f:4618-4619`; for example `f77src/ecosys_core/trnsfrs.f:4677-4692`). The comment also lists CO2 and COOH-, but `TRNSFRS` has no array for either; CO2 is moved by `TRNSFR`. The main phosphate ions HPO4 and H2PO4 are also not here: they belong to `TRNSFR` with or without salt.

## Where the species live

| Compartment | Index | Arrays | Notes |
|---|---|---|---|
| snowpack layers | `L=1..JS` | `Z*W2`, for example `ZALW2` | receive snowfall and rain on snow, pass solutes down with meltwater |
| surface litter (residue) | layer `0` of the micropore arrays | `ZAL2(0,NY,NX)` | receives rain without snow; source of the solutes in overland flow |
| soil micropores | `L=NU..NL` | `ZAL2(L,NY,NX)`, band `H0POB2(L,NY,NX)` | matrix water |
| soil macropores | `L=NU..NL` | `ZALH2(L,NY,NX)` | preferential-flow water |

These `*2` arrays are working copies taken once per hour (`f77src/ecosys_core/trnsfrs.f:1314-1428`) and updated at the end of every sub-step (`f77src/ecosys_core/trnsfrs.f:7905-8255`), so later sub-steps see the earlier ones. The model's real state is changed only by `REDIST`, from the hourly accumulators (next section but one).

## Pathways, in the order the code computes them

| # | Pathway | Lines | How it moves |
|---|---|---|---|
| 1 | deposition to the snowpack, when there is snowfall or rain on an existing snowpack | `f77src/ecosys_core/trnsfrs.f:333-532` | water flux to the snowpack from rain `FLQGQ` and irrigation `FLQGI` times the rain and irrigation concentrations, for example `XALBLS=FLQGQ*CALR+FLQGI*CALQ` (`f77src/ecosys_core/trnsfrs.f:354-355`); nothing reaches litter or soil in this case |
| 2 | deposition to the litter and the soil surface, when it rains or is irrigated and there is no snowpack | `f77src/ecosys_core/trnsfrs.f:533-777` | `FLQRQ`, `FLQRI` into the litter (layer 0) and `FLQGQ`, `FLQGI` into the surface soil layer `NU` (`f77src/ecosys_core/trnsfrs.f:537-538`, `f77src/ecosys_core/trnsfrs.f:601-602`, `f77src/ecosys_core/trnsfrs.f:683-684`); phosphate split by `VLPO4` and `VLPOB` (`f77src/ecosys_core/trnsfrs.f:749-750`) |
| 3 | reaction sources and sinks from `SOLUTE` | `f77src/ecosys_core/trnsfrs.f:1123-1179`, applied each sub-step at `f77src/ecosys_core/trnsfrs.f:1673-1737` | the hourly transformations `TR*` divided over the sub-steps, for example `RZAL2=-TRAL*XNPH` (`f77src/ecosys_core/trnsfrs.f:1130`) |
| 4 | subsurface irrigation | `f77src/ecosys_core/trnsfrs.f:1180-1293` | subsurface water flux `FLU` times the irrigation concentrations (`f77src/ecosys_core/trnsfrs.f:1189-1192`) |
| 5 | snowmelt down the snowpack | `f77src/ecosys_core/trnsfrs.f:1738-1884` | fraction `min(1, FLQWM/VOLWSL)` of each layer's solute moves to the layer below (`f77src/ecosys_core/trnsfrs.f:1752-1758`) |
| 6 | snowpack discharge to the litter and the soil surface | `f77src/ecosys_core/trnsfrs.f:1885-2093` | split by the water fluxes to litter `FLQRM` and to soil micropores and macropores `FLQSM+FLQHM` (`f77src/ecosys_core/trnsfrs.f:1897-1899`) |
| 7 | litter to and from the soil surface | convective `f77src/ecosys_core/trnsfrs.f:2094-2254`, diffusive `f77src/ecosys_core/trnsfrs.f:2255-2558` | convective with the water flux from `WATSUB`, in whichever direction it goes (`f77src/ecosys_core/trnsfrs.f:2121-2127`, `f77src/ecosys_core/trnsfrs.f:2200-2202`); diffusive from the concentration difference |
| 8 | macropores to and from micropores, surface layer | `f77src/ecosys_core/trnsfrs.f:2831-3478` | convective with the macropore-micropore water transfer `FINHM` (`f77src/ecosys_core/trnsfrs.f:2852-2859`); diffusive over a macropore volume capped at `XFRS*VOLT` (`f77src/ecosys_core/trnsfrs.f:3077-3079`) |
| 9 | overland flow to neighbouring cells | `f77src/ecosys_core/trnsfrs.f:3479-3994` | see "Between cells" below |
| 10 | snow drift to neighbouring cells | `f77src/ecosys_core/trnsfrs.f:3995-4209` | with the snow transfer `QSM` from `WATSUB` (comment at `f77src/ecosys_core/trnsfrs.f:3997`) |
| 11 | soil water between cells and between layers, micropores | convective `f77src/ecosys_core/trnsfrs.f:4274-4421`, diffusive `f77src/ecosys_core/trnsfrs.f:4422-4744` | see the flux rules below |
| 12 | the same, macropores | convective `f77src/ecosys_core/trnsfrs.f:4745-5052`, diffusive `f77src/ecosys_core/trnsfrs.f:5053-5326` | as for micropores, with the macropore water flux and volume |
| 13 | macropores to and from micropores, every soil layer | `f77src/ecosys_core/trnsfrs.f:5558-6304` | as pathway 8 (`XFRS` cap at `f77src/ecosys_core/trnsfrs.f:5808`) |
| 14 | the grid edges and the bottom of each column | `f77src/ecosys_core/trnsfrs.f:6309-7139` | see "Across the grid edge" below |
| 15 | net flux per cell, then the sub-step update | `f77src/ecosys_core/trnsfrs.f:7140-7898`, `f77src/ecosys_core/trnsfrs.f:7905-8255` | sums inflows and outflows per compartment; adds them to the working copies |

## Flux rules

**Convective (advective) flux.** A solute leaves a compartment in proportion to the fraction of that compartment's water that moves in the sub-step, capped at `VFLWX=0.5`, times the solute content: in the micropores of the destination cell for a flow towards the current cell, `VFLW=min(0, max(-VFLWX, FLWM/VOLWM))` and `RFLAL=VFLW*max(0, ZAL2)` (`f77src/ecosys_core/trnsfrs.f:4364-4371`). The same rule moves solutes with runoff, litter water and macropore water (`f77src/ecosys_core/trnsfrs.f:3505-3510`, `f77src/ecosys_core/trnsfrs.f:2123-2127`, `f77src/ecosys_core/trnsfrs.f:2856-2859`). When the source has no water the fraction is set to the cap itself (`f77src/ecosys_core/trnsfrs.f:3507-3508`).

**Diffusive and dispersive flux.** Between two soil compartments the conductance is $DIF = (D_s \cdot TORTL + DISPN) \cdot XDPTH$, where $TORTL$ is the thickness-weighted micropore tortuosity of the two layers, $DISPN = DISP \cdot \min(VFLWX, |FLWM/AREA|)$ is a dispersion term proportional to the water flux, and $XDPTH$ is cross-sectional area over distance (`f77src/ecosys_core/trnsfrs.f:4621-4639`); the flux is $DIF$ times the concentration difference, for example `DFVAL=DIFAL*(CAL1-CAL2)` (`f77src/ecosys_core/trnsfrs.f:4644`). There are 13 diffusivities `*SGL2`, one per free ion plus one for phosphate. Every complex and ion pair is moved with the diffusivity of its metal: the Al complexes with `DIFAL`, the Fe complexes with `DIFFE`, the Ca, Mg, Na and K pairs with `DIFCA`, `DIFMG`, `DIFNA`, `DIFKA` (`f77src/ecosys_core/trnsfrs.f:4656-4676`). All eight phosphate species use `DIFPO`, weighted by the band and non-band fractions (`f77src/ecosys_core/trnsfrs.f:4677-4692`).

**Diffusivities.** `HOUR1` sets each salt diffusivity, only when the salt option is on, as a constant times the temperature factor `TFACL=(TKS/298.15)**6` (`f77src/ecosys_core/hour1.f:1774`, `f77src/ecosys_core/hour1.f:1797-1809`); `TRNSFRS` divides it over the sub-steps (`f77src/ecosys_core/trnsfrs.f:1294-1313`).

## Between cells

On a grid of columns `NHW..NHE` and rows `NVN..NVS`, each cell exchanges with its east neighbour (`N=1`), its south neighbour (`N=2`) and the layer below (`N=3`); fluxes towards the west and north are handled from the neighbour's side or, for overland flow, with a second index `NN` (`f77src/ecosys_core/trnsfrs.f:3597-3618`, `f77src/ecosys_core/trnsfrs.f:4223-4248`). For a five-cell hillslope transect in one row, everything lateral is east-west. What moves:

| What | Lines | Driven by | Honours `NCNG=3`? |
|---|---|---|---|
| salt in overland flow | `f77src/ecosys_core/trnsfrs.f:3479-3994` | the litter-layer solutes, `RQRAL0=VFLW*ZAL2(0)` with `VFLW=min(VFLWX, QRM/VOLWM(0))` (`f77src/ecosys_core/trnsfrs.f:3504-3510`), split among the downhill neighbours by their share of the runoff, `FQRM=QRMN/QRM` (`f77src/ecosys_core/trnsfrs.f:3637-3640`) | no; the loop is `N=1,2` (`f77src/ecosys_core/trnsfrs.f:3597`) |
| salt in drifting snow | `f77src/ecosys_core/trnsfrs.f:3995-4209` | the snow transfer from `WATSUB` | no |
| salt in micropore and macropore water | `f77src/ecosys_core/trnsfrs.f:4210-5557` | the `WATSUB` water fluxes `FLWM` and the concentration differences, convective plus diffusive | yes; the loop starts at `N=NCN` (`f77src/ecosys_core/trnsfrs.f:4223`) |

The destination layer of a lateral flux is the first layer at or below the source layer's index that has soil volume in the neighbour (`f77src/ecosys_core/trnsfrs.f:4249-4255`), so cells with different layer structures still connect.

## Across the grid edge

The edge loop visits each cell and layer and acts only on a face at the edge of the grid (east if `NX=NHE`, and so on) or on the bottom of the column (`f77src/ecosys_core/trnsfrs.f:6325-6424`).

| Face and flow | Salt carried | Lines |
|---|---|---|
| surface runoff leaving | the runoff's own concentration, only if the edge's `IRCHG` flag is 1, its site-file runoff factor `RCHQ` is non-zero and there is runoff | `f77src/ecosys_core/trnsfrs.f:6445-6447`, `f77src/ecosys_core/trnsfrs.f:6491-6505` |
| surface runon entering | none: the flux is set to zero | `f77src/ecosys_core/trnsfrs.f:6586-6600` |
| snow across an edge | none | `f77src/ecosys_core/trnsfrs.f:6677-6690` |
| micropore water leaving (lateral or bottom drainage) | the layer's concentration, convective | `f77src/ecosys_core/trnsfrs.f:6724-6752` |
| micropore water entering | the layer's initial soil-solution concentrations `C*U` | `f77src/ecosys_core/trnsfrs.f:6817-6834` |
| macropore water leaving | the macropore concentration | `f77src/ecosys_core/trnsfrs.f:6887-6976` |
| macropore water entering | none | `f77src/ecosys_core/trnsfrs.f:6977-6985` |

The lateral subsurface faces are skipped when `NCNG=3` and the bottom face never is (`f77src/ecosys_core/trnsfrs.f:6742`); the surface runoff faces have no such test (`f77src/ecosys_core/trnsfrs.f:6445-6447`). The inflow concentrations `C*U` are set once, by `STARTE`, at the start of a run that does not resume from a checkpoint (`f77src/ecosys_core/starte.f:1647-1660`); a boundary inflow therefore keeps the soil's initial composition for the whole run. The runoff edge flags and factors come from the site file ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)).

## Hand-off to REDIST

Each pathway also adds its sub-step flux to an hourly accumulator, the arrays prefixed `X` ("accumulate hourly fluxes for use in redist.f", for example `XQRAL` at `f77src/ecosys_core/trnsfrs.f:3681-3686` and the edge fluxes at `f77src/ecosys_core/trnsfrs.f:7031`). `HOUR1` zeroes them at the start of each hour when the salt option is on (`f77src/ecosys_core/hour1.f:378-386`), and `REDIST` applies them to the state, for example the salt and phosphate lost in runoff across the edge (`f77src/ecosys_core/redist.f:635-660`). The daily total salt discharge reaches the output as `TTL_SALT_DISCHG` ([transect_and_multicell_output.md](../11_outputs_and_checkpoints/transect_and_multicell_output.md)).

## Inputs that drive it

| Input | What it sets | Where documented |
|---|---|---|
| weather file record 4: pH and the Al, Fe, Ca, Mg, Na, K, SO4 and Cl concentrations in precipitation | the rain concentrations (`f77src/ecosys_core/reads.f:230-232`, `f77src/ecosys_core/reads.f:705`), converted by `STARTE` into the free-ion and ion-pair concentrations used in pathway 1 and 2 (`f77src/ecosys_core/starte.f:1537-1591`) | [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
| irrigation file solute concentrations | `C*Q` for surface and subsurface irrigation (`f77src/ecosys_core/starte.f:1592-1646`) | [management_files.md](../02_inputs_and_initialization/management_files.md) |
| soil file solute rows `CAL`, `CFE`, `CCA`, `CMG`, `CNA`, `CKA`, `CSO4`, `CCL` | the initial soil solution and the boundary inflow concentrations `C*U` | [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| options file `NPX` | the number of sub-steps per hour `NPH` | [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |

## Hard-coded constants

| Name | Value | Where | What it controls |
|---|---|---|---|
| `VFLWX` | 0.5 | `f77src/ecosys_core/trnsfrs.f:324` | largest fraction of a compartment's water, and of its solute, that can leave in one sub-step; also caps the dispersion velocity (`f77src/ecosys_core/trnsfrs.f:4625-4626`) |
| `XFRS` | 0.05 | `f77src/ecosys_core/trnsfrs.f:324` | fraction of the layer volume `VOLT` used as the largest macropore volume in macropore-micropore diffusion (`f77src/ecosys_core/trnsfrs.f:3078`, `f77src/ecosys_core/trnsfrs.f:5808`) |
| `ALSG FESG HYSG CASG GMSG ANSG AKSG OHSG C3SG HCSG SOSG CLSX` | 5.0E-06 m2 h-1 each | `f77src/ecosys_core/hour1.f:76-78` | aqueous diffusivity of the 12 free salt ions at 25 °C (units from the comment at `f77src/ecosys_core/hour1.f:65`) |
| `POSG` | 3.00E-06 m2 h-1 | `f77src/ecosys_core/hour1.f:74` | phosphate diffusivity, used for all eight phosphate species here |
| exponent of `TFACL` | 6 | `f77src/ecosys_core/hour1.f:1774` | temperature correction `(TKS/298.15)**6` |

## What this means for a run without the salt option

None of the 49 species above moves. The soil file's solute rows are still read, and with the salt option off the soil chemistry is the reduced set in the `ELSE` branch of `SOLUTE` (`f77src/ecosys_core/solute.f:2653`). Of the phosphate, only HPO4 and H2PO4 exist as transported species, moved by `TRNSFR`. The salt diffusivities are not computed (`f77src/ecosys_core/hour1.f:1797`) and the salt accumulators are not reset (`f77src/ecosys_core/hour1.f:378`), which does not matter because nothing reads them.
