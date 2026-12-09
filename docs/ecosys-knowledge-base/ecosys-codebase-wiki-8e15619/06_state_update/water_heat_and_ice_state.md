**Source pin:** ecosys commit 8e15619 (master)
**Scope:** State update of water, ice, heat and temperature in the snowpack, the surface residue layer and the soil layers, including freeze-thaw, snowfall density, snow compaction, snowmelt-out and snow re-layering (`REDIST`)
**Last verified:** 2026-11-27

# Water, heat and ice state

`WATSUB` computes, sub-step by sub-step, the water and heat moved across every face and the phase changes in every layer, and accumulates them over the hour (`03_soil_water_and_energy`). `REDIST` applies those hourly sums once, in this order per cell: it snapshots the water and ice of each soil layer (`f77src/ecosys_core/redist.f:1471-1474`), sums the net fluxes per layer (`f77src/ecosys_core/redist.f:1650-3194`; index conventions in `lateral_and_boundary_fluxes_in_the_update.md`), updates the snowpack (`f77src/ecosys_core/redist.f:3199-3481`), the surface residue (`f77src/ecosys_core/redist.f:3486-3533`) and every soil layer (`f77src/ecosys_core/redist.f:4426-4496`), then re-layers the snowpack (`f77src/ecosys_core/redist.f:5444-5674`) and the soil (`soil_layer_geometry.md`). Volumes are m3 per grid cell, heat in MJ, heat capacities in MJ K-1 and temperatures in K (for example `VHCP=VHCM+4.19*VOLW+...` at `f77src/ecosys_core/redist.f:4459-4461`, with the water heat capacity 4.19 MJ m-3 K-1).

## Soil layers

Each soil layer `L=NU..NL` (`f77src/ecosys_core/redist.f:4422`) is updated from the net sums built earlier in the routine:

| State | Update | Source of each term | Citation |
|---|---|---|---|
| `VOLW`, micropore water | `+TFLW+FINH+TTHAW+TUPWTR+FLU` | `TFLW`: net micropore flux, `FLW` across the cell's faces (`f77src/ecosys_core/redist.f:2664`, `f77src/ecosys_core/redist.f:2669`); `FINH`: hourly sum of the macropore-micropore exchange `FINHL` (`f77src/ecosys_core/watsub.f:4603`); `TTHAW`: thaw (positive) or freeze (negative) water (`f77src/ecosys_core/redist.f:3191`); `TUPWTR`: root water exchange summed over plants (`f77src/ecosys_core/extract.f:102`); `FLU`: subsurface water flux (`f77src/ecosys_core/watsub.f:246`) | `f77src/ecosys_core/redist.f:4430-4431` |
| `VOLWX` | same terms with `TFLWX`, then relaxed: `min(VOLW, VOLWX+0.01*(VOLW-VOLWX))` | `FLWX` from `WATSUB` (`f77src/ecosys_core/watsub.f:3679`) | `f77src/ecosys_core/redist.f:4436-4439` |
| `VOLI`, micropore ice | `-TTHAW/DENSI` | ice density `DENSI=0.92` (`f77src/ecosys_core/starts.f:95`) | `f77src/ecosys_core/redist.f:4440` |
| `VOLWH`, macropore water | `+TFLWH-FINH+TTHAWH` | `TFLWH` from `FLWH` (`f77src/ecosys_core/redist.f:2672-2673`) | `f77src/ecosys_core/redist.f:4441-4442` |
| `VOLIH`, macropore ice | `-TTHAWH/DENSI` | | `f77src/ecosys_core/redist.f:4443` |
| `DVOLW`, `DVOLI` | water and ice at the start of `REDIST` minus now | snapshots `VOLW1`, `VOLWH1`, `VOLI1`, `VOLIH1` | `f77src/ecosys_core/redist.f:4444-4447` |
| `VOLP`, air-filled pore volume | `max(0, VOLA-VOLW-VOLI+VOLAH-VOLWH-VOLIH)` when bulk density `BKDS>0`, else 0 (a pond layer) | | `f77src/ecosys_core/redist.f:4448-4457` |
| `VHCP`, heat capacity | `VHCM+4.19*(VOLW+VOLWH)+1.9274*(VOLI+VOLIH)` | `VHCM` is the solid heat capacity | `f77src/ecosys_core/redist.f:4459-4461` |
| `TKS`, temperature | `(VHCP_old*TKS_old+THFLW+THTHAW+TUPHT+HWFLU)/VHCP`, or the surface layer's `TKS(NUM)` when `VHCP` is negligible | `THFLW`: net conductive and convective heat (`f77src/ecosys_core/redist.f:2667`, `f77src/ecosys_core/redist.f:2674-2675`); `THTHAW`: latent heat of freeze-thaw (`f77src/ecosys_core/redist.f:3193`); `TUPHT`: heat in root water uptake (`f77src/ecosys_core/extract.f:91`); `HWFLU`: heat in `FLU` (`f77src/ecosys_core/watsub.f:246`) | `f77src/ecosys_core/redist.f:4458`, `f77src/ecosys_core/redist.f:4483-4492` |
| `TCS`, `TSMX`, `TSMN` | Celsius temperature and its running maximum and minimum | | `f77src/ecosys_core/redist.f:4494-4496` |

Freeze-thaw is therefore computed entirely in `WATSUB` (`THAW`, `THAWH`, `HTHAW`, comment at `f77src/ecosys_core/redist.f:3188-3189`) and applied here: the liquid volume gained equals the ice volume lost times `DENSI`, and the latent heat enters both the layer energy and the cumulative `HEATIN` (`f77src/ecosys_core/redist.f:4798`). The ice-volume change `DVOLI` also moves the layer boundaries (frost heave and thaw settlement, `soil_layer_geometry.md`). A commented-out block allowed artificial soil warming of one cell (`f77src/ecosys_core/redist.f:4470-4481`).

## Surface residue layer (layer 0)

The surface residue first gains the water and heat that arrive with litterfall: `RAINR=CSNT*THETCX(K)`, with `THETCX=8.0E-06` m3 per g C, at air temperature `TKA` (`f77src/ecosys_core/redist.f:189`, `f77src/ecosys_core/redist.f:219-224`). Its state is then updated (`f77src/ecosys_core/redist.f:3486-3533`):

- `VOLW(0)` gains `FLWR+THAWR+TQR`, the water flux into the residue from `WATSUB`, the residue's freeze-thaw water and the net overland runoff; `VOLI(0)` loses `THAWR/DENSI` (`f77src/ecosys_core/redist.f:3495-3497`). Overland runoff therefore lands in the residue layer, not in the top soil layer.
- `VHCP(0)=2.496E-06*ORGC(0)+4.19*VOLW(0)+1.9274*VOLI(0)`, so organic C contributes 2.496E-06 MJ K-1 per g C (`f77src/ecosys_core/redist.f:3501-3502`).
- The heat capacity added since `VHCP(0)` was last set (mainly litterfall C added at `f77src/ecosys_core/redist.f:218`) is given the air temperature, `HFLXO=(VHCPY-VHCPZ)*TKA` (`f77src/ecosys_core/redist.f:3486-3490`).
- If `VHCP(0)` exceeds its minimum `VHCPRX=4.19E-05*AREA` (`f77src/ecosys_core/starts.f:605`), `TKS(0)=(VHCPZ*TKS(0)+HFLWR+HTHAWR+HFLXO+THQR)/VHCP(0)` (`f77src/ecosys_core/redist.f:3503-3505`); otherwise `TKS(0)` takes the surface soil temperature and the energy difference is booked into `HEATIN` (`f77src/ecosys_core/redist.f:3517-3520`).
- `HEATSO` gains the residue energy and `HEATIN` its latent heat `HTHAWR` (`f77src/ecosys_core/redist.f:3528-3530`).

## Snowpack

The snowpack has `JS=5` layers (`f77src/ecosys_core/parameters.h:2`), each holding snow water equivalent `VOLSSL`, liquid water `VOLWSL` and ice `VOLISL`. Net fluxes are summed only for layers whose heat capacity `VHCPW` exceeds the minimum `VHCPWX=2.095E-04*AREA` (`f77src/ecosys_core/redist.f:1982`, `f77src/ecosys_core/starts.f:604`): inflow from the layer above minus outflow to the layer below, and for the lowest layer minus the water and heat delivered to the residue and to the soil micropores and macropores, `FLSWR`, `FLSW`, `FLSWH`, `HFLSWR`, `HFLSW` (`f77src/ecosys_core/redist.f:1987-1997`, `f77src/ecosys_core/redist.f:2136-2142`). When the pack is empty, snowfall still enters layer 1 (`f77src/ecosys_core/redist.f:2320-2325`).

| Step | Equation or rule | Citation |
|---|---|---|
| Mass | `VOLSSL+=TFLWS-XWFLXS`; `VOLWSL+=TFLWW+XWFLXS+XWFLXI`; `VOLISL+=TFLWI-XWFLXI/DENSI`, where `XWFLXS`, `XWFLXI` are the hourly snow and ice melt from `WATSUB` (`f77src/ecosys_core/watsub.f:1783`) | `f77src/ecosys_core/redist.f:3214-3218` |
| New-snow density (layer 1, when snow falls) | `DENSF=0.05+1.7E-03*(TCASF+15)**1.5` with air temperature `TCASF` clamped to -15 to 2 C; the layer density becomes the mass-weighted mix of new and old snow | `f77src/ecosys_core/redist.f:3233-3241` |
| Overburden | `VOLSWI` is the water-equivalent mass above the middle of each layer | `f77src/ecosys_core/redist.f:3227-3246` |
| Compaction | `DDENS1=DENSS*1.0E-05*EXP(0.04*TCW)` when `DENSS<0.25`, else 0; `CVISC=0.25*EXP(-0.08*TCW+23*DENSS)`; `DDENS2=DENSS*VOLSWI/(AREA*CVISC)`; `DENSS+=DDENS1+DDENS2` (comment: "temperature, compression effect on snow density") | `f77src/ecosys_core/redist.f:3250`, `f77src/ecosys_core/redist.f:3264-3271` |
| Volume and depth | `VOLSL=VOLSSL/DENSS+VOLWSL+VOLISL`; `DLYRS=VOLSL/AREA`; `CDPTHS` cumulative | `f77src/ecosys_core/redist.f:3274-3278` |
| Heat | `VHCPW=2.095*VOLSSL+4.19*VOLWSL+1.9274*VOLISL`; `TKW=(VHCPW_old*TKW_old+THFLWW+XTHAWW)/VHCPW` when the old and new capacities are both large enough, else air temperature (layer 1) or the layer above, with the energy change booked into `HEATIN` | `f77src/ecosys_core/redist.f:3279-3297` |
| Empty layer | a layer below the threshold `ZEROS2` is zeroed | `f77src/ecosys_core/redist.f:3319-3332` |
| Totals | `VOLSS`, `VOLWS`, `VOLIS`, `VOLS`, snow depth `DPTHS` | `f77src/ecosys_core/redist.f:3298-3302` |
| Drift | net drift `TQS`, `TQW`, `TQI`, `THQS` enters layer 1 and its temperature is recomputed | `f77src/ecosys_core/redist.f:3410-3421` |
| Melt-out | when `0<VHCPW(1)<=VHCPWX` and air temperature is above 273.15 K, layer 1 is emptied into the soil surface layer `NUM`: its water into `VOLW(NUM)`, its ice and snow into `VOLI(NUM)` (snow as `FLWS/DENSI`), its heat `HFLWS` into `TKS(NUM)`; all snow densities reset to the minimum `DENS0` | `f77src/ecosys_core/redist.f:3430-3460` |

### Snow re-layering

When layer 1 holds snow (`f77src/ecosys_core/redist.f:5444`), each layer `L=1..JS-1` is pushed toward its target volume `VOLSI`, set at initialization to `DLYRSI*DH*DV` (`f77src/ecosys_core/starts.f:587`). The boundary moves by `DDLYXS=(VOLSI-VOLSSL/DENSS-VOLWSL-VOLISL)/AREA`, limited by the thickness of the layer below (`f77src/ecosys_core/redist.f:5448-5468`), and a fraction `FX` of the source layer (`L+1` when the layer must grow, `L` when it must shrink) is moved with its snow, water, ice, energy and solutes (`f77src/ecosys_core/redist.f:5477-5652`). Moved snow takes the receiving layer's density, `VOLSL(L1)=VOLSSL(L1)/DENSS(L1)+...` (`f77src/ecosys_core/redist.f:5517-5518`), so re-layering can change total snow depth without any mass change.

## Temperature clamps added in 2022

Commit `763c196` (2022-07-10, "soil temperature overshoot bug fix", `git blame` on these lines) added three guards that discard a computed temperature when it differs by more than 2.5 percent (in K) from the old value:

| Where | Rule | Citation |
|---|---|---|
| Soil surface layer after snowmelt-out | if `abs(TKS(NUM)/TKSX-1)>0.025`, keep the old `TKSX` | `f77src/ecosys_core/redist.f:3462-3464` |
| Surface residue | if `VHCP(0)` or `TKS(0)` changed by more than 2.5 percent, set `TKS(0)=TKS(NUM)` | `f77src/ecosys_core/redist.f:3506-3509` |
| Soil layer 1 (the literal index 1, not `NU`) | if `abs(TKS/TKS10-1)>0.025`, keep the old value | `f77src/ecosys_core/redist.f:4487-4489` |

Unlike the low-heat-capacity resets above, none of the three books the discarded energy into `HEATIN`, so whenever one fires the daily thermal balance in `EXEC` (`mass_balance_accounting.md`) carries the error. At 273 K a 2.5 percent change is about 6.8 K in one hour.

## Diagnostics written for output

At the end of each cell, `THETWZ` and `THETIZ` are recomputed: for the residue, free water and ice depth above the retention capacity `VOLWRX`, per unit area (`f77src/ecosys_core/redist.f:9281-9284`); for soil layers `NUI..NL`, water and ice content of the layer volume including macropores, `(VOLW+min(VOLAH,VOLWH))/VOLTX` (`f77src/ecosys_core/redist.f:9289-9295`). The ice term for the residue subtracts the water retention capacity from ice (`f77src/ecosys_core/redist.f:9283`).

## Hard-coded constants

| Name | Value | file:line | What it controls |
|---|---|---|---|
| `THETCX(0:1)` | 8.0E-06, 8.0E-06 | `f77src/ecosys_core/redist.f:189` | water volume (m3) carried per g C of woody and non-woody litterfall |
| water heat capacity | 4.19 | `f77src/ecosys_core/redist.f:4460` | MJ m-3 K-1 for liquid water |
| ice heat capacity | 1.9274 | `f77src/ecosys_core/redist.f:4461` | MJ m-3 K-1 for ice |
| snow heat capacity | 2.095 | `f77src/ecosys_core/redist.f:3282` | MJ m-3 K-1 per unit snow water equivalent |
| residue organic heat capacity | 2.496E-06 | `f77src/ecosys_core/redist.f:3501` | MJ K-1 per g C in the residue |
| `DENSI` | 0.92 (`0.92-THETPI`, `THETPI=0`) | `f77src/ecosys_core/starts.f:94-95` | ice density relative to water |
| `DENSF` coefficients | 0.05, 1.7E-03, 1.5; clamp -15 to 2 C | `f77src/ecosys_core/redist.f:3235-3236` | density of fresh snow |
| compaction | 0.25 (threshold), 1.0E-05, 0.04; 0.25, -0.08, 23.0 | `f77src/ecosys_core/redist.f:3264-3270` | snow densification by temperature and overburden |
| temperature clamp | 0.025 | `f77src/ecosys_core/redist.f:3462`, `f77src/ecosys_core/redist.f:3506-3507`, `f77src/ecosys_core/redist.f:4487` | relative temperature change above which a new value is discarded |
| `VOLWX` relaxation | 0.01 | `f77src/ecosys_core/redist.f:4439` | hourly relaxation of `VOLWX` toward `VOLW` |
| `VHCPWX`, `VHCPRX`, `VHCPNX` | 2.095E-04, 4.19E-05, 4.19E-03 times `AREA` | `f77src/ecosys_core/starts.f:604-606` | minimum heat capacities below which snow, residue and soil temperatures are not solved |
