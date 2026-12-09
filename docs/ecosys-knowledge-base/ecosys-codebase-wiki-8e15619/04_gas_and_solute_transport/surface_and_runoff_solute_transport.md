**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Surface solute transport in `trnsfr.f`: solutes in rain, snow and irrigation, the snowpack and its melt discharge, convective and diffusive exchange between the surface litter and the top soil layer, the top layer's macropore-micropore exchange, overland flow and snow drift
**Last verified:** 2026-11-27

# Surface and runoff solute transport

The surface has three compartments that hold solutes: up to `JS` snow layers (`CO2W2` ... `ZHPW2`, `f77src/ecosys_core/trnsfr.f:620-633`), the surface litter, which is layer 0 and holds the surface water (`CO2S2(0)`, `OQC2(K,0)`, `ZNH4S2(0)` and so on, `f77src/ecosys_core/trnsfr.f:258-275`), and the top soil layer `NU`. The litter has no fertilizer band and no macropores. Almost everything on this page runs once per water sub-step, inside the block `IF(M.NE.MX)` that spans `f77src/ecosys_core/trnsfr.f:1065-2681`.

## Solutes arriving with precipitation and irrigation

The hour's inputs are set before the sub-steps, in one of three cases (`f77src/ecosys_core/trnsfr.f:299-504`):

| Case | Condition | Where the solutes go | Citation |
|---|---|---|---|
| snow | snowfall `PRECW>0`, or rain `PRECR>0` onto an existing snowpack (`VHCPWM(1,1)>VHCPWX`) | top snow layer, `X*BLS(1)=FLQGQ*C*R+FLQGI*C*Q`; litter and soil inputs set to zero | `f77src/ecosys_core/trnsfr.f:314-371` |
| rain or irrigation, no snowpack | `PRECQ>0` or `PRECI>0` and `VHCPWM(1,1)<=VHCPWX` | litter receives `FLQRQ*C*R+FLQRI*C*Q`; soil surface receives `FLQGQ*C*R+FLQGI*C*Q`, mineral N and P split by the top layer's band fractions | `f77src/ecosys_core/trnsfr.f:377-459` |
| none | otherwise | nothing | `f77src/ecosys_core/trnsfr.f:463-503` |

`FLQRQ`, `FLQRI` are the rain and irrigation water reaching the litter and `FLQGQ`, `FLQGI` those reaching the soil surface or the snowpack (`f77src/ecosys_core/trnsfr.f:310`, `f77src/ecosys_core/trnsfr.f:390-391`). The rain concentrations of dissolved CO2, CH4, O2, N2 and N2O are air-equilibrium values recomputed each hour (`f77src/ecosys_core/hour1.f:151-160`); those of NH4, NH3, NO3, HPO4 and H2PO4 come from the weather file in mole units and are multiplied here by 14 or 31 to give g N or g P (`f77src/ecosys_core/trnsfr.f:326-335`; the weather-file fields are on `02_inputs_and_initialization/weather_and_options_files.md`). Irrigation mineral concentrations are indexed by day `I`, for example `CN4Q(I,NY,NX)` (`f77src/ecosys_core/trnsfr.f:417`; irrigation file on `02_inputs_and_initialization/management_files.md`). H2 and NO2 never arrive this way (`f77src/ecosys_core/trnsfr.f:415`, `f77src/ecosys_core/trnsfr.f:422`, `f77src/ecosys_core/trnsfr.f:437`, `f77src/ecosys_core/trnsfr.f:444`), nor does dissolved organic matter (`f77src/ecosys_core/trnsfr.f:282-297`), and the top layer's macropores receive nothing directly (`f77src/ecosys_core/trnsfr.f:505-522`). Each hourly input is spread evenly over the water sub-steps, `R*=X*·XNPH` (`f77src/ecosys_core/trnsfr.f:535-584`).

## Snowpack

A snow layer exists in water step `M` when its heat capacity `VHCPWM(M,L)` exceeds the minimum `VHCPWX` (`f77src/ecosys_core/trnsfr.f:1071`, `f77src/ecosys_core/trnsfr.f:1080`). Solutes move only downward with meltwater; the routine computes no diffusion inside the snowpack and no exchange between snowpack water and air.

| Step | Rule | Citation |
|---|---|---|
| layer to the layer below | fraction `VFLWW=MAX(0,MIN(1,FLQWM(M,L2)/VOLWSL(L)))` of every solute, or all of it if the layer holds no liquid water | `f77src/ecosys_core/trnsfr.f:1081-1107` |
| lowest layer to the litter | fraction `VFLWR=MAX(0,MIN(1,FLQRM/VOLWSL))` | `f77src/ecosys_core/trnsfr.f:1133-1137`, `f77src/ecosys_core/trnsfr.f:1148-1157` |
| lowest layer to the soil surface | fraction `VFLWS=MAX(0,MIN(1,(FLQSM+FLQHM)/VOLWSL))`, mineral N and P split by the top layer's band fractions | `f77src/ecosys_core/trnsfr.f:1136-1137`, `f77src/ecosys_core/trnsfr.f:1142-1172` |
| lowest layer without liquid water | `VFLWR=CVRD`, `VFLWS=BARE`, the litter cover fraction and its complement | `f77src/ecosys_core/trnsfr.f:1138-1141` |

`FLQWM`, `FLQRM`, `FLQSM`, `FLQHM` are the snowpack, litter, soil micropore and soil macropore water fluxes of the sub-step from `WATSUB` (`f77src/ecosys_core/trnsfr.f:1073`, `f77src/ecosys_core/trnsfr.f:1125`). The discharge is computed once per sub-step for the first layer that has no snow layer beneath it (`ICHKL`, `f77src/ecosys_core/trnsfr.f:1078`, `f77src/ecosys_core/trnsfr.f:1133`, `f77src/ecosys_core/trnsfr.f:1173`). Unlike every other advective flux, the snowpack transfers are capped at 1 rather than at `VFLWX`. The snowmelt solute enters the litter and soil totals at `f77src/ecosys_core/trnsfr.f:1842-1884`. In the net snowpack balance the bottom layer is debited with the whole of what entered the litter and the soil surface in the step, `RCOFLS(3,0)+RCOFLS(3,NUM)`, in which the litter-soil exchange terms cancel (`f77src/ecosys_core/trnsfr.f:5716-5754`); the macropore terms are commented out there (`f77src/ecosys_core/trnsfr.f:5722`). The snowpack copies are updated at `f77src/ecosys_core/trnsfr.f:5983-6012`.

## Litter and top soil layer: convective exchange

The water flux between litter and soil, `FLWRM` from `WATSUB` (`f77src/ecosys_core/trnsfr.f:1586-1588`), carries solutes upwind:

| Direction | Fraction | Content moved | Citation |
|---|---|---|---|
| `FLWRM>0`, litter to soil | `MAX(0,MIN(VFLWX,FLWRM/VOLWM(0)))` | litter content; mineral N and P enter the soil non-band and band pools in proportion to `VLNH4(NU)`, `VLNHB(NU)` and so on | `f77src/ecosys_core/trnsfr.f:1605-1634` |
| `FLWRM<=0`, soil to litter | `MIN(0,MAX(-VFLWX,FLWRM/VOLWM(NU)))` | soil micropore content, non-band and band pools separately | `f77src/ecosys_core/trnsfr.f:1651-1681` |

## Litter and top soil layer: diffusive exchange

Diffusion runs when the litter has volume and water and the top layer has water (`f77src/ecosys_core/trnsfr.f:1690-1692`). The litter and soil conductances are formed separately and combined in series over the top layer's area:

$$\mathrm{DIF} = \frac{\mathrm{DIF}_0\,\mathrm{DIF}_1}{\mathrm{DIF}_0+\mathrm{DIF}_1}\,A_{NU},\qquad \mathrm{DIF}_0 = D_0\,\frac{\tau_0}{\Delta z_0}\,\mathrm{CVRD} + \mathrm{DISPN},\qquad \mathrm{DIF}_1 = D_{NU}\,\frac{\tau_{NU}}{\Delta z_{NU}} + \mathrm{DISPN}$$

with `DISPN=DISP(3,NU)*MIN(VFLWX,ABS(FLWRM/AREA(3,NU)))` (`f77src/ecosys_core/trnsfr.f:1709-1753`). Here the full thicknesses of litter and top layer are used, not half-thicknesses. The flux is `DIF*(C_litter-C_soil)`, positive into the soil, with the soil-side band fraction applied to mineral N and P (`f77src/ecosys_core/trnsfr.f:1768-1791`). The litter concentration of every species is its content over the litter water `VOLWM(0)` (`f77src/ecosys_core/trnsfr.f:1264-1281`); the soil concentrations use the band and non-band water volumes (`f77src/ecosys_core/trnsfr.f:1216-1225`, `f77src/ecosys_core/trnsfr.f:1400-1467`). The litter CO2 term `DIFCS0` uses `CLSGL2(0)`, which no routine assigns (see [gas_phase_transport_and_soil_atmosphere_exchange.md](gas_phase_transport_and_soil_atmosphere_exchange.md)), so it reduces to its dispersion part on a zero-filled COMMON (`f77src/ecosys_core/trnsfr.f:1722`).

## Totals into litter and top soil layer

| Quantity | Composition | Citation |
|---|---|---|
| `R*FLS(3,0)`, into the litter | rain and irrigation input plus snowmelt discharge minus the convective and diffusive transfer to the soil | `f77src/ecosys_core/trnsfr.f:1842-1866` |
| `R*FLS(3,NU)`, `R*FLB(3,NU)`, into the top layer non-band and band | rain and irrigation input plus snowmelt discharge plus the transfer from the litter | `f77src/ecosys_core/trnsfr.f:1867-1884` |
| organic solutes | only complexes `K=0..2` (the litter complexes) cross the litter-soil surface | `f77src/ecosys_core/trnsfr.f:1832-1841` |

These are accumulated as `X*FLS(3,0)` and `X*FLS(3,NU)` for `REDIST` (`f77src/ecosys_core/trnsfr.f:1891-1961`). The surface flux into the top layer is the `N=3` face of layer `NU`, the same array slot that carries the face from the layer above for every deeper layer, so the net-flux assembly treats it like any other vertical inflow (see [lateral_transport_between_cells.md](lateral_transport_between_cells.md)). The top layer's macropore-micropore exchange follows on `f77src/ecosys_core/trnsfr.f:1962-2314` with the rules on [solute_advection_and_diffusion.md](solute_advection_and_diffusion.md).

## Overland flow

Overland flow `QRM(M)` is computed in `WATSUB` from Manning's equation and drawn from layer-0 water (`f77src/ecosys_core/watsub.f:2784-2797`; see `03_soil_water_and_energy`). It carries the solutes of layer 0:

$$R_{QR0} = \min\!\left(\mathrm{VFLWX},\ \frac{\mathrm{QRM}}{V_{w,0}}\right)\cdot\max(0,\ \text{content}_0)$$

or `VFLWX` times the content if layer 0 holds no water (`f77src/ecosys_core/trnsfr.f:2338-2363`). Every litter solute runs off, including the dissolved gases and all five organic complexes; band pools and the soil below do not contribute (`f77src/ecosys_core/trnsfr.f:2346-2363`). The total is then shared among the downhill neighbours in proportion to the water each one receives, `FQRM=QRMN(M,N,NN,...)/QRM(M)` (`f77src/ecosys_core/trnsfr.f:2424`, `f77src/ecosys_core/trnsfr.f:2492`). Routing between cells and across the grid edges, including run-on from outside, is on [lateral_transport_between_cells.md](lateral_transport_between_cells.md). The net overland flux `TQR*` is added to layer 0 (`f77src/ecosys_core/trnsfr.f:5605-5664`, `f77src/ecosys_core/trnsfr.f:6064-6081`). Sediment-bound solutes move with erosion in `erosion.f`, not here.

## Snow drift

Snow drift `QSM(M,N,N5,N4)` from `WATSUB` is signed: positive from the current cell to its east (`N=1`) or south (`N=2`) neighbour (`f77src/ecosys_core/trnsfr.f:2593`, `f77src/ecosys_core/trnsfr.f:2618-2620`, `f77src/ecosys_core/trnsfr.f:2637-2639`). It carries the solutes of the top snow layer only, a fraction `MIN(VFLWX,ABS(QSM)/VOLS)` of the upwind cell's snow layer 1 (`f77src/ecosys_core/trnsfr.f:2620-2654`). It is computed only on the east and south faces (`IF(NN.EQ.1)`, `f77src/ecosys_core/trnsfr.f:2602`), which covers every internal face once. Drift across the grid edges is set to zero (`f77src/ecosys_core/trnsfr.f:5237-5250`). The net drift `TQS*` is added to snow layer 1 (`f77src/ecosys_core/trnsfr.f:5671-5680`, `f77src/ecosys_core/trnsfr.f:5983-5992`).

## Litter state update

After each gas sub-step except the last, the litter copies gain the litter-soil totals, the exchange through the litter water surface, the net overland flux and the litter air-water exchange (`f77src/ecosys_core/trnsfr.f:6029-6046`, `f77src/ecosys_core/trnsfr.f:6064-6081`, `f77src/ecosys_core/trnsfr.f:6305-6311`), and the top soil layer gains its exchange through the water surface (`f77src/ecosys_core/trnsfr.f:6047-6054`). The litter solute sinks of `NITRO` and `SOLUTE` are removed on each new water step (`f77src/ecosys_core/trnsfr.f:897-934`) and the litter gas sinks on each gas step (`f77src/ecosys_core/trnsfr.f:937-943`), from rates set at `f77src/ecosys_core/trnsfr.f:230-247`. `REDIST` applies the hourly accumulators to the true litter and snowpack state (for example `f77src/ecosys_core/redist.f:3789-3790`; see `06_state_update`).
