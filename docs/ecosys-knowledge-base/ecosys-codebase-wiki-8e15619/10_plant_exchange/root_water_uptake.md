**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `uptake.f` root water side: soil water potential and available water seen by roots, root geometry per layer, soil, radial and axial hydraulic resistances, per-layer water uptake and release, root total, osmotic and turgor potential, and how uptake reaches the soil water balance
**Last verified:** 2026-11-27

# Root water uptake (`UPTAKE`, root water side)

Root water uptake in ecosys is computed inside the canopy convergence loop: every time the loop checks the water balance, it recomputes uptake from every rooted layer for the current canopy water potential ([canopy_energy_and_water_balance.md](canopy_energy_and_water_balance.md)). The per-layer equation is Darcy-type flow between the canopy and each soil layer through soil plus root resistance in series, and the layers act in parallel. Each plant type has up to two root populations, `N=1` roots and `N=2` mycorrhizae, the second present when the plant-type flag `MY=2` (loops `DO N=1,MY`, `f77src/ecosys_core/uptake.f:354`, `f77src/ecosys_core/uptake.f:646`).

## Soil side: what the roots see

For every layer from the surface `NU` to the deepest layer `NJ` (`f77src/ecosys_core/uptake.f:128`):

| Quantity | Definition | Line |
|---|---|---|
| `PSIST1(L)` | `PSIST-0.0098*ALT`: total soil water potential with the cell's surface elevation removed | `f77src/ecosys_core/uptake.f:129` |
| `VOLWU(L)` | water available for uptake: micropore water at the last substep `VOLWM(NPH)` minus hygroscopic water `THETY*VOLY` (all of `VOLWM` where bulk density is zero) | `f77src/ecosys_core/uptake.f:130-136` |
| `VOLPU(L)` | air volume `max(0, VOLA-VOLW-VOLI)`, the room available for water released by roots (0 where bulk density is zero) | `f77src/ecosys_core/uptake.f:132`, `f77src/ecosys_core/uptake.f:135` |
| `WTRTG(L)` | root mass of all plant types and populations in the layer | `f77src/ecosys_core/uptake.f:137-143` |
| `FPQ(N,L,NZ)` | this population's share of `WTRTG` (1 if the layer has no roots) | `f77src/ecosys_core/uptake.f:282-286` |
| `CNDU(L)` | soil hydraulic conductivity for root uptake, the mean of two tabulated conductivities at the current water content, set in `HOUR1` | `f77src/ecosys_core/hour1.f:1969-1971` |

`HOUR1` defines `PSIST=min(0, PSISM+PSISO+PSISH)` with matric `PSISM`, osmotic `PSISO=-8.3143E-06*TKS*CION` and gravitational `PSISH=0.0098*(ALT-DPTH)` (`f77src/ecosys_core/hour1.f:1932-1934`), and `ALT` is the surface elevation relative to the highest cell (`f77src/ecosys_core/starts.f:432-435`). Subtracting `0.0098*ALT` therefore leaves `PSIST1=PSISM+PSISO-0.0098*DPTH`: the plant sees the potential relative to its own cell's surface, and a cell's position on the hillslope affects root uptake only through its soil water and solutes. Each plant type's water is drawn from its share `FPQ` of the layer's available water.

## Root geometry per layer

For each population and each layer from `NU` to the plant type's deepest rooted layer `NI` (`f77src/ecosys_core/uptake.f:256-257`):

- **Rooted fraction of the layer.** `FRTDPX=1` in the top layer. Below it, `FRTDPX` is the thickness of the layer between its top and the deepest primary root `RTDPZ`, less any part above the seed (seeding depth `SDPTH` minus hypocotyl height `HTCTL`), divided by the layer thickness `DLYR` (`f77src/ecosys_core/uptake.f:259-274`).
- **Effective root radius.** From root aqueous volume `RTVLW`, porosity and length: $\mathrm{RRADL}=\max\left(\mathrm{RRAD2X},\ \sqrt{\dfrac{\mathrm{RTVLW}/(1-\mathrm{PORT})}{\pi\,\mathrm{PP}\,\mathrm{RTLGP}}}\right)$ (`f77src/ecosys_core/uptake.f:290-292`), where `RTLGP` is root length per plant and `PP` the population. `RRAD2X` equals the plant-type secondary root radius `RRAD2M` (`f77src/ecosys_core/startq.f:363`).
- **Uptake path length.** Half the mean distance between roots: $\mathrm{PATH}=\max\left(1.001\,\mathrm{RRADL},\ 1/\sqrt{\pi\,(\mathrm{RTDNP}/\mathrm{FRTDPX})/\mathrm{FMPR}}\right)$ with root length density `RTDNP` and micropore fraction `FMPR` (`f77src/ecosys_core/uptake.f:293-295`).
- **Root surface term.** `RTARR=6.283*RTLGP/FRTDPX` (`f77src/ecosys_core/uptake.f:296`).
- Without roots in the layer, `RRADL=RRAD2M`, `PATH=1.001*RRADL` and `RTARR=6.283*RTLGP` (`f77src/ecosys_core/uptake.f:297-301`).

The primary and secondary root radii `RRAD1` and `RRAD2` used below come from `GROSUB`, which sets `RRAD1=max(RRAD1X, (1+PSIRT/EMODR)*RRAD1M)` and likewise for `RRAD2` (`f77src/ecosys_core/grosub.f:6140-6143`). Because `RRAD1X=RRAD1M` and `RRAD2X=RRAD2M` (the shrinkage factors are commented out, `f77src/ecosys_core/startq.f:361-364`), `PSIRT<=0` (`f77src/ecosys_core/uptake.f:849`) and `EMODR=5.0` (`f77src/ecosys_core/grosub.f:78`), both radii stay at the plant-type file values. `GROSUB` also splits root volume into gas `RTVLP=PORT*RTVL` and water `RTVLW=(1-PORT)*RTVL` (`f77src/ecosys_core/grosub.f:6138-6139`).

## Which layers take part

A population takes water from layer `L` (`ILYR=1`) only if the layer has soil volume, micropore water, root length density, conductivity `CNDU`, primary and secondary root axes and positive water content `THETW` (`f77src/ecosys_core/uptake.f:362-369`). A frozen or dry layer with no liquid water or no conductivity contributes nothing.

## Hydraulic resistances

For each rooted population and layer (`f77src/ecosys_core/uptake.f:379-414`):

**Soil.** Radial flow through a soil cylinder of radius `PATH` around a root of radius `RRADL`:

$$\mathrm{RSSX}=\frac{\ln(\mathrm{PATH}/\mathrm{RRADL})}{\mathrm{RTARR}\cdot\mathrm{PP}\cdot\mathrm{CNDU}}$$

(`f77src/ecosys_core/uptake.f:379-380`)

**Root radial.** Secondary root surface area `RTAR2=6.283*RRAD2*RTLGP*PP`, and the plant-type radial resistivity raised as the soil dries (`f77src/ecosys_core/uptake.f:391-393`):

$$\mathrm{RSRG}=\frac{\mathrm{RSRR}}{\mathrm{RTAR2}}\cdot\frac{\mathrm{VOLA}}{\mathrm{VOLWM}}$$

where `VOLA` and `VOLWM` are micropore volume and micropore water (comment `f77src/ecosys_core/uptake.f:389`). At saturation the factor is 1; at half saturation radial resistance doubles.

**Root axial, primary.** Axial resistivity `RSRA` scales with the fourth power of radius relative to `RRAD2M`, the radius at which `RSRA` is defined (comment `f77src/ecosys_core/uptake.f:398-399`). The primary path runs from the surface to the layer depth `DPTHZ` and includes a stalk path of length `HTSTZ` (`f77src/ecosys_core/uptake.f:407-411`):

$$\mathrm{FRAD1}=\left(\frac{\mathrm{RRAD1}}{\mathrm{RRAD2M}}\right)^4,\qquad \mathrm{RSR1}=\frac{\mathrm{RSRA}(N)\,\mathrm{DPTHZ}}{\mathrm{FRAD1}\cdot\mathrm{RTN1}}+\frac{\mathrm{RSRA}(1)\,\mathrm{HTSTZ}}{\mathrm{FRADW}\cdot\mathrm{RTN1}}$$

with `RTN1` the number of primary root axes in the layer, stalk length `HTSTZ=0.80*ZC` and stalk conducting area relative to a primary root `FRADW=1.0E+04*(max(0.5, 1+PSILT/EMODW))**4`, `EMODW=50` MPa (`f77src/ecosys_core/uptake.f:341-343`, `f77src/ecosys_core/uptake.f:59`). The stalk term always uses the root (`N=1`) resistivity, also for mycorrhizae, and shrinks the stalk's conductance as canopy water potential falls, by up to a factor of 16 at `PSILT<=-25` MPa.

**Root axial, secondary.** Average secondary root length `RTLGA` over `RTNL` secondary axes (`f77src/ecosys_core/uptake.f:412-414`):

$$\mathrm{FRAD2}=\left(\frac{\mathrm{RRAD2}}{\mathrm{RRAD2M}}\right)^4,\qquad \mathrm{RSR2}=\frac{\mathrm{RSRA}(N)\,\mathrm{RTLGA}}{\mathrm{FRAD2}\cdot\mathrm{RTNL}}$$

Since `RRAD2` stays at `RRAD2M`, `FRAD2=1`.

**Totals.** `RSRT=RSRG+RSR1+RSR2`, `RSRS=RSSX+RSRT`, and the plant's total conductance over all populations and layers is `CNDT=sum(1/RSRS)` (`f77src/ecosys_core/uptake.f:429-431`), used to cap the step sizes of the canopy water potential iteration (`f77src/ecosys_core/uptake.f:690-712`).

## Uptake per layer

At each water balance check (`f77src/ecosys_core/uptake.f:630-632`), with the canopy potential corrected for height, `PSILC=PSILT-PSILH` and `PSILH=-0.0098*HTSTZ` (`f77src/ecosys_core/uptake.f:342`), each rooted population and layer exchanges (`f77src/ecosys_core/uptake.f:649-654`):

$$\mathrm{UPWTR}=\max\left(\min(0,\ -\mathrm{VOLWU}\,\mathrm{FPQ}),\ \min\left(\frac{\mathrm{PSILC}-\mathrm{PSIST1}}{\mathrm{RSRS}},\ \mathrm{VOLPU}\,\mathrm{FPQ}\right)\right),\qquad \mathrm{UPWTR}\leftarrow0.1\,\mathrm{UPWTR}\ \text{if}\ \mathrm{UPWTR}>0$$

Negative values are uptake, bounded by this population's share of the available water; positive values are release of water to a layer whose potential is below the canopy's (hydraulic redistribution), bounded by its share of the air volume and then reduced to a tenth. `UPRT` is the sum over populations and layers (`f77src/ecosys_core/uptake.f:654`). The O2 status of the layer does not enter this equation or the resistances: the O2 limitation `WFR` appears only in the nutrient and gas sections of `uptake.f` ([root_nutrient_and_oxygen_uptake.md](root_nutrient_and_oxygen_uptake.md)).

## Root water potentials

After the loop, each rooted layer's root total potential is the resistance-weighted mean of soil and canopy potential (`f77src/ecosys_core/uptake.f:849-850`):

$$\mathrm{PSIRT}=\min\left(0,\ \frac{\mathrm{PSIST1}\cdot\mathrm{RSRT}+\mathrm{PSILT}\cdot\mathrm{RSSX}}{\mathrm{RSRS}}\right)$$

so roots sit close to the soil potential when soil resistance is small and close to the canopy potential when it dominates. Root osmotic and turgor potential follow the canopy form, with root dry-matter content `FDMR`, root nonstructural C, N and P and soil temperature `TKS` (`f77src/ecosys_core/uptake.f:851-859`):

$$\mathrm{PSIRO}=\frac{\mathrm{FDMR}}{0.16}\,\mathrm{OSMO}-8.3143\,T_{KS}\,\mathrm{FDMR}\,\frac{\mathrm{CCPOLT}}{\mathrm{OSWT}},\qquad \mathrm{PSIRG}=\max(0,\ \mathrm{PSIRT}-\mathrm{PSIRO})$$

Unrooted layers take `PSIRT=PSIST1` with the same osmotic and turgor terms (`f77src/ecosys_core/uptake.f:860-870`). The plant-type `OSMO` is used for both canopy and roots. `GROSUB` uses `PSIRG` for root extension and root volume (`f77src/ecosys_core/grosub.f:4917`, `f77src/ecosys_core/grosub.f:5317`, `f77src/ecosys_core/grosub.f:6136-6137`); the hourly outputs `PSI_RT_1`, `PSI_RT_2` and onward carry `PSIRT` of the roots in layers 1, 2 and onward (see `../../ecosys_output_info_8e15619.yaml`).

## From uptake to the soil water balance

`EXTRACT` sums `UPWTR` over plant types and populations into `TUPWTR(L)` (`f77src/ecosys_core/extract.f:102`). `REDIST` adds `TUPWTR` to the layer water `VOLW` at the end of the hour (`f77src/ecosys_core/redist.f:4430-4431`), and the solute transport routines use `FLWU=TUPWTR*XNPH` as the per-substep water flow into roots (`f77src/ecosys_core/trnsfr.f:666`, `f77src/ecosys_core/trnsfrs.f:1188`). Because `WATSUB` runs before `UPTAKE` in the hour (`f77src/ecosys_driver/soil.f:115`, `f77src/ecosys_driver/soil.f:132`), uptake is computed from the soil state `WATSUB` left and applied after it; see [03_soil_water_and_energy](../03_soil_water_and_energy/index.md).

## Mycorrhizae

The mycorrhizal population (`N=2`) has fixed hydraulic properties set in `STARTQ`, not read from the plant-type file: radii `RRAD1M(2)=RRAD2M(2)=5.0E-06` m, radial resistivity `RSRR(2)=1.0E+04` and axial resistivity `RSRA(2)=1.0E+12`; its porosity is copied from the roots (`f77src/ecosys_core/startq.f:334-336`, `f77src/ecosys_core/startq.f:346-347`). Its stalk term uses the root resistivity (`f77src/ecosys_core/uptake.f:410`).

## Hard-coded constants on this page

| Name | Value | Where | What it controls |
|---|---|---|---|
| `0.0098` | MPa m-1 | `f77src/ecosys_core/uptake.f:129`, `f77src/ecosys_core/uptake.f:342` | gravitational potential per metre |
| `0.80` | | `f77src/ecosys_core/uptake.f:341` | stalk length for water transport as a fraction of canopy height |
| `EMODW` | 50.0 MPa | `f77src/ecosys_core/uptake.f:59` | wood modulus of elasticity in `FRADW` |
| `1.0E+04`, `0.5`, power 4 | | `f77src/ecosys_core/uptake.f:343` | stalk conducting area relative to a primary root, and its floor |
| `1.001` | | `f77src/ecosys_core/uptake.f:293`, `f77src/ecosys_core/uptake.f:299` | minimum `PATH/RRADL` |
| `0.1` | | `f77src/ecosys_core/uptake.f:652` | reduction of water released by roots to soil |
| `EMODR` | 5.0 MPa | `f77src/ecosys_core/grosub.f:78` | root modulus in the (inactive) root shrinkage |
| mycorrhizal `RRAD1M(2)`, `RRAD2M(2)`, `RSRR(2)`, `RSRA(2)` | 5.0E-06, 5.0E-06, 1.0E+04, 1.0E+12 | `f77src/ecosys_core/startq.f:334-335`, `f77src/ecosys_core/startq.f:346-347` | mycorrhizal hydraulics |

## Plant-type parameters acting on this page

| Parameter | Record | Role here | Citation |
|---|---|---|---|
| [`RSRR`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | radial root resistivity; `RSRG` | `f77src/ecosys_core/uptake.f:392` |
| [`RSRA`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | axial root resistivity; `RSR1` including the stalk path, `RSR2` | `f77src/ecosys_core/uptake.f:408-413` |
| [`RRAD1M`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | primary root radius (constant `RRAD1`); `FRAD1` in `RSR1` | `f77src/ecosys_core/uptake.f:407`, `f77src/ecosys_core/grosub.f:6140-6141` |
| [`RRAD2M`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | secondary root radius; floor of `RRADL`, `RTAR2` in `RSRG`, reference radius of `FRAD1` and `FRAD2` | `f77src/ecosys_core/uptake.f:290`, `f77src/ecosys_core/uptake.f:391`, `f77src/ecosys_core/uptake.f:407`, `f77src/ecosys_core/uptake.f:412` |
| [`PORT`](../02_inputs_and_initialization/plant_type_file.md#record-9-roots-readqf144-146-comments-readqf137-142) | 9 | root porosity; total root volume from `RTVLW/(1-PORT)` in `RRADL` | `f77src/ecosys_core/uptake.f:290-292` |
| [`OSMO`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | root osmotic potential, hence root turgor | `f77src/ecosys_core/uptake.f:856` |
| [`MY`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 2 adds the mycorrhizal population as a parallel water path | `f77src/ecosys_core/uptake.f:354`, `f77src/ecosys_core/uptake.f:646` |

Root length, density and axis numbers (`RTLGP`, `RTDNP`, `RTN1`, `RTNL`, `RTLGA`) are state variables grown in `GROSUB`, so root growth parameters such as `RTFQ` and `PR` reach water uptake only through them; neither is read in `uptake.f`. See [09b_plant_growth_nutrients_roots_and_turnover](../09b_plant_growth_nutrients_roots_and_turnover/).
