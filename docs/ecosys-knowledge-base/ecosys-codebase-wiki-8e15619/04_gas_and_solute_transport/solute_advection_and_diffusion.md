**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Subsurface solute transport in `trnsfr.f`: advection with micropore and macropore water flux, aqueous diffusion and dispersion between layers and cells, band and non-band pools, macropore-micropore exchange, subsurface irrigation, sinks, and the working-copy update
**Last verified:** 2026-11-27

# Solute advection and diffusion

One block of code computes every subsurface solute flux, vertical and lateral alike: it loops over layers `L=1..NL` (`f77src/ecosys_core/trnsfr.f:3150`) and, for each layer, over the directions `N=NCN..3` toward the east neighbour (`N=1`), the south neighbour (`N=2`) and the layer below (`N=3`) (`f77src/ecosys_core/trnsfr.f:3157-3182`). How that pairing works across cells, and its sign convention, is on [lateral_transport_between_cells.md](lateral_transport_between_cells.md); this page describes what happens across one face between a source cell-layer `(N3,N2,N1)` and a destination `(N6,N5,N4)` (`f77src/ecosys_core/trnsfr.f:3146-3147`). The solute part runs only on a new water sub-step, inside `IF(M.NE.MX)` (`f77src/ecosys_core/trnsfr.f:3205`, closed at `f77src/ecosys_core/trnsfr.f:4447`), and only if the source has soil volume and both layers lie between the top layer `NUM` and the bottom layer `NL` (`f77src/ecosys_core/trnsfr.f:3202-3204`).

## The dissolved pools

Each layer carries three water compartments, and the mineral N and P species are split again into a non-band and a fertilizer-band share whose volume fractions are `VLNH4`, `VLNO3`, `VLPO4` and `VLNHB`, `VLNOB`, `VLPOB` (`f77src/ecosys_core/trnsfr.f:717-718`).

| Pool | Working copies | Citation |
|---|---|---|
| dissolved gases in micropores | `CO2S2`, `CH4S2`, `OXYS2`, `Z2GS2`, `Z2OS2`, `H2GS2` | `f77src/ecosys_core/trnsfr.f:795`, `f77src/ecosys_core/trnsfr.f:812-817` |
| DOC, DON, DOP, acetate in micropores, per organic complex `K=0..4` | `OQC2`, `OQN2`, `OQP2`, `OQA2` | `f77src/ecosys_core/trnsfr.f:796`, `f77src/ecosys_core/trnsfr.f:818-822` |
| NH4, NH3, NO3, NO2, HPO4, H2PO4 in non-band micropores | `ZNH4S2`, `ZNH3S2`, `ZNO3S2`, `ZNO2S2`, `H1PO42`, `H2PO42` | `f77src/ecosys_core/trnsfr.f:799`, `f77src/ecosys_core/trnsfr.f:833-838` |
| the same six in band micropores | `ZNH4B2`, `ZNH3B2`, `ZNO3B2`, `ZNO2B2`, `H1POB2`, `H2POB2` | `f77src/ecosys_core/trnsfr.f:800`, `f77src/ecosys_core/trnsfr.f:839-844` |
| dissolved gases, organics, non-band and band mineral species in macropores | `CO2SH2` ... `H2GSH2`, `OQCH2` ... `OQAH2`, `ZNH4H2` ... `H2P4H2`, `ZN4BH2` ... `H2PBH2` | `f77src/ecosys_core/trnsfr.f:801-803`, `f77src/ecosys_core/trnsfr.f:823-826`, `f77src/ecosys_core/trnsfr.f:845-862` |

The organic index `K` runs over the five complexes of `nitro.f`: 0 woody litter, 1 non-woody litter, 2 manure, 3 particulate organic C, 4 humus (`f77src/ecosys_core/nitro.f:169-170`; see `07_soil_biology`).

## Advection in micropores

The water flux across the face is `FLWM(M,N,N6,N5,N4)`, stored at the destination and positive from source to destination (`f77src/ecosys_core/trnsfr.f:3264`, `f77src/ecosys_core/trnsfr.f:3273`). The scheme is first-order upwind with a cap on the fraction of the upwind content that can move in one step.

| Water flux | Fraction moved `VFLW` | Content moved | Citation |
|---|---|---|---|
| `FLWM > 0` (source to destination) | `MAX(0, MIN(VFLWX, FLWM/VOLWM(source)))`, or `VFLWX` if the source holds no water | `VFLW * MAX(0, content(source))` | `f77src/ecosys_core/trnsfr.f:3273-3303` |
| `FLWM <= 0` (destination to source) | `MIN(0, MAX(-VFLWX, FLWM/VOLWM(destination)))`, or `-VFLWX` | `VFLW * MAX(0, content(destination))` | `f77src/ecosys_core/trnsfr.f:3310-3341` |

`VFLWX=0.5` (`f77src/ecosys_core/trnsfr.f:191`), so at most half of a compartment's content leaves through one face in one water sub-step whatever the water flux. Band and non-band species move with their own pools (`f77src/ecosys_core/trnsfr.f:3292-3303`), so a band does not spread by advection into non-band water. Dissolved gases are solutes here: dissolved O2, CO2 and CH4 move with water exactly like nitrate (`f77src/ecosys_core/trnsfr.f:3286-3291`).

## Diffusion and dispersion in micropores

Micropore diffusion runs only if both layers are wetter than their hygroscopic water content `THETY` and both hold water (`f77src/ecosys_core/trnsfr.f:3347-3350`). The water content used is `THETW1=VOLWM/VOLY` (`f77src/ecosys_core/trnsfr.f:3232-3233`). `THETY` comes from the hygroscopic potential `PSIHY=-2500` (`f77src/ecosys_core/starts.f:56`, `f77src/ecosys_core/hour1.f:856-857`).

Concentrations are content divided by the water volume of the pool: dissolved gases and organics by `VOLWM`, non-band NH4 and NH3 by `VOLWM*VLNH4`, NO3 and NO2 by `VOLWM*VLNO3`, phosphate by `VOLWM*VLPO4`, and the band species by the band volumes (`f77src/ecosys_core/trnsfr.f:3206-3217`, `f77src/ecosys_core/trnsfr.f:3367-3472`). When a band volume is zero, the destination falls back to the non-band concentration for all band species (`f77src/ecosys_core/trnsfr.f:3455-3471`), and the source falls back to the non-band value for NO3, NO2 and phosphate but to zero for band NH4 and NH3 (`f77src/ecosys_core/trnsfr.f:3404-3424`).

The conductance across the face, for species with aqueous diffusivity `D` (already multiplied by `XNPH` to give m2 per water sub-step, `f77src/ecosys_core/trnsfr.f:769-781`), is

$$\mathrm{DIF} = \left(D_{dest}\,\tau_L + \mathrm{DISP}\cdot\min\!\left(\mathrm{VFLWX},\ \left|\frac{\mathrm{FLWM}}{\mathrm{AREA}}\right|\right)\right)\mathrm{XDPTH},\qquad \tau_L=\frac{\tau_1 d_1+\tau_2 d_2}{d_1+d_2}$$

with `TORT` for the tortuosity of each layer and `DLYR(N,...)` for each layer's thickness in direction `N` (`f77src/ecosys_core/trnsfr.f:3492-3510`). The diffusivity is taken at the destination's temperature (`f77src/ecosys_core/trnsfr.f:3498-3510`). `XDPTH=AREA/DIST` and the dispersivity `DISP=0.20*DIST**1.07` are set once at start-up from the centre-to-centre distance `DIST=0.5*(DLYR(source)+DLYR(destination))` (`f77src/ecosys_core/starts.f:688-690`). The flux is `DIF*(C1-C2)`, positive from source to destination; for a band-split species it is multiplied by the smaller of the two layers' volume fractions, for example `AMIN1(VLNH4(source),VLNH4(destination))` (`f77src/ecosys_core/trnsfr.f:3515-3550`).

| Species | Diffusivity used | Citation |
|---|---|---|
| DOC, DON, DOP, acetate | `OCSGL2`, `ONSGL2`, `OPSGL2`, `OASGL2` | `f77src/ecosys_core/trnsfr.f:3498-3501` |
| NH4 and NH3, non-band and band | `ZNSGL2` (aqueous NH3) | `f77src/ecosys_core/trnsfr.f:3502` |
| NO3 and NO2 | `ZOSGL2` | `f77src/ecosys_core/trnsfr.f:3503` |
| HPO4 and H2PO4 | `POSGL2` | `f77src/ecosys_core/trnsfr.f:3504` |
| CO2, CH4, O2, N2, N2O, H2 | `CLSGL2`, `CQSGL2`, `OLSGL2`, `ZLSGL2`, `ZVSGL2`, `HLSGL2` | `f77src/ecosys_core/trnsfr.f:3505-3510` |

Micropore tortuosity is `TORT=0.7*THETWT**2*(1-FHOL)`, with `THETWT=VOLWM/VOLY` and `FHOL` the macropore fraction, or 0.7 where bulk density is zero (`f77src/ecosys_core/watsub.f:892-897`; see `03_soil_water_and_energy`).

## Advection and diffusion in macropores

Macropore water flux `FLWHM` moves macropore content upwind with the same cap `VFLWX` (`f77src/ecosys_core/trnsfr.f:3582-3606`, `f77src/ecosys_core/trnsfr.f:3704-3734`). Two details differ from the micropores:

1. A band-split macropore species arrives multiplied by the destination's volume fraction, for example `RFHNH4=VFLW*ZNH4H2(source)*VLNH4(destination)` and `RFHN4B=VFLW*ZN4BH2(source)*VLNHB(destination)` (`f77src/ecosys_core/trnsfr.f:3685-3696`, `f77src/ecosys_core/trnsfr.f:3723-3734`). The same amount is removed from the source, so mass is conserved, but only that share of the source pool moves.
2. For a downward face (`N=3`) into a layer whose macropores are not full (`VOLAH>VOLWHM`), the content available to move is the source macropore content plus the micropore-to-macropore transfer of this step, `OQCH2(source)-AMIN1(0.0,ROCFXS(K,NU(N2,N1),N2,N1))` (`f77src/ecosys_core/trnsfr.f:3610-3668`). The exchange term is read at the surface layer `NU` for every source layer, not at the source layer itself (`f77src/ecosys_core/trnsfr.f:3612-3613`).

Macropore diffusion runs when both macropore water volumes exceed `THETY*VOLAH` (`f77src/ecosys_core/trnsfr.f:3773-3774`). Concentrations are content over `VOLWHM` or its band share (`f77src/ecosys_core/trnsfr.f:3788-3899`), the tortuosity is the thickness-weighted `TORTH` and the dispersion term uses `FLWHM` (`f77src/ecosys_core/trnsfr.f:3919-3937`). Macropore tortuosity is `TORTH=MIN(1.0,2.8*THETWH**3)*FHOL` with `THETWH=VOLWHM/VOLAH1` (`f77src/ecosys_core/watsub.f:898-903`). The H2 macropore flux uses the NH4/NH3 conductance `DIFNH` rather than the H2 conductance `DIFHG` (`f77src/ecosys_core/trnsfr.f:3956`; compare the micropore line `f77src/ecosys_core/trnsfr.f:3526`).

Micropore and macropore totals are formed separately as advective plus diffusive flux (`f77src/ecosys_core/trnsfr.f:4024-4079`) and accumulated for the hour (`f77src/ecosys_core/trnsfr.f:4116-4161`).

## Macropore-micropore exchange inside a layer

The exchange for layer `N6` is computed while the face from the layer above is processed (`IF(N.EQ.3)`, `f77src/ecosys_core/trnsfr.f:4167`); the top layer `NU` has its own copy of the same code (`f77src/ecosys_core/trnsfr.f:1980-2258`). It has two parts.

| Part | Rule | Citation |
|---|---|---|
| convective, macropore to micropore (`FINHM>0`) | `VFLW=MIN(VFLWX,FINHM/VOLWHM)` times the macropore content, times the destination volume fraction for band-split species | `f77src/ecosys_core/trnsfr.f:4186-4216` |
| convective, micropore to macropore (`FINHM<0`) | `VFLW=MAX(-VFLWX,FINHM/VOLWM)` times the micropore content | `f77src/ecosys_core/trnsfr.f:4220-4250` |
| mixing | `DFV=XNPH*(macropore content*VOLWM - micropore content*VOLWHS)/VOLWT`, with `VOLWHS=MIN(XFRS*VOLT,VOLWHM)` and `VOLWT=VOLWM+VOLWHS` | `f77src/ecosys_core/trnsfr.f:4294-4354` |

`FINHM` is the water transfer between the two pore domains from `WATSUB` (`f77src/ecosys_core/trnsfr.f:4173`) and `XFRS=0.05` (`f77src/ecosys_core/trnsfr.f:191`). The comment calls the mixing term diffusive "from aqueous diffusivities" (`f77src/ecosys_core/trnsfr.f:4281-4283`), but no diffusivity enters it: it moves a fraction `XNPH` of the volume-weighted imbalance per water sub-step, which vanishes at equal concentrations only when `VOLWHS=VOLWHM`. The total `R*FXS=RFL*+DFV*` is positive into the micropores (`f77src/ecosys_core/trnsfr.f:4392-4415`): the update adds it to the micropore copy and subtracts it from the macropore copy (`f77src/ecosys_core/trnsfr.f:6120-6121`, `f77src/ecosys_core/trnsfr.f:6172`).

## Subsurface irrigation

Subsurface irrigation water `FLU` from `WATSUB` carries dissolved gases at the irrigation concentrations `CCOQ`, `CCHQ`, `COXQ`, `CNNQ`, `CN2Q`, and NH4, NH3, NO3, HPO4, H2PO4 at the day's irrigation concentrations `CN4Q(I)`, `CN3Q(I)`, `CNOQ(I)`, `CH1PQ(I)`, `CPOQ(I)` split by volume fraction and multiplied by 14 or 31 to give g N or g P (`f77src/ecosys_core/trnsfr.f:720-735`). No H2 and no organic solute enter this way (`f77src/ecosys_core/trnsfr.f:725`). The hourly amount is spread evenly over the water sub-steps (`f77src/ecosys_core/trnsfr.f:742-757`) and added to the micropores (`f77src/ecosys_core/trnsfr.f:6120-6171`). The dissolved-gas concentrations of irrigation water are air-equilibrium values computed each hour (`f77src/ecosys_core/hour1.f:161`, `f77src/ecosys_core/hour1.f:165`); the solute concentrations come from the irrigation file (`02_inputs_and_initialization/management_files.md`).

## Sinks and sources from the rest of the hour

`NITRO`, `UPTAKE`, `EXTRACT` and `SOLUTE` run before `TRNSFR` and leave hourly totals; `TRNSFR` spreads them over its sub-steps so that transport sees them gradually (`f77src/ecosys_core/trnsfr.f:590-593`).

| Term | Hourly source | Per sub-step | Applied | Citation |
|---|---|---|---|---|
| NH4, NH3, NO3, NO2, HPO4, H2PO4, non-band and band | microbial change `X*S`, dissolution `TR*`, root uptake `TUP*` | `*XNPH` per water step | `f77src/ecosys_core/trnsfr.f:1024-1035` | `f77src/ecosys_core/trnsfr.f:681-700` |
| DOC, DON, DOP, acetate | microbial change `XOQCS`, `XOQNS`, `XOQPS`, `XOQAS` | `-X*·XNPH` per water step | `f77src/ecosys_core/trnsfr.f:975-978` | `f77src/ecosys_core/trnsfr.f:676-679` |
| dissolved CO2 | `RCO2O+TCO2S-TRCO2` | `*XNPG` per gas step | `f77src/ecosys_core/trnsfr.f:1052` | `f77src/ecosys_core/trnsfr.f:667-668` |
| dissolved CH4, N2, N2O, H2 | microbial plus root terms, for example `RCH4O+TUPCHS` | `*XNPG` per gas step | `f77src/ecosys_core/trnsfr.f:1053-1057` | `f77src/ecosys_core/trnsfr.f:669-674` |
| gaseous NH3 | `-TRN3G` from `SOLUTE` | `*XNPG` per gas step | `f77src/ecosys_core/trnsfr.f:1058` | `f77src/ecosys_core/trnsfr.f:673` |
| dissolved O2 | `ROXSK(M,L)`, the microbial and root O2 uptake of water step `M` | `*XNPT` per gas step | `f77src/ecosys_core/trnsfr.f:1054` | `f77src/ecosys_core/trnsfr.f:1036`, `f77src/ecosys_core/nitro.f:1312`, `f77src/ecosys_core/uptake.f:1825` |

The organic copies start from the content before `NITRO`'s change, `OQC2=OQC-XOQCS` (`f77src/ecosys_core/trnsfr.f:819`), and the change is added back one `XNPH` share per water step. O2 is the only species whose sink is resolved by water step; the others use one hourly rate for every gas step.

## Working-copy update

After every gas step except the last, each soil layer's micropore copy gains the net transport flux, the macropore-micropore exchange, the subsurface irrigation and the bubble flux, and each macropore copy gains its net transport minus the exchange (`f77src/ecosys_core/trnsfr.f:6117-6191`). Dissolved gases also gain the air-water exchange, and the gas copies lose it (`f77src/ecosys_core/trnsfr.f:6202-6219`; see [gas_phase_transport_and_soil_atmosphere_exchange.md](gas_phase_transport_and_soil_atmosphere_exchange.md)). Nothing in this routine re-equilibrates NH4 with NH3 or phosphate species between sub-steps: the NH3 and NH4 concentrations `CNH3S0` and `CNH4S0` are computed after volatilization but never used (`f77src/ecosys_core/trnsfr.f:3040-3043`, `f77src/ecosys_core/trnsfr.f:4672-4675`), so speciation stays with `SOLUTE` (see `08_soil_chemistry`).

## What a perturbation changes

| Lever | Effect on subsurface solute transport | Citation |
|---|---|---|
| options-file `NPX` | more water sub-steps shrink each step's water flux, so the `VFLWX` cap binds less and diffusion is applied in smaller increments | `f77src/ecosys_core/starts.f:67`, `f77src/ecosys_core/trnsfr.f:769-781` |
| soil-file layer thickness and cell widths | set `DIST`, `XDPTH` and `DISP` once at start-up | `f77src/ecosys_core/starts.f:688-690` |
| macropore fraction `FHOL` (from the soil file, see `02_inputs_and_initialization/soil_file.md`) | divides tortuosity between micropores and macropores | `f77src/ecosys_core/watsub.f:894`, `f77src/ecosys_core/watsub.f:900` |
| hard-coded `VFLWX`, `XFRS`, `0.20` and `1.07` in `DISP`, `0.7` and `2.8` in the tortuosities, the `*SG` diffusivities | see [constants_and_parameters.md](constants_and_parameters.md) | `f77src/ecosys_core/trnsfr.f:191`, `f77src/ecosys_core/hour1.f:71-79` |
