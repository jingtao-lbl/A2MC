**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Snowpack water and energy in `watsub.f`: snow cover, the snowpack sub-cycle, the snow-surface energy balance, transfers between snow layers, discharge to litter and soil, freeze-thaw, creation and disappearance; what `REDIST` does instead
**Last verified:** 2026-11-27

# Snowpack

The snowpack has up to `JS=5` layers (`f77src/ecosys_core/parameters.h:1-2`), layer 1 at the top. Each layer holds snow (as water equivalent) `VOLS0`, liquid water `VOLW0`, ice `VOLI0` and temperature `TK0`, copied at the start of the hour from the state `VOLSSL`, `VOLWSL`, `VOLISL`, `TKW` (`f77src/ecosys_core/watsub.f:130-138`). Snow layer depths, densities `DENSS` and compaction are not computed here: `REDIST` updates them after the hour (snowfall density, "snowpack compression" with `DDENS1` and `DDENS2`, `f77src/ecosys_core/redist.f:3240-3275`). The snow-covered fraction of the cell is `FSNW=AMIN1(1,SQRT(DPTHS/DPTHSX))` with `DPTHSX=0.075` m (`f77src/ecosys_core/watsub.f:353`, `f77src/ecosys_core/watsub.f:77`), so a snowpack thinner than 7.5 cm covers only part of the ground and the remainder exchanges energy as bare soil or litter ([surface_energy_balance.md](surface_energy_balance.md)).

## When the snowpack is active

A layer is treated only if its heat capacity exceeds `VHCPWX=2.095E-04*AREA(3,NU)` (`f77src/ecosys_core/starts.f:604`), the heat capacity of about 0.1 mm of snow water equivalent. The whole snowpack block runs when layer 1 qualifies (`IF(VHCPWM(M,1,NY,NX).GT.VHCPWX(NY,NX))`, `f77src/ecosys_core/watsub.f:990`) and is repeated `NPS=10` times per sub-step (`DO 3000 MM=1,NPS`, `f77src/ecosys_core/watsub.f:991`, `f77src/ecosys_core/starts.f:71`), each repetition with time fraction `XNPS` of the sub-step.

## Precipitation reaching the snowpack

Rain on snow is `FLWQW=(PRECA-TFLWC)*FSNW` and all snowfall `PRECW` goes to the snowpack (`f77src/ecosys_core/watsub.f:398-400`). Per sub-step the inputs are `FLQ0S=FLWSW*XNPH`, `FLQ0W=FLWQW*XNPH` and their heat `HWFLQ0=HFLWSW*XNPH` with `HFLWSW=2.095*TKA*FLWSW+4.19*TKA*FLWQW` (`f77src/ecosys_core/watsub.f:460-463`); the ice input `FLQ0I` is always zero (`f77src/ecosys_core/watsub.f:461`). For solute transport `WATSUB` also records whether rain and irrigation land on the snowpack or on the litter (`FLQGQ`, `FLQGI`, `FLQRQ`, `FLQRI`, `f77src/ecosys_core/watsub.f:429-446`).

## Snow-surface energy balance (layer 1)

| Term | Equation | Citation |
|---|---|---|
| albedo | `ALBW=(0.85*VOLS0M+0.30*VOLI0M+0.06*VOLW0M)/(VOLS0M+VOLI0M+VOLW0M)` | `f77src/ecosys_core/watsub.f:992-994` |
| net radiation | `RFLXW2=(1-ALBW)*RADXW+THRYW-THRMW*TK0M**4` | `f77src/ecosys_core/watsub.f:995-997` |
| boundary-layer resistance | `RAGX=AMAX1(RAM,0.8*RAGW,AMIN1(1.2*RAGW,RAG/(1-10*RI)))`, `RI=AMAX1(-0.3,AMIN1(0.075,RIB*(TKQ-TK0M)))` | `f77src/ecosys_core/watsub.f:1008-1013` |
| conductances | `PARE=PAREW/(RA+RZ)`, `PARS=PARSW/RA` | `f77src/ecosys_core/watsub.f:1027-1028` |
| surface vapor density | `VP0=2.173E-03/TK0M*0.61*EXP(5360*(3.661E-03-1/TK0M))`, saturated, no Kelvin term | `f77src/ecosys_core/watsub.f:1029-1030` |
| evaporation and sublimation | `EVAPT2=PARE*(VPQ-VP0)`; liquid first `EVAPW2=AMAX1(EVAPT2,-AMAX1(0,VOLW0M*XNPA))`; the remainder from snow `EVAPS2=AMAX1(AMIN1(0,EVAPT2-EVAPW2),-AMAX1(0,VOLS0M*XNPA))` | `f77src/ecosys_core/watsub.f:1031-1034` |
| latent heat | `EFLXW2=EVAPW2*VAP+EVAPS2*VAPS`, `VAP=2465.0`, `VAPS=2834.0` | `f77src/ecosys_core/watsub.f:1035`, `f77src/ecosys_core/starts.f:126-127` |
| sensible heat | `SFLXW2=PARS*(TKQ-TK0M)` | `f77src/ecosys_core/watsub.f:1052` |
| heat into layer 1 | `HFLXW2=RFLXW2+EFLXW2+SFLXW2+VFLXW2`, `VFLXW2` the heat carried by the vapor | `f77src/ecosys_core/watsub.f:1036-1054` |

Layer 1 receives `FLW0S2=FLQ0S2+EVAPS2`, `FLW0W2=FLQ0W2+EVAPW2` and heat `HFLW0W2=HWFLQ02+HFLXW2` (`f77src/ecosys_core/watsub.f:1062-1073`). The radiation, resistance and conductance inputs are those of [surface_energy_balance.md](surface_energy_balance.md) multiplied by `FSNW`; `THRMW` uses time fraction `XNPY` (`f77src/ecosys_core/watsub.f:498`, `f77src/ecosys_core/watsub.f:502`, `f77src/ecosys_core/watsub.f:505-506`, `f77src/ecosys_core/watsub.f:576-577`).

## Layer properties

For each active layer (`f77src/ecosys_core/watsub.f:1104-1127`):

| Quantity | Equation |
|---|---|
| volume, depth | `VOLS1=VOLS0M/DENSS+VOLW0M+VOLI0M`, `DLYRS0=VOLS1/AREA(3,NUM)` |
| air-filled porosity | `THETP1=AMAX1(THETPI,VOLP01/VOLS1)`, `VOLP01` the volume not occupied by snow, water or ice |
| vapor conductivity | `CNV1=THETP1**2*WGSGW` |
| bulk density | `DENSW1=AMIN1(0.6,(VOLS0M+VOLW0M+VOLI0M*DENSI)/VOLS1)`, or `DENS0` for an empty layer |
| thermal conductivity | `TCND1W=0.0036*10**(2.650*DENSW1-1.652)` (MJ m-1 K-1 h-1), from J. Glaciol. 43:26-41 |

`DENS0=0.10` is the fresh-snow density (`f77src/ecosys_core/starts.f:556`) and `DENSI=0.92` the ice density (`f77src/ecosys_core/starts.f:95`).

## Transfers between snow layers

From layer `L` to `L2=L+1`, when `L2` is active (`f77src/ecosys_core/watsub.f:1141-1226`):

| Transfer | Equation | Citation |
|---|---|---|
| meltwater free to drain | `FLWQX=AMAX1(0,AMAX1(0,VOLW0M)-0.05*AMAX1(0,VOLS0M))*XNPA`; snow holds liquid water up to 5 percent of its water equivalent | `f77src/ecosys_core/watsub.f:1132-1133` |
| meltwater to the layer below | `FLWQM=AMIN1(THETP2,FLWQX)`, `THETP2` the air-filled porosity of the layer below | `f77src/ecosys_core/watsub.f:1146-1149` |
| vapor | `FLVC=ATCNVW*(VP1-VP2)*AREA*FSNW*XNPY` with `ATCNVW=2*CNV1*CNV2/(CNV1*DLYRS0(L2)+CNV2*DLYRS0(L))`, capped by `FLVX` (equal vapor density) and by the source water `VOLW0M*XNPX` | `f77src/ecosys_core/watsub.f:1164-1180` |
| conduction | `HFLWC=ATCNDW*(TK0M(L)-TK0M(L2))*AREA*FSNW*XNPY`, capped by `HFLWX=(TK0M(L)-TKY)*VHCPWMM(L)*XNPA`, `TKY` the mixed temperature | `f77src/ecosys_core/watsub.f:1208-1219` |

The meltwater cap `FLWQM=AMIN1(THETP2,FLWQX)` compares a dimensionless porosity with a volume of water for the whole cell (cubic metres), so it binds at different depths of meltwater in cells of different area. For a cell of 1 m2 a porosity of 0.5 allows up to 0.5 m of water per evaluation; for a 100 m2 cell it allows 5 mm.

## Discharge from the lowest layer to the ground

The first inactive layer below an active one marks the bottom of the snowpack (`ICHKL`, `f77src/ecosys_core/watsub.f:1103`, `f77src/ecosys_core/watsub.f:1254-1255`, `f77src/ecosys_core/watsub.f:1706`). From the lowest active layer:

| Transfer | Equation | Citation |
|---|---|---|
| meltwater to soil micropores, macropores | `FLWQGX=FLWQX*BARE`; `FLWQGS=AMIN1(VOLP1(NUM)*XNPX,FLWQGX*FGRD(NUM))`; `FLWQGH=AMIN1(VOLPH1(NUM)*XNPX,FLWQGX*FMAC(NUM))` | `f77src/ecosys_core/watsub.f:1256-1261` |
| meltwater to litter | `FLWQR=FLWQX-FLWQG`: the covered share plus what the soil cannot take | `f77src/ecosys_core/watsub.f:1263-1264` |
| snow-soil vapor | `FLVC=ATCNVS*(VP1-VP2)*AREA*FSNW*BARE*XNPY`, soil vapor density with the Kelvin factor of `PSISV1` | `f77src/ecosys_core/watsub.f:1350-1370` |
| snow-soil conduction | `HFLWC=ATCNDS*(TK0M-TKWX1)*AREA*FSNW*BARE*XNPY`, `ATCNDS` the series conductance of snow and the top soil half-layer | `f77src/ecosys_core/watsub.f:1391-1414` |
| snow-litter and litter-soil vapor and heat | the same forms with `CVRD` in place of `BARE`, run `NPR=30` times | `f77src/ecosys_core/watsub.f:1447-1645` |

The soil water potential used here is recomputed from the soil retention curve (`f77src/ecosys_core/watsub.f:1284-1332`). These fluxes are added to the snow-side contribution to the soil surface (`FLWLW`, `FLWHLW`, `HFLWLW`) and to the litter (`FLWRLW`, `HFLWRLW`) (`f77src/ecosys_core/watsub.f:1660-1669`), which join the snow-free contributions in `FLWL(3,NUM)` and `FLWRL` ([surface_energy_balance.md](surface_energy_balance.md)). The hourly totals `FLSW`, `FLSWH`, `HFLSW`, `FLSWR`, `HFLSWR` are kept for other routines (`f77src/ecosys_core/watsub.f:1674-1678`).

In the branch where the soil surface layer has no bulk density but holds water or ice, `PSDX=PSL(L,NY,NX)-FCLX` uses the snow-layer index `L` as a soil-layer index (`f77src/ecosys_core/watsub.f:1306`); the corresponding soil-surface code uses `PSL(NU(NY,NX),NY,NX)` (`f77src/ecosys_core/watsub.f:1935`).

## Net transfer, freeze-thaw and layer update

The net transfer into each layer is its inflow minus the flow to the layer below; for the lowest layer it is its inflow minus everything discharged to the ground (`TFLWWX=FLW0W(L)-FLWRT-FLWLT-FLWQGH`, `f77src/ecosys_core/watsub.f:1733-1759`). The hourly sums `XFLWS`, `XFLWW`, `XFLWI`, `XHFLWW` (`f77src/ecosys_core/watsub.f:1725-1728`) are what `REDIST` applies.

Freeze-thaw follows the projected temperature `TK0X=(ENGY0+THFLWWX)/VHCPWMX` (`f77src/ecosys_core/watsub.f:1786-1792`). If it is below 273.15 K with liquid present, or above with snow or ice present, the latent heat is `TFLX1=VHCPWMX*(273.15-TK0X)/2.7185*XNPX`, limited by the snow and ice available to melt, `-333*TVOLWS*XNPX`, or the water available to freeze, `333*VOLW0X*XNPX` (`f77src/ecosys_core/watsub.f:1793-1816`). Melting takes snow and ice in proportion to their water content; freezing turns water into ice, not snow (`WFLXSX=0`, `f77src/ecosys_core/watsub.f:1813-1815`). The latent heat of fusion is 333 MJ m-3. The local layer state and temperature are then updated (`f77src/ecosys_core/watsub.f:1858-1870`); a layer whose heat capacity drops to `VHCPWX` or below takes the air temperature (layer 1) or the temperature of the layer above.

## Creation, snow runoff and disappearance

| Event | What happens | Citation |
|---|---|---|
| new snowpack | if layer 1 was below `VHCPWX` at the start of the hour and snow falls, the sub-step's snowfall, rain on snow and heat go straight into the hourly accumulators of layer 1 | `f77src/ecosys_core/watsub.f:2446-2459` |
| drift between cells | snow, water and ice moved by `QS1`, `QW1`, `QI1` are added to layer 1 of the receiving cell | `f77src/ecosys_core/watsub.f:2938-2974`, `f77src/ecosys_core/watsub.f:4773-4784`; see [lateral_flow_between_cells.md](lateral_flow_between_cells.md) |
| sub-step update | layer contents and temperature advance by the net transfers and freeze-thaw | `f77src/ecosys_core/watsub.f:4739-4754` |
| disappearance | if layer 1 was below `VHCPWX` at the start of the hour and the air is above 273.15 K, all snow, water and ice left in layer 1 move to the top soil layer (snow as ice, `FLWS/DENSI`) with their heat | `f77src/ecosys_core/watsub.f:4791-4822` |

The disappearance test uses the start-of-hour heat capacity `VHCPW(1)`, not the value updated within the hour, so a pack that melts out during an hour is handed to the soil in the following hour.

## Values read from input files

| Process | Fortran variable as read | File and page |
|---|---|---|
| initial snow depth | `DPTHSX`, stored as `DPTHS` | topography file, [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| snowfall, rain, air temperature, wind, humidity | weather-file variables | [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
| soil-side partition | `FHOL` | soil file row 10, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
