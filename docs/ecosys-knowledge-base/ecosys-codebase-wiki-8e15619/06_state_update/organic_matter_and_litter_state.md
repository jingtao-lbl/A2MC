**Source pin:** ecosys commit 8e15619 (master)
**Scope:** What `REDIST` does to the organic pools of the surface residue and the soil layers: litterfall and root litter from the plant routines, plant exudation, dissolved organic matter transport, erosion and pond settling of organic matter, organic C totals, and tillage mixing and residue incorporation
**Last verified:** 2026-11-27

# Organic matter and litter state

Decomposition, microbial growth and death, humification and the sorption of dissolved organic matter are applied to the organic pools inside `NITRO` itself, not here: for example `OSC=OSC-RDOSC` (`f77src/ecosys_core/nitro.f:3062`), `ORC=ORC-RDORC` (`f77src/ecosys_core/nitro.f:3099`), `ORC=ORC+RCOMC+RCCMC` (`f77src/ecosys_core/nitro.f:3134`) and `OMC=OMC+CGOMS` (`f77src/ecosys_core/nitro.f:3187`); see `07_soil_biology`. `REDIST` adds what arrives from outside the microbial system and moves organic matter in space. It touches the organic pools in seven places, listed in the order they run:

| Step | What changes | Citation |
|---|---|---|
| 1. Above-ground litterfall | surface residue `OSC`, `OSA`, `OSN`, `OSP` in layer 0, and `ORGC(0)` | `f77src/ecosys_core/redist.f:212-232` |
| 2. Pond settling | organic pools of a pond layer sink to the layer below | `f77src/ecosys_core/redist.f:435-505` |
| 3. Erosion | organic load of the net sediment flux enters or leaves the top soil layer `NU` | `f77src/ecosys_core/redist.f:4051-4095` |
| 4. Soil-layer litterfall and root turnover | `OSC`, `OSA`, `OSN`, `OSP` in each soil layer | `f77src/ecosys_core/redist.f:4523-4537` |
| 5. Dissolved organic matter | transport, macropore-micropore exchange and exudation into `OQC`, `OQN`, `OQP`, `OQA` and their macropore copies | `f77src/ecosys_core/redist.f:4539-4576` |
| 6. Layer-boundary moves | organic pools follow a moved boundary | `f77src/ecosys_core/redist.f:7840-7928` (soil), `f77src/ecosys_core/redist.f:6552-6606` (pond); `soil_layer_geometry.md` |
| 7. Tillage | soil mixing within the tillage depth and incorporation of surface residue | `f77src/ecosys_core/redist.f:8185-9274` |

## Pool indices

| Index | Values | Citation |
|---|---|---|
| organic matter complex `K` | 0 woody litter, 1 non-woody litter, 2 manure, 3 particulate organic C (POC), 4 humus | `f77src/ecosys_core/redist.f:5010-5011` |
| microbial populations | `OMC(M,N,K,...)` for `K=0..5`, `N=1..7` functional groups, `M=1..3` components; in the surface residue `K=3` and `K=4` are skipped | `f77src/ecosys_core/redist.f:4223-4239`, `f77src/ecosys_core/redist.f:5021-5047` |
| microbial residue | `ORC(M,K,...)`, `M=1..2` | `f77src/ecosys_core/redist.f:4245-4251` |
| plant residue and humus | `OSC(M,K,...)`, `M=1..4` kinetic components; `OSA` is the colonized part of `OSC` | `f77src/ecosys_core/redist.f:442`, `f77src/ecosys_core/redist.f:4264-4269` |
| dissolved and adsorbed | `OQC`, `OQA` (DOC, acetate) in micropores, `OQCH`, `OQAH` in macropores, `OHC`, `OHA` adsorbed | `f77src/ecosys_core/redist.f:5006-5009` |

## Litterfall and root litter from the plant routines

`GROSUB` produces the per-plant litterfall `CSNC`, `ZSNC`, `PSNC` (`09b_plant_growth_nutrients_roots_and_turnover`) and `EXTRACT` sums it over plants into `CSNT`, `ZSNT`, `PSNT` for every layer `L=0..NI` (`f77src/ecosys_core/extract.f:48-55`). The comment calls `CSNT` cumulative (`f77src/ecosys_core/extract.f:42`) but `HOUR1` zeroes it every hour (`f77src/ecosys_core/hour1.f:1267`), so `REDIST` adds one hour of litter each call. Only `K=0` (woody) and `K=1` (non-woody) receive litter:

- **Surface (layer 0):** `OSC+=CSNT`, `OSN+=ZSNT`, `OSP+=PSNT`, the colonized part `OSA+=CSNT*OMCI(1,K)` (`OMCI` is the microbial biomass content assumed in litter, `f77src/ecosys_core/hour1.f:3529`), and `ORGC(0)` is raised at once so the residue heat capacity includes it (`f77src/ecosys_core/redist.f:214-218`). The litter carries water `CSNT*THETCX(K)` at air temperature into the residue water flux and the cumulative `CRAIN` and `HEATIN` (`f77src/ecosys_core/redist.f:219-224`).
- **Soil layers:** the same four pools in each layer `L=NU..NL` gain that layer's `CSNT`, which holds root and other below-ground litter (`f77src/ecosys_core/redist.f:4525-4537`). No water is attached.
- **Balance bookkeeping:** the grid total `ZCSNC`, litterfall minus net root uptake of C (`f77src/ecosys_core/extract.f:44`, `f77src/ecosys_core/extract.f:318`), is added to the cumulative `XCSN` and the per-cell `UXCSN`; N and P likewise (`f77src/ecosys_core/redist.f:3714-3719`).

## Dissolved organic matter and exudation

For each soil layer and `K=0..4`: micropore DOC, DON, DOP and acetate gain the net transport `TOCFLS` etc. and the macropore-to-micropore exchange `XOCFXS`; the macropore copies gain `TOCFHS` and lose `XOCFXS` (`f77src/ecosys_core/redist.f:4541-4557`). Plant exchange of non-structural C, N and P, `TDFOMC`, `TDFOMN`, `TDFOMP` (summed in `f77src/ecosys_core/extract.f:215-219`, zeroed hourly at `f77src/ecosys_core/hour1.f:1308`), is added to `OQC`, `OQN`, `OQP` (`f77src/ecosys_core/redist.f:4572-4576`); see `10_plant_exchange`. In the residue layer DOC changes by the vertical transport out of it (`f77src/ecosys_core/redist.f:3783-3788`) and by net overland runoff for `K=0..2` (`f77src/ecosys_core/redist.f:3913-3923`).

## Erosion and settling

With erosion on (`IERSNG` 1 or 3) and a net sediment flux, the organic load of that flux, microbial biomass, microbial residue, adsorbed and humus C, N, P, is added to the top soil layer `NU` (positive for deposition, negative for loss), and the net organic C is accumulated in `DORGE` (`f77src/ecosys_core/redist.f:3986-3987`, `f77src/ecosys_core/redist.f:4053-4095`). `DORGE` is later counted as a change of the surface layer's organic C for subsidence (`f77src/ecosys_core/redist.f:5086-5088`). Eroded organic matter is never added to the surface residue layer 0.

In a pond layer (zero bulk density, non-zero thickness) a fraction `FSINK=min(1,VLS/DLYR)` of all solids, organic pools included, moves to the first non-empty layer below; `VLS` is a Stokes settling velocity from `HOUR1` (`f77src/ecosys_core/redist.f:293-299`, `f77src/ecosys_core/hour1.f:1111-1112`).

## Organic C totals

After the update `REDIST` re-sums organic C and N per layer:

| Layer | Total | Split | Citation |
|---|---|---|---|
| residue, layer 0 | `ORGC(0)=ORGR(0)=DC`, `ORGN(0)=DN`, all counted as residue | `TLRSDC`, `URSDC` (and N, P) | `f77src/ecosys_core/redist.f:4215-4279` |
| soil layer | `ORGC=DC+OC`, `ORGN=DN+ON`, `ORGR=DC` | `DC`: pools with `K<=2` (litter and manure), into `TLRSDC`, `URSDC`; `OC`: pools with `K>=3` (POC, humus and the `K=3..5` microbes), into `TLORGC`, `UORGC` | `f77src/ecosys_core/redist.f:5013-5083`, `f77src/ecosys_core/redist.f:5108-5119` |

The per-layer `OMCL`, `OMNL` (microbial C and N) and `RC0(K)` (residue C by complex) are also rebuilt (`f77src/ecosys_core/redist.f:4218-4268`, `f77src/ecosys_core/redist.f:5019-5044`). With `IERSNG` 2 or 3 the hourly change `DORGC=ORGCX-ORGC` is formed for the subsidence calculation (`f77src/ecosys_core/redist.f:5084-5091`). On day 365, hour 24, the profiles `ORGC/AREA` and `ORGN/AREA` are written to Fortran units 19 and 20 (`f77src/ecosys_core/redist.f:9307-9313`).

## Microbial and root demand totals

`REDIST` also adds, per layer, the O2, NH4, NO3, NO2, N2O, H2PO4, HPO4 and DOC demands of every microbial population (`ROXYS`, `RVMX4`, `RINHO` and the others) into the totals `ROXYX`, `RNH4X`, `RNO3X` and the others (`f77src/ecosys_core/redist.f:261-284` for the residue, `f77src/ecosys_core/redist.f:4900-4925` for soil). The comment says they are the totals "for calculating competition constraints on microbial and root populations in nitro.f and uptake.f" (`f77src/ecosys_core/redist.f:234-236`), so they are read in the next hour.

## Tillage mixing and residue incorporation

Tillage runs once a day, at the solar-noon hour, when the soil-management file has a disturbance with `DCORP>0` and the daily mixing coefficient `XCORP` is below 1 (`f77src/ecosys_core/redist.f:8185-8186`). `DAY` sets `CORP=ITILL/10` for types 1 to 10 and `(ITILL-10)/10` for types 11 to 20 and `XCORP=1-CORP` (`f77src/ecosys_core/day.f:295-300`); for types 21 to 24 `CORP` is not assigned there, so `XCORP` depends on its last value. The input fields are documented in `02_inputs_and_initialization/management_files.md`.

| Step | Rule | Citation |
|---|---|---|
| Mixing fraction | `CORP=1-XCORP`; flag `IFLGS=1` so `HOUR1` recomputes soil properties | `f77src/ecosys_core/redist.f:8190-8191` |
| Residue taken from the surface | fraction `CORP0=1-max(0.001,XCORP)` of every residue pool (microbes except `K=3,4`, microbial residue, DOC, adsorbed C, `OSC`, dissolved gases and ions, exchangeable ions, precipitates, fertilizer, water) is removed from layer 0 and kept in temporary sums; the residue keeps at least 0.1 percent | `f77src/ecosys_core/redist.f:8376-8524` |
| Heat of the removed residue C | `HFLXD=2.496E-06*ORGC(0)*CORP0*TKS(0)` is taken out of `HEATIN` and `HEATSO`; the water's energy `TENGYR` goes with it | `f77src/ecosys_core/redist.f:8486-8489` |
| Tillage depth | `DCORPZ=min(DCORP, CDPTHZ(NL))` below the current surface | `f77src/ecosys_core/redist.f:8532` |
| Zone sums | for every layer that reaches into the zone, `TL` is the part inside it, `FI=TL/DCORPZ` its share of the zone and `TI=TL/DLYR` its share of the layer; extensive variables are summed with `TI`, intensive ones (bulk density, field capacity, wilting point, conductivity, Gapon coefficients) averaged with `FI` | `f77src/ecosys_core/redist.f:8536-8716` |
| Mixing | extensive: `X=TI*X+CORP*(FI*Xzone-TI*X)+TX*X` with `TX=1-TI` (for example sand at `f77src/ecosys_core/redist.f:8738-8739`, water at `f77src/ecosys_core/redist.f:8761-8762`, humus at `f77src/ecosys_core/redist.f:9130-9133`); intensive: `X=TI*(X+CORP*(Xzone-X))+TX*X` | `f77src/ecosys_core/redist.f:8721-9135` |
| Energy | layer energy mixed the same way and the water's share of the residue energy added, temperature recomputed | `f77src/ecosys_core/redist.f:8758-8781` |
| Residue added | each layer in the zone gains `FI` of the removed residue | `f77src/ecosys_core/redist.f:9137-9257` |
| Nitrification inhibitor | `ZNFNI` redistributed, rescaled to its zone total and relaxed half-way toward `ZNFN0` | `f77src/ecosys_core/redist.f:9258-9273` |

Litter removal and fire (disturbance types 21 and 22) are applied in `NITRO`, not here (`f77src/ecosys_core/nitro.f:3785-3787`); `REDIST` tests only types 23 and 24, which change the water table (`f77src/ecosys_core/redist.f:1141`, `f77src/ecosys_core/redist.f:1148`).

## Hard-coded constants

| Name | Value | file:line | What it controls |
|---|---|---|---|
| `THETCX(0:1)` | 8.0E-06 | `f77src/ecosys_core/redist.f:189` | water (m3) per g C of litterfall |
| residue C heat capacity | 2.496E-06 | `f77src/ecosys_core/redist.f:8486` | MJ K-1 per g C of incorporated residue |
| `XCORP0` floor | 0.001 | `f77src/ecosys_core/redist.f:8376` | minimum fraction of residue left on the surface by tillage |
| inhibitor relaxation | 0.5 | `f77src/ecosys_core/redist.f:9271` | relaxation of `ZNFNI` toward `ZNFN0` after tillage |
| organic C to soil mass | 1.82E-06 | `f77src/ecosys_core/redist.f:5839` | used when organic C change moves layer boundaries |
