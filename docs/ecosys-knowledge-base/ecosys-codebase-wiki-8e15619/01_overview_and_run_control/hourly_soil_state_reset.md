**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The reset and re-derivation work done before the process routines run: the daily resets in `day.f` and the soil, litter and flux part of `hour1.f` (lines 109 to 2282): accumulator tiers, face-flux reset, soil properties recomputed after a disturbance, erosion and roughness parameters, per-layer concentrations, diffusivities, solubilities, water potentials, active-layer and water-table depth, surface-residue properties
**Last verified:** 2026-11-27

# Hourly and daily state reset

`HOUR1` is called at the start of every hour, after `WTHR` and before `WATSUB` (`f77src/ecosys_driver/soil.f:107-115`). Its comment calls it the routine that "reinitializes hourly variables used in other subroutines" (`f77src/ecosys_core/hour1.f:3-4`), but it does three distinct jobs: it zeroes the flux and accumulator arrays that the process routines add into during the hour, it recomputes derived properties from the current state (concentrations, potentials, diffusivities), and it applies scheduled events (fertilizer and residue at solar noon). This page covers the first two for soil and litter; the canopy radiation and the events are on [canopy_radiation_and_management_events.md](canopy_radiation_and_management_events.md). `DAY` does the daily counterpart once per day before hour 1 (`f77src/ecosys_driver/soil.f:101`).

## Layout of `HOUR1`

| Lines | Work | Loop range |
|---|---|---|
| `f77src/ecosys_core/hour1.f:109-133` | `DOY`; zero the landscape stock totals used by `EXEC` (`VOLWSO`, `HEATSO`, `OXYGSO`, `TLRSDC`, `TLORGC`, `TLCO2G`, ..., `TION`) and the plant balance sums `TBALC`, `TBALN`, `TBALP` | none (scalars) |
| `f77src/ecosys_core/hour1.f:142-172` | atmospheric, rain and irrigation gas concentrations (see [weather_to_hourly_drivers.md](weather_to_hourly_drivers.md)) | cells |
| `f77src/ecosys_core/hour1.f:176-372` | zero the face-indexed water, heat, gas, solute, runoff, snow-transfer and sediment fluxes | `NX=NHW..NHE+1`, `NY=NVN..NVS+1`, `L=0..NL+1`, `N=1..3` |
| `f77src/ecosys_core/hour1.f:376-570` | the same for salt fluxes, only if `ISALTG` is not 0 | same, `L=1..NL+1` |
| `f77src/ecosys_core/hour1.f:575-3068` | main per-cell block: daily flags at hour 1, litter retention, disturbance block, erosion parameters, hourly accumulators, per-layer reset and derivation, surface residue, then canopy (other page) | `NX=NHW..NHE`, `NY=NVN..NVS` |
| `f77src/ecosys_core/hour1.f:3072-3701` | second per-cell block: fertilizer, residue and inhibitor events at solar noon, then the whole-column zero-water stop | cells |

The landscape stock totals zeroed at the top are not cumulative: `REDIST` re-sums every stock into them each hour (for example `f77src/ecosys_core/redist.f:4166-4168`, `f77src/ecosys_core/redist.f:4274-4282`), so at the end of an hour they hold the current landscape inventory. The cumulative inputs and outputs they are compared with are never reset by `HOUR1` (see [mass_balance_and_diagnostics.md](mass_balance_and_diagnostics.md)).

## Reset tiers: which accumulator restarts when

The temporal meaning of an output column depends on which of these tiers zeroes its accumulator; the column-by-column consequences are on [../11_outputs_and_checkpoints/soil_daily_columns.md](../11_outputs_and_checkpoints/soil_daily_columns.md) and [../11_outputs_and_checkpoints/plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md).

| Tier | Where | What is zeroed | Citation |
|---|---|---|---|
| every hour | `HOUR1` | landscape stocks (above); per-cell hourly fluxes and sums: storage-like `U` totals (`UCO2S`, `UVOLW`, `URSDC`, `UORGC`, ...), hourly gas fluxes `HCO2G`, `HCH4G`, `HOXYG`, ..., surface heat terms `HEATI`, `HEATS`, `HEATE`, `HEATV`, `HEATH`, evaporation `TEVAPG`, canopy water and energy `TVOLWP`, `TVOLWC`, `TFLWC`, `TEVAPP`, `TEVAPC`, `TENGYC`, root gas exchange `TCO2Z`, ..., litterfall into soil `ZCSNC`, `ZZSNC`, `ZPSNC`, snow-layer fluxes | `f77src/ecosys_core/hour1.f:1124-1259` |
| every hour, per layer | `HOUR1` | litterfall by layer `CSNT`, `ZSNT`, `PSNT`, dissolved organic transfer `XOQCS`, solute transformation totals `TRN4S`, ..., root uptake totals `TUPWTR`, `TUPHT`, ..., the sub-cycle oxygen sink `ROXSK`, micropore-macropore exchange, freeze-thaw `THAW`, `HTHAW`, root density `RTDNT` | `f77src/ecosys_core/hour1.f:1264-1315`, `f77src/ecosys_core/hour1.f:1354-1553` |
| every hour, previous and current | `HOUR1` | substrate uptake demand: the previous hour's totals `ROXYY`, `RNH4Y`, ..., `ROQCY` take the current-hour values `ROXYX`, `RNH4X`, ..., `ROQCX`, which are then zeroed, for soil layers and the litter | `f77src/ecosys_core/hour1.f:1729-1764`, `f77src/ecosys_core/hour1.f:2249-2271` |
| every hour, canopy | `HOUR1` | `THRMC`, `THRMG`, `TLEC`, `TSHC` move to `THRMCX`, `THRMGX`, `TLEX`, `TSHX`; `TRN`, `TLE`, `TSH`, `TGH`, `TCCAN`, `TCNET`, `RECO`, `QDRAIZ` zeroed | `f77src/ecosys_core/hour1.f:3006-3024` |
| hour 1 of each day | `HOUR1` | the count of active plant types `IFLGT` and each plant's minimum daily canopy water potential `PSILZ` | `f77src/ecosys_core/hour1.f:577-582`, `f77src/ecosys_core/uptake.f:950-964` |
| every day | `DAY` | daily weather totals and extremes `TRAD`, `TAMX=-100`, `TAMN=100`, `HUDX`, `HUDN=100`, `TWIND`, `TRAI`; soil temperature extremes `TSMX=-9999`, `TSMN=9999` for layers 0 to `JZ` | `f77src/ecosys_core/day.f:65-77` |
| day 1 of the year | `DAY` | annual flux sums per cell (`UORGF`, `UXCSN`, `UCOP`, `UDOCQ`, ..., `URAIN`, `UEVAP`, `URUN`, `UVOLO`, `UFERTN`, `UFERTP`, `UCO2G`, `UCH4G`, ..., `UCO2F`, ..., `TNBP`, `THRE`, `TGPP`, `TNPP`, `TRAU`, `TCAN`, `XHVSTC`, `TRINH4`, `TRIPO4`); per plant `CARBN`, `TCUPTK`, `TCO2T`, `TCO2A`, `CTRAN`, `TZUPTK`, `TZUPFX`, `TNH3C`, `TPUPTK`, the fire terms `VCO2F`, ..., the harvest `HVSTC`, `HVSTN`, `HVSTP` and the litterfall `TCSN0`, `TCSNC`, ...; sediment `TSED` when `IERSNG` is 1 or 3 | `f77src/ecosys_core/day.f:82-172` |
| day 1, carried forward | `DAY` | before zeroing, the plant's year budget is added to `RSETC`, `RSETN`, `RSETP` and the year's harvest to `THVSTC`, `THVSTN`, `THVSTP` | `f77src/ecosys_core/day.f:135-140`, `f77src/ecosys_core/day.f:156-158` |

The annual reset is written as `IF((ALAT.GE.0.0.AND.I.EQ.1).OR.(ALAT.LT.0.0.AND.I.EQ.1))` (`f77src/ecosys_core/day.f:82-83`): both hemispheres reset on day 1, so a southern-hemisphere run also accumulates calendar years. `DAY` also writes the date string `CDATE` (`DDMMYYYY`) from `I` and the scene start year `IDATA(3)`, with the leap test `MOD(IDATA(3),4)` (`f77src/ecosys_core/day.f:44-61`).

## The face-flux reset

The loop at `f77src/ecosys_core/hour1.f:176-372` zeroes, for every direction `N`, every cell including the extra east column and south row, and every layer from 0 to `NL+1`: surface runoff of water, heat and dissolved species `QR`, `HQR`, `XOCQRS`, ..., `XP4QRW` (only at `L=0` and `N` not 3, for both faces `NN=1,2`, `f77src/ecosys_core/hour1.f:183-205`); snow, water and ice transfer `QS`, `QW`, `QI`, `HQS` (`f77src/ecosys_core/hour1.f:206-219`); sediment-borne fluxes when `IERSNG` is 1 or 3 (`f77src/ecosys_core/hour1.f:221-298`); micropore gas and solute fluxes `XCOFLS`, ..., `XOAFLS` at every layer (`f77src/ecosys_core/hour1.f:301-320`); and, below the surface (`L` not 0), water `FLW`, `FLWX`, macropore water `FLWH`, heat `HFLW`, band solutes, macropore solutes and gas-phase fluxes `XCOFLG`, ... (`f77src/ecosys_core/hour1.f:323-368`). The arrays, their direction convention and what happens at the grid edges are described in [grid_dimensions_and_common_blocks.md](grid_dimensions_and_common_blocks.md); the extended loop bounds are what clear the outflow across the east and south faces of the last column and row, which is stored at index `NHE+1` and `NVS+1`.

## Surface litter water retention (every hour)

From the litter carbon of the woody, fine and manure complexes `RC0(0:2)`: water-holding capacity `VOLWRX=THETRX(0)*RC0(0)+THETRX(1)*RC0(1)+THETRX(2)*RC0(2)` with `THETRX=4.0E-06, 8.0E-06, 8.0E-06` m3 per g C, dry volume `VOLR=SUM(RC0*1E-06/BKRS)`, and the retention points `POROS0=FVOLR=VOLWRX/VOLR`, `FC(0)=0.500*FVOLR`, `WP(0)=0.125*FVOLR`, `SRP(0)=1` (`f77src/ecosys_core/hour1.f:103-107`, `f77src/ecosys_core/hour1.f:590-607`).

## Soil properties recomputed only after a disturbance

The block `IF(IFLGS(NY,NX).NE.0)` (`f77src/ecosys_core/hour1.f:617`) to the reset `IFLGS(NY,NX)=0` (`f77src/ecosys_core/hour1.f:1059-1060`) recomputes the physical properties of the litter and every soil layer. It runs only in the hour after a disturbance flag was raised:

| Raised by | Event | Citation |
|---|---|---|
| `STARTS` | initialization | `f77src/ecosys_core/starts.f:355` |
| `ROUTS` | restart from checkpoint | `f77src/ecosys_core/routs.f:44` |
| `NITRO` | fire (`ITILL=22`) at the solar-noon hour | `f77src/ecosys_core/nitro.f:3785-3788` |
| `REDIST` | state moved between layers after a layer-thickness change | `f77src/ecosys_core/redist.f:6163-6237` |
| `REDIST` | tillage mixing at the solar-noon hour | `f77src/ecosys_core/redist.f:8185-8190` |

So bulk density, porosity, field capacity, wilting point, conductivity tables and macropore properties change only through these events, not with the hourly state. What the block derives:

| Quantity | Rule | Citation |
|---|---|---|
| litter bulk density, hygroscopic water, conductivity table | `BKDS(0)=BKVL(0)/VOLT(0)` (or `BKRS(1)`), `THETY(0)`, and `HCND(3,K,0)` for 100 water-content classes `K`, horizontal litter conductivity 0 | `f77src/ecosys_core/hour1.f:617-663` |
| layer geometry | `AREA(1)=DLYR(3)*DLYR(2)`, `AREA(2)=DLYR(3)*DLYR(1)` (lateral face areas), `VOLT=AREA(3)*DLYR(3)`, `VOLX=VOLT*FMPR` | `f77src/ecosys_core/hour1.f:668-683` |
| composition | `BKVL=BKDS*VOLX`; `CORGC=MIN(0.55E+06,ORGC/BKVL)`; `CSAND`, `CSILT`, `CCLAY` as mass fractions | `f77src/ecosys_core/hour1.f:706-717` |
| particle density, porosity | `CORGCM=MIN(1,1.82E-06*CORGC)`, `PTDS=1.30*CORGCM+2.66*(1-CORGCM)`, `POROS=1-BKDS/PTDS` (the surface layer keeps the larger of its old and new porosity); 1 for a water layer | `f77src/ecosys_core/hour1.f:718-729` |
| pore volumes | `VOLA=POROS*VOLY`, `VOLAH=FHOL*VOLT`, air-filled `VOLP` | `f77src/ecosys_core/hour1.f:734-742` |
| humus partition | `EHUM=0.200+0.333*MIN(0.5,CCLAY)`, `EPOC=1.0` | `f77src/ecosys_core/hour1.f:743-749` |
| retention shape | `SRP=0.25` if `CORGC>FORGC`, 0.33 if above `0.5*FORGC`, else 1.00 | `f77src/ecosys_core/hour1.f:750-756` |
| field capacity, wilting point | from the soil file when both are given (or when resuming), otherwise estimated (table below) | `f77src/ecosys_core/hour1.f:757-811` |
| initial water and ice | at hour 1 of day `IBEGIN` in the run start year `IDATA(9)` only, from the soil-file codes `THW`, `THI`, saturating layers below the water table `DTBLZ` | `f77src/ecosys_core/hour1.f:812-845`; see [../02_inputs_and_initialization/initialization.md](../02_inputs_and_initialization/initialization.md) |
| hygroscopic water | `THETY=EXP((PSIMX-LOG(-PSIHY))*FCD/PSIMD+FCL)` | `f77src/ecosys_core/hour1.f:855-860` |
| saturated conductivity | estimated when the soil file gave a negative value (table below) | `f77src/ecosys_core/hour1.f:867-891` |
| conductivity table | `HCND(N,K,L)=SCNV*YK*SUM1/SUM2` (vertical) or `SCNH*...` (lateral) for 100 classes of water content from porosity down, with `YK=((100-K+1)/100)**1.33` and sums of `1/PSISK**2` over the retention curve; the class where potential crosses the air-entry potential `PSISA` sets `THETS` | `f77src/ecosys_core/hour1.f:906-947` |
| macropores | radius `HRAD=0.5E-03` m, count `NHOL=INT(VOLAH/(3.1416*HRAD**2*VOLTI))`, spacing `PHOL=1/SQRT(3.1416*NHOL)`, Poiseuille conductivity `CNDH=3.6E+03*3.1416*NHOL*HRAD**4/(8*VISCWL)` with `VISCWL=1.0E-06*EXP(0.533-0.0267*TCS)` | `f77src/ecosys_core/hour1.f:958-968` |
| solid thermal properties | `STC` and `DTC` from the volume fractions of organic matter, silt plus clay, sand and rock, weights 1.253, 0.514, 0.386 and conductivities 9.050E-04, 1.056E-02, 2.112E-02 | `f77src/ecosys_core/hour1.f:976-988` |
| water table | `DTBLX=DTBLZ` for `IDTBL` 0, 1 or 3, `DTBLZ+CDPTH(NU-1)` for 2 or 4; artificial `DTBLY=DTBLD` for 3 or 4 | `f77src/ecosys_core/hour1.f:1009-1016` |
| surface storage | roughness `ZS=0.020` m for a soil surface, `ZW=0.01` m for water; retention capacity `VOLWD=MAX(0.001, 0.112*ZS+3.10*ZS**2-0.012*ZS*SLOPE(0))*AREA`; `VOLWG` adds a water table above the ground | `f77src/ecosys_core/hour1.f:1025-1034` |
| surface partition | `EHUM(0)=0.200+0.333*MIN(0.5,CCLAY(NU))`, `EPOC(0)=0.150` | `f77src/ecosys_core/hour1.f:1053-1055` |

### Hard-coded estimates of unknown soil hydraulics

Used for a layer whose soil-file field capacity or wilting point was negative (flags `ISOIL(1)`, `ISOIL(2)`) or whose conductivities were negative (`ISOIL(3)`, `ISOIL(4)`), see [../02_inputs_and_initialization/soil_file.md](../02_inputs_and_initialization/soil_file.md). Mineral means `CORGC<FORGW=0.25E+06` g Mg-1 (`f77src/ecosys_core/hour1.f:100`).

| Quantity | Mineral soil | Organic soil by bulk density (`<0.075`, `<0.195`, else) | Then | Citation |
|---|---|---|---|---|
| `FC` | `0.2576-0.20*CSAND+0.36*CCLAY+0.60E-06*CORGC` | 0.27, 0.62, 0.71 | divided by `1-FHOL`, capped at `0.75*POROS` | `f77src/ecosys_core/hour1.f:773-786` |
| `WP` | `0.0260+0.50*CCLAY+0.32E-06*CORGC` | 0.04, 0.15, 0.22 | divided by `1-FHOL`, capped at `0.75*FC` | `f77src/ecosys_core/hour1.f:790-803` |
| `SCNV`, `SCNH` | `1.54*((POROS-THETF)/THETF)**2`, `THETF` the water content at -0.033 MPa on the retention curve | `(0.10+75.0*1.0E-15**BKDS)*FMPR` | none | `f77src/ecosys_core/hour1.f:867-891` |

Both `FC` and `WP` are re-estimated when either is unknown (`f77src/ecosys_core/hour1.f:758-772`). The estimation is skipped when the run resumes from checkpoints (`DATA(20)='YES'`, `f77src/ecosys_core/hour1.f:758-759`, `f77src/ecosys_core/hour1.f:771`).

## Erosion and runoff-roughness parameters

After the disturbance block, `HOUR1` recomputes the surface-layer composition from sand, silt, clay and organic C every hour (`f77src/ecosys_core/hour1.f:1076-1097`) and then, only when `IERSNG` is 2 or 3 (`f77src/ecosys_core/hour1.f:1098`), the erosion parameters: median particle size `D50=1*CCLAY+10*CSILT+100*CSAND+100*CORGM`, the runoff roughness `ZM=ZS+0.041*(1E-06*D50)**0.167+VOLR/AREA(3,0)`, transport coefficients `CER=((D50+5)/0.32)**(-0.6)` and `XER=((D50+5)/300)**0.25`, raindrop detachability `DETS`, cohesion `COHS` (which increases with clay, organic matter and root density `RTDNT`), runoff detachability `DETE=0.79*EXP(-0.85*MAX(1,COHS))`, and the Stokes settling rate `VLS` (`f77src/ecosys_core/hour1.f:1099-1112`).

This gate does not match the users of these values. `EROSION` is active for `IERSNG` 1 or 3 (`f77src/ecosys_core/erosion.f:33`), so with `IERSNG=1` it runs with `CER`, `XER`, `DETS`, `DETE` and `VLS` never assigned. And `ZM` is the Manning roughness in the surface-runoff velocity of `WATSUB`, `V=R**0.67*SQRT(SLOPE(0))/ZM` (`f77src/ecosys_core/watsub.f:2780-2788`), which runs for every `IERSNG`; the only statements that set `ZM` are `f77src/ecosys_core/hour1.f:1102` and the checkpoint read `f77src/ecosys_core/routs.f:77`. With `IERSNG` 0, -1 or 1 and no restart, the runoff velocity is therefore divided by a `ZM` that no statement has assigned. The sample site file `st022852` sets `IERSNG=0` (its record 3, `62 0 0 1 3 100.0 0.0`). For a hillslope transect, where surface runoff between cells is part of the signal, this deserves a test run before the runoff output is trusted; see [../03_soil_water_and_energy/index.md](../03_soil_water_and_energy/index.md) for the runoff scheme.

## Per-layer state derived every hour

Inside the layer loop `L=NUI..NLI` (`f77src/ecosys_core/hour1.f:1354`, `f77src/ecosys_core/hour1.f:2069`):

| Quantity | Rule | Citation |
|---|---|---|
| water, ice, air contents | `THETW`, `THETI` clipped to `[0, POROS]`, `THETP=VOLP/VOLY`; `THETPZ=POROS-THETW-THETI` for output | `f77src/ecosys_core/hour1.f:1559-1571` |
| gas concentrations | gaseous `C*G=content/VOLP` when `THETP>THETX`, else 0; aqueous `C*S=content/VOLW` | `f77src/ecosys_core/hour1.f:1590-1621` |
| organic C concentration | `CORGC=MIN(0.55E+06,ORGC/BKVL)` | `f77src/ecosys_core/hour1.f:1625-1629` |
| NH4, NH3, NO3, NO2, HPO4, H2PO4 | concentrations in the non-band and band soil volume fractions `VLNH4`, `VLNHB`, ... | `f77src/ecosys_core/hour1.f:1633-1727` |
| diffusivities | gaseous `TFACG=(TKS/298.15)**1.75`, aqueous `TFACL=(TKS/298.15)**6`, times the reference values of the `PARAMETER` statement (m2 h-1) | `f77src/ecosys_core/hour1.f:65-79`, `f77src/ecosys_core/hour1.f:1773-1809` |
| ionic strength, total ions | `CSTR`, `CION` from the charge sums of all ions, only if `ISALTG` is not 0 | `f77src/ecosys_core/hour1.f:1811-1845` |
| gas solubility | Ostwald coefficient `SX/EXP(AX*CSTR)*EXP(a-b*TCS)*FH2O`, `FH2O=5.56E+04/(5.56E+04+CION)` | `f77src/ecosys_core/hour1.f:1856-1876` |
| matric potential `PSISM` | below `FC`: log-log between `FC` and `WP`, not below `PSIHY`; from `FC` to near saturation: `-EXP(PSIMS+((PSL-LOG(THETW))/PSD)**SRP*PSISD)`; at saturation `PSISE`; a layer with no soil mass uses ice as the matrix (`FCI*THETI`, `WPI*THETI`) | `f77src/ecosys_core/hour1.f:1889-1924` |
| osmotic, gravitational, total | `PSISO=-8.3143E-06*TKS*CION`, `PSISH=0.0098*(ALT-DPTH)`, `PSIST=MIN(0,PSISM+PSISO+PSISH)` | `f77src/ecosys_core/hour1.f:1932-1935` |
| root penetration resistance | `RSCS=0`; the formula is commented out | `f77src/ecosys_core/hour1.f:1951-1960` |
| conductivity for root uptake | `CNDU=0.5*(HCND(1,K)+HCND(3,K))` at the class `K` of the current water content | `f77src/ecosys_core/hour1.f:1969-1971` |

When the salt option is off, `HOUR1` does not update `CSTR` or `CION`; the only other statements that assign them are in `STARTE` (`f77src/ecosys_core/starte.f:1913-1914`, both 0). Both then enter the solubilities and the osmotic potential above.

### Active-layer depth `DPTHA`

Scanning down the column, the first layer whose ice exceeds 1 % of its pore volume is tested: if no layer below it holds less than 1 % ice, `DPTHA=CDPTH(L)-DLYR(3,L)*MIN(1,VOLIT/VOLAT)`, the depth where the frozen part of that layer begins, and the scan stops; if some layer below is unfrozen, `DPTHA=9999` and the scan continues with the next layer (`f77src/ecosys_core/hour1.f:1981-2003`). `DPTHA` is therefore the top of a frozen zone that extends to the bottom of the profile (a permafrost table), not the depth of seasonal frost. It is assigned only inside this test: in an hour when no layer holds more than 1 % ice, no statement assigns it and it keeps its previous value (the only assignments are `f77src/ecosys_core/hour1.f:1994`, `f77src/ecosys_core/hour1.f:1997`, `f77src/ecosys_core/hour1.f:2001`). The daily and hourly output column 49 is `-(DPTHA-CDPTH(NU-1))` (`f77src/ecosys_core/outsd.f:157`, `f77src/ecosys_core/outsh.f:167`), so a thaw-depth target compared with this column must allow for the 9999 sentinel and for the value carried through ice-free hours.

### Water-table depth `DPTHT`

Only when the site's water-table flag `IDTBL` is not 0, the first layer from the top whose air-filled porosity `THETPZ` is below `THETPW=0.01` (or the bottom layer) starts a saturated zone, accepted if the layers below stay saturated down to the reference depth `DTBLX`; `DPTHT` is then interpolated within that layer, or the layer above, from the water content in hydraulic equilibrium with the layer below (`f77src/ecosys_core/hour1.f:99-100`, `f77src/ecosys_core/hour1.f:2015-2060`).

## Surface residue (litter layer `L=0`)

Every hour (`f77src/ecosys_core/hour1.f:2088-2282`): the wet litter volume is the dry volume `VOLR` plus water and ice in excess of the holding capacity; litter mass `BKVL(0)=1.82E-06*ORGC(0)`; pore volume `VOLA(0)=VOLR-BKVL(0)/1.30`; contents per dry volume; the excess water and ice depth `DPTH0`, which also decides whether canopy layers are submerged (see the canopy page); thickness `DLYR(3,0)=VOLX(0)/AREA(3,0)`; litter potentials with gravitational head at the litter midpoint; litter solute concentrations; litter gas-phase concentrations set equal to the atmosphere at litter temperature (`f77src/ecosys_core/hour1.f:2195-2201`); solubilities without an ionic-strength term (`f77src/ecosys_core/hour1.f:2207-2213`); aqueous diffusivities; the previous and current uptake demand; and the vapor diffusivities in air, litter and each snow layer (`f77src/ecosys_core/hour1.f:2275-2282`). With no litter volume, all litter contents are zeroed and the litter potential takes the surface soil layer's (`f77src/ecosys_core/hour1.f:2161-2185`).

## Hard-coded constants in this part of `HOUR1`

| Name | Value | File:line | Controls |
|---|---|---|---|
| `THETRX` | 4.0E-06, 8.0E-06, 8.0E-06 m3 g C-1 | `f77src/ecosys_core/hour1.f:107` | water-holding capacity of woody, fine and manure litter |
| litter FC, WP | 0.500 and 0.125 of the holding capacity per volume | `f77src/ecosys_core/hour1.f:600-601` | litter retention curve |
| `FORGW` | 0.25E+06 g Mg-1 | `f77src/ecosys_core/hour1.f:100` | mineral versus organic pedotransfer branch |
| `THETPW` | 0.01 | `f77src/ecosys_core/hour1.f:100` | air-filled porosity defining saturation for the water table |
| `BKDSX` | 1.89 | `f77src/ecosys_core/hour1.f:99` | declared maximum bulk density; not referenced elsewhere in `hour1.f` |
| `ZW` | 0.01 m | `f77src/ecosys_core/hour1.f:99` | water and snow surface roughness |
| `ZS` | 0.020 m | `f77src/ecosys_core/hour1.f:1026` | soil surface roughness |
| particle densities | 1.30 (organic), 2.66 (mineral) Mg m-3 | `f77src/ecosys_core/hour1.f:720` | porosity from bulk density |
| organic matter factor | 1.82E-06 per g C (1/0.55, g to Mg) | `f77src/ecosys_core/hour1.f:719`, `f77src/ecosys_core/hour1.f:2092` | organic mass from C |
| conductivity exponent | 1.33 | `f77src/ecosys_core/hour1.f:927` | shape of the unsaturated conductivity table |
| macropore radius `HRAD` | 0.5E-03 m | `f77src/ecosys_core/hour1.f:958` | macropore count and conductivity |
| `EHUM`, `EPOC` | 0.200+0.333*min(0.5,clay); 1.0 in soil, 0.150 at the surface | `f77src/ecosys_core/hour1.f:743-749`, `f77src/ecosys_core/hour1.f:1053-1055` | partition of decomposition products to humus and POC |
| `SRP` | 0.25, 0.33, 1.00 by organic C | `f77src/ecosys_core/hour1.f:750-756` | curvature of the wet end of the retention curve |
| gas and solute diffusivities | `CGSG=4.68E-02` ... `HLSG=7.34E-06` m2 h-1 | `f77src/ecosys_core/hour1.f:65-79` | reference diffusivities at 25 °C |
| Ostwald solubilities and salting-out coefficients | `SCO2X=7.391E-01` ... `AH2GX=0.14` | `f77src/ecosys_core/hour1.f:81-89` | gas solubility |
| diffusivity temperature exponents | 1.75 (gas), 6 (aqueous) | `f77src/ecosys_core/hour1.f:1773-1774` | temperature dependence of diffusion |
| ice threshold for permafrost | 1 % of pore volume | `f77src/ecosys_core/hour1.f:1984`, `f77src/ecosys_core/hour1.f:1989` | active-layer depth `DPTHA` |

## Input parameters used here

| Input | Variable as read | Used at |
|---|---|---|
| soil file | `FC`, `WP`, `SCNV`, `SCNH` (or their estimation), `BKDSI`, `FHOL`, `ROCK`, `CSAND`, `CSILT`, `CORGC`, `THW`, `THI` ([soil_file.md](../02_inputs_and_initialization/soil_file.md)) | `f77src/ecosys_core/hour1.f:706-891`, `f77src/ecosys_core/hour1.f:976-988` |
| site file | `IDTBLG` (`IDTBL`), `DTBLIG` and `DTBLDIG` (as `DTBLZ`, `DTBLD`), `IERSNG`, `ISALTG` ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)) | `f77src/ecosys_core/hour1.f:1009-1016`, `f77src/ecosys_core/hour1.f:2015`, `f77src/ecosys_core/hour1.f:1098`, `f77src/ecosys_core/hour1.f:1797` |
| topography file | slope, through `SLOPE(0)` in the surface storage capacity | `f77src/ecosys_core/hour1.f:1030-1031` |
| options file | resume flag `DATA(20)` and run start year `IDATA(9)` | `f77src/ecosys_core/hour1.f:758-759`, `f77src/ecosys_core/hour1.f:812` |
