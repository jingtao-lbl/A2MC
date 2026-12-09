**Source pin:** ecosys commit 8e15619 (master)
**Scope:** the microbial functional groups of `NITRO`: what each does, its electron donor and acceptor, energetics and growth yield, respiration, O2 uptake, maintenance, growth, senescence, substrate competition, and the methane and hydrogen cycle
**Last verified:** 2026-11-27

# Microbial functional groups

ecosys represents soil microbes as microbial functional types (the source's word is MFT, f77src/ecosys_core/nitro.f:108), indexed `N=1..7`, living in each substrate-microbe complex `K` (see [organic_matter_pools_and_decomposition.md](organic_matter_pools_and_decomposition.md) for `K`). Heterotrophs exist separately in every complex `K=0..4`; autotrophs live in the pseudo-complex `K=5`. Which groups exist is fixed by the test `IF(K.NE.5.OR.(N.LE.3.OR.N.EQ.5))` (f77src/ecosys_core/nitro.f:373, f77src/ecosys_core/nitro.f:515), so `K=5` holds only groups 1, 2, 3 and 5.

## The groups

| K | N | Group (source wording) | Electron donor | Electron acceptor | Max specific rate | Growth efficiency `E` (respired share of uptake) | Source |
|---|---|---|---|---|---|---|---|
| 0-4 | 1 | obligate aerobes | DOC and acetate | O2 | `VMXO=0.125` | `EO2X=0.400` (DOC), `EO2A=0.431` (acetate) | f77src/ecosys_core/nitro.f:697, f77src/ecosys_core/nitro.f:705-706 |
| 0-4 | 2 | facultative anaerobes (the denitrifiers) | DOC and acetate | O2, then NO3, NO2, N2O | `VMXO` | `EO2D=0.500`; `ENOX=0.714` on NOx | f77src/ecosys_core/nitro.f:697, f77src/ecosys_core/nitro.f:707-708, f77src/ecosys_core/nitro.f:1413-1416 |
| 0-4 | 3 | fungi | DOC and acetate | O2 | `VMXO` | `EO2G=0.500` | f77src/ecosys_core/nitro.f:697, f77src/ecosys_core/nitro.f:709-710 |
| 0-4 | 4 | acetogenic fermenters | DOC | none (fermentation to acetate, CO2, H2) | `VMXF=0.125` | `ECHZ` from H2 and acetate energetics, at least `EO2X` | f77src/ecosys_core/nitro.f:782, f77src/ecosys_core/nitro.f:798-800 |
| 0-4 | 5 | acetotrophic methanogens | acetate | none (acetate to CH4 + CO2) | `VMXM=0.125` | `ECHZ` from acetate energetics, at least `EO2X` | f77src/ecosys_core/nitro.f:849-859 |
| 0-4 | 6 | aerobic N2 fixers | DOC and acetate | O2 | `VMXO` | `ENFX=0.667`; also fix N2 | f77src/ecosys_core/nitro.f:698, f77src/ecosys_core/nitro.f:711-712 |
| 0-4 | 7 | acetogenic (anaerobic) N2 fixers | DOC | none (fermentation) | `VMXF` | `ECHZ` bounded below by `ENFX`; also fix N2 | f77src/ecosys_core/nitro.f:782, f77src/ecosys_core/nitro.f:801-803 |
| 5 | 1 | NH3 (ammonia) oxidizers | NH4 (NH3) | O2; NO2 when O2 short | `VMXH=0.375` | `EO2X`; CO2-to-biomass `ECNH=0.30` | f77src/ecosys_core/nitro.f:914-992, f77src/ecosys_core/nitro.f:1635-1703 |
| 5 | 2 | NO2 oxidizers | NO2 | O2 | `VMXN=0.25` | `EO2X`; `ECNO=0.10` | f77src/ecosys_core/nitro.f:1015-1069 |
| 5 | 3 | methanotrophs (CH4 oxidizers) | CH4 | O2 | `VMX4=0.375` | `EH4X=0.273`; `ECHO=0.75` | f77src/ecosys_core/nitro.f:1126-1215 |
| 5 | 5 | hydrogenotrophic methanogens | H2 | CO2 | `VMXC=0.125` | `ECHZ` from H2 energetics, at least `EO2X` | f77src/ecosys_core/nitro.f:1093-1117 |

Specific rates are in g C g-1 C h-1 (f77src/ecosys_core/nitro.f:96-99, values at f77src/ecosys_core/nitro.f:126-127). The comment gives `E*` as "growth respiration efficiency (-)(growth yield=1.0-E*)" (f77src/ecosys_core/nitro.f:145). Free-living N2 fixation by groups 6 and 7 has its own page, [n2_fixation_free_living.md](n2_fixation_free_living.md). The groups' share of initial biomass is fixed: heterotrophic biomass in each complex is 20, 20, 30, 20, 5, 2.5 and 2.5 percent for groups 1 to 7 (`OMCF`, f77src/ecosys_core/starts.f:50), and autotrophic biomass is added in proportion `OMCA` 6, 2, 1, 0, 1, 0, 0 percent of heterotrophic biomass (f77src/ecosys_core/starts.f:51, f77src/ecosys_core/starts.f:1287-1303). Initialization itself is documented in `02_inputs_and_initialization/initialization.md`.

## Energetics and growth efficiency

All growth efficiencies come from one rule, `E=1/(1+G/EOM)`, with the free-energy yield `G` of the redox reaction and the energy requirement `EOM` of growth (f77src/ecosys_core/nitro.f:138-158):

| Symbol | Value | Meaning | Source |
|---|---|---|---|
| `EOMC`, `EOMD`, `EOMG`, `EOMF`, `EOMH`, `EOMN` | 25.0, 37.5, 37.5, 75.0, 25.0, 75.0 kJ g-1 C | growth energy requirement of aerobic bacteria, denitrifiers, fungi, fermenters, methanogens, diazotrophs | f77src/ecosys_core/nitro.f:138-140, f77src/ecosys_core/nitro.f:151-152 |
| `GO2X` | 37.5 | DOC to CO2 | f77src/ecosys_core/nitro.f:152 |
| `GH4X` | 66.5 | CH4 to CO2 (methanotrophy) | f77src/ecosys_core/nitro.f:152 |
| `GCHX` | 4.50 | DOC to acetate (fermentation) | f77src/ecosys_core/nitro.f:152 |
| `GO2A` | `GO2X-GCHX`=33.0 | acetate to CO2 | f77src/ecosys_core/nitro.f:153 |
| `GC4X`, `GCOX` | 3.00, 11.00 | acetate to CH4, CO2 to CH4 | f77src/ecosys_core/nitro.f:153 |
| `GNOX` | 10.0 | NO3 to NO2, NO2 to N2O, N2O to N2 | f77src/ecosys_core/nitro.f:153 |
| `GN2X` | 187.5 kJ g-1 N | N2 to NH3 | f77src/ecosys_core/nitro.f:154 |

The fermenter and methanogen efficiencies vary with concentrations. Fermentation (groups 4 and 7) uses `GH2F=GH2X/72` and `GOAF=GOAX/72`, where `GH2X=8.3143E-03*TKS*ln((max(1E-3,CH2GS)/H2KI)**4)` is the H2 effect and `GOAX=8.3143E-03*TKS*ln((COQA/OAKI)**2)` the acetate effect (f77src/ecosys_core/nitro.f:481-482, f77src/ecosys_core/nitro.f:793-797). Group 4 then uses `ECHZ=max(EO2X, min(1, 1/(1+max(0,GCHX-GHAX)/EOMF)))` and group 7 the same with `ENFX` and `EOMN` (f77src/ecosys_core/nitro.f:798-804). Acetotrophic methanogens use `GOMM=GOMX/24` with `GOMX=8.3143E-03*TKS*ln(COQA/OAKI)` (f77src/ecosys_core/nitro.f:855-859), and hydrogenotrophic methanogens `GH2H=GH2X/12` (f77src/ecosys_core/nitro.f:1107-1109). High H2 and acetate therefore make fermentation and methanogenesis less efficient.

## Respiration: potential, substrate-limited, O2-limited

Each group's respiration is built in three steps. For aerobic heterotrophs (groups 1, 2, 3, 6; f77src/ecosys_core/nitro.f:728-738):

$$\mathrm{RGOCY}=\mathrm{FCNP}\cdot\mathrm{VMXO}\cdot\mathrm{WFNG}\cdot\mathrm{OMA},\qquad \mathrm{RGOCZ}=\mathrm{RGOCY}\cdot\frac{\mathrm{COQC}}{\mathrm{COQC}+\mathrm{OQKM}}\cdot\mathrm{FOCA}\cdot\mathrm{TFNX}$$

$$\mathrm{RGOCP}=\min\left(\mathrm{OQC}\cdot\mathrm{FOQC}\cdot\mathrm{EO2Q},\ \mathrm{RGOCZ}\right)$$

with the analogous acetate terms using `OQKA`, `FOAA` and `EO2A`, and `RGOMP=RGOCP+RGOAP`. `OMA=OMC(1)/FL(1)` is the active biomass (f77src/ecosys_core/nitro.f:381); `FCNP=min(FCN,FCP)` is the N and P status, each `min(1,max(0.5,sqrt(actual/maximum ratio)))` (f77src/ecosys_core/nitro.f:382-384); `WFNG` and `TFNX` are the water and temperature functions; `FOQC` is the group's share of total DOC demand (below). The substrate cap uses `EO2Q`, so a group cannot respire more than `E` times the DOC it can take. The O2 demand is `ROXYM=2.667*RGOMP` (f77src/ecosys_core/nitro.f:760).

Fermenters (groups 4, 7) respire `RGOFZ=FCNP*VMXF*WFNG*OMA*COQC/(COQC+OQKM)*OXYI*TFNX`, capped by `OQC*FOQC*ECHZ`, and are inhibited by O2 through `OXYI=1-1/(1+exp(-COXYS+2.5))` (f77src/ecosys_core/nitro.f:256, f77src/ecosys_core/nitro.f:821-825). Acetotrophic methanogens respire acetate with `OQKAM` (f77src/ecosys_core/nitro.f:879-883). Autotrophs replace DOC by their own donor and multiply by aqueous CO2 availability `XCO2=CCO2S/(CCO2S+CCKM)` (f77src/ecosys_core/nitro.f:306), except methanotrophs (f77src/ecosys_core/nitro.f:1153); their respiration is a fixed fraction of donor oxidation, for example `RGOMP=RVOXP*ECNH*ECHZ` for NH3 oxidizers (f77src/ecosys_core/nitro.f:992). The oxidation pathways are on [nitrogen_and_phosphorus_transformations.md](nitrogen_and_phosphorus_transformations.md).

## O2 uptake and the O2 limitation factor WFN

For every O2-consuming population (groups 1, 2, 3, 6 and the three O2-using autotrophs) the code solves O2 uptake against diffusion through the water film to the microbial surface, in `NPH` water sub-steps times `NPT` gas sub-steps (f77src/ecosys_core/nitro.f:1243-1333). Per sub-step (f77src/ecosys_core/nitro.f:1284-1298):

$$\mathrm{DIFOX}=\mathrm{TORT}\cdot\mathrm{OLSGL}\cdot 12.57\cdot\mathrm{BIOS}\cdot\mathrm{OMA}\cdot\frac{\mathrm{ORAD}\,(\mathrm{FILM}+\mathrm{ORAD})}{\mathrm{FILM}}$$

$$\mathrm{RMPOX}=\frac{-B-\sqrt{B^2-4C}}{2},\quad B=-\mathrm{RUPMX}-\mathrm{DIFOX}\cdot\mathrm{OXKX}-X,\quad C=X\cdot\mathrm{RUPMX},\quad X=\mathrm{DIFOX}\cdot\mathrm{COXYS1}$$

which is the smaller root of Michaelis-Menten uptake with maximum `RUPMX=ROXYP*XNPG` equal to diffusive supply. Gaseous O2 re-dissolves between sub-steps at the rate `DFGS` from `WATSUB` when air-filled porosity exceeds `THETX=1.0E-03` (f77src/ecosys_core/nitro.f:1303-1310, f77src/ecosys_core/starts.f:93). `OXKX` is `OXKM=0.080` g O m-3 for heterotrophs (f77src/ecosys_core/starts.f:128) and `OXKA=0.16` for autotrophs (f77src/ecosys_core/nitro.f:133, f77src/ecosys_core/nitro.f:529-532). `TORT=0.7*THETWT**2*(1-FHOL)` rises with water content (f77src/ecosys_core/watsub.f:893-894) and `FILM` is the water-film thickness from `WATSUB` (f77src/ecosys_core/watsub.f:2758-2763). The population's competitive share `FOXYX` scales the O2 it can reach (f77src/ecosys_core/nitro.f:1251-1261).

The ratio of achieved to demanded uptake is `WFN=min(1,max(0,RUPOX/ROXYP))` (f77src/ecosys_core/nitro.f:1340). It scales actual respiration `RGOMO=RGOMP*WFN` and the O2 consumed (f77src/ecosys_core/nitro.f:1371-1376), and for nitrifiers their recorded NH4 and NO2 demands (f77src/ecosys_core/nitro.f:1346-1353). Lines that would also scale heterotrophic DOC demand by `WFN` are commented out (f77src/ecosys_core/nitro.f:1341-1345). The unmet O2 demand `ROXYM-ROXYO` is what drives denitrification in group 2 and nitrifier denitrification in `K=5`, `N=1` (f77src/ecosys_core/nitro.f:1455, f77src/ecosys_core/nitro.f:1678).

## Respiration products

| Group | CO2 | acetate | CH4 | H2 | Source |
|---|---|---|---|---|---|
| aerobes and autotrophic oxidizers | `RGOMO` | 0 | 0 | 0 | f77src/ecosys_core/nitro.f:1371-1377 |
| fermenters (4, 7) | `0.333*RGOMO` | `0.667*RGOMO` | 0 | `0.111*RGOMO` in `K<=4` | f77src/ecosys_core/nitro.f:1382-1393 |
| acetotrophic methanogens (`K<=4`, 5) | `0.50*RGOMO` | 0 | `0.50*RGOMO` | 0 | f77src/ecosys_core/nitro.f:1397-1402 |
| hydrogenotrophic methanogens (`K=5`, 5) | 0 | 0 | `RGOMO` | uptake `RH2GZ=0.667*RGOMO` | f77src/ecosys_core/nitro.f:1403-1410 |

## Maintenance, growth and senescence

Maintenance respiration is proportional to microbial N (f77src/ecosys_core/nitro.f:2096-2099):

$$\mathrm{RMOMC}(1)=\mathrm{OMN}(1)\cdot\mathrm{RMOM}\cdot\mathrm{TFNR}\cdot\mathrm{FPH}\cdot\mathrm{RMOMK}(1),\qquad \mathrm{RMOMC}(2)=\mathrm{OMN2}\cdot\mathrm{RMOM}\cdot\mathrm{TFNR}\cdot\mathrm{FPH}\cdot\mathrm{RMOMK}(2)$$

with `RMOM=0.010` g C g-1 N h-1 (f77src/ecosys_core/nitro.f:172, f77src/ecosys_core/nitro.f:174), `FPH=1+max(0,0.25*(6.5-pH))` and `RMOMK=COMC/(COMC+COMKM)`. `OMN2` is the N of the part of the resistant component matched to the active labile biomass, `min(OMA*FL(2),OMC(2))` (f77src/ecosys_core/nitro.f:395-398). Respiration above maintenance is growth respiration `RGOMT=max(0,RGOMO-RMOMT)`; a shortfall is senescence respiration `RXOMT=max(0,RMOMT-RGOMO)` (f77src/ecosys_core/nitro.f:2107-2109).

Substrate uptake is what the respiration implies (f77src/ecosys_core/nitro.f:2169-2186):

$$\mathrm{CGOMX}=\min(\mathrm{RMOMT},\mathrm{RGOMO})+\mathrm{RGN2F}+\frac{\mathrm{RGOMT}-\mathrm{RGN2F}}{\mathrm{ECHZ}},\qquad \mathrm{CGOMD}=\frac{\mathrm{RGOMD}}{\mathrm{ENOX}}$$

so growth respiration divided by the efficiency gives the DOC taken up, maintenance is a 1:1 cost, and denitrification respiration `RGOMD` brings its own uptake. DOC and acetate uptake follow the respiration shares `FGOCP`, `FGOAP`; dissolved organic N and P are taken in proportion to the dissolved N:C and P:C, raised by `1/FCN` and `1/FCP` when the group is N or P poor, and capped by the group's share `FOMK` of the dissolved pool (f77src/ecosys_core/nitro.f:2174-2180). Net C added to the nonstructural pool is `CGOMC-RGOMO-RGOMD-RGN2F` (f77src/ecosys_core/nitro.f:3274). Nonstructural C, N, P move to structural biomass at `CGOMZ=TFNG*OMGR*OMC(3)` with `OMGR=0.25` h-1, split by `FL`, N and P in proportion to the nonstructural N:C and P:C (f77src/ecosys_core/nitro.f:2247-2258). Autotrophs take up CO2 (or CH4 for methanotrophs) as `CGOQC=CGOMX+CGOMD` and no organic N or P (f77src/ecosys_core/nitro.f:2181-2186).

Senescence: when `RXOMT>0`, structural biomass is broken down so that its recycled C covers the deficit, `RXMMC=min(OMC(M), FRM*RMOMC(M)/RCCC)` with `FRM=RXOMT/RMOMT`, N and P following at the active biomass ratios (f77src/ecosys_core/nitro.f:2325-2340). The recycled C `R3MMC` is emitted as CO2 (f77src/ecosys_core/nitro.f:3283); recycled N and P return to the nonstructural pool (f77src/ecosys_core/nitro.f:3279-3282); the dead remainder is humified or becomes residue (f77src/ecosys_core/nitro.f:2349-2354). Routine turnover of structural biomass is on [organic_matter_pools_and_decomposition.md](organic_matter_pools_and_decomposition.md).

## Competition for shared substrates

Every population's access to a shared pool is its share of total demand in the PREVIOUS hour, floored at `FMN=1.0E-03` (f77src/ecosys_core/nitro.f:82-83, f77src/ecosys_core/nitro.f:584-641). Shares exist for O2, NH4, NO3, NO2, N2O, H2PO4 and HPO4 in non-band and band zones, and for DOC and acetate within a complex. The totals are built after the hour: `REDIST` sums every microbial demand (`ROXYS`, `RVMX4+RINHO`, `RVMX3+RINOO`, `RVMX2`, `RVMX1`, `RIPOO`, `RIPO1` and band terms, `ROQCS`, `ROQAS`, chemodenitrification `RVMXC`) into `ROXYX`, `RNH4X` and the rest (f77src/ecosys_core/redist.f:4900-4925; residue layer at f77src/ecosys_core/redist.f:261-284), and `EXTRACT` adds the root and mycorrhizal demands (f77src/ecosys_core/extract.f:247-255, see [extract_plant_soil_exchange.md](extract_plant_soil_exchange.md)). At the start of the next hour `HOUR1` copies `*X` to `*Y` and zeroes `*X` (f77src/ecosys_core/hour1.f:1735-1762); `NITRO` reads the `*Y` totals. If there was no demand last hour, the share falls back to the population's share of active biomass `FOMA`, `FOMN` or `FOMK` times the zone's volume fraction (for example f77src/ecosys_core/nitro.f:589-593). Microbes and roots therefore compete for NH4, NO3, PO4 and O2 through the same one-hour-lagged demand ratios.

## Methane and hydrogen

Acetotrophic methanogens in each heterotrophic complex convert acetate to equal parts CO2 and CH4 (f77src/ecosys_core/nitro.f:1397-1402); their CH4 is also collected as `TCH4H=TCH4H+0.5*RGOMP` (f77src/ecosys_core/nitro.f:892). Fermenters produce acetate and H2 (`TRH2G` sums their respiration, f77src/ecosys_core/nitro.f:838). Hydrogenotrophic methanogens respire `min(1.5*H2GSX, VMXA*CH2GS/(CH2GS+H2KM))` with `H2GSX=H2GS+0.111*TRH2G` and `H2KM=0.01` g H m-3 (f77src/ecosys_core/nitro.f:1110-1113, f77src/ecosys_core/nitro.f:131); all of it becomes CH4 (f77src/ecosys_core/nitro.f:1406) and is collected in `TCH4A` (f77src/ecosys_core/nitro.f:1117).

Methanotrophs oxidize aqueous CH4 within an inner loop of `NPH` by `NPT` sub-steps, adding each sub-step's share of last hour's aqueous and gaseous CH4 transport (`RCH4L`, `RCH4F`) and of this hour's methanogenesis (`TCH4H+TCH4A`), and re-dissolving gaseous CH4 at rate `DFGS` (f77src/ecosys_core/nitro.f:1152-1205). Per sub-step, oxidation is `min(CH4S1/(1+ECHO*ECHZ), VMXA1*CCH4S1/(CCH4S1+CCK4))` with `CCK4=1.2E-03` g C m-3, and respiration is `ECHO*ECHZ` times oxidation (f77src/ecosys_core/nitro.f:1177-1181). O2 demand is `2.667*RGOMP+5.333*RVOXP` (f77src/ecosys_core/nitro.f:1214-1215). In the residue layer the gas-phase CH4 is taken from the atmospheric concentration `CCH4E` (f77src/ecosys_core/nitro.f:1157-1158).

## What NITRO exports from this side

| Export | Meaning (positive is uptake by the soil) | Source |
|---|---|---|
| `RCO2O` | net CO2 uptake: CO2 taken up by autotroph groups 1, 2 and 5 (`TRGOA`, f77src/ecosys_core/nitro.f:3427-3433) minus the CO2 respired by every group (`TRGOM`), minus denitrification CO2 (`TRGOD`), minus the CH4 carbon oxidized (`RVOXA(3)`) | f77src/ecosys_core/nitro.f:3455 |
| `RCH4O` | net CH4 uptake: CH4 oxidized plus methanotroph CH4 assimilation minus CH4 produced | f77src/ecosys_core/nitro.f:3456 |
| `RH2GO` | net H2 uptake | f77src/ecosys_core/nitro.f:3457 |
| `RUPOXO` | total O2 uptake | f77src/ecosys_core/nitro.f:3458 |
| `XOQCS`, `XOQNS`, `XOQPS`, `XOQAS` | net change of dissolved C, N, P, acetate per complex, for transport | f77src/ecosys_core/nitro.f:3474-3499 |
| `TFNQ`, `VOLQ`, `TOQCK` | temperature function, biologically active water and activity for `SOLUTE` | f77src/ecosys_core/nitro.f:3531-3532, f77src/ecosys_core/solute.f:150-151 |

`REDIST` adds `RCO2O+RCH4O` of every layer to the annual heterotrophic respiration accumulator `THRE` (f77src/ecosys_core/redist.f:3821, f77src/ecosys_core/redist.f:4678), written as the daily soil column `ECO_RH` (f77src/ecosys_core/fouts.f:340, f77src/ecosys_core/outsd.f:91; see `11_outputs_and_checkpoints/`).
