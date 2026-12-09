**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The layer class hierarchy, what each layer type carries, how the ground column is stored (linked list, first/last pointers, horizon objects, fronts), and how the column is first built from parameters or from restart data.
**Last verified:** 2026-11-19

# Layer classes and the ground column

## The class hierarchy

```
Layer                       include/Layer.h:18      abstract (five pure virtual methods, include/Layer.h:107-111)
├── SnowLayer               include/SnowLayer.h:14
├── ParentLayer             include/ParentLayer.h:13   rock
└── SoilLayer               include/SoilLayer.h:13
    ├── MossLayer           include/MossLayer.h:11
    ├── OrganicLayer        include/OrganicLayer.h:13  fibric (type 1) or humic (type 2)
    └── MineralLayer        include/MineralLayer.h:6
```

A layer's kind is recorded twice: as an enumeration value `tkey` of `Layer::TYPEKEY`, whose values are `I_SNOW, I_MOSS, I_FIB, I_HUM, I_MINE, I_ROCK, I_UNKNOWN` (include/Layer.h:24), and as eight boolean flags `isSnow, isSoil, isRock, isMoss, isMineral, isOrganic, isFibric, isHumic` (include/Layer.h:32-39). `Ground.cpp` tests the flags, not `tkey`; `tkey` is copied out by `get_variable_bylayer` (include/Ground.ipp:35).

| Class | `tkey` | Flags set true | Where set |
|---|---|---|---|
| `SnowLayer` | `I_SNOW` | `isSnow` | src/SnowLayer.cpp:11-12 |
| `MossLayer` | `I_MOSS` | `isSoil` (from `SoilLayer`, src/SoilLayer.cpp:11), `isMoss` | src/MossLayer.cpp:11-16 |
| `OrganicLayer`, type 1 | `I_FIB` | `isSoil`, `isOrganic`, `isFibric` | src/OrganicLayer.cpp:13, 19-20 |
| `OrganicLayer`, type 2 | `I_HUM` | `isSoil`, `isOrganic`, `isHumic` | src/OrganicLayer.cpp:13, 34-35 |
| `MineralLayer` | `I_MINE` | `isSoil`, `isMineral` | src/MineralLayer.cpp:14, 20 |
| `ParentLayer` | `I_ROCK` | `isRock` | src/ParentLayer.cpp:11-12 |

A moss layer is a soil layer but not an organic layer: its constructor sets `isOrganic = false` (src/MossLayer.cpp:13). Code that must treat moss and organic layers alike therefore tests both, as in `currl->isOrganic || currl->isMoss` (src/Ground.cpp:2041).

## What every layer carries (`Layer`)

The base class holds the list pointers `nextl` and `prevl` (include/Layer.h:26-27) and the following state. Units are those of the comment at the cited line; where the comment gives none, none is stated here.

| Member | Meaning in the source | Line |
|---|---|---|
| `indl` | Layer index, starting from 1 | include/Layer.h:41 |
| `solind` | Soil layer index, starting from 1 | include/Layer.h:42 |
| `age` | Age of the layer (year) | include/Layer.h:43 |
| `dz` | Thickness (m) | include/Layer.h:44 |
| `z` | Distance to the ground surface | include/Layer.h:45-47 |
| `rho` | Density (kg m$^{-3}$) | include/Layer.h:49 |
| `bulkden` | Bulk density, "the kg solid/ volume of whole layer" | include/Layer.h:50 |
| `poro` | Porosity | include/Layer.h:51 |
| `tcmin`, `tcdry`, `tcsolid`, `tcsatfrz`, `tcsatunf` | Thermal conductivities: minimum, dry, solid (W/mK for dry and solid), saturated frozen, saturated unfrozen | include/Layer.h:53-57 |
| `vhcsolid` | Solid volumetric heat capacity | include/Layer.h:58 |
| `albdryvis`, `albdrynir`, `albsatvis`, `albsatnir` | Visible and near-infrared albedo, dry and saturated | include/Layer.h:60-63 |
| `minliq`, `maxliq`, `maxice` | Minimum and maximum liquid water content, maximum ice content | include/Layer.h:65-67 |
| `psisat`, `hksat`, `bsw` | Saturated matric potential, `hksat` (commented identically as "saturated matric potential"; the layer constructors treat it as a conductivity in mm/s, src/MossLayer.cpp:36), Clapp and Hornberger constant | include/Layer.h:69-71 |
| `frozen` | Thermal state: 0 partially frozen, 1 frozen, -1 unfrozen | include/Layer.h:74 |
| `frozenfrac` | Frozen fraction, 0 to 1 | include/Layer.h:75 |
| `tem` | Temperature (degrees C) | include/Layer.h:76 |
| `tcond`, `pce_t`, `pce_f` | Thermal conductivity; phase-change energy for thawing and for freezing | include/Layer.h:77-79 |
| `liq`, `ice` | Liquid water and ice (kg/m2) | include/Layer.h:82-83 |
| `hcond` | Hydraulic conductivity | include/Layer.h:84 |
| `rawc`, `soma`, `sompr`, `somcr` | Soil carbon pools (gC/m$^2$) | include/Layer.h:86-90 |
| `orgn`, `avln` | Organic and available nitrogen (no unit comment) | include/Layer.h:92-93 |
| `cfrac` | Carbon fraction of soil organic matter mass, commented "not used" | include/Layer.h:96 |

The `Layer` constructor sets the flags false, `tkey` to `I_UNKNOWN`, `age` to 0 and almost every other member to the missing value (src/Layer.cpp:11-61), which is -9999 (include/errorcode.h:22, 24). It does not initialize `minliq`, `orgn` or `avln` (they are absent from src/Layer.cpp:9-62).

The sign of `z` differs between the comment and the code. The comment says "+ means below surface, for soil layer; - means above surface, for snow layer" (include/Layer.h:46-47). The code that sets snow `z` gives a positive height: `curr->z = oldz + curr->dz` (src/Ground.cpp:900), and `Stefan.cpp` notes "snow layer z is distance ABOVE ground surface" and adds it (src/Stefan.cpp:677). So in the code snow `z` is a positive distance above the soil surface, measured to the top of the snow layer.

Methods of `Layer` (src/Layer.cpp):

- `advanceOneDay` adds 1/365 to `age` (src/Layer.cpp:68-70).
- `getHeatCapacity` selects the unfrozen, frozen or mixed volumetric heat capacity by `frozen` for soil, and the frozen one for snow and rock (src/Layer.cpp:72-90).
- `getThermalConductivity` selects frozen conductivity when `frozen==1`, otherwise unfrozen, and stores it in `tcond` (src/Layer.cpp:92-107).
- `getVolIce` is $\theta_{ice} = ice / (\rho_{ice}\,dz)$ and `getVolLiq` is $\theta_{liq} = liq / (\rho_{liq}\,dz)$, each capped at `poro` for non-snow layers and floored at 0 for snow; both return 0 when `dz` is 0 (src/Layer.cpp:131-170). The densities are `DENICE = 917` and `DENLIQ = 1000` kg/m3 (include/physicalconst.h:6-7).
- `getVolWater` is $\min(poro,\ \theta_{ice}+\theta_{liq})$ (src/Layer.cpp:109-113).

## Soil layers (`SoilLayer`)

`SoilLayer` adds no data members; it sets `isSoil` (src/SoilLayer.cpp:11) and implements the thermal and hydraulic property methods.

`derivePhysicalProperty` (src/SoilLayer.cpp:125-135) is the routine `Ground.cpp` calls every time a layer's thickness or porosity changes. It sets:

$$minliq = 0.05\,poro\,\rho_{liq}\,dz,\qquad maxliq = poro\,\rho_{liq}\,dz,\qquad maxice = poro\,\rho_{ice}\,dz$$

(src/SoilLayer.cpp:127-129) and the saturated and dry conductivities as geometric means of the solid conductivity and that of the pore filling:

$$tcsat_{unf} = tc_{solid}^{\,1-poro}\,TCLIQ^{\,poro},\quad tcsat_{frz} = tc_{solid}^{\,1-poro}\,TCICE^{\,poro},\quad tc_{dry} = tc_{solid}^{\,1-poro}\,TCAIR^{\,poro}$$

(src/SoilLayer.cpp:131-133), with `tcmin = tcdry` (src/SoilLayer.cpp:134).

Other methods: the three volumetric heat capacities (src/SoilLayer.cpp:18-32), frozen and unfrozen thermal conductivity as a saturation-weighted mix of saturated and dry values (src/SoilLayer.cpp:35-73), matric potential (src/SoilLayer.cpp:75-98) and the two albedos (src/SoilLayer.cpp:101-121). `getHydraulicCond` is declared (include/SoilLayer.h:31) but has no definition in `src/SoilLayer.cpp`.

### Moss layer

`MossLayer(pdz, mosstype, chtlu)` (src/MossLayer.cpp:9) takes porosity, bulk density, solid thermal conductivity and saturated hydraulic conductivity from the parameter lookup members `poro_moss`, `bulkden_moss`, `tcsolid_moss`, `hksat_moss` (src/MossLayer.cpp:21-22, 29, 36). Those four are not parameters of `cmt_dimground.txt`. It hard-codes the albedos (src/MossLayer.cpp:24-27), `vhcsolid = 2.5e6` J/m3K (src/MossLayer.cpp:30) and `cfrac = 39.8` (src/MossLayer.cpp:51).

The moss type changes exactly one property, the saturated matric potential `psisat`: -10 mm for type 1, -120 mm for type 2, -50 mm otherwise; `hksat` and `bsw = 1.01` are the same in all three branches (src/MossLayer.cpp:35-47). The header names the types as 1 sphagnum, 2 feathermoss, 3 other including lichen (include/MossLayer.h:16).

### Organic layer

`OrganicLayer(pdz, type, chtlu)` (src/OrganicLayer.cpp:9) builds a fibric layer for `type==1` and a humic layer for `type==2`.

| Property | Fibric (type 1) | Humic (type 2) | Lines |
|---|---|---|---|
| `poro` | `chtlu->poro_f` | `chtlu->poro_h` | src/OrganicLayer.cpp:21, 36 |
| `bulkden` | `chtlu->bulkden_f` | `chtlu->bulkden_h` | src/OrganicLayer.cpp:22, 37 |
| `tcsolid` | `chtlu->tcsolid_f` | `chtlu->tcsolid_h` | src/OrganicLayer.cpp:27, 42 |
| `hksat` | `chtlu->hksat_f` | `chtlu->hksat_h` | src/OrganicLayer.cpp:29, 45 |
| `bsw` | 2.7 | 8 | src/OrganicLayer.cpp:30, 44 |
| `psisat` | -10.0 | -12 | src/OrganicLayer.cpp:31, 46 |
| `vhcsolid` | 2.5e6 | 2.5e6 | src/OrganicLayer.cpp:28, 43 |
| `cfrac` | 44.2 | 35.2 | src/OrganicLayer.cpp:32, 47 |

If `type` is neither 1 nor 2 the constructor leaves the layer with `isOrganic` true and neither `isFibric` nor `isHumic` set, and still calls `derivePhysicalProperty` (src/OrganicLayer.cpp:13-15, 50). Every construction in `Ground.cpp` passes 1 or 2.

`humify(chtlu)` converts a fibric layer in place into a humic one: it sets `tkey = I_HUM`, flips the two flags and assigns the humic property set (src/OrganicLayer.cpp:57-74). It does not touch thickness, water or carbon. Its only caller is the post-fire adjustment (src/Ground.cpp:1752).

### Mineral layer

`MineralLayer(pdz, psand, psilt, pclay)` (src/MineralLayer.cpp:9) stores the three texture percentages and calls `updateProperty5Lookup`, which computes the properties from percent sand and percent clay; the source comment attributes the equations to "CLM4.5, Oleson 2013" (src/MineralLayer.cpp:43). With $S$ = `pctsand` and $Cl$ = `pctclay`:

$$poro = 0.489 - 0.00126\,S$$ (src/MineralLayer.cpp:45)

$$tc_{solid} = \frac{8.8\,S + 2.92\,Cl}{S + Cl}$$ (src/MineralLayer.cpp:47-48)

$$hksat = 0.0070556 \times 10^{-0.884 + 0.0153\,S}$$ (src/MineralLayer.cpp:50)

$$psisat = -10 \times 10^{1.88 - 0.0131\,S}$$ (src/MineralLayer.cpp:52)

$$bsw = 2.91 + 0.159\,Cl$$ (src/MineralLayer.cpp:54)

$$bulkden = 2700\,(1 - poro)$$ (src/MineralLayer.cpp:56)

$$tc_{dry} = \frac{0.135\,bulkden + 64.7}{2700 - 0.947\,bulkden}$$ (src/MineralLayer.cpp:58)

$$vhc_{solid} = \frac{2.128\,S + 2.385\,Cl}{S + Cl} \times 10^{6}$$ (src/MineralLayer.cpp:64-65)

The routine then calls `derivePhysicalProperty` (src/MineralLayer.cpp:81), which recomputes `tcdry` as $tc_{solid}^{1-poro}\,TCAIR^{poro}$ (src/SoilLayer.cpp:133). The value of line 58 is therefore overwritten: the dry conductivity a mineral layer ends up with is the `SoilLayer` one. Percent silt is stored but enters no equation of this file. The two `getDryThermCond` overloads (src/MineralLayer.cpp:86, 93) have no caller in `src/` or `include/`.

## Rock layer (`ParentLayer`)

`ParentLayer(thick)` sets `dz` and calls `updateProperty` (src/ParentLayer.cpp:9-16), which sets `poro = 0`, `tcsolid = 2`, both saturated conductivities equal to `tcsolid`, and `vhcsolid = 2700000` (src/ParentLayer.cpp:22-28). All three heat-capacity methods return `vhcsolid` and both conductivity methods return `tcsolid` (src/ParentLayer.cpp:37-59). `ParentLayer` redeclares `tcsolid`, `vhcsolid`, `tcsatfrz` and `tcsatunf` as its own members (include/ParentLayer.h:19-22), which hide the `Layer` members of the same names.

## Snow layer (`SnowLayer`)

Described in full on [snow_layers_and_fronts.md](snow_layers_and_fronts.md). In brief: the constructor sets `frozen = 1` and the carbon pools to missing (src/SnowLayer.cpp:9-22).

## How the column is stored

### The linked list

`DoubleLinkedList` holds two pointers, `toplayer` and `botlayer` (include/DoubleLinkedList.h:18-20), both `NULL` after construction (src/DoubleLinkedList.cpp:12-15). The top of the list is the top of the column: `toplayer` "could be snow layer, moss layer, peat layer, or mineral layer" (include/DoubleLinkedList.h:16-17). `nextl` points downward, `prevl` upward.

| Operation | Line | Behaviour |
|---|---|---|
| `insertFront(l)` | src/DoubleLinkedList.cpp:28 | Makes `l` the new top; on an empty list `l` becomes both top and bottom. |
| `insertBack(l)` | src/DoubleLinkedList.cpp:18 | Appends at the bottom. No caller in `src/Ground.cpp`. |
| `insertBefore(l, curl)` | src/DoubleLinkedList.cpp:41 | Inserts `l` above `curl`; updates `toplayer` if `curl` was the top. |
| `insertAfter(l, curl)` | src/DoubleLinkedList.cpp:56 | Inserts `l` below `curl`; updates `botlayer` if `curl` was the bottom. |
| `removeFront()` | src/DoubleLinkedList.cpp:72 | `removeLayer(toplayer)`. |
| `removeLayer(curl)` | src/DoubleLinkedList.cpp:110 | Unlinks and deletes `curl`. |
| `removeBack`, `removeBefore`, `removeAfter` | src/DoubleLinkedList.cpp:78, 84, 98 | No caller in `src/Ground.cpp`. |

`removeLayer` cannot delete the last remaining layer: when `curl` is the top it deletes only if `toplayer->nextl != NULL`, and when it is the bottom only if `botlayer->prevl != NULL` (src/DoubleLinkedList.cpp:114-125). This is why `cleanAllLayers`, which walks from the top removing each layer (src/Ground.cpp:2377-2386), leaves one layer behind, as the comment in the restart routine records: "This cleaning up will keep the bottom layer of the profile" (src/Ground.cpp:435-437).

### Order of horizons

From top to bottom the column is snow, moss, fibric organic, humic organic, mineral, rock. The order is not enforced by a check; it results from the construction order (below) and is relied on by the search routines, for example the moss search stops at the first non-moss soil layer with the comment "So, 'moss' layer always stay on the top soil" (src/Ground.cpp:659-661).

### First and last pointers

`Ground` keeps a pair of pointers per horizon (include/Ground.h:73-83) and one pair for fronts (include/Ground.h:98-99).

| Pointers | Meaning | Set by |
|---|---|---|
| `fstsoill`, `lstsoill` | First and last layer with `isSoil`; snow and rock excluded | `setFstLstSoilLayer` (src/Ground.cpp:588-612) |
| `fstmossl`, `lstmossl` | First and last moss layer | `setFstLstMossLayers` (src/Ground.cpp:642-665) |
| `fstshlwl`, `lstshlwl` | First and last fibric layer | `setFstLstShlwLayers` (src/Ground.cpp:667-693) |
| `fstdeepl`, `lstdeepl` | First and last humic layer | `setFstLstDeepLayers` (src/Ground.cpp:695-720) |
| `fstminel`, `lstminel` | First and last mineral layer | `setFstLstMineLayers` (src/Ground.cpp:616-640) |
| `fstfntl`, `lstfntl` | First and last soil layer with `frozen == 0` | `setFstLstFrontLayers` (src/Ground.cpp:722-752) |

Two details of these routines:

- `setFstLstMineLayers` resets `fstminel` to `NULL` twice and never resets `lstminel` (src/Ground.cpp:617-618). `lstminel` is still assigned by the search that follows whenever a mineral layer exists (src/Ground.cpp:632-636).
- `setFstLstShlwLayers` also stores the thickness of the last fibric layer in `organic.lstshlwdz` (src/Ground.cpp:682). The deep-horizon division scheme reads that value (src/Organic.cpp:87-88).

### Indices and depths

`resortGroundLayers` (src/Ground.cpp:577-586) is the single re-indexing entry point. It calls, in this order, `setFstLstSoilLayer` (commented "This must be called at first"), `updateLayerIndex`, `updateLayerZ`, then the mineral, moss, shallow, deep and front pointer routines.

`updateLayerIndex` numbers every layer from the top, starting at 1, in `indl`, and numbers the soil layers from 1 in `solind` (src/Ground.cpp:754-770). Snow layers are counted in `indl`, so the `indl` of a soil layer changes whenever a snow layer appears or disappears; `solind` does not.

`updateLayerZ` sets `z = 0` for the first soil layer and, for each layer below, $z_i = z_{i-1} + dz_{i-1}$, continuing through the rock layers because the loop runs to the end of the list (src/Ground.cpp:776-786). So `z` is the depth of the top of a layer below the soil surface. A second loop is written to walk upward from `fstsoill` setting snow depths, but it starts at `fstsoill`, which is not snow, so it breaks on its first iteration (src/Ground.cpp:789-799). Snow `z` is set by `updateSnowHorizon` instead (src/Ground.cpp:900).

### Horizon summary objects

`Ground` holds one summary object per horizon (include/Ground.h:61-65). They hold counts and thickness arrays, not layers.

| Object | Members | Defined |
|---|---|---|
| `Snow snow` | `age` (years), `numl`, `thick` (m), `dense` (kg/m3), `swe` (kg/m2), `extramass` (kg/m2), `coverage`, `dz[MAX_SNW_LAY]`, `maxdz[]`, `mindz[]` | include/Snow.h:14-26 |
| `Moss moss` | `num`, `type`, `thick` (m), `dz[MAX_MOS_LAY]` | include/Moss.h:11-17 |
| `Organic organic` | `shlwnum`, `shlwthick`, `shlwc`, `deepnum`, `deepthick`, `deepc`, `shlwdz[MAX_SLW_LAY]`, `deepdz[MAX_DEP_LAY]`, `shlwchanged`, `lstshlwdz` | include/Organic.h:16-30 |
| `MineralInfo mineralinfo` | `num`, `thick` (m), `dz[MAX_MIN_LAY]` (m), `sand[]`, `silt[]`, `clay[]` | include/MineralInfo.h:21-28 |
| `SoilParent soilparent` | `num`, `thick` (m), `dz[MAX_ROC_LAY]`, `type[]` (commented "not used currently") | include/SoilParent.h:10-17 |

`updateSoilHorizons` (src/Ground.cpp:803-887) rebuilds the moss, organic and mineral summaries from the list: it zeroes the counts and thicknesses, fills the `dz` arrays with the missing value, then walks from `toplayer` accumulating per horizon and stops at the first rock layer (src/Ground.cpp:881-882). For fibric layers it also sums `rawc` into `organic.shlwc` (src/Ground.cpp:852), that is, raw carbon only and not the three other pools. It does not reset or accumulate `organic.deepc`; `organic.shlwc` and `organic.deepc` are otherwise assigned from the biogeochemistry data in `Soil_Bgc` (src/Soil_Bgc.cpp:72-73).

`retrieveSoilDimension` (src/Ground.cpp:1926-2011) copies the structure into a `soistate_dim` struct for the rest of the model: per soil layer the age, `dz`, `z`, porosity and a type code 0 moss, 1 fibric, 2 humic, 3 mineral (src/Ground.cpp:1961-1976), plus counts and thicknesses per horizon. Mineral thickness is split into three zones by mineral layer index using `MINEZONE = {2, 6, 14}`: indices 0 to 2 go to `mineathick`, 3 to 6 to `minebthick`, 7 to 14 to `minecthick` (src/Ground.cpp:1979-1989, include/layerconst.h:15). With the default thicknesses these zones are 0 to 0.3 m, 0.3 to 1.0 m and below 1.0 m, as the comment at include/layerconst.h:17 says. `soistate_dim` has a `mosstype` member (include/states.h:165) that `retrieveSoilDimension` does not assign.

### Fronts and thermal state

The column also carries the positions of the freezing and thawing fronts: two deques `frontsz` and `frontstype`, two fixed arrays `frntz` and `frnttype` mirroring them, the whole-column state `ststate`, and the drainage layer `drainl` with `draindepth` (include/Ground.h:86-110). They are documented on [snow_layers_and_fronts.md](snow_layers_and_fronts.md).

## Building the column from parameters

The sequence in `Cohort::initialize_state_parameters` is `initParameter`, then `initDimension`, then `initLayerStructure` (src/Cohort.cpp:255, 261, 285).

1. `initParameter` copies dimension parameters into `snowdimpar` and `soildimpar` (src/Ground.cpp:267-282). See [ground_parameters.md](ground_parameters.md).
2. `initDimension` sets `snow.thick`, `snow.dense`, `moss.thick`, `moss.type`, `organic.shlwthick` and `organic.deepthick` from the lookup, and `soilparent.thick = 50.0` m (src/Ground.cpp:286-294).
3. `initLayerStructure` (src/Ground.cpp:329-348) calls `cleanAllLayers`, sets `rocklayercreated = false`, and therefore always takes the `initRockLayers` branch; the `cleanSnowSoilLayers` branch at src/Ground.cpp:336-337 cannot be reached. It then calls `initSnowSoilLayers`, `resortGroundLayers`, `retrieveSnowDimension` and `retrieveSoilDimension`.

Every layer is added with `insertFront`, so the column is assembled from the bottom up.

**Rock.** `SoilParent::updateThicknesses(50.0)` takes the `ROCKTHICK` values 2, 4, 8, 16, 20 in turn and stops when the running total exceeds the requested thickness, trimming the last layer (src/SoilParent.cpp:9-24). The total of the five values is exactly 50, which is not greater than 50, so nothing is trimmed and five rock layers are created (src/Ground.cpp:353-356).

**Mineral.** One `MineralLayer` per entry of `mineralinfo`, with that entry's thickness and texture (src/Ground.cpp:364-370). `mineralinfo` comes from the `MineralInfo(fname, y, x)` constructor, which reads the scalars `pct_sand`, `pct_silt` and `pct_clay` for the pixel from the soil texture file and assigns the same three values to all 15 layers (src/MineralInfo.cpp:16-24), then calls `setDefaultThick(0.0)`, which sets `num = MAX_MIN_LAY` and the thicknesses to `MINETHICK` (src/MineralInfo.cpp:26, 33-40). The branch of `setDefaultThick` that truncates to a given total thickness runs only for a positive argument (src/MineralInfo.cpp:43) and the only call passes 0. So every pixel starts with 15 mineral layers totalling 4.5 m (the sum of `MINETHICK`, include/layerconst.h:14), with texture uniform in depth.

**Organic.** The initial fibric and humic horizon thicknesses are divided into layers by `organic.ShlwThickScheme` and `organic.DeepThickScheme`, shallow first "since the layers of deep are determined by the thickness of last shlw layer" (src/Ground.cpp:372-375). The layers are then inserted deep first, then shallow (src/Ground.cpp:379-387). The two schemes are tabulated on [dynamic_organic_layers.md](dynamic_organic_layers.md).

**Moss.** A moss layer is created only if `moss.thick > 0` and at least one PFT has `chtlu->vegcov > 0` (src/Ground.cpp:390-400). The comment says "if ANY of the nonvascular PFTs have vegcov", but the loop tests the cover of every PFT without testing whether it is non-vascular (src/Ground.cpp:393-398); the code does what the loop does. The thickness of the created layer is a hard-coded 0.01 m, flagged in the source as "This is wrong - FIX. Should be related to living moss C pool" (src/Ground.cpp:402-407). The initial moss thickness parameter therefore acts only as an on/off switch here.

**Snow.** If `snow.thick > 0` a single `SnowLayer` is created with only `dz` set (src/Ground.cpp:424-428).

## Building the column from restart data

`set_state_from_restartdata` (src/Ground.cpp:431-574) rebuilds everything from a `RestartData` object.

1. `cleanAllLayers`, then the layers left over are counted in `extra` (src/Ground.cpp:438-451).
2. Rock: `MAX_ROC_LAY` layers with thicknesses `rdata.DZrock[i]` (src/Ground.cpp:456-466). Then `cleanRockLayers` is called once per leftover layer (src/Ground.cpp:469-472) to remove the old bottom layer that `cleanAllLayers` could not delete.
3. The per-soil-layer arrays `TYPEsoil`, `AGEsoil`, `DZsoil`, `FROZENsoil` are copied to local arrays (src/Ground.cpp:481-486).
4. Mineral: `mineralinfo.set5Soilprofile` collects the thicknesses of the layers with type code 3 (src/MineralInfo.cpp:66-79); one `MineralLayer` per entry, using the texture already held in `mineralinfo` (src/Ground.cpp:488-500).
5. Deep organic: `assignDeepThicknesses` collects type code 2 (src/Organic.cpp:144-160); one humic layer each (src/Ground.cpp:502-509).
6. Shallow organic: `assignShlwThicknesses` collects type code 1 (src/Organic.cpp:125-141); one fibric layer each (src/Ground.cpp:511-518).
7. Moss: `moss.setThicknesses` collects the leading layers with type code 0 (src/Moss.cpp:7-21); one `MossLayer` each (src/Ground.cpp:520-527).
8. Snow: for each `rdata.DZsnow[il] > 0`, a `SnowLayer` with thickness, age and density from the restart data; `snow.coverage` is set to 1 and the horizon totals accumulated (src/Ground.cpp:530-549).
9. Fronts: the deques are cleared and refilled with every restart front whose depth is positive (src/Ground.cpp:552-567).
10. `resortGroundLayers`, `retrieveSnowDimension`, `retrieveSoilDimension` (src/Ground.cpp:570-573).

In steps 4 to 7 each new layer's `age` and `frozen` are taken from `soilage[il]` and `frozen[il]`, where `il` is the layer's index within its own horizon, not its index in the soil column (src/Ground.cpp:497-498, 506-507, 515-516, 524-525). The restart arrays `soilage` and `frozen` are indexed by soil-column position (src/Ground.cpp:481-486). For a column with one moss layer, the first fibric layer (column index 1) thus receives the age and frozen flag stored at index 0. This is what the code does; the source has no comment about it.

## Reading the column for output

`get_variable_bylayer(member, varname)` returns a `LayerVariableProfile<T>` holding, for each soil and rock layer from `fstsoill` down and up to `MAX_SOI_LAY` entries, the value of one `Layer` member with the layer's `tkey`, `dz` and `z`; `count` gives the number of valid entries (include/Ground.ipp:21-45, include/Ground.h:39-46). Because the cap is `MAX_SOI_LAY` (22) entries and rock layers are included, a column with 22 soil layers yields no rock entries.

`layer_report_string` prints the same column as text for the log, one row per layer including snow, with columns for the first and last pointers of each horizon (src/Ground.cpp:114-263). It is called only inside log statements (for example src/Cohort.cpp:881).
