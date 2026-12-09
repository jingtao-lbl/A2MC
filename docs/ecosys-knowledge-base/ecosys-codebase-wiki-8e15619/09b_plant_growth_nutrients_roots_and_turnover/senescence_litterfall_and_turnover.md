**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Where plant tissue goes when it senesces or dies in `grosub.f`: the litterfall arrays and their indices, the litter chemistry fractions set by plant type, the woody and non-woody split, how `IBTYP` and `IGTYP` route each organ to surface litter, soil litter or standing dead, dead-branch and dead-root litterfall, the decay of standing dead, and the hourly litterfall totals that the soil model receives
**Last verified:** 2026-11-27

# Senescence, litterfall and turnover

## The litterfall arrays

Every litter flux in `GROSUB` is added to `CSNC(M,K,L,NZ)`, `ZSNC` and `PSNC` (C, N, P), declared `CSNC(4,0:1,0:JZ,JP,JY,JX)` (`f77src/ecosys_core/blk1cp.h:14`) and zeroed at the start of every call (`f77src/ecosys_core/grosub.f:212`):

| Index | Values | Meaning | Citation |
|---|---|---|---|
| `M` | 1 to 4 | kinetic component: protein, carbohydrate, cellulose, lignin | `f77src/ecosys_core/startq.f:82-83` |
| `K` | 0, 1 | litter complex: 0 woody, 1 non-woody | `f77src/ecosys_core/nitro.f:169`, `f77src/ecosys_core/redist.f:5010` |
| `L` | 0 to `NJ` | 0 surface residue, 1 and below soil layers | `f77src/ecosys_core/redist.f:212-218`, `f77src/ecosys_core/redist.f:4525-4530` |

`EXTRACT` sums them over plant types into `CSNT` (`f77src/ecosys_core/extract.f:49-53`), and `REDIST` adds `CSNT` to the soil organic pools `OSC`, `OSN`, `OSP` of the surface residue (`f77src/ecosys_core/redist.f:212-218`) and of each soil layer (`f77src/ecosys_core/redist.f:4525-4530`), where `07_soil_biology` decomposes them. The plant-level totals at the end of `GROSUB` are the hourly `HCSNC`, the annual cumulative `TCSNC` (output `LITTER_C`) and its surface-only part `TCSN0` (`f77src/ecosys_core/grosub.f:10144-10158`).

## Litter chemistry by plant type

The fraction of each litter source that enters each kinetic component, `CFOPC(source, M)`, is set once per plant type in `STARTQ` (`f77src/ecosys_core/startq.f:82-226`). Sources are 0 nonstructural, 1 foliar, 2 non-foliar, 3 stalk (woody), 4 fine root, 5 coarse woody (`f77src/ecosys_core/startq.f:85-86`). Values for `M` = protein, carbohydrate, cellulose, lignin:

| Plant class (test, in order) | foliar (1) | non-foliar (2) | stalk (3) | fine root (4) | Citation |
|---|---|---|---|---|---|
| nonstructural, every type (source 0) | 0.00, 0.67, 0.33, 0.00 | | | | `f77src/ecosys_core/startq.f:90-93` |
| non-vascular, `IGTYP=0` | 0.07, 0.25, 0.30, 0.38 | same | same | same | `f77src/ecosys_core/startq.f:97-105`, `f77src/ecosys_core/startq.f:161-165`, `f77src/ecosys_core/startq.f:189-193` |
| N2 fixer, `INTYP` not 0 (foliar and non-foliar only) | 0.16, 0.38, 0.34, 0.12 | 0.07, 0.41, 0.37, 0.15 | by the classes below | by the classes below | `f77src/ecosys_core/startq.f:109-117` |
| `IBTYP=0` or `IGTYP<=1` ("annuals, grasses, shrubs") | 0.08, 0.41, 0.36, 0.15 | 0.07, 0.41, 0.36, 0.16 | 0.03, 0.25, 0.57, 0.15 | 0.057, 0.263, 0.542, 0.138 | `f77src/ecosys_core/startq.f:121-129`, `f77src/ecosys_core/startq.f:169-173`, `f77src/ecosys_core/startq.f:197-201` |
| `IBTYP` 1 or 3 ("deciduous trees") | 0.07, 0.34, 0.36, 0.23 | 0.000, 0.045, 0.660, 0.295 | 0.00, 0.045, 0.660, 0.295 | 0.059, 0.308, 0.464, 0.169 | `f77src/ecosys_core/startq.f:133-141`, `f77src/ecosys_core/startq.f:177-181`, `f77src/ecosys_core/startq.f:205-209` |
| otherwise ("coniferous trees") | 0.07, 0.25, 0.38, 0.30 | 0.000, 0.045, 0.660, 0.295 | as deciduous | as deciduous | `f77src/ecosys_core/startq.f:145-153` |
| coarse woody (source 5), every type | | | | 0.00, 0.045, 0.660, 0.295 | `f77src/ecosys_core/startq.f:222-225` |

The tests are ordered: a woody plant with `IGTYP=2`, `IBTYP` not 0 and `INTYP` not 0 gets the N2-fixer foliar and non-foliar chemistry, the tree stalk chemistry (deciduous and coniferous share one stalk class, `f77src/ecosys_core/startq.f:175-181`) and the tree fine-root chemistry (identical values for the two tree classes). An N2-fixing bryophyte gets the non-vascular chemistry because that test comes first (`f77src/ecosys_core/startq.f:97-109`). N and P are spread over the same components in proportion to C times a reference ratio per component, `CFOPN(n,M) = CFOPC(n,M)*CNOPC(M)/sum(CFOPC*CNOPC)` with `CNOPC` = 0.020, 0.010, 0.010, 0.020 and `CPOPC` = 0.0020, 0.0010, 0.0010, 0.0020 (`f77src/ecosys_core/startq.f:232-251`).

## Woody versus non-woody

The woody fraction of each organ decides whether its litter goes to the woody complex `K=0` with the coarse woody chemistry `CFOPC(5,*)` or to `K=1` with the organ's own chemistry. The fractions `FWODB` (leaf, petiole), `FWOOD` (stalk) and `FWODR` (root) are recomputed every hour; they are all non-woody when `IBTYP=0`, `IGTYP<=1` or the plant has no stalk, and otherwise the stalk and root non-woody fractions come from the sapwood:stalk ratio (`f77src/ecosys_core/grosub.f:337-349`). Leaves and petioles of woody plants are always non-woody, `FWODB(1)=1.0` (`f77src/ecosys_core/grosub.f:339`, `f77src/ecosys_core/grosub.f:343`). The N and P versions used for litter are derived at `f77src/ecosys_core/grosub.f:361-378`.

## Routing by turnover type (IBTYP) and growth type (IGTYP)

`IBTYP` (record 1, see [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md)) appears in this half of `grosub.f` mainly through one test, `IBTYP.EQ.0.OR.IGTYP.LE.1`, which separates herbaceous-like plants from woody ones. The leaf and petiole turnover rates indexed by `IBTYP` (`FXFB`, `FRSV`) act in the first half of the file (`f77src/ecosys_core/grosub.f:2312`, `f77src/ecosys_core/grosub.f:4053`; see `09a_plant_growth_phenology_and_carbon`), and `IBTYP` not 0 also divides the phenology rates by 25 on read (`f77src/ecosys_core/readq.f:576-581`).

| Organ or pool | `IBTYP=0` or `IGTYP<=1` | woody (`IBTYP` 1 to 3 and `IGTYP>=2`) | Citation |
|---|---|---|---|
| Stalk of a dead branch | surface non-woody litter with stalk chemistry `CFOPC(3,*)` | standing dead `WTSTDG`, coarse woody chemistry `CFOPC(5,*)` | `f77src/ecosys_core/grosub.f:8845-8859` |
| Stalk at plant death | same | same | `f77src/ecosys_core/grosub.f:9267-9281` |
| Standing dead falling | to surface non-woody litter `K=1` | to surface woody litter `K=0` | `f77src/ecosys_core/grosub.f:10124-10132` |
| Root to storage after leaf-off | `FXFR(IBTYP)` = 1.0E-02 h-1 for 0, 1 | 1.0E-05 h-1 for 2, 5.0E-05 h-1 for 3 | `f77src/ecosys_core/grosub.f:6732`, `f77src/ecosys_core/grosub.f:156` |
| Roots, leaves, petioles | all non-woody | split by `FWODR`, `FWODB` | `f77src/ecosys_core/grosub.f:337-349` |
| Tillage | population reduced, branches and roots to litter | not affected | `f77src/ecosys_core/grosub.f:8326-8328` |
| Harvested woody parts | surface non-woody litter | standing dead, or surface woody and non-woody litter by `FWOOD` | `f77src/ecosys_core/grosub.f:9959-9985` |

## Root, mycorrhizal and nodule litterfall during growth

Living roots shed litter only when senescing on a carbon deficit (the mechanism is on [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md)). The litter goes into the soil layer `L` of the senescing tissue: the woody share to `K=0` with `CFOPC(5,*)` and the rest to `K=1` with the fine-root chemistry `CFOPC(4,*)`, for secondary roots (`f77src/ecosys_core/grosub.f:5150-5163`) and primary roots (`f77src/ecosys_core/grosub.f:5526-5539`). Mycorrhizae lost with secondary roots go the same way, plus their nonstructural pool with `CFOPC(0,*)` (`f77src/ecosys_core/grosub.f:5691-5710`). Root-nodule litter goes to `K=1` of the layer with fine-root chemistry (`f77src/ecosys_core/grosub.f:6468-6475`); canopy-bacteria litter goes to the surface with foliar chemistry (`f77src/ecosys_core/grosub.f:4608-4615`). The litterfall of leaves and petioles during growth (senescence by node, autumn leaf-off) is in the first half of the file.

## Dead branches (lines 8716 to 9032)

At the hour of solar noon, after emergence, and for perennials always (for annuals only from the harvest date on), every branch with `IDTHB=1` is reset and shed (`f77src/ecosys_core/grosub.f:8743-8752`). Branch death itself is set in the first half of the file (`f77src/ecosys_core/grosub.f:3024`, `f77src/ecosys_core/grosub.f:3043`) or by harvest (`f77src/ecosys_core/grosub.f:8050-8051`).

- Phenology of the branch is reset to its initial state: node number to `XTLI`, maturity group to `GROUPI`, leaf-out and leaf-off counters to 0, the `IDAY` stage dates cleared (`f77src/ecosys_core/grosub.f:8753-8780`).
- To surface litter (`f77src/ecosys_core/grosub.f:8802-8860`): canopy-bacteria nonstructural pool with `CFOPC(0,*)`; non-woody leaf plus canopy-bacteria mass with `CFOPC(1,*)`; non-woody petiole plus husk and ear with `CFOPC(2,*)`; woody leaf and petiole with `CFOPC(5,*)` to `K=0`; the stalk as in the routing table.
- Grain goes to seasonal storage for annuals with `IWTYP` not 0, otherwise to litter with `CFOPC(2,*)` (`f77src/ecosys_core/grosub.f:8830-8844`).
- The branch's nonstructural C, N, P (and C4 pools) go to seasonal storage, not litter (`f77src/ecosys_core/grosub.f:8872-8875`); its stalk reserve goes to litter, except under grazing, when it also goes to storage (`f77src/ecosys_core/grosub.f:8876-8889`).
- When every branch is dead the shoot is marked dead (`IDTHP=1`) and the plant's root fate is decided (`f77src/ecosys_core/grosub.f:9004-9031`; see [mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md)).

## Dead roots (lines 9034 to 9193)

When `IDTHR=1`, for both populations and every soil layer to `NJ`, the nonstructural pools go to `K=1` with `CFOPC(0,*)`, the primary and secondary structure to `K=0` (woody share, `CFOPC(5,*)`) and `K=1` (`CFOPC(4,*)`), root gases are released, and all root state is zeroed (`f77src/ecosys_core/grosub.f:9050-9147`). Root nodules go to `K=1` (`f77src/ecosys_core/grosub.f:9157-9172`). Depth and axis count are reset: `RTDP1=SDPTH`, `NINR=NG`, `NRT=0` (`f77src/ecosys_core/grosub.f:9182-9192`).

## Standing dead

Standing dead `WTSTDG(M)`, `WTSTDN`, `WTSTDP` receives the woody stalk of dead branches and plants and harvested woody parts. It falls to the surface every hour at `1.5814E-05*TFN3` of its mass per component, where `TFN3` is the canopy temperature function (`f77src/ecosys_core/grosub.f:10120-10136`). `TFN3` is 1 at 25 °C (`f77src/ecosys_core/uptake.f:947`, `f77src/ecosys_core/uptake.f:956`), where this is about 0.139 per year, a mean residence of about 7 years; colder canopies hold standing dead longer. The initial standing dead comes from `WTSTDI` in the plant-type file (record 8) on the first scene of a run that does not resume (`f77src/ecosys_core/startq.f:601-611`). The total `WTSTG` (output `STG_DEAD_C`) is summed at `f77src/ecosys_core/grosub.f:10164-10169`.

## Hard-coded constants

| Name | Value | Citation | Controls |
|---|---|---|---|
| `CFOPC` tables | see above | `f77src/ecosys_core/startq.f:90-225` | litter chemistry by plant class and organ |
| `CNOPC`, `CPOPC` | 0.020, 0.010, 0.010, 0.020; 0.0020, 0.0010, 0.0010, 0.0020 | `f77src/ecosys_core/startq.f:232-239` | how litter N and P spread over components |
| 1.5814E-05 | h-1 | `f77src/ecosys_core/grosub.f:10121-10123` | fall rate of standing dead |
| `FSTK` | 0.05 | `f77src/ecosys_core/grosub.f:103` | stalk fraction used in the root woody fraction (`FRTX`) |
| `FXFR(0:3)` | 1.0E-02, 1.0E-02, 1.0E-05, 5.0E-05 h-1 | `f77src/ecosys_core/grosub.f:156` | root-to-storage rate by `IBTYP` |

## Source surprises

- **There is no root turnover rate.** Fine roots of a living plant become litter only through the carbon-deficit senescence of the root budget; a well-supplied root system sheds no litter until death or disturbance (`f77src/ecosys_core/grosub.f:5478-5539`).
- **Branch nonstructural carbon is never litter.** When a branch dies its `CPOOL`, `ZPOOL`, `PPOOL` go to seasonal storage (`f77src/ecosys_core/grosub.f:8872-8875`), which keeps a perennial alive through branch loss.
- **The routing test does not look at `IWTYP`.** Whether a plant is evergreen or deciduous in phenology does not change where dead stalks and roots go; only `IBTYP` and `IGTYP` do.
