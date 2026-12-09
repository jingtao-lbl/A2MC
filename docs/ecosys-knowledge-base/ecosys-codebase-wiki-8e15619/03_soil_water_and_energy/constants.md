**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Hard-coded constants that act like parameters in the soil water and energy code (`watsub.f`) and the initialization values it uses from `starts.f` and `hour1.f`
**Last verified:** 2026-11-27

# Constants in the soil water and energy code

None of these values is read from an input file; changing one requires editing the source. Units follow the code: MJ for energy, m3 for water volumes per cell, h for time, MPa for water potential, K for temperature. Values read from input files are listed at the end of each process page.

## `PARAMETER` statements in `watsub.f`

| Name | Value | Location | What it controls |
|---|---|---|---|
| `EMMS`, `EMMW`, `EMMR` | 0.97 | `f77src/ecosys_core/watsub.f:76` | longwave emissivity of soil, snow, litter |
| `RACX` | 0.0139 h m-1 | `f77src/ecosys_core/watsub.f:77` | upper cap on the canopy resistance to the ground `RAC` (`AMIN1(RACX,...)`, `f77src/ecosys_core/watsub.f:530`); the comment calls it a minimum |
| `RARX` | 0.0139 h m-1 | `f77src/ecosys_core/watsub.f:77` | resistance added at the litter surface, `RAGR=RAG+RARX` (`f77src/ecosys_core/watsub.f:569`) |
| `RZ` | 0.0139 h m-1 | `f77src/ecosys_core/watsub.f:77` | surface resistance added to evaporation from snow, soil and litter |
| `RAM` | written `1.39-03`, which evaluates to -1.61 | `f77src/ecosys_core/watsub.f:77` | intended minimum boundary-layer resistance; as a negative number it never binds in `AMAX1(RAM,...)` |
| `DPTHSX` | 0.075 m | `f77src/ecosys_core/watsub.f:77` | snow depth for full snow cover, `FSNW=SQRT(DPTHS/DPTHSX)`; minimum depth for snow drift |
| `Z1S`, `Z2SW`, `Z2SD`, `Z3SX` | 0.010, 12.0, 12.0, 0.50 | `f77src/ecosys_core/watsub.f:78` | soil air-water gas exchange rate `DFGS` for `TRNSFR` |
| `Z1R`, `Z2RW`, `Z2RD`, `Z3R` | 0.01, 12.0, 12.0, 0.50 | `f77src/ecosys_core/watsub.f:79` | litter air-water gas exchange rate (the comment names `Z3RX`) |
| `VISCW`, `VISCA` | 1.0E-06, 2.0E-08 | `f77src/ecosys_core/watsub.f:85` | viscosities in the Rayleigh numbers |
| `DIFFW`, `DIFFA` | 1.45E-07, 2.01E-05 | `f77src/ecosys_core/watsub.f:85-86` | thermal diffusivities in the Rayleigh and Prandtl numbers |
| `EXPNW`, `EXPNA`, `GRAV` | 2.07E-04, 3.66E-03, 9.8 | `f77src/ecosys_core/watsub.f:86` | thermal expansion and gravity in the Rayleigh numbers |
| `RYLXW`, `RYLXA`, `PRNTW`, `PRNTA`, `DNUSW`, `DNUSA` | derived | `f77src/ecosys_core/watsub.f:87-90` | Rayleigh and Prandtl scales for the free-convection Nusselt factor |
| `TRBW`, `TRBA` | 0.375, 0.000 | `f77src/ecosys_core/watsub.f:91` | water and air contents above which free convection enhances conductivity |
| `FVOLAH` | 0.0 | `f77src/ecosys_core/watsub.f:98` | clay-swelling reduction of macropore volume (off) |
| `DTHETW` | 1.0E-06 | `f77src/ecosys_core/watsub.f:98` | margin below porosity at which a layer counts as saturated |
| `HCNDRR` | 25.0 | `f77src/ecosys_core/watsub.f:98` | assigned to `HCNDR` (`f77src/ecosys_core/watsub.f:382`), which nothing else in `watsub.f` reads |
| `FENGYP` | 1.0E-03 h-1 | `f77src/ecosys_core/watsub.f:99` | decay rate of the cumulative rainfall energy `ENGYP` that crusts the surface |

## Literals in `watsub.f` equations

| Value | Location | What it controls |
|---|---|---|
| 4.19, 1.9274, 2.095 | for example `f77src/ecosys_core/watsub.f:227-228`, `f77src/ecosys_core/watsub.f:400` | volumetric heat capacities of water, ice, snow (MJ m-3 K-1) |
| 2.496E-06 | `f77src/ecosys_core/watsub.f:300` | heat capacity of litter carbon (MJ g-1 K-1) |
| 1.25E-03 | `f77src/ecosys_core/watsub.f:541`, `f77src/ecosys_core/watsub.f:575` | volumetric heat capacity of air |
| 2.04E-10 | `f77src/ecosys_core/watsub.f:505-510` | Stefan-Boltzmann constant (MJ m-2 K-4 h-1) |
| 0.8E-02 | `f77src/ecosys_core/watsub.f:356` | litter carbon per area that reduces bare-soil fraction, `BARE=EXP(-0.8E-02*ORGC(0)/AREA)` |
| 2.0 | `f77src/ecosys_core/watsub.f:527` | canopy wind attenuation `ALFZ=2*(1-FRADG)` |
| 0.85, 0.30, 0.06 | `f77src/ecosys_core/watsub.f:992-993` | albedo of snow, ice, water in the snowpack |
| 0.20, 0.06, 0.30 | `f77src/ecosys_core/watsub.f:2111-2112` | albedo of litter solid, water, ice |
| 0.06, 0.30 | `f77src/ecosys_core/watsub.f:1983-1984` | albedo of surface water and ice over soil |
| -0.3, 0.075, 10.0 | `f77src/ecosys_core/watsub.f:1008-1011` | bounds of the Richardson number and its effect on resistance |
| 0.8, 1.2 | `f77src/ecosys_core/watsub.f:1010-1011`, `f77src/ecosys_core/watsub.f:2011-2012`, `f77src/ecosys_core/watsub.f:2207-2208` | largest change of a boundary-layer resistance per evaluation |
| 2.173E-03, 0.61, 5360.0, 3.661E-03 | `f77src/ecosys_core/watsub.f:1029-1030` | saturation vapor density (Mg m-3) |
| 18.0, 8.3143 | `f77src/ecosys_core/watsub.f:2043` | Kelvin factor for vapor over soil water at potential `PSISV1` |
| 0.05 | `f77src/ecosys_core/watsub.f:1133` | liquid water held in snow as a fraction of its water equivalent |
| 0.6 | `f77src/ecosys_core/watsub.f:1116` | maximum snow density used for conductivity |
| 0.0036, 2.650, 1.652 | `f77src/ecosys_core/watsub.f:1127` | snow thermal conductivity, `0.0036*10**(2.650*rho-1.652)` |
| 333.0 | `f77src/ecosys_core/watsub.f:1807-1815`, `f77src/ecosys_core/watsub.f:4651-4655` | latent heat of fusion (MJ m-3) |
| 2.7185 | `f77src/ecosys_core/watsub.f:1797` | divisor of the snowpack freeze-thaw rate |
| -9.0959E+04 | `f77src/ecosys_core/watsub.f:2718`, `f77src/ecosys_core/watsub.f:4634` | freezing point as a function of water potential, `TFREEZ=-9.0959E+04/(PSI-333)` |
| 6.2913E-03, 0.10 | `f77src/ecosys_core/watsub.f:2733`, `f77src/ecosys_core/watsub.f:4648-4649` | temperature and potential terms in the freeze-thaw rate |
| 8.95, 8.44 | `f77src/ecosys_core/watsub.f:797` | kinetic energy of direct rain against intensity |
| 15.8, 2.5, 5.87 | `f77src/ecosys_core/watsub.f:802` | kinetic energy of canopy drip against canopy height (height capped at 2.5 m) |
| -2.0 | `f77src/ecosys_core/watsub.f:810` | ponded water shielding the soil from drop impact, `EXP(-2*HV)` |
| 2.0E-03 | `f77src/ecosys_core/watsub.f:815` | silt and clay sensitivity of surface conductivity to rainfall energy |
| 2.828 | `f77src/ecosys_core/watsub.f:2787` | hydraulic radius as ponded depth over 2.828 |
| 0.67 | `f77src/ecosys_core/watsub.f:2788` | Manning exponent on hydraulic radius |
| 3.6E+03 | `f77src/ecosys_core/watsub.f:2789` | seconds per hour in the runoff capacity |
| 0.0098 | for example `f77src/ecosys_core/watsub.f:3424`, `f77src/ecosys_core/watsub.f:4146`, `f77src/ecosys_core/hour1.f:1933` | gravitational potential gradient, MPa m-1 |
| 0.005 | `f77src/ecosys_core/watsub.f:4186` | half-cell gravitational head along the slope in water-table exchange |
| 0.03 | `f77src/ecosys_core/watsub.f:4188` | weight of osmotic potential in water-table exchange |
| 6.283 | `f77src/ecosys_core/watsub.f:4590` | 2 pi in the radial macropore-to-micropore infiltration |
| 2.067E-03, 7.844E-03, 9.050E-05 | `f77src/ecosys_core/watsub.f:3584-3588` | thermal conductivity of water, ice, air (MJ m-1 K-1 h-1) |
| 0.611 | `f77src/ecosys_core/watsub.f:3588` | weighting of ice in soil thermal conductivity |
| 9.050E-04, 0.779, 0.622, 0.380 | `f77src/ecosys_core/watsub.f:2177-2181` | litter solid conductivity and the litter weightings of solid, water, ice |
| 1.467, 0.467 | `f77src/ecosys_core/watsub.f:3586` | weighting of air with air-filled porosity, `WTHET=1.467-0.467*THETPY` |
| 0.68, 0.67, 1.0E+04, 1.0E-06 | `f77src/ecosys_core/watsub.f:3573-3583` | Nusselt factor form, Rayleigh cap, temperature-difference scale |
| 0.7, 2.8 | `f77src/ecosys_core/watsub.f:894`, `f77src/ecosys_core/watsub.f:900` | aqueous tortuosity in micropores and macropores |
| -13.833 (layers below the surface), -13.650 (litter and surface layer), 0.857 | `f77src/ecosys_core/watsub.f:3704`, `f77src/ecosys_core/watsub.f:2759`, `f77src/ecosys_core/watsub.f:2764` | water-film thickness against potential |
| 0.025 | `f77src/ecosys_core/watsub.f:2362-2363`, `f77src/ecosys_core/watsub.f:4816`, `f77src/ecosys_core/watsub.f:4883-4884`, `f77src/ecosys_core/watsub.f:5019` | relative change above which a new temperature or heat capacity is rejected |

## Initialization values used by `watsub.f`

| Name | Value | Location | What it controls |
|---|---|---|---|
| `NPR`, `NPS` | 30, 10 | `f77src/ecosys_core/starts.f:70-71` | litter and snowpack sub-cycles per sub-step |
| `XNPX` factor | 20 | `f77src/ecosys_core/starts.f:82` | `XNPX=AMIN1(1,20*XNPH)`, the fraction of a store one sub-step may move |
| `XNPD` factor | 600 | `f77src/ecosys_core/starts.f:81` | time step of the gas exchange coefficient |
| `PSIPS` | -0.5E-03 MPa | `f77src/ecosys_core/starts.f:41` | potential at saturation, `PSISE`; anchor `PSIMS` of the retention curve |
| `PSISA` | -1.5E-03 MPa | `f77src/ecosys_core/starts.f:1049` | threshold for "saturated" in the Darcy, Green-Ampt and Richards choice, and for `THETS` |
| `PSIHY` | -2500.0 MPa | `f77src/ecosys_core/starts.f:56` | hygroscopic potential floor |
| `FCI`, `WPI` | 0.05, 0.025 | `f77src/ecosys_core/starts.f:56` | field capacity and wilting point per unit ice content in water layers |
| `POROQ` | 0.66 | `f77src/ecosys_core/starts.f:58` | tortuosity for vapor diffusion |
| `THETX` | 1.0E-03 | `f77src/ecosys_core/starts.f:93` | minimum air-filled porosity for vapor flux |
| `THETPI`, `DENSI` | 0.00, 0.92 | `f77src/ecosys_core/starts.f:94-95` | ice air porosity and density |
| `DENS0` | 0.10 | `f77src/ecosys_core/starts.f:556` | fresh-snow density |
| `VAP`, `VAPS` | 2465.0, 2834.0 MJ m-3 | `f77src/ecosys_core/starts.f:126-127` | latent heat of evaporation and sublimation |
| `VHCPWX`, `VHCPRX`, `VHCPNX` coefficients | 2.095E-04, 4.190E-05, 4.190E-03 times area | `f77src/ecosys_core/starts.f:604-606` | minimum heat capacities for an active snow layer, litter, and water surface layer |
| `TCNDG` | 8.1E-03 MJ m-1 K-1 h-1 | `f77src/ecosys_core/starts.f:610` | thermal conductivity below the bottom layer |
| geothermal flux | 2.052E-04 MJ m-2 h-1 | `f77src/ecosys_core/starts.f:611` | sets the deep temperature `TKSD` |
| `DPTHSK` floor | 10.0 m | `f77src/ecosys_core/starts.f:607` | depth of the deep heat source |
| `SLOPE(0)` floor | 1.745E-04 | `f77src/ecosys_core/starts.f:246` | minimum slope sine (about 0.01 degree) for runoff velocity |
| `ZS`, `ZW` | 0.020, 0.01 m | `f77src/ecosys_core/hour1.f:1025-1028`, `f77src/ecosys_core/hour1.f:99` | surface roughness of soil and of water, used in `VOLWD` and `ZM` |
| `VOLWD` coefficients | 0.001, 0.112, 3.10, 0.012 | `f77src/ecosys_core/hour1.f:1030-1031` | ground-surface water retention against roughness and slope |
| `ZD50` coefficients | 0.041, 0.167 | `f77src/ecosys_core/hour1.f:1101` | particle-size part of the Manning roughness `ZM` |
| `HRAD` | 0.5E-03 m | `f77src/ecosys_core/hour1.f:958` | macropore radius for Poiseuille conductivity and radial infiltration |
| `SRP` | 0.25, 0.33, 1.00 | `f77src/ecosys_core/hour1.f:750-756` | retention-curve curvature by organic carbon class |
| `FORGC` | 0.1E+06 g Mg-1 | `f77src/ecosys_core/starts.f:55` | organic carbon threshold for `SRP` |
| conductivity exponent | 1.33 | `f77src/ecosys_core/hour1.f:927` | `YK=((100-(K-1))/100)**1.33` in the conductivity table |
| `RAM` in `hour1.f` | 2.78E-03 h m-1 | `f77src/ecosys_core/hour1.f:101` | minimum canopy boundary-layer resistance `RAB` (distinct from the `watsub.f` `RAM`) |
| `THETPW` | 0.01 | `f77src/ecosys_core/hour1.f:100` | minimum air-filled porosity for the internal water-table diagnosis |
