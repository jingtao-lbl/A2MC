**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `uptake.f` canopy side: clumped leaf area, boundary layer resistance, the convergence solution for canopy temperature, transpiration, evaporation of intercepted water and canopy water potential, osmotic and turgor potential, stomatal resistance versus turgor, non-convergence handling, defaults for inactive plants, growth temperature functions, chilling hours and canopy NH3 exchange
**Last verified:** 2026-11-27

# Canopy energy and water balance (`UPTAKE`, canopy side)

For every plant type present in a cell, `UPTAKE` solves one coupled problem per hour: find the canopy temperature `TKC` and canopy total water potential `PSILT` at which (a) net radiation, latent heat, sensible heat and heat storage of the canopy balance, and (b) transpiration minus root water uptake equals the change in canopy water content. The water side shares the root hydraulics documented in [root_water_uptake.md](root_water_uptake.md); this page covers the canopy side and the loop that ties them.

## Clumped leaf area and boundary layer resistance

The leaf surface area of every inclination class, canopy layer, node and branch is multiplied by the clumping factor: `SURFX=SURF*CFX` (`f77src/ecosys_core/uptake.f:171-175`), where `HOUR1` sets `CFX=CF*(1-0.025*ARLFP/AREA)` (`f77src/ecosys_core/hour1.f:2426-2427`) and `STARTQ` copies `CF` from the plant-type file's `CFI` (`f77src/ecosys_core/startq.f:61`). The same pass records `KLEAFX`, the highest node with leaf area and protein, for growth allocation (`f77src/ecosys_core/uptake.f:167-170`).

Each plant type's isothermal boundary layer resistance is the cell's canopy resistance `RAB` (from `HOUR1`, `f77src/ecosys_core/hour1.f:2998-3003`) plus a term `RACZ` for diffusion through taller canopies (`f77src/ecosys_core/uptake.f:215`). `RACZ` is computed from the radiation share `TFRADP` of all plant types taller than this one by more than the roughness height, with wind attenuation shape `ALFZ=2*TFRADP`, the canopy heights `ZC`, the cell canopy height `ZT`, displacement `ZD` and roughness `ZR`, and is bounded by `RACX=0.0278` h m-1 (`f77src/ecosys_core/uptake.f:192-205`). It is 0 when no taller canopy exists or the climate zone code `IETYP` is negative, and `RACX` when the plant type has no leaf or stalk area (`f77src/ecosys_core/uptake.f:206-214`).

## When the full solution runs

The convergence solution runs only if the main branch has emerged (`IDAY(1,NB1)` not 0), the plant type has leaf plus stalk area above `ZEROL`, it receives radiation (`FRADP>0`) and its deepest primary root is below the seeding depth (`RTDP1(1,1)>SDPTH+CDPTHZ(0)`) (`f77src/ecosys_core/uptake.f:326-329`). Otherwise the "default values" branch applies (`f77src/ecosys_core/uptake.f:883-926`):

- all canopy energy and water fluxes are zero (`f77src/ecosys_core/uptake.f:884-889`);
- `TKC=TKA` if the canopy top `ZC` is at or above the snow depth `DPTHS`, else `TKC=TKW(1)`, the temperature of the top snowpack layer (`f77src/ecosys_core/uptake.f:890-894`; `TKW` is snowpack layer temperature, `f77src/ecosys_core/redist.f:3257`), so a plant buried in snow takes the snow's temperature;
- `PSILT` is the soil water potential of the seeding layer `NG` and the osmotic, turgor and stomatal values are recomputed from it (`f77src/ecosys_core/uptake.f:898-908`);
- root potentials equal the soil potential in every layer and `UPWTR=0` (`f77src/ecosys_core/uptake.f:912-925`).

## Quantities fixed for the hour

Before iterating, `UPTAKE` relaxes last hour's canopy water potential toward zero, `PSILT=min(-1.0E-06, 0.667*PSILT)` (`f77src/ecosys_core/uptake.f:467`), and sets (`f77src/ecosys_core/uptake.f:471-491`):

| Quantity | Definition | Line |
|---|---|---|
| `HFLWC1` | heat carried by precipitation intercepted by the canopy, `FLWC*4.19*TKA` | `f77src/ecosys_core/uptake.f:471` |
| `FTHRM` | canopy long-wave emission coefficient, `EMMC*2.04E-10*FRADP*AREA` | `f77src/ecosys_core/uptake.f:472` |
| `FDTHS` | long-wave absorbed by the canopy, `(THS+THRMGX)*FRADP` | `f77src/ecosys_core/uptake.f:473` |
| `FPC` | fraction of ground occupied by the plant type: its share `ARLFS/ARLSS` of the cell's leaf plus stalk area (`f77src/ecosys_core/hour1.f:2927`) times `min(1, 0.5*ARLFC/AREA)`, or its population share, or `1/NP` | `f77src/ecosys_core/uptake.f:474-481` |
| `PAREX`, `PARHX` | latent and sensible heat conductance numerators, `FPC*AREA` and `FPC*AREA*1.25E-03` | `f77src/ecosys_core/uptake.f:482-483` |
| `CCPOLT`, `OSWT` | canopy nonstructural C+N+P concentration and its molar mass `36+840*CCPOLT` | `f77src/ecosys_core/uptake.f:484-485` |
| `VHCPX` | canopy heat capacity, `4.19*(WVPLT*VSTK+VOLWC+VOLWP)` with `WVPLT` leaf, petiole and stalk mass and `VSTK=1.0E-06/0.225` m3 g-1 | `f77src/ecosys_core/uptake.f:487-488`, `f77src/ecosys_core/uptake.f:58` |

## The convergence loop

The loop runs up to `MXN=200` iterations (`f77src/ecosys_core/uptake.f:495`, `f77src/ecosys_core/uptake.f:56`). Each iteration does the following.

**Net radiation.** With current canopy temperature `TKC1=TKCZ`, emitted long-wave `THRM1=FTHRM*TKC1**4`, net long-wave `DTHS1=FDTHS-2*THRM1` (emission from both canopy faces) and net radiation `RAD1=RADC+DTHS1`, where `RADC` is the short-wave absorbed by the canopy computed in `HOUR1` (`f77src/ecosys_core/uptake.f:504-507`, `f77src/ecosys_core/hour1.f:2757`).

**Boundary layer resistance.** `RI=max(-0.3, min(0.075, RIB*(TKA-TKC1)))` and `RA=max(RACM, 0.9*RA1, min(1.1*RA1, RAZ/(1-10*RI)))`, so `RA` can change by at most 10% per iteration and never falls below `RACM=0.00139` h m-1 (`f77src/ecosys_core/uptake.f:515-523`, `f77src/ecosys_core/uptake.f:57`). The latent and sensible conductances are `PAREC=PAREX/RA` and `PARHC=PARHX/RA` (`f77src/ecosys_core/uptake.f:524-525`).

**Osmotic and turgor potential.** The canopy dry-matter content rises as water potential falls, and the osmotic potential scales with it and with nonstructural solutes (`f77src/ecosys_core/uptake.f:534-538`):

$$\mathrm{FDMP}=0.16+\frac{0.10\,|\mathrm{PSILT}|}{0.05\,|\mathrm{PSILT}|+2.0},\qquad \mathrm{PSILO}=\frac{\mathrm{FDMP}}{0.16}\,\mathrm{OSMO}-8.3143\,T_{C1}\,\mathrm{FDMP}\,\frac{\mathrm{CCPOLT}}{\mathrm{OSWT}},\qquad \mathrm{PSILG}=\max(0,\ \mathrm{PSILT}-\mathrm{PSILO})$$

`OSMO` is the plant-type osmotic potential at zero water potential. A more negative `OSMO`, or more nonstructural C, N and P in the canopy, keeps turgor positive to a lower `PSILT`.

**Stomatal resistance.** With the plant-type shape parameter `RCS` (`f77src/ecosys_core/uptake.f:547-548`):

$$\mathrm{WFNC}=e^{\mathrm{RCS}\cdot\mathrm{PSILG}},\qquad \mathrm{RC}=\mathrm{RSMN}+(\mathrm{RSMH}-\mathrm{RSMN})\,\mathrm{WFNC}$$

`RSMN` is the full-turgor resistance from `STOMATE` ([photosynthesis_and_stomatal_resistance.md](photosynthesis_and_stomatal_resistance.md)) and `RSMH=RSMX/3600` the cuticular resistance (`f77src/ecosys_core/startq.f:70`). With `RCS<0` (the sample file has -5.0, [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162)), zero turgor gives `RC=RSMH` and high turgor gives `RC` close to `RSMN`; a more negative `RCS` opens stomata at lower turgor.

**Vapour flux.** The canopy vapour density is the saturation value at `TKC1` lowered by the canopy water potential (`f77src/ecosys_core/uptake.f:565-567`):

$$\mathrm{VPC}=\frac{2.173\times10^{-3}}{T_{C1}}\,0.61\,e^{5360\,(3.661\times10^{-3}-1/T_{C1})}\,e^{18\,\mathrm{PSILT}/(8.3143\,T_{C1})}$$

and the potential exchange is `EX=PAREC*(VPA-VPC)` (`f77src/ecosys_core/uptake.f:568`). If `EX>0` (condensation), all of it goes to the canopy surface, `EVAPC=EX*RA/(RA+RZ)`, and transpiration is zero (`f77src/ecosys_core/uptake.f:569-571`). If `EX<=0` and there is intercepted water `VOLWC`, intercepted water evaporates first, `EVAPC=max(EX*RA/(RA+RZ), -VOLWC)`, and `EX` is reduced by it (`f77src/ecosys_core/uptake.f:572-576`), with surface resistance `RZ=0.0139` h m-1 (`f77src/ecosys_core/uptake.f:57`). The remainder passes through the stomata in series with the boundary layer:

$$\mathrm{EP}=\mathrm{EX}\,\frac{\mathrm{RA}}{\mathrm{RA}+\mathrm{RC}}\qquad(\text{equivalently } \mathrm{PAREX}\,(\mathrm{VPA}-\mathrm{VPC})/(\mathrm{RA}+\mathrm{RC}))$$

(`f77src/ecosys_core/uptake.f:577`), and the latent heat flux is `EFLXC=(EP+EVAPC)*VAP` with `VAP=2465.0` (`f77src/ecosys_core/uptake.f:578`, `f77src/ecosys_core/starts.f:126`).

**Canopy temperature.** Sensible plus storage heat is `HFLXS=RAD1+EFLXC+VFLXC+HFLWC1`, where `VFLXC=EVAPC*4.19*TKC1` is the heat carried by evaporated or condensed surface water (`f77src/ecosys_core/uptake.f:579`, `f77src/ecosys_core/uptake.f:586`). The equilibrium temperature for that heat is (`f77src/ecosys_core/uptake.f:593-595`):

$$T_{CY}=\frac{T_{CX}\,\mathrm{VHCPX}+T_{KA}\,\mathrm{PARHC}+\mathrm{HFLXS}}{\mathrm{VHCPC}+\mathrm{PARHC}},\quad T_{KA}-10\le T_{CY}\le T_{KA}+10$$

with `VHCPC=VHCPX+4.19*(EVAPC+FLWC)` and `TKCX` last hour's canopy temperature. The canopy temperature moves a tenth of the way toward it, `TKCZ=TKC1+0.1*(TKCY-TKC1)` (`f77src/ecosys_core/uptake.f:604`). The variables `XC` and `IC` that look like an adaptive step are updated (`f77src/ecosys_core/uptake.f:601-609`) but `XC` is never used in the update.

**Water balance check.** When the temperature change is below 0.05 K, or on every tenth iteration (`f77src/ecosys_core/uptake.f:630`), `UPTAKE` computes root water uptake from the canopy potential adjusted for canopy height, `PSILC=PSILT-PSILH` (`f77src/ecosys_core/uptake.f:632`; [root_water_uptake.md](root_water_uptake.md)), and compares two quantities (`f77src/ecosys_core/uptake.f:679-686`):

$$\mathrm{VOLWPZ}=10^{-6}\,\mathrm{WVPLT}/\mathrm{FDMP},\quad \mathrm{DIFFZ}=\mathrm{VOLWPZ}-\mathrm{VOLWP},\quad \mathrm{DIFFU}=\mathrm{EP}-\mathrm{UPRT},\quad \mathrm{DIFF}=\left|\frac{\mathrm{DIFFU}-\mathrm{DIFFZ}}{\mathrm{UPRT}}\right|$$

`VOLWPZ` is the canopy water content implied by `PSILT` through the dry-matter content, `VOLWP` the current content, `UPRT` the total root uptake (negative for uptake). If `DIFF<5.0E-03` the hour is accepted (`f77src/ecosys_core/uptake.f:687`). Otherwise `UPTAKE` estimates the sensitivity of `PSILT` to canopy water content (`RSSZ`) and to transpiration or uptake (`RSSU`), each from the change since the previous check and capped by the inverse of the total soil-plant conductance `1/CNDT` (`f77src/ecosys_core/uptake.f:688-713`), and takes the step

$$\mathrm{DPSI}=\min(\min(\mathrm{RSSZ},\mathrm{RSSU})\,(\mathrm{DIFFU}-\mathrm{DIFFZ}),\ |\mathrm{PSILT}|),\qquad \mathrm{PSILT}\leftarrow\min(0,\ \mathrm{PSILT}+0.5\,\mathrm{DPSI})$$

(`f77src/ecosys_core/uptake.f:722`, `f77src/ecosys_core/uptake.f:746`). The cap `|PSILT|` bounds only upward steps; a downward step is not bounded.

## Convergence criteria and the final pass

| Exit | Condition | Line |
|---|---|---|
| water balance met | `DIFF<5.0E-03` at a check | `f77src/ecosys_core/uptake.f:687` |
| step small after warm-up | `NN>=30` and `abs(DPSI)<1.0E-03` | `f77src/ecosys_core/uptake.f:741` |
| iteration limit | `NN>=MXN` (200) | `f77src/ecosys_core/uptake.f:741`, `f77src/ecosys_core/uptake.f:56` |

The first time an exit is reached, `UPTAKE` sets `ICHK=1`, calls `STOMATE` again at the current canopy temperature, and continues iterating; the second exit leaves the loop (`f77src/ecosys_core/uptake.f:752-760`). The final canopy temperature becomes `TKC`, and `DTKC=TKC-TKA` is kept to start the next hour (`f77src/ecosys_core/uptake.f:768-770`). Canopy water and heat stores are then updated: `VOLWP=VOLWP+EP-UPRT`, `VOLWC=VOLWC+FLWC+EVAPC`, sensible heat `SFLXC=PARHC*(TKA-TKCZ)` and storage heat `HFLXC` (`f77src/ecosys_core/uptake.f:830-834`).

**Non-convergence.** If the loop ends at `MXN`, the message `CONVERGENCE FOR WATER UPTAKE NOT ACHIEVED ON` is written with `IYRC,I,J,NX,NY,NZ` (`f77src/ecosys_core/uptake.f:775-777`). If in addition `DIFF>0.5`, the plant type's energy and water fluxes are zeroed, its canopy temperature reset to `TKA+DTKC`, `PSILT` set to the seeding-layer soil potential and `UPWTR` to zero (`f77src/ecosys_core/uptake.f:778-816`); with `DIFF<=0.5` the last iterate is kept.

## Growth temperature functions and daily minimum water potential

Before emergence the growth temperature is the surface soil temperature, afterwards the canopy temperature (`f77src/ecosys_core/uptake.f:931-938`). With the thermal-adaptation offset `OFFST` ([photosynthesis_and_stomatal_resistance.md](photosynthesis_and_stomatal_resistance.md)) and the same inactivation term as in `STOMATE` (`f77src/ecosys_core/uptake.f:952-962`):

$$\mathrm{TFN3}=\frac{e^{25.229-62500/RT_G}}{A(T_G)},\qquad \mathrm{TFN4}(L)=\frac{e^{25.229-62500/RT_S(L)}}{A(T_S(L))},\qquad T_G=T_{KG}+\mathrm{OFFST},\ T_S=T_{KS}(L)+\mathrm{OFFST}$$

`TFN3` scales canopy growth and the dehardening counter in `GROSUB`, and is written as the daily `TEMP_STRESS` column ([plant_daily_columns.md](../11_outputs_and_checkpoints/plant_daily_columns.md)); `TFN4` scales root growth in `GROSUB` and root nutrient uptake here ([root_nutrient_and_oxygen_uptake.md](root_nutrient_and_oxygen_uptake.md)). `PSILZ=min(PSILZ, PSILT)` tracks the day's minimum canopy water potential (`f77src/ecosys_core/uptake.f:964`), output as `MIN_LWP`.

## Chilling hours

`CHILL` rises by one per hour while the canopy is colder than the plant-type chilling temperature `CTC`, to at most 24, and falls by one otherwise (`f77src/ecosys_core/uptake.f:971-975`). Its intended use, a reduction of CO2 fixation, is commented out (`f77src/ecosys_core/stomate.f:157`); see [index.md](index.md), surprise 1.

## Canopy NH3 exchange

For each branch with leaf area and mass (`f77src/ecosys_core/uptake.f:993-996`), the NH3 concentration in canopy water is `CNH3P=max(0, FNH3P*CZPOLB/SNH3P)` with `FNH3P=1.0E-04*FDMP` and the temperature-dependent solubility `SNH3P=SNH3X*EXP(0.513-0.0171*TCC)`, `SNH3X=2.852E+02` (`f77src/ecosys_core/uptake.f:991-997`, `f77src/ecosys_core/uptake.f:59`). The branch flux follows the concentration difference through boundary layer plus stomatal resistance, scaled by the branch's leaf share, and is bounded to a tenth of the branch's nonstructural N either way (`f77src/ecosys_core/uptake.f:998-1002`):

$$\mathrm{RNH3B}=\mathrm{clip}\left(\frac{\mathrm{CNH3E}-\mathrm{CNH3P}}{\mathrm{RA}+\mathrm{RC}}\,\mathrm{FRADP}\,\mathrm{AREA}\,\frac{\mathrm{ARLFB}}{\mathrm{ARLFP}},\ \pm0.1\,\mathrm{ZPOOLB}\right)$$

Stomatal closure (`RC` toward `RSMH`) therefore also slows NH3 exchange.

## Hand-off to the canopy air and the outputs

`TLEC` and `TSHC` accumulate `EFLXC*RA` and `SFLXC*RA` over plant types (`f77src/ecosys_core/uptake.f:2739-2740`); `HOUR1` copies them to `TLEX` and `TSHX` (`f77src/ecosys_core/hour1.f:3013`), from which `WATSUB` sets next hour's canopy air vapour pressure and temperature (`f77src/ecosys_core/watsub.f:538-540`; [03_soil_water_and_energy](../03_soil_water_and_energy/index.md)). The hourly outputs `PSI_CAN` (`PSILT`), `TURG_CAN` (`PSILG`), `STOM_RSC` (`RC`), `BLYR_RSC` (`RA`) and `TRANSPN` (`EP`) are documented in [hourly_outputs.md](../11_outputs_and_checkpoints/hourly_outputs.md).

## Hard-coded constants on this page

| Name | Value | Where | What it controls |
|---|---|---|---|
| `MXN` | 200 | `f77src/ecosys_core/uptake.f:56` | iteration limit |
| `DIFFX`, `DIFFY` | 1.0E-09, 0.5E-02 | `f77src/ecosys_core/uptake.f:56` | declared acceptance criteria; not used |
| `RACM`, `RACX` | 0.00139, 0.0278 h m-1 | `f77src/ecosys_core/uptake.f:57` | minimum `RA`; maximum added resistance `RACZ` |
| `RZ` | 0.0139 h m-1 | `f77src/ecosys_core/uptake.f:57` | surface resistance for evaporation of intercepted water |
| `DSTK`, `VSTK` | 0.225 Mg m-3, `1.0E-06/DSTK` | `f77src/ecosys_core/uptake.f:58` | stalk density and specific volume in the canopy heat capacity |
| `EMMC` | 0.97 | `f77src/ecosys_core/uptake.f:59` | canopy emissivity |
| `SNH3X` | 2.852E+02 | `f77src/ecosys_core/uptake.f:59` | NH3 solubility at 25 degrees C |
| `0.667` | | `f77src/ecosys_core/uptake.f:467` | hourly relaxation of `PSILT` toward 0 before solving |
| `0.16`, `0.10`, `0.05`, `2.0` | | `f77src/ecosys_core/uptake.f:535` | canopy dry-matter content versus water potential |
| `36`, `840` | | `f77src/ecosys_core/uptake.f:485` | molar mass of canopy nonstructural solutes |
| `0.9`, `1.1` | | `f77src/ecosys_core/uptake.f:521` | per-iteration bounds on `RA` change |
| `0.1` | | `f77src/ecosys_core/uptake.f:604` | canopy temperature relaxation per iteration |
| plus or minus 10 K | | `f77src/ecosys_core/uptake.f:595` | bound of canopy temperature around air temperature |
| `0.05` K, every 10th | | `f77src/ecosys_core/uptake.f:630` | when the water balance is checked |
| `5.0E-03`, 30, `1.0E-03` | | `f77src/ecosys_core/uptake.f:687`, `f77src/ecosys_core/uptake.f:741` | acceptance criteria |
| `0.5` | | `f77src/ecosys_core/uptake.f:746`, `f77src/ecosys_core/uptake.f:778` | `PSILT` step factor; error above which fluxes are zeroed on non-convergence |
| `62500`, `25.229` | | `f77src/ecosys_core/uptake.f:956`, `f77src/ecosys_core/uptake.f:962` | activation energy and scale of `TFN3`, `TFN4` |
| `24` | | `f77src/ecosys_core/uptake.f:972` | maximum `CHILL` |
| `VAP` | 2465.0 | `f77src/ecosys_core/starts.f:126` | latent heat of evaporation |

## Plant-type parameters acting on this page

| Parameter | Record | Role here | Citation |
|---|---|---|---|
| [`OSMO`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | canopy osmotic potential at zero water potential; sets `PSILO` and so turgor `PSILG` | `f77src/ecosys_core/uptake.f:536` |
| [`RCS`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | shape of stomatal resistance versus turgor | `f77src/ecosys_core/uptake.f:547` |
| [`RSMX`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | cuticular resistance, `RSMH=RSMX/3600`; `RC` at zero turgor | `f77src/ecosys_core/uptake.f:548`, `f77src/ecosys_core/startq.f:70` |
| [`CFI`](../02_inputs_and_initialization/plant_type_file.md#record-7-canopy-geometry-readqf130-131-comments-readqf119-121) | 7 | clumping factor; `SURFX` for `STOMATE` | `f77src/ecosys_core/uptake.f:173`, `f77src/ecosys_core/startq.f:61` |
| [`ZTYPI`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | `OFFST` in `TFN3` and `TFN4` | `f77src/ecosys_core/uptake.f:952`, `f77src/ecosys_core/uptake.f:958` |
| [`CTC`](../02_inputs_and_initialization/plant_type_file.md#record-4-phenology-rates-readqf111-112-comments-readqf102-109) | 4 | threshold of the `CHILL` counter (no effect on CO2 fixation at this commit) | `f77src/ecosys_core/uptake.f:971` |
| every photosynthesis parameter of record 2 | 2 | through `RSMN` in `RC` | `f77src/ecosys_core/uptake.f:548` |
| root parameters of record 9 | 9 | through the root uptake term in the water balance check | `f77src/ecosys_core/uptake.f:646-657` |
