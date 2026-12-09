**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The snowpack as driven by `src/Snow_Env.cpp`: the rain and snow split, accumulation into layers, melt, sublimation, albedo, density and compaction, snow thermal properties, and the outputs passed to the soil routines.
**Last verified:** 2026-11-19

# Snow

## 1. Division of labour

Snow is handled by four pieces of code, and only one of them is `Snow_Env.cpp`:

| Piece | Role | Where |
|---|---|---|
| `Snow_Env` | the daily snow mass step: accumulation, surface radiation, sublimation, collection of melt, copying to the environment data | src/Snow_Env.cpp:9-76 |
| `Stefan::meltingSnowLayer` | decides how much of each snow layer melts, as part of the thermal step | src/Stefan.cpp:118-160 |
| `Ground` | creates, removes, combines and divides snow layers | src/Ground.cpp:932-1148 |
| `SnowLayer` | density, thickness, thermal conductivity and heat capacity of one layer | src/SnowLayer.cpp:36-121 |

`Snow_Env` contains no melt-energy calculation of its own. A degree-day and radiation melt formula attributed to Zhuang et al. 2004 is present only inside a comment block, with the note that it "will cause confusion OR duplicated snowmelting process" (src/Snow_Env.cpp:107-124).

## 2. Order within a day

The snow mass step `snowenv.updateDailyM(tdrv)` runs after the ground thermal step and before the soil water step (src/Cohort.cpp:630-639), with the comment "snow water/thickness changing - must be done after 'T' because of melting" (src/Cohort.cpp:631). So on a given day:

1. The thermal step moves fronts; where the surface is above zero, `Stefan::meltingSnowLayer` converts snow ice to liquid inside the snow layers (section 5).
2. The snow step adds the day's snowfall, computes surface reflection and sublimation, collects the liquid as melt, and removes the lost mass (sections 4 to 7).
3. The soil water step receives the melt (src/Soil_Env.cpp:522).

## 3. Rain and snow split

Precipitation is partitioned before it reaches any of this code. `Climate` builds daily rain and snow series by calling `willmot_split(tair_d[i], prec_d[i])` for every day (src/Climate.cpp:723-731). The function is a threshold at zero degrees with no mixed phase:

$$rain = \begin{cases} P & T > 0 \\ 0 & T \le 0 \end{cases}, \qquad snow = P - rain$$

(src/Climate.cpp:96-106, documented there as "Willmott's assumption"). The daily values are copied to `d_a2l.rnfl` and `d_a2l.snfl` (src/EnvData.cpp:864-865).

The canopy then intercepts part of the snowfall on the vegetated fraction (see `canopy_environment.md`). The snow arriving at the ground surface is

$$dsmass = sthfl + sdrip + (1 - fpc_{sum})\cdot snfl$$

where throughfall and drip are already scaled by foliar projective cover (src/Snow_Env.cpp:15-17). Units are mm of water, equal to kg/m2 (src/Snow_Env.cpp:19).

## 4. Accumulation

`updateDailyM` first sets its surface temperature to the unscaled driving temperature; the n-factor line is commented out with the note "TESTING - try using tsurface for snow (snow nfactor = 1)" (src/Snow_Env.cpp:12-13).

Then one of two things happens (src/Snow_Env.cpp:22-34):

- **No snowpack and a warm surface.** If the top layer is not snow and its temperature is above 0.01, all the day's snowfall becomes melt at once: `ed->d_snw2soi.melt = dsmass`, and the pending mass `ground->snow.extramass` is set to 0.
- **Otherwise.** `ground->constructSnowLayers(dsmass, tsurface)` is called. If a layer was created, the layers are re-sorted and `initializeNewSnowState` sets the new top layer to frozen, with `maxliq = 0`, `maxice = dz * denmax`, `liq = 0` and `ice = dz * rho` (src/Snow_Env.cpp:236-253).

`Ground::constructSnowLayers` with a positive mass (src/Ground.cpp:932-967):

- The mass is added to `snow.extramass`.
- A new layer is created at fresh-snow density, with thickness `extramass/newden`, ice equal to the mass, state frozen and temperature equal to the driving temperature. This happens when a snowpack already exists, or when none exists and the top soil layer is at or below zero (src/Ground.cpp:942-966).
- When no snowpack exists and the top soil layer is above zero, no layer is made and the mass stays in `extramass` (src/Ground.cpp:953-967).

The fresh-snow density `newden` and the maximum density `denmax` are `snwdennew` and `snwdenmax` (src/Ground.cpp:269-270), which are read from `cmt_dimground.txt` (src/CohortLookup.cpp:233, 238-239) and belong to the ground structure topic.

## 5. Melt

Melt is decided in the thermal step by `Stefan::meltingSnowLayer` (src/Stefan.cpp:118-160), which acts only when the driving temperature is above zero (src/Stefan.cpp:127). The walk reaches snow layers only when the first soil layer is at or below zero; if the first soil layer is already above zero the walk starts in the soil and skips the snow (src/Stefan.cpp:51-55).

For a snow layer the degree seconds needed to melt it are

$$dsn = L_f\cdot 1000\cdot\frac{\rho_{snow}}{\rho_{ice}}\left(R_{above} + \frac{0.5\, dz}{k}\right) + |T_{snow}|\,\Delta t$$

(src/Stefan.cpp:134-136, 535), against the available $dse = |T_{drv}\,\Delta t|$ (src/Stefan.cpp:39). The comment explains the density ratio as allowing "for the fact that snow isn't a slab of ice" (src/Stefan.cpp:132-134).

- If $dse \ge dsn$: the layer is marked unfrozen, all its ice is added to its `liq`, and $dse$ is reduced by $dsn$ so the walk continues to the next layer (src/Stefan.cpp:138-144).
- Otherwise: the layer is marked partly frozen (`frozen = 0`), `ice * (dse/dsn)` is added to `liq`, and $dse$ becomes zero (src/Stefan.cpp:145-158).

Note that the ice itself is not reduced here; the liquid is a marker of how much is to be removed.

`Snow_Env::meltSnowLayersAfterT` (src/Snow_Env.cpp:154-185) then collects it. For each snow layer that is unfrozen or partly frozen, its `liq` is added to the melt and reset to zero; a partly frozen layer is re-marked frozen if its temperature is below zero and unfrozen otherwise. The total is stored as `ed->d_snw2soi.melt` (src/Snow_Env.cpp:44). This call is made only when the top layer is snow (src/Snow_Env.cpp:39).

## 6. Albedo and reflected radiation

When the top layer is snow, `Snow_Env::updateDailySurfFlux` (src/Snow_Env.cpp:78-105) computes the incoming shortwave as the canopy-transmitted radiation on the covered fraction plus incident radiation on the uncovered fraction, and reflects half with each of two albedos:

$$insw = swthfl\cdot fpc_{sum} + nirr\,(1 - fpc_{sum}), \qquad swrefl = 0.5\, insw\,\alpha_{nir} + 0.5\, insw\,\alpha_{vis}$$

(src/Snow_Env.cpp:82-84). The albedo is a function of the top snow layer's temperature only (src/Snow_Env.cpp:128-141):

$$\alpha_{vis} = \begin{cases} 0.9 & T < -10 \\ \mathrm{clamp}\left(\alpha_{max} - (\alpha_{max} - \alpha_{min})\dfrac{T + 10}{10},\ \alpha_{min},\ \alpha_{max}\right) & T \ge -10 \end{cases}$$

with $\alpha_{max}$ and $\alpha_{min}$ the parameters `snwalbmax` and `snwalbmin` of `cmt_envground.txt` (src/Snow_Env.cpp:232-233). The near-infrared albedo simply returns the visible one (src/Snow_Env.cpp:144-148), so the two halves are identical. Below -10 degrees the value is the literal 0.9 whatever `snwalbmax` is; with the shipped value of 0.8 the albedo steps from 0.9 to 0.8 at -10 degrees.

There is no dependence on snow age, grain size, depth or impurities in these routines.

## 7. Sublimation

In the same routine the net radiation is `rn = insw - swrefl`, and `getSublimation(rn, swesum, tdrv)` returns a daily amount in mm of water (src/Snow_Env.cpp:85-86, 290-322). A fixed absorptivity of 0.6 is applied first, `rabs = rn * 0.6` (src/Snow_Env.cpp:298-299). Then, for a positive snow water equivalent:

$$sub = \begin{cases} \min\left(swe,\ \dfrac{rabs\cdot 86400}{L_v + L_f}\right) & T_a \le -1 \\[2ex] \min\left(swe,\ \dfrac{rabs\cdot 86400}{L_f}\right) & T_a \ge -1 \end{cases}$$

(src/Snow_Env.cpp:301-316), with `LHVAP` = 2.501e6 and `LHFUS` = 3.337e5 J/kg (include/physicalconst.h:16-17). In the warm branch the variable is named `pmelt` and only the latent heat of fusion is used (src/Snow_Env.cpp:310), yet the result is returned and stored as sublimation, not as melt (src/Snow_Env.cpp:104). At exactly -1 both conditions are true and the first branch is taken.

The amount is then limited to the ice actually present, walking down the snow layers; the layers' ice is not reduced here because the removal is done later in `Ground::constructSnowLayers` (src/Snow_Env.cpp:87-102). The result is `ed->d_snw2a.sublim`.

When the top layer is soil the thermal routine sets both `d_snw2a.swrefl` and `d_snw2a.sublim` to zero (src/Soil_Env.cpp:254-258).

## 8. Removing mass and reshaping layers

After reflection, sublimation and melt collection, the total loss `sublim + melt` is passed as a negative mass to `ground->constructSnowLayers` (src/Snow_Env.cpp:48-52). In the ablation branch (src/Ground.cpp:968-992) whole layers are removed from the top while the loss is at least a layer's ice, and then the remaining top snow layer is thinned in proportion:

$$dz \leftarrow dz\cdot\frac{ice - ablat}{ice}, \qquad ice \leftarrow ice - ablat$$

Removal is therefore always from the top of the pack, whichever layer the melt was computed in.

Then, in order (src/Snow_Env.cpp:58-75):

1. `combineSnowLayers`: a layer thinner than its minimum is merged into a neighbour, and a too-thin sole layer is returned to `extramass` (src/Ground.cpp:1061-1132).
2. `divideSnowLayers`: a layer thicker than its maximum is split or sheds its excess to the next layer (src/Ground.cpp:997-1059).
3. `updateSnowLayerPropertiesDaily`: ageing and compaction (section 9).
4. `updateSnowHorizon`: totals for the whole pack (src/Ground.cpp:892-929).
5. `checkWaterValidity`, then `updateSnowEd`.

The minimum and maximum thickness of each of the six possible snow layers are constants set in the `Snow` constructor, from 0.005 to 0.10 m for the first up to 0.670 to 100 m for the sixth (src/Snow.cpp:3-22); `MAX_SNW_LAY` is 6 (include/layerconst.h:4).

## 9. Density and compaction

A new layer starts at the fresh-snow density (src/Ground.cpp:945, 958). Each day every snow layer is aged by 1/365 year (src/Layer.cpp:68-70), compacted, and its thickness recomputed (src/Ground.cpp:1134-1148).

`SnowLayer::updateDensity` relaxes the density toward the maximum (src/SnowLayer.cpp:36-48):

$$\rho \leftarrow (\rho - \rho_{max})\, e^{-0.24} + \rho_{max}$$

The exponent is `tao/tao1 * adjust` with both time constants equal to 86400 s and `adjust = 0.24`, commented as "corresponding to e-folding time of 4 days" (src/SnowLayer.cpp:37-40). Density is capped at the maximum, and `maxice` is reset to `denmax * dz` (src/SnowLayer.cpp:42-47). The comment at the call site says the routine "will compact snow layer based on snowlayer age" (src/Ground.cpp:1140); the formula itself contains no age term, only the current density.

`SnowLayer::updateThick` then sets `dz = ice/rho` (src/SnowLayer.cpp:51-53), so mass is conserved and the layer thins as it densifies. When layers are merged the density is recomputed as `ice/dz` of the merged layer (src/Ground.cpp:1016, 1079).

The pack-mean density reported by `updateSnowHorizon` is total snow water over total thickness (src/Ground.cpp:918-921).

## 10. Thermal properties

Snow layers are part of the single column solved by the temperature update. Conductivity is the same whether the layer is flagged frozen or not (src/SnowLayer.cpp:56-71):

$$k_{snow} = \max\left(2.9\times10^{-6}\,\rho^{2},\ 0.04\right)$$

attributed in the source to Goodrich 1982 (src/SnowLayer.cpp:93-102). Volumetric heat capacity is `SHCICE * ice/dz` (src/SnowLayer.cpp:111-121). Since density rises with compaction, an older pack conducts better. See `soil_temperature_and_freeze_thaw.md`, section 7.3.

## 11. Outputs of the snow step

`updateSnowEd` (src/Snow_Env.cpp:188-229) fills, per layer, `snwice`, `snwliq` and `swe` (set to the layer's ice), and for the pack `swesum` and `snowthick`. The pending mass `extramass` is reported as `extraswe` and added to `swesum` (src/Snow_Env.cpp:218-219).

If `swesum` is positive at this point the routine zeroes the soil surface evaporation, the soil surface reflection and the surface runoff, "assuming no evap and reflection from soil surface, if snow layer still exists or is constructed" (src/Snow_Env.cpp:221-228). Because `swesum` includes `extramass`, this also happens when snow mass is pending but no snow layer exists.

`swesum` and `snowthick` are saved per day for output (src/Cohort.cpp:634-635). The melt `d_snw2soi.melt` enters the soil water step as part of the water reaching the surface (src/Soil_Env.cpp:522, 536) and as part of the test that sets soil evaporation to 0.6 of potential (src/Soil_Env.cpp:728).

## 12. State, restart and unused code

On a restart, snow layer temperature and ice come from `rdata.TSsnow` and `rdata.ICEsnow`; liquid is set to 0, the state to frozen, and `maxice` to `dz * denmax` (src/Snow_Env.cpp:255-288).

`Snow_Env::checkSnowLayersT`, which would reset any snow layer above zero to -0.01 (src/Snow_Env.cpp:324-339), has no caller in `src/`. The public member `wind` is declared (include/Snow_Env.h:19) and not referenced in `src/`. The parameter `initsnwtem` of `cmt_envground.txt` is not used (see `environment_parameters.md`).

## 13. Things a reader might assume that the code does not do

- Snow holds no liquid water between days: `maxliq` is 0 for a new layer and any liquid is collected as melt the same day (src/Snow_Env.cpp:244, 162-163). There is no refreezing or percolation within the pack.
- Rain falling on snow is not added to the pack by `Snow_Env`; rain goes to the soil water step as throughfall (src/Soil_Env.cpp:519-520).
- There is no wind redistribution, and no fractional snow cover in the surface fluxes: the reflection and sublimation routine runs whenever the top layer is snow (src/Snow_Env.cpp:39-42). A `snow.coverage` value is computed in `Ground::updateSnowHorizon` (src/Ground.cpp:921-927) but is not read by `Snow_Env.cpp`.
