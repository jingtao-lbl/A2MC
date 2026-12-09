**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Gas transport in `trnsfr.f`: gas-phase diffusion and water-driven displacement between layers and cells, air-water exchange inside a layer, exchange of the soil surface and the surface litter with the atmosphere, NH3 volatilization, bubbling, and O2 supply to wet and saturated layers
**Last verified:** 2026-11-27

# Gas-phase transport and soil-atmosphere exchange

Seven gases are carried: CO2, CH4, O2, N2, N2O, NH3 and H2 (`f77src/ecosys_core/trnsfr.f:312`). Each soil layer has a gas-phase content (`CO2G2`, `CH4G2`, `OXYG2`, `ZN3G2`, `Z2GG2`, `Z2OG2`, `H2GG2`) and a dissolved content in micropores and in macropores (`f77src/ecosys_core/trnsfr.f:794-795`, `f77src/ecosys_core/trnsfr.f:801`, `f77src/ecosys_core/trnsfr.f:805-817`). The surface litter (layer 0) has dissolved contents only; its air is not a state variable and is taken to be at the atmospheric concentration corrected to litter temperature, for example `CCO2G(0)=CO2E*5.36E-04*273.15/TKS(0)` (`f77src/ecosys_core/hour1.f:2195-2201`). Contents are in g (C for CO2 and CH4, N for N2, N2O and NH3) and concentrations in g m-3; atmospheric concentrations `CCO2E`, `COXYE` and the rest are converted from the site-file ppm values each hour (`f77src/ecosys_core/hour1.f:144-150`; inputs on `02_inputs_and_initialization/site_and_topography_files.md`). Every flux on this page runs on the gas sub-step `MM` unless stated otherwise (see [index.md](index.md)).

## Gas-phase diffusion between layers and between cells

Between a source cell-layer and its east, south or lower neighbour (pairing on [lateral_transport_between_cells.md](lateral_transport_between_cells.md)) the gas phase moves only if both have air-filled porosity above `THETX` and some air volume (`f77src/ecosys_core/trnsfr.f:4454-4457`). `THETX=1.0E-03` is "minimum air-filled porosity for gas flux calculations" (`f77src/ecosys_core/starts.f:64`, `f77src/ecosys_core/starts.f:93`). Otherwise every gas flux across that face is zero (`f77src/ecosys_core/trnsfr.f:4621-4629`).

Each half-cell has a conductance and the two are combined in series:

$$G_i = 2\,\theta_{a,i}\,\mathrm{POROQ}\,\frac{\theta_{a,i}}{\phi_i}\,\frac{A_i}{\Delta z_i}\,D_{g,i},\qquad D = \frac{G_1 G_2}{G_1+G_2},\qquad F = D\,(C_{g,1}-C_{g,2})$$

where `THETPM` is the air-filled porosity, `POROS` the porosity, `AREA(N)` and `DLYR(N)` the face area and the thickness in direction `N`, and `Dg` the gas diffusivity of that layer (`f77src/ecosys_core/trnsfr.f:4471-4504`). Concentrations are gas content over air volume `VOLPM` (`f77src/ecosys_core/trnsfr.f:4515-4528`) and the flux is positive from source to destination (`f77src/ecosys_core/trnsfr.f:4536-4542`). `POROQ=0.66` is commented as the "Penman Water Linear Reduction tortuosity" (`f77src/ecosys_core/starts.f:58`, `f77src/ecosys_core/trnsfr.f:4462`). The effective diffusivity therefore scales as the square of air-filled porosity over porosity. The gas diffusivities `CGSGL`, `CHSGL`, `OGSGL`, `ZGSGL`, `Z2SGL`, `ZHSGL`, `HGSGL` are the constants `CGSG` and so on times `TFACG=(TKS/298.15)**1.75` (`f77src/ecosys_core/hour1.f:1773-1782`), and `TRNSFR` multiplies them by `XNPG` to give m2 per gas sub-step (`f77src/ecosys_core/trnsfr.f:782-788`).

## Gas displaced by water

Water moving across a face pushes gas the other way. With `FLQM=(FLWM+FLWHM)*XNPT`, the micropore plus macropore water flux of one gas sub-step (`f77src/ecosys_core/trnsfr.f:3255`):

| Water flux | Gas flux | Citation |
|---|---|---|
| `FLQM>0`, water into the destination | `-MIN(VFLWX,FLQM/VOLPM(destination))` times the destination's gas content, so gas returns to the source | `f77src/ecosys_core/trnsfr.f:4554-4567` |
| `FLQM<=0`, water into the source | `-MAX(-VFLWX,FLQM/VOLPM(source))` times the source's gas content, so gas moves to the destination | `f77src/ecosys_core/trnsfr.f:4568-4582` |

The total gas flux is diffusion plus displacement (`f77src/ecosys_core/trnsfr.f:4591-4597`), accumulated for `REDIST` as `X*FLG` (`f77src/ecosys_core/trnsfr.f:4614-4620`). The change in air volume `FLPM` from `WATSUB` is copied into `FLVM` but never used (`f77src/ecosys_core/trnsfr.f:1230`, `f77src/ecosys_core/trnsfr.f:3234`), so air moves only by diffusion and by displacement by water; there is no pressure-driven or barometric flow.

## Air-water exchange inside a layer

For every layer below the top, the exchange is computed while the face from the layer above is processed (`IF(N.EQ.3)`, `f77src/ecosys_core/trnsfr.f:4644`), and only if the layer's air-filled porosity exceeds `THETX` (`f77src/ecosys_core/trnsfr.f:4645`). For each gas,

$$R_{DFG} = \mathrm{DFGS}\;\frac{G\,V_w S - S_{aq}\,V_p}{V_w S + V_p}$$

with `G` the gas content, `S_aq` the dissolved content, `V_w=VOLWM` the micropore water, `V_p=VOLPM` the air, and `S` the Ostwald solubility `SCO2L`, `SOXYL` and so on (`f77src/ecosys_core/trnsfr.f:3245-3254`, `f77src/ecosys_core/trnsfr.f:4646-4694`). Positive means gas dissolving. The numerator vanishes at equilibrium `S_aq/V_w = S * G/V_p`. NH3 exchanges separately with the non-band water and air shares (`VOLWMA`, `VOLPMA`) and with the band shares (`VOLWMB`, `VOLPMB`), and the gas phase loses both (`f77src/ecosys_core/trnsfr.f:4666-4690`, `f77src/ecosys_core/trnsfr.f:6216-6217`). Macropore water does not exchange with the gas phase. The top layer has its own copy (`f77src/ecosys_core/trnsfr.f:2983-3125`), in which the dissolved content includes this gas sub-step's exchange with the atmosphere through the water surface, for example `CO2S2+RCODXS` (`f77src/ecosys_core/trnsfr.f:3008-3012`).

The rate constant `DFGS` is a fraction per gas sub-step computed in `WATSUB` from the water-filled fraction `THETWA` of the pore space (`f77src/ecosys_core/watsub.f:866-883`; see `03_soil_water_and_energy`):

$$\mathrm{DFGS} = \mathrm{TFND1}\cdot\mathrm{XNPD}\cdot Z_{1S}\cdot e^{-Z_{2S}(\theta_{wa}-Z_{3S})},\qquad Z_{3S}=\max(Z_{3SX},\ \mathrm{FC}/\mathrm{POROS})$$

clipped to at least 0 on the wet side and at most 1 on the dry side, with `TFND1=(TK/298.15)**6`, `Z1S=0.010`, `Z2SW=Z2SD=12.0`, `Z3SX=0.50` (`f77src/ecosys_core/watsub.f:78-79`) and `XNPD=600.0*XNPG` (`f77src/ecosys_core/starts.f:81`). Gas-to-water transfer therefore slows exponentially as a layer wets beyond field capacity. The solubilities are `S*X/EXP(A*X*CSTR)*EXP(a-b*TCS)*FH2O`, with ionic strength `CSTR`, temperature `TCS` in degrees C and water activity `FH2O=5.56E+04/(5.56E+04+CION)` (`f77src/ecosys_core/hour1.f:1862-1876`); the constants are on [constants_and_parameters.md](constants_and_parameters.md).

## Soil surface exchange with the atmosphere

### Through the gas phase

When the top layer `NU` has air-filled porosity above `THETX` and non-zero bulk density (`f77src/ecosys_core/trnsfr.f:2803-2804`), its gas exchanges with the atmosphere through a soil half-layer conductance in series with the boundary layer:

$$D_{GQ} = \frac{D_G\,P_g}{D_G+P_g},\qquad D_G = \theta_a\,\mathrm{POROQ}\,\frac{\theta_a}{\phi}\,\frac{A}{\Delta z}\,D_g,\qquad F = D_{GQ}\,(C_{atm}-C_{g,NU})$$

positive into the soil (`f77src/ecosys_core/trnsfr.f:2817-2883`). Unlike the interior half-layers this conductance has no factor 2 (`f77src/ecosys_core/trnsfr.f:2817`, compare `f77src/ecosys_core/trnsfr.f:4471`). `P_g` is the boundary-layer conductance of the gas sub-step, `PARGM=PARG(M)*XNPT`, times a fixed multiplier for each gas: CO2 0.74, CH4 1.04, O2 0.83, N2 0.86, N2O 0.74, NH3 1.02, H2 2.08 (`f77src/ecosys_core/trnsfr.f:880-887`). `PARG(M)=AREA*XNPH/(RAGS+RAS)` comes from `WATSUB`, where `RAGS` combines the bare-soil and litter-covered resistances by cover fraction and `RAS` is the sum of the snow-layer resistances (`f77src/ecosys_core/watsub.f:600-612`, `f77src/ecosys_core/watsub.f:717-719`); snow and litter therefore slow soil-atmosphere gas exchange through this one conductance.

Water entering the soil surface (`FLQM(3,NU)>0`, the micropore plus macropore infiltration of the sub-step, `f77src/ecosys_core/trnsfr.f:1231-1232`) expels top-layer gas by `-MIN(VFLWX,FLQM/VOLPM)` of its content; water leaving the surface draws in air at the atmospheric concentration, `-FLQM*C*E` (`f77src/ecosys_core/trnsfr.f:2897-2919`). The total is `R*FLG(3,NU)` (`f77src/ecosys_core/trnsfr.f:2928-2934`), accumulated as `X*FLG(3,NU)` (`f77src/ecosys_core/trnsfr.f:2940-2953`), which `REDIST` adds into the surface CO2, CH4 and O2 fluxes `UCO2G`, `HCO2G`, `UCH4G`, `HOXYG` (`f77src/ecosys_core/redist.f:3569-3596`). If the condition fails, the gas-phase surface flux and the top layer's air-water exchange are both zero (`f77src/ecosys_core/trnsfr.f:3126-3141`).

### Through the water surface

On each water sub-step dissolved gases in the top layer also exchange directly with the atmosphere (`f77src/ecosys_core/trnsfr.f:1370-1582`). The code finds the concentration at the water surface at which aqueous diffusion through the top half-layer equals transfer through the boundary layer, and moves the difference:

$$C_Q = \frac{P\,C_{atm}\,S + D_{aq}\,C_{aq}}{D_{aq}+P},\qquad R_{DFS} = (C_Q - C_{aq})\,\min(V_w,\ D_{aq})$$

with `D_aq` the aqueous diffusivity times `TORT*AREA/(0.5*DLYR)` (`f77src/ecosys_core/trnsfr.f:1389-1399`), `P=PARG(M)` without the gas multipliers (`f77src/ecosys_core/trnsfr.f:1482-1497`), and the flux positive into the soil water (`f77src/ecosys_core/trnsfr.f:1512-1527`). This runs whenever the top layer holds water (`f77src/ecosys_core/trnsfr.f:1389`), so it is the path that remains when the surface is saturated. NH3 volatilizes this way separately from non-band water (`VOLWM*VLNH4`) and band water (`VOLWM*VLNHB`) (`f77src/ecosys_core/trnsfr.f:1522-1525`). The fluxes are added to the top layer's dissolved contents (`f77src/ecosys_core/trnsfr.f:6047-6054`) and accumulated as `X*DFS` (`f77src/ecosys_core/trnsfr.f:1531-1538`) for the surface totals in `REDIST` (`f77src/ecosys_core/redist.f:3569`, `f77src/ecosys_core/redist.f:3588`). Within the same gas sub-steps the air-water exchange of the top layer uses `R*DXS=R*DFS*XNPT` (`f77src/ecosys_core/trnsfr.f:1575-1582`).

The N2O and NH3 coefficients here are built from each other's diffusivity: `DFGSN2=ZNSGL2*TORT1` and `DFGSN3=ZVSGL2*TORT1` (`f77src/ecosys_core/trnsfr.f:1397-1398`), while `ZN` is aqueous NH3 and `ZV` aqueous N2O (`f77src/ecosys_core/hour1.f:66`). The same swap is in the litter block (`f77src/ecosys_core/trnsfr.f:1261-1262`). The values are `ZNSG=4.00E-06` and `ZVSG=5.72E-06` m2 h-1 (`f77src/ecosys_core/hour1.f:73-74`), so N2O volatilization uses a coefficient 30 percent too low and NH3 one 43 percent too high, as written.

## Surface litter exchange with the atmosphere

Two routes connect litter water to the atmosphere.

| Route | Rule | Condition | Citation |
|---|---|---|---|
| water surface to boundary layer, per water step | as for the soil surface, with `PARR` (boundary-layer conductance above the litter) and `TORT0=TORT(0)*AREA/(0.5*DLYR0)*CVRD`, `CVRD` the litter cover fraction | litter volume and water above zero | `f77src/ecosys_core/trnsfr.f:1252-1330`, `f77src/ecosys_core/watsub.f:614` |
| litter water to litter air, per gas step | air-water exchange with `DFGS(M,0)`, litter air held at the atmospheric equivalent `CCO2G(0)` and so on | litter volume, air and water above zero | `f77src/ecosys_core/trnsfr.f:2704-2760`, `f77src/ecosys_core/hour1.f:2195-2201` |

Both are accumulated (`X*DFR` at `f77src/ecosys_core/trnsfr.f:1334-1340`, `X*DFG(0)` at `f77src/ecosys_core/trnsfr.f:2779-2785`) and both enter the surface totals in `REDIST` (`f77src/ecosys_core/redist.f:3572`). The litter `DFGS(M,0)` uses its own constants `Z1R=0.01`, `Z2RW=Z2RD=12.0`, `Z3R=0.50` (`f77src/ecosys_core/watsub.f:79`, `f77src/ecosys_core/watsub.f:762-777`) and the litter tortuosity is `TORT(0)=0.7*THETWT**2` (`f77src/ecosys_core/watsub.f:778-783`).

The litter CO2 coefficient of the first route is `DFGSCO=CLSGL2(0)*TORT0` with `CLSGL2(0)=CLSGL(0)*XNPH` (`f77src/ecosys_core/trnsfr.f:604`, `f77src/ecosys_core/trnsfr.f:1257`). `CLSGL(0)` is not assigned anywhere: `HOUR1` sets the other twelve litter diffusivities at `f77src/ecosys_core/hour1.f:2236-2247` and `CLSGL` only for soil layers (`f77src/ecosys_core/hour1.f:1354`, `f77src/ecosys_core/hour1.f:1783`). On a compiler that zero-fills uninitialized COMMON storage, litter CO2 has no water-surface route (`RCODFR=0`, `f77src/ecosys_core/trnsfr.f:1324`) and leaves litter water only through the second route and by runoff and drainage.

## Gas sinks

Gas-phase NH3 receives `TRN3G` from `SOLUTE` (`f77src/ecosys_core/trnsfr.f:673`, `f77src/ecosys_core/trnsfr.f:1058`). The microbial and root sinks of CO2, CH4, N2, N2O and H2 act on the dissolved contents at an hourly rate per gas step, and the O2 sink `ROXSK(M,L)` of the current water step acts on dissolved O2 per gas step (table on [solute_advection_and_diffusion.md](solute_advection_and_diffusion.md)). Inside `TRNSFR` no sink acts on gas-phase O2: the gas copy changes only by transport and air-water exchange (`f77src/ecosys_core/trnsfr.f:6213`), and the microbial and root uptake in `ROXSK` draws on dissolved O2, which the air-water exchange refills.

## Bubbling

On each water sub-step, a layer wetter than its hygroscopic content is tested for supersaturation (`f77src/ecosys_core/trnsfr.f:4870-4872`). Each dissolved gas is converted to the moles it would occupy as gas in the water volume, `V=content/(MW*S)`, with `MW` 12, 12, 32, 28, 28, 14 and 2 for CO2, CH4, O2, N2, N2O, NH3 and H2 (`f77src/ecosys_core/trnsfr.f:4873-4879`, `f77src/ecosys_core/trnsfr.f:4888-4906`); in the top layer the content includes this step's exchange through the water surface (`f77src/ecosys_core/trnsfr.f:4888-4896`). The capacity at one atmosphere is `VTATM=1.2194E+04*VOLWM/TKS` (`f77src/ecosys_core/trnsfr.f:4913`). If the total `VTGAS` exceeds it, half the excess is removed in proportion to each gas's molar share, `R*BBL=MIN(0,0.5*(VTATM-VTGAS)*V/VTGAS)*MW*S` (`f77src/ecosys_core/trnsfr.f:4922-4931`), from the micropore water (`f77src/ecosys_core/trnsfr.f:6120-6135`). The threshold has no hydrostatic term, so a layer at any depth below the water table bubbles at the same total dissolved-gas pressure. Bubbling strips dissolved O2 and N2 together with CH4 and CO2 (`f77src/ecosys_core/trnsfr.f:4926-4927`).

The flag `IFLGB` starts at 0 for each cell (`f77src/ecosys_core/trnsfr.f:3149`) and is set to 1 by the first layer that is not wetter than `THETY`, which switches bubbling off for every deeper layer of that cell in that sub-step (`f77src/ecosys_core/trnsfr.f:4955-4956`). Where the bubbles go is decided in `REDIST`: to the atmosphere if no layer is gas-connected to the surface, otherwise into the gas phase of the lowest gas-connected layer above (`f77src/ecosys_core/redist.f:1442-1467`, `f77src/ecosys_core/redist.f:4808-4840`; see `06_state_update`).

## O2 supply to a wet or saturated layer

The published hillslope case reports soil O2 as a control on plant N uptake in the saturated lower slope, so the conditions that open and close each O2 path matter. All of them are in this routine except plant transport.

| Path | Open when | Strength | Citation |
|---|---|---|---|
| gas diffusion from the atmosphere into the top layer | top layer air-filled porosity above `THETX` | gas diffusivity `OGSG=6.43E-02` m2 h-1 times the `THETPM**2` reduction | `f77src/ecosys_core/trnsfr.f:2803`, `f77src/ecosys_core/hour1.f:72` |
| gas diffusion between layers and between cells | both layers above `THETX` | same | `f77src/ecosys_core/trnsfr.f:4454-4457` |
| dissolution from soil air into water | layer above `THETX`; `DFGS` falls exponentially with wetness | fraction per gas step | `f77src/ecosys_core/trnsfr.f:4645`, `f77src/ecosys_core/watsub.f:874-879` |
| exchange through the water surface of the top layer | top layer holds water | aqueous `OLSG=8.57E-06` m2 h-1 over a half-layer | `f77src/ecosys_core/trnsfr.f:1395`, `f77src/ecosys_core/trnsfr.f:1516-1517` |
| aqueous diffusion between layers and cells | both wetter than `THETY` | `OLSG` with tortuosity `0.7*THETWT**2*(1-FHOL)` | `f77src/ecosys_core/trnsfr.f:3347-3350`, `f77src/ecosys_core/trnsfr.f:3507` |
| advection with infiltrating rain and irrigation | water input | air-equilibrium O2 `COXR`, `COXQ` | `f77src/ecosys_core/trnsfr.f:431-432`, `f77src/ecosys_core/hour1.f:155`, `f77src/ecosys_core/hour1.f:165` |
| advection with lateral subsurface flow from an upslope cell | lateral water flux | the upslope cell's dissolved O2 | `f77src/ecosys_core/trnsfr.f:3288`, `f77src/ecosys_core/trnsfr.f:3325` |
| water entering through a grid edge or the bottom | never | no dissolved gas | `f77src/ecosys_core/trnsfr.f:5326-5331` |
| overland run-on from outside the grid | never for O2 | `COXU=0` | `f77src/ecosys_core/trnsfr.f:5195`, `f77src/ecosys_core/starte.f:1652` |
| root aerenchyma transfer | outside `TRNSFR` | `TOXFLA` from `EXTRACT`, applied in `REDIST` | `f77src/ecosys_core/extract.f:179` |

When a layer and its neighbours are saturated, only the aqueous paths remain, and aqueous O2 diffusivity is about four orders of magnitude below the gas value (`f77src/ecosys_core/hour1.f:72`). A saturated top layer also loses its gas-phase surface exchange (`f77src/ecosys_core/trnsfr.f:3126-3141`), so O2 enters it only through the water surface and with infiltrating water.
