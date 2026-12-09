**Source pin:** ecosys commit 8e15619 (master)
**Scope:** `EXTRACT` (`f77src/ecosys_core/extract.f`, 346 lines): aggregation of every plant's litterfall, root gas and solute exchange, exudation, root demand for the microbe-root competition, symbiotic N2 fixation and canopy fluxes into grid-cell totals for `SOLUTE`, `TRNSFR` and `REDIST`
**Last verified:** 2026-11-27

# EXTRACT: plant-soil exchange totals

`EXTRACT` "aggregates all soil-plant C, N, P exchanges from 'UPTAKE' and 'GROSUB' and sends results to 'REDIST'" (f77src/ecosys_core/extract.f:3-4). It runs after `GROSUB` and before `SOLUTE`, `TRNSFR` and `REDIST` (f77src/ecosys_driver/soil.f:138-168). It computes nothing new: every line adds a per-plant-functional-type (PFT) flux, computed in `UPTAKE` (folder `10_plant_exchange`) or `GROSUB` (folders `09a_plant_growth_phenology_and_carbon/` and `09b_plant_growth_nutrients_roots_and_turnover/`), into a grid-cell or layer total. It belongs with soil biology because two of its totals are inputs to `NITRO` in the next hour: the root and mycorrhizal demands that set the microbe-root competition for O2, NH4, NO3 and phosphate, and the litterfall that `REDIST` adds to the organic pools `NITRO` decomposes.

The totals it adds into are zeroed earlier in the hour by `HOUR1`, for example `ZCSNC` (f77src/ecosys_core/hour1.f:1188), `CSNT` (f77src/ecosys_core/hour1.f:1264-1267), `TDFOMC` (f77src/ecosys_core/hour1.f:1308) and `TUPNF` (f77src/ecosys_core/hour1.f:1386); the competition totals `ROXYX`, `RNH4X` and the rest are zeroed after being copied to their previous-hour versions (f77src/ecosys_core/hour1.f:1735-1759).

## Loop structure

| Loop | Range | Purpose | Source |
|---|---|---|---|
| `NZ=1..NP0` | every PFT slot, including inactive ones | litterfall and standing dead | f77src/ecosys_core/extract.f:33-56 |
| `NZ=1..NP`, only if `IFLGC(NZ)=1` | active PFTs (`IFLGC` is the PFT active flag, f77src/ecosys_core/hfunc.f:69) | canopy area, root exchange, canopy fluxes | f77src/ecosys_core/extract.f:64-65, f77src/ecosys_core/extract.f:341-342 |
| `N=1..MY(NZ)` | roots (1) and, if mycorrhizal, mycorrhizae (2) (`MY` at f77src/ecosys_core/readq.f:68) | root and mycorrhizal exchange | f77src/ecosys_core/extract.f:82 |
| `L=NU..NI(NZ)` | soil layers from the surface to the PFT's deepest root layer | root exchange, symbiotic fixation | f77src/ecosys_core/extract.f:83, f77src/ecosys_core/extract.f:268 |

## Litterfall into the soil organic pools

| Total | Adds | Meaning | Source |
|---|---|---|---|
| `ZCSNC`, `ZZSNC`, `ZPSNC` | `HCSNC`, `HZSNC`, `HPSNC` | grid-cell C, N, P litterfall this hour | f77src/ecosys_core/extract.f:37-46 |
| `WTSTGT` | `WTSTG` | standing dead mass | f77src/ecosys_core/extract.f:47 |
| `CSNT`, `ZSNT`, `PSNT` (M=1..4, K=0..1, L=0..NI) | `CSNC`, `ZSNC`, `PSNC` | litterfall C, N, P by chemical component and by woody (K=0) or non-woody (K=1) complex, per layer | f77src/ecosys_core/extract.f:48-55 |

The comments describe `CSNC` and `CSNT` as cumulative (f77src/ecosys_core/extract.f:41-42), but `CSNT` is zeroed each hour in `HOUR1` (f77src/ecosys_core/hour1.f:1264-1267) and `REDIST` adds it to the solid organic pools as that hour's input: `OSC(M,K,0)` for the residue layer and `OSC(M,K,L)` for soil layers, with the colonized fraction `OMCI(1,K)` added to `OSA` (f77src/ecosys_core/redist.f:214-218, f77src/ecosys_core/redist.f:4527-4528). Litterfall therefore enters only complexes 0 and 1; manure (K=2) arrives through management (`02_inputs_and_initialization/management_files.md`). How `NITRO` decomposes these pools is on [organic_matter_pools_and_decomposition.md](organic_matter_pools_and_decomposition.md). Later in the routine the net root-soil C, N and P exchange `HCUPTK`, `HZUPTK`, `HPUPTK` is subtracted from `ZCSNC`, `ZZSNC`, `ZPSNC` (f77src/ecosys_core/extract.f:318-320), so the grid-cell litter total is litterfall minus net root uptake; the daily output column that reports it is documented in `11_outputs_and_checkpoints/`.

## Root gas contents and fluxes

For each gas (CO2, O2, CH4, N2O, NH3, H2; code letters at f77src/ecosys_core/extract.f:109), the root's gaseous content `*A` gains the root-atmosphere exchange `R*FLA` and loses the gaseous-to-aqueous exchange `R*DFA`, and the aqueous content `*P` gains `R*DFA` plus the root-soil exchange (f77src/ecosys_core/extract.f:113-136). For O2 the aqueous content loses the root's O2 uptake `RUPOXP` (f77src/ecosys_core/extract.f:127-128); NH3 gains both non-band and band root-soil exchange (f77src/ecosys_core/extract.f:133-134). Layer totals of root gas `TL*P` (f77src/ecosys_core/extract.f:143-154), root-atmosphere fluxes `T*FLA`, root CO2 and O2 terms `TCO2P`, `TUPOXP`, `TCO2S`, `TUPOXS`, and root-soil gas exchanges `TUPCHS`, `TUPN2S`, `TUPN3S`, `TUPN3B`, `TUPHGS` are summed over PFTs (f77src/ecosys_core/extract.f:178-192). `TCO2P` accumulates `-RCO2P` (f77src/ecosys_core/extract.f:184).

## Root solute uptake and exudation

| Total | Adds | Meaning | Source |
|---|---|---|---|
| `TUPNH4`, `TUPNO3`, `TUPH2P`, `TUPH1P` | `RUPNH4`, `RUPNO3`, `RUPH2P`, `RUPH1P` | actual root NH4, NO3, H2PO4, HPO4 uptake, non-band | f77src/ecosys_core/extract.f:193-196 |
| `TUPNHB`, `TUPNOB`, `TUPH2B`, `TUPH1B` | band counterparts | actual uptake, band | f77src/ecosys_core/extract.f:197-200 |
| `TDFOMC`, `TDFOMN`, `TDFOMP` (K=0..4) | minus `RDFOMC`, `RDFOMN`, `RDFOMP` | net root exchange of nonstructural C, N, P with each complex's dissolved pool | f77src/ecosys_core/extract.f:213-222 |
| `TUPWTR`, `TUPHT` | `UPWTR`, `UPWTR*4.19*TKS` | root water uptake and the heat it carries | f77src/ecosys_core/extract.f:100-104 |
| `RTDNT` | `RTDNP*PP/AREA`, roots only (`N=1`) | total root length density | f77src/ecosys_core/extract.f:85-98 |

In `UPTAKE`, `RDFOMC` is negative for exudation and positive for uptake (f77src/ecosys_core/uptake.f:1891), so the sign flip makes `TDFOMC` positive for C entering the soil; `REDIST` adds it to `OQC` of each complex (f77src/ecosys_core/redist.f:4573), where it becomes DOC for the microbes of that complex. `TRNSFR` combines the uptake totals with the `NITRO` exports into per-sub-step solute sinks, for example `RN4SK2=(-XNH4S-TRN4S+TUPNH4)*XNPH` for non-band NH4 (f77src/ecosys_core/trnsfr.f:681-682; the comment list is at f77src/ecosys_core/trnsfr.f:659-662).

## Root demand for the microbe-root competition

The root and mycorrhizal demands are added to the same totals that `REDIST` fills with microbial demand (f77src/ecosys_core/extract.f:224-255; microbial side at f77src/ecosys_core/redist.f:4900-4925):

| Total | Root term added | Substrate | Source |
|---|---|---|---|
| `ROXYX` | `ROXYP` | O2 | f77src/ecosys_core/extract.f:247 |
| `RNH4X`, `RNO3X` | `RUNNHP`, `RUNNOP` | NH4, NO3, non-band | f77src/ecosys_core/extract.f:248-249 |
| `RPO4X`, `RP14X` | `RUPP2P`, `RUPP1P` | H2PO4, HPO4, non-band | f77src/ecosys_core/extract.f:250-251 |
| `RNHBX`, `RN3BX` | `RUNNBP`, `RUNNXP` | NH4, NO3, band | f77src/ecosys_core/extract.f:252-253 |
| `RPOBX`, `RP1BX` | `RUPP2B`, `RUPP1B` | H2PO4, HPO4, band | f77src/ecosys_core/extract.f:254-255 |

These are demands, not actual uptake. At the start of the next hour `HOUR1` copies them to `ROXYY`, `RNH4Y` and the rest (f77src/ecosys_core/hour1.f:1735-1746), and `NITRO` divides each microbial population's own last-hour demand by these totals to get its share of the substrate (for example f77src/ecosys_core/nitro.f:584-593). `UPTAKE` does the same for roots (f77src/ecosys_core/uptake.f:1141). A larger root demand therefore lowers the microbes' competitive share in the next hour, and a larger microbial demand lowers the roots'. The comment names the band NO3 root term `RUNNXB` (f77src/ecosys_core/extract.f:243) while the code adds `RUNNXP` (f77src/ecosys_core/extract.f:253), which is the array `UPTAKE` fills with that demand (f77src/ecosys_core/uptake.f:2266); only the comment is off.

There are no DOC or acetate root demand terms: roots do not compete with microbes for dissolved organic C through these totals, they exchange it by diffusion through `RDFOMC`.

## Symbiotic N2 fixation

`TUPNF(L)` sums the root nodule fixation `RUPNF(L,NZ)` of every active PFT over its rooted layers (f77src/ecosys_core/extract.f:263-270). `TRNSFR` adds it to the aqueous N2 sink together with free-living fixation `XN2GS` from `NITRO` (f77src/ecosys_core/trnsfr.f:670), and `REDIST` removes it from the aqueous N2 pool (f77src/ecosys_core/redist.f:4607-4608). Unlike `XN2GS`, it is not added to the soil `N2_FIXN` accumulator `UN2GS` (f77src/ecosys_core/redist.f:4497); see [n2_fixation_free_living.md](n2_fixation_free_living.md).

## Canopy and balance totals

The rest of the routine sums canopy energy and water fluxes, CO2 fixation and areas over PFTs (f77src/ecosys_core/extract.f:272-317): net radiation `TRN`, latent `TLE`, sensible `TSH` and storage `TGH` heat, net CO2 fixation `TCCAN`, canopy water `TVOLWP`, `TVOLWC`, canopy evaporation and transpiration `TEVAPP`, `TEVAPC`, the canopy water heat content `TENGYC` and its change `THFLXC`, leaf and stalk areas `ARLFC`, `ARSTC`. The canopy-layer leaf and stalk areas and leaf C of all PFTs are summed into `ARLFT`, `ARSTT`, `WGLFT` for each canopy layer `L=1..JC` (f77src/ecosys_core/extract.f:57-78). Plant C, N, P balance errors `BALC`, `BALN`, `BALP` are summed into `TBALC`, `TBALN`, `TBALP` (f77src/ecosys_core/extract.f:321-323), root gas losses `RCO2Z` to `RH2GZ` into `TCO2Z` to `TH2GZ` (f77src/ecosys_core/extract.f:324-329), and branch NH3 exchange with the atmosphere into the per-PFT totals `RNH3C` (hourly) and `TNH3C` (cumulative; `TNH3C` is indexed by PFT despite the comment "total", f77src/ecosys_core/extract.f:331-340, reset in f77src/ecosys_core/day.f:148). A commented-out block would have added the H+ released by root NH4 and NO3 uptake to the salt chemistry (f77src/ecosys_core/extract.f:257-261).
