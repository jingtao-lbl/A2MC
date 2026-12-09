**Source pin:** ecosys commit 8e15619 (master)
**Scope:** the temperature, water, O2, pH, nutrient-status and microbial-density functions that scale every rate in `NITRO`, how soil moisture enters mineralization, and the full table of soil-biology rate constants with their DATA, PARAMETER or literal source
**Last verified:** 2026-11-27

# Environmental controls and rate constants

Almost every soil-biology constant in ecosys is hard-coded in `NITRO` (PARAMETER statements at f77src/ecosys_core/nitro.f:86-91, f77src/ecosys_core/nitro.f:126-133, f77src/ecosys_core/nitro.f:151-162, f77src/ecosys_core/nitro.f:174; DATA statements at f77src/ecosys_core/nitro.f:175-182) or set once in `STARTS` and `HOUR1`. None of them is read from an input file. The inputs that do reach these functions are physical: soil temperature, water content and potential, O2, pH, clay, anion exchange capacity, organic matter, and the site's mean annual temperature. Those inputs and their readers are documented in `02_inputs_and_initialization/` (soil_file.md for texture, pH, `AEC`, `CORGC`, `CORGN`, `CORGP`; site_and_topography_files.md for `ATCAG`).

## Temperature

Growth (`TFNX`) and maintenance (`TFNY`) use an Arrhenius rise with low- and high-temperature inactivation, evaluated at soil temperature plus an acclimation offset (f77src/ecosys_core/nitro.f:243-249):

$$T_O=\mathrm{TKS}+\mathrm{OFFSET},\qquad \mathrm{TFNX}=\frac{\exp\left(25.229-\frac{62500}{R\,T_O}\right)}{1+\exp\left(\frac{197500-710\,T_O}{R\,T_O}\right)+\exp\left(\frac{710\,T_O-222500}{R\,T_O}\right)}$$

with `R=8.3143`, and `TFNY` the same with 25.214, 195000 and 232500 (f77src/ecosys_core/nitro.f:236-241 name these as gas constant, enthalpy, activation energy and the inactivation terms). `OFFSET=0.333*(12.5-min(25,max(0,ATCS)))` K, where `ATCS` is the mean annual soil temperature, set at initialization (f77src/ecosys_core/starts.f:461-464) and reset at hour 1 of each day with coefficient 0.33 when the weather file's climate-change mode `ICLM` is 2 (f77src/ecosys_core/wthr.f:363-367). A site with mean annual soil temperature at or below 0 C therefore runs its microbes 4.16 K warmer than the soil.

| Soil temperature (C) | `TFNX`, no offset | `TFNX`, offset 4.16 K | `TFNY`, offset 4.16 K |
|---|---|---|---|
| -5 | 0.0024 | 0.0128 | 0.0297 |
| 0 | 0.0174 | 0.0664 | 0.1046 |
| 5 | 0.0827 | 0.192 | 0.222 |
| 10 | 0.219 | 0.368 | 0.378 |
| 15 | 0.403 | 0.603 | 0.602 |
| 25 | 1.000 | 1.376 | 1.415 |

(Values are this page's evaluation of the expressions above, not numbers printed by the code.) `TFNX` is near 1 at 25 C and multiplies respiration (f77src/ecosys_core/nitro.f:732, f77src/ecosys_core/nitro.f:823), nitrifier and methanogen rates through `TFNG` (f77src/ecosys_core/nitro.f:534, f77src/ecosys_core/nitro.f:976), all solid-substrate decomposition (f77src/ecosys_core/nitro.f:2788), chemodenitrification (f77src/ecosys_core/nitro.f:2500) and the decay of the nitrification inhibitor (f77src/ecosys_core/nitro.f:947). `TFNY` sets maintenance respiration through `TFNR` (f77src/ecosys_core/nitro.f:535, f77src/ecosys_core/nitro.f:2097). Priming of dissolved matter uses a separate factor, `TFND=(TKS/298.15)**6`, the aqueous diffusivity scaling from `HOUR1` (f77src/ecosys_core/hour1.f:1774-1775, f77src/ecosys_core/nitro.f:2560).

## Water

**Water potential.** `WFNG=exp(0.2*PSISM)` for every group except fungi in heterotrophic complexes, which use `exp(0.1*PSISM)` (f77src/ecosys_core/nitro.f:516-531). `PSISM` is the layer's matric water potential (f77src/ecosys_core/hour1.f:1881), negative, in the MPa convention of the code (`PSIPS=-0.5E-03` MPa at f77src/ecosys_core/starts.f:41). At -1 the factor is 0.82 for bacteria and 0.90 for fungi; at -10 it is 0.14 and 0.37 (this page's evaluation). `TFNG=TFNX*WFNG` (f77src/ecosys_core/nitro.f:534) is the combined factor used for microbial mineral uptake capacity (f77src/ecosys_core/nitro.f:1754), nonstructural-to-structural transfer (f77src/ecosys_core/nitro.f:2247), biomass decay through `sqrt(TFNG)` (f77src/ecosys_core/nitro.f:2270) and microbial priming (f77src/ecosys_core/nitro.f:2630). `WFNG` also multiplies the respiration capacity `RGOCY` (f77src/ecosys_core/nitro.f:731), which is the activity that drives decomposition.

**Biologically active water `VOLWZ`.** In soil layers (f77src/ecosys_core/nitro.f:219-222):

$$\mathrm{THETZ}=\max\left(0,\ \min\left(\max(0.5\,\mathrm{POROS},\ \mathrm{FC}),\ \mathrm{THETW}\right)-\mathrm{THETY}\right),\qquad \mathrm{VOLWZ}=\mathrm{THETZ}\cdot\mathrm{VOLY}$$

so it rises with volumetric water `THETW` above the hygroscopic content `THETY` (f77src/ecosys_core/hour1.f:856-857) and stops rising at the larger of half the porosity and field capacity. In the residue layer `THETZ=max(0,VOLW(0)/VOLR-THETY)` (f77src/ecosys_core/nitro.f:200-217). `VOLWZ` is the volume in which microbial activity is treated as concentrated: it sets the decomposition inhibition `COQCK=ROQCK/VOLWZ` (f77src/ecosys_core/nitro.f:2738-2747), the saturation of nitrification (f77src/ecosys_core/nitro.f:977-981) and the product inhibition of denitrification (f77src/ecosys_core/nitro.f:1470-1474, f77src/ecosys_core/nitro.f:1683-1687). It is exported as `VOLQ` for urea hydrolysis in `SOLUTE` (f77src/ecosys_core/nitro.f:3532, f77src/ecosys_core/solute.f:150-151). Dissolved organic concentrations use the micropore water `VOLWM` instead (f77src/ecosys_core/nitro.f:437-446), and the mineral N and P left unavailable to microbes is `Z4MN*VOLW`, `ZOMN*VOLW`, `HPMN*VOLW` (f77src/ecosys_core/nitro.f:1757, f77src/ecosys_core/nitro.f:1805, f77src/ecosys_core/nitro.f:1855).

## O2

O2 uptake is solved against diffusion through water films (see [microbial_functional_groups.md](microbial_functional_groups.md)); its outcome is `WFN`, the achieved fraction of O2 demand (f77src/ecosys_core/nitro.f:1340). `WFN` scales actual respiration and growth of aerobes and O2-using autotrophs (f77src/ecosys_core/nitro.f:1372), and its shortfall drives denitrification (f77src/ecosys_core/nitro.f:1455). It does not scale the activity `ROQCK` that drives decomposition, because `ROQCD` is taken from the O2-unlimited capacity and the `WFN` scaling lines are commented out (f77src/ecosys_core/nitro.f:768, f77src/ecosys_core/nitro.f:1341-1345). Fermenters are inhibited by O2 through `OXYI=1-1/(1+exp(-COXYS+2.5))` with `COXYS` the aqueous O2 concentration (f77src/ecosys_core/nitro.f:256). Half-saturation for O2 is `OXKM=0.080` g O m-3 for heterotrophs (f77src/ecosys_core/starts.f:128) and `OXKA=0.16` for autotrophs (f77src/ecosys_core/nitro.f:133).

## pH, nutrient status, microbial density, dissolved organic C

| Control | Expression | Acts on | Source |
|---|---|---|---|
| pH | `FPH=1+max(0,0.25*(6.5-pH))` | maintenance respiration (25 percent more per pH unit below 6.5) | f77src/ecosys_core/nitro.f:2096-2097 |
| pH | `CHNO2=CNO2S*10**(-(pH-3))/0.5` | chemodenitrification | f77src/ecosys_core/nitro.f:478-480, f77src/ecosys_core/nitro.f:2500 |
| N, P status | `FCN=min(1,max(0.5,sqrt(CNOMA/CNOMC(1))))`, same for P, `FCNP=min(FCN,FCP)` | respiration capacity of every group; DON and DOP uptake (divided by `FCN`, `FCP`) | f77src/ecosys_core/nitro.f:382-384, f77src/ecosys_core/nitro.f:731, f77src/ecosys_core/nitro.f:2177-2180 |
| community N, P status | `FCNK`, `FCPK` clamped to 0.5 to 1 | N and P release per unit C decomposed (divided by them) | f77src/ecosys_core/nitro.f:2725-2733, f77src/ecosys_core/nitro.f:2790-2793 |
| microbial C relative to soil C | `SPOMK=COMC/(COMC+COMKI)`, `RMOMK=COMC/(COMC+COMKM)` with `COMC=OMC(M)/ORGCL`, `ORGCL=min(1E5*BKVL,ORGC)` | biomass decay and maintenance slow when biomass is scarce | f77src/ecosys_core/nitro.f:257, f77src/ecosys_core/nitro.f:562-567 |
| activity per water | `DCKD=DCKM*(1+COQCK/DCKI)` in `DFNS=COSC/(COSC+DCKD)` | all decomposition | f77src/ecosys_core/nitro.f:2738-2754 |
| dissolved organic C | `OQCI=1/(1+COQC/OQKI)` | solid and residue decomposition | f77src/ecosys_core/nitro.f:2755 |
| aqueous CO2 | `XCO2=CCO2S/(CCO2S+CCKM)` | autotrophs fixing CO2 | f77src/ecosys_core/nitro.f:306 |
| clay | `EHUM=0.200+0.333*min(0.5,CCLAY)` | fraction of dead microbial matter humified | f77src/ecosys_core/hour1.f:743, f77src/ecosys_core/hour1.f:1053 |
| anion exchange capacity | `AEC` in the sorption volume | dissolved-adsorbed partition | f77src/ecosys_core/nitro.f:2965-2979 |

## How soil water enters N mineralization and microbial N demand

These are the terms through which water content changes net N mineralization in `NITRO`. Plant uptake's own moisture response is in `UPTAKE` (folder `10_plant_exchange`).

| Side | Term | Effect | Source |
|---|---|---|---|
| dry | `WFNG` falls with `PSISM` | lower respiration capacity, so lower decomposition activity `ROQCK`, DOC uptake and growth | f77src/ecosys_core/nitro.f:527, f77src/ecosys_core/nitro.f:731, f77src/ecosys_core/nitro.f:768 |
| dry | `VOLWZ` falls | `COQCK=ROQCK/VOLWZ` rises, `DCKD` rises, `DFNS` falls: decomposition slows further | f77src/ecosys_core/nitro.f:2738-2754 |
| dry | `VOLWZ` falls | nitrification saturates at a lower rate | f77src/ecosys_core/nitro.f:978 |
| dry | `TFNG` falls | lower microbial NH4 and NO3 uptake capacity | f77src/ecosys_core/nitro.f:1754, f77src/ecosys_core/nitro.f:1802 |
| wet | `VOLWZ` capped at `max(0.5*POROS,FC)` | no further gain in decomposition from water above that content | f77src/ecosys_core/nitro.f:220-222 |
| wet | `WFN` falls | aerobic respiration and growth fall, so less DOC and DON uptake and less N turned over through biomass; decomposition activity is not reduced, so DOC can accumulate and act through `OQCI` | f77src/ecosys_core/nitro.f:1340, f77src/ecosys_core/nitro.f:1372, f77src/ecosys_core/nitro.f:2755 |
| wet | unmet O2 demand | denitrification of NO3, NO2 and N2O by group 2 and nitrifier denitrification | f77src/ecosys_core/nitro.f:1455-1456, f77src/ecosys_core/nitro.f:1678-1679 |
| wet | `OXYI` rises as O2 falls | fermenters and acetogenic N2 fixers become active | f77src/ecosys_core/nitro.f:256, f77src/ecosys_core/nitro.f:821 |

Net mineralization itself is the nonstructural N surplus of each group (see [nitrogen_and_phosphorus_transformations.md](nitrogen_and_phosphorus_transformations.md)), so it rises where decomposition and DON uptake outpace the C-limited growth that consumes N, and it is suppressed both where water limits decomposition and where O2 limits the growth that turns DON into released NH4.

## Rate constant table

Values are as written in the source. Units are those given in the source comment; "none" means the comment gives none. Where a constant has no comment, the "controls" column describes its use and says so.

### Decomposition and organic matter

| Variable | Value | Source | Controls | Group or pool |
|---|---|---|---|---|
| `SPOSC(M,K)` | 7.5, 7.5, 1.5, 0.5 for K=0, 1, 2; 0.05, 0, 0, 0 for K=3; 0.05, 0.0167, 0, 0 for K=4 | DATA, f77src/ecosys_core/nitro.f:176-178 | specific decomposition rate of solid components (g substrate C g-1 microbial C) | litter, manure, POC, humus components |
| `SPORC(M)` | 7.5, 1.5 | DATA, f77src/ecosys_core/nitro.f:179 | decomposition of microbial residue | residue components 1, 2 |
| `SPOHC`, `SPOHA` | 0.25, 0.25 | PARAMETER, f77src/ecosys_core/nitro.f:174 | decomposition of adsorbed C and acetate | all complexes |
| `DOSA(K)` | 0.25E-03, 0.25, 0.25, 0.25, 0.25 | DATA, f77src/ecosys_core/nitro.f:175 | litter colonization by heterotrophs (g C g-1 C) | K=0 woody is 1000 times slower |
| `DCKM0`, `DCKML` | 1.0E+03, 1.0E+03 | PARAMETER, f77src/ecosys_core/nitro.f:91 | Km for SOC decomposition (g C g-1 soil), residue layer and soil | all |
| `DCKI` | 2.5 | PARAMETER, f77src/ecosys_core/nitro.f:87 | inhibition of decomposition by microbial concentration (g C m-3) | all |
| `OQKI` | 1.2E+03 | PARAMETER, f77src/ecosys_core/nitro.f:89 | DOC product inhibition of decomposition (g C m-3) | all |
| literal 0.5 | 0.5 | f77src/ecosys_core/nitro.f:2787 | maximum hourly fraction of colonized solid substrate decomposed | solid components |
| literal 0.10 | 0.10 | f77src/ecosys_core/nitro.f:2827 | POC formation allowance of protein and carbohydrate relative to lignin | K<=2 |
| `TSORP`, `HSORP` | 0.5, 1.0 | PARAMETER, f77src/ecosys_core/nitro.f:162 | sorption rate constant and coefficient | dissolved organic C, N, P, acetate |
| literal `AECX` | 0.5E+03 | f77src/ecosys_core/nitro.f:2966 | anion exchange capacity used for the residue layer | residue layer |
| `FPRIM`, `FPRIMM` | 5.0E-02, 1.0E-06 | PARAMETER, f77src/ecosys_core/nitro.f:88 | priming transfer of activity and dissolved matter, of microbial biomass | between complexes |
| `FOSCZ0`, `FOSCZL` | 2.0E-02, 2.0E-06 | PARAMETER, f77src/ecosys_core/nitro.f:90 | mixing of surface and subsurface litter (h-1) | K=1, 2 |
| `EFIRE` | 1.0, 1.0 (removal, `ITILL=21`); 0.917 N, 0.167 P (fire, `ITILL=22`) | DATA, f77src/ecosys_core/nitro.f:182 | fraction of removed N, P lost (no comment; use at f77src/ecosys_core/nitro.f:3851-3852) | all |

### Microbial growth, maintenance and turnover

| Variable | Value | Source | Controls | Group or pool |
|---|---|---|---|---|
| `RMOM` | 0.010 | PARAMETER, f77src/ecosys_core/nitro.f:174 | specific maintenance respiration (g C g-1 N h-1) | all groups |
| `SPOMC(M)` | 1.0E-02, 0.1E-02 | DATA, f77src/ecosys_core/nitro.f:180 | basal decay rate of labile, resistant biomass | all groups |
| `OMGR` | 0.25 | PARAMETER, f77src/ecosys_core/nitro.f:89 | nonstructural to structural C transfer (h-1); cap on N2 fixation respiration | all groups |
| `COMKI`, `COMKM` | 1.0E-03, 1.0E-04 | PARAMETER, f77src/ecosys_core/nitro.f:89-90 | Km slowing decay and maintenance at low microbial C (g microbial C g-1 substrate C) | all groups |
| `CKC` | 1.0E-03 | PARAMETER, f77src/ecosys_core/nitro.f:90 | controls C remobilization of microbial C (g C g-1 C) | all groups |
| `RCCZ`, `RCCY` | 0.167, 0.833 | PARAMETER, f77src/ecosys_core/nitro.f:88 | minimum and added maximum C recycling fraction | all groups |
| `RCCX`, `RCCQ` | 0.833, 0.833 | PARAMETER, f77src/ecosys_core/nitro.f:87-88 | maximum N and P recycling fraction | all groups |
| `FMN` | 1.0E-03 | PARAMETER, f77src/ecosys_core/nitro.f:91 | minimum competitive share of any substrate | all populations |
| `ORAD` | 1.0E-06 | PARAMETER, f77src/ecosys_core/nitro.f:86 | microbial radius (m) | all |
| `BIOS`, `BIOA` | `1E-6/(4.19*ORAD**3)`, `BIOS*12.57*ORAD**2` (3.0) | PARAMETER, f77src/ecosys_core/nitro.f:86-87 | microbial number density and surface area for O2 diffusion and mineral uptake | all |
| `FL(1)`, `FL(2)` | 0.55, 0.45 | f77src/ecosys_core/starts.f:209-210 | labile and resistant shares of structural growth | all groups |
| `CNOMC(1,2)`, `CPOMC(1,2)` | 0.225, 0.135 and 0.0225, 0.0135; fungi 0.15, 0.09 and 0.015, 0.009 | f77src/ecosys_core/starts.f:212-222 | maximum N:C and P:C of biomass | fungi are `N=3`, `K<=4` |
| `OMCF(N)`, `OMCA(N)` | 0.20, 0.20, 0.30, 0.20, 0.050, 0.025, 0.025 and 0.06, 0.02, 0.01, 0, 0.01, 0, 0 | DATA, f77src/ecosys_core/starts.f:50-51 | initial heterotrophic group shares, autotroph shares | groups 1-7 |

### Specific rates and uptake kinetics

| Variable | Value | Source | Controls | Group |
|---|---|---|---|---|
| `VMXO`, `VMXF`, `VMXM` | 0.125, 0.125, 0.125 | PARAMETER, f77src/ecosys_core/nitro.f:126 | specific respiration (g C g-1 C h-1) | aerobic heterotrophs (1, 2, 3, 6); fermenters (4, 7); acetotrophic methanogens (5) |
| `VMXH`, `VMXN`, `VMX4`, `VMXC` | 0.375, 0.25, 0.375, 0.125 | PARAMETER, f77src/ecosys_core/nitro.f:126-127 | specific oxidation (g C g-1 C h-1) | NH3 oxidizers, NO2 oxidizers, methanotrophs, hydrogenotrophic methanogens |
| `OQKM`, `OQKA`, `OQKAM` | 12.0, 12.0, 12.0 | PARAMETER, f77src/ecosys_core/nitro.f:127-128 | Km for DOC, acetate (fermenters' comment), acetate by methanogens (g C m-3) | heterotrophs |
| `CCKM`, `CCK4` | 0.15, 1.2E-03 | PARAMETER, f77src/ecosys_core/nitro.f:128 | Km for CO2 uptake, CH4 uptake (g C m-3) | autotrophs, methanotrophs |
| `ZHKM`, `ZNKM` | 1.4, 1.4 | PARAMETER, f77src/ecosys_core/nitro.f:128-129 | Km for NH4, NO2 by nitrifiers (g N m-3) | NH3, NO2 oxidizers |
| `Z3KM`, `Z2KM`, `Z1KM` | 1.4, 1.4, 0.014 | PARAMETER, f77src/ecosys_core/nitro.f:129 | Km for NO3, NO2, N2O by denitrifiers (g N m-3) | group 2; `Z2KM` also nitrifier denitrification |
| `Z4MX`, `Z4KU`, `Z4MN` | 5.0E-03, 0.40, 0.0125 | PARAMETER, f77src/ecosys_core/nitro.f:129-130 | NH4 uptake: maximum (g N m-2 h-1), Km and minimum concentration (g N m-3) | all groups |
| `ZOMX`, `ZOKU`, `ZOMN` | 5.0E-03, 0.35, 0.03 | PARAMETER, f77src/ecosys_core/nitro.f:130 | NO3 uptake, same structure | all groups |
| `HPMX`, `HPKU`, `HPMN` | 1.0E-03, 0.075, 0.002 | PARAMETER, f77src/ecosys_core/nitro.f:131 | H2PO4 and HPO4 uptake (g P m-2 h-1, g P m-3) | all groups |
| literal 0.1 | 0.1 | f77src/ecosys_core/nitro.f:1894, f77src/ecosys_core/nitro.f:2067 | share of the remaining P demand offered to HPO4 | all groups |
| `ZFKM` | 0.14 | PARAMETER, f77src/ecosys_core/nitro.f:131 | Km for N2 uptake by diazotrophs (g N m-3) | groups 6, 7 |
| `H2KM` | 0.01 | PARAMETER, f77src/ecosys_core/nitro.f:131 | Km for H2 uptake (g H m-3) | hydrogenotrophic methanogens |
| `OXKM` | 0.080 | f77src/ecosys_core/starts.f:128 | Km for heterotrophic O2 uptake (g O m-3, unit from `OXKA`'s comment) | heterotrophs |
| `OXKA` | 0.16 | PARAMETER, f77src/ecosys_core/nitro.f:133 | Km for O2 uptake by nitrifiers (g O m-3); used for all `K=5` | autotrophs |

### Energetics and yields

| Variable | Value | Source | Controls | Group |
|---|---|---|---|---|
| `EOMC`, `EOMD`, `EOMG`, `EOMF`, `EOMH`, `EOMN` | 25.0, 37.5, 37.5, 75.0, 25.0, 75.0 | PARAMETER, f77src/ecosys_core/nitro.f:151-152 | growth energy requirement (kJ g-1 C) | aerobic bacteria, denitrifiers, fungi, fermenters, methanogens, diazotrophs |
| `GO2X`, `GH4X`, `GCHX`, `GO2A` | 37.5, 66.5, 4.50, 33.0 | PARAMETER, f77src/ecosys_core/nitro.f:152-153 | free energy of DOC to CO2, CH4 oxidation, DOC to acetate, acetate to CO2 | heterotrophs, methanotrophs |
| `GC4X`, `GCOX`, `GNOX`, `GN2X` | 3.00, 11.00, 10.0, 187.5 | PARAMETER, f77src/ecosys_core/nitro.f:153-154 | acetate to CH4, CO2 to CH4, each NOx step, N2 to NH3 (kJ g-1 N) | methanogens, denitrifiers, diazotrophs |
| `EO2X`, `EO2A`, `EO2D`, `EO2G`, `ENFX` | 0.400, 0.431, 0.500, 0.500, 0.667 | PARAMETER, f77src/ecosys_core/nitro.f:155-158 | respired share of uptake (growth yield is 1 minus it) | groups 1 (and floor for others), acetate users, 2, 3, 6 |
| `EH4X`, `ENOX` | 0.273, 0.714 | PARAMETER, f77src/ecosys_core/nitro.f:155, f77src/ecosys_core/nitro.f:157 | methanotrophs; denitrification on NOx | `K=5` `N=3`; group 2 |
| `EN2X`, `EN2Y`, `EN2F` | 0.200, 0.024; `EN2F=(0,0,0,0,0,EN2X,EN2Y)` | PARAMETER f77src/ecosys_core/nitro.f:154, DATA f77src/ecosys_core/nitro.f:181 | N fixed per C respired for fixation | groups 6, 7 |
| `H2KI`, `OAKI` | 1.0, 12.0 | PARAMETER, f77src/ecosys_core/nitro.f:89 | `H2KI` H2 product inhibition for methanogenesis (g H m-3); `OAKI` has no comment, used as the acetate reference in fermentation and methanogen energetics (f77src/ecosys_core/nitro.f:795, f77src/ecosys_core/nitro.f:856) | groups 4, 5, 7, `K=5` `N=5` |
| literals 72, 24, 12 | 72.0, 24.0, 12.0 | f77src/ecosys_core/nitro.f:793, f77src/ecosys_core/nitro.f:796, f77src/ecosys_core/nitro.f:857, f77src/ecosys_core/nitro.f:1107 | divisors converting H2 and acetate energy terms to per g C | fermenters, methanogens |
| `ECNH`, `ECNO`, `ECHO` | 0.30, 0.10, 0.75 | PARAMETER, f77src/ecosys_core/nitro.f:132 | efficiency of CO2 conversion to biomass by NH3, NO2, CH4 oxidizers | `K=5` `N=1, 2, 3` |

### Nitrification, denitrification and stoichiometric literals

| Variable | Value | Source | Controls |
|---|---|---|---|
| `VHKI` | 15.0 | PARAMETER, f77src/ecosys_core/nitro.f:133 | saturation of NH3 oxidation with biomass per water (g N m-3) |
| `VMKI` | 0.25 | PARAMETER, f77src/ecosys_core/nitro.f:133 | product inhibition of NOx reduction (g N m-3) |
| `ECN3`, `ECN2`, `ECN1` | 0.857, 0.857, 0.429 | PARAMETER, f77src/ecosys_core/nitro.f:132 | N2:O2 ratios for electron transfer to NO3, NO2, N2O; respiration C per N reduced |
| `RNFNI`, `ZHKI` | 2.0E-04, 7.0E+03 | PARAMETER, f77src/ecosys_core/nitro.f:133 | decay of nitrification inhibition; NH3 relief of inhibition (g N m-3) |
| literal 0.875 | 0.875 | f77src/ecosys_core/nitro.f:1456, f77src/ecosys_core/nitro.f:1679 | NOx-N demand per unit unmet O2 demand |
| literal 2.0 | 2.0 | f77src/ecosys_core/nitro.f:1597 | N2O demand per unit NO2 demand left |
| literal 0.333 | 0.333 | f77src/ecosys_core/nitro.f:1702-1703 | NH4 oxidized per NO2 reduced in nitrifier denitrification |
| literal 7.5E-02 | 7.5E-02 | f77src/ecosys_core/nitro.f:2500-2501 | chemodenitrification rate per nitrous acid |
| literals 0.10, 0.80, 0.10 | 0.10, 0.80, 0.10 | f77src/ecosys_core/nitro.f:2504-2508 | chemodenitrification products N2O, NO3, DON |
| literals 2.667, 3.429, 1.143, 5.333 | as written | f77src/ecosys_core/nitro.f:760, f77src/ecosys_core/nitro.f:1002, f77src/ecosys_core/nitro.f:1079, f77src/ecosys_core/nitro.f:1215 | O2 per C respired; O2 per N in NH3 oxidation, in NO2 oxidation; O2 per C in CH4 oxidation |
| literals 0.333, 0.667, 0.111 | as written | f77src/ecosys_core/nitro.f:1385-1390 | fermentation products CO2, acetate, H2 per C respired |
| literals 0.50, 0.667 | as written | f77src/ecosys_core/nitro.f:1398-1400, f77src/ecosys_core/nitro.f:1409 | acetotrophic CH4 and CO2 shares; H2 used per C by hydrogenotrophs |
| literals 0.111, 1.5 | as written | f77src/ecosys_core/nitro.f:1111, f77src/ecosys_core/nitro.f:1113 | H2 from this hour's fermentation; cap on H2 oxidation |

### Environmental-function constants

| Variable | Value | Source | Controls |
|---|---|---|---|
| literals 8.3143, 710.0, 62500, 25.229, 25.214 | as written | f77src/ecosys_core/nitro.f:244-249 | gas constant, enthalpy, activation energy, growth and maintenance intercepts |
| literals 197500, 222500 and 195000, 232500 | as written | f77src/ecosys_core/nitro.f:246, f77src/ecosys_core/nitro.f:248 | low and high temperature inactivation of growth, of maintenance |
| `OFFSET` | `0.333*(12.5-min(25,max(0,ATCS)))`; 0.33 in the daily update | f77src/ecosys_core/starts.f:464, f77src/ecosys_core/wthr.f:367 | thermal acclimation shift (K) |
| literals 0.2, 0.1 | as written | f77src/ecosys_core/nitro.f:525, f77src/ecosys_core/nitro.f:527, f77src/ecosys_core/nitro.f:531 | `WFNG` slope, bacteria and autotrophs; fungi |
| literal 0.5 in `THETZ` | 0.5 | f77src/ecosys_core/nitro.f:220 | porosity share at which biologically active water stops rising |
| literal 2.5 | 2.5 | f77src/ecosys_core/nitro.f:256 | O2 concentration at half fermenter inhibition |
| literals 0.25, 6.5 | as written | f77src/ecosys_core/nitro.f:2096 | pH effect on maintenance |
| literals 1.0E+05, 0.1E+06 | as written | f77src/ecosys_core/nitro.f:257, f77src/ecosys_core/nitro.f:2739-2741 | cap on soil C per mass for microbial concentration; cap on activity per water |
| `EHUM` | `0.200+0.333*min(0.5,CCLAY)` | f77src/ecosys_core/hour1.f:743, f77src/ecosys_core/hour1.f:1053 | humified share of dead microbial matter |
| `EPOC` | 1.0 soil, 0.150 residue layer | f77src/ecosys_core/hour1.f:749, f77src/ecosys_core/hour1.f:1055 | POC share of lignin decomposition |
| `CNRH`, `CPRH` | 0.0333, 0.0333, 0.0333, 0.05, 0.125 and 0.00333, 0.00333, 0.00333, 0.005, 0.0125 | DATA, f77src/ecosys_core/starts.f:52-53 | default N:C, P:C of complexes; N:C, P:C of new POC |
| `THETX` | 1.0E-03 | f77src/ecosys_core/starts.f:93 | minimum air-filled porosity for gas dissolution |

Comment inconsistency: the header comment says `RCCY` is the maximum remobilization of microbial P and also, on the next line, the maximum for C (f77src/ecosys_core/nitro.f:71-72); the code uses `RCCY` for C and `RCCQ` for P (f77src/ecosys_core/nitro.f:2224-2226), and the later comment agrees with the code (f77src/ecosys_core/nitro.f:2206-2207). The values are equal (0.833), so results are unaffected.
