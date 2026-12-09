**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `uptake.f` root chemistry side: uptake capacity modifiers, competition with other roots and microbes, root and mycorrhizal O2 demand and uptake from soil water and the root's internal gas space, CO2, CH4, N2O, NH3 and H2 exchange between soil, root and atmosphere, the O2 limitation `WFR` and stress indicator `OSTR`, root exudation, and NH4, NO3, H2PO4 and HPO4 uptake
**Last verified:** 2026-11-27

# Root O2, gas and nutrient uptake (`UPTAKE`, root chemistry side)

After the canopy and water solution, `UPTAKE` loops over root populations (`N=1` roots, `N=2` mycorrhizae) and rooted layers (`f77src/ecosys_core/uptake.f:1015-1016`). A population takes part in a layer only if the layer has soil volume, root length density, root water volume and liquid water (`VOLX`, `RTDNP`, `RTVLW`, `THETW` all positive, `f77src/ecosys_core/uptake.f:1017-1020`); otherwise its gas and nutrient exchanges are zeroed and `WFR=1` (`f77src/ecosys_core/uptake.f:2645-2701`). The work in a participating layer runs in four stages: capacity modifiers and competition shares, O2 and gas exchange at substeps, exudation, and nutrient uptake.

## Stage 1: capacity modifiers and competition shares

**Root protein.** Uptake parameters are defined for a root protein concentration of 5% (comment `f77src/ecosys_core/uptake.f:1031-1033`). The current concentration is capped at the plant-type maximum and expressed relative to 5% (`f77src/ecosys_core/uptake.f:1039-1046`):

$$\mathrm{CWSRTL}=\min(\mathrm{CWSRT},\ \mathrm{WSRTL}/\mathrm{WTRTL}),\qquad \mathrm{FWSRT}=\mathrm{CWSRTL}/0.05$$

with `CWSRT=min(2.5*CNRT, 25*CPRT)` set in `STARTQ` from the plant-type root N:C and P:C ratios (`f77src/ecosys_core/startq.f:72-75`). With the sample `CNRT=0.02` and `CPRT=0.002`, `CWSRT=0.05` and `FWSRT` cannot exceed 1; a larger `CNRT` and `CPRT` raise the ceiling.

**Root nonstructural C.** `FCUP=min(1, max(0, 0.25*CPOOLR/RCO2N))`, the root's nonstructural C relative to its C-unlimited respiration, 0 if there is no respiration (`f77src/ecosys_core/uptake.f:1054-1059`).

**Root nonstructural N and P.** N uptake slows when root nonstructural N is high relative to C or to P, and P uptake when P is high relative to C or to N (`f77src/ecosys_core/uptake.f:1068-1080`):

$$\mathrm{FZUP}=\min\left(\frac{C_C}{C_C+C_N/\mathrm{ZCKI}},\ \frac{C_P}{C_P+C_N/\mathrm{ZPKI}}\right),\qquad \mathrm{FPUP}=\min\left(\frac{C_C}{C_C+C_P/\mathrm{PCKI}},\ \frac{C_N}{C_N+C_P/\mathrm{PZKI}}\right)$$

with $C_C,C_N,C_P$ the root concentrations `CCPOLR`, `CZPOLR`, `CPPOLR` and `ZCKI=0.05`, `PCKI=0.005`, `ZPKI=ZCKI/PCKI`, `PZKI=PCKI/ZCKI` (`f77src/ecosys_core/uptake.f:60-61`).

**Water flow for mass flow.** `UPWTRP=max(0, -UPWTR/PP)` is the water taken up per plant from the layer, and `UPWTRH=UPWTRP*XNPG` its share per gas substep (`f77src/ecosys_core/uptake.f:1082-1083`).

**Competition shares.** For O2 and for each nutrient in each soil zone (non-band and band), the population's share of the layer's supply is its own demand last hour over the total demand of all root and microbial populations last hour, floored at `FPP=FMN*FPQ` with `FMN=1.0E-06`; if total demand was zero the share is the population's root-mass share `FPQ` (`f77src/ecosys_core/uptake.f:1120-1164`, `f77src/ecosys_core/uptake.f:287`, `f77src/ecosys_core/uptake.f:57`). The totals are built by `EXTRACT` from plant demands (`f77src/ecosys_core/extract.f:247-248`) and by `REDIST` from microbial demands (`f77src/ecosys_core/redist.f:4902-4903`) and copied for the next hour by `HOUR1` (`f77src/ecosys_core/hour1.f:1735-1736`), so plants and the microbes of [07_soil_biology](../07_soil_biology/index.md) divide each pool in proportion to their previous-hour demands.

## Stage 2: O2 and gas exchange

**O2 demand.** `ROXYP=2.667*RCO2M`, where `RCO2M` is the population's O2-unlimited respiration from `GROSUB` and 2.667 converts g C to g O2 (`f77src/ecosys_core/uptake.f:1182`). `RCO2M` includes the respiration cost of last hour's O2-unlimited nutrient uptake (`f77src/ecosys_core/grosub.f:4743-4761`), so uptake raises next hour's O2 demand. The exchange below runs only if demand, root water volume and the O2 share are positive (`f77src/ecosys_core/uptake.f:1183-1185`).

**Soil and root pools.** The population works on its share of the layer's soil gases (O2 by `FOXYX`, the others by `FPQ`) and on its own root gaseous and aqueous pools (`f77src/ecosys_core/uptake.f:1207-1236`). Per substep it has demand `UPMXP=ROXYP*XNPG/PP` per plant and receives its share of the soil's net gas and aqueous transport (`ROXYFX`, `RCO2FX`, `ROXYLX`, `f77src/ecosys_core/uptake.f:1239-1242`).

**Conductances.** Gaseous diffusivities are scaled by the root tortuosity `PORTX=PORT**1.33` and aqueous diffusivities by the O2 share (`f77src/ecosys_core/uptake.f:1251-1263`, `f77src/ecosys_core/startq.f:356`). The root's gas pathway to the atmosphere has conductance per length `RTCRA`, the series combination of primary-axis cross-section `max(PP, RTN1)*pi*RRAD1**2/DPTHZ` and secondary-axis cross-section `RTNL*pi*RRAD2**2/RTLGA/FRTDPX` (`f77src/ecosys_core/uptake.f:1286-1300`). For roots (`N=1`) that have emerged (`f77src/ecosys_core/uptake.f:1318-1319`), O2 diffuses radially inside the root over the path `RRADP=ln(1/sqrt(max(0.01, PORT)))` (`f77src/ecosys_core/startq.f:357`), giving the internal aqueous O2 conductance `DIFOP=OLSGLP*RTARR/RRADP`, and each gas has a root-atmosphere conductance `DF*A=(gas diffusivity)*XNPG*PORTX*RTCRA` (`f77src/ecosys_core/uptake.f:1320-1333`). Mycorrhizae have no internal pathway (`f77src/ecosys_core/uptake.f:1334-1348`). The root's gas-aqueous equilibration rate is `DFGP=min(1, XNPD*sqrt(PORT)*TFND)` (`f77src/ecosys_core/uptake.f:1350`).

**Substeps.** The exchange is solved `NPH` times (water substeps per hour, the options-file `NPX`) and within each `NPT` times (gas substeps, `NPY`) (`f77src/ecosys_core/uptake.f:1356`, `f77src/ecosys_core/uptake.f:1424`, `f77src/ecosys_core/starts.f:67-68`). A substep runs only if the soil water content is above the hygroscopic content and the population has a root-mass share (`f77src/ecosys_core/uptake.f:1386-1387`); in a layer at or below hygroscopic water there is no O2 uptake at all that substep, from soil or from the root interior. Soil-to-root aqueous conductance uses tortuosity, water content and the water film thickness around the root (`f77src/ecosys_core/uptake.f:1388-1396`):

$$\mathrm{THETM}=\mathrm{TORT}\cdot\theta_W,\quad \mathrm{RRADS}=\ln\frac{\mathrm{FILM}+\mathrm{RRADL}}{\mathrm{RRADL}},\quad \mathrm{DIFOL}=\mathrm{THETM}\cdot\mathrm{OLSGL1}\cdot\mathrm{RTARR}/\mathrm{RRADS}$$

**O2 uptake.** Soil aqueous O2 `COXYS1` and root aqueous O2 `COXYP1` are capped at equilibrium with the atmosphere (`f77src/ecosys_core/uptake.f:1427-1428`, `f77src/ecosys_core/uptake.f:1450-1451`). The root takes O2 by mass flow and diffusion from soil water and by diffusion from its own interior, with Michaelis-Menten uptake at the root surface (`f77src/ecosys_core/uptake.f:1477-1486`):

$$X=(\mathrm{DIFOL}+\mathrm{UPWTRH})\,C_S+\mathrm{DIFOP}\,C_P,\quad D=\mathrm{DIFOL}+\mathrm{DIFOP},\quad R^2-(U_m+D\,\mathrm{OXKM}+X)\,R+X\,U_m=0$$

taking the smaller root $R$=`RUPOXR`, with $U_m$=`UPMXP` and the root-surface concentration `COXYR=(X-RUPOXR)/DIFOX`. Uptake from soil `RDFOXS` and from the interior `RDFOXP` follow from `COXYR` (`f77src/ecosys_core/uptake.f:1484-1486`). If there is no soil O2 the interior alone supplies it (`f77src/ecosys_core/uptake.f:1488-1497`). The Km is `OXKM=0.080`, set in `STARTS` and shared with heterotrophic O2 uptake (`f77src/ecosys_core/starts.f:128`, `f77src/ecosys_core/nitro.f:521`). The smaller root never exceeds `UPMXP` or `X`, so per substep uptake cannot exceed demand.

**Other gases.** CO2 for all populations, and CH4, N2O, NH3 (non-band and band) and H2 for roots only, move between soil water and root water by mass flow plus diffusion, each bounded by the amount that would equalize the two concentrations (`f77src/ecosys_core/uptake.f:1535-1602`).

**Soil air to soil water.** Exchange between the soil's gas and aqueous phases during uptake uses the transfer coefficient `DFGS` from `WATSUB` and runs only while air-filled porosity `THETPM` exceeds `THETX=1.0E-03` (`f77src/ecosys_core/uptake.f:1629-1665`, `f77src/ecosys_core/starts.f:93`). In a saturated layer the dissolved O2 the root draws down is therefore not replenished from soil air within the hour; only the soil's aqueous transport `ROXYLX` and the root interior supply it (`f77src/ecosys_core/uptake.f:1425`, `f77src/ecosys_core/uptake.f:1679-1680`).

**Inside the root.** For roots with gas volume `RTVLP`, each gas equilibrates between the root's gas and water at rate `DFGP` and the root gas exchanges with the atmosphere through `min(DF*A, RTVLP)` times the concentration difference (`f77src/ecosys_core/uptake.f:1691-1735`). Respired CO2 `RCO2PX=-RCO2A*XNPG` enters root water (`f77src/ecosys_core/uptake.f:1351`, `f77src/ecosys_core/uptake.f:1760`). `RTVLP=PORT*RTVL` is set in `GROSUB` (`f77src/ecosys_core/grosub.f:6138`). This is the aerenchyma route: its capacity rises with `PORT` through `RTVLP`, `PORTX`, `DFGP` and the shorter internal path `RRADP`.

**Accumulation.** Soil-root exchange, root-atmosphere exchange and the O2 taken from the soil (`ROXSK`, read by gas transport in `TRNSFR`) are accumulated over substeps (`f77src/ecosys_core/uptake.f:1777-1825`, `f77src/ecosys_core/trnsfr.f:1036`).

## The O2 limitation `WFR` and the stress indicator `OSTR`

After the substeps (`f77src/ecosys_core/uptake.f:1862-1864`):

$$\mathrm{WFR}=\min\left(1,\ \max\left(0,\ \frac{\mathrm{RUPOXP}+\mathrm{RUPOXS}}{\mathrm{ROXYP}}\right)\right)$$

If the exchange did not run (no demand or no share), `WFR` takes the value of the layer above for layers below the seeding layer and 1 otherwise (`f77src/ecosys_core/uptake.f:1871-1878`). `WFR` acts in two places: it multiplies the maximum uptake rate of every nutrient (Stage 4) and gates nutrient uptake when zero (`f77src/ecosys_core/uptake.f:1954`), and in `GROSUB` it limits root maintenance and growth respiration and nodule respiration (`f77src/ecosys_core/grosub.f:5006`, `f77src/ecosys_core/grosub.f:5032`, `f77src/ecosys_core/grosub.f:6307`).

The plant-level indicator is the ratio of O2 uptake to demand summed over populations and layers, `OSTR=OSTRN/OSTRD` (`f77src/ecosys_core/uptake.f:1879-1880`, `f77src/ecosys_core/uptake.f:2741-2745`); `HFUNC` slows node initiation and leaf appearance of annuals by `SQRT(OSTR)` (`f77src/ecosys_core/hfunc.f:362-365`), and it is written as `O2_STRESS` and `OXY_STRESS` ([plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md)). By the bound above it should not exceed 1, but values of 17.4 are reported in the observed run; the cause is UNKNOWN from this reading.

## Stage 3: root exudation and uptake of dissolved organic matter

For each of the five soil organic substrates `K=0..4` (`f77src/ecosys_core/uptake.f:1899`), the root's nonstructural C (capped at `1.25E+03` per unit root water volume) equilibrates with the substrate's dissolved organic C in its share `FOSRH` of soil water, at rate constant `FEXUC=0.5E-03` h-1 (`f77src/ecosys_core/uptake.f:1900-1907`, `f77src/ecosys_core/uptake.f:62`):

$$\mathrm{RDFOMC}=\mathrm{FEXUC}\,\frac{\mathrm{OQC}\cdot\mathrm{RTVLW}-C_{POOL}\cdot V_K}{V_K+\mathrm{RTVLW}}$$

N and P exchange toward equal N:C and P:C ratios between the root (using a tenth of root nonstructural N and P) and the dissolved organic matter, at `FEXUN=FEXUP=1.0E-02` h-1 (`f77src/ecosys_core/uptake.f:1908-1918`). Negative values are exudation, positive values uptake (`f77src/ecosys_core/uptake.f:1891`); a positive `RDFOMN` is root uptake of dissolved organic N, which `GROSUB` counts in the plant's N uptake `HZUPTK` together with NH4 and NO3 (`f77src/ecosys_core/grosub.f:6957`). The soil side is charged through `XOQCS`, `XOQNS`, `XOQPS` (`f77src/ecosys_core/uptake.f:2717-2719`).

## Stage 4: nutrient uptake

Nutrient uptake runs if `WFR`, `FCUP`, `FWSRT` and root length are all positive (`f77src/ecosys_core/uptake.f:1954-1956`); N uptake further requires `FZUP>ZERO2` (`f77src/ecosys_core/uptake.f:1960`) and P uptake `FPUP>ZERO2` (`f77src/ecosys_core/uptake.f:2298`).

**Diffusion conductance.** For each ion the soil diffusivity is multiplied by tortuosity, and the diffusion path is the smaller of the inter-root distance and the distance diffused in one hour (`f77src/ecosys_core/uptake.f:1971-1973`):

$$D_X=D_{ion}\cdot\mathrm{TORT},\quad L=\min(\mathrm{PATH},\ \mathrm{RRADL}+\sqrt{2D_X}),\quad \mathrm{DIFFL}=\frac{D_X\cdot\mathrm{RTARR}}{\ln(L/\mathrm{RRADL})}$$

(NO3 `f77src/ecosys_core/uptake.f:2130-2132`, PO4 `f77src/ecosys_core/uptake.f:2309-2311`). In each zone, mass flow is `UPWTRP*C*VL` and diffusion conductance `DIFFL*VL`, with `VL` the zone's volume fraction (for example `f77src/ecosys_core/uptake.f:1986-1987`).

**Maximum rate.** Using NH4 in the non-band zone as the pattern (`f77src/ecosys_core/uptake.f:1999-2001`):

$$U_{MXP}=\mathrm{UPMXZH}\cdot\mathrm{RTARP}\cdot\mathrm{FWSRT}\cdot\mathrm{TFN4}(L)\cdot V_L\cdot\min(\mathrm{FCUP},\mathrm{FZUP}),\qquad U_{MX}=U_{MXP}\cdot\mathrm{WFR}$$

`RTARP` is the root surface area per plant from `GROSUB` (`f77src/ecosys_core/grosub.f:6151`) and `TFN4` the root temperature function ([canopy_energy_and_water_balance.md](canopy_energy_and_water_balance.md)). So the plant-type maximum rate is per unit root surface and is scaled by root protein, temperature, root C and N or P status, and O2.

**Coupled uptake.** Supply by mass flow plus diffusion to the root surface is equated with Michaelis-Menten uptake above a minimum concentration (`f77src/ecosys_core/uptake.f:2018-2025`). With $X=(\mathrm{DIF}+\mathrm{RMF})\,C_S$ and $Y=\mathrm{DIF}\cdot\mathrm{UPMNZH}$:

$$U^2-(U_{MX}+\mathrm{DIF}\cdot\mathrm{UPKMZH}+X-Y)\,U+(X-Y)\,U_{MX}=0$$

whose smaller root `RTKNH4` is uptake per plant; it is the solution of $U=\mathrm{RMF}\,C_S+\mathrm{DIF}\,(C_S-C_R)$ and $U=U_{MX}(C_R-C_{min})/(K_m+C_R-C_{min})$ with root-surface concentration $C_R$. The same equation with $U_{MXP}$ gives the O2-unlimited rate `RTKNHP`. Uptake is attempted only if the zone concentration exceeds the minimum (`f77src/ecosys_core/uptake.f:1984-1985`), and is capped by the population's competition share of the pool above the minimum (`f77src/ecosys_core/uptake.f:2026-2031`):

$$\mathrm{RUPNH4}=\min(\mathrm{FNH4X}\,(\mathrm{ZNH4S}-\mathrm{UPMNZH}\cdot\mathrm{VOLW}\cdot V_L),\ \mathrm{RTKNH4}\cdot\mathrm{PP})$$

Three versions of each uptake are stored: actual `RUP*`, O2-unlimited `RUO*` and C-unlimited `RUC*=RUP*/FCUP`, plus the demand `RUN*` (or `RUPP*`) used for next hour's competition shares (`f77src/ecosys_core/uptake.f:2028-2032`).

| Ion and zone | Lines | Parameters | Maximum rate factor |
|---|---|---|---|
| NH4 non-band | `f77src/ecosys_core/uptake.f:1984-2053` | `UPMXZH`, `UPKMZH`, `UPMNZH` | `VLNH4`, `min(FCUP,FZUP)` |
| NH4 band | `f77src/ecosys_core/uptake.f:2065-2119` | same | `VLNHB`, `min(FCUP,FZUP)` |
| NO3 non-band | `f77src/ecosys_core/uptake.f:2143-2210` | `UPMXZO`, `UPKMZO`, `UPMNZO` | `VLNO3`, `min(FCUP,FZUP)` |
| NO3 band | `f77src/ecosys_core/uptake.f:2222-2276` | same | `VLNOB`, `min(FCUP,FZUP)` |
| H2PO4 non-band | `f77src/ecosys_core/uptake.f:2322-2386` | `UPMXPO`, `UPKMPO`, `UPMNPO` | `VLPO4`, `min(FCUP,FPUP)` |
| H2PO4 band | `f77src/ecosys_core/uptake.f:2398-2452` | same | `VLPOB`, `min(FCUP,FPUP)` |
| HPO4 non-band | `f77src/ecosys_core/uptake.f:2463-2527` | `0.1*UPMXPO`, `UPKMPO`, `UPMNPO` | `VLPO4`, `min(FCUP,FPUP)` |
| HPO4 band | `f77src/ecosys_core/uptake.f:2538-2592` | `0.1*UPMXPO`, `UPKMPO`, `UPMNPO` | `VLPOB`, `min(FCUP,FPUP)` |

The HPO4 band section stores its mass flow in the variable named `RMFH2B` (`f77src/ecosys_core/uptake.f:2540`, `f77src/ecosys_core/uptake.f:2572`), reusing the H2PO4 band name after that value was last used; the result is unaffected.

**Totals and consumers.** Per plant type, `UPNH4`, `UPNO3`, `UPH2P`, `UPH1P` sum band and non-band uptake and `UPOMC`, `UPOMN`, `UPOMP` the organic exchange (`f77src/ecosys_core/uptake.f:2713-2731`). `GROSUB` charges a respiration cost of 0.86 g C per g of nutrient taken up (actual, O2-unlimited and C-unlimited versions), debits root nonstructural C, and adds the N and P to root nonstructural pools (`f77src/ecosys_core/grosub.f:4743-4784`). The hourly output `NH4_UPTK` is `UPNH4` and the daily `UPTK_N` the yearly total of `HZUPTK` ([hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md), [plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md)).

**Units of Km and minimum concentration.** The comments label `UPKMZH`, `UPMNZH` and the NO3 and PO4 counterparts as uM (`f77src/ecosys_core/readq.f:460-463`, `f77src/ecosys_core/startq.f:316-318`), but they are compared and combined directly with `CNH4S=ZNH4S/(VOLW*VLNH4)` (`f77src/ecosys_core/hour1.f:1643-1644`) and multiplied by water volume to give a mass (`f77src/ecosys_core/uptake.f:2026`); no conversion is applied anywhere (`git grep UPKMZH` finds only the read, the description writer, the mycorrhizal copy and these uses). Their effective units are those of the soil solution concentrations.

## What this means for low-O2 limitation on the transect

- In a wet lower-slope layer, `THETPM<=THETX` stops soil-air replenishment of dissolved O2 during uptake (`f77src/ecosys_core/uptake.f:1629`), so root O2 supply falls to aqueous transport plus the aerenchyma route, `WFR` drops below 1, and `UMX=UMXP*WFR` cuts N and P uptake in proportion (`f77src/ecosys_core/uptake.f:2001`, `f77src/ecosys_core/uptake.f:2339`).
- The same `WFR` cuts root respiration and growth in `GROSUB` (`f77src/ecosys_core/grosub.f:5006`, `f77src/ecosys_core/grosub.f:5032`), which in later hours reduces root length and surface (`RTARP`), the only path by which O2 reaches water uptake.
- Plant-type levers: `PORT` (internal O2 supply), `UPMXZH`, `UPMXZO`, `UPMXPO` (capacity per root area), `UPKMZH`, `UPKMZO`, `UPKMPO` and `UPMNZH`, `UPMNZO`, `UPMNPO` (affinity and threshold), `CNRT` and `CPRT` (the `FWSRT` ceiling), `MY` (adds the mycorrhizal population, which has its own uptake but no internal O2 pathway). Non-plant levers: `OXKM` (hard-coded) and the soil's tortuosity, water film and gas transfer from [03_soil_water_and_energy](../03_soil_water_and_energy/index.md) and [gas_phase_transport_and_soil_atmosphere_exchange.md](../04_gas_and_solute_transport/gas_phase_transport_and_soil_atmosphere_exchange.md).

## Hard-coded constants on this page

| Name | Value | Where | What it controls |
|---|---|---|---|
| `FMN` | 1.0E-06 | `f77src/ecosys_core/uptake.f:57` | floor of a population's competition share, `FPP=FMN*FPQ` |
| `ZCKI`, `PCKI`, `ZPKI`, `PZKI` | 0.05, 0.005, 10, 0.1 | `f77src/ecosys_core/uptake.f:60-61` | inhibition of N and P uptake by root nonstructural N and P |
| `FEXUC`, `FEXUN`, `FEXUP` | 0.5E-03, 1.0E-02, 1.0E-02 h-1 | `f77src/ecosys_core/uptake.f:62` | rate constants of root C, N, P exchange with dissolved organic matter |
| `0.05` | | `f77src/ecosys_core/uptake.f:1042` | root protein concentration at which uptake parameters apply |
| `0.25` | | `f77src/ecosys_core/uptake.f:1055` | `FCUP` scale of nonstructural C over respiration |
| `2.667` | | `f77src/ecosys_core/uptake.f:1182` | O2 per C respired |
| `OXKM` | 0.080 | `f77src/ecosys_core/starts.f:128` | Km of root (and microbial) O2 uptake |
| `THETX` | 1.0E-03 | `f77src/ecosys_core/starts.f:93` | minimum air-filled porosity for soil gas-aqueous exchange |
| `1.33` | | `f77src/ecosys_core/startq.f:356` | exponent of `PORT` in root gas tortuosity |
| `0.01` | | `f77src/ecosys_core/startq.f:357` | floor of `PORT` in the internal diffusion path |
| `2.5`, `25.0` (`CNWS`, `CPWS`) | | `f77src/ecosys_core/startq.f:72-75` | protein per unit root N and P in `CWSRT` |
| `1.25E+03` | | `f77src/ecosys_core/uptake.f:1904` | cap on root nonstructural C concentration in exudation |
| `0.1` | | `f77src/ecosys_core/uptake.f:1911-1912` | fraction of root nonstructural N and P in organic exchange |
| `0.1` | | `f77src/ecosys_core/uptake.f:2478`, `f77src/ecosys_core/uptake.f:2553` | HPO4 maximum rate as a fraction of `UPMXPO` |
| `0.86` | | `f77src/ecosys_core/grosub.f:4743` | respiration per unit nutrient taken up |

## Plant-type parameters acting on this page

| Parameter | Record | Role here | Citation |
|---|---|---|---|
| [`UPMXZH`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 10 | NH4 maximum uptake per root area | `f77src/ecosys_core/uptake.f:1999`, `f77src/ecosys_core/uptake.f:2080` |
| [`UPKMZH`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 10 | NH4 Km | `f77src/ecosys_core/uptake.f:2020`, `f77src/ecosys_core/uptake.f:2101` |
| [`UPMNZH`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 10 | NH4 minimum concentration: uptake gate and unavailable pool | `f77src/ecosys_core/uptake.f:1985`, `f77src/ecosys_core/uptake.f:2019`, `f77src/ecosys_core/uptake.f:2026` |
| [`UPMXZO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 11 | NO3 maximum uptake per root area | `f77src/ecosys_core/uptake.f:2158`, `f77src/ecosys_core/uptake.f:2237` |
| [`UPKMZO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 11 | NO3 Km | `f77src/ecosys_core/uptake.f:2179`, `f77src/ecosys_core/uptake.f:2258` |
| [`UPMNZO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 11 | NO3 minimum concentration | `f77src/ecosys_core/uptake.f:2144`, `f77src/ecosys_core/uptake.f:2185` |
| [`UPMXPO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 12 | H2PO4 maximum uptake per root area; a tenth of it for HPO4 | `f77src/ecosys_core/uptake.f:2337`, `f77src/ecosys_core/uptake.f:2478` |
| [`UPKMPO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 12 | H2PO4 and HPO4 Km | `f77src/ecosys_core/uptake.f:2358`, `f77src/ecosys_core/uptake.f:2499` |
| [`UPMNPO`](../02_inputs_and_initialization/plant_type_file.md#records-10-to-12-nutrient-uptake-readqf154-156-comments-readqf150-152) | 12 | H2PO4 and HPO4 minimum concentration | `f77src/ecosys_core/uptake.f:2323`, `f77src/ecosys_core/uptake.f:2464` |
| [`PORT`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | root gas volume, gas tortuosity, gas-aqueous equilibration and internal O2 path | `f77src/ecosys_core/uptake.f:1251-1256`, `f77src/ecosys_core/uptake.f:1320`, `f77src/ecosys_core/uptake.f:1350`, `f77src/ecosys_core/startq.f:356-357` |
| [`RRAD1M`, `RRAD2M`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | root cross-sections in the gas conductance `RTCRA`; `RRADL` in soil diffusion | `f77src/ecosys_core/uptake.f:1288-1292`, `f77src/ecosys_core/uptake.f:1389` |
| [`CNRT`, `CPRT`](../02_inputs_and_initialization/plant_type_file.md#records-15-and-16-organ-nc-and-pc-ratios-readqf180-185-comment-readqf178) | 15, 16 | ceiling `CWSRT` of root protein, hence of `FWSRT` | `f77src/ecosys_core/startq.f:74-75`, `f77src/ecosys_core/uptake.f:1040-1042` |
| [`MY`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 2 adds the mycorrhizal population (uptake parameters copied from the roots, `f77src/ecosys_core/startq.f:337-345`) | `f77src/ecosys_core/uptake.f:1015` |
| [`ZTYPI`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | `OFFST` in `TFN4`, the root temperature function that scales every maximum rate | `f77src/ecosys_core/uptake.f:958-962`, `f77src/ecosys_core/uptake.f:2000` |
