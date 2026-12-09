**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The canopy and event part of `hour1.f` (lines 2284 to 3701): canopy layering, multilayer interception of direct and diffuse shortwave and PAR, ground albedo and absorbed radiation, canopy radiation fractions, roughness and boundary-layer resistance, canopy interception of precipitation; fertilizer, residue, manure and inhibitor events at solar noon; and the daily management work of `day.f` (tillage mixing fraction, automatic irrigation)
**Last verified:** 2026-11-27

# Canopy radiation and management events

After the soil and litter work described in [hourly_soil_state_reset.md](hourly_soil_state_reset.md), the main per-cell block of `HOUR1` prepares the canopy for the hour (`f77src/ecosys_core/hour1.f:2284-3053`), and a second per-cell block applies the management events scheduled for the day (`f77src/ecosys_core/hour1.f:3072-3675`). Because `HOUR1` runs before `UPTAKE` and `GROSUB` (`f77src/ecosys_driver/soil.f:110-138`), the absorbed radiation and PAR computed here from the previous hour's leaf area are what photosynthesis and the canopy energy balance use this hour; the photosynthesis side is documented in [../10_plant_exchange/index.md](../10_plant_exchange/index.md) and [../09a_plant_growth_phenology_and_carbon/index.md](../09a_plant_growth_phenology_and_carbon/index.md).

## Canopy layers

The combined canopy height `ZT` is the tallest plant type's height `ZC`, and the top of the canopy is `ZL(JC)=ZT+0.01` m (`f77src/ecosys_core/hour1.f:2296-2301`). The `JC=10` layers are meant to hold equal leaf-plus-stalk area `ART=(ARLFC+ARSTC)/JC`: working down from the top, a layer with more than 1.01 times `ART` has its lower boundary raised, one with less than 0.99 times `ART` has it lowered, each by at most half the adjacent layer depth per hour, and then the boundaries `ZL(1..JC-1)` take the new values (`f77src/ecosys_core/hour1.f:2303-2335`). The layer boundaries therefore relax toward equal area over several hours rather than being recomputed exactly; the layer areas `ARLFT` and the canopy total `ARLFC` are summed over plant types by `EXTRACT` in the previous hour (`f77src/ecosys_core/extract.f:57-75`, `f77src/ecosys_core/extract.f:316`).

A layer takes part in the radiation transfer only if its bottom `ZL(L-1)` is at or above both the snow depth `DPTHS` and the depth of standing water and ice on the litter `DPTH0` (`f77src/ecosys_core/hour1.f:2369-2370`, `f77src/ecosys_core/hour1.f:2527-2528`). Snow therefore removes the buried part of a short canopy from the radiation balance, which matters for Arctic shrubs and graminoids. The visible leaf-plus-stalk areas `ARLFS` (per plant type) and `ARLSS` (all types) are summed over those layers and 25 nodes (`f77src/ecosys_core/hour1.f:2364-2378`); the leaf and stalk surface areas by inclination class `TSURF`, `TSURFB` use the strict test `GT` instead of `GE` at the same boundary (`f77src/ecosys_core/hour1.f:2391-2404`).

## Radiation at the top of the canopy and the solar geometry at the ground

`RAD=RADS*SSIN+RADY*TYSIN` and `RAP=RAPS*SSIN+RAPY*TYSIN` are the total SW and PAR on a horizontal surface; when `SSIN` is not above `ZERO`, all four beam values and both totals are set to 0 (`f77src/ecosys_core/hour1.f:2406-2416`). The clumping factor of each plant type is reduced with its leaf area, `CFX=CF*(1-0.025*ARLFP/AREA(3,NU))`, where `CF` starts as the plant-type file's `CFI` (`f77src/ecosys_core/hour1.f:2426-2427`, `f77src/ecosys_core/startq.f:61`). When the sun is up, the solar azimuth is `SAZI=0.2618*(ZNOON-J)+4.7124` rad and the incidence on the sloping ground is `BETAG=GCOS*SSIN+GSIN*SCOS*COS(GAZI-SAZI)`, clipped to `[0,1]` (`f77src/ecosys_core/hour1.f:2437-2442`). `GSIN`, `GCOS` and `GAZI` come from each cell's slope and aspect in the topography file (`f77src/ecosys_core/starts.f:243`, `f77src/ecosys_core/starts.f:286-287`). In the aspect convention of `READI` (counter-clockwise from east, so 270° is south, see [../02_inputs_and_initialization/site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)), `SAZI` puts the sun due south at solar noon; the formula has no latitude term, so a southern-hemisphere site gets a noon sun to the south as well.

This is the one place in the run-control routines where the cells of a hillslope transect see different radiation: every cell has the same `SSIN`, `RADS` and `RADY` (see [weather_to_hourly_drivers.md](weather_to_hourly_drivers.md)), but `BETAG` and the sky-view terms `OMEGAG` differ with each cell's slope and aspect (`f77src/ecosys_core/starts.f:290`).

## Multilayer interception (sun up and canopy present)

| Step | What is computed | Citation |
|---|---|---|
| absorbed beam at a surface facing the sun | `RADSA=RADS*ABSR`, `RAPSA=RAPS*ABSP` for leaves, `RADWA=RADS*ABSRW`, `RAPWA=RAPS*ABSPW` for stalks with `ABSRW=ABSPW=0.9` | `f77src/ecosys_core/hour1.f:98`, `f77src/ecosys_core/hour1.f:2451-2456` |
| leaf angle classes | 4 inclination classes with sines `ZSIN=0.195, 0.556, 0.831, 0.981` and 4 azimuth classes; the leaf area in each inclination class (`SURF`) is set by `GROSUB` from the plant-type file's `CLASS(1..4)` (`f77src/ecosys_core/grosub.f:3168-3194`, `f77src/ecosys_core/grosub.f:3349`); incidence `BETA(N,M)` of the beam on each class; `IALBS` marks whether reflection from that class goes back up (1) or forward (2) | `f77src/ecosys_core/starts.f:139-149`, `f77src/ecosys_core/hour1.f:2465-2486` |
| direct flux absorbed per class | `RDNDIR=RADSA*ABS(BETA)`, `PARDIR=RAPSA*ABS(BETA)`; `PAR` in each layer starts at the direct value | `f77src/ecosys_core/hour1.f:2496-2504` |
| downward pass, layer `JC` to 1 | incoming diffuse `RADYL=RADYL*TAUY(L+1)+RAFSL(L+1)`; sunlit area `TSURFS=TSURF*CFX*TAUS(L+1)` absorbs direct, all area `TSURFY=TSURF*CFX` absorbs diffuse from the four sky zones weighted by `OMEGA`; stalks use the clumping `CFW=0.5`; the intercepted fractions `STOPSZ` (direct) and `STOPYZ` (diffuse) are rescaled if they exceed what is left | `f77src/ecosys_core/hour1.f:2526-2725` |
| scattering | forward-scattered flux to the next layer `RAFSL(L)=SUM((absorbed*TAUR+forward-reflected*ALBR+stalk*ALBRW)*YAREA)`, back-scattered `RABSL(L)` with `ALBR`, `ALBRW=0.1`; the same for PAR with `TAUP`, `ALBP`, `ALBPW=0.1` | `f77src/ecosys_core/hour1.f:2738-2756` |
| absorbed totals | `RADC(NZ)`, `RADP(NZ)` per plant type and `TRADC`, `TRAPC` for the cell; direct transmission to the layer below `TAUS(L)=1-STOPS` (cumulative from the top) and `TAU0=1-TAUS`; diffuse transmission of the layer `TAUY(L)=1-STOPY` | `f77src/ecosys_core/hour1.f:2757-2766` |
| ground | beam reaching the ground `RADS*TAUS(1)`, diffuse `RADYL*TAUY(1)+RAFSL(1)`; on the sloping surface `RASG=ABS(BETAG)*beam+SUM(ABS(OMEGAG(N))*diffuse)` and `RADG=RASG*AREA(3,NU)` | `f77src/ecosys_core/hour1.f:2785-2795` |
| ground albedo | with a snowpack (`VHCPW(1)>VHCPWX`): `ALBW=(0.80*snow+0.30*ice+0.06*water)/(snow+ice+water)` by volume, snow cover `FSNOW=MIN((DPTHS/0.07)**2,1)`, `ALBG=FSNOW*ALBW+(1-FSNOW)*ALBS`; without snow `ALBG=MIN(ALBX, ALBS+MAX(0,ALBX-THETW1))` | `f77src/ecosys_core/hour1.f:2806-2820` |
| ground absorption and reflection | `RABSL(0)=RASG*ALBG*0.25`, `TRADG=(1-ALBG)*RASG*AREA`, `TRAPG` likewise for PAR | `f77src/ecosys_core/hour1.f:2821-2824` |
| upward pass, layer 1 to `JC` | the reflected and scattered diffuse flux from below is absorbed layer by layer and added to `PAR`, `RADC`, `RADP`, `TRADC`, `TRAPC` | `f77src/ecosys_core/hour1.f:2834-2882` |
| no canopy | `RADG` from `BETAG` and `OMEGAG` directly; `RADC=RADP=0` | `f77src/ecosys_core/hour1.f:2898-2908` |
| night | `RADG=0`, `RADC=RADP=0` | `f77src/ecosys_core/hour1.f:2912-2918` |

The plant-type optical properties enter here. `READQ` divides `ALBR`, `TAUR`, `ALBP` and `TAUP` by the absorptivities `ABSR=1-ALBR-TAUR` and `ABSP=1-ALBP-TAUP` (`f77src/ecosys_core/readq.f:567-572`); `HOUR1` multiplies the absorbed flux by those rescaled values (`f77src/ecosys_core/hour1.f:2751-2756`), which turns absorbed back into the transmitted and reflected fluxes of the original fractions. A change to `ALBR` or `TAUR` in the plant-type file therefore changes both the absorbed SW of every layer and the scattered SW passed to the layers below and above.

The no-snow ground albedo cannot differ from the soil-file value: `ALBX` is set equal to `ALBS` in `STARTS` and nowhere else (`f77src/ecosys_core/starts.f:424`), so `MIN(ALBX, ALBS+MAX(0,ALBX-THETW1))` is `ALBS` for any surface water content. This albedo only shapes the scattering terms of the canopy model; the soil surface energy balance in `WATSUB` computes its own ground albedo (`f77src/ecosys_core/watsub.f:1983-1986`).

## Radiation fractions, roughness and boundary-layer resistance

| Quantity | Rule | Citation |
|---|---|---|
| fraction of radiation intercepted by each plant type | `FRADP=(1-EXP(-0.65*ARLSS/AREA))*ARLFS/ARLSS`; ground `FRADG=1-SUM(FRADP)` | `f77src/ecosys_core/hour1.f:2929-2941` |
| zero-plane displacement and roughness | with leaf-plus-stalk area index `ARLSG` and a canopy above snow and water: `ZD=ZT*MAX(0,1-2/ARLSG*(1-EXP(-0.5*ARLSG)))`, `ZE=ZT*MAX(0.05,EXP(-0.5*ARLSG)*(1-EXP(-0.5*ARLSG)))`; otherwise 0 | `f77src/ecosys_core/hour1.f:2967-2979` |
| wind reference height | `ZZ=Z0+ZT` if `IFLGW=1`, else `MAX(Z0,ZD+2)` | `f77src/ecosys_core/hour1.f:2980-2984` |
| roughness length | `ZR=MAX(0.001,ZE,ZW)` under snow, `MAX(0.001,ZE,ZS)` otherwise | `f77src/ecosys_core/hour1.f:2985-2990` |
| isothermal boundary-layer resistance | `RAB=MAX(RAM,(LOG((ZZ-ZD)/ZR))**2/(0.168*UA))` h m-1 and the Richardson number `RIB=1.27E+08*(ZZ-ZR)/(UA**2*TKA)`; for `IETYP<0`, `RAB=RAM=2.78E-03` and `RIB=0` | `f77src/ecosys_core/hour1.f:2998-3004` |

0.168 is the square of a von Karman constant of 0.41, and `RAM=2.78E-03` h m-1 is 10 s m-1 (arithmetic, not stated in the source).

## Canopy interception of precipitation, rooted layers

For each plant type the retention capacity is `VOLWCX=XVOLWC(IGTYP)*(ARLFP+ARSTP)`, with `XVOLWC=5.0E-04` m3 m-2 for `IGTYP=0` (non-vascular) and 2.5E-04 for 1 to 3; the intercepted water is `FLWC=MAX(0,MIN(PRECA*FRADP, VOLWCX-VOLWC))` (`f77src/ecosys_core/hour1.f:103-106`, `f77src/ecosys_core/hour1.f:3035-3041`). `PRECA` is rain plus irrigation (`f77src/ecosys_core/wthr.f:455`), so snowfall is not intercepted by the canopy. The uppermost rooted layer `NG`, the seeding layer bound `NIX` and the lowest layer of each root axis `NINR` are kept at or below the current surface layer `NU` (`f77src/ecosys_core/hour1.f:3048-3052`).

## Management events at solar noon (`HOUR1`, second block)

All fertilizer, amendment and inhibitor events of day `I` are applied in the hour `J=INT(ZNOON)` (`f77src/ecosys_core/hour1.f:3074`). Tillage mixing (`f77src/ecosys_core/redist.f:8185-8186`) and fire or litter removal (`f77src/ecosys_core/nitro.f:3785-3786`) use the same hour. The schedules are indexed by day of year only, so an event recurs on that day of every scene that uses the file (see [../02_inputs_and_initialization/management_files.md](../02_inputs_and_initialization/management_files.md), which also maps the fertilizer-file columns to `FERT(1..19)`, `FDPTH`, `ROWI` and `IYTYP(0..2)`).

### Mineral fertilizer

| Step | Rule | Citation |
|---|---|---|
| amounts | `FERT(1..8)`: NH4, NH3, urea, NO3, broadcast then banded; `FERT(9..11)`: broadcast and banded monocalcium phosphate, broadcast hydroxyapatite; `FERT(12..13)`: lime, gypsum; `FERT(14..19)`: plant residue and manure C, N, P | `f77src/ecosys_core/hour1.f:3081-3112` |
| layer | depth `FDPTH(I)` below the soil surface; at or above the surface with nothing banded, `LFDPTH=0` and the share `CVRDF=1-EXP(-0.8E-02*ORGC(0)/AREA(3,0))` goes to the litter, the rest `BAREF=1-CVRDF` to the surface soil layer; otherwise the layer containing the depth, `CVRDF=1` | `f77src/ecosys_core/hour1.f:3119-3135` |
| bands | a new NH4 band has width `MIN(0.025,ROWN)` and depth `MAX(0.025, depth into the layer)`, NO3 and PO4 bands 0.01 m; band volume fraction `VLNHB=MIN(0.999, width/row*depth/thickness)`; existing band and non-band contents are pooled and re-split between the new volumes | `f77src/ecosys_core/hour1.f:3144-3309` |
| moles | N amounts divided by 14, monocalcium phosphate by 62, apatite by 93, lime and gypsum by 40, times the layer area | `f77src/ecosys_core/hour1.f:3321-3333` |
| pools | broadcast and banded `ZNH4FA`, `ZNHUFA`, `ZNO3FA`, `ZNH4FB`, ...; phosphate to `PCAPM`, `PCPMB`, `PCAPH`, `PCPHB` by the band fractions; lime and gypsum to `PCACO`, `PCASO` of the surface layer; surface-applied NH3 goes wholly to the soil surface layer | `f77src/ecosys_core/hour1.f:3334-3370` |
| balance terms | `TZIN`, `TPIN`, `TIONIN`; cell annual sums `UFERTN`, `UFERTP` | `f77src/ecosys_core/hour1.f:3371-3376` |

In layers above the band layer the NH4 and NO3 band widths are 0 (`f77src/ecosys_core/hour1.f:3149-3151`, `f77src/ecosys_core/hour1.f:3191-3193`) but the PO4 band width is `MIN(0.01,ROWP)` (`f77src/ecosys_core/hour1.f:3230-3232`), so a banded phosphate application also creates a thin band volume in every layer above it.

### Plant residue and animal manure

For `OFC(1)` (plant residue) and `OFC(2)` (manure) the application layer is found from the same depth (`f77src/ecosys_core/hour1.f:3383-3394`). The C is split into protein, soluble carbohydrate, cellulose and lignin fractions `CFOSC(1..4)` by type code (`f77src/ecosys_core/hour1.f:3405-3507`):

| Code | Plant residue `IYTYP(1)` | Fractions | Manure `IYTYP(2)` | Fractions |
|---|---|---|---|---|
| 1 | maize | 0.080, 0.245, 0.613, 0.062 | ruminant | 0.036, 0.044, 0.630, 0.290 |
| 2 | wheat | 0.125, 0.171, 0.560, 0.144 | non-ruminant | 0.138, 0.401, 0.316, 0.145 |
| 3 | soybean | 0.138, 0.426, 0.316, 0.120 | grazing | 0.036, 0.044, 0.630, 0.290 |
| 4 | old straw | 0.075, 0.125, 0.550, 0.250 | other | 0.138, 0.401, 0.316, 0.145 |
| 5 | straw | 0.036, 0.044, 0.767, 0.153 | | |
| 6 | compost | 0.143, 0.015, 0.640, 0.202 | | |
| 7 | green manure | 0.202, 0.013, 0.560, 0.225 | | |
| 10 | simple substrate | 0, 1, 0, 0 | | |
| other | as old straw | 0.075, 0.125, 0.550, 0.250 | | |

The applied C, N and P are then allocated in order: microbial biomass of the seven functional groups from `OMCI`, `OMCF` (and an autotrophic share `OMCA` into complex 5), dissolved organic matter equal to 10 % of that microbial biomass, and the remainder to the four solid fractions, with N and P distributed by the default ratios `CNOFC`, `CPOFC` scaled to the amounts supplied (`f77src/ecosys_core/hour1.f:3513-3625`). A surface application also enlarges the litter volume (`f77src/ecosys_core/hour1.f:3622-3624`). The amounts enter the balance as `TORGF`, `TORGN`, `TORGP` and the cell sums `UORGF`, `UFERTN`, `UFERTP`; both the residue and the manure C are added to net biome production `TNBP` when the manure code `IYTYP(2)` is below 3 (`f77src/ecosys_core/hour1.f:3626-3634`).

### Urea-hydrolysis and nitrification inhibitors

When urea is applied, `IUTYP` becomes 0 for fertilizer code `IYTYP(0)=0`, 1 for codes 1 or 3, and 2 otherwise, and the inhibitor activity `ZNHU0=ZNHUI=1` is placed in the application layer and 0 elsewhere; codes 3 and 4 also place a nitrification inhibitor `ZNFN0=ZNFNI=1` there (`f77src/ecosys_core/hour1.f:3646-3674`). The comment's "1=no,2=yes" (`f77src/ecosys_core/hour1.f:3642`) does not describe the value 0 the code can set.

After the events, every hour, `HOUR1` stops the run if a cell's soil column holds no water or ice (see [program_flow_and_time_stepping.md](program_flow_and_time_stepping.md); `f77src/ecosys_core/hour1.f:3677-3696`).

## Daily management work in `DAY`

### Tillage mixing fraction

From the disturbance code of the day `ITILL(I)`: `CORP=MIN(1,MAX(0,ITILL/10))` for codes up to 10 and `(ITILL-10)/10` for 11 to 20, and `XCORP=1-CORP` (`f77src/ecosys_core/day.f:295-300`). `REDIST` mixes the tillage zone at solar noon when `XCORP<1` and the depth `DCORP(I)>0` (`f77src/ecosys_core/redist.f:8185-8186`). For codes 21 to 24 (litter removal, fire, drainage) neither branch assigns `CORP`, so `XCORP` is computed from whatever `CORP`, a local variable of `DAY` without `SAVE`, held from its previous assignment.

### Automatic irrigation

When the irrigation file name starts with `auto` (`DATA(6)(1:4)`) and the day lies in the window `IIRRA(1)..IIRRA(2)` (`f77src/ecosys_core/day.f:321-322`):

1. Over the layers in the zone from the soil surface to `DIRRA(1)` below it, with `FW` the fraction of each layer inside the zone, sum the target water `TFZ=SUM(FW*MIN(POROS, WP+CIRRA*(FC-WP))*VOLX)`, the wilting-point water `TWP=SUM(FW*WP*VOLX)` and the current water plus ice `TVW=SUM(FW*(VOLW+VOLI))` (`f77src/ecosys_core/day.f:323-338`).
2. Trigger when `IFLGV=0` and `TVW<TWP+FIRRA*(TFZ-TWP)`, or when `IFLGV=1` and the first plant type's minimum canopy water potential `PSILZ(1)` is below `FIRRA` (`f77src/ecosys_core/day.f:339-340`). `PSILZ` is reset at hour 1, after `DAY` has run (`f77src/ecosys_core/hour1.f:577-581`), so the trigger sees the previous day's minimum.
3. The requirement `RR=MAX(0,TFZ-TVW)` is spread evenly over hours `IIRRA(3)..IIRRA(4)` as `RRIG(J,I)`, the application depth `WDPTH(I)` is set to `DIRRA(2)`, and a line beginning `auto` is printed to standard output (`f77src/ecosys_core/day.f:341-351`).

`RR` is a volume per cell (m3), because `VOLX`, `VOLW` and `VOLI` are layer volumes (`VOLX=VOLT*FMPR`, `VOLT=AREA(3)*DLYR(3)`, `f77src/ecosys_core/hour1.f:679-680`). `WTHR` treats `RRIG` as a depth per hour and multiplies it by the cell area (`f77src/ecosys_core/wthr.f:280`, `f77src/ecosys_core/wthr.f:453`), as it must for scheduled irrigation, which `READS` stores in m h-1 (`RRH/1000`, `f77src/ecosys_core/reads.f:1022`). Automatic irrigation is therefore scaled by the cell area in m2; the two agree only for a 1 m2 cell such as the sample's. The irrigation-file fields behind `IFLGV`, `FIRRA`, `CIRRA`, `DIRRA` and `IIRRA` are listed in [../02_inputs_and_initialization/management_files.md](../02_inputs_and_initialization/management_files.md).

## Hard-coded constants in this part

| Name | Value | File:line | Controls |
|---|---|---|---|
| `ALBRW`, `ALBPW` | 0.1 | `f77src/ecosys_core/hour1.f:98` | stalk SW and PAR albedo; stalk absorptivity 0.9 |
| `CFW` | 0.5 | `f77src/ecosys_core/hour1.f:99` | stalk clumping factor |
| clumping reduction | 0.025 per unit leaf area index | `f77src/ecosys_core/hour1.f:2426-2427` | self-shading |
| leaf inclination sines | 0.195, 0.556, 0.831, 0.981 | `f77src/ecosys_core/starts.f:139-142` | the four leaf inclination classes; the share of leaf area in each is the plant-type file's `CLASS(1..4)`, applied in `GROSUB` (`f77src/ecosys_core/grosub.f:3168-3194`, `f77src/ecosys_core/grosub.f:3349`) |
| snow albedos | 0.80 snow, 0.30 ice, 0.06 water | `f77src/ecosys_core/hour1.f:2807` | ground reflection under snow |
| snow cover depth | 0.07 m | `f77src/ecosys_core/hour1.f:2809` | fractional snow cover |
| ground backscatter weight | 0.25 | `f77src/ecosys_core/hour1.f:2821-2822` | share of ground-reflected radiation per sky direction |
| radiation fraction extinction | 0.65 | `f77src/ecosys_core/hour1.f:2931` | `FRADP`, used for boundary-layer partition and interception |
| roughness constants | 0.5, 2, 0.05; 0.001 m minimum | `f77src/ecosys_core/hour1.f:2972-2975`, `f77src/ecosys_core/hour1.f:2987-2989` | zero-plane displacement and roughness |
| reference height offset | 2 m above `ZD` | `f77src/ecosys_core/hour1.f:2983` | wind profile when `IFLGW` is not 1 |
| `RAM` | 2.78E-03 h m-1 | `f77src/ecosys_core/hour1.f:101` | minimum boundary-layer resistance |
| `XVOLWC` | 5.0E-04, 2.5E-04, 2.5E-04, 2.5E-04 m3 m-2 | `f77src/ecosys_core/hour1.f:106` | canopy water retention per leaf-plus-stalk area by `IGTYP` |
| litter cover coefficient | 0.8E-02 per g C m-2 | `f77src/ecosys_core/hour1.f:3124` | share of surface fertilizer held in litter |
| band widths | 0.025 m (NH4), 0.01 m (NO3, PO4) | `f77src/ecosys_core/hour1.f:3153-3154`, `f77src/ecosys_core/hour1.f:3195-3196`, `f77src/ecosys_core/hour1.f:3232-3235` | banded fertilizer volume |
| residue chemistry | table above | `f77src/ecosys_core/hour1.f:3405-3507` | decomposability of amendments |
| DOC share | 0.1 of microbial C | `f77src/ecosys_core/hour1.f:3566-3568` | soluble fraction of amendments |

## Input parameters used here

| Input | Variable as read | Used at |
|---|---|---|
| plant-type file ([plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md)) | `ALBR`, `ALBP`, `TAUR`, `TAUP` (and the derived `ABSR`, `ABSP`), `CFI` (as `CF`), `IGTYP`; indirectly `CLASS(1..4)` through the leaf surfaces `SURF` | `f77src/ecosys_core/hour1.f:2426`, `f77src/ecosys_core/hour1.f:2452-2454`, `f77src/ecosys_core/hour1.f:2630-2633`, `f77src/ecosys_core/hour1.f:2751-2756`, `f77src/ecosys_core/hour1.f:3036` |
| soil file ([soil_file.md](../02_inputs_and_initialization/soil_file.md)) | `ALBS` | `f77src/ecosys_core/hour1.f:2810`, `f77src/ecosys_core/hour1.f:2818` |
| topography file ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)) | slope `SL0` and aspect `ASPX`, through `GSIN`, `GCOS`, `GAZI`, `OMEGAG` | `f77src/ecosys_core/hour1.f:2440-2442`, `f77src/ecosys_core/hour1.f:2792` |
| site file | `IETYPG` (`IETYP`) | `f77src/ecosys_core/hour1.f:2985` |
| weather file record 3 | `Z0G` (`Z0`), `IFLGW`, `ZNOONG` (`ZNOON`) | `f77src/ecosys_core/hour1.f:2438`, `f77src/ecosys_core/hour1.f:2980-2984`, `f77src/ecosys_core/hour1.f:3074` |
| fertilizer file ([management_files.md](../02_inputs_and_initialization/management_files.md)) | `FERT(1..19)`, `FDPTH`, `ROWI`, `IYTYP(0..2)` | `f77src/ecosys_core/hour1.f:3081-3112`, `f77src/ecosys_core/hour1.f:3121`, `f77src/ecosys_core/hour1.f:3147`, `f77src/ecosys_core/hour1.f:3405-3507`, `f77src/ecosys_core/hour1.f:3646-3664` |
| tillage file | `ITILL`, `DCORP` | `f77src/ecosys_core/day.f:295-300` |
| automatic irrigation file | `IFLGV`, `FIRRA`, `CIRRA`, `DIRRA(1:2)`, `IIRRA(1:4)` | `f77src/ecosys_core/day.f:321-351` |
