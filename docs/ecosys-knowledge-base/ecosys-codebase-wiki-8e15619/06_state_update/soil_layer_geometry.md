**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Changes of soil and pond layer depths and thicknesses in `REDIST`: frost heave and thaw settlement, surface lowering or raising by erosion, subsidence or swelling from soil organic C change, pond depth and the surface layer number, and the transfer of matter between layers when a boundary moves
**Last verified:** 2026-11-27

# Soil layer geometry

After the state update, `REDIST` lets the layer boundaries move. The whole block runs only when the site-file option `IERSNG` (see `02_inputs_and_initialization/site_and_topography_files.md`; -1 no elevation change, 0 freeze-thaw only, 1 plus erosion, 2 plus soil organic C change, 3 both) is not negative: `IF(IERSNG.GE.0)` opens at `f77src/ecosys_core/redist.f:5678` and closes at `f77src/ecosys_core/redist.f:8152`. It has two passes. The first, from the bottom layer up, computes a displacement for each cause and moves the cumulative depths `CDPTH` (`f77src/ecosys_core/redist.f:5684-6014`). The second, from the top down, recomputes thicknesses and moves matter across every boundary that moved relative to the soil (`f77src/ecosys_core/redist.f:6019-8151`).

## Depth variables

| Variable | Meaning | Citation |
|---|---|---|
| `CDPTH(L)` | depth to the bottom of layer `L`; `CDPTH(NU-1)` is the top of the surface layer | `f77src/ecosys_core/redist.f:6023`, `f77src/ecosys_core/redist.f:5925-5927` |
| `CDPTHX(L)` | `CDPTH` at the start of this block | `f77src/ecosys_core/redist.f:5685` |
| `CDPTHY(L)` | `CDPTH` moved by every cause except freeze-thaw (the freeze-thaw updates of `CDPTHY` are commented out) | `f77src/ecosys_core/redist.f:5686`, `f77src/ecosys_core/redist.f:5945`, `f77src/ecosys_core/redist.f:5951` |
| `DLYR(3,L)`, `DLYRI(3,L)` | current and initial layer thickness | `f77src/ecosys_core/redist.f:6023`, `f77src/ecosys_core/redist.f:6044` |
| `DPTH`, `CDPTHZ`, `DPTHZ` | mid-layer depth; depth of a layer bottom and middle below the current soil surface | `f77src/ecosys_core/redist.f:6054-6066` |
| `DDLYX(L,NN)`, `DDLYR(L,NN)`, `IFLGL(L,NN)` | displacement accumulated from the bottom up, displacement applied to the bottom of layer `L`, and an active flag, for cause `NN` = 1 pond, 4 freeze-thaw, 5 erosion, 6 organic C; `NN` = 2 and 3 are used in pass 2 for the pond surface | `f77src/ecosys_core/redist.f:165`, `f77src/ecosys_core/redist.f:167`, `f77src/ecosys_core/redist.f:5894-5896` |
| `NU`, `NUI`, `NUM`, `NL`, `NLI` | current, initial surface layer; surface layer used by `WATSUB` (`f77src/ecosys_core/watsub.f:5079`); current and initial bottom layer | `f77src/ecosys_core/readi.f:218-222` |

## Pass 1: displacements by cause

| Cause | Displacement of one layer | How it is propagated and applied | Citation |
|---|---|---|---|
| Freeze-thaw (soil layers, any `IERSNG>=0`) | `DDLYXF=DVOLI*DENSJ/AREA`, with `DVOLI` the ice volume lost this hour (`f77src/ecosys_core/redist.f:4446-4447`) and `DENSJ=1-DENSI=0.08` (`f77src/ecosys_core/starts.f:96`) | summed from the bottom; the bottom of `NL` stays fixed; the bottom of each layer moves by the expansion of all layers below it, and the surface by the whole column: `CDPTH(LX)+=DDLYR(LX,4)`, `CDPTH(NU-1)+=DDLYR(NU-1,4)`. Freezing (`DVOLI<0`) moves boundaries up (frost heave), thaw moves them back | `f77src/ecosys_core/redist.f:5748-5782`, `f77src/ecosys_core/redist.f:5943-5958` |
| Erosion (`IERSNG` 1 or 3, net sediment `TSEDER` non-zero) | `DDLYXE=-TSEDER/(BKVLNU/VOLX(NU))`, computed once at the bottom layer and reused for every layer | every boundary and the surface move by the same amount, so thicknesses do not change but every boundary moves relative to the soil | `f77src/ecosys_core/redist.f:5814-5826`, `f77src/ecosys_core/redist.f:5962-5974` |
| Organic C change (`IERSNG` 2 or 3) | `DDLYXC=1.82E-06*DORGC/((1-FHOL)*BKDSI)/AREA`, with `DORGC=ORGCX-ORGC` the organic C lost this hour (`f77src/ecosys_core/redist.f:5084-5091`); `ORGCX` is the organic C at the start of the hour (`f77src/ecosys_core/hour1.f:1319-1349`) and the surface layer also counts the eroded organic C `DORGE` | summed from the bottom, plus the difference between initial and current thickness of the layer, `DLYRI-DLYR` (`f77src/ecosys_core/redist.f:5851-5852`); a loss moves the boundaries above it down (subsidence), a gain (litterfall, root turnover) moves them up | `f77src/ecosys_core/redist.f:5837-5871`, `f77src/ecosys_core/redist.f:5978-6008` |
| Pond (layers with zero bulk density) | `DDLYXP=DLYR-(VOLW+VOLI)/AREA`, the layer thickness not filled by water and ice, or the same against the initial thickness `DLYRI` for a pond on a pond | summed from the bottom; with flag 2 every layer above moves too; the pond surface is reset to the water and ice depth, `CDPTH(NU-1)=CDPTH(NU)-(VOLW+VOLI)/AREA` | `f77src/ecosys_core/redist.f:5690-5730`, `f77src/ecosys_core/redist.f:5900-5934` |

Two details of the formulas. The organic C term converts C to soil volume with 1.82E-06 Mg of soil per g C, the same factor used for organic bulk mass at initialization (`f77src/ecosys_core/starts.f:512`) and for the surface-layer mass `BKVLNU` (`f77src/ecosys_core/hour1.f:1076-1077`), and divides by `AREA` to get a depth. The erosion term divides the sediment mass by the surface layer's bulk density `BKVLNU/VOLX(NU)` but not by `AREA` (`f77src/ecosys_core/redist.f:5817`); `BKVLNU` is a mass in Mg (`f77src/ecosys_core/starts.f:742`), so unless `TSEDER` is already per unit area the result is a volume added to a depth. This is a units question to check against `erosion.f` (`05_salt_transport_and_erosion`); for a 1 m by 1 m cell the two coincide.

## Pass 2: thickness, surface layer and matter transfer

For `L=NU..NL-1` and `NN=1..3` (`f77src/ecosys_core/redist.f:6020-6021`):

- **`NN=1`, thickness.** `DLYR=CDPTH(L)-CDPTH(L-1)`; a pond layer may be pulled back toward its initial thickness, `DDLYRY=DLYRI-DLYR` (`f77src/ecosys_core/redist.f:6023-6053`); depths below the surface are recomputed (`f77src/ecosys_core/redist.f:6054-6066`). For a soil layer the boundary displacement relative to the soil is `DDLYRX=CDPTHY-CDPTHX` (`f77src/ecosys_core/redist.f:6067-6070`). Because `CDPTHY` ignores freeze-thaw, frost heave and thaw change thickness and depth but never move matter between layers; erosion, organic C change and pond changes do.
- **`NN=2`, pond lost to evaporation.** When the surface layer is a pond and its heat capacity falls below `VHCPNX` or `WATSUB` has already moved the surface (`NUM>NU`), `NU` jumps down to the first layer with volume and the old surface layer is given zero thickness (`f77src/ecosys_core/redist.f:6090-6116`).
- **`NN=3`, pond gained from precipitation.** When the surface has risen above its initial elevation (`CDPTH(0)>CDPTHI`) and free water on the residue `XVOLWP` exceeds the retention capacity `VOLWD` plus a minimum, `NU` and `NUM` are reset to the initial surface layer `NUI` and the excess water becomes that layer's thickness (`f77src/ecosys_core/redist.f:6120-6160`).

### Moving matter across a displaced boundary

A positive displacement (the boundary moved down) makes layer `L` the target and `L+1` the source; a negative one the reverse; for the pond-surface cases the target is `NU` and the source the old surface layer or the residue layer 0 (`f77src/ecosys_core/redist.f:6166-6212`). Two fractions are formed: `FX=DDLYRX/DLYR(L)` and `FO=DDLYRX/DLYR(L0)`, each at most 1, or the water-depth fraction `DDLYRX/DPTWI` when the source is a pond (`f77src/ecosys_core/redist.f:6178-6231`). If `FX>0` the flag `IFLGS` is set (`f77src/ecosys_core/redist.f:6236-6239`), which makes `HOUR1` recompute soil properties next hour (`f77src/ecosys_core/hour1.f:617`, reset at `f77src/ecosys_core/hour1.f:1059`).

When the source is a **pond** layer, a fraction `FX` of every state variable is moved, minerals, water, ice, heat, fertilizer, solutes, gases, salts, microbial and organic pools and the root gas and biomass pools of every plant, and the source keeps `FY=1-FX` (`f77src/ecosys_core/redist.f:6240-6987`).

When the source is a **soil** layer and both layers have thickness (`f77src/ecosys_core/redist.f:7028-7032`), each group of variables moves with its own fraction, scaled by a property of the two layers at initialization and capped:

| Group | Fraction | Cap | Citation |
|---|---|---|---|
| fertilizer bands (band width `WDNHB`, depth `DPNHB`, band volume fractions for NH4, NO3, PO4) | `FX` of layer `L`, limited by the source | none | `f77src/ecosys_core/redist.f:7036-7121` |
| sand, silt, clay, rock (`FBO`); pH mixed with `FO` | `FX*BKDSI(L1)/BKDSI(L0)` | 0.1 | `f77src/ecosys_core/redist.f:7125-7143` |
| macropore water, ice, air volume (`FHO`), when both layers have macropores | `FO*FHOLI(L1)/FHOLI(L0)` | 0.5 | `f77src/ecosys_core/redist.f:7147-7164` |
| micropore water, ice, `VOLY`, `VOLWX`, solid heat capacity and energy (`FWO`) | `FO*POROSI(L1)/POROSI(L0)` | 0.5 | `f77src/ecosys_core/redist.f:7165-7222` |
| fertilizer pools and precipitates | `FX` of layer `L`, limited by the source | none | `f77src/ecosys_core/redist.f:7226-7249`, `f77src/ecosys_core/redist.f:7536-7579` |
| micropore solutes, salts, band solutes, soil air and dissolved gases | `FWO`, as water | 0.5 | `f77src/ecosys_core/redist.f:7253-7447`, `f77src/ecosys_core/redist.f:7581-7627` |
| exchangeable cations (`FCO`) and anions (`FAO`) | `FO*CEC(L1)/CEC(L0)`, `FO*AEC(L1)/AEC(L0)` | 0.5 | `f77src/ecosys_core/redist.f:7448-7535` |
| macropore solutes, salts and gases | `FHO`, as macropore water | 0.5 | `f77src/ecosys_core/redist.f:7628-7838` |
| microbial biomass and residue, DOC, adsorbed C, organic matter (`FXO`), when both layers have volume | `FO*min(10,CORGCI(L1)/CORGCI(L0))` | 0.5 | `f77src/ecosys_core/redist.f:7842-7928` |
| roots and nodules (`FRO`) | `FO*DPTHZ(L0)/DPTHZ(L1)` | 0.5 | never executed: `GO TO 6005` jumps over it (`f77src/ecosys_core/redist.f:7932`, target `f77src/ecosys_core/redist.f:8080`) |

The jump over the root transfer was added in commit `090db4dd` (2021-03-27, `git blame`). In soil layers, then, roots, root gases and nodules stay with their layer index while soil, water and organic matter move.

### Bottom layer under erosion

With erosion on, a bottom layer thicker than initially adds a layer, `NL=min(NLI,NL+1)`, and a bottom layer thinner than `ZEROC=0.1E-03` m is merged into the one above, `NL=L` (`f77src/ecosys_core/redist.f:8129-8148`, `ZEROC` at `f77src/ecosys_core/redist.f:185`).

### Layers above the surface

When the surface has moved below the initial surface (`NU>NUI`), the vanished layers take the surface temperature (`f77src/ecosys_core/redist.f:8171-8178`).

## What a calibration needs to know

- With the sample setting `IERSNG=0` (`02_inputs_and_initialization/site_and_topography_files.md`) only frost heave and thaw move boundaries, so permafrost and seasonally frozen sites see layer thickness and depth (`DLYR`, `CDPTH`, `DPTH`) change hourly while layer contents stay put. Any comparison of a simulated layer with a fixed-depth observation should use the current `CDPTH`, not the initial one.
- With `IERSNG` 2 or 3, decomposition and litter input change the soil surface elevation and carry matter between layers each hour, so parameters that change decomposition rates (`07_soil_biology`) also change layer geometry.
- Transfer fractions are capped at 0.1 (minerals) and 0.5 (everything else) per hour, so a large displacement is followed by the matter over several hours.

## Hard-coded constants

| Name | Value | file:line | What it controls |
|---|---|---|---|
| `DENSJ` | 0.08 (`1-DENSI`) | `f77src/ecosys_core/starts.f:96` | volume expansion on freezing used for frost heave |
| organic C to soil mass | 1.82E-06 | `f77src/ecosys_core/redist.f:5839` | Mg of soil volume-equivalent per g C for subsidence |
| `ZEROC` | 0.1E-03 | `f77src/ecosys_core/redist.f:185` | minimum layer thickness (m) before a layer is merged or fully transferred |
| `FBO` cap | 0.1 | `f77src/ecosys_core/redist.f:7128` | hourly fraction of minerals moved |
| `FHO`, `FWO`, `FXO`, `FRO` caps | 0.5 | `f77src/ecosys_core/redist.f:7151`, `f77src/ecosys_core/redist.f:7168`, `f77src/ecosys_core/redist.f:7848`, `f77src/ecosys_core/redist.f:7939` | hourly fraction of macropores, water and solutes, organic matter, roots moved |
| `CORGCI` ratio cap | 10.0 | `f77src/ecosys_core/redist.f:7848` | limit on organic-C-weighted transfer |
