**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Plant death, reseeding and dormant seeds in `grosub.f`; the disturbance block (harvest, pruning, grazing, insect herbivory, fire, tillage) from line 6962 to 8715 and its accounting from 9596 to 10087; the plant C, N, P balance checks at the end of the routine
**Last verified:** 2026-11-27

# Mortality, disturbance and seed

## Living flags

| Flag | Meaning | Set to 1 (dead) at |
|---|---|---|
| `IDTHB(NB)` | branch living flag | first half of the file (`f77src/ecosys_core/grosub.f:3024`, `f77src/ecosys_core/grosub.f:3043`); terminating harvest or zero population (`f77src/ecosys_core/grosub.f:8050-8051`); tillage to zero population (`f77src/ecosys_core/grosub.f:8346`) |
| `IDTHP` | shoot living flag | end of root growth (`f77src/ecosys_core/grosub.f:6216-6219`); all branches dead (`f77src/ecosys_core/grosub.f:9004-9005`); whenever the root dies (`f77src/ecosys_core/grosub.f:9031`); tillage (`f77src/ecosys_core/grosub.f:8531-8533`) |
| `IDTHR` | root living flag | end of root growth (`f77src/ecosys_core/grosub.f:6216-6218`); when all branches are dead, by the rules below (`f77src/ecosys_core/grosub.f:9026-9030`); tillage (`f77src/ecosys_core/grosub.f:8532`) |
| `IDTH` | plant dead | after the whole-plant litterfall (`f77src/ecosys_core/grosub.f:9399`); tillage (`f77src/ecosys_core/grosub.f:8534`) |

The growth processes of `GROSUB` run only while the shoot or the root is alive, `IF(IDTHP.EQ.0.OR.IDTHR.EQ.0)` (`f77src/ecosys_core/grosub.f:283`); a fully dead plant only reports its soil exchange (`f77src/ecosys_core/grosub.f:6955-6960`).

## When a plant dies

1. **Storage exhaustion, checked every hour after root growth.** A perennial (`ISTYP` not 0) whose seasonal storage C `WTRVC` is at or below `ZEROL` is killed, shoot and root (`f77src/ecosys_core/grosub.f:6216-6220`). `ZEROL = ZERO*PP*1.0E+06` with `ZERO=1.0E-15` (`f77src/ecosys_core/grosub.f:10091`, `f77src/ecosys_core/starts.f:90`), so the threshold is effectively zero storage. The same test also fires when `IDTHRN` equals the number of root axes `NRT`; `IDTHRN` is 0 (`f77src/ecosys_core/grosub.f:4722`) and is never incremented, so this fires only for a plant with no root axis.
2. **All branches dead, checked at solar noon.** When every branch has been reset as dead (`f77src/ecosys_core/grosub.f:9004`), the shoot is dead, and the root dies if any of these holds (`f77src/ecosys_core/grosub.f:9026-9031`): the plant is perennial and `WTRVC < 1.0E-04*WTRT` (storage below one ten-thousandth of root C); the plant is annual; the harvest terminates it (`JHVST` not 0); the population is zero. A perennial with enough storage keeps its roots; its branch count `NBR` is reset to 1 if it is a seed bank (`IFLGI=1`) and to 0 otherwise (`f77src/ecosys_core/grosub.f:9008-9012`), and new branches are initiated in `HFUNC` (`f77src/ecosys_core/hfunc.f:272`).
3. **Tillage to zero population** (`f77src/ecosys_core/grosub.f:8531-8538`).

When both shoot and root are dead and the plant is not a seed bank (`IFLGI=0`), all branch organs, nonstructural pools and the storage reserve go to litter, standing dead takes the woody stalks, all root pools go to soil litter, and every state variable is zeroed (`f77src/ecosys_core/grosub.f:9218-9399`). Litter routing is on [senescence_litterfall_and_turnover.md](senescence_litterfall_and_turnover.md).

## Reseeding and dormant seeds

- **Dead perennials reseed the next day.** If the plant is perennial and was not removed by a terminating harvest (`JHVST=0`), its planting day `IDAY0` is set to the next day of the year (or day 1 of the next year) (`f77src/ecosys_core/grosub.f:9409-9417`). At hour 1 of that day `HFUNC` calls `STARTQ`, which re-initializes the plant type from its plant-type file and seed (`f77src/ecosys_core/hfunc.f:81-85`, `f77src/ecosys_core/hfunc.f:100-104`). The seed carbon added is booked to net biome productivity (`f77src/ecosys_core/hfunc.f:85`). The seed size `GRDM` and the planting density of the planting file therefore set how a dead perennial re-establishes.
- **Dormant seeds.** A plant type flagged as a seed bank (`IFLGI=1`, set together with a self-harvest when an annual with `IWTYP` not 0 finishes its life, `f77src/ecosys_core/grosub.f:3898-3915`) is activated when a branch that has not yet leafed out (`IFLGE=0`) accumulates the leaf-out hours `VRNS >= VRNL`: `IDAY0` becomes today, the seeding depth becomes `0.005` m below the surface `CDPTHZ(0)`, and `IFLGI` is cleared (`f77src/ecosys_core/grosub.f:10101-10111`). `VRNL` comes from the plant-type field `VRNLI` (record 4).

## The disturbance block

The disturbance code runs at solar noon on any day with a harvest type `IHVST>=0` other than grazing, or every hour while grazing (`IHVST=4`) or insect herbivory (`IHVST=6`) is scheduled (`f77src/ecosys_core/grosub.f:6967-6969`). Harvest types and their parameters come from the planting file (see [management_files.md](../02_inputs_and_initialization/management_files.md)): `IHVST` 0 none, 1 grain, 2 all above ground, 3 pruning, 4 grazing, 5 fire, 6 herbivory; `HVST` is a cutting height, a negative fraction of leaf area removed, a clumping-factor reduction for pruning, or the grazer biomass; `THIN` the population fraction removed or the specific grazing rate; `EHVST(1,*)` the fraction of leaf, non-foliar, woody and standing dead removed from the plant and `EHVST(2,*)` the fraction removed from the ecosystem (`f77src/ecosys_core/grosub.f:6964-6984`, `f77src/ecosys_core/grosub.f:7058-7061`).

| Step | What happens | Citation |
|---|---|---|
| Population | `PP` reduced by `THIN`, or reset to the initial density when `JHVST=2` (terminate and reseed) | `f77src/ecosys_core/grosub.f:6987-6996` |
| Pruning | clumping factor `CF` multiplied by `HVST` | `f77src/ecosys_core/grosub.f:6997-6999` |
| Leaf-area target | for a negative `HVST`, the cutting height that removes that fraction of the combined canopy leaf area | `f77src/ecosys_core/grosub.f:7000-7024` |
| Grazing demand | `WHVSTT = HVST*THIN*0.45/24*AREA*WTSHT/WTSHTA`, scaled by canopy temperature `TFN3` for insects; `WTSHTA` is the mean shoot mass of the landscape grazing section (`f77src/ecosys_core/grosub.f:181-198`) | `f77src/ecosys_core/grosub.f:7044-7052` |
| Grazing allocation | demand met from leaf, then petiole, husk, ear, grain, then stalk and reserve; unmet demand passed to the next organ | `f77src/ecosys_core/grosub.f:7066-7170` |
| Canopy cut | leaves, petioles and stalks removed from the top of the canopy down, layer by layer and node by node | `f77src/ecosys_core/grosub.f:7189-7811` |
| Herbaceous regrowth | for `IBTYP=0` or `IGTYP<=1` cut below the canopy height, the branch phenology is reset to emergence | `f77src/ecosys_core/grosub.f:8000-8036` |
| Roots, harvest | `(1-THIN)` of roots, nodules, nonstructural pools and storage remain; the rest goes to soil litter | `f77src/ecosys_core/grosub.f:8088-8098`, `f77src/ecosys_core/grosub.f:8118-8309` |
| Roots, fire | no burn if the layer is wetter than `FVLWB`, its SOC concentration is at or below `FORGC`, or no fire disturbance (`ITILL=22`) is scheduled; otherwise `XHVST = 1 - DCORP*EHVST(1,3)*min(1, (CORGC-FORGC)/(0.55E+06-FORGC))`, with N and P combusted at `EFIRE` 0.917 and 0.167 relative to C | `f77src/ecosys_core/grosub.f:8100-8116`, `f77src/ecosys_core/grosub.f:161` |
| Tillage | only for `IBTYP=0` or `IGTYP<=1`, not on the planting day; the population, branches and roots are reduced by the soil-management factor `XCORP` and the removed part goes to litter | `f77src/ecosys_core/grosub.f:8326-8715` |
| Standing dead | removed by `EHVST(1,4)` or `THIN`, or by grazers | `f77src/ecosys_core/grosub.f:9611-9649` |
| Removal from the ecosystem | per harvest type, the fraction `EHVST(2,*)` of each removed class leaves the ecosystem and the rest becomes litter; under grazing the fraction of N and P that leaves is half that of C, `0.5*EHVST(2,*)` | `f77src/ecosys_core/grosub.f:9668-9759` |
| Manure | under grazing the grazed material that does not leave returns as the next day's fertilizer: C, N and P to the organic-amendment slots `FERT(17..19)` and half of the N to the broadcast-urea slot `FERT(3)` (slot meanings `f77src/ecosys_core/reads.f:874`, `f77src/ecosys_core/reads.f:898-899`; use `f77src/ecosys_core/hour1.f:3083`, `f77src/ecosys_core/hour1.f:3110-3112`) | `f77src/ecosys_core/grosub.f:9766-9774` |
| Fire emissions | the combusted C goes to `VCO2F` and `VCH4F`, N to `VNH3F`, P to `VPO4F` | `f77src/ecosys_core/grosub.f:9804-9840`, `f77src/ecosys_core/grosub.f:9884-9892` |
| Harvest totals | `HVSTC`, `HVSTN`, `HVSTP`, net biome productivity `TNBP`; grazed C is split by `GY=1.0` to removal and `GZ=0` to animal respiration | `f77src/ecosys_core/grosub.f:9862-9924`, `f77src/ecosys_core/grosub.f:101-102` |
| Litter from harvest, fire, grazing | to surface litter and standing dead | `f77src/ecosys_core/grosub.f:9944-10087` |

## Plant C, N and P balance checks (lines 10170 to 10264)

For active plants `GROSUB` computes the balances `BALC`, `BALN`, `BALP`: stocks (shoot, root, nodules, storage, standing dead) plus cumulative losses (respiration through `ZNPP`, litterfall, harvest, fire emissions) minus cumulative gains (fixation, uptake, seed) (`f77src/ecosys_core/grosub.f:10185-10256`). They are only computed, not enforced; the debug writes are commented out (`f77src/ecosys_core/grosub.f:10191-10208`). A large drift in `BALN` or `BALP` from one day to the next is a sign of one of the defects below.

## Hard-coded constants

| Name | Value | Citation | Controls |
|---|---|---|---|
| 1.0E-04 | ratio | `f77src/ecosys_core/grosub.f:9026` | storage:root C below which a perennial's roots die once all branches are dead |
| `ZEROL` | `1.0E-15*PP*1.0E+06` g C | `f77src/ecosys_core/grosub.f:10091` | storage C at which a perennial dies outright |
| 0.005 m | depth | `f77src/ecosys_core/grosub.f:10107` | seeding depth of an activated dormant seed |
| 0.45/24 | g C g-1 dry mass, h d-1 | `f77src/ecosys_core/grosub.f:7045` | converts the daily grazing rate per grazer biomass to hourly C |
| `EFIRE` | 0.917, 0.167 | `f77src/ecosys_core/grosub.f:161` | N and P combusted relative to C |
| 0.55E+06 | g C m-3 | `f77src/ecosys_core/grosub.f:8110` | SOC concentration at which a burning layer loses `DCORP*EHVST(1,3)` of its roots |
| 0.5 | fraction | `f77src/ecosys_core/grosub.f:9746-9759`, `f77src/ecosys_core/grosub.f:9768-9771` | grazing removal of N and P relative to C; manure N split between organic and urea slots |
| `GY`, `GZ` | 1.0, 0.0 | `f77src/ecosys_core/grosub.f:101-102` | grazed C to removal versus animal respiration |

## Source surprises

- **`IDTHRN` is never incremented** (`f77src/ecosys_core/grosub.f:4722`, `f77src/ecosys_core/grosub.f:6216`), so the root-death test that compares it with `NRT` is reduced to "the plant has no root axis".
- **Fire litter on woody plants multiplies instead of adds.** The continuation at `f77src/ecosys_core/grosub.f:10048-10049` reads `CSNC(M,0,0)=CSNC(M,0,0)` followed by `2*CFOPC(3,M)*(WTHTR4+WTHTX4)*FWOOD(0)`: the continuation character is `2` and the expression begins with `*`, so the surface woody litter C already accumulated this hour is multiplied by the burnt standing-dead term rather than incremented by it. The N and P lines that follow use `+` (`f77src/ecosys_core/grosub.f:10050-10053`).
- **Harvested woody P to non-woody litter uses the woody fraction.** `PSNC(M,1,0)` is incremented with `FWOODP(0)` where the C and N lines use `FWOOD(1)` and `FWOODN(1)` (`f77src/ecosys_core/grosub.f:9979-9984`).
- **Grazing litter totals overwrite N and P.** `TZSN0=TZSNC+...` and `TPSN0=TPSNC+...` (`f77src/ecosys_core/grosub.f:10086-10087`) assign the total litterfall to the surface-only accumulator instead of adding to it, unlike the C line above them (`f77src/ecosys_core/grosub.f:10085`).
- **`BALP` counts standing-dead component 1 twice**: `+WTSTDP(1)+WTSTGP` (`f77src/ecosys_core/grosub.f:10255`), where `WTSTGP` already includes `WTSTDP(1)` (`f77src/ecosys_core/grosub.f:10168-10169`).
- **Fire litter retains all non-combusted N in the lignin component.** In the fire branch, the N and P left after combustion but not removed are added to `ZSNC(4,...)` and `PSNC(4,...)` inside the loop over components, so they accumulate in component 4 (lignin) of the litter (`f77src/ecosys_core/grosub.f:10022-10029`, `f77src/ecosys_core/grosub.f:10037-10040`).
- `grosub.f` has CRLF line endings at this commit, like the shipped plant-type files `ndlf62` and `bspruce2`; a line-oriented tool that matches on `$` must allow a trailing carriage return.
