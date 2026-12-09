**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Shoot senescence, remobilization and litterfall in the first half of `GROSUB` (lines 1 to 5267): the litterfall arrays, remobilization coefficients, oldest-leaf turnover, the carbon-deficit and autumn senescence cascade (reserve, leaves, petioles, stalk, storage, branch death), excess leaf N and P recovery, the spring reset, end-of-season reproductive and stalk litterfall, and annual self-seeding
**Last verified:** 2026-11-27

# Senescence, remobilization and litterfall (shoot)

Shoot litter leaves the plant only through the paths on this page (harvest, grazing, fire and tillage litter come later in `GROSUB` and are in `09b_plant_growth_nutrients_roots_and_turnover`). For the arctic hillslope case these paths set leaf lifespan, autumn leaf fall and the litter input of each shrub, so they are as calibration-critical as allocation.

## Litterfall arrays

`CSNC(M,K,L,NZ)`, `ZSNC`, `PSNC` hold the C, N, P litterfall of plant type `NZ` in the current hour, dimensioned `(4, 0:1, 0:JZ, ...)` (f77src/ecosys_core/blk1cp.h:14) and zeroed at the start of each `GROSUB` call (f77src/ecosys_core/grosub.f:206-215). `M=1..4` are the litter kinetic components protein, carbohydrate, cellulose and lignin (f77src/ecosys_core/startq.f:82-83); `K=0` is woody and `K=1` non-woody litter (the code pairs `K=0` with the woody fractions `FWODB(0)`, `FWOOD(0)` and `K=1` with the non-woody ones, f77src/ecosys_core/grosub.f:2124-2135); `L=0` is the surface and `L>=1` the soil layers. Each senesced organ mass is split over `M` by the litter-chemistry fractions `CFOPC(n,M)` set in `STARTQ` by organ class `n`: 0 nonstructural, 1 foliar, 2 non-foliar, 3 stalk, 4 root, 5 coarse woody (f77src/ecosys_core/startq.f:84-86; [initialization.md](../02_inputs_and_initialization/initialization.md)). `EXTRACT` adds the plant-type arrays into the cell litter input `CSNT` (f77src/ecosys_core/extract.f:41; f77src/ecosys_core/extract.f:51).

## Remobilization coefficients

Senescing structure is split into a remobilized part returned to nonstructural pools and a litter part. For shoots the coefficients depend on the branch's nonstructural C, N, P concentrations and on `IGTYP` (f77src/ecosys_core/grosub.f:2038-2058):

$$RCCC=RCCZ(IGTYP)+CCC\cdot RCCY(IGTYP),\qquad RCCN=CNC\cdot RCCX(IGTYP),\qquad RCCP=CPC\cdot RCCQ(IGTYP)$$

with `CCC=min(1, CZPOLB/(CZPOLB+CCPOLB*CNKI), CPPOLB/(CPPOLB+CCPOLB*CPKI))` high when the branch is N- and P-rich relative to C, and `CNC=CCPOLB/(CCPOLB+CZPOLB/CNKI)`, `CPC` likewise, high when it is N- or P-poor (f77src/ecosys_core/grosub.f:2040-2050). All three are 0 before emergence (f77src/ecosys_core/grosub.f:2051-2055). A senescing organ returns the fraction `RCCC` of its C, and of its N the fraction `RCCN+(1-RCCN)*RCCC` (P likewise) (f77src/ecosys_core/grosub.f:2417-2419).

| `IGTYP` | `RCCZ` | `RCCY` | `RCCX`, `RCCQ` | C returned, range |
|---|---|---|---|---|
| 0 (bryophyte, per the source comment at f77src/ecosys_core/grosub.f:814) | 0.167 | 0.333 | 0.417 | 0.167 to 0.500 |
| 1 (graminoid) | 0.167 | 0.333 | 0.833 | 0.167 to 0.500 |
| 2 (shrub, tree) | 0.167 | 0.167 | 0.833 | 0.167 to 0.333 |
| 3 | 0.056 | 0.333 | 0.833 | 0.056 to 0.389 |

(values f77src/ecosys_core/grosub.f:133-136). N-poor plants resorb more N; C-poor, N-rich plants resorb more C.

## Three triggers of shoot senescence

| Trigger | When | Amount | Where the remobilized C goes | Citation |
|---|---|---|---|---|
| oldest-leaf turnover | branch active (`IFLGG=1`) and more than 24 leaves (`KVSTG>24`) | node `KVSTG-24` loses `FSNC=TFN3*XRLA` per hour of the leaf, petiole and N, P mass it had when the newest leaf appeared | all to the branch pool | (f77src/ecosys_core/grosub.f:2069-2277) |
| carbon deficit `SNCR` | maintenance exceeds nonstructural-C oxidation | the deficit | respired (it was already counted in `RCO2T`) | (f77src/ecosys_core/grosub.f:1424; f77src/ecosys_core/grosub.f:1487) |
| autumn phenological senescence `SNCZ` | perennial in autumn mode (`IFLGZ=1`) during a qualifying hour (`IFLGY=1`) | `FXFB(IBTYP)*WTLSB*min(1, FLGZ/FLGZX)`, `FLGZX=240` h | to the branch pool | (f77src/ecosys_core/grosub.f:2311-2316; f77src/ecosys_core/grosub.f:65) |

**Oldest-leaf turnover.** When a new leaf index appears (`IFLGP=1`), the masses of the node that is now 24 below are recorded with their remobilizable parts (f77src/ecosys_core/grosub.f:2085-2099), and that node's stalk internode is moved into a residual-stalk pool `WTSTXB` and the node's stalk cleared (f77src/ecosys_core/grosub.f:2195-2206). Each hour the fraction `FSNC` of the recorded leaf and petiole mass is senesced, the non-remobilizable part to foliar (leaf) and non-foliar (petiole) litter (f77src/ecosys_core/grosub.f:2105-2169; f77src/ecosys_core/grosub.f:2213-2275). Because this rate is the leaf-appearance rate itself, a branch carries about 25 leaf cohorts and a leaf lives about 25 leaf-appearance intervals; for woody types, whose `XRLA` is divided by 25 on read, this is the long-lived-leaf mechanism. This is a reading of the rate equations, not a run result.

**Autumn qualifying hours.** Autumn mode starts when the leafoff hours reach `FVRN(IWTYP)*VRNX` (0.75 for evergreens, 0.5 otherwise) for perennials, or at `IDAY(8)` for annuals (f77src/ecosys_core/grosub.f:599-603). An hour qualifies (`IFLGY=1`, and the ramp `FLGZ` gains an hour) for annuals and evergreens always, for cold-deciduous types (`IWTYP` 1 or 3) only when canopy temperature `TCC` is below the chilling temperature `CTC`, and for drought types (`IWTYP>=2`) only when `PSILT<PSILY(IGTYP)` (f77src/ecosys_core/grosub.f:604-615). Outside autumn mode `FLGZ` is reset to 0 (f77src/ecosys_core/grosub.f:622-626). So the autumn leaf drop of a cold-deciduous shrub runs only in hours colder than its `CTC`, and reaches full rate after 240 such hours; with `FXFB(1)=0.01` h-1 and C returned at the fraction `RCCC`, leaf plus petiole mass falls by about `0.01/RCCC` per qualifying hour at full rate. For `IBTYP` 2 and 3 the rate constant is 1E-05 and 5E-05 h-1 (f77src/ecosys_core/grosub.f:155).

## The senescence cascade

The total senescence demand of the branch is `SNCX=SNCR+SNCZ`, of which the share `SNCF=SNCZ/SNCX` is phenological (f77src/ecosys_core/grosub.f:2317-2319). Before the cascade, when not in autumn mode, the stalk reserve pays the deficit at up to `VMXC*WTRSVB*TFN3` per hour (f77src/ecosys_core/grosub.f:2287-2293). Then, in `KSNC=INT(0.5*(KVSTG-KVSTGN))+1` passes, each carrying `SNCX/KSNC` (f77src/ecosys_core/grosub.f:2320-2322; f77src/ecosys_core/grosub.f:2396-2397):

1. **Leaves and petioles, lowest node first.** At each node from `KN` (one below the lowest node with petiole protein) to the youngest, the pass's demand is split by the node's leaf and petiole masses; the fraction `min(1, demand/(RCCC*mass))` of each organ is senesced. Of its remobilizable C, the share `SNCF` returns to `CPOOL` and the rest is the respired deficit; its remobilizable N and P all return; the non-remobilizable remainder is foliar or non-foliar litter (f77src/ecosys_core/grosub.f:2398-2709; f77src/ecosys_core/grosub.f:2504-2506; f77src/ecosys_core/grosub.f:2656-2658). Because each unit of C remobilized from a leaf carries `(1-RCCC)/RCCC` units of litter, a carbon deficit produces leaf litter 1 to 5 times its own size for `IGTYP` 0 to 2 (table above).
2. **Stalk reserve.** What the pass has not met, times `1-SNCF`, is taken from the reserve if the reserve can cover it (f77src/ecosys_core/grosub.f:2711-2723).
3. **Stalk, top node down** (perennials only). The demand is doubled by `FXFS=1.0`; only the sapwood fraction `WVSTKB/WTSTKB` of each internode is remobilizable; half of the remobilized C (`SNCF=0.5`) and all remobilized N, P go to the reserve, the rest of the senesced internode to stalk litter (f77src/ecosys_core/grosub.f:2736-2885; f77src/ecosys_core/grosub.f:66), then the residual stalk `WTSTXB` the same way (f77src/ecosys_core/grosub.f:2892-3010).
4. **Seasonal storage** pays what is left (f77src/ecosys_core/grosub.f:3018-3022).
5. **Branch death.** If storage cannot pay, a perennial branch dies (`IDTHB=1`) (f77src/ecosys_core/grosub.f:3023-3024); all branches of a woody plant die with its main branch (f77src/ecosys_core/grosub.f:3042-3043). An annual branch is not killed here.

After the cascade, each leaf's structural N and P above `ZPLFM=0.33` of the maximum ratio move to the branch pool at `1E-03` of the concentration difference per hour, N and P moving together with a 10:1 coupling (f77src/ecosys_core/grosub.f:3047-3074; f77src/ecosys_core/grosub.f:101).

## Spring reset, end of season and self-seeding

| Event | Who | What becomes litter or is reset | Citation |
|---|---|---|---|
| spring reset (leafout, `IFLGE=0`, `VRNS>=VRNL`) | perennials | stage counters and `IDAY(2..10)` cleared, `IDAY(1)` = today | (f77src/ecosys_core/grosub.f:3641-3660) |
| same | perennial `IBTYP=0` | all remaining leaves and petioles (foliar and non-foliar classes); node counters back to `XTLI` and leaf 1 | (f77src/ecosys_core/grosub.f:3683-3730) |
| same | all perennials | all husk, ear and grain (non-foliar class); seed numbers and size zeroed | (f77src/ecosys_core/grosub.f:3736-3757) |
| same | perennial `IBTYP=0` or `IGTYP<=1` | all stalk and residual stalk (stalk class); internodes cleared | (f77src/ecosys_core/grosub.f:3758-3780) |
| end of season (`IFLGR=1` from leafoff, for `IFLGQX=960` h) | perennials, and annuals with `IWTYP>1` | `FSNR=2.884E-03` h-1 of husk and ear, and of grain unless a self-seeding annual (then to seasonal storage) | (f77src/ecosys_core/grosub.f:3804-3847; f77src/ecosys_core/grosub.f:64-65) |
| same | perennial `IBTYP=0` or `IGTYP<=1` | `FSNR` h-1 of stalk | (f77src/ecosys_core/grosub.f:3851-3874) |
| self-seeding | annual with `IWTYP` not 0, main branch, during the end-of-season period | schedules a grain harvest with reseeding (`IHVST=1`, `JHVST=2`) and marks the plant for reinitialization (`IFLGI=1`) | (f77src/ecosys_core/grosub.f:3897-3920) |

`FSNR` is a decay of about 10 days half-life; over the 960-h period about 94 % of the reproductive organs fall (computed from the cited constants). For a deciduous shrub (`IBTYP=1`, `IGTYP=2`) the stalk is never dropped by these rules; it leaves only through the cascade above, harvest or disturbance.

## Constants

| Name | Value | Where | Controls |
|---|---|---|---|
| `RCCZ`, `RCCY`, `RCCX`, `RCCQ` | by `IGTYP`, table above | (f77src/ecosys_core/grosub.f:133-136) | shoot resorption of C, N, P |
| `FXFB(0:3)` | 1E-02, 1E-02, 1E-05, 5E-05 h-1 | (f77src/ecosys_core/grosub.f:155) | autumn leaf senescence by `IBTYP` |
| `FLGZX` | 240 h | (f77src/ecosys_core/grosub.f:65) | ramp of autumn senescence |
| `FVRN(0:5)` | 0.75, 0.5, 0.5, 0.5, 0.5, 0.5 | (f77src/ecosys_core/grosub.f:165) | start of autumn mode |
| `FXFS` | 1.0 | (f77src/ecosys_core/grosub.f:66) | stalk remobilization multiplier |
| `FSNR` | 2.884E-03 h-1 | (f77src/ecosys_core/grosub.f:64) | end-of-season litterfall |
| `IFLGQX` | 960 h | (f77src/ecosys_core/grosub.f:65) | length of end-of-season litterfall |
| 24 nodes | count | (f77src/ecosys_core/grosub.f:2070) | leaf cohorts kept before oldest-leaf turnover |
| 1E-03, 10:1 | rate, N:P coupling | (f77src/ecosys_core/grosub.f:3056-3063) | excess leaf N, P recovery |

## Source surprises (this page)

1. **Stalk litter overwrites the non-woody litter total.** In the stalk and residual-stalk litter loops the non-woody slot is assigned from the woody slot: `CSNC(M,1,0,...)=CSNC(M,0,0,...)+...`, and likewise `ZSNC`, `PSNC` (f77src/ecosys_core/grosub.f:2795-2800; f77src/ecosys_core/grosub.f:2865-2870; f77src/ecosys_core/grosub.f:2920-2925; f77src/ecosys_core/grosub.f:2994-2999), where every other litter update in the file adds to its own slot (for example f77src/ecosys_core/grosub.f:2130-2131). Whenever a perennial's carbon deficit reaches its stalk, the non-woody surface litter already accumulated for that plant type in the hour is replaced by the woody total. This looks like a typo that breaks the plant C, N, P balance on those hours; its size has not been measured.
2. **An active debug write.** The side-branch-to-main-stem transfer writes `'KK='` to unit 150 every time it runs (f77src/ecosys_core/grosub.f:2359), and tests against `KK`, a loop index left over from an earlier loop (f77src/ecosys_core/grosub.f:2360). The block is reachable only for multi-branch woody plants, which the branch cap prevents ([branch_node_and_canopy_structure.md](branch_node_and_canopy_structure.md)).
3. **Autumn leaf drop of cold-deciduous types runs only below `CTC`.** The chilling temperature in the plant-type file (record 4) thus times leaf fall as well as leafout chilling and seed loss (f77src/ecosys_core/grosub.f:607-610; f77src/ecosys_core/hfunc.f:694-695; f77src/ecosys_core/grosub.f:3423).
4. The comment on `IBTYP` in `GROSUB` ("0=all abve-grd, 1=all leaf+petiole, 2=none, 3=between 1,2", f77src/ecosys_core/grosub.f:327) differs from the plant-type comment (f77src/ecosys_core/readq.f:65-66); the code's behaviour is the rate table and spring-reset rules above.
