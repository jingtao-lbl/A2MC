**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Water and heat flux across soil-layer faces in `watsub.f` (the same code serves vertical and lateral faces): water stores, retention curve, conductivity table, Darcy, Green-Ampt and Richards regimes, flux limits, macropores, vapor, thermal conductivity, freeze-thaw, state update and wetting front
**Last verified:** 2026-11-27

# Soil water and heat flux

One loop computes water, vapor and heat flux across every face of every soil layer (`DO 4400 L=1,NL`, `DO 4320 N=NCN(N2,N1),3`, `f77src/ecosys_core/watsub.f:3022-3029`). `N=3` is the face to the layer below; `N=1` and `N=2` are the faces to the east and south neighbor cells, covered in [lateral_flow_between_cells.md](lateral_flow_between_cells.md). Everything on this page applies to all three directions unless it says otherwise; the direction enters only through `HCND(N,...)`, `DLYR(N,...)` and `AREA(N,...)`.

## Water stores of a layer

Each layer has a micropore domain and a macropore domain.

| Store | Micropores | Macropores | Defined at |
|---|---|---|---|
| pore volume | `VOLA=POROS*VOLY` | `VOLAH=FHOL*VOLT`, reduced by clay swelling `VOLAH1=AMAX1(0,VOLAH-FVOLAH*CCLAY*(VOLW1/VOLY-WP)*VOLT)` with `FVOLAH=0.0` | `f77src/ecosys_core/hour1.f:734-735`, `f77src/ecosys_core/watsub.f:194-195`, `f77src/ecosys_core/watsub.f:98` |
| water, ice | `VOLW1`, `VOLI1` | `VOLWH1`, `VOLIH1` | `f77src/ecosys_core/watsub.f:180-184` |
| air | `VOLP1=AMAX1(0,VOLA1-VOLW1-VOLI1)`; `VOLP1Z` keeps the sign, negative when over-full | `VOLPH1`, `VOLPH1Z` likewise | `f77src/ecosys_core/watsub.f:185-202` |
| heat capacity | `VHCP1=VHCM+4.19*(VOLW1+VOLWH1)+1.9274*(VOLI1+VOLIH1)` (MJ K-1) | | `f77src/ecosys_core/watsub.f:227-228` |

`VOLT` is the layer volume, `VOLX=VOLT*FMPR` the volume without rock and macropores and `VOLY` the micropore volume basis (`f77src/ecosys_core/hour1.f:670`, `f77src/ecosys_core/hour1.f:679-680`); `FMPR=(1-ROCK)*(1-FHOL)` and `POROS` follow from the soil file ([soil_file.md](../02_inputs_and_initialization/soil_file.md), [initialization.md](../02_inputs_and_initialization/initialization.md)). `VHCM` is the heat capacity of the solid phase.

## Water retention curve

The matric potential `PSISM1` (MPa) of a layer with water content `THETA=VOLW1/VOLY` (bounded below by the hygroscopic content `THETY` and above by `POROS`) is, for example at the top layer (`f77src/ecosys_core/watsub.f:1907-1922`) and for every face pair (`f77src/ecosys_core/watsub.f:3110-3121`):

| Range | Equation |
|---|---|
| `THETA < FC` | `PSISM1=AMAX1(PSIHY,-EXP(PSIMX+(FCL-LOG(THETA))/FCD*PSIMD))` |
| `FC <= THETA < POROS-DTHETW` | `PSISM1=-EXP(PSIMS+((PSL-LOG(THETA))/PSD)**SRP*PSISD)` |
| `THETA >= POROS-DTHETW` | `PSISM1=PSISE` |

| Symbol | Definition | Citation |
|---|---|---|
| `PSIMX`, `PSIMN`, `PSIMS` | `LOG(-PSIFC)`, `LOG(-PSIWP)`, `LOG(-PSIPS)` | `f77src/ecosys_core/starts.f:473-475` |
| `PSIMD`, `PSISD` | `PSIMN-PSIMX`, `PSIMX-PSIMS` | `f77src/ecosys_core/starts.f:476-477` |
| `FCL`, `WPL`, `PSL` | `LOG(FC)`, `LOG(WP)`, `LOG(POROS)` | `f77src/ecosys_core/hour1.f:757-761` |
| `FCD`, `PSD` | `FCL-WPL`, `PSL-FCL` | `f77src/ecosys_core/hour1.f:762-763` |
| `SRP` | 0.25 if `CORGC>FORGC`, 0.33 if `CORGC>0.5*FORGC`, else 1.00 (`FORGC=0.1E+06` g Mg-1) | `f77src/ecosys_core/hour1.f:750-756`, `f77src/ecosys_core/starts.f:55` |
| `PSIPS`, `PSISE` | `-0.5E-03` MPa; `PSISE=PSIPS` is the potential at saturation | `f77src/ecosys_core/starts.f:41`, `f77src/ecosys_core/starts.f:1048` |
| `PSISA` | `-1.5E-03` MPa, the threshold for "saturated" in the flow-regime choice below | `f77src/ecosys_core/starts.f:1049` |
| `PSIHY` | `-2500.0` MPa, hygroscopic floor | `f77src/ecosys_core/starts.f:56` |
| `THETY` | `EXP((PSIMX-LOG(-PSIHY))*FCD/PSIMD+FCL)`, the content at `PSIHY` | `f77src/ecosys_core/hour1.f:856-857` |
| `DTHETW` | `1.0E-06` | `f77src/ecosys_core/watsub.f:98` |

So below field capacity the curve is linear in log potential against log water content through the field-capacity and wilting-point points, and between field capacity and saturation it runs from `PSIFC` to `PSIPS` with curvature `SRP`. `PSIFC`, `PSIWP`, `FC`, `WP` and `CORGC` are soil-file fields ([soil_file.md](../02_inputs_and_initialization/soil_file.md)). A layer with no soil mass but with water (a pond or ice layer) uses an ice-based curve with `FCX=FCI*THETIX`, `WPX=WPI*THETIX`, `FCI=0.05`, `WPI=0.025` (`f77src/ecosys_core/watsub.f:3129-3146`, `f77src/ecosys_core/starts.f:56`).

## Conductivity lookup table

`HOUR1` builds, for every layer, 100 water-content classes `K`, with class `K` at content `THETK(K)=POROS-(K-1)/100*POROS` (class 1 saturated) and potential `PSISK(K)` from the retention curve, then a Green and Corey (Millington-Quirk) style conductivity (`f77src/ecosys_core/hour1.f:907-943`). The table sits inside the `HOUR1` reset block `IF(IFLGS(NY,NX).NE.0)` (`f77src/ecosys_core/hour1.f:617-1060`), so it is rebuilt at the start of a run and after disturbances, not every hour:

`HCND(N,K,L)=KSAT*YK*SUM1/SUM2`, with `YK=((100-(K-1))/100)**1.33`, `SUM1` the sum over `M>=K` of `(2M+1-2K)/PSISK(M)**2`, and `SUM2` the sum over all classes of `(2K-1)/PSISK(K)**2`.

`KSAT` is `SCNV` for `N=3` and `SCNH` for `N=1,2` (`f77src/ecosys_core/hour1.f:933`, `f77src/ecosys_core/hour1.f:943`). They are the soil-file saturated conductivities converted to m2 MPa-1 h-1 ([soil_file.md](../02_inputs_and_initialization/soil_file.md)), or estimated as `1.54*((POROS-THETF)/THETF)**2` from the water content `THETF` at -0.033 MPa when unknown (`f77src/ecosys_core/hour1.f:867-891`). The saturation threshold `THETS(L)` is the class content at which `PSISK` first falls below `PSISA` (`f77src/ecosys_core/hour1.f:934-937`). In `WATSUB` a layer's class is `K=MAX(1,MIN(100,INT(100*(POROS-THETW)/POROS)+1))` (`f77src/ecosys_core/watsub.f:3217-3220`), so conductivity is a step function of relative air-filled porosity in 1 percent steps.

## Flow regime: Darcy, Green-Ampt or Richards

For each face, source `(N3,N2,N1)` and destination `(N6,N5,N4)`, the regime depends on whether each side's matric potential `PSISA1` exceeds the threshold `PSISA` (`f77src/ecosys_core/watsub.f:3213-3308`):

| Source | Destination | Regime (source comment) | Water content used for potential and conductivity |
|---|---|---|---|
| saturated | saturated | "Darcy flow if both cells are saturated" | current contents of both sides |
| saturated | unsaturated | "Green-Ampt flow if source cell saturated" | source current; destination `VOLWX1`, the content ahead of the wetting front, with class from `AMIN1(THETS,THETWL)` |
| unsaturated | saturated | "Green-Ampt flow if adjacent cell saturated" | source `VOLWX1`; destination current |
| unsaturated | unsaturated | "Richards flow if neither cell is saturated" | current contents of both sides |

All four regimes then use the same flux equation; they differ only in which water content sets the potential and the conductivity. The conductivities are `CND1=HCND(N,K1,N3)` (times `FKSAT` for the top layer, [surface_energy_balance.md](surface_energy_balance.md)) and `CNDL=HCND(N,KL,N6)` (`f77src/ecosys_core/watsub.f:3315-3320`), combined as a series conductance over the two half-layers, `AVCNDL=2*CND1*CNDL/(CND1*DLYR(N,N6)+CNDL*DLYR(N,N3))` (`f77src/ecosys_core/watsub.f:3351-3356`).

## Micropore water flux

| Step | Equation | Citation |
|---|---|---|
| total potential | `PSIST=PSISM1+PSISH+PSISO`; gravitational `PSISH=0.0098*(ALT-DPTH(L))`, osmotic `PSISO=-8.3143E-06*TKS*CION` | `f77src/ecosys_core/watsub.f:3328-3329`, `f77src/ecosys_core/hour1.f:1932-1933` |
| unlimited flux | `FLQX=AVCNDL*(PSIST1-PSISTL)*AREA(N,N3)*XNPH` | `f77src/ecosys_core/watsub.f:3368` |
| saturation excess | if the source is wetter than `THETS`, add `AMIN1((THETW1-THETS)*VOLY,AMAX1(0,(THETS(N6)-THETWL)*VOLY(N6)))*XNPX` (and the mirror for upward or westward flow) | `f77src/ecosys_core/watsub.f:3369-3392` |
| limits | `FLQL=AMAX1(0,AMIN1(FLQZ,VOLW2(N3)*XNPX,VOLP1(N6)*XNPX))` for positive flow; the mirror for negative flow | `f77src/ecosys_core/watsub.f:3377-3396` |
| over-full layer below | for `N=3`, if `VOLP1Z(N6)<0`, add the negative excess so the lower layer expels water upward | `f77src/ecosys_core/watsub.f:3402-3407` |
| heat carried | `HWFLQL=4.19*TK1*FLQL`, at the source temperature | `f77src/ecosys_core/watsub.f:3408-3412` |

`VOLW2` is the source water already reduced by fluxes computed earlier in the same sub-step (`f77src/ecosys_core/watsub.f:3413-3414`), so the limit is sequential through the sweep: layers top to bottom, cells west to east and north to south. `VOLW2` of a cell is reset to its start-of-sub-step value when that cell's turn comes (`f77src/ecosys_core/watsub.f:853`), so inflow received from a western or northern neighbor earlier in the sweep does not raise the limit. `FLQ2`, the flux without the saturation excess (`f77src/ecosys_core/watsub.f:3379-3380`), becomes `FLWLX` and drives the wetting-front content `VOLWX1` (`f77src/ecosys_core/watsub.f:3536`, `f77src/ecosys_core/watsub.f:4940-4942`).

## Macropores

| Quantity | Equation | Citation |
|---|---|---|
| macropore geometry | radius `HRAD=0.5E-03` m; number `NHOL=INT(VOLAH/(3.1416*HRAD**2*VOLTI))`; spacing `PHOL=1/SQRT(3.1416*NHOL)` | `f77src/ecosys_core/hour1.f:958-965` |
| conductivity (Poiseuille) | `CNDH=3.6E+03*3.1416*NHOL*HRAD**4/(8*VISCWL)`, `VISCWL` water viscosity at the soil temperature | `f77src/ecosys_core/hour1.f:966-968` |
| current conductivity | `CNDH1=CNDH*(VOLAH1/VOLAH)**2` | `f77src/ecosys_core/watsub.f:249-252` |
| face conductance | `AVCNHL=2*CNDH1(N3)*CNDH1(N6)/(CNDH1(N3)*DLYR(N,N6)+CNDH1(N6)*DLYR(N,N3))` | `f77src/ecosys_core/watsub.f:677-684` |
| driving potential | `PSISH1=PSISH+0.0098*DLYR(3)*(AMIN1(1,AMAX1(0,VOLWH1/VOLAH1))-0.5)`: gravity plus the water level in the macropore | `f77src/ecosys_core/watsub.f:3424-3427` |
| flux | `FLWHX=AVCNHL*(PSISH1-PSISHL)*AREA(N,N3)*XNPH`; lateral either way, limited by source water and destination air; vertical downward only, limited by source water plus inflow from above | `f77src/ecosys_core/watsub.f:3437-3454` |
| macropore to micropore | `FINHX=6.283*HCND(2,1,L)*AREA(3,L)*(PSISE-PSISA1)/LOG(PHOL/HRAD)*XNPH` (radial flow from a cylinder), limited by macropore water and micropore air | `f77src/ecosys_core/watsub.f:4589-4603` |

Macropore flow needs macropore volume on both sides (`f77src/ecosys_core/watsub.f:3422-3423`). If it fails because the destination has no macropore air, the flag `IFLGH=1` stops macropore flow on every later face of that cell in the sub-step (`f77src/ecosys_core/watsub.f:3466-3470`, reset at `f77src/ecosys_core/watsub.f:3021`).

## Vapor flux

When both sides have air-filled porosity above `THETX=1.0E-03` (`f77src/ecosys_core/starts.f:93`): vapor densities with the Kelvin factor, conductivities `CNV=WGSGL*THETPM*POROQ*THETPM/POROS` with `POROQ=0.66` (`f77src/ecosys_core/starts.f:58`), series conductance `ATCNVL`, flux `FLVC=ATCNVL*(VP1-VPL)*AREA(N,N3)*XNPH` capped by the equal-vapor-density flux `FLVX`; the vapor carries `(4.19*TK1+VAP)` per unit (`f77src/ecosys_core/watsub.f:3493-3529`). Total water flux on the face is `FLWL=FLQL+FLVL` (`f77src/ecosys_core/watsub.f:3535`).

## Thermal conductivity and heat flux

| Quantity | Equation | Citation |
|---|---|---|
| free-convection factor | `RYLN=AMIN1(1.0E+04,RYLX*ABS(dT)*1.0E-06*AMAX1(0,THETA-TRB)**3)`; `XNUS=AMAX1(1,0.68+0.67*RYLN**0.25/DNUS)` for water (`TRBW=0.375`) and air (`TRBA=0`) | `f77src/ecosys_core/watsub.f:3573-3583`, `f77src/ecosys_core/watsub.f:85-91` |
| layer conductivity | `TCND=(STC+THETWX*2.067E-03*XNUSW+0.611*THETIX*7.844E-03+WTHET*THETPX*9.050E-05*XNUSA)/(DTC+THETWX+0.611*THETIX+WTHET*THETPX)`, `WTHET=1.467-0.467*THETPY` | `f77src/ecosys_core/watsub.f:3584-3591` |
| solid phase | `STC`, `DTC` weighted by organic, mineral, sand and rock volume fractions | `f77src/ecosys_core/hour1.f:976-984` |
| face conductance | `ATCNDL=2*TCND1*TCND2/(TCND1*DLYR(N,N6)+TCND2*DLYR(N,N3))` | `f77src/ecosys_core/watsub.f:3616-3617` |
| conduction | `HFLWC=ATCNDL*(TK1X-TKLX)*AREA(N,N3)*XNPH`, capped by `HFLWX=(TK1X-TKY)*VHCP1(N3)*XNPX`, the heat that would bring both layers to their mixed temperature | `f77src/ecosys_core/watsub.f:3645-3653` |
| total heat on the face | `HFLWL=HWFLWL+HWFLHL+HFLWSX`: convection with micropore water and vapor, convection with macropore water, conduction | `f77src/ecosys_core/watsub.f:3654` |

Conductivities are in MJ m-1 K-1 h-1: water `2.067E-03` (0.57 W m-1 K-1), ice `7.844E-03` (2.18), air `9.050E-05` (0.025). `TK1X` for the top layer of a snow-free cell includes the surface heat `HFLXG` (`f77src/ecosys_core/watsub.f:3632-3633`).

## Soil freeze-thaw

| Quantity | Equation | Citation |
|---|---|---|
| freezing point | `TFREEZ=-9.0959E+04/(PSISMX-333.0)`, `PSISMX=PSISA1+PSISO` | `f77src/ecosys_core/watsub.f:4633-4634` |
| projected temperature | `TK1X=(ENGY1+THFLWL+HWFLU1)/VHCP1X` after this sub-step's net water and heat | `f77src/ecosys_core/watsub.f:4635-4642` |
| micropore latent heat | `TFLX1=VHCP1AX*(TFREEZ-TK1X)/((1+6.2913E-03*TFREEZ)*(1-0.10*PSISMX))*XNPX`, limited by ice `-333*DENSI*VOLI1*XNPX` or water `333*VOLW1X*XNPX`; `WFLXL=-TFLX/333` | `f77src/ecosys_core/watsub.f:4643-4659` |
| macropore latent heat | the same with `VHCP1BX` and macropore water and ice, triggered at 273.15 K | `f77src/ecosys_core/watsub.f:4668-4683` |

Freezing point depression therefore follows the total (matric plus osmotic) potential: at -1.5 MPa, `TFREEZ` is about 272.0 K. The hourly sums `THAW`, `THAWH`, `HTHAW` (`f77src/ecosys_core/watsub.f:4693-4695`) are applied by `REDIST`.

## State update and wetting front

Within the hour, for `M.NE.NPH`, each layer's local water, ice, air, porosities, macropore conductivity and temperature are updated (`f77src/ecosys_core/watsub.f:4929-5026`): `VOLW1=VOLW1+TFLWL+FINHL+TWFLXL+FLU1` and `TK1=(ENGY1+THFLWL+TTFLXL+HWFLU1)/VHCP1`. The new temperature is discarded if it differs from the old by more than 2.5 percent (`f77src/ecosys_core/watsub.f:5016-5021`). After the hour `REDIST` applies the accumulated fluxes and relaxes the wetting-front content toward the actual content by 1 percent per hour, `VOLWX=AMIN1(VOLW,VOLWX+0.01*(VOLW-VOLWX))` (`f77src/ecosys_core/redist.f:4438-4439`). The comment block "dissipate wetting front" in `WATSUB` has no code under it (`f77src/ecosys_core/watsub.f:4712-4718`).

If the surface layer has no soil and its heat capacity falls to `VHCPNX=4.190E-03*AREA` (about 1 mm of water), the surface layer index `NUM` moves to the next layer with volume (`f77src/ecosys_core/watsub.f:5082-5104`, `f77src/ecosys_core/starts.f:606`).

## Coefficients exported to `TRNSFR`

`WATSUB` also computes, per sub-step, the gas-exchange rate constant `DFGS` (`f77src/ecosys_core/watsub.f:866-883`), the aqueous tortuosities `TORT=0.7*THETWT**2*(1-FHOL)` and `TORTH=AMIN1(1,2.8*THETWH**3)*FHOL` (`f77src/ecosys_core/watsub.f:892-903`), the water-film thickness `FILM=AMAX1(1.0E-06,EXP(-13.833-0.857*LOG(-PSISA1)))` (`f77src/ecosys_core/watsub.f:3703-3704`), and the per-sub-step water fluxes `FLWM`, `FLWHM`, `FINHM` that carry solutes (`f77src/ecosys_core/watsub.f:3682`, `f77src/ecosys_core/watsub.f:3455`, `f77src/ecosys_core/watsub.f:4602`).

## Values read from input files

| Process | Fortran variable as read | File and page |
|---|---|---|
| retention curve | `PSIFC`, `PSIWP` (header), `FC`, `WP` (rows 4, 5), `CORGC` (row 15, sets `SRP`) | [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| saturated conductivity | `SCNV` (row 6, vertical), `SCNH` (row 7, lateral) | [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| macropores | `FHOL` (row 10) | [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| volume and solid conductivity | `BKDSI` (row 3), `ROCK` (row 11), `CSAND`, `CSILT` (rows 8, 9), `CDPTH` (row 2) | [soil_file.md](../02_inputs_and_initialization/soil_file.md) |
| initial water and ice | `THW`, `THI` (codes or fractions) | [initialization.md](../02_inputs_and_initialization/initialization.md) |
| subsurface irrigation depth | `WDPTHI` (scheduled) or the automatic-irrigation depth, stored as `WDPTH` (`f77src/ecosys_core/day.f:346`) | irrigation file, [management_files.md](../02_inputs_and_initialization/management_files.md) |
