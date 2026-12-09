**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Plant phenology in `HFUNC` (`f77src/ecosys_core/hfunc.f`, 889 lines): plant activation, emergence, branch and root-axis addition, node initiation and leaf appearance, the ten growth-stage dates, floral initiation and photoperiod, and the leafout and leafoff hour counters for each phenology type, with how GROSUB and STOMATE close the cycle
**Last verified:** 2026-11-27

# Phenology (`HFUNC`)

`SOIL` calls `HFUNC` once per hour, after `NITRO` and before `UPTAKE` and `GROSUB` (f77src/ecosys_driver/soil.f:120-138). `HFUNC` loops over every column, row and occupied plant slot (f77src/ecosys_core/hfunc.f:49-51) and acts only on slots that have a plant-type file (`DATAP` not `'NO'`, f77src/ecosys_core/hfunc.f:56). It moves no mass. It sets dates (`IDAY`), hour counters (`VRNS`, `VRNF`, `VRNY`, `VRNZ`), node counters (`PSTG`, `VSTG`, `KVSTG`) and flags (`IFLGC`, `IFLGE`, `IFLGF`, `IFLGG`, `IFLGP`) that `STOMATE` and `GROSUB` read later in the hour.

Because `HFUNC` runs before `UPTAKE`, the inputs it takes from `UPTAKE` are the previous hour's values: the canopy growth temperature `TKG`/`TCG` (soil-surface temperature before emergence, canopy temperature after, f77src/ecosys_core/uptake.f:932-939), the canopy total and turgor water potentials `PSILT` and `PSILG` (solved iteratively at f77src/ecosys_core/uptake.f:746 and f77src/ecosys_core/uptake.f:538, or set from soil water at f77src/ecosys_core/uptake.f:789 and f77src/ecosys_core/uptake.f:796) and the root O2 stress ratio `OSTR` (actual over demanded O2 uptake, f77src/ecosys_core/uptake.f:1879-1880; f77src/ecosys_core/uptake.f:2741-2745). Day lengths are daily: `DAY` copies the current day length `DYLN` into `DYLX` (previous day) and recomputes `DYLN` once per day (f77src/ecosys_core/day.f:185-192), and `DYLM` is the site maximum day length set by `READI` (f77src/ecosys_core/readi.f:141-145). Every hour of a day therefore sees the same "lengthening" (`DYLN.GE.DYLX`) or "shortening" (`DYLN.LT.DYLX`) state. Equal day lengths count as lengthening (f77src/ecosys_core/hfunc.f:628).

The plant-type fields named on this page are documented field by field in [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md); the transformations `READQ` applies (for example `XRNI`, `XRLA`, `XTLI` divided by 25 when `IBTYP` is not 0, and the per-branch `VRNL`, `VRNX` arrays built from `VRNLI`, `VRNXI`) are in its "Transformations applied on read" table.

## Hard-coded constants in `hfunc.f`

| Name | Value | Where | What it controls |
|---|---|---|---|
| `PSILM` | 0.1 MPa | (f77src/ecosys_core/hfunc.f:45) | minimum root turgor `PSIRG` for adding a branch or root axis (f77src/ecosys_core/hfunc.f:260; f77src/ecosys_core/hfunc.f:296) and minimum canopy turgor `PSILG` for counting leafout hours in phenology type 3 (f77src/ecosys_core/hfunc.f:821-828) |
| `PSILX` | -0.2 MPa | (f77src/ecosys_core/hfunc.f:45) | canopy water potential `PSILT` at or above which a drought-deciduous branch counts a leafout hour (f77src/ecosys_core/hfunc.f:754) |
| `PSILY(0:3)` | -200, -2, -2, -2 MPa | (f77src/ecosys_core/hfunc.f:47) | indexed by `IGTYP`: `PSILT` below which a drought-deciduous branch counts a leafoff hour and loses leafout hours (f77src/ecosys_core/hfunc.f:758; f77src/ecosys_core/hfunc.f:784; f77src/ecosys_core/hfunc.f:859); -200 MPa for `IGTYP=0` (bryophytes) means drought never triggers leafoff there; also the water-stress hour counter `WSTR` (f77src/ecosys_core/hfunc.f:878-880). The same values are declared again in `grosub.f` (f77src/ecosys_core/grosub.f:162) |
| `GSTGG` | 2.00 | (f77src/ecosys_core/hfunc.f:46) | vegetative stage length after floral initiation, in units of `GROUPI` nodes (f77src/ecosys_core/hfunc.f:393) |
| `GSTGR` | 0.667 | (f77src/ecosys_core/hfunc.f:46) | reproductive stage length after anthesis, in units of `GROUPI` nodes (f77src/ecosys_core/hfunc.f:399) |
| `VRNE` | 3600 h | (f77src/ecosys_core/hfunc.f:46) | run of shortening (`IWTYP=4`) or lengthening (`IWTYP=5`) days after which a drought-deciduous branch's leafoff counter is forced up (f77src/ecosys_core/hfunc.f:787-795) |
| `NBX(0:3)` | 5, 1, 1, 1 | (f77src/ecosys_core/hfunc.f:48) | indexed by `IBTYP`: maximum number of computed branches (f77src/ecosys_core/hfunc.f:272); see [branch_node_and_canopy_structure.md](branch_node_and_canopy_structure.md) |
| Arrhenius terms | 24.269, 60000, 197500, 218500, 710, 8.3143 | (f77src/ecosys_core/hfunc.f:343-347) | phenology temperature function (`TFNP`) (equal to 1 at 25 °C after the thermal-adaptation offset) |
| `WFNG` slope | 0.025 MPa-1 | (f77src/ecosys_core/hfunc.f:358) | water-potential slowdown of node initiation in annuals |
| days 173 and 355 | day of year | (f77src/ecosys_core/hfunc.f:649-650; f77src/ecosys_core/hfunc.f:666-667; f77src/ecosys_core/hfunc.f:699-700) | hemisphere-dependent forced resets of the leafoff (day 173 north) and leafout (day 355 north) counters; reversed when `ALAT<0` |
| 12 h | day length | (f77src/ecosys_core/hfunc.f:704-707) | a cold-deciduous branch's leafoff counting is enabled (`IFLGF=0`) once days are shortening and shorter than 12 h; the counting itself still needs floral initiation (f77src/ecosys_core/hfunc.f:720-722) |
| decrements 1, 12, 1.5 h | hours | (f77src/ecosys_core/hfunc.f:695; f77src/ecosys_core/hfunc.f:759; f77src/ecosys_core/hfunc.f:828) | loss of leafout hours per unfavourable hour for cold (`IWTYP=1`), drought (2, 4, 5) and cold plus drought (3) types |
| `KLEAF` cap 24, `NRT` cap 10 | count | (f77src/ecosys_core/hfunc.f:615; f77src/ecosys_core/hfunc.f:302) | highest leaf index used for leaf arrays; maximum primary root axes |

## Plant activation and planting (hour 1 of each day)

On the first hour (`J.EQ.1`) `HFUNC` decides whether the plant slot is active, `IFLGC=1`, from the planting date `IDAY0`/`IYR0`, the harvest date `IDAYH`/`IYRH` and the death flag `IDTH` (f77src/ecosys_core/hfunc.f:73-110). On the planting day of the scenario's start year it calls `STARTQ` for that slot alone and adds the seed C `WTRVX` to the cell's net biome production `TNBP` (f77src/ecosys_core/hfunc.f:81-85; f77src/ecosys_core/hfunc.f:100-104); `STARTQ` resets the phenology state (all ten branches dead `IDTHB=1`, `NBR=0`, `IFLGE=IFLGF=0`, `VRNS=VRNF=0`, `PSTG=XTLI`, `GROUP=GROUPI`, all `IDAY=0`) (f77src/ecosys_core/startq.f:373-415). An active slot then gets its hourly gas-flux accumulators zeroed, `NI=NIX`, `NG` bounded by `NI`, and the main branch `NB1` set to the living branch with the smallest `NBTB` (the branch's creation rank) (f77src/ecosys_core/hfunc.f:115-149).

## Nonstructural concentrations computed here

`HFUNC` sums the branch nonstructural pools into `CPOOLP`, `ZPOOLP`, `PPOOLP` (f77src/ecosys_core/hfunc.f:136-149) and forms the concentrations that GROSUB, STOMATE and the branching thresholds use: per root layer `CCPOLR`, `CZPOLR`, `CPPOLR` = pool over root mass, 1.0 when the root mass is below `ZEROL` (f77src/ecosys_core/hfunc.f:157-173); canopy `CCPOLP`, `CZPOLP`, `CPPOLP` = pool over leaf plus petiole mass `WTLS`, clipped to 0 to 1, and 1.0 when `WTLS` is below `ZEROL` (f77src/ecosys_core/hfunc.f:181-195); per branch `CCPOLB`, `CZPOLB`, `CPPOLB` over branch leaf plus petiole mass `WTLSB`, not clipped above, 1.0 when `WTLSB` is below `ZEROP` (f77src/ecosys_core/hfunc.f:196-209). A leafless plant therefore reports a canopy C concentration of 1.0, which satisfies the branching and root-axis tests below whenever `PB` or `PR` is positive.

## Emergence

The main branch emerges (`IDAY(1,NB1)` set to today) when the hypocotyl height `HTCTL` exceeds the seeding depth `SDPTH`, the leaf plus stalk area `ARLFP+ARSTP` exceeds `ZEROL`, and the primary root depth exceeds `SDPTH` (f77src/ecosys_core/hfunc.f:224-232). Emergence switches GROSUB from the below-ground respiration path to the photosynthesising path ([carbon_balance_and_respiration.md](carbon_balance_and_respiration.md)) and switches `UPTAKE`'s growth temperature from soil to canopy (f77src/ecosys_core/uptake.f:932-939). For a perennial, GROSUB rewrites `IDAY(1)` to the leafout day at each spring reset (f77src/ecosys_core/grosub.f:3654).

## Branch and root-axis addition

Once a day (hour 1), for a plant that is not a self-seeded annual awaiting reinitialization (`IFLGI=0`), has a positive population and root turgor `PSIRG` above `PSILM`, `HFUNC` adds a branch when the plant is perennial or before floral initiation, and either it has no branch and some storage C (`NBR=0` and `WTRVC>0`) or the canopy C concentration exceeds the branching threshold (`CCPOLP>PB`, `PB>0`) (f77src/ecosys_core/hfunc.f:258-265). The first dead branch slot becomes live if it is the main branch or the main branch's node number exceeds `NBT+NNOD/FNOD+XTLI` (f77src/ecosys_core/hfunc.f:266-270); the branch count is capped by `NBX(IBTYP)` and `GROUP` is set to `GROUPI` (perennial) or `GROUPI-NBTB` (annual) (f77src/ecosys_core/hfunc.f:271-281). A primary root axis is added on the same terms with `PR` in place of `PB` and threshold `NRT/FNOD+XTLI`, up to 10 axes (f77src/ecosys_core/hfunc.f:296-306). Details and consequences, including the single-branch limit for `IBTYP` 1 to 3, are in [branch_node_and_canopy_structure.md](branch_node_and_canopy_structure.md).

## Node initiation and leaf appearance

Per-branch phenology runs only after the main branch has emerged or the plant is a reinitialized annual (f77src/ecosys_core/hfunc.f:316-317). A branch's first pass sets its emergence date, `IFLGA=1`, `IFLGE=0`, and half the main branch's leafout hours (f77src/ecosys_core/hfunc.f:320-325). Nodes are initiated and leaves appear only when the branch is not dormant, that is when `IWTYP=0` (evergreen) or the leafoff hours `VRNF` are below their requirement `VRNX` (f77src/ecosys_core/hfunc.f:341-342):

$$T_{K}=T_{KG}+\mathrm{OFFST},\qquad TFNP=\frac{\exp(24.269-60000/(8.3143\,T_K))}{1+\exp\!\left(\frac{197500-710T_K}{8.3143T_K}\right)+\exp\!\left(\frac{710T_K-218500}{8.3143T_K}\right)}$$

$$RNI=\max(0,\ XRNI\cdot TFNP),\qquad RLA=\max(0,\ XRLA\cdot TFNP)$$

(f77src/ecosys_core/hfunc.f:343-349). `OFFST=2.667*(2.5-ZTYP)` is the thermal-adaptation shift, set from `ZTYPI` at initialization and drifted under transient warming (f77src/ecosys_core/startq.f:282-283; f77src/ecosys_core/wthr.f:370); for `ZTYPI=1` (arctic and boreal) it is +4.0 K, so the plant behaves as if 4 K warmer. Annuals only (`ISTYP=0`) are slowed by water stress `WFNG=exp(0.025*PSILT)` before anthesis and by O2 stress `sqrt(OSTR)` before floral initiation (f77src/ecosys_core/hfunc.f:356-367). The rates accumulate into the node count `PSTG` and the leaf count `VSTG` (f77src/ecosys_core/hfunc.f:374-375), and the branch senescence flag `IFLGG` is 1 while the branch is active and 0 while dormant (f77src/ecosys_core/hfunc.f:402-405). `KVSTG`, the index of the youngest growing leaf, is `INT(VSTG)+1`, or `INT(min(VSTG,VSTGX))+1` once the final leaf number `VSTGX` is fixed; `KLEAF=min(24,KVSTG)`; and `IFLGP=1` in the hour a new leaf index appears, which triggers the snapshot of the oldest leaf for turnover in GROSUB (f77src/ecosys_core/hfunc.f:608-620; f77src/ecosys_core/grosub.f:2085-2099).

## The ten growth-stage dates `IDAY(1..10)`

After floral initiation the normalized vegetative progress is `GSTGI=(PSTG-PSTGI)/GROUPI`, with hourly increment `DGSTGI=RNI/(GROUPI*GSTGG)` accumulated in `TGSTGI`; after anthesis `GSTGF=(PSTG-PSTGF)/GROUPI`, `DGSTGF=RNI/(GROUPI*GSTGR)`, accumulated in `TGSTGF` (f77src/ecosys_core/hfunc.f:390-401). `TGSTGI` and `TGSTGF` drive the partitioning coefficients in GROSUB ([allocation_storage_and_reproduction.md](allocation_storage_and_reproduction.md)). Stages are tested in order; only the first unset stage is tested each hour (`ELSEIF` chain, f77src/ecosys_core/hfunc.f:421-603).

| Stage | Meaning (source comment) | Normal trigger | Extra trigger | Citation |
|---|---|---|---|---|
| `IDAY(1)` | emergence | see Emergence | spring reset rewrites it for perennials | (f77src/ecosys_core/hfunc.f:224-232; f77src/ecosys_core/grosub.f:3654) |
| `IDAY(2)` | floral initiation | `PSTG > GROUP+PSTGI` and (leafout hours met, or planting year with lengthening days), then the photoperiod test below | perennial cold or cold-plus-drought deciduous (`ISTYP=1`, `IWTYP` 1 or 3), or evergreen annual (`ISTYP=0`, `IWTYP=0`), with canopy height `ZC` at or above snow depth `DPTHS` on a shortening day | (f77src/ecosys_core/hfunc.f:421-470) |
| `IDAY(3)` | start of stem elongation, start of setting maximum seed number | `GSTGI > 0.25*GSTGG` | see "Autumn stage overrides" | (f77src/ecosys_core/hfunc.f:478-488) |
| `IDAY(4)` | mid stem elongation | `GSTGI > 0.50*GSTGG`; annual indeterminate (`ISTYP=0`, `IDTYP` not 0) fixes the final leaf number `VSTGX=PSTG` here | as `IDAY(3)` | (f77src/ecosys_core/hfunc.f:492-505) |
| `IDAY(5)` | end of stem elongation | `GSTGI > 1.00*GSTGG` | as `IDAY(3)` | (f77src/ecosys_core/hfunc.f:509-519) |
| `IDAY(6)` | anthesis, start of setting final seed number | leaves appeared `VSTG > PSTGI`, or perennial with `IDAY(5)` set; a non-main branch must wait for the main branch | as `IDAY(3)` | (f77src/ecosys_core/hfunc.f:534-549) |
| `IDAY(7)` | start of grain fill, setting maximum seed size | `GSTGF > 0.50*GSTGR` | as `IDAY(3)` | (f77src/ecosys_core/hfunc.f:558-576) |
| `IDAY(8)` | end of setting final seed number | `GSTGF > 1.00*GSTGR` | none | (f77src/ecosys_core/hfunc.f:582-592) |
| `IDAY(9)` | end of setting maximum seed size | `GSTGF > 1.50*GSTGR` | none | (f77src/ecosys_core/hfunc.f:598-602) |
| `IDAY(10)` | physiological maturity | set in GROSUB after `FLG4X=168` h with no grain fill following `IDAY(8)` | none | (f77src/ecosys_core/grosub.f:3586-3596) |

Floral initiation needs a photoperiod condition after the node condition: day-neutral (`IPTYP=0`) always passes; otherwise `PPD=max(0, XDL-DYLN)`, set to 0 for a short-day plant on lengthening days, and a short-day plant (`IPTYP=1`) passes when `PPD > XPPD`, a long-day plant (`IPTYP=2`) when `PPD < XPPD` (f77src/ecosys_core/hfunc.f:442-463). The same snow-depth override passes the photoperiod test too (f77src/ecosys_core/hfunc.f:459-463). Annual determinates fix `VSTGX` at floral initiation (f77src/ecosys_core/hfunc.f:466-468). `XPPD` is labelled a sensitivity in node h-1 but is compared directly with `PPD` in hours.

**Autumn stage overrides.** Stages 3 to 7 also fire when a perennial cold or cold-plus-drought deciduous branch that is not short-day (`IWTYP` 1 or 3, `ISTYP` not 0, `IPTYP` not 1) sees shortening days with `IFLGE=1` and `VRNF > VRNX`, or when a drought-deciduous annual (`IWTYP=2`, `ISTYP=0`) has `IFLGE=1` and `VRNF > VRNX` (f77src/ecosys_core/hfunc.f:479-486, and the same block at f77src/ecosys_core/hfunc.f:493-500, f77src/ecosys_core/hfunc.f:510-517, f77src/ecosys_core/hfunc.f:537-543, f77src/ecosys_core/hfunc.f:559-566). Reading the order of operations, these overrides look hard to reach for cold-deciduous perennials: the counter block later in the same branch pass resets `IFLGE` to 0 in the hour `VRNF` reaches `VRNX` (f77src/ecosys_core/hfunc.f:726-730), and `VRNF` then stops growing because GROSUB sets `IFLGF=1` the same hour (f77src/ecosys_core/grosub.f:3792-3796), so the next hour sees `IFLGE=0` and `VRNF=VRNX`, not greater. This is a reading of the code, not a run result; for such plants stage progress after floral initiation then rests on the node thresholds alone.

## Leafout and leafoff hour counters

| Variable | Meaning | Reset or set |
|---|---|---|
| `VRNY`, `VRNZ` | consecutive hours of lengthening, shortening days | +1 per hour, the other set to 0 (f77src/ecosys_core/hfunc.f:627-634) |
| `VRNS`, `VRNL` | leafout hours, hours required (per branch, from `VRNLI`) | `VRNS=0` when leafoff completes (f77src/ecosys_core/hfunc.f:728; f77src/ecosys_core/hfunc.f:798; f77src/ecosys_core/hfunc.f:864) |
| `VRNF`, `VRNX` | leafoff hours, hours required (per branch, from `VRNXI`) | `VRNF=0` when leafout completes or on day 173 (north) (f77src/ecosys_core/hfunc.f:698-702) |
| `IFLGE` | leafout counting enabled when 0 | GROSUB sets 1 at leafout (f77src/ecosys_core/grosub.f:3786-3791); `HFUNC` sets 0 when leafoff completes |
| `IFLGF` | leafoff counting enabled when 0 | GROSUB sets 0 at leafout and 1 at leafoff (f77src/ecosys_core/grosub.f:3789; f77src/ecosys_core/grosub.f:3794); `HFUNC` sets 0 once floral initiation is set (deciduous types) or when the evergreen leafout clock is met |

The counter that runs depends on `IWTYP` (f77src/ecosys_core/hfunc.f:645-868):

| `IWTYP` | Leafout hours `VRNS` | Leafoff hours `VRNF` | Citation |
|---|---|---|---|
| 0 evergreen | on lengthening days `VRNS=VRNY` (hours since the days started lengthening); when `VRNS>=VRNL` or day 173 (north) the leafoff counter restarts (`VRNF=0`, `IFLGF=0`) | on shortening days `VRNF=VRNZ`; when `VRNF>=VRNX` or day 355 (north) the leafout counter restarts (`VRNS=0`, `IFLGE=0`) | (f77src/ecosys_core/hfunc.f:645-671) |
| 1 cold deciduous | while `IFLGE=0` on lengthening days (or shortening days before leafoff is complete): +1 h when `TCG>=TCZ`; -1 h (floor 0) when `TCG<CTC` before the requirement is met | `IFLGF` is set to 0 once floral initiation is set or once shortening days fall below 12 h; then on shortening days with `IFLGF=0` and `IDAY(2)` set: +1 h when `TCG<=TCX`; at `VRNF>=VRNX` with `IFLGE=1`: `VRNS=0`, `IFLGE=0` | (f77src/ecosys_core/hfunc.f:685-731) |
| 2, 4, 5 drought deciduous | while `IFLGE=0`: +1 h when `PSILT>=PSILX`; -12 h when `PSILT<PSILY(IGTYP)` before the requirement is met | while `IFLGE=1` and `IFLGF=0`: +1 h when `PSILT<PSILY(IGTYP)`; type 4 forces `VRNF=VRNZ` after more than `VRNE` h of shortening days, type 5 `VRNF=VRNY` after more than `VRNE` h of lengthening days | (f77src/ecosys_core/hfunc.f:751-801) |
| 3 cold plus drought | on lengthening days or days within 2 h of `DYLM`, while `IFLGE=0`: +1 h when `TCG>=TCZ` and `PSILG>PSILM`; -1.5 h when `TCG<CTC` or `PSILG<PSILM` | on shortening days or days shorter than `24-DYLM+2`, with `IFLGF=0`: +1 h when `TCG<=TCX` or `PSILT<PSILY(IGTYP)` | (f77src/ecosys_core/hfunc.f:818-868) |

`TCZ` and `TCX` are the leafout and leafoff threshold temperatures, `TCZ=5.0-OFFST` and `TCX=min(15, 12.0-OFFST)` (f77src/ecosys_core/startq.f:280-285). For `ZTYPI=1` these are about 1.0 °C and 8.0 °C. `CTC` is the plant-type chilling temperature (record 4). `IWTYP` codes 4 and 5 are tested by value only here; GROSUB reaches them through `IWTYP.GE.2` (drought autumn hours, f77src/ecosys_core/grosub.f:611) and the `FVRN(0:5)` array (f77src/ecosys_core/grosub.f:45; f77src/ecosys_core/grosub.f:165); the plant-type comment lists 0 to 3 (f77src/ecosys_core/readq.f:63), and `FLG4Y(0:3)` indexed by `IWTYP` for annuals would be read past its end for codes 4 and 5 (f77src/ecosys_core/grosub.f:3608; f77src/ecosys_core/stomate.f:176-177).

## How GROSUB and STOMATE close the cycle

1. **Photosynthesis gate.** `STOMATE` computes carboxylation capacity and the nonstructural feedback `FDBK` only when `IWTYP=0`, `VRNS>=VRNL` or `VRNF<VRNX`; otherwise it sets `FDBK=0` and zero capacities (f77src/ecosys_core/stomate.f:134-136; f77src/ecosys_core/stomate.f:572-578). GROSUB skips CO2 fixation when `FDBK=0` (f77src/ecosys_core/grosub.f:738). A deciduous branch therefore fixes no C from the hour leafoff completes (`VRNS` reset to 0 while `VRNF>=VRNX`) until `VRNS` again reaches `VRNL`.
2. **Spring and fall resets.** For perennials, and for annuals with `IWTYP>1`, GROSUB acts when `IFLGE=0` and `VRNS>=VRNL` (leafout) or `IFLGF=0` and `VRNF>=VRNX` (leafoff) (f77src/ecosys_core/grosub.f:3624-3629). Leafout resets `GROUP`, `PSTGI`, `PSTGF`, `VSTGX`, `TGSTGI`, `TGSTGF`, sets `IDAY(1)` to today and clears `IDAY(2..10)` (f77src/ecosys_core/grosub.f:3641-3657), drops the old leaves and sheaths of `IBTYP=0` plants and the reproductive organs and residual stalks to litter (f77src/ecosys_core/grosub.f:3683-3781), then flips the flags (`IFLGE=1`, `IFLGF=0`, f77src/ecosys_core/grosub.f:3786-3791). Leafoff sets `IFLGE=0`, `IFLGF=1` and starts the reproductive litterfall clock `IFLGR=1` (f77src/ecosys_core/grosub.f:3792-3798). See [senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md).
3. **Autumn remobilization.** Perennials enter autumn mode when `VRNF >= FVRN(IWTYP)*VRNX` (`FVRN` 0.75 for evergreens, 0.5 otherwise) (f77src/ecosys_core/grosub.f:599-602; f77src/ecosys_core/grosub.f:165).
4. **Storage mobilization at leafout.** The seasonal-storage window opens when the main branch's `VRNS>=VRNL` and `VRNF < FVRN(IWTYP)*VRNX` (f77src/ecosys_core/grosub.f:3935-3941).
5. **Evergreen dehardening.** For `IWTYP` not 0 with `IBTYP>=2`, `STOMATE` scales `FDBK` by the storage-mobilization hour counter `ATRP` over `0.9*ATRPZ` (f77src/ecosys_core/stomate.f:164-167), so the spring photosynthetic ramp of such types is tied to the leafout window of GROSUB (f77src/ecosys_core/grosub.f:3954-3984).

## Which type flags select which path

| Flag | Paths in `HFUNC` | Citation |
|---|---|---|
| `IWTYP` | counter branch (0, 1, 2/4/5, 3); dormancy gate on node initiation; autumn overrides of stages 3 to 7 | (f77src/ecosys_core/hfunc.f:341-342; f77src/ecosys_core/hfunc.f:645-868; f77src/ecosys_core/hfunc.f:479-486) |
| `ISTYP` | annual-only stress slowdowns; perennial branching after floral initiation; `GROUP` per branch; perennial anthesis shortcut; floral-initiation snow-depth override | (f77src/ecosys_core/hfunc.f:356-367; f77src/ecosys_core/hfunc.f:261; f77src/ecosys_core/hfunc.f:277-281; f77src/ecosys_core/hfunc.f:536; f77src/ecosys_core/hfunc.f:426-430) |
| `IDTYP` | when the final leaf number `VSTGX` is fixed in annuals (floral initiation if determinate, mid stem elongation if indeterminate) | (f77src/ecosys_core/hfunc.f:466-468; f77src/ecosys_core/hfunc.f:502-504) |
| `IPTYP` | photoperiod test for floral initiation; short-day plants excluded from the autumn overrides | (f77src/ecosys_core/hfunc.f:442-463; f77src/ecosys_core/hfunc.f:481) |
| `IBTYP` | branch-number cap `NBX(IBTYP)` | (f77src/ecosys_core/hfunc.f:272) |
| `IGTYP` | drought leafoff threshold `PSILY(IGTYP)` | (f77src/ecosys_core/hfunc.f:758; f77src/ecosys_core/hfunc.f:784; f77src/ecosys_core/hfunc.f:859) |
| `ZTYPI` | through `OFFST`: phenology temperature function and the thresholds `TCZ`, `TCX` | (f77src/ecosys_core/hfunc.f:343; f77src/ecosys_core/startq.f:283-285) |

## Calibration notes for the arctic hillslope plant types

1. **Deciduous shrub leafout** (`IWTYP=1`): after the winter solstice, leafout needs `VRNLI` hours with canopy growth temperature at or above `TCZ` (about 1 °C for `ZTYPI=1`), losing an hour for each hour below `CTC` until the requirement is met (f77src/ecosys_core/hfunc.f:686-697). Before emergence and under snow the growth temperature is the soil-surface temperature (f77src/ecosys_core/uptake.f:932-939). `VRNLI`, `ZTYPI` and `CTC` are the three plant-type levers on leafout date.
2. **Deciduous shrub leafoff**: counting needs floral initiation first, which the snow-depth override supplies on the first shortening day when the canopy is above the snowpack; then `VRNXI` hours at or below `TCX` (about 8 °C for `ZTYPI=1`) (f77src/ecosys_core/hfunc.f:704-731; f77src/ecosys_core/hfunc.f:426-430).
3. **Evergreen shrub** (`IWTYP=0`): the counters are day-length clocks, not temperature sums; temperature enters only through node initiation and, for `IBTYP>=2` types with `IWTYP` not 0, dehardening (f77src/ecosys_core/hfunc.f:645-671; f77src/ecosys_core/stomate.f:164-167). The established fact that evergreen behaviour in `STOMATE` is `IBTYP>=2` with `IWTYP` not 0 (f77src/ecosys_core/stomate.f:164) means an `IWTYP=0` plant is not dehardened at all.
4. **Moss** (`IGTYP=0`): `PSILY(0)=-200` MPa means drought leafoff never accumulates (f77src/ecosys_core/hfunc.f:47).
5. **Lichen**: whatever its flags, phenology follows the same code path chosen by `IWTYP`; there is no lichen-specific branch in `HFUNC`.

## Source surprises (this file)

1. `NBX(IBTYP)` caps the computed branches at 1 for every `IBTYP` from 1 to 3 (f77src/ecosys_core/hfunc.f:48; f77src/ecosys_core/hfunc.f:272).
2. A leafless plant has canopy C concentration 1.0 (f77src/ecosys_core/hfunc.f:190-191), so it always passes the `CCPOLP>PB` branching test.
3. `IWTYP` codes 4 and 5 are implemented as drought-deciduous variants here (f77src/ecosys_core/hfunc.f:751-752; f77src/ecosys_core/hfunc.f:787-795) though the plant-type comment does not list them (f77src/ecosys_core/readq.f:63).
4. The autumn stage overrides depend on `VRNF > VRNX` with `IFLGE=1`, a state the hourly ordering appears to make unreachable for cold-deciduous perennials (section "Autumn stage overrides").
5. The forced counter resets use fixed days 173 and 355 regardless of leap years (f77src/ecosys_core/hfunc.f:649-650; f77src/ecosys_core/hfunc.f:666-667).
