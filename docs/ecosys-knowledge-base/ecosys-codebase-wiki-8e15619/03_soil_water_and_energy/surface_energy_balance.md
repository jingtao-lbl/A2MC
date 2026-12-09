**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Ground-surface energy and water exchange in `watsub.f`: canopy and weather inputs, precipitation partition, cover fractions, radiation, boundary-layer resistances, the soil-surface and surface-litter energy balances, litter-soil water exchange, rainfall-energy crusting, and litter freeze-thaw
**Last verified:** 2026-11-27

# Surface energy balance

The ground surface of each cell is split into up to three surfaces that exchange energy with the canopy air: snow (fraction `FSNW`), bare soil and surface litter (fraction `FSNX=1-FSNW`, divided between soil `BARE` and litter `CVRD`). Each has its own radiation, latent, sensible and storage heat flux. The snowpack is documented in [snowpack.md](snowpack.md); this page covers the soil and litter surfaces and the inputs shared with the snowpack. Sign convention for heat fluxes: positive means into the surface (for example sensible heat `SFLXG=PARS*(TKQ-TK1)` is positive when the canopy air is warmer, `f77src/ecosys_core/watsub.f:2063`).

## What the canopy and weather hand in

`WATSUB` runs after `HOUR1` and before `UPTAKE` within the hour (`f77src/ecosys_driver/soil.f:110-132`), so the canopy terms it uses were produced by the previous hour's canopy calculation and copied in `HOUR1`.

| Variable | Meaning | Produced at |
|---|---|---|
| `RADG` | shortwave radiation at the ground surface (per cell) | `f77src/ecosys_core/hour1.f:2795`, `f77src/ecosys_core/hour1.f:2903` |
| `FRADG` | fraction of radiation reaching the ground, `1` minus the per-plant fractions `FRADP` | `f77src/ecosys_core/hour1.f:2929-2937` |
| `THS` | sky longwave radiation (per cell) | `f77src/ecosys_core/wthr.f:457` |
| `THRMCX` | longwave emitted by the canopy in the previous hour | `f77src/ecosys_core/hour1.f:3008` |
| `TLEX`, `TSHX` | canopy latent and sensible heat fluxes of the previous hour | `f77src/ecosys_core/hour1.f:3013-3014` |
| `TFLWCI`, `TFLWC` | precipitation that hits the canopy, and the part the canopy retains, `FLWC=AMAX1(0,AMIN1(PRECA*FRADP,VOLWCX-VOLWC))` | `f77src/ecosys_core/hour1.f:3038-3041` |
| `RAB`, `RIB` | isothermal boundary-layer resistance above the canopy and the isothermal Richardson number | `f77src/ecosys_core/hour1.f:2998-3003` |
| `ZT`, `ZD`, `ZR`, `ZS` | canopy height (tallest plant), zero-plane displacement, roughness height, soil-surface roughness (`0.020` m over soil, `ZW=0.01` m over water) | `f77src/ecosys_core/hour1.f:2296-2298`, `f77src/ecosys_core/hour1.f:2974-2977`, `f77src/ecosys_core/hour1.f:2987-2989`, `f77src/ecosys_core/hour1.f:1025-1029` |
| `VPA`, `UA` | air vapor density, wind speed (with `TKA` the air temperature, both from the weather file) | `f77src/ecosys_core/wthr.f:438`, `f77src/ecosys_core/wthr.f:127` |
| `PRECA`, `PRECW`, `PRECR`, `PRECI`, `PRECQ`, `PRECU` | rain plus irrigation, snow, rain, surface irrigation, rain plus snow, subsurface irrigation (per cell) | `f77src/ecosys_core/wthr.f:452-456` |

The canopy air state follows from the previous hour's canopy fluxes: `VPQ=VPA-TLEX/(VAP*AREA(3,NUM))` and `TKQ=TKA-TSHX/(1.25E-03*AREA(3,NUM))`, where `VAP=2465.0` is the latent heat of evaporation per cubic metre of water and `1.25E-03` the heat capacity of air (`f77src/ecosys_core/watsub.f:538-541`, `f77src/ecosys_core/starts.f:126`). All ground-surface fluxes are driven by `TKQ` and `VPQ`, not by `TKA` and `VPA`.

## Cover fractions

| Quantity | Equation | Citation |
|---|---|---|
| snow cover | `FSNW=AMIN1(1.0,SQRT(DPTHS/DPTHSX))`, `DPTHSX=0.075` m | `f77src/ecosys_core/watsub.f:353-354`, `f77src/ecosys_core/watsub.f:77` |
| bare-soil fraction of snow-free ground | `BARE=AMIN1(1,AMAX1(0,EXP(-0.8E-02*ORGC(0)/AREA(3,0))))` if the litter heat capacity `VHCP1(0)` exceeds `VHCPRX`, else `BARE=1`; litter fraction `CVRD=1-BARE` | `f77src/ecosys_core/watsub.f:355-361` |
| bare soil allowing for free surface water | `BAREW=AMAX1(0,BARE-AMIN1(1,AMAX1(0,XVOLT/VOLWD)))`, `CVRDW=1-BAREW`; ponded water counts as cover | `f77src/ecosys_core/watsub.f:711-717` |

`ORGC(0)` is the litter carbon, `VHCPRX=4.190E-05*AREA` the minimum litter heat capacity below which the litter is ignored (`f77src/ecosys_core/starts.f:605`). The initial snow depth `DPTHS` is the topography-file field `DPTHSX` ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)); the `DPTHSX` inside `WATSUB` is a different, local constant.

## Precipitation partition

Per hour (`f77src/ecosys_core/watsub.f:397-419`):

| Flux | Equation | Goes to |
|---|---|---|
| `FLWQW` | `(PRECA-TFLWC)*FSNW` | rain on the snowpack |
| `FLWSW` | `PRECW` | snowfall, all to the snowpack |
| `FLWQB` | `(PRECA-TFLWC)*FSNX` | rain on snow-free ground |
| `FLWQBX` | `FLWQB*CVRD` | rain on litter |
| `FLWQAX` | `FLWQB*BARE` | rain on bare soil |
| `FLWQAS`, `FLWQAH` | `FLWQAX*FGRD(NUM)`, `FLWQAX*FMAC(NUM)` | soil micropores, soil macropores |

When there is neither rain nor snow the same equations run with `PRECA=0`, so canopy retention `TFLWC` is removed from the ground. Heat travels with the water at the air temperature: `4.19*TKA` per unit rain and `2.095*TKA` per unit snow (`f77src/ecosys_core/watsub.f:400-405`). `FMAC=FHOL*VOLAH1/VOLAH` is the macropore fraction and `FGRD=1-FMAC` (`f77src/ecosys_core/watsub.f:249-257`), with `FHOL` the soil-file macropore fraction ([soil_file.md](../02_inputs_and_initialization/soil_file.md)). Each sub-step receives the hourly amount times `XNPH` (`f77src/ecosys_core/watsub.f:460-468`). Within the sub-step, rain to the soil that exceeds the air-filled micropore and macropore space of the surface layer is diverted to the litter (`FLQRS`, `FLQRH`, `f77src/ecosys_core/watsub.f:734-749`). Subsurface irrigation `PRECU` enters layer `LWDPTH`, the first layer whose bottom is at or below the management depth `WDPTH` (`f77src/ecosys_core/watsub.f:148-153`, `f77src/ecosys_core/watsub.f:259-263`).

## Radiation

| Quantity | Equation | Citation |
|---|---|---|
| shortwave to soil, litter | `RADXG=RADG*XNPH*FSNX*BARE`, `RADXR=RADG*XNPH*FSNX*CVRD*XNPR` | `f77src/ecosys_core/watsub.f:497-500` |
| longwave incident | `THRYX=(THS*FRADG+THRMCX)*XNPH`, split by the same fractions | `f77src/ecosys_core/watsub.f:501-504` |
| longwave emission coefficients | `THRMS=EMMS*2.04E-10*AREA*FSNX*BARE*XNPH`, `THRMR=EMMR*2.04E-10*AREA*FSNX*CVRD*XNPZ`; emitted longwave is coefficient times `T**4` | `f77src/ecosys_core/watsub.f:507-510`, `f77src/ecosys_core/watsub.f:1989`, `f77src/ecosys_core/watsub.f:2222` |
| soil albedo | `ALBG=(ALBS*BKVL+0.06*VOLWXG+0.30*VOLIXG)/(BKVL+VOLWXG+VOLIXG)`, weighted by soil mass and surface water and ice | `f77src/ecosys_core/watsub.f:1980-1987` |
| litter albedo | `ALBR=(0.20*BKVL(0)+0.06*VOLW1(0)+0.30*VOLI1(0))/(BKVL(0)+VOLW1(0)+VOLI1(0))` | `f77src/ecosys_core/watsub.f:2111-2112` |
| net radiation | `RFLXG=(1-ALBG)*RADXG+THRYG-THRMS*TK1**4` | `f77src/ecosys_core/watsub.f:1988-1990` |

`ALBS` is the soil-file header field "wet soil albedo" ([soil_file.md](../02_inputs_and_initialization/soil_file.md)). `2.04E-10` is the Stefan-Boltzmann constant in MJ m-2 K-4 h-1, and the emissivities are `EMMS=EMMW=EMMR=0.97` (`f77src/ecosys_core/watsub.f:76`).

## Boundary-layer resistances

| Quantity | Equation | Citation |
|---|---|---|
| canopy resistance to the ground | `ALFZ=2*(1-FRADG)`; `RAC=AMIN1(RACX,AMAX1(0,ZT*EXP(ALFZ)/(ALFZ/RAB)*AMAX1(0,EXP(-ALFZ*ZS/ZT)-EXP(-ALFZ*(ZD+ZR)/ZT))))`, `RAC=0` without a canopy | `f77src/ecosys_core/watsub.f:527-537` |
| ground, litter | `RAG=RAC+RAB`; `RAGR=RAG+RARX` | `f77src/ecosys_core/watsub.f:567-570` |
| diffusion through litter | `RAR=DLYRR/WGSGR`, `DFVR=THETPX0*POROQ*THETPX0/POROS(0)`, `RAR1=RAG+RAR/DFVR` | `f77src/ecosys_core/watsub.f:566`, `f77src/ecosys_core/watsub.f:571-573` |
| soil through bare and covered parts | `RAGS=1/(BAREW/RAGR+CVRDW/RAR1)` | `f77src/ecosys_core/watsub.f:718` |
| stability correction | `RI=AMAX1(-0.3,AMIN1(0.075,RIB*(TKQ-T)))`; `RAGX=AMAX1(RAM,0.8*R,AMIN1(1.2*R,R0/(1-10*RI)))` where `R` is the previous value and `R0` the isothermal one | `f77src/ecosys_core/watsub.f:2009-2013`, `f77src/ecosys_core/watsub.f:2206-2209` |

The stability correction can change a resistance by at most 20 percent per evaluation, because the previous value bounds it on both sides, and the updated value is kept (`RAGS(NY,NX)=RAGX`, `f77src/ecosys_core/watsub.f:2013`). `UAG`, the below-canopy wind speed (`f77src/ecosys_core/watsub.f:533`), is computed but used only in a commented-out diagnostic. The conductances used in the flux equations are area times sub-step length divided by resistance: `PAREG=AREA*XNPH*FSNX`, `PARSG=1.25E-03*AREA*XNPH*FSNX`, and per evaluation `PARE=PAREG/(RA+RZ)`, `PARS=PARSG/RA`, with `RZ=0.0139` h m-1 a surface resistance to evaporation (`f77src/ecosys_core/watsub.f:574-581`, `f77src/ecosys_core/watsub.f:2038-2039`, `f77src/ecosys_core/watsub.f:77`).

## Soil surface energy balance

Computed once per sub-step when the cell has snow-free ground and a surface layer with soil or enough water (`IF(FSNX.GT.0.0.AND.(BKDS(NUM).GT.ZERO.OR.VHCP1(NUM).GT.VHCPNX))`, `f77src/ecosys_core/watsub.f:1886-1887`).

| Term | Equation | Citation |
|---|---|---|
| surface water potential | `PSISM1(NUM)` from the retention curve at `THETW1=VOLW1/VOLY` (see [vertical_soil_water_and_heat.md](vertical_soil_water_and_heat.md)), plus osmotic `PSISV1=PSISM1+PSISO` | `f77src/ecosys_core/watsub.f:1907-1958` |
| surface vapor density | `VP1=2.173E-03/TK1*0.61*EXP(5360*(3.661E-03-1/TK1))*EXP(18*PSISV1/(8.3143*TK1))` | `f77src/ecosys_core/watsub.f:2041-2043` |
| evaporation | `EVAPG=AMAX1(PARE*(VPQ-VP1),-AMAX1(0,VOLW2(NUM)*XNPX))`; negative is evaporation, positive condensation | `f77src/ecosys_core/watsub.f:2044-2045` |
| latent heat | `EFLXG=EVAPG*VAP` | `f77src/ecosys_core/watsub.f:2046` |
| heat carried by the vapor | `VFLXG=EVAPG*4.19*TK1` if evaporating, `EVAPG*4.19*TKQ` if condensing | `f77src/ecosys_core/watsub.f:2047-2051` |
| sensible heat | `SFLXG=PARS*(TKQ-TK1)` | `f77src/ecosys_core/watsub.f:2063` |
| heat into the soil | `HFLXG=RFLXG+EFLXG+SFLXG+VFLXG` | `f77src/ecosys_core/watsub.f:2064-2065` |

The vapor density uses a Clausius-Clapeyron form (0.61 kPa at 273.15 K) converted to Mg m-3 by `2.173E-03/T`, and the Kelvin factor lowers it for drier soil. The soil temperature `TK1` is not adjusted to close the balance; `HFLXG` enters the top soil layer as part of the surface heat flux `HFLWL(3,NUM)` (`f77src/ecosys_core/watsub.f:2427`, `f77src/ecosys_core/watsub.f:2499`). With snow on the whole cell (`FSNX=0`) all these terms are zero (`f77src/ecosys_core/watsub.f:2461-2481`).

## Surface litter energy balance

Litter is treated when its heat capacity exceeds `VHCPRX` (`f77src/ecosys_core/watsub.f:2085`); otherwise its temperature is set to the soil-surface temperature (`f77src/ecosys_core/watsub.f:2398-2399`). It runs `NPR=30` cycles per sub-step (`DO 5000 NN=1,NPR`, `f77src/ecosys_core/watsub.f:2192`).

| Term | Equation | Citation |
|---|---|---|
| litter water potential | from `THETWR=AMIN1(VOLWRX,VOLW1(0))/VOLR` with the litter retention curve (`FC(0)=0.5*FVOLR`, `WP(0)=0.125*FVOLR`, `SRP(0)=1`) | `f77src/ecosys_core/watsub.f:2229-2247`, `f77src/ecosys_core/hour1.f:600-607` |
| evaporation | `EVAPR2=AMAX1(-AMAX1(0,VOLWR2*XNPX),PARE*(VPQ-VPR))` | `f77src/ecosys_core/watsub.f:2264-2265` |
| litter-soil vapor flux | `FLVC=ATCNVR*(VPR-VP1)*AREA*FSNX*CVRD*XNPZ`, capped by `FLVX`, the flux that equalizes vapor density in the two air volumes | `f77src/ecosys_core/watsub.f:2282-2299` |
| litter-soil conduction | `HFLWC=ATCNDR*(TKXR-TK1X)*AREA*FSNX*CVRD*XNPZ`, capped by `HFLWX`, the heat that brings both to their mixed temperature `TKY` | `f77src/ecosys_core/watsub.f:2300-2310` |
| litter temperature | `TKR1=(ENGYR+HFLXR2+HWFLM2-HWFLV2-HFLCR2)/VHCPR2`, reset to `TK1(0)` if the heat capacity or the temperature changes by more than 2.5 percent in one cycle | `f77src/ecosys_core/watsub.f:2354-2369` |

`ATCNDR` is the series (harmonic) conductance of litter and soil half-layers, `2*TCNDR*TCND1/(TCNDR*DLYR(3,NUM)+TCND1*DLYRR)` (`f77src/ecosys_core/watsub.f:2187-2188`), with litter conductivity `TCNDR` a de Vries type weighted mean of litter solid (`9.050E-04`), water, ice (`7.844E-03`) and air (`f77src/ecosys_core/watsub.f:2177-2181`). Free convection raises the water and air conductivities by a Nusselt factor `XNUS=AMAX1(1.0,0.68+0.67*RYLN**0.25/DNUS)` that grows with the temperature difference (`f77src/ecosys_core/watsub.f:2154-2174`); [vertical_soil_water_and_heat.md](vertical_soil_water_and_heat.md) gives the soil form. `DLYRR=AMAX1(2.5E-03,DLYR(3,0))` is the litter thickness (`f77src/ecosys_core/watsub.f:383`).

## Collected surface fluxes

After the soil and litter balances, the water and heat entering the top soil layer and the litter are (`f77src/ecosys_core/watsub.f:2421-2429`, `f77src/ecosys_core/watsub.f:2493-2501`): `FLWL(3,NUM)=FLWLW+FLWLG` with `FLWLG=FLQM+EVAPG+FLV1` (rain into micropores, evaporation, litter-to-soil vapor) and `FLWLW` from the snowpack; macropore inflow `FLWHL(3,NUM)=FLWHLW+FLWHLG`; heat `HFLWL(3,NUM)=HFLWLW+HFLWLG` with `HFLWLG=HWFLQM+HFLXG+HWFLV1+HFLCR1`; litter water `FLWRL=FLWRLW+FLWRLG` with `FLWRLG=FLYM+EVAPR-FLV1`.

## Litter-soil water exchange

Water moves between the litter and the top soil layer by capillarity (`f77src/ecosys_core/watsub.f:2548-2629`): `FLQX=AVCNDR*(PSIST0-PSIST1)*AREA(3,NUM)*CVRDW*XNPH`, where `PSIST0` and `PSIST1` are the total (matric plus gravitational plus osmotic) potentials of litter and soil, and `AVCNDR=2*CNDR*CND1/(CNDR*DLYR(3,NUM)+CND1*DLYRR)` combines the litter conductivity `HCND(3,K0,0)` and the crust-reduced soil conductivity `HCND(3,K1,NUM)*FKSAT` (`f77src/ecosys_core/watsub.f:2564-2576`). The flux is capped by the source water and the receiving air space, and water above saturation `THETS` is pushed on (`f77src/ecosys_core/watsub.f:2578-2615`). Over a water surface (no bulk density) all free litter water moves to the surface layer each sub-step, `FLQR=XVOLW*XNPX` (`f77src/ecosys_core/watsub.f:2653-2660`). Free litter water also enters empty macropores of the top layer, `FLQHR=AMIN1(XVOLW*XNPX,VOLPH1(NUM))` (`f77src/ecosys_core/watsub.f:2688-2695`). Ponded water that remains after this is what becomes surface runoff ([lateral_flow_between_cells.md](lateral_flow_between_cells.md)).

## Rainfall energy and surface crusting

Rain drop impact lowers the saturated conductivity of the top soil layer (`f77src/ecosys_core/watsub.f:796-816`):

| Quantity | Equation |
|---|---|
| direct rain energy per mm | `ENGYD=AMAX1(0,8.95+8.44*LOG(PRECM))`, `PRECM` the rain intensity in mm h-1 |
| canopy drip energy per mm | `ENGYB=AMAX1(0,15.8*SQRT(AMIN1(2.5,ZT))-5.87)` |
| energy this sub-step | `ENGYPM=(ENGYD*PRECD+ENGYB*PRECB)*EXP(-2*HV)*BARE*XNPH`, `HV` the ponded depth above retention in mm |
| cumulative energy | `ENGYP=ENGYP+ENGYPM`, decayed by `ENGYP*(1-FENGYP)` each hour with `FENGYP=1.0E-03` (`f77src/ecosys_core/watsub.f:115`, `f77src/ecosys_core/watsub.f:99`) |
| conductivity factor | `FKSAT=EXP(-2.0E-03*(CSILT+CCLAY)*ENGYP)` |

`FKSAT` multiplies the conductivity of the top layer in vertical, lateral and boundary flow (`f77src/ecosys_core/watsub.f:3315-3319`, `f77src/ecosys_core/watsub.f:4138-4142`). `ENGYPM` is also passed to `erosion.f` (comment, `f77src/ecosys_core/watsub.f:792`).

## Litter freeze-thaw

Litter water freezes or ice melts when the projected temperature `TK1X=(ENGYR+HFLWRL)/VHCP1X` crosses `TFREEZ=-9.0959E+04/(PSISM1(0)-333.0)`, which is 273.15 K for zero potential (`f77src/ecosys_core/watsub.f:2718-2731`). The latent heat is `TFLX1=VHCP1(0)*(TFREEZ-TK1X)/((1+TFREEZ*6.2913E-03)*(1-0.10*PSISM1(0)))*XNPX`, limited by the ice (`333*DENSI*VOLI1(0)*XNPX`) or water (`333*VOLW1X*XNPX`) present, and the water change is `WFLXR=-TFLX/333` (`f77src/ecosys_core/watsub.f:2732-2740`). The same form is used in the soil ([vertical_soil_water_and_heat.md](vertical_soil_water_and_heat.md)).

## Values read from input files

| Process | Fortran variable as read | File and page |
|---|---|---|
| soil albedo | `ALBS` | soil file header, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| surface retention, crust | `CSILT`, `CSAND` (clay is derived), `CORGC` | soil file rows 8, 9, 15, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| initial surface litter (its carbon `ORGC(0)` sets `BARE`; `VOLWRX` and `VOLR` are built from the litter pools `RC0`, `f77src/ecosys_core/hour1.f:590-593`) | `RSC(1,0)`, `RSC(0,0)`, `RSC(2,0)` | soil file header, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| macropore partition of rain | `FHOL` | soil file row 10, [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| initial snow depth and so `FSNW` | `DPTHSX` (stored as `DPTHS`) | topography file, [site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md) |
| sub-step count | `NPX` | options file, [weather_and_options_files.md](../02_inputs_and_initialization/weather_and_options_files.md) |
