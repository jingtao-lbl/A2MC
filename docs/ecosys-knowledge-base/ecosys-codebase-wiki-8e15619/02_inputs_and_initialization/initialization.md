**Source pin:** ecosys commit 8e15619 (master)
**Scope:** What `starts.f` (soil) and `startq.f` (plants), and the first hour of `hour1.f`, derive from the inputs; the constraints a parameter perturbation must respect
**Last verified:** 2026-11-27

# Initialization

`STARTS` builds the soil state and `STARTQ` the plant state from the values the readers stored. Both run on the first scene of a run, or whenever a scene does not continue from the previous simulated day (`f77src/ecosys_driver/soil.f:34-36`, `f77src/ecosys_driver/soil.f:66-68`; see [runscript_and_file_roles.md](runscript_and_file_roles.md) for the condition). `STARTQ` is also called for one plant slot on its planting day (`f77src/ecosys_core/hfunc.f:81-84`, `f77src/ecosys_core/hfunc.f:100-103`). Soil chemistry is initialized separately by `STARTE` every scene (`f77src/ecosys_driver/soil.f:85`), which belongs to the soil chemistry section of this wiki. Several initial soil properties are completed only in the first hour of the run by `HOUR1`, covered at the end of the soil part.

## Soil: `STARTS` (`f77src/ecosys_core/starts.f`)

### Time stepping and constants

The flux sub-cycle counts come from options record 11: `NPH=NPX`, `NPT=NPY`, `NPG=NPH*NPT`, with litter and snow cycles fixed at `NPR=30` and `NPS=10` (`starts.f:67-85`). Fixed constants used below include `DCKR=0.25`, `DCKM=2.5E+04`, air-entry potential `PSIPS=-0.5E-03` MPa (`starts.f:41`), litter bulk densities `BKRS=0.0333, 0.0167, 0.0167` for woody, fine and manure litter (`starts.f:54`), and the organic-soil threshold `FORGC=0.1E+06` g Mg-1 (`starts.f:55`).

### Geometry, elevation and water table

Slope components, runoff edge flags, surface elevation `ALT` relative to the highest cell, and the per-cell water table depths `DTBLZ` and `DTBLD` are derived from the topography and site files (`starts.f:238-330`, `starts.f:435-440`, `starts.f:645-656`); they are described on [site_and_topography_files.md](site_and_topography_files.md).

For each layer `L` from 0 (surface litter) to `NL` (`starts.f:483-538`): horizontal extents are the cell widths `DH` and `DV`, the plan area is `AREA(3)=DH*DV`, the thickness is `CDPTH(L)-CDPTH(L-1)` (the run stops with "model quit at negative soil layer thickness" if it is negative, `starts.f:517-523`), the midpoint depth is `DPTH`, the total volume `VOLT`, the volume excluding macropores and rock `VOLX=VOLT*FMPR`, and the soil mass `BKVL=BKDS*VOLX`. The surface litter layer's volume is computed from its C content and the litter bulk densities (`starts.f:499-514`), and its top is placed one surface-layer thickness above the first soil layer: `CDPTH(0)=CDPTH(NU)-DLYR(3,NU)` (`starts.f:539`). Distances, cross-sections and dispersivities between neighboring layers and cells are set for the directions allowed by `NCN` (`starts.f:658-697`).

### Climate modifiers and temperatures

The 12 climate-change modifiers are reset to neutral (`starts.f:339-350`). Mean annual air and soil temperatures start at the site file's `ATCAG` (`starts.f:357-360`). Every soil layer starts at that temperature (`starts.f:1137-1138`), the snow layers at `min(0, ATCA)` (`starts.f:589-590`), and the deep geothermal source at `TKSD=ATKS+2.052E-04*DPTHSK/TCNDG` with `DPTHSK=max(10, CDPTH(NL)+1)` m and `TCNDG=8.1E-03` (`starts.f:607-611`). The microbial thermal adaptation shift is `OFFSET=0.333*(12.5-min(25, max(0, ATCS)))` (`starts.f:464`). Atmospheric gas concentrations are converted from ppm to g m-3 at the mean annual temperature (`starts.f:450-457`).

### Snowpack

Initial snow has density `DENS0=0.10` Mg m-3 and depth `DPTHS` from the topography file, distributed over five layers with bottom depths 0.05, 0.15, 0.30, 0.60 and 1.00 m (`starts.f:57`, `starts.f:555-593`). The snow water equivalent volume is `DPTHS*0.10*DH*DV` (`starts.f:557`).

### Water retention constants

`PSIMS`, `PSIMX` and `PSIMN` are the logarithms of the magnitudes of the potential at saturation (`PSIPS`), at field capacity (`PSIFC` from the soil header) and at wilting point (`PSIWP`) (`starts.f:473-477`). `READI` has already replaced `PSIFC` and `PSIWP` with -0.033 and -1.5 MPa if any layer's field capacity or wilting point was unknown (`f77src/ecosys_core/readi.f:358-366`).

### Soil organic matter pools

The soil file's organic inputs are distributed over five complexes `K`: 0 woody litter, 1 non-woody litter, 2 manure, 3 particulate organic matter (POC), 4 humus (`starts.f:738-741`).

1. **Litter concentrations.** Layer litter C, N and P (`RSC`, `RSN`, `RSP` from rows 46 to 54, and the header for the surface) are converted to concentrations in the layer (`starts.f:744-765`).
2. **POC and humus.** In each soil layer, POC is the soil file's `CORGR`, humus is `CORGC-CORGR`, POC gets N and P up to the default ratios `CNRH(3)=0.0333` and `CPRH(3)=0.00333`, and humus gets the rest (`starts.f:769-788`, ratios at `starts.f:52-53`).
3. **Litter chemistry.** The surface litter's protein, carbohydrate, cellulose and lignin fractions come from `IXTYP(1)` (11 residue types plus a default) and the manure's from `IXTYP(2)` (`starts.f:800-947`); buried coarse and fine root litter have fixed fractions (`starts.f:911-920`).
4. **Humus split.** Humus is split into a less and a more resistant component, `FC1=FC0*FCX` and `1-FC1` (`starts.f:1017-1021`). For natural soils (`ISOILR=0`), `FC0=0.60*exp(-5*min(N,10P)/C)` of the humus and `FCX=exp(HCX*TORGL)`, where `TORGL` is the humus accumulated above the layer's midpoint and `HCX=ln(0.5)/TORGM` with `TORGM` clamped to 2000-5000 g m-2 (`starts.f:703-734`, `starts.f:964-998`). For reconstructed soils (`ISOILR=1`), `FCY=0.30` and `FCX=1` (`starts.f:1000-1011`). The "dryland" and "wetland" branches of the natural case are identical at this commit, the wetland alternative being commented out (`starts.f:974-998`).
5. **Microbial biomass and other fractions.** Microbial biomass in each complex is `OSCM=0.25*C` for litter and manure (`DCKR`) and `FCX*C*DCKM/(humus C+DCKM)` for POC and humus (`starts.f:1232-1253`); it is split among seven functional groups and three components by the fixed tables `OMCI`, `OMCF` and `OMCA` (`starts.f:42-51`, `starts.f:1280-1307`). Microbial residue, dissolved and adsorbed organic C are fixed fractions of `OSCM` (`starts.f:1314-1350`). Whatever remains is the solid organic matter of each complex, split by the chemistry fractions (`starts.f:1356-1375`). The layer totals `ORGC`, `ORGR`, `ORGN` are the sums (`starts.f:1380-1460`).

### Porosity and heat capacity

Particle density follows the organic content, `PTDS=1E-06*(1.30*OM+2.66*(1E+06-OM))` Mg m-3 with `OM` the organic matter (organic C divided by 0.55, capped), and porosity is `POROS=1-BKDS/PTDS`; a layer with zero bulk density has porosity 1 (`starts.f:1056-1064`). There is no check that the bulk density is below the particle density, so a bulk density above about 2.66 Mg m-3 for a mineral layer would give a negative porosity. Macropore volume is `FHOL*VOLT` (`starts.f:1068`). Dry heat capacity uses volumetric fractions of organic matter, fine mineral and sand plus rock (`starts.f:1078-1089`).

### Initial water and ice

`STARTS` sets initial water and ice only when both field capacity and wilting point were given in the soil file (`ISOIL(1)=0` and `ISOIL(2)=0`) (`starts.f:1093`):

| `THW` code | Initial water `THETW` | `THI` code | Initial ice `THETI` |
|---|---|---|---|
| greater than 1 | porosity | greater than 1 | `max(0, min(POROS, POROS-THW))` |
| exactly 1 | `FC` | exactly 1 | `max(0, min(FC, POROS-THW))` |
| exactly 0 | `WP` | exactly 0 | `max(0, min(WP, POROS-THW))` |
| less than 0 | 0 | less than 0 | 0 |
| otherwise | `THW` (m3 m-3) | otherwise | `THI` (m3 m-3) |

(`starts.f:1094-1118`). The ice formulas subtract the raw water code `THW`, not the resolved water content. With the sample's `THW=1`, every ice code of 0 or 1 gives zero ice because `POROS-1` is negative; but with a fractional `THW`, for example 0.30, an ice code of 0 gives ice equal to the wilting point (bounded by `POROS-0.30`), not zero. Use a negative `THI` for "no ice". Water and ice volumes and the wet heat capacity follow (`starts.f:1119-1130`).

### Completion in the first hour (`f77src/ecosys_core/hour1.f`)

When either field capacity or wilting point is unknown, `HOUR1` estimates both (see [soil_file.md](soil_file.md), `hour1.f:771-811`) and, at hour 1 of day `IBEGIN` (the first weather day) in the run start year `IDATA(9)`, sets the initial water and ice from the codes (`hour1.f:812-845`). This branch differs from `STARTS` in two ways: any layer whose midpoint is at or below the water table depth `DTBLZ` is saturated regardless of its code (`hour1.f:813-814`, `hour1.f:822-824`), and there is no branch for a fractional code, so a `THW` between 0 and 1 leaves `THETW` unassigned in both routines before the water volume is computed from it (`hour1.f:835`). For layers with unknown hydraulic properties, give `THW` as a code (greater than 1, 1, 0 or negative). Unknown saturated conductivities are estimated in the same routine (`hour1.f:867-891`).

The whole first-hour block sits in the `ELSE` branch of the test at `hour1.f:758`, so it is skipped when both field capacity and wilting point were supplied; in that case the initial state is the one `STARTS` computed, without the water-table saturation.

## Plants: `STARTQ` (`f77src/ecosys_core/startq.f`)

`STARTQ(NHW,NHE,NVN,NVS,NZ1,NZ2)` loops over cells and plant slots `NZ1` to `min(NZ2, NP)` and initializes only slots that are not active, `IFLGC=0` (`startq.f:50-54`). `READQ` sets `IFLGC=0` for every slot at the end of each read (`f77src/ecosys_core/readq.f:747`), and `HFUNC` sets it back to 1 for plants that are alive and between planting and termination (`f77src/ecosys_core/hfunc.f:73-110`).

### Population, dates and clumping

| Quantity | Value | Citation |
|---|---|---|
| planting and termination dates | `IYR0`, `IDAY0`, `IYRH`, `IDAYH` restored from the values saved by `READQ` | `startq.f:55-58` |
| density `PPI`, current density `PPX` | the planting file's density (plants m-2) | `startq.f:59-60`, `readq.f:679` |
| clumping factor `CF` | the plant-type file's `CFI` | `startq.f:61` |
| population per cell `PP` | `PPX*AREA(3,NU)`, plants per grid cell | `startq.f:371-373` |

### Seed and initial biomass

All initial plant carbon is in the seed: the storage reserve is `WTRVX=WTRVC=GRDM*PP` (g C per cell), with N and P at the grain ratios `CNGR` and `CPGR` (`startq.f:759-762`). Leaf, petiole, stalk, root and nonstructural pools start at zero (`startq.f:419-516`), and their N and P are set as grain ratios times those zero C masses (`startq.f:763-785`). Seed volume, length and area follow from `GRDM` (`startq.f:304-306`). On the planting day `HFUNC` adds `WTRVX` to the cell's net biome production as the seed input (`f77src/ecosys_core/hfunc.f:85`). Standing dead biomass `WTSTDI*AREA` is created only on the first scene of a run that does not resume (`DATA(20)='NO'` and `IGO=0`), split into the coarse woody litter fractions with stalk N and P ratios (`startq.f:566-611`).

### Seeding depth and roots

The seeding layer `NG` (and the rooting layer bounds `NIX`, `NINR`) is the layer whose depth range from the soil surface, `CDPTHZ(L-1)` to `CDPTHZ(L)`, contains `SDPTH` (`startq.f:321-331`); if the seeding depth lies below the deepest layer, no layer matches and `NG` keeps its previous value. Every root axis starts at the seeding depth, `RTDP1=SDPTH` (`startq.f:722`). Root water potential starts at -0.01 MPa and leaf water potential at -1.0E-03 MPa, with osmotic and turgor potentials from `OSMO` (`startq.f:629-631`, `startq.f:650-653`). Root (slot 1) properties come from the plant-type file; the mycorrhizal slot 2 takes fixed radii of 5.0E-06 m, the root porosity, the root uptake kinetics, and fixed resistivities 1.0E+04 and 1.0E+12 (`startq.f:334-347`). Specific root length and area derive from radius and porosity (`startq.f:355-367`).

### Plant-type derived constants

| Quantity | Rule | Citation |
|---|---|---|
| cuticular resistances | `RSMH=RSMX/3600`, `RCMX=1.56*RSMX` | `startq.f:70-71` |
| protein ratios and maximum root protein | `CNWS=2.5`, `CPWS=25`, `CWSRT=min(CNRT*2.5, CPRT*25)` | `startq.f:72-75` |
| intercellular O2 | 2.10E+05 for `ICTYP=3`, else 3.96E+05 umol mol-1 | `startq.f:76-80` |
| litter chemistry fractions `CFOPC` | by `IGTYP` (0 non-vascular), `INTYP` (legumes), `IBTYP` and `IGTYP` (grasses and shrubs, deciduous trees for `IBTYP` 1 or 3, else coniferous) | `startq.f:90-225` |
| concurrent nodes | herbaceous or `IBTYP=0`: `FNOD=1`, `NNOD` 3, 4 or 5 by maturity group; woody: `FNOD=max(1, 0.04/XRLA)`, `NNOD=24` | `startq.f:258-270` |
| thermal adaptation | `OFFST=2.667*(2.5-ZTYPI)`, `TCZ=5-OFFST`, `TCX=min(15, 12-OFFST)`, `HTC=27+3*ZTYP` (30+3*ZTYP for C3 plants whose file name starts `soyb`) | `startq.f:280-297` |
| branch phenology | every branch starts at the maturity group `GROUPI` and node number `XTLI` | `startq.f:381-415` |
| canopy temperature | the mean annual air temperature | `startq.f:624-627` |

The `soyb` test reads the plant-type file name (`DATAP(NZ)(1:4)`, `startq.f:287`), so renaming a soybean file to a name that does not start with `soyb` changes its grain-loss threshold by 3 °C.

## What a parameter perturbation must respect

These constraints follow from the code above and from the readers. Each names its source; none is checked by ecosys itself unless stated.

| Input | Constraint | Why | Citation |
|---|---|---|---|
| plant-type file name | `<4 characters><2-digit zone>` when the site zone is above 0 | the name is rewritten to that form before opening | `routq.f:74-77` |
| plant-type record 1 flags | integers, within the ranges in [plant_type_file.md](plant_type_file.md) (`IGTYP` 0-3, `ISTYP` 0-1, `INTYP` 0-6, `IWTYP` 0-3, `IBTYP` 0-3, `MY` 1-2) | read as integers; used as array indices | `readq.f:72-75`, `grosub.f:37-45` |
| `ALBR+TAUR`, `ALBP+TAUP` | below 1 | divided by `1-ALB-TAU` | `readq.f:567-572` |
| `XRNI`, `XRLA`, `GROUPX`, `XTLI` | interpret on the file scale; the model divides by 25 for `IBTYP` not 0 | scaling on read | `readq.f:576-582` |
| `GROUPX` versus `XTLI` | `GROUPI=GROUPX-XTLI` (after scaling) is the node count remaining to floral initiation | difference taken on read | `readq.f:582` |
| `VRNLI`, `VRNXI` | at most 4380 h is effective for evergreen perennials | capped | `readq.f:588-589` |
| `GRDM`, planting density | their product is the whole initial plant C | seed is the only initial biomass | `startq.f:759` |
| `SDPTHI` | within the soil profile | otherwise no seeding layer is found | `startq.f:321-331` |
| soil `CDPTH` | positive and increasing over `NU..NM` | the run stops otherwise | `readi.f:230-236`, `starts.f:517-523` |
| soil `BKDSI` | below the particle density | porosity `1-BKDS/PTDS` must stay positive | `starts.f:1059-1060` |
| soil `FC`, `WP` | supply both or neither | one unknown re-estimates both | `hour1.f:758-803` |
| soil `THW`, `THI` | codes, or fractions only when `FC` and `WP` are both given; use negative `THI` for no ice | code handling above | `starts.f:1093-1118`, `hour1.f:812-845` |
| soil `CORGR` | at most `CORGC` | humus is `max(0, CORGC-CORGR)` | `starts.f:775-776` |
| option dates | 8 digits `DDMMYYYY` in columns 1-8 | fixed format | `reads.f:82-84` |
| all file names | at most 16 characters, no directory | `A16` and `CHARACTER*16` | `main.f:13-15`, `main.f:43` |
