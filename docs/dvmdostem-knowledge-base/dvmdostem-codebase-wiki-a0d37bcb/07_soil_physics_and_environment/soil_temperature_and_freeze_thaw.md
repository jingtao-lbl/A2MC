**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** How the snow, soil and rock column temperature is solved each day: the Stefan freeze and thaw front algorithm, the finite-difference temperature update, layer thermal properties, boundary conditions, and how active layer depth and the thawed fraction are derived.
**Last verified:** 2026-11-19

# Soil temperature and freeze-thaw

## 1. Where the thermal step sits in a day

The thermal step is `Soil_Env::updateDailyGroundT(tdrv, dayl)` (src/Soil_Env.cpp:250). It is called once per day from the daily loop of `Cohort::updateMonthly_Env` (src/Cohort.cpp:630), after the canopy routines and before the snow mass update (src/Cohort.cpp:632) and the soil moisture update (src/Cohort.cpp:639). The comment at the call site gives the reason for the order: hydrology is done separately for snow and soil, but the thermal process is solved for one continuous column, so the thermal process including phase change is carried out before the hydrological process (src/Cohort.cpp:623-626).

The driving temperature `tdrv` is the daily air temperature `edall->d_atms.ta` (src/Cohort.cpp:620).

Inside `updateDailyGroundT` the order is fixed:

| Step | What happens | Where |
|---|---|---|
| 1 | Surface temperature is set to `tdrv * ed->d_soid.nfactor` | src/Soil_Env.cpp:251-252 |
| 2 | If the top layer is soil, the soil surface radiation and evaporation are computed, and the snow reflection and sublimation fluxes are zeroed | src/Soil_Env.cpp:254-258 |
| 3 | The number of sub-steps `nstep` is chosen (1 or 24) | src/Soil_Env.cpp:261-272 |
| 4 | `stefan.initpce()` zeroes the phase-change energy of every layer | src/Soil_Env.cpp:280, src/Stefan.cpp:13-21 |
| 5 | For each sub-step: `stefan.updateFronts` (conditionally), then `ground->setFstLstFrontLayers()`, then `tempupdator.updateTemps`, then `ground->checkWaterValidity()` | src/Soil_Env.cpp:282-303 |
| 6 | `ground->updateWholeFrozenStatus()` sets the whole-column state | src/Soil_Env.cpp:305 |
| 7 | Root-zone temperature and thaw flag, the unfrozen column thickness and the permafrost flag are derived | src/Soil_Env.cpp:307-309 |
| 8 | Fronts are copied to the environment data and the active layer depth is derived | src/Soil_Env.cpp:311 |

So within every sub-step the Stefan front algorithm runs first and moves the fronts and the ice and liquid partition; the temperature update runs second and uses the front positions as internal boundaries.

## 2. Surface boundary: the n-factor

The upper boundary temperature is the air temperature scaled by an n-factor:

$$T_{surface} = T_{air} \cdot n$$

(src/Soil_Env.cpp:252). The n-factor is chosen each day in the cohort: it is set to the summer value `soilenv.envpar.nfactor_s`, and replaced by the winter value `nfactor_w` when `tdrv <= 0.0` (src/Cohort.cpp:501-505). Both come from `cmt_envground.txt` (see `environment_parameters.md`).

Two details of that selection are worth knowing. First, `tdrv` is a local declared without an initial value before the day loop (src/Cohort.cpp:478) and is assigned the current day's air temperature only later in the loop body (src/Cohort.cpp:620). The test at src/Cohort.cpp:503 therefore reads the previous day's air temperature, and on the first day of each call of `updateMonthly_Env` it reads a local that has not been assigned in that call. Second, the snow mass routine does not apply the n-factor: `Snow_Env::updateDailyM` has the scaled line commented out and uses `tsurface = tdrv` with the comment "TESTING - try using tsurface for snow (snow nfactor = 1)" (src/Snow_Env.cpp:12-13). The thermal solve itself always uses the n-factor-scaled value, whether or not snow is present (src/Soil_Env.cpp:252, 298).

## 3. Sub-stepping

`nstep` is 1 by default. It becomes 24 only when the top layer is soil and the surface forcing disagrees with the state of the first soil layer: the first soil layer is frozen (`frozen==1`) and the surface temperature is positive, or it is unfrozen (`frozen==-1`) and the surface temperature is negative, or it holds a front (`frozen==0`) (src/Soil_Env.cpp:263-270). The sub-step length is `86400.0/nstep` seconds (src/Soil_Env.cpp:272).

A boolean `meltsnow` is set when `ed->d_snw2soi.melt > 0` (src/Soil_Env.cpp:273-278) and passed to the temperature update, where it forces the top boundary to 0 (section 6.2). The comment says snow melting "must be done prior to this". On the daily path in `Cohort.cpp`, however, `edall->grnd_beginOfDay()` zeroes `d_snw2soi.melt` at the start of each day (src/Cohort.cpp:524, src/EnvData.cpp:349-351), `updateDailyGroundT` is called next (src/Cohort.cpp:630), and the snow routine that assigns the melt is called after it (src/Cohort.cpp:632, src/Snow_Env.cpp:24, 44). `Soil_Env` and `Snow_Env` both point at `edall` (src/Cohort.cpp:175, 179). On that call order the value read at src/Soil_Env.cpp:275 is the zero just written.

## 4. Layer states used by both algorithms

Every layer carries an integer `frozen` (1 frozen, -1 unfrozen, 0 containing at least one front) and a `frozenfrac` between 0 and 1 (include/Layer.h, initialised in src/Layer.cpp:46-47). Fronts are held in two parallel deques on the ground object, `ground->frontsz` (depth in metres from the soil surface) and `ground->frontstype` (1 freezing, -1 thawing) (used at src/Stefan.cpp:207-215). The convention for a front type is stated in the source: a freezing front has frozen soil above and unfrozen below; a thawing front has unfrozen above and frozen below (src/Stefan.cpp:341-342).

`Ground::setFstLstFrontLayers` finds the first and last soil layers with `frozen==0` and stores them as `fstfntl` and `lstfntl` (src/Ground.cpp:722-748). `Ground::updateWholeFrozenStatus` sets the whole-column state `ststate` to the first soil layer's `frozen` when there is no front layer, and to 0 (partially frozen) otherwise (src/Ground.cpp:2013-2018).

The maximum number of fronts kept is `MAX_NUM_FNT = 10` (include/layerconst.h:28).

## 5. The Stefan front algorithm (`src/Stefan.cpp`)

The header describes the class as updating "the position of freezing and thawing fronts using Stefan Algorithm (ATWoo42004a)" (include/Stefan.h:2), and the degree-second routine cites "Woo 2004 and Yi 2009" (src/Stefan.cpp:525).

### 5.1 When it is called

If the column has no front layer at all, `updateFronts` is called only when the surface forcing can create one: the column is frozen and the surface is above zero, or unfrozen and the surface is below zero, or the column state is 0 (src/Soil_Env.cpp:286-291). If any front layer exists it is always called (src/Soil_Env.cpp:292-294).

### 5.2 The driving force

The force available in one sub-step is the "extra degree seconds"

$$dse = |T_{drv} \cdot \Delta t|$$

(src/Stefan.cpp:39), with $T_{drv}$ in degrees Celsius and $\Delta t$ the sub-step in seconds. A comment records that converting to kelvin was tested and rejected because not converting "produces better results" (src/Stefan.cpp:35-38). The direction is `freezing1 = -1` (thawing) when $T_{drv} > 0$ and `1` (freezing) otherwise (src/Stefan.cpp:42-46).

### 5.3 Walking down the column

The walk starts at the first soil layer if that layer's temperature is above zero, which skips any snow, and at the top layer otherwise (src/Stefan.cpp:51-55). It continues while layers remain and `dse > 0` (src/Stefan.cpp:57). For each layer:

- A rock layer ends the walk; if force remains, the new front depth is set to the bottom of the layer above, which sweeps all fronts out of the soil column (src/Stefan.cpp:58-65).
- The layer's unfrozen and frozen thermal conductivities are read. When freezing, the resistance uses the frozen conductivity and the front uses the unfrozen one; when thawing, the reverse (src/Stefan.cpp:67-76).
- The cumulative thermal resistance is increased by the whole layer: `sumresabv += currl->dz/tkres` (src/Stefan.cpp:78). This happens before the layer itself is processed, so the sum passed on already includes the current layer.
- Only a layer whose `frozen` differs from the forcing direction is processed: snow by `meltingSnowLayer`, soil by `processNewFrontSoilLayerDown` (src/Stefan.cpp:80-86).

### 5.4 Degree seconds needed

`getDegSecNeeded` (src/Stefan.cpp:523-537) returns

$$dsn = L_f \cdot 1000 \cdot W \cdot \left( R_{above} + \frac{0.5\, dz}{k} \right)$$

where $L_f$ is `LHFUS` = 3.337e5 J/kg (include/physicalconst.h:16), the factor 1000 is commented "Converting units" (src/Stefan.cpp:534), $W$ is `volwat`, $R_{above}$ is `sumresabv`, $dz$ the thickness to convert and $k$ the front conductivity.

For a soil layer, when freezing, $dz$ is the layer thickness times `(1 - frozenfrac)` and $W$ is the volumetric liquid content times the full layer thickness; when thawing, $dz$ is the thickness times `frozenfrac` and $W$ is the volumetric ice content times the full thickness (src/Stefan.cpp:175-184). $dz$ has a floor of 0.0001 of the layer thickness "to avoid 'front' exactly falling on the boundary between layers" (src/Stefan.cpp:186-190). If the layer temperature is below zero, the energy to bring it to zero is added as `abs(sl->tem)*timestep` (src/Stefan.cpp:193-195).

For a snow layer, processed only when $T_{drv} > 0$, $W$ is `snwl->rho/DENICE`, the ratio of snow density to ice density, with no thickness factor, and `abs(snwl->tem) * timestep` is always added (src/Stefan.cpp:127-136).

### 5.5 Outcome for one layer

Soil (src/Stefan.cpp:197-275):

- If `dse >= dsn` the whole layer changes state: the new front goes to the layer bottom and `dse` is reduced by `dsn`.
- Otherwise the front stops inside the layer at a partial depth $partdz = (dse/dsn) \cdot dz$ (src/Stefan.cpp:205). The analytic alternative `getPartialDepth` is commented out with the note "may not be consistent" (src/Stefan.cpp:204) and has no other caller.
- If the layer already holds fronts, a same-type front is pushed down by the remaining partial depth, limited by the layer bottom or the next front in the layer; an opposite-type front either gets a new front placed above it or is swept away, using up only its own depth of the remaining partial depth (src/Stefan.cpp:222-262).
- The new front is capped at 0.9999 of the layer thickness (src/Stefan.cpp:268-271) and `dse` is set to zero.

Snow (src/Stefan.cpp:138-158):

- If `dse >= dsn` the layer is marked unfrozen (`frozen = -1`), all its ice is added to its `liq`, and `dse` is reduced.
- Otherwise the layer is marked `frozen = 0`, a share `ice * (dse/dsn)` is added to `liq`, and `dse` is set to zero. The liquid is collected as melt later by `Snow_Env::meltSnowLayersAfterT` (see `snow.md`).

### 5.6 Merging the new front into the deques

`frontsDequeDown` (src/Stefan.cpp:279-336): a new front at or below the bottom of the last mineral layer clears all fronts; a new front at or above the surface does nothing; with no existing front the new one is pushed if it lies within the soil column; otherwise every existing front at or above the new depth is popped, and then the new front is pushed if its type differs from the front now on top, or all fronts having been swept, pushed (capped at 0.9999 of the last soil layer) only if it has the same type as the former deepest front.

### 5.7 After positioning

Four calls follow, in this order (src/Stefan.cpp:98-106):

1. `combineExtraFronts` removes the closest pair of fronts while there are more than `MAX_NUM_FNT`; a pair is removed, not a single front, so that types stay alternating (src/Stefan.cpp:624-654).
2. `updateLayerFrozenState` rebuilds `frozen` and `frozenfrac` for every layer from the deques (section 5.8).
3. `updateWaterAfterFront` repartitions water (section 5.9).
4. `ground->setFstLstFrontLayers()`.

A comment records that before 2013 a bottom-up check followed here and was removed because it "appeared to consistently cool the soil stack too much" (src/Stefan.cpp:108-114). The bottom-up routines remain in the file but have no caller: `processNewFrontSoilLayerUp` (src/Stefan.cpp:343), `frontsDequeUp` (src/Stefan.cpp:459) and `prepareBottomDriving` (src/Stefan.cpp:556).

### 5.8 Frozen state and frozen fraction from the fronts

`updateLayerFrozenState` (src/Stefan.cpp:659-750), for each layer:

- Fronts lying inside a soil layer (`0 < dz <= layer dz`) are collected (src/Stefan.cpp:674-690).
- If the layer contains fronts it gets `frozen = 0`. The frozen thickness is accumulated front by front: for a freezing front, the distance from the previous front (or the layer top) down to it is frozen; for a thawing front that is the last one in the layer, the distance from it to the layer bottom is frozen. Then

$$frozenfrac = \frac{\text{frozen thickness}}{dz}$$

(src/Stefan.cpp:695-713).

- If the layer contains no front but fronts exist elsewhere, the nearest front decides: a nearest front below gives the layer that front's type as its state; a nearest front above gives the opposite (src/Stefan.cpp:716-723).
- If no front exists at all, a soil layer that was a front layer takes the forcing direction, and any other layer is set from its temperature, unfrozen above 0 and frozen at or below 0 (src/Stefan.cpp:724-736).
- `frozen == 1` gives `frozenfrac = 1.0` and `frozen == -1` gives `0.0` (src/Stefan.cpp:739-745).

### 5.9 Ice, liquid and phase-change energy

`updateWaterAfterFront` (src/Stefan.cpp:754-784) conserves total water in each layer and splits it by the frozen fraction:

$$ice = (ice_0 + liq_0)\cdot frozenfrac, \qquad liq = (ice_0 + liq_0)\cdot(1 - frozenfrac)$$

(src/Stefan.cpp:762-764). Ice is then capped at `maxice` minus the ice equivalent of the liquid volume (src/Stefan.cpp:767-771); the source comment on what to do with the excess is "next step", and no code in this routine moves it elsewhere. The change in liquid is turned into phase-change energy: an increase adds `dliq*LHFUS` to `pce_t` (thawing), a decrease adds `-dliq*LHFUS` to `pce_f` (freezing) (src/Stefan.cpp:774-780). These two accumulators are zeroed once per day by `initpce` (src/Stefan.cpp:13-21) and are consumed by the temperature update as an addition to heat capacity (section 6.3).

## 6. The temperature update (`src/TemperatureUpdator.cpp`, `src/CrankNicholson.cpp`)

### 6.1 Splitting the column at the fronts

`updateTemps` (src/TemperatureUpdator.cpp:36-129) first fills all solver arrays with a missing value, then branches on the number of fronts in `ground->frontstype`:

| Fronts | Calls | Where |
|---|---|---|
| 0 | `processColumnNofront` for the whole column | src/TemperatureUpdator.cpp:68-73 |
| 1 | `processAboveFronts`, then `processBelowFronts` | src/TemperatureUpdator.cpp:74-81 |
| 2 | `processAboveFronts`, `processBelowFronts`, then `processBetweenFronts` once | src/TemperatureUpdator.cpp:82-91 |
| more than 2 | front layers are collected by walking for `frozen == 0`; then above the first, below the last, and between each consecutive pair | src/TemperatureUpdator.cpp:92-126 |

Each segment is an independent one-dimensional conduction problem with fixed temperatures at both ends.

### 6.2 Boundary conditions

- Top of the column: a virtual node above the first layer holds the surface temperature `tdrv` (already scaled by the n-factor), or 0.0 when `meltsnow` is true. It is given a conductance of `1.0e2` and zero heat capacity (src/TemperatureUpdator.cpp:136-150, 207-221).
- Bottom of the column: a virtual node below the last layer. The code sets `gflx = 0.0` with the comment "no bottom heat flux assumed" and assigns the node the temperature `t[ind-1] + gflx/(tca[ind-1]) * dx[ind-1]`, which with zero flux is the last layer's temperature at the start of the solve (src/TemperatureUpdator.cpp:168-175, 486-493). The solver keeps both end nodes at their starting values (src/CrankNicholson.cpp:92, 98).
- At a front: the part of the front layer on the solved side is a boundary node held near zero. The constant is `zerodegc = 0.01` (src/TemperatureUpdator.cpp:30). Above a freezing front the node is `-zerodegc`, above a thawing front `+zerodegc` (src/TemperatureUpdator.cpp:245-250); below a freezing front it is `+zerodegc`, below a thawing front `-zerodegc` (src/TemperatureUpdator.cpp:443-447). The node thickness is the distance between the layer edge and the front, with a floor `mindzlay = 0.01` m (src/TemperatureUpdator.cpp:29, 251-255, 450-454), and its conductivity and heat capacity are the frozen or unfrozen values of that layer according to which side of the front it is on (src/TemperatureUpdator.cpp:257-264, 456-463).

After a segment is solved, a front layer's own temperature is not taken from the solver. It is set from its frozen fraction:

$$T_{front\ layer} = -0.01 + (1 - frozenfrac)\cdot 0.02$$

(src/TemperatureUpdator.cpp:293, 420, 509), so it always lies between -0.01 and +0.01 degrees C. The same assignment is the whole result when the front is in the top layer (src/TemperatureUpdator.cpp:201-205), in the last soil layer (src/TemperatureUpdator.cpp:429-433), or when two front layers are adjacent (src/TemperatureUpdator.cpp:303-307).

### 6.3 Arrays filled for each regular layer

For a regular layer of index `ind` (src/TemperatureUpdator.cpp:153-166):

$$dx = dz, \quad t = T, \quad tca = k, \quad hca = C_v + |pce_f - pce_t|, \quad cn = \frac{tca}{dx}, \quad cap = hca \cdot dx$$

where $k$ is `currl->getThermalConductivity()` and $C_v$ is `currl->getHeatCapacity()`. The phase-change energy from section 5.9 is added directly to the volumetric heat capacity (src/TemperatureUpdator.cpp:161-162); the code applies no unit conversion between the two terms. `dx` is passed through `temutil::NON_ZERO` (src/TemperatureUpdator.cpp:157).

### 6.4 The solver

`updateOneIteration` (src/TemperatureUpdator.cpp:639-653) computes `dt = tstep * timestep` and calls `cns.geBackward` then `cns.cnForward`. The header names the class as providing a "crank-nicholson scheme for snow and soil column temperature calculation" (include/CrankNicholson.h:1).

`geBackward` sweeps from the last interior node up to the first (src/CrankNicholson.cpp:33-50). With $u = i-1$ and $d = i+1$:

$$c_u = cn_{u}, \quad c_d = cn_{i}, \quad r_c = \frac{cap_i + cap_u}{dt}$$

$$denm = c_u + r_c + c_d - c_d\, s_d$$

$$rhs = (r_c - c_u - c_d)\,t_i + c_u\, t_u + c_d\, t_d$$

$$s_i = \frac{c_u}{denm}, \qquad e_i = \frac{rhs + c_d\, e_d}{denm}$$

`cnForward` then sweeps down (src/CrankNicholson.cpp:89-99):

$$t^{new}_i = s_i\, t^{new}_{i-1} + e_i$$

with the first and last nodes kept at their input values.

### 6.5 Adaptive time stepping inside one call

`iterate` (src/TemperatureUpdator.cpp:521-598) integrates over one unit of time, which is one call's `timestep`:

- If the segment has only one real layer between its two boundary nodes, that layer is simply given the mean of the two boundary temperatures and the routine returns (src/TemperatureUpdator.cpp:524-537).
- Otherwise the fractional step `tstep` starts at `TSTEPORG = 0.5` (src/TemperatureUpdator.cpp:27, 543).
- `updateOneTimeStep` accepts a step when `updateOneIteration` returns 0 or when `tstep` has reached `TSTEPMIN = 1.0e-5` (src/TemperatureUpdator.cpp:26, 614-622).
- The acceptance test in `updateOneIteration` compares, node by node, the temperature at the start of the step (`tii`, copied from `tis` at src/TemperatureUpdator.cpp:608-610) with the new solution (`tit`) and fails if any difference exceeds `ttole = 0.01` (src/TemperatureUpdator.cpp:28, 646-650). In effect a step is accepted only if no node changes by more than 0.01 degrees C within it.
- On failure the step is halved, not below `TSTEPMIN` (src/TemperatureUpdator.cpp:560-568). After a success the step is doubled if it was not changed during the previous step and is below `TSTEPMAX = 1`, and is then limited to the time left (src/TemperatureUpdator.cpp:569-595).

After the solve, each regular layer's `tem` is copied from the result array (src/TemperatureUpdator.cpp:186-192), and every result is checked for NaN or the missing value with a warning only (src/TemperatureUpdator.cpp:15-22, 182-184).

Declared in the header but with no definition in the source: `interpolate4Invalid` and `adjustTempsWithFrozenState` (include/TemperatureUpdator.h:38, 41).

## 7. Thermal conductivity and heat capacity by layer type

The dispatch is in `Layer`: a soil or snow layer returns its frozen conductivity when `frozen==1` and its unfrozen conductivity otherwise; a rock layer returns the frozen one (src/Layer.cpp:92-107). A soil layer's heat capacity is the unfrozen, frozen or mixed value for `frozen` -1, 1 or 0; snow and rock use the frozen value (src/Layer.cpp:72-90). `getThermalConductivity` also stores the value in the layer's `tcond` (src/Layer.cpp:105), which is what is later written to `ed->d_soid.tcond` and `ed->d_snwd.tcond` (src/Soil_Env.cpp:1204, 1213).

Constants (include/physicalconst.h:6-13): `TCLIQ` 0.6, `TCICE` 2.29, `TCAIR` 0.023 W/mK; `SHCLIQ` 4.188e3, `SHCICE` 2.11727e3 J/kgK; `DENLIQ` 1000, `DENICE` 917 kg/m3.

### 7.1 All soil layers (moss, fibric, humic, mineral)

Saturated and dry conductivities are geometric means of the solid and the pore filling (src/SoilLayer.cpp:131-134):

$$k_{sat,unf} = k_{solid}^{\,1-\phi}\; k_{liq}^{\,\phi}, \qquad k_{sat,frz} = k_{solid}^{\,1-\phi}\; k_{ice}^{\,\phi}, \qquad k_{dry} = k_{solid}^{\,1-\phi}\; k_{air}^{\,\phi}, \qquad k_{min} = k_{dry}$$

where $\phi$ is porosity. The saturation is $s = \min\left((\theta_{ice} + \theta_{liq})/\phi,\ 1\right)$.

Frozen (src/SoilLayer.cpp:35-50):

$$k_{frz} = s\, k_{sat,frz} + (1 - s)\, k_{dry}$$

Unfrozen (src/SoilLayer.cpp:53-73):

$$K_e = \max(\ln s + 1,\ 0), \qquad k_{unf} = K_e\, k_{sat,unf} + (1 - K_e)\, k_{dry}$$

Both return $k_{dry}$ when $s < 10^{-7}$. The unfrozen value additionally has the floor $k_{min}$ when porosity is at least 0.9, or at least 0.8 for the layer with soil index 1 (src/SoilLayer.cpp:68-70). The logarithm is the natural one (`log`, src/SoilLayer.cpp:59).

Volumetric heat capacity (src/SoilLayer.cpp:18-32), with `liq` and `ice` in kg/m2:

$$C_{frz} = C_{solid}(1-\phi) + \frac{liq + ice}{dz}\, c_{ice}, \qquad C_{unf} = C_{solid}(1-\phi) + \frac{liq + ice}{dz}\, c_{liq}, \qquad C_{mix} = C_{solid}(1-\phi) + \frac{liq}{dz}\, c_{liq} + \frac{ice}{dz}\, c_{ice}$$

Inputs per horizon type:

| Layer type | $k_{solid}$ | $C_{solid}$ | Porosity | Where |
|---|---|---|---|---|
| Moss | `chtlu->tcsolid_moss` | 2.5e6, commented J/m3K | `chtlu->poro_moss` | src/MossLayer.cpp:21, 29-30 |
| Fibric organic | `chtlu->tcsolid_f` | 2.5e6 | `chtlu->poro_f` | src/OrganicLayer.cpp:21, 27-28 |
| Humic organic | `chtlu->tcsolid_h` | 2.5e6 | `chtlu->poro_h` | src/OrganicLayer.cpp:36, 42-43 |
| Mineral | from texture, below | from texture, below | from texture, below | src/MineralLayer.cpp:45-65 |

### 7.2 Mineral layers

Mineral properties are computed from percent sand and clay in `MineralLayer::updateProperty5Lookup`, with a comment citing "CLM4.5, Oleson 2013" (src/MineralLayer.cpp:43-45):

$$\phi = 0.489 - 0.00126\, \%sand$$

$$k_{solid} = \frac{8.8\, \%sand + 2.92\, \%clay}{\%sand + \%clay}$$

$$\rho_b = 2700\,(1 - \phi), \qquad k_{dry} = \frac{0.135\, \rho_b + 64.7}{2700 - 0.947\, \rho_b}$$

$$C_{solid} = \frac{2.128\, \%sand + 2.385\, \%clay}{\%sand + \%clay}\times 10^{6}$$

(src/MineralLayer.cpp:45-65). The routine ends by calling `derivePhysicalProperty()` (src/MineralLayer.cpp:81), which recomputes `tcdry` as the geometric mean of section 7.1 (src/SoilLayer.cpp:133). The bulk-density form of `tcdry` assigned at src/MineralLayer.cpp:58 is therefore overwritten before use. The source comments on the redundancy of the two routines (src/MineralLayer.cpp:72-79).

### 7.3 Snow

Both the frozen and unfrozen conductivity of a snow layer call `getThermCond` (src/SnowLayer.cpp:56-71), which uses the formula the source attributes to Goodrich 1982 with a floor:

$$k_{snow} = \max\left(2.9\times10^{-6}\, \rho^2,\ 0.04\right)$$

(src/SnowLayer.cpp:93-102), with $\rho$ the snow layer density. The Jordan 1991 form is commented out (src/SnowLayer.cpp:90-91) and the Sturm form `getThermCond5Sturm` (src/SnowLayer.cpp:74-85) is referenced only in commented-out lines. The heat capacity of snow is $c_{ice}\cdot ice/dz$, or 0 for a layer of zero thickness (src/SnowLayer.cpp:111-121).

### 7.4 Rock (parent material)

Rock layers have porosity 0, conductivity 2 for both states, and volumetric heat capacity 2700000 (src/ParentLayer.cpp:22-28, 37-59). Their thicknesses are fixed at 2, 4, 8, 16 and 20 m (include/layerconst.h:20). At a cold start every rock layer is given a temperature of -1, with no water (src/SoilParent_Env.cpp:6-26, where the local `permf` is hard-wired to 1).

## 8. Derived quantities at the end of the day

### 8.1 Root-zone temperature and the thaw flag

`updateDailySoilThermal4Growth` (src/Soil_Env.cpp:362-412) walks down the soil until the depth `envpar.rtdp4gdd` is covered and computes the thickness-weighted mean temperature of that zone:

$$rtdpts = \frac{\sum_i T_i\, \min(dz_i,\ \text{remaining depth})}{\sum_i \min(dz_i,\ \text{remaining depth})}$$

(src/Soil_Env.cpp:371-374, 396-400). The daily thaw flag is then binary:

$$rtdpthawpct = \begin{cases} 1 & rtdpts \ge 0.10 \\ 0 & \text{otherwise} \end{cases}$$

(src/Soil_Env.cpp:403-408). The routine also accumulates an unfrozen thickness of the root zone, `unfrzrtdep` (src/Soil_Env.cpp:376-387), but the test that used it is commented out with the explanation that it would not be consistent with the temperature (src/Soil_Env.cpp:402), so that value is computed and not used.

The monthly value is the mean of the daily flags, `m_soid.rtdpthawpct += d_soid.rtdpthawpct/dinm` (src/EnvData.cpp:669), which makes it the fraction of days in the month with a thawed root zone. That monthly fraction multiplies GPP (src/Vegetation_Bgc.cpp:860, 866).

The same daily flag drives the growing-season markers: 5 consecutive thawed days set the growing-season start, 5 consecutive frozen days set its end (src/EnvData.cpp:616-658), and between them `rtdpgdd` accumulates `rtdpts` each day (src/EnvData.cpp:662-664).

### 8.2 Unfrozen column, bottom temperature, permafrost flag

`updateLayerStateAfterThermal` (src/Soil_Env.cpp:415-438):

$$unfrzcolumn = \sum_{soil\ layers} (1 - frozenfrac_i)\, dz_i$$

`tbotrock` is the temperature of the bottom layer, and the daily `permafrost` flag is 0 when the last soil layer is unfrozen and 1 otherwise. The monthly logic notes that this daily flag "is ONLY for indicating if the soil frozen, not really a permafrost": a counter `monthsfrozen` grows by `1/dinm` each day the flag is 1 and is reset when it is 0, and the monthly permafrost flag becomes 1 once the counter reaches 24 (src/EnvData.cpp:580-593).

### 8.3 Active layer depth

`retrieveDailyFronts` (src/Soil_Env.cpp:440-488) copies the fronts into `ed->d_sois.frontsz` and `frontstype` and derives two depths.

Daily active layer depth `d_soid.ald` (src/Soil_Env.cpp:454-469):

| Condition | `ald` |
|---|---|
| `unfrzcolumn <= 0` | 0 |
| `unfrzcolumn >= cd->d_soil.totthick` | `totthick` |
| otherwise | the depth of the deepest thawing front (type -1) |
| no thawing front in a partly frozen column | stays `MISSING_D` |

Daily `d_soid.alc` (src/Soil_Env.cpp:472-487) is built the same way from the deepest freezing front (type 1), starting from 0. The source comment labels this block "determine the daily thaw depth".

Monthly and yearly values: when the monthly permafrost flag is 1, the monthly `ald` and `alc` keep the largest daily value; otherwise the monthly `ald` is set to the total soil thickness and `alc` to 0, with the note that the monthly value is for permafrost only while the daily one covers both seasonal frost and permafrost (src/EnvData.cpp:597-611). The yearly value repeats the pattern over months (src/EnvData.cpp:830-843). The yearly `ald` is what the output code takes for the active layer depth (src/Runner.cpp:1163).

## 9. Initial thermal state

At a cold start `Soil_Env::initializeState` has a local `sitein` hard-wired to `false` (src/Soil_Env.cpp:54-56). The branch that would use the ten `initts` and `initvwc` values of `cmt_envground.txt` (src/Soil_Env.cpp:56-129) is therefore never taken. The branch that runs gives every soil layer the current air temperature `ed->d_atms.ta`, with a source comment flagging that this may not be set yet (src/Soil_Env.cpp:139), and a water content from a field capacity of -2.e6 through the layer's `psisat` and `bsw` (src/Soil_Env.cpp:135-137); a layer above zero becomes unfrozen with liquid only, otherwise frozen with ice only (src/Soil_Env.cpp:141-150). Rock layers copy the layer above (src/Soil_Env.cpp:154-160).

Fronts are then initialised wherever two adjacent non-snow layers differ in `frozen`, at 0.9999 of the upper layer's thickness (src/Soil_Env.cpp:169-196).

On a restart, temperature, liquid, ice, `frozen` and `frozenfrac` of each soil layer come from the restart data (src/Soil_Env.cpp:208-247), and rock temperatures from `rdata.TSrock` (src/SoilParent_Env.cpp:28-50).

## 10. Things a reader might assume that the code does not do

- There is no surface energy balance for the ground temperature. The upper boundary is the air temperature times an n-factor (src/Soil_Env.cpp:252).
- There is no geothermal heat flux; `gflx` is the literal 0.0 (src/TemperatureUpdator.cpp:171, 489).
- The front layer temperature is not solved; it is set from `frozenfrac` (src/TemperatureUpdator.cpp:293).
- Fronts are driven from the top only; the bottom-up code is present and uncalled (section 5.7).
- `SoilParent_Env::retrieveDailyTM` (src/SoilParent_Env.cpp:52-65) is not called from `Cohort.cpp`; the only `retrieveDailyTM` call there is the `Soil_Env` one (src/Cohort.cpp:647), which fills the rock temperatures itself (src/Soil_Env.cpp:1220-1223).
