**Source pin:** ecosys commit 8e15619 (master)
**Scope:** soil and litter organic matter pools in `NITRO` (substrate-microbe complexes, kinetic components, stoichiometry), decomposition, humification, sorption, priming, colonization, litter mixing, fire and removal
**Last verified:** 2026-11-27

# Organic matter pools and decomposition

`NITRO` (`f77src/ecosys_core/nitro.f`, 4,073 lines) "calculates all soil biological transformations" (f77src/ecosys_core/nitro.f:3). It is called once per hour, after `WATSUB` and before `HFUNC`, `UPTAKE`, `GROSUB` and `EXTRACT` (f77src/ecosys_driver/soil.f:115-144). This page covers the organic matter side: what pools exist, how they decompose and where the products go. The microbes that drive decomposition are on [microbial_functional_groups.md](microbial_functional_groups.md); N and P release is on [nitrogen_and_phosphorus_transformations.md](nitrogen_and_phosphorus_transformations.md). How the pools are filled at the start of a run from the soil file is in `02_inputs_and_initialization/` (initialization.md, soil_file.md); this page does not repeat it.

## Index conventions

Every organic array carries a layer `L`, a substrate-microbe complex `K` and, for most, a kinetic component `M`. A complex is a substrate class together with the microbial community that lives on it: each complex has its own seven heterotrophic functional groups, its own dissolved and adsorbed organic matter and its own microbial residue.

| Index | Values | Meaning | Source |
|---|---|---|---|
| `L` | 0 | surface residue (litter) layer | f77src/ecosys_core/nitro.f:200 |
| `L` | `NU` to `NL` | soil layers; layers above `NU` are skipped | f77src/ecosys_core/nitro.f:196-199 |
| `K` | 0 | woody litter | f77src/ecosys_core/nitro.f:169 |
| `K` | 1 | non-woody litter | f77src/ecosys_core/nitro.f:169 |
| `K` | 2 | manure | f77src/ecosys_core/nitro.f:170 |
| `K` | 3 | particulate organic matter, POC (soil layers only) | f77src/ecosys_core/nitro.f:170 |
| `K` | 4 | humus (soil layers only) | f77src/ecosys_core/nitro.f:170 |
| `K` | 5 | autotrophic microbes only; no substrate pools | f77src/ecosys_core/nitro.f:905-912 |
| `KL` | 2 in the residue layer, 4 in soil | last substrate complex processed | f77src/ecosys_core/nitro.f:201, f77src/ecosys_core/nitro.f:219 |

The residue layer therefore holds complexes 0, 1, 2 and the autotrophs; every loop over complexes skips `K=3` and `K=4` when `L=0` with the test `IF(L.NE.0.OR.(K.NE.3.AND.K.NE.4))` (f77src/ecosys_core/nitro.f:371, f77src/ecosys_core/nitro.f:509). A layer is processed only if its volume `VOLX` exceeds the threshold `ZEROS2` (f77src/ecosys_core/nitro.f:198); otherwise every export is zeroed (f77src/ecosys_core/nitro.f:3760-3777).

## The pools

| Array (COMMON) | Dimensions | Holds | Declared |
|---|---|---|---|
| `OSC`, `OSN`, `OSP` | (4, 0:4, 0:JZ, JY, JX) | solid organic C, N, P by component `M` and complex `K` | f77src/ecosys_core/blk13a.h:7 |
| `OSA` | (4, 0:4, ...) | the colonized part of `OSC`, the only part that decomposes | f77src/ecosys_core/blk13b.h:23 |
| `ORC`, `ORN`, `ORP` | (2, 0:4, ...) | microbial residue (dead microbial products), two components | f77src/ecosys_core/blk13a.h:3 |
| `OQC`, `OQN`, `OQP`, `OQA` | (0:4, ...) | dissolved organic C, N, P and acetate in micropores | f77src/ecosys_core/blk13a.h:4 |
| `OQCH`, `OQNH`, `OQPH`, `OQAH` | (0:4, ...) | the macropore counterparts (moved by litter mixing and fire only, in this file) | f77src/ecosys_core/blk13a.h:6 |
| `OHC`, `OHN`, `OHP`, `OHA` | (0:4, ...) | adsorbed organic C, N, P and acetate | f77src/ecosys_core/blk13a.h:6-7 |
| `OMC`, `OMN`, `OMP` | (3, 7, 0:5, ...) | microbial biomass C, N, P by component, functional group `N` and complex | f77src/ecosys_core/blk13a.h:1 |

Component meanings. For the litter and manure complexes the four solid components are protein (1), soluble carbohydrate (2), cellulose (3) and lignin (4) (f77src/ecosys_core/hour1.f:3399-3400, f77src/ecosys_core/starts.f:802-803). Only component 1 of POC and components 1 and 2 of humus have non-zero decomposition rates (f77src/ecosys_core/nitro.f:176-178); humus is split at initialization into a less resistant (1) and a more resistant (2) component (f77src/ecosys_core/starts.f:1017-1021, see `02_inputs_and_initialization/`). Microbial biomass component 1 is the labile structural fraction, 2 the resistant structural fraction and 3 the nonstructural (storage) pool that receives uptake (f77src/ecosys_core/nitro.f:1733, f77src/ecosys_core/nitro.f:2244); structural growth is split between 1 and 2 by `FL(1)=0.55` and `FL(2)=0.45` (f77src/ecosys_core/starts.f:209-210).

## Stoichiometry of each pool

| Pool | N:C | P:C | Source |
|---|---|---|---|
| fungal biomass (`N=3`, `K<=4`), labile / resistant | 0.15 / 0.09 | 0.015 / 0.009 | f77src/ecosys_core/starts.f:213-217 |
| all other biomass, labile / resistant | 0.225 / 0.135 | 0.0225 / 0.0135 | f77src/ecosys_core/starts.f:219-222 |
| nonstructural biomass reference `CNOMC(3)`, `CPOMC(3)` | `FL(1)*CNOMC(1)+FL(2)*CNOMC(2)`: 0.1755 bacteria, 0.117 fungi | 0.01755, 0.0117 | f77src/ecosys_core/starts.f:224-225 |
| default complex ratios `CNRH(0:4)` | 0.0333, 0.0333, 0.0333, 0.05, 0.125 | `CPRH` 0.00333, 0.00333, 0.00333, 0.005, 0.0125 | f77src/ecosys_core/starts.f:52-53 |
| solid substrate, actual | `OSN/OSC` per component, recomputed each hour | `OSP/OSC` | f77src/ecosys_core/nitro.f:2785-2786 |

`CNOMC` and `CPOMC` are described as the maximum microbial N:C and P:C ratios (f77src/ecosys_core/nitro.f:1734, f77src/ecosys_core/nitro.f:1834). They are not the actual ratios: the actual biomass ratio `CNOMA=OMN(1)/OMC(1)` floats and only its departure from `CNOMC(1)` limits activity (f77src/ecosys_core/nitro.f:375-384). The complex ratio `CNRH(3)` is also the N:C imposed on new POC formed by humification (f77src/ecosys_core/nitro.f:2825-2836).

## Microbial activity as the driver of decomposition

Decomposition is not a first-order decay of each pool. It scales with the respiratory activity of the heterotrophs on that complex. The activity `ROQCK(K)` is the sum over groups of `ROQCD(N,K)` (f77src/ecosys_core/nitro.f:2523-2527), which is the substrate-unlimited, temperature-free respiration capacity `RGOCY=FCNP*VMXO*WFNG*OMA` for aerobes (f77src/ecosys_core/nitro.f:731, f77src/ecosys_core/nitro.f:768) and `RGOFY` for fermenters (f77src/ecosys_core/nitro.f:822, f77src/ecosys_core/nitro.f:837); acetotrophic methanogens contribute zero (f77src/ecosys_core/nitro.f:891). Activity is then exchanged between complexes by priming (below) and the layer total is stored as `TOQCK` (f77src/ecosys_core/nitro.f:2681-2684), which `SOLUTE` reuses for urea hydrolysis (f77src/ecosys_core/solute.f:151, f77src/ecosys_core/solute.f:191).

Two inhibition factors act on every solid pool of complex `K` (f77src/ecosys_core/nitro.f:2738-2755):

$$\mathrm{COQCK}=\min\left(10^5,\ \frac{\mathrm{ROQCK}(K)}{\mathrm{VOLWZ}}\right),\qquad \mathrm{DCKD}=\mathrm{DCKM}\left(1+\frac{\mathrm{COQCK}}{\mathrm{DCKI}}\right),\qquad \mathrm{DFNS}=\frac{\mathrm{COSC}}{\mathrm{COSC}+\mathrm{DCKD}}$$

$$\mathrm{OQCI}=\frac{1}{1+\mathrm{COQC}(K)/\mathrm{OQKI}}$$

`COSC` is the complex's total substrate `OSRH(K)` (colonized solid plus residue plus adsorbed C and acetate, f77src/ecosys_core/nitro.f:355) per unit soil mass `BKVL` (f77src/ecosys_core/nitro.f:2749-2753). `DCKM` is `DCKM0` in the residue layer and `DCKML` in soil, both 1.0E+03 g C g-1 soil (f77src/ecosys_core/nitro.f:84, f77src/ecosys_core/nitro.f:91, f77src/ecosys_core/nitro.f:2743-2747). `DFNS` is a substrate-density saturation whose half-saturation rises as activity is concentrated into less water `VOLWZ` (see [environmental_controls_and_rate_constants.md](environmental_controls_and_rate_constants.md)); `OQCI` is product inhibition by dissolved organic C concentration `COQC` with `OQKI=1.2E+03` g C m-3 (f77src/ecosys_core/nitro.f:76, f77src/ecosys_core/nitro.f:89).

## Decomposition rates

For each solid component (f77src/ecosys_core/nitro.f:2783-2793):

$$\mathrm{RDOSC}(M,K)=\min\left(0.5\,\mathrm{OSA},\ \mathrm{SPOSC}(M,K)\cdot\mathrm{ROQCK}(K)\cdot\mathrm{DFNS}\cdot\mathrm{OQCI}\cdot\mathrm{TFNX}\cdot\frac{\mathrm{OSA}(M,K)}{\mathrm{OSRH}(K)}\right)$$

$$\mathrm{RDOSN}=\frac{\min(\mathrm{OSN},\ \mathrm{CNS}\cdot\mathrm{RDOSC})}{\mathrm{FCNK}(K)},\qquad \mathrm{RDOSP}=\frac{\min(\mathrm{OSP},\ \mathrm{CPS}\cdot\mathrm{RDOSC})}{\mathrm{FCPK}(K)}$$

Microbial residue uses the same form with `SPORC(M)` and no 0.5 cap beyond the pool itself (f77src/ecosys_core/nitro.f:2885-2891); adsorbed C, N, P use `SPOHC` and adsorbed acetate `SPOHA`, the acetate term without `OQCI` (f77src/ecosys_core/nitro.f:2925-2933). Only the colonized fraction `OSA` decomposes, so a complex's substrate share `OSA/OSRH` apportions that complex's activity among its components. A multiplier `AMIN1(FCNK,FCPK)` on C decomposition is present but commented out on all four rate lines (f77src/ecosys_core/nitro.f:2789, f77src/ecosys_core/nitro.f:2887, f77src/ecosys_core/nitro.f:2927, f77src/ecosys_core/nitro.f:2934).

**N and P mining.** `FCNK(K)` and `FCPK(K)` are the biomass-weighted ratio of actual to maximum microbial N:C (and P:C), clamped to 0.5 to 1 (f77src/ecosys_core/nitro.f:2725-2733, sums at f77src/ecosys_core/nitro.f:407-420). Because they divide the N and P release, an N-limited community releases up to twice as much N per unit C decomposed as the substrate's own C:N would give (f77src/ecosys_core/nitro.f:2790-2793, f77src/ecosys_core/nitro.f:2888-2891, f77src/ecosys_core/nitro.f:2928-2931).

| Specific rate `SPOSC(M,K)` (DATA, f77src/ecosys_core/nitro.f:176-178) | M=1 | M=2 | M=3 | M=4 |
|---|---|---|---|---|
| K=0 woody litter | 7.5 | 7.5 | 1.5 | 0.5 |
| K=1 non-woody litter | 7.5 | 7.5 | 1.5 | 0.5 |
| K=2 manure | 7.5 | 7.5 | 1.5 | 0.5 |
| K=3 POC | 0.05 | 0 | 0 | 0 |
| K=4 humus | 0.05 | 0.0167 | 0 | 0 |

The comment gives the unit as g substrate C per g microbial C (f77src/ecosys_core/nitro.f:167); in the rate expression `SPOSC` multiplies the activity `ROQCK`, a respiration rate (f77src/ecosys_core/nitro.f:2788). Woody and non-woody litter have identical component rates. What makes woody litter slow is colonization: its colonization constant `DOSA(0)=0.25E-03` is a thousand times smaller than the 0.25 of the other complexes (f77src/ecosys_core/nitro.f:175), see "Colonization" below.

## Where decomposition products go

| Product | Destination | Source |
|---|---|---|
| solid C, N, P not humified (`RCOS*`) | `OQC`, `OQN`, `OQP` of the same complex | f77src/ecosys_core/nitro.f:2837-2839, f77src/ecosys_core/nitro.f:3066-3068 |
| humified litter and manure products (`RHOS*`, `K<=2` only) | POC, `OSC(1,3)` of the same soil layer, or of the top soil layer `NU` when decomposed in the residue layer | f77src/ecosys_core/nitro.f:2824-2836, f77src/ecosys_core/nitro.f:3078-3088 |
| microbial residue `RDOR*` | `OQC`, `OQN`, `OQP` | f77src/ecosys_core/nitro.f:3098-3105 |
| adsorbed C, N, P, acetate `RDOH*` | `OQC`, `OQN`, `OQP`, `OQA` | f77src/ecosys_core/nitro.f:3106-3113 |
| POC and humus decomposition (`K>=3`) | all to dissolved, none humified | f77src/ecosys_core/nitro.f:2841-2849 |

Humification of litter (f77src/ecosys_core/nitro.f:2824-2833): lignin decomposition is converted to POC up to the smaller of `EPOC*RDOSC(4)`, `RDOSN(4)/CNRH(3)` and `RDOSP(4)/CPRH(3)`, so its N and P content limits how much lignin carbon becomes POC. Ten percent of that amount, `RHOSCM=0.10*RHOSC(4,K)`, is the allowance for protein and for carbohydrate, and the cellulose allowance is what remains of `RHOSCM` after carbohydrate. `EPOC` is 1.0 in soil layers (f77src/ecosys_core/hour1.f:749) and 0.150 in the residue layer (f77src/ecosys_core/hour1.f:1055).

## Microbial turnover, recycling and humus formation

Each structural component decays at (f77src/ecosys_core/nitro.f:2270-2279):

$$\mathrm{SPOMX}=\sqrt{\mathrm{TFNG}}\cdot\mathrm{SPOMC}(M)\cdot\mathrm{SPOMK}(M),\qquad \mathrm{RXOMC}=\mathrm{OMC}(M)\cdot\mathrm{SPOMX}$$

with `SPOMC=1.0E-02` h-1 for the labile and `0.1E-02` h-1 for the resistant component (f77src/ecosys_core/nitro.f:180) and `SPOMK=COMC/(COMC+COMKI)`, where `COMC` is the component's C relative to soil organic C (f77src/ecosys_core/nitro.f:562-567). The decayed amount splits into a recycled part (`R3OM*`, returned to the group's nonstructural pool) and a dead part (`RDOM*`). The C recycling fraction is `RCCC=RCCZ+max(CCC,C3C)*RCCY`, between 0.167 and 1.0; N and P recycling fractions are `RCCN=CNC*RCCX` and `RCCP=CPC*RCCQ` (f77src/ecosys_core/nitro.f:2209-2231). `CCC` rises as nonstructural N and P become plentiful relative to nonstructural C (the smaller of `OMN3/(OMN3+OMC3*CNOMC3)` and the P analog), `C3C=1/(1+CXC/CKC)` with `CXC=OMC(3)/OMC(1)` rises as nonstructural C becomes scarce relative to labile biomass, and `CNC`, `CPC` rise as nonstructural N or P becomes scarce relative to C (f77src/ecosys_core/nitro.f:2211-2223). So a C-starved community recycles more of its own C, and an N- or P-starved community recycles more of its N or P.

The dead part is humified in proportion `EHUM` and the rest becomes microbial residue in the same complex (f77src/ecosys_core/nitro.f:2288-2309). `EHUM=0.200+0.333*min(0.5,CCLAY)` rises with the clay fraction of the layer (f77src/ecosys_core/hour1.f:743), and for the residue layer uses the clay of the top soil layer (f77src/ecosys_core/hour1.f:1053). Humified microbial C, N, P go to humus components 1 and 2 of the layer, split by `CFOMC(1)` and `CFOMC(2)` (f77src/ecosys_core/nitro.f:3213-3235); the residue layer sends them to humus in layer `NU` (f77src/ecosys_core/nitro.f:3236-3253). `CFOMC(1)=3*FC1/(2*FC1+1)` is set at initialization from the humus partition (f77src/ecosys_core/starts.f:1028-1029). The same split applies to biomass lost in senescence, when maintenance respiration exceeds total respiration (f77src/ecosys_core/nitro.f:2325-2366; see [microbial_functional_groups.md](microbial_functional_groups.md)).

Autotrophs (`K=5`) have no substrate complex, so their residue (`RCOM*` and `RCMM*` for `K=5`) is distributed over the heterotrophic complexes in proportion to each complex's share of total microbial residue `FORC(K)`, all to POC (`K=3`) when there is no residue at all (f77src/ecosys_core/nitro.f:3026-3047). Their humified fraction still goes to humus through the loop over all `K` (f77src/ecosys_core/nitro.f:3182-3254).

## Sorption of dissolved organic matter

Dissolved C, N, P and acetate exchange with the adsorbed pools toward a linear partition, after this hour's microbial uptake is subtracted (f77src/ecosys_core/nitro.f:2963-3001):

$$\mathrm{CSORP}=\mathrm{TSORP}\cdot\frac{\mathrm{OQCX}\cdot V_X-\mathrm{OHCX}\cdot V_W}{V_X+V_W},\qquad V_X=\mathrm{BKVL}\cdot\mathrm{AECX}\cdot\mathrm{HSORP}\cdot\mathrm{FOSRH},\quad V_W=\mathrm{VOLWM}\cdot\mathrm{FOSRH}$$

`TSORP=0.5` and `HSORP=1.0` (f77src/ecosys_core/nitro.f:162). `AECX` is the layer's anion exchange capacity `AEC` from the soil file (see `02_inputs_and_initialization/soil_file.md`) and is fixed at 0.5E+03 in the residue layer (f77src/ecosys_core/nitro.f:2965-2969). C and acetate partition with volumes weighted by their shares `FOCA`, `FOAA`; N and P use the unweighted volumes (f77src/ecosys_core/nitro.f:2980-2995). Positive is adsorption (f77src/ecosys_core/nitro.f:2961, applied at f77src/ecosys_core/nitro.f:3154-3161).

## Priming between complexes

Within a layer, each pair of complexes `K`, `KK` exchanges activity, dissolved organic matter and microbial biomass toward equal amounts per unit substrate (f77src/ecosys_core/nitro.f:2555-2672):

$$X=F\cdot T\cdot\frac{Y_K\,\mathrm{OSRH}(KK)-Y_{KK}\,\mathrm{OSRH}(K)}{\mathrm{OSRH}(K)+\mathrm{OSRH}(KK)}$$

For activity `ROQCK` and for `OQC`, `OQN`, `OQP`, `OQA`, the rate is `FPRIM=5.0E-02` times `TFND`, the aqueous diffusivity temperature factor `(TKS/298.15)**6` from `HOUR1` (f77src/ecosys_core/nitro.f:88, f77src/ecosys_core/nitro.f:2560-2569, f77src/ecosys_core/hour1.f:1774-1775). For microbial C, N, P of all three components the rate is `FPRIMM=1.0E-06` times `TFNG` (f77src/ecosys_core/nitro.f:2630-2635). A transfer is skipped if it would make either side negative (f77src/ecosys_core/nitro.f:2570-2617, f77src/ecosys_core/nitro.f:2636-2667). Priming transfers are applied before decomposition is computed (f77src/ecosys_core/nitro.f:2681-2700), so decomposition of humus uses activity primed in from the litter complexes.

## Colonization of new litter

After decomposition, the colonized fraction of each complex grows by `DOSA(K)*ROQCK(K)`, distributed over components in proportion to `OSC/OSCT` and capped at `OSC` (f77src/ecosys_core/nitro.f:3320-3343). New litterfall enters `OSA` only with the fraction `OMCI(1,K)` already colonized (f77src/ecosys_core/redist.f:214-215, f77src/ecosys_core/redist.f:4527-4528). This is the mechanism that slows woody litter (`DOSA(0)=0.25E-03` against 0.25, f77src/ecosys_core/nitro.f:175).

## Litter mixing between layers

Non-woody litter and manure (`K=1,2` only, not woody litter) are mixed downward together with their microbes, residue, dissolved, macropore-dissolved, adsorbed and solid pools (f77src/ecosys_core/nitro.f:3626-3750). From the residue layer to `NU` the fraction is `min(1, FOSCZ0/ORGR*TOQCK)` with `FOSCZ0=2.0E-02` (f77src/ecosys_core/nitro.f:3587-3593); between soil layers it is `FOSCZL*FOSCXD*TOQCK/VOLT` with `FOSCZL=2.0E-06`, where `FOSCXD` is the fraction needed to equalize litter concentration between `L` and the next layer down (f77src/ecosys_core/nitro.f:3595-3617). The block runs only when `FOSCXS` exceeds the small positive `ZERO` (f77src/ecosys_core/nitro.f:3626, `ZERO=1.0E-15` at f77src/ecosys_core/starts.f:90). A negative `FOSCXS` (deeper layer richer in litter) therefore moves nothing, and the `ELSE` branches written for upward mixing (f77src/ecosys_core/nitro.f:3634-3638, f77src/ecosys_core/nitro.f:3661-3665, f77src/ecosys_core/nitro.f:3691-3704, f77src/ecosys_core/nitro.f:3735-3740) cannot execute.

## Fire and litter removal

At the hour `INT(ZNOON)` of a day whose disturbance code `ITILL` is 21 (litter removal) or 22 (fire), a fraction `DCORPC` of every organic pool is removed from layer 0 down to `NLL` (f77src/ecosys_core/nitro.f:3785-3830). `ITILL` and the intensity `DCORP` come from the management file (`02_inputs_and_initialization/management_files.md`). Fire burns downward until a layer is wetter than `FVLWB` or has organic C at or below `FORGC` (f77src/ecosys_core/nitro.f:3796-3803; `FVLWB=1.0`, `FORGC=0.1E+06` at f77src/ecosys_core/starts.f:55). For fire, `DCORPC` scales with organic C concentration above `FORGC` (f77src/ecosys_core/nitro.f:3812-3819). Of the N and P in removed material, the fractions `EFIRE` are lost and the rest is returned to solid organic N and P (f77src/ecosys_core/nitro.f:3851-3852, f77src/ecosys_core/nitro.f:4001-4007): `EFIRE(1,21)=EFIRE(2,21)=1.0`, `EFIRE(1,22)=0.917` for N and `EFIRE(2,22)=0.167` for P (f77src/ecosys_core/nitro.f:182). Fire C is emitted as CO2 and a fraction `FCH4F=0.01` as CH4 (f77src/ecosys_core/nitro.f:4054-4064, f77src/ecosys_core/starts.f:55); removal books C, N, P to the export totals and also removes mineral N and P in the layer (f77src/ecosys_core/nitro.f:4011-4052).

## Order of the state update within one layer and hour

1. Totals, biomass ratios, dissolved concentrations (f77src/ecosys_core/nitro.f:316-473).
2. Per group: respiration, O2 uptake, denitrification, mineral N and P exchange, maintenance, N2 fixation, uptake, recycling, decay and senescence (f77src/ecosys_core/nitro.f:508-2471).
3. Chemodenitrification (f77src/ecosys_core/nitro.f:2488-2510).
4. Priming, then decomposition of solid, residue and adsorbed pools, then sorption (f77src/ecosys_core/nitro.f:2523-3012).
5. Autotroph residue redistribution, update of substrate pools, then of microbial pools (f77src/ecosys_core/nitro.f:3026-3311).
6. Colonization, aggregation into exports, litter mixing (f77src/ecosys_core/nitro.f:3320-3752).

The organic pools are updated in place inside `NITRO`. The mineral N, P and gas changes are only exported (see [nitrogen_and_phosphorus_transformations.md](nitrogen_and_phosphorus_transformations.md)) and applied later by `TRNSFR` and `REDIST` (folder `06_state_update`).
