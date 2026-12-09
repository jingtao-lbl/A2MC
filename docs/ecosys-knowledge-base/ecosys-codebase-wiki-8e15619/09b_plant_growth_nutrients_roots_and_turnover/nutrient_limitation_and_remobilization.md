**Source pin:** ecosys commit 8e15619 (master)
**Scope:** How N and P limit plant growth and how C, N and P are remobilized in `grosub.f`: the organ N:C and P:C ratios read from the plant-type file and their wood-weighted forms, the nonstructural-pool constraints on root growth, the recycling fractions applied to senescing tissue, the seasonal transfer of root nonstructural C, N, P into storage, and the concentration-gradient exchanges among branches, stalk reserves, shoot and roots (lines 6572 to 6954), with pointers into the first half of the file
**Last verified:** 2026-11-27

# Nutrient limitation of growth and remobilization

## The model of plant nutrients in one paragraph

Each organ has a structural C mass and structural N and P that are built at fixed ratios when the organ grows; each branch, each root layer and each nodule also carries a nonstructural pool of C, N and P (`CPOOL`/`ZPOOL`/`PPOOL` for branches, `CPOOLR`/`ZPOOLR`/`PPOOLR` for roots and mycorrhizae, `CPOOLN`/`ZPOOLN`/`PPOOLN` for nodules). Uptake adds N and P to the root nonstructural pools (`f77src/ecosys_core/grosub.f:4779-4784`), photosynthesis adds C to branch pools, and growth draws from the pools. N and P limit growth in three ways: (1) the nonstructural N:C and P:C ratios scale respiration of nonstructural C (`CNPG`), (2) growth respiration cannot exceed what the nonstructural N and P can support at the organ's N:C and P:C (`FNP`), and (3) the nonstructural ratios also set how much C, N and P are recycled when tissue senesces. There is no explicit N-demand or allocation-priority term; pools equalize by concentration-gradient exchanges.

## Organ ratios from the plant-type file

Records 15 and 16 of the plant-type file give N:C and P:C for nine organs: `CNLF CNSHE CNSTK CNRSV CNHSK CNEAR CNGR CNRT CNND` and the matching `CP*` fields (see [plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md), records 15 and 16). These are the ratios at which new structure is built; they act as maxima for leaves and grain, where a minimum fraction is also hard coded: `ZPLFM=0.33` of the leaf ratio and `ZPGRM=0.75` of the grain ratio (`f77src/ecosys_core/grosub.f:101-102`), used in the shoot growth of the first half of the file (`f77src/ecosys_core/grosub.f:683-686`, `f77src/ecosys_core/grosub.f:3507-3508`, `f77src/ecosys_core/grosub.f:3535-3536`; documented in `09a_plant_growth_phenology_and_carbon`).

**Wood weighting.** For woody plants the leaf, petiole and root ratios are blended with the stalk ratio by the woody fraction of each organ: `CNRTW = FWODR(0)*CNSTK + FWODR(1)*CNRT`, `CPRTW = FWODR(0)*CPSTK + FWODR(1)*CPRT`, and likewise `CNLFW`, `CNSHW` with `FWODB` (`f77src/ecosys_core/grosub.f:354-359`). The woody fractions are 0 (all non-woody) when `IBTYP=0`, when `IGTYP<=1` (bryophytes and herbs), or when the plant has no stalk; otherwise the root woody fraction is `1 - min(1, sqrt(FRTX*WVSTK/WTSTK))`, from the sapwood:stalk ratio with `FRTX = 1/(1-(1-FSTK)**2)`, `FSTK=0.05` (`f77src/ecosys_core/grosub.f:337-349`, `f77src/ecosys_core/grosub.f:103-104`). The N and P woody fractions used to split litter are derived from these (`f77src/ecosys_core/grosub.f:361-378`).

## Root growth under N and P limitation (from line 5269)

Writing them for the primary root; the secondary-root lines are on [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md).

| Constraint | Expression | Citation |
|---|---|---|
| Respiration scaled by nonstructural N, P | `CNPG = min(CZPOLR/(CZPOLR + CCPOLR*CNKI), CPPOLR/(CPPOLR + CCPOLR*CPKI))`, `CNKI=0.1` g N g-1 C, `CPKI=0.01` g P g-1 C; multiplies `RCO2RM` | `f77src/ecosys_core/grosub.f:5331-5337`, `f77src/ecosys_core/grosub.f:5366-5368`, `f77src/ecosys_core/grosub.f:76` |
| Growth respiration capped by N, P | `FNP = min(ZPOOLB*DMRTR/CNRTS, PPOOLB*DMRTR/CPRTS)` with `CNRTS = CNRT*DMRT`, `CPRTS = CPRT*DMRT`; `RCO2G = min(RCO2Y, FNP*WFR)` | `f77src/ecosys_core/grosub.f:5396-5410`, `f77src/ecosys_core/startq.f:332-333` |
| N, P built into new root | `ZADD1 = min(FRTN*ZPOOLR, GRTWTG*CNRTW)`, `PADD1 = min(FRTN*PPOOLR, GRTWTG*CPRTW)` | `f77src/ecosys_core/grosub.f:5429-5430` |
| Cost of assimilating N | `CNRDA = 1.70*ZADD1` g C | `f77src/ecosys_core/grosub.f:5432` |
| Root protein | `WSRTL += min(CNWS*WTRT1N, CPWS*WTRT1P)`, `CNWS=2.5`, `CPWS=25` | `f77src/ecosys_core/grosub.f:5794-5796`, `f77src/ecosys_core/startq.f:72-73` |

Two consequences for calibration. First, `FNP` uses the plant-file `CNRT` (through `CNRTS`), while `ZADD1` uses the wood-weighted `CNRTW`; for a woody shrub these differ, so the N that limits root growth and the N that is built into it are computed from different ratios. Second, because `FNP` divides by `CNRTS`, a higher `CNRT` lowers the root growth that a given nonstructural N pool supports and raises maintenance respiration, which is proportional to root N (`f77src/ecosys_core/grosub.f:5350`).

## Recycling fractions for senescing tissue

When tissue senesces (roots on a carbon deficit, see [root_growth_and_mycorrhizae.md](root_growth_and_mycorrhizae.md); nodules, see [symbiotic_n2_fixation.md](symbiotic_n2_fixation.md)), the fractions recycled into the nonstructural pools depend on the nonstructural C:N:P of that tissue:

- `CCC = min(1, CZPOLR/(CZPOLR + CCPOLR*CNKI), CPPOLR/(CPPOLR + CCPOLR*CPKI))` is high when nonstructural N and P are plentiful relative to C (`f77src/ecosys_core/grosub.f:5447-5451`);
- `CNC = min(1, CCPOLR/(CCPOLR + CZPOLR/CNKI))` and `CPC` likewise are high when nonstructural C is plentiful relative to N or P (`f77src/ecosys_core/grosub.f:5452-5457`);
- they are 0 before emergence (`IDAY(1,NB1)` not set) or when the pool is empty (`f77src/ecosys_core/grosub.f:5445-5446`, `f77src/ecosys_core/grosub.f:5458-5462`);
- for roots, `RCCC = RCCZR + CCC*RCCYR` (C, between 0.056 and 0.223), `RCCN = CNC*RCCXR` and `RCCP = CPC*RCCQR` (N, P, up to 0.833) (`f77src/ecosys_core/grosub.f:5463-5465`, `f77src/ecosys_core/grosub.f:131`);
- the recycled N of a senescing primary root is `RCZR = RTWT1N*(RCCN + (1-RCCN)*RCCR/RTWT1)`, so the N fraction that reaches litter is `(1-RCCN)*(1-RCCC)` (`f77src/ecosys_core/grosub.f:5500-5503`).

A plant that is N-limited (nonstructural C high relative to N) therefore recycles more N from senescing roots and nodules and returns less N in litter; a plant that is C-limited recycles more C. For shoots the same formulas use per-`IGTYP` arrays `RCCZ`, `RCCY`, `RCCX`, `RCCQ` (`f77src/ecosys_core/grosub.f:133-136`, applied at `f77src/ecosys_core/grosub.f:2056-2058`, in the first half of the file); for bacteria `RCCZN`, `RCCYN`, `RCCXN`, `RCCQN` (`f77src/ecosys_core/grosub.f:132`).

## Seasonal storage: root pools to storage after leaf-off (lines 6716 to 6748)

In perennials (`ISTYP` not 0), when the remobilization flag `IFLGZ` is 1, root and mycorrhizal nonstructural C, N, P move into the plant's seasonal storage `WTRVC`, `WTRVN`, `WTRVP` (`f77src/ecosys_core/grosub.f:6720-6748`). `IFLGZ` is set in the branch loop when the leaf-off hours `VRNF` reach the fraction `FVRN(IWTYP)` of the requirement `VRNX` (`f77src/ecosys_core/grosub.f:599-603`, `f77src/ecosys_core/grosub.f:448`). The hourly transfer is

`XFRCX = FXFR(IBTYP)*CPOOLR`, `XFRNX = FXFR(IBTYP)*ZPOOLR*(1+CNL)`, `XFRPX = FXFR(IBTYP)*PPOOLR*(1+CPL)` (`f77src/ecosys_core/grosub.f:6732-6737`), with `CNL`, `CPL` the C-richness factors of the pool (`f77src/ecosys_core/grosub.f:6723-6731`), and the three are then made stoichiometrically consistent: `XFRC = min(XFRCX, XFRNX/CNMN, XFRPX/CPMN)`, `XFRN = min(XFRNX, XFRC*CNMX, XFRPX*CNMX/CPMN*0.5)`, `XFRP = min(XFRPX, XFRC*CPMX, XFRNX*CPMX/CNMN*0.5)` with `CNMX=0.20`, `CPMX=0.020`, `CNMN=0.050`, `CPMN=0.005` (`f77src/ecosys_core/grosub.f:6738-6740`, `f77src/ecosys_core/grosub.f:113`).

`FXFR(0:3)` = 1.0E-02, 1.0E-02, 1.0E-05, 5.0E-05 h-1 by `IBTYP` (`f77src/ecosys_core/grosub.f:156`): a type with `IBTYP=2` (very slow turnover, evergreen) moves root reserves to storage a thousand times more slowly than `IBTYP` 0 or 1. Storage is the carbon a perennial draws on at leaf-out and the pool whose exhaustion kills it ([mortality_disturbance_and_seed.md](mortality_disturbance_and_seed.md)). The branch-to-storage transfer at leaf-off, with `FXFB(IBTYP)`, is in the first half of the file (`f77src/ecosys_core/grosub.f:4198-4241`).

## Concentration-gradient exchanges among organs (lines 6572 to 6896)

| Exchange | When | Rate | What equalizes | Citation |
|---|---|---|---|---|
| Among branch nonstructural pools | more than one branch, branches past the leaf-out counter `ATRPX(ISTYP)` | 0.01 h-1 | C per unit leaf+petiole mass; N and P per unit nonstructural C | `f77src/ecosys_core/grosub.f:6582-6619` |
| Among branch stalk reserves | more than one branch, branches past the start of grain fill (`IDAY(7)`) | 0.1 h-1 | reserve C per unit sapwood; reserve N, P per unit reserve C | `f77src/ecosys_core/grosub.f:6629-6664` |
| Root and mycorrhizae, per layer | `MY=2` | `FMYC=0.1` h-1 | C per unit mass (mycorrhizal mass floored at `FSNK=0.05` of root); N, P per unit C | `f77src/ecosys_core/grosub.f:6677-6714` |
| Root and nodules, per layer | `INTYP` 1 to 3 | `FXRN(INTYP)/(1+CCNDLR/CCNGR)` | as above | `f77src/ecosys_core/grosub.f:6531-6565` |
| Branch and each root layer (shoot-root) | every hour, every living branch | `PTSHT` (plant file, record 9); `PTSHT*PTRT**0.167` for annuals | branch C per weighted leaf mass versus root C per weighted root mass; N, P per unit C | `f77src/ecosys_core/grosub.f:6839-6896` |

**The shoot-root exchange is the root carbon allocation.** There is no partitioning coefficient that sends a fraction of photosynthate to roots. Each living branch `NB` exchanges with the root pool of each layer `L` (`f77src/ecosys_core/grosub.f:6839-6851`), with:

- branch weight `FWTB(NB) = WTLSB(NB)/WTLS` and layer weight `FWTR(L) = RLNT(1,L)/RTNT(1)`, the layer's share of root sink strength (`f77src/ecosys_core/grosub.f:6805-6811`, `f77src/ecosys_core/grosub.f:6840-6845`);
- canopy and root-system weights `FWTC = min(1, 0.667*WTRT/WTLS)` and `FWTS = min(1, WTLS/(0.667*WTRT))`, which damp the exchange when root and shoot masses are out of a 0.667 balance; the `ISTYP.EQ.1` test that once restricted this to perennials is commented out (`f77src/ecosys_core/grosub.f:6790-6804`);
- effective masses `WTLSBX = WTLSB*FWODB(1)*FWTR*FWTC` and `WTRTLX = WTRTL(1,L)*FWODR(1)*FWTB*FWTS`, each floored at `FSNK` of the other (`f77src/ecosys_core/grosub.f:6852-6855`);
- the C transfer `XFRC = PTSHTR*(CPOOLB*WTRTLR - CPOOLS*WTLSBB)/(WTLSBB+WTRTLR)` (`f77src/ecosys_core/grosub.f:6857-6863`) and N, P transfers that equalize nonstructural N:C and P:C (`f77src/ecosys_core/grosub.f:6864-6881`).

Roots therefore receive more carbon when the branch pool is carbon-rich relative to the roots, when the layer's sink strength is large (deep or many secondary roots, set by `IGTYP` through `RTSK`, by `RRAD1M`, `RRAD2M` and by `RTFQ`), and in proportion to `PTSHT`. Nitrogen taken up by roots flows the other way through the same exchange. Only the non-woody parts (`FWODB(1)`, `FWODR(1)`) count as exchanging mass.

## Totals at the end of the living-plant block

Branch totals `WTSHTB`, `WTSHTN`, `WTSHTP` include the nonstructural pools (`f77src/ecosys_core/grosub.f:6921-6940`), and the layer root mass `WTRTD` has the nonstructural C added (`f77src/ecosys_core/grosub.f:6951-6954`). The plant-level root totals `WTRT`, `WTRTN`, `WTRTP` (reported as `ROOT_C`, `ROOT_N`, `ROOT_P`) sum the root and mycorrhizal structural and nonstructural pools (`f77src/ecosys_core/grosub.f:9523-9539`).

## Hard-coded constants

| Name | Value | Citation | Controls |
|---|---|---|---|
| `CNKI`, `CPKI` | 0.1 g N g-1 C, 0.01 g P g-1 C | `f77src/ecosys_core/grosub.f:76` | inhibition constants in `CNPG`, `CCC`, `CNC`, `CPC` |
| `RCCZR`, `RCCYR` | 0.056, 0.167 | `f77src/ecosys_core/grosub.f:131` | minimum and C-status-dependent C recycled from senescing roots |
| `RCCXR`, `RCCQR` | 0.833, 0.833 | `f77src/ecosys_core/grosub.f:131` | maximum N, P recycled from senescing roots |
| `CNMX`, `CPMX`, `CNMN`, `CPMN` | 0.20, 0.020, 0.050, 0.005 | `f77src/ecosys_core/grosub.f:113` | N:C and P:C bounds on transfers into storage |
| `FXFR(0:3)` | 1.0E-02, 1.0E-02, 1.0E-05, 5.0E-05 h-1 | `f77src/ecosys_core/grosub.f:156` | root-to-storage rate by `IBTYP` |
| `ZPLFM`, `ZPGRM` | 0.33, 0.75 | `f77src/ecosys_core/grosub.f:101` | minimum leaf and grain N:C, P:C as a fraction of the plant-file value |
| 0.667 | ratio | `f77src/ecosys_core/grosub.f:6792`, `f77src/ecosys_core/grosub.f:6797` | root:shoot mass balance in the shoot-root exchange weights |
| 0.167 | exponent | `f77src/ecosys_core/grosub.f:6847` | annual-plant modifier `PTRT**0.167` of `PTSHT` |
| 0.01, 0.1 | h-1 | `f77src/ecosys_core/grosub.f:6609`, `f77src/ecosys_core/grosub.f:6651` | branch-to-branch, stalk-reserve exchange rates |
| 1.70 | g C g-1 N | `f77src/ecosys_core/grosub.f:5432` | respiration for root N assimilation |
| `CNWS`, `CPWS` | 2.5, 25.0 | `f77src/ecosys_core/startq.f:72-73` | protein per unit N and P |

## Source surprises

- **The root woody N fraction uses the root ratio, not the stalk ratio.** `FWODRN(0) = FWODR(0)*CNRT/CNRTW` (`f77src/ecosys_core/grosub.f:368`), while the stalk analog uses `CNSTK` (`f77src/ecosys_core/grosub.f:366`) and the root blended ratio is built from `CNSTK` for the woody part (`f77src/ecosys_core/grosub.f:358`). The same holds for P (`f77src/ecosys_core/grosub.f:369`). This sets how root litter N and P split between coarse woody and fine-root litter.
- **`IFLGZ` is a scalar set per branch.** It is assigned inside the branch loop (`f77src/ecosys_core/grosub.f:603`, `f77src/ecosys_core/grosub.f:623`), so the root-to-storage transfer at `f77src/ecosys_core/grosub.f:6720` sees the value left by the last branch processed.
- **The comment on the shoot-root exchange says the rate "is not used for annuals during grain fill"** (`f77src/ecosys_core/grosub.f:6813-6814`); the code instead scales it by `PTRT**0.167` for every annual (`f77src/ecosys_core/grosub.f:6846-6850`).
