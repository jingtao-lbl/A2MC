**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Plant architecture in `HFUNC` and the first half of `GROSUB`: array dimensions, branch and root-axis creation, the single-branch limit, node slots and concurrent node growth, leaf area, petiole and internode extension, canopy height and canopy layers, stalk sapwood geometry, and the woody fractions that weight organ N:C, P:C and litter
**Last verified:** 2026-11-27

# Branch, node and canopy structure

Every plant type in a cell is simulated as one average plant multiplied by its population `PP` (plants per grid cell, `PP=PPX*AREA`, f77src/ecosys_core/startq.f:373). Each plant has branches (`NB`), each branch has leaf nodes (`K`), and leaves are distributed over canopy layers (`L`), leaf inclination classes (`N`) and azimuth classes (`M`). This page documents how that structure is created and grown. The mass that flows into it is on [allocation_storage_and_reproduction.md](allocation_storage_and_reproduction.md); its loss is on [senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md).

## Dimensions

| Axis | Size | Where | Note |
|---|---|---|---|
| plant slots per cell `NZ` | `JP=5` | (f77src/ecosys_core/parameters.h:1-2) | one slot per plant-type file in the plant management file |
| branches `NB` | `JC=10` slots | (f77src/ecosys_core/blk3.h:6; f77src/ecosys_core/blk1cp.h:4) | the branch dimension reuses the symbol `JC`, which is also the canopy-layer count; the creation loop is written `DO 120 NB=1,10` (f77src/ecosys_core/hfunc.f:266) |
| leaf nodes `K` | slots 0 to 25 | (f77src/ecosys_core/blk1cp.h:7; f77src/ecosys_core/blk1cp.h:9) | slot 0 takes growth before emergence; slots 1 to 25 are reused cyclically, `K=MOD(KK,25)` with 0 mapped to 25 (f77src/ecosys_core/grosub.f:1855-1856) |
| growth stages | 10 | (f77src/ecosys_core/blk3.h:9) | `IDAY(1..10)`, see [phenology_hfunc.md](phenology_hfunc.md) |
| canopy layers `L` | `JC=10` in the loops | (f77src/ecosys_core/grosub.f:301; f77src/ecosys_core/grosub.f:3096) | the leaf-layer arrays are declared with `JZ=20` rows (f77src/ecosys_core/blk1cp.h:13) but loops stop at `JC` |
| leaf inclination `N` and azimuth `M` | 4 and 4 | (f77src/ecosys_core/grosub.f:768-769; f77src/ecosys_core/grosub.f:3167) | inclination sines `ZSIN` 0.195, 0.556, 0.831, 0.981 (f77src/ecosys_core/starts.f:139-142) |
| primary root axes `NR` | up to 10 | (f77src/ecosys_core/hfunc.f:302) | roots are documented in `09b_plant_growth_nutrients_roots_and_turnover` |

## Branches

`STARTQ` starts every plant with all ten branch slots dead (`IDTHB=1`) and `NBR=0` computed branches (f77src/ecosys_core/startq.f:378; f77src/ecosys_core/startq.f:381-415). `HFUNC` adds branches once a day under the conditions on [phenology_hfunc.md](phenology_hfunc.md): the first dead slot becomes live (`IDTHB=0`), gets creation rank `NBTB=NBT-1`, and the computed-branch count becomes `NBR=min(NBX(IBTYP), max(NB,NBR))` with `NBX(0:3)=5,1,1,1` (f77src/ecosys_core/hfunc.f:48; f77src/ecosys_core/hfunc.f:266-285). The main branch `NB1` is the living branch with the smallest `NBTB` (f77src/ecosys_core/hfunc.f:144-147).

**Single-branch limit.** Every per-branch loop in `HFUNC` and `GROSUB` runs `NB=1..NBR` (for example f77src/ecosys_core/hfunc.f:136, f77src/ecosys_core/hfunc.f:318, f77src/ecosys_core/grosub.f:448). With `NBX=1` for `IBTYP` 1, 2 and 3, a plant type with `IBTYP` not 0 is simulated as a single branch; later slots can still be flagged live by the creation loop, but they are never iterated. `NBR` is assigned only at `hfunc.f:272`, at `startq.f:378` and in the harvest code (f77src/ecosys_core/grosub.f:9009-9011). Three blocks written for multi-branch woody plants are therefore inert at this commit for the types they target: the transfer of nonstructural C, N, P from side branches to a depleted main stem, gated on `IBTYP` not 0 and `IGTYP>1` (f77src/ecosys_core/grosub.f:2337-2384); the side-branch base height `HTBR` for the same types (f77src/ecosys_core/grosub.f:3114-3129); and the redistribution of storage C from the main stem to other branches at leafout, gated on `NB` not `NB1` (f77src/ecosys_core/grosub.f:4155-4173). Only `IBTYP=0` plant types (herbaceous, up to 5 tillers) branch.

**Branch death.** A perennial branch dies (`IDTHB=1`) when its carbon deficit cannot be met from stalk reserves, leaves, stalk or seasonal storage (f77src/ecosys_core/grosub.f:3018-3025); every branch of a woody plant (`IBTYP` not 0, `IGTYP>1`) dies when the main branch dies (f77src/ecosys_core/grosub.f:3042-3043). For a single-branch shrub this is the death of the shoot.

## Node counters and concurrent node growth

| Variable | Meaning | Set at |
|---|---|---|
| `PSTG` | nodes initiated (real) | `+RNI` per hour (f77src/ecosys_core/hfunc.f:374); `XTLI` at planting and at each spring reset of `IBTYP=0` plants (f77src/ecosys_core/startq.f:388; f77src/ecosys_core/grosub.f:3686) |
| `VSTG` | leaves appeared (real) | `+RLA` per hour (f77src/ecosys_core/hfunc.f:375) |
| `KVSTG` | index of the youngest growing leaf | `INT(VSTG)+1`, or `INT(min(VSTG,VSTGX))+1` (f77src/ecosys_core/hfunc.f:609-614) |
| `KLEAF` | `min(24,KVSTG)` | (f77src/ecosys_core/hfunc.f:615) |
| `KVSTGN` | lowest leafed node that still has petiole protein | (f77src/ecosys_core/grosub.f:3228-3234) |
| `NNOD` | number of nodes growing at once | 3, 4 or 5 for `IBTYP=0` or `IGTYP<=1` depending on `GROUPI` (at most 10, 15, above); 24 for woody types (f77src/ecosys_core/startq.f:258-270) |
| `FNOD` | node scaling for perennial woody types | 1 for `IBTYP=0` or `IGTYP<=1`; `max(1, 0.04/XRLA)` for woody types (f77src/ecosys_core/startq.f:258-268) |

Because `READQ` divides `XRLA` by 25 for `IBTYP` not 0, `FNOD` for a woody type is `max(1, 1/XRLA_file)`; with the sample `ndlf62` value `XRLA=0.009` it is about 111. `FNOD` enters the branching threshold `NNOD/FNOD` (f77src/ecosys_core/hfunc.f:269-270), the root-axis threshold `NRT/FNOD` (f77src/ecosys_core/hfunc.f:297-298), the specific-leaf-area denominator and the leaf length below.

The leaf index runs past 25 over a plant's life; once `KVSTG` exceeds 24, the node `KVSTG-24` is senesced each hour at rate `FSNC=TFN3*XRLA` while the branch is active (f77src/ecosys_core/grosub.f:2069-2076). This is the steady leaf-turnover path of evergreens and long-lived branches ([senescence_remobilization_and_litterfall.md](senescence_remobilization_and_litterfall.md)).

## Leaf, petiole and internode growth

The organ growth rates `GROLF`, `GROSHE`, `GROSTK` come from the partitioning on [allocation_storage_and_reproduction.md](allocation_storage_and_reproduction.md) (f77src/ecosys_core/grosub.f:1766-1768). The etiolation coefficient `ETOL=1+CCE`, where `CCE=min(CZPOLB/(CZPOLB+CCPOLB*CNKI), CPPOLB/(CPPOLB+CCPOLB*CPKI))` is the branch's nonstructural N and P status relative to C (f77src/ecosys_core/grosub.f:1814-1818), raises expansion by up to a factor 2 when N and P are plentiful relative to C.

**Leaves.** Leaf growth is split equally among the currently growing nodes `MNNOD..MXNOD`, from `KVSTG-NNOD+1` to `KVSTG` (node 0 allowed only on the main branch before the hypocotyl reaches the seeding depth) (f77src/ecosys_core/grosub.f:1831-1846). At each node the C, N and P masses grow, the leaf protein `WSLF` grows by `min(GRON*CNWS, GROP*CPWS)` with `CNWS=2.5`, `CPWS=25` (f77src/ecosys_core/grosub.f:1857-1861; f77src/ecosys_core/startq.f:72-73), and leaf area grows by the specific leaf area

$$SLA=ETOL\cdot SLA1\cdot\left(\frac{\max(ZEROL,\,WGLF_K)}{PP\cdot GSLA}\right)^{SLA2}\cdot WFNS,\qquad GSLA=\frac{FNOD\cdot NNOD}{GNOD},\quad SLA2=-0.33$$

(f77src/ecosys_core/grosub.f:1846; f77src/ecosys_core/grosub.f:1877-1881; f77src/ecosys_core/grosub.f:112). `SLA1` is the plant-type leaf-area-per-mass coefficient (record 6); `WFNS=min(1, max(0, PSILG-PSILM))` is the canopy-turgor expansion function with `PSILM=0.1` MPa (f77src/ecosys_core/grosub.f:432; f77src/ecosys_core/grosub.f:77). Specific leaf area falls as the node's leaf mass grows, and leaf mass added under zero turgor adds no area.

**Petioles or sheaths.** The same split; petiole length grows by `GRO/PP*SSL*ANGSH`, with `SSL=ETOL*SSL1*(max(ZEROL,WGSHE_K)/(PP*GSSL))^SSL2*WFNS`, `SSL2=-0.50`, and only at nodes that carry leaf (f77src/ecosys_core/grosub.f:1896-1949; f77src/ecosys_core/grosub.f:112). `ANGSH` is the sine of the petiole angle (record 7, transformed on read). `GSSL` is computed from `ALLOCL`, the leaf allocation fraction of the leaf block, not from the petiole's own `ALLOCS` (f77src/ecosys_core/grosub.f:1905); both blocks use the same node range, so the two agree whenever the leaf block ran in the same pass, and `ALLOCL` is a value left from an earlier pass when leaf growth is zero but petiole growth is not.

**Stalk internodes.** Stalk growth is split over the growing nodes, at most 24 below the youngest (f77src/ecosys_core/grosub.f:1960-1974). The specific internode length is `SNL=ETOL*SNL1*(WTSTKB/PP)^SNL2` with `SNL2=-0.67`, with no turgor factor (f77src/ecosys_core/grosub.f:1987; f77src/ecosys_core/grosub.f:112); each internode lengthens by `GRO/PP*SNL*ANGBR`, and the node height `HTNODE` is the running sum of internode lengths (f77src/ecosys_core/grosub.f:1988; f77src/ecosys_core/grosub.f:2002-2016). `ANGBR` is the sine of the stem angle (record 7). A plant type with `SNL1=0` gets no stalk partition at all (f77src/ecosys_core/grosub.f:631-632).

## Canopy height and canopy layers

Before emergence, the hypocotyl height is `HTCTL=sqrt(100*ARLF_0/PP)+HTSHE_0+HTNODE_0` from node 0 of the main branch (f77src/ecosys_core/grosub.f:3084-3090). After emergence (`HTCTL>SDPTH`), for every leafed node of the branch (f77src/ecosys_core/grosub.f:3094-3136):

1. stalk height `HTSTK=HTBR+HTNODE_K`, leaf base height `HTLF=HTSTK+HTSHE_K`, and leaf length `XLGLF=sqrt(WDLF*ARLF_K/(PP*FNOD))`, with `WDLF` the plant-type length-to-width ratio (f77src/ecosys_core/grosub.f:3149-3152);
2. for each inclination class from steepest to flattest, the leaf segment rises `YLGLF=ZSIN(N)*CLASS(N)*XLGLF` above the top of the previous segment, capped at 0.01 m above the previous hour's canopy height `ZCX` (f77src/ecosys_core/grosub.f:3167-3170; f77src/ecosys_core/grosub.f:221);
3. the class's share `CLASS(N)` of the node's leaf area, C, N and P is spread over the canopy layers `ZL` that the segment spans, in proportion to the overlap (f77src/ecosys_core/grosub.f:3171-3213);
4. the canopy height `ZC` is the highest segment top over all nodes and branches (f77src/ecosys_core/grosub.f:3226), after being zeroed at the start of the hour (f77src/ecosys_core/grosub.f:222).

When the sun is up (`SSINN>0`), each node's layer area is split into the four inclination classes as `SURF=CLASS(N)*0.25*ARLFL`, the 0.25 spreading it over four azimuths (f77src/ecosys_core/grosub.f:3334-3363). The stalk surface `ARSTK` is spread over the layers between the branch base and the top node, and assigned to inclination class 4 for the main branch or to the class of `ANGBR` for others (f77src/ecosys_core/grosub.f:3299-3311; f77src/ecosys_core/grosub.f:3376-3383). These areas feed the radiation and photosynthesis calculations; the radiation transfer itself is outside this section. `CLASS(1..4)` are not checked to sum to 1 ([plant_type_file.md](../02_inputs_and_initialization/plant_type_file.md), record 7), and here they scale both the vertical extent of a leaf and its area share.

Canopy height decides more than light: a cold-deciduous or cold-plus-drought perennial reaches floral initiation by the snow-depth override only if `ZC` is at or above the snow depth (f77src/ecosys_core/hfunc.f:426-430), and floral initiation gates leafoff counting ([phenology_hfunc.md](phenology_hfunc.md)).

## Stalk sapwood

The stalk radius is `RSTK=sqrt(VSTK*(WTSTKB/PP)/(pi*HTNODE_top))` with specific volume `VSTK=1E-06/DSTK` and density `DSTK=0.225` Mg m-3 (f77src/ecosys_core/grosub.f:3281-3282; f77src/ecosys_core/grosub.f:103). For annuals all stalk is sapwood, `WVSTKB=WTSTKB`; for perennials sapwood is a ring of thickness `ZSTK=min(ZSTX, FSTK*RSTK)` with `ZSTX=1E-03` m and `FSTK=0.05`, so `WVSTKB=ASTV/VSTK*HTNODE_top*PP` with ring area `ASTV=pi*(2*RSTK*ZSTK-ZSTK^2)` (f77src/ecosys_core/grosub.f:3284-3290; f77src/ecosys_core/grosub.f:103). Sapwood matters to carbon: only sapwood N counts in stalk maintenance respiration (`CNSTK*WVSTKB`, f77src/ecosys_core/grosub.f:707-708), the stalk-reserve partitioning thresholds are fractions of sapwood (f77src/ecosys_core/grosub.f:556; f77src/ecosys_core/grosub.f:566), and the woody fractions below use the sapwood-to-stalk ratio.

## Woody fractions

Each hour, per plant type (f77src/ecosys_core/grosub.f:337-378):

| Fraction | Herbaceous (`IBTYP=0` or `IGTYP<=1`) or no stalk | Woody |
|---|---|---|
| `FWODB(1)` leaves and petioles, C non-woody | 1 | 1 |
| `FWOOD(1)` stalk, C non-woody | 1 | `min(1, sqrt(WVSTK/WTSTK))` |
| `FWODR(1)` roots, C non-woody | 1 | `min(1, sqrt(FRTX*WVSTK/WTSTK))`, `FRTX=1/(1-(1-FSTK)^2)` about 10.3 (f77src/ecosys_core/grosub.f:104) |

Index 0 is the woody complement (f77src/ecosys_core/grosub.f:347-349). The organ N:C and P:C used for growth are weighted by these: `CNLFW`, `CNSHW` equal `CNLF`, `CNSHE` because `FWODB(0)=0`, but the root growth ratio is `CNRTW=FWODR(0)*CNSTK+FWODR(1)*CNRT`, so a woody plant grows roots at an N:C between the stalk and root values (f77src/ecosys_core/grosub.f:354-359). The N and P woody fractions `FWODLN`, `FWOODN`, `FWODRN` and their P versions route senesced N and P between woody and non-woody litter (f77src/ecosys_core/grosub.f:361-378; f77src/ecosys_core/grosub.f:2124-2135).

## Plant-type fields that shape the structure

| Field (record) | Process | Citation |
|---|---|---|
| `IBTYP` (1) | branch cap `NBX`; woody fractions; `FNOD`, `NNOD` | (f77src/ecosys_core/hfunc.f:272; f77src/ecosys_core/grosub.f:337; f77src/ecosys_core/startq.f:258) |
| `IGTYP` (1) | woody fractions; `FNOD`, `NNOD` | (f77src/ecosys_core/grosub.f:337; f77src/ecosys_core/startq.f:258) |
| `XRLA` (4) | leaf appearance, oldest-node turnover rate, `FNOD` | (f77src/ecosys_core/hfunc.f:349; f77src/ecosys_core/grosub.f:2076; f77src/ecosys_core/startq.f:268) |
| `PB` (4), `PR` (9) | canopy C concentration for a new branch, a new root axis | (f77src/ecosys_core/hfunc.f:264-265; f77src/ecosys_core/hfunc.f:300-301) |
| `WDLF` (4) | leaf length, hence leaf vertical extent and canopy height | (f77src/ecosys_core/grosub.f:3151-3152) |
| `GROUPX`, `XTLI` (5) | through `GROUPI`: `NNOD` for herbs; branching and root thresholds; spring node reset | (f77src/ecosys_core/startq.f:260-266; f77src/ecosys_core/hfunc.f:269-270; f77src/ecosys_core/grosub.f:3686) |
| `SLA1`, `SSL1`, `SNL1` (6) | leaf area, petiole length, internode length per mass; `SNL1=0` removes the stalk | (f77src/ecosys_core/grosub.f:1877; f77src/ecosys_core/grosub.f:1937; f77src/ecosys_core/grosub.f:1987; f77src/ecosys_core/grosub.f:631) |
| `CLASS(1..4)`, `ANGBR`, `ANGSH` (7) | leaf vertical extent and layer placement; stalk and petiole height per mass | (f77src/ecosys_core/grosub.f:3168; f77src/ecosys_core/grosub.f:3349; f77src/ecosys_core/grosub.f:2010; f77src/ecosys_core/grosub.f:1940) |
