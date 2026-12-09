**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `stomate.f`: canopy CO2 and intercellular CO2, temperature functions, rubisco and PEP carboxylase kinetics, the phenology gate and N, P and dehardening feedback, C3 and C4 carboxylation and electron transport per leaf node, and the minimum canopy stomatal resistance `RSMN` passed to the canopy energy balance
**Last verified:** 2026-11-27

# Photosynthesis capacity and minimum stomatal resistance (`STOMATE`)

`STOMATE(I,J,NZ,NY,NX)` is called for one plant type `NZ` in one cell (`f77src/ecosys_core/stomate.f:2`). It has two products. The first is a set of per-node carboxylation and electron-transport capacities (`VCGRO`, `VGRO`, `ETGRO`, `CBXN`, `COMPL` for C3; `VCGR4`, `VGRO4`, `ETGR4`, `CBXN4` for C4) and feedback factors (`FDBK`, `FDBKX`, `FDBK4`) that `GROSUB` later uses to compute the actual CO2 fixation (`f77src/ecosys_core/grosub.f:738`, `f77src/ecosys_core/grosub.f:899-900`, `f77src/ecosys_core/grosub.f:1157-1164`). The second is the minimum canopy stomatal resistance `RSMN`, the resistance at full turgor that `UPTAKE` uses in the canopy energy balance (`f77src/ecosys_core/stomate.f:598`, `f77src/ecosys_core/uptake.f:548`). The CO2 fixation total `CH2O` accumulated here is used only to derive `RSMN` (`f77src/ecosys_core/stomate.f:592-598`); it is not the canopy's gross photosynthesis, which `GROSUB` computes separately.

`UPTAKE` calls `STOMATE` first with the canopy temperature estimate `TKCZ=TKA+DTKC` (current air temperature plus last hour's canopy-air difference, `f77src/ecosys_core/uptake.f:235-236`) and a second time with the canopy temperature reached at the first convergence of the energy balance (`f77src/ecosys_core/uptake.f:752-757`).

## Hard-coded constants

| Name | Value | Where | What it controls |
|---|---|---|---|
| `QNTM` | 0.45 | `f77src/ecosys_core/stomate.f:37` | quantum efficiency, umol e- per umol PAR (comment `f77src/ecosys_core/stomate.f:24`); initial slope of the light response |
| `CURV` | 0.70 | `f77src/ecosys_core/stomate.f:37` | curvature of electron transport versus PAR (`CURV2=2*CURV`, `CURV4=4*CURV`) |
| `ELEC3`, `ELEC4` | 4.5, 3.0 | `f77src/ecosys_core/stomate.f:38` | electrons required per CO2 fixed by rubisco and by PEP carboxylase |
| `CNKI`, `CPKI` | 1.0E+02, 1.0E+03 | `f77src/ecosys_core/stomate.f:39` | nonstructural N and P inhibition constants on rubisco (g N or P per g C, comment `f77src/ecosys_core/stomate.f:28`) |
| `RSMY` | 2.78E-03 h m-1 | `f77src/ecosys_core/stomate.f:40` | lower bound on `RSMN` (comment calls it minimum stomatal resistance for CO2, `f77src/ecosys_core/stomate.f:29`; it bounds the value after conversion to water vapour, `f77src/ecosys_core/stomate.f:598`) |
| `ATRPZ` | 276.9 h | `f77src/ecosys_core/stomate.f:40` | hours to full spring dehardening of evergreens; full recovery at `0.9*ATRPZ` |
| `COMP4` | 0.5 uM | `f77src/ecosys_core/stomate.f:41` | C4 CO2 compensation point |
| `FDML`, `FBS`, `FMP` | 6.0, `0.2*FDML`, `0.8*FDML` | `f77src/ecosys_core/stomate.f:41` | leaf water content (g H2O per g C) and its bundle-sheath and mesophyll shares, used to convert C4 pools to concentrations |
| `C4KI` | 5.0E+06 uM | `f77src/ecosys_core/stomate.f:42` | inhibition constant of mesophyll C4 nonstructural C on PEP carboxylase |
| `FLG4Y(0:5)` | 336, 672, 672, 672, 672, 672 h | `f77src/ecosys_core/stomate.f:43` | hours without grain fill that terminate an annual, indexed by `IWTYP` |
| Arrhenius terms | `26.237-65000/RT`, `24.220-60000/RT`, `17.362-43000/RT`; inactivation `197500`, `222500`, `710.0*T` | `f77src/ecosys_core/stomate.f:108-113` | temperature responses of carboxylation, oxygenation and electron transport |
| Km temperature terms | `16.136-40000/RT`, `8.067-20000/RT` | `f77src/ecosys_core/stomate.f:120-121` | temperature responses of the rubisco Km for CO2 and O2 |
| CO2 and O2 solubility | `EXP(-2.621-0.0317*TC)`, `EXP(-6.175-0.0211*TC)` | `f77src/ecosys_core/stomate.f:89-90` | uM per umol mol-1 at canopy temperature |
| canopy CO2 band | `CO2E` plus or minus 200 | `f77src/ecosys_core/stomate.f:67-68` | bounds canopy air CO2 around atmospheric CO2 |
| `10.5` | | `f77src/ecosys_core/stomate.f:271`, `f77src/ecosys_core/stomate.f:419`, `f77src/ecosys_core/stomate.f:472` | compensation-point term in the carboxylation efficiency |
| `0.641` | | `f77src/ecosys_core/stomate.f:598` | converts a CO2 resistance to a water vapour resistance (the inverse of 1.56) |

## Step 1: canopy air and intercellular CO2

The canopy boundary layer resistance to CO2 is corrected for stability with a Richardson number bounded to the range -0.3 to 0.075 (`f77src/ecosys_core/stomate.f:56-57`):

$$RI=\max(-0.3,\min(0.075,\ \mathrm{RIB}\,(T_{KA}-T_{KCZ}))),\qquad \mathrm{RAC}=1.34\,\max(5.56\times10^{-3},\ \mathrm{RAZ}/(1-10\,RI))$$

where `RAZ` is the plant type's isothermal boundary layer resistance from `UPTAKE` (`f77src/ecosys_core/uptake.f:215`). Air molar density is `FMOL=1.2194E+04/TKCZ` (`f77src/ecosys_core/stomate.f:58`). Canopy air CO2 `CO2Q` is atmospheric CO2 `CO2E` minus the effect of last hour's net canopy and soil CO2 flux `CNETX`, bounded to 200 umol mol-1 either side of `CO2E` (`f77src/ecosys_core/stomate.f:65-68`; `CNETX` is set in `HOUR1`, `f77src/ecosys_core/hour1.f:3010`). The intercellular CO2 is a fixed fraction of it (`f77src/ecosys_core/stomate.f:77`):

$$\mathrm{CO2I}=\mathrm{FCO2}\cdot\mathrm{CO2Q}$$

`FCO2` is the plant-type file's intercellular to atmospheric CO2 ratio. Everything that follows runs only when the sun is up and the plant type has leaf area (`SSIN>0` and `ARLFP>ZEROP`, `f77src/ecosys_core/stomate.f:78-79`); otherwise `RSMN` is set to the cuticular resistance `RSMH` (`f77src/ecosys_core/stomate.f:599-600`).

## Step 2: dissolved CO2 and O2 and the CO2 gradient

With canopy temperature `TCCZ` in degrees C, the solubilities are `SCO2=EXP(-2.621-0.0317*TCCZ)` and `SO2=EXP(-6.175-0.0211*TCCZ)`, and the intercellular aqueous concentrations are `CO2L=CO2I*SCO2` and `O2L=O2I*SO2` (`f77src/ecosys_core/stomate.f:88-92`). `O2I` is fixed by photosynthetic type in `STARTQ`: 2.10E+05 for `ICTYP=3` and 3.96E+05 otherwise (`f77src/ecosys_core/startq.f:76-80`). The air-to-leaf CO2 difference used later for `RSMN` is `DCO2=FMOL*(CO2Q-CO2I)` (`f77src/ecosys_core/stomate.f:93`).

## Step 3: temperature functions with the thermal-adaptation offset

All three rate functions use the canopy temperature shifted by `OFFST` (`f77src/ecosys_core/stomate.f:107`), which `STARTQ` sets from the plant-type thermal zone as `OFFST=2.667*(2.5-ZTYP)` (`f77src/ecosys_core/startq.f:283`) and `WTHR` recomputes when `ZTYP` drifts under transient climate change (`f77src/ecosys_core/wthr.f:369-370`). With $T=T_{KCZ}+\mathrm{OFFST}$ and $RT=8.3143\,T$ (`f77src/ecosys_core/stomate.f:107-109`):

$$A=1+e^{(197500-710T)/RT}+e^{(710T-222500)/RT},\quad \mathrm{TFN1}=\frac{e^{26.237-65000/RT}}{A},\ \mathrm{TFN2}=\frac{e^{24.220-60000/RT}}{A},\ \mathrm{TFNE}=\frac{e^{17.362-43000/RT}}{A}$$

for carboxylation, oxygenation and electron transport (`f77src/ecosys_core/stomate.f:110-113`); each is 1 at 25 degrees C by the comment (`f77src/ecosys_core/stomate.f:99-100`). An arctic plant type (`ZTYPI=1`) has `OFFST=4.0`, so its rates are evaluated as if the canopy were 4 K warmer.

## Step 4: rubisco Michaelis-Menten constants

The plant-type Km values are scaled by temperature and the CO2 Km is raised by competitive O2 inhibition (`f77src/ecosys_core/stomate.f:120-122`):

$$\mathrm{XKCO2L}=\mathrm{XKCO2}\,e^{16.136-40000/RT},\quad \mathrm{XKO2L}=\mathrm{XKO2}\,e^{8.067-20000/RT},\quad \mathrm{XKCO2O}=\mathrm{XKCO2L}\,(1+\mathrm{O2L}/\mathrm{XKO2L})$$

These temperature functions carry no high- or low-temperature inactivation term.

## Step 5: per-branch gate and feedback factors

For each branch `NB` (`f77src/ecosys_core/stomate.f:126`) CO2 fixation is allowed only if the plant type has evergreen phenology `IWTYP=0`, or the branch has met its leaf-out hour requirement (`VRNS>=VRNL`), or it has not yet met its leaf-off requirement (`VRNF<VRNX`) (`f77src/ecosys_core/stomate.f:134-136`). A branch that fails the gate gets `FDBK=0` and zero carboxylation capacity on every node (`f77src/ecosys_core/stomate.f:572-578`), and `GROSUB` skips CO2 fixation for any branch with `FDBK=0` (`f77src/ecosys_core/grosub.f:738`). `VRNL` and `VRNX` come from the plant-type `VRNLI` and `VRNXI` (`f77src/ecosys_core/readq.f:586-594`).

On a branch that passes, three factors are combined into `FDBK`:

1. **N and P feedback** from the branch's nonstructural C, N and P concentrations (`f77src/ecosys_core/stomate.f:144-151`): $\mathrm{FDBK}=\min\left(\frac{C_N}{C_N+C_C/\mathrm{CNKI}},\ \frac{C_P}{C_P+C_C/\mathrm{CPKI}}\right)$ with $C_C,C_N,C_P$ = `CCPOLB`, `CZPOLB`, `CPPOLB`; 1 if there is no nonstructural C. Accumulated sugar relative to N or P lowers carboxylation.
2. **Chilling**: the reduction `FDBK/(1+0.25*CHILL)` is commented out (`f77src/ecosys_core/stomate.f:157`), so chilling hours have no effect here.
3. **Spring dehardening of evergreens**: if `IWTYP` is not 0 and `IBTYP>=2`, `FDBK` is multiplied by `min(1, max(0, ATRP/(0.9*ATRPZ)))` (`f77src/ecosys_core/stomate.f:164-167`), where `ATRP` is an hour counter weighted by `TFN3`, the canopy temperature function, and accumulated in `GROSUB` (`f77src/ecosys_core/grosub.f:3983-3984`, `f77src/ecosys_core/grosub.f:4157`). Full capacity returns after about 249 `TFN3`-weighted hours since leaf-out. A plant type with `IWTYP=0` is not dehardened, whatever its `IBTYP`.
4. **Termination of annuals**: for `ISTYP=0` after grain fill has started, `FDBKX=max(0, 1-FLG4/FLG4Y(IWTYP))`, else 1, and `FDBK` is multiplied by it (`f77src/ecosys_core/stomate.f:175-181`).

## Step 6: leaf protein density per node

For each of the 25 nodes `K` of a living branch (`IDTHB=0`, `f77src/ecosys_core/stomate.f:196-197`), the leaf protein surficial density is `WSDN=WSLF/ARLF` (protein mass over leaf area) when both are positive, else 0 (`f77src/ecosys_core/stomate.f:198-203`). Nodes with `WSDN<=ZERO` get zero capacity (`f77src/ecosys_core/stomate.f:566-569`). All enzyme and chlorophyll densities below are fractions of `WSDN`, so leaf N status (through leaf protein) scales capacity linearly.

## Step 7a: C3 carboxylation (`ICTYP` not 4)

Rubisco and chlorophyll densities are `VCDN=RUBP*WSDN` and `ETDN=CHL*WSDN` (`f77src/ecosys_core/stomate.f:433-434`). Then (`f77src/ecosys_core/stomate.f:450-456`):

$$\mathrm{VCGRO}=\mathrm{VCMX}\,\mathrm{TFN1}\,\mathrm{VCDN},\quad \mathrm{VOGRO}=\mathrm{VOMX}\,\mathrm{TFN2}\,\mathrm{VCDN},\quad \mathrm{COMPL}=\frac{0.5\,\mathrm{O2L}\,\mathrm{VOGRO}\,\mathrm{XKCO2L}}{\mathrm{VCGRO}\,\mathrm{XKO2L}}$$

$$\mathrm{VGRO}=\max\left(0,\ \mathrm{VCGRO}\,\frac{\mathrm{CO2L}-\mathrm{COMPL}}{\mathrm{CO2L}+\mathrm{XKCO2O}}\right)$$

`COMPL` is the CO2 compensation point; because `VOGRO/VCGRO=(VOMX*TFN2)/(VCMX*TFN1)`, it depends on the ratio of the two plant-type activities and not on leaf protein. The light-saturated electron transport and the carboxylation efficiency are (`f77src/ecosys_core/stomate.f:469-472`):

$$\mathrm{ETGRO}=\mathrm{ETMX}\,\mathrm{TFNE}\,\mathrm{ETDN},\qquad \mathrm{CBXN}=\max\left(0,\ \frac{\mathrm{CO2L}-\mathrm{COMPL}}{\mathrm{ELEC3}\,\mathrm{CO2L}+10.5\,\mathrm{COMPL}}\right)$$

For each canopy layer, leaf inclination `N` and azimuth `M` with clumped leaf area `SURFX>0` (`f77src/ecosys_core/stomate.f:479-486`), sunlit leaves use the direct PAR flux and shaded leaves the diffuse flux. Electron transport follows a non-rectangular hyperbola (`f77src/ecosys_core/stomate.f:501-504`, shaded `f77src/ecosys_core/stomate.f:542-545`):

$$P_X=\mathrm{QNTM}\cdot\mathrm{PAR},\quad P_J=P_X+\mathrm{ETGRO},\quad \mathrm{ETLF}=\frac{P_J-\sqrt{P_J^2-4\,\mathrm{CURV}\,P_X\,\mathrm{ETGRO}}}{2\,\mathrm{CURV}},\quad \mathrm{EGRO}=\mathrm{ETLF}\cdot\mathrm{CBXN}$$

and the rate is the smaller of the CO2-limited and light-limited rates times the feedback, weighted by the clumped leaf area and by the fraction of direct (`TAUS`) or diffuse (`TAU0`) radiation reaching the layer (`f77src/ecosys_core/stomate.f:516-517`, `f77src/ecosys_core/stomate.f:557-558`):

$$V_L=\min(\mathrm{VGRO},\mathrm{EGRO})\cdot\mathrm{FDBK},\qquad \mathrm{CH2O}\mathrel{+}=V_L\cdot\mathrm{SURFX}\cdot\tau$$

## Step 7b: C4 carboxylation (`ICTYP=4`)

The C4 path differs in four ways (`f77src/ecosys_core/stomate.f:216-419`).

- **Feedback**: mesophyll and bundle-sheath C4 nonstructural C concentrations are `CC4M=max(0, 0.021E+09*CPOOL4/(WGLF*FMP))` and `CCBS=max(0, 0.083E+09*CO2B/(WGLF*FBS))` (`f77src/ecosys_core/stomate.f:226-229`), and the feedback is `FDBK4=FDBKX/(1+CC4M/C4KI)` (`f77src/ecosys_core/stomate.f:230-231`). The branch `FDBK` (N and P feedback, dehardening) is not applied to C4 fixation.
- **PEP carboxylation** at the mesophyll: `VCDN4=PEPC*WSDN`, `ETDN4=CHL4*WSDN` (`f77src/ecosys_core/stomate.f:241-242`), `VCGR4=VCMX4*TFN1*VCDN4`, `VGRO4=max(0, VCGR4*(CO2L-COMP4)/(CO2L+XKCO24))` (`f77src/ecosys_core/stomate.f:254-256`), `ETGR4=ETMX*TFNE*ETDN4` and `CBXN4=max(0, (CO2L-COMP4)/(ELEC4*CO2L+10.5*COMP4))` (`f77src/ecosys_core/stomate.f:269-271`).
- **Rate**: the same hyperbola and minimum, `VL=min(VGRO4, EGRO4)*FDBK4`, accumulated into `CH2O` (`f77src/ecosys_core/stomate.f:300-316`, `f77src/ecosys_core/stomate.f:343-359`). Only PEP carboxylation contributes to `CH2O` and therefore to `RSMN`.
- **Bundle-sheath rubisco**: after the layer loop, the C3 quantities `VCGRO`, `VGRO`, `COMPL`, `ETGRO` and `CBXN` are also computed for C4 plants, with `CHL` read as bundle-sheath chlorophyll and the bundle-sheath CO2 `CCBS` in place of `CO2L` (`f77src/ecosys_core/stomate.f:381-419`). They are stored for `GROSUB`, not used here.

## Step 8: minimum canopy stomatal resistance

After all branches (`f77src/ecosys_core/stomate.f:580`), the resistance that would deliver the computed fixation across the air-to-leaf CO2 difference is (`f77src/ecosys_core/stomate.f:592-598`):

$$\mathrm{RSX}=\frac{\mathrm{FRADP}\cdot\mathrm{DCO2}\cdot\mathrm{AREA}}{3600\,\mathrm{CH2O}}\ \ (\text{CO}_2,\ \mathrm{h\,m^{-1}}),\qquad \mathrm{RSMN}=\min(\mathrm{RSMH},\ \max(\mathrm{RSMY},\ 0.641\,\mathrm{RSX}))$$

with `RSX=1.56*RSMH` if `CH2O` is not positive (`f77src/ecosys_core/stomate.f:596`). `FRADP` is the plant type's share of radiation and `AREA` the cell's ground area. `RSMH=RSMX/3600` is the cuticular resistance from the plant-type file (`f77src/ecosys_core/startq.f:70`). `RSMN` is therefore the stomatal resistance at full turgor that lets CO2 diffuse in at exactly the rate the leaves can fix it with the intercellular ratio `FCO2`; `UPTAKE` raises it toward `RSMH` as turgor falls (`f77src/ecosys_core/uptake.f:547-548`).

**Consequences for calibration.** Anything that raises `CH2O` (higher `VCMX`, `ETMX`, `RUBP`, `CHL`, leaf protein, warmer `OFFST`, lower `XKCO2`) lowers `RSMN` and so raises transpiration and lowers canopy water potential in the same hour, down to the floor `RSMY`. `FCO2` acts twice: a higher ratio raises `CO2L` and `CH2O` but shrinks `DCO2=FMOL*(CO2Q-CO2I)` in proportion to `1-FCO2`, which lowers `RSX`; both lower `RSMN`. `RSMX` caps `RSMN` from above, so a plant type whose computed `RSX*0.641` exceeds `RSMH` transpires at its cuticular resistance.

## How `GROSUB` uses these quantities (interface only)

`GROSUB` recomputes CO2 fixation per node with an iterative intercellular CO2 solution that uses `VCGRO`, `COMPL`, `XKCO2O` and `FDBK` from this routine together with a leaf stomatal conductance (`f77src/ecosys_core/grosub.f:1157-1170`), bounds the leaf resistance between `RCMN=1.560E+01` and `RCMX=1.56*RSMX` (`f77src/ecosys_core/grosub.f:77`, `f77src/ecosys_core/grosub.f:808-809`, `f77src/ecosys_core/startq.f:71`), and applies the turgor function `WFNC=EXP(RCS*PSILG)` except for bryophytes, for which `WFNC=1` (`f77src/ecosys_core/grosub.f:433-438`). Those steps are documented in [carbon_balance_and_respiration.md](../09a_plant_growth_phenology_and_carbon/carbon_balance_and_respiration.md).

## Plant-type parameters read in `stomate.f`

| Parameter | Record | Role here | Citation |
|---|---|---|---|
| [`VCMX`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | specific rubisco carboxylase activity (file value times 2.5 on read); `VCGRO` | `f77src/ecosys_core/stomate.f:399`, `f77src/ecosys_core/stomate.f:450` |
| [`VOMX`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | specific rubisco oxygenase activity (times 2.5); `VOGRO`, hence `COMPL` | `f77src/ecosys_core/stomate.f:400`, `f77src/ecosys_core/stomate.f:451-453` |
| [`VCMX4`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | specific PEP carboxylase activity (times 2.5); C4 only | `f77src/ecosys_core/stomate.f:254` |
| [`XKCO2`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | rubisco Km for CO2; `XKCO2L`, `XKCO2O`, `COMPL` | `f77src/ecosys_core/stomate.f:120-122` |
| [`XKO2`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | rubisco Km for O2; O2 inhibition of carboxylation and `COMPL` | `f77src/ecosys_core/stomate.f:121-122` |
| [`XKCO24`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | PEP carboxylase Km for CO2; C4 only | `f77src/ecosys_core/stomate.f:256` |
| [`RUBP`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | fraction of leaf protein in rubisco; `VCDN` | `f77src/ecosys_core/stomate.f:381`, `f77src/ecosys_core/stomate.f:433` |
| [`PEPC`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | fraction of leaf protein in PEP carboxylase; C4 only | `f77src/ecosys_core/stomate.f:241` |
| [`ETMX`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | specific chlorophyll activity (times 2.5); `ETGRO`, `ETGR4` | `f77src/ecosys_core/stomate.f:269`, `f77src/ecosys_core/stomate.f:417`, `f77src/ecosys_core/stomate.f:469` |
| [`CHL`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | fraction of leaf protein in chlorophyll (mesophyll for C3, bundle sheath for C4); `ETDN` | `f77src/ecosys_core/stomate.f:382`, `f77src/ecosys_core/stomate.f:434` |
| [`CHL4`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | fraction of leaf protein in mesophyll chlorophyll; C4 only | `f77src/ecosys_core/stomate.f:242` |
| [`FCO2`](../02_inputs_and_initialization/plant_type_file.md#record-2-photosynthesis-readqf88-91-comments-readqf79-86) | 2 | intercellular to canopy air CO2 ratio; `CO2I`, `CO2L`, `DCO2` | `f77src/ecosys_core/stomate.f:77` |
| [`ICTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 4 selects the C4 path, anything else C3; also sets `O2I` in `STARTQ` | `f77src/ecosys_core/stomate.f:216`, `f77src/ecosys_core/startq.f:76-80` |
| [`IWTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 0 bypasses the leaf-out and leaf-off gate; non-zero enables dehardening; indexes `FLG4Y` | `f77src/ecosys_core/stomate.f:134`, `f77src/ecosys_core/stomate.f:164`, `f77src/ecosys_core/stomate.f:177` |
| [`IBTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 2 or 3 (with `IWTYP` not 0) enables spring dehardening | `f77src/ecosys_core/stomate.f:164` |
| [`ISTYP`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | 0 (annual) enables termination after grain fill | `f77src/ecosys_core/stomate.f:175` |
| [`ZTYPI`](../02_inputs_and_initialization/plant_type_file.md#record-1-functional-type-flags-readqf72-75-comments-readqf57-70) | 1 | sets `OFFST=2.667*(2.5-ZTYP)`, the shift of all three temperature functions | `f77src/ecosys_core/startq.f:282-283`, `f77src/ecosys_core/stomate.f:107` |
| [`VRNLI`, `VRNXI`](../02_inputs_and_initialization/plant_type_file.md#record-4-phenology-rates-readqf111-112-comments-readqf102-109) | 4 | per-branch leaf-out and leaf-off hour requirements `VRNL`, `VRNX` in the branch gate | `f77src/ecosys_core/stomate.f:135-136` |
| [`RSMX`](../02_inputs_and_initialization/plant_type_file.md#record-13-water-relations-readqf164-comments-readqf160-162) | 13 | cuticular resistance; `RSMH=RSMX/3600` is the upper bound of `RSMN` and its night value | `f77src/ecosys_core/stomate.f:596-600`, `f77src/ecosys_core/startq.f:70` |
| [`CFI`](../02_inputs_and_initialization/plant_type_file.md#record-7-canopy-geometry-readqf130-131-comments-readqf119-121) | 7 | clumping factor, through `SURFX=SURF*CFX` set in `UPTAKE` | `f77src/ecosys_core/uptake.f:173`, `f77src/ecosys_core/stomate.f:517` |

The machine-readable field definitions are in `../../ecosys_input_fields_8e15619.yaml` under `file_kinds.plant_type`.
