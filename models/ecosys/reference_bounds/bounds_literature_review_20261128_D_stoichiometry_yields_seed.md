# ecosys parameter-bounds review, part D: petiole, stalk, reserve, grain and nodule stoichiometry, organ growth yields, and seed size

**Author:** Jing Tao with Claude
**Date:** 2026-11-28
**Scope:** 15 plant-type-file parameters of the ecosys land model (R. F. Grant), for the model-level record `models/ecosys/reference_bounds/`: `CNSHE`, `CPSHE`, `CPSTK`, `CNGR`, `CPGR`, `CNND`, `CPND`, `CNRSV`, `CPRSV` (records 15 and 16), `DMSHE`, `DMRSV`, `DMGR`, `DMND` (record 14), and `GRMX`, `GRDM` (record 8). The eight parameters already reviewed for the sister model EcoSIM (`CNLF`, `CNRT`, `CNSTK`, `CPLF`, `CPRT`, `DMLF`, `DMRT`, `DMSTK`) are not redone. Two EcoSIM adoptions are re-verified (`CNRSV`, `DMRSV`).
**Method:** the repository skill `.claude/skills/literature-review/SKILL.md`, parameter-bounds mode. Source definitions were read in the ecosys checkout `f77src/ecosys_core/` of the ecosys source at commit `8e15619` (commit `8e15619`, the pin of the repository's codebase wiki `docs/ecosys-knowledge-base/ecosys-codebase-wiki-8e15619/`). Papers were found with the paper-search-mcp tools and every cited DOI was checked against Crossref (one exception, flagged in the references).
**Status:** part D of the model's literature record; its windows are collected in `ecosys_plant_parameter_reference.csv`.

## Summary

| Parameter | What it is in the code | Max or realized | Derived window (model units) | Central | Model values | Inside? | Main evidence |
|---|---|---|---|---|---|---|---|
| `CNSHE` | petiole (grass leaf-sheath) N:C, gN gC-1 | realized | 0.015 to 0.05 | 0.03 | 0.02 | yes | [Niinemets 2007](https://doi.org/10.1093/aob/mcm107) |
| `CPSHE` | petiole P:C, gP gC-1 | realized | 0.0015 to 0.004 (proxy) | 0.0025 | 0.002 | yes, provisional | N:P proxies from [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049), [Gong 2024](https://doi.org/10.1016/j.scitotenv.2023.168327), [Tian 2018](https://doi.org/10.1093/nsr/nwx142) |
| `CPSTK` | stalk (stem) P:C, gP gC-1 | realized | woody 0.0002 to 0.0025; non-woody 0.0005 to 0.003 | 0.0006 woody; 0.0015 non-woody | 0.0004 woody; 0.001 non-woody | yes | [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049), [Gong 2024](https://doi.org/10.1016/j.scitotenv.2023.168327) |
| `CNGR` | grain N:C | maximum (realized 0.75 to 1 of it) | 0.04 to 0.09 | 0.07 | 0.04; spruce 0.02 | low edge; spruce below | [Hu 2026](https://doi.org/10.1016/j.pld.2026.03.006) (abstract) |
| `CPGR` | grain P:C | maximum (realized 0.75 to 1 of it) | 0.005 to 0.013 | 0.011 | 0.004; spruce 0.002 | below | [Hu 2026](https://doi.org/10.1016/j.pld.2026.03.006) (abstract) |
| `CNND` | nodule (or canopy cyanobacterial) bacteria N:C | maximum (target that drives N2 fixation) | 0.12 to 0.25 | 0.21 | 0.10; lichen 0.125 | 0.10 below; lichen inside | [Zimmerman 2014](https://doi.org/10.1111/1462-2920.12329), [Godwin 2017](https://doi.org/10.1002/ecy.1705), [Goldman 1987](https://doi.org/10.4319/lo.1987.32.6.1239), [Cotner 2010](https://doi.org/10.3389/fmicb.2010.00132), [Chrzanowski 1996](https://doi.org/10.3354/ame011119) |
| `CPND` | nodule bacteria P:C | maximum | 0.01 to 0.06 | 0.035 | 0.01; lichen 0.0125 | at the low edge | same five papers |
| `CNRSV` | N:C of new stalk-reserve and grain-growth increments | realized at growth; the pool then drifts | keep provisional; working window 0.01 to 0.04 | 0.02 | 0.02 | yes | EcoSIM sources re-verified: DOIs real, numbers not traceable |
| `CPRSV` | P:C of the same increments | realized at growth | keep provisional; working window 0.001 to 0.004 | 0.002 | 0.002 | yes | proxy only |
| `DMSHE` | petiole growth yield, gC gC-1 | realized (growth respiration = 1 minus it) | 0.70 to 0.85 | 0.78 | 0.76 | yes | [Martínez 2002](https://doi.org/10.1046/j.1365-3040.2002.00848.x), [Wullschleger 1997](https://doi.org/10.1006/anbo.1997.0434), Vivin 2003 tissue data with [Vertregt 1987](https://doi.org/10.1016/s0022-5193(87)80034-6) |
| `DMRSV` | stalk-reserve growth yield | realized | 0.85 to 0.95 | 0.90 | 0.88 | yes | compound costs of [Poorter 1997](https://doi.org/10.1016/b978-012083490-7/50003-7) |
| `DMGR` | grain growth yield | realized | 0.62 to 0.90 (seed-composition dependent) | 0.80 | 0.88 | yes for starchy seeds; high for lipid-rich seeds | [Poorter 1997](https://doi.org/10.1016/b978-012083490-7/50003-7), [Sinclair 1975](https://doi.org/10.1126/science.189.4202.565) |
| `DMND` | nodule bacteria growth yield | realized | 0.40 to 0.70 | 0.55 | 0.72 (documentation 0.67) | slightly above | [del Giorgio 1998](https://doi.org/10.1146/annurev.ecolsys.29.1.503), [Goldman 1987](https://doi.org/10.4319/lo.1987.32.6.1239) |
| `GRMX` | maximum seed C mass per seed site, g | maximum | keep provisional | n/a | 0.001 to 10 | n/a | definition test (source); [Moles 2007](https://doi.org/10.1111/j.1466-8238.2006.00259.x) |
| `GRDM` | seed C mass at planting, g C per plant | initial state, not a rate | keep provisional; perennials: planting-stock C, not seed mass | n/a | 0.001 to 10 | n/a | definition test (source) |

The four results a modeler should read first:

1. **Grain N and P are low in every shipped type.** `CNGR` and `CPGR` are maxima; grain N:C and P:C are held between 0.75 and 1 of them. Seeds measured across 446 grassland species average 0.064 gN gC-1 and 0.0095 gP gC-1. The shipped grain ratios (0.04 and 0.004) give seeds at most 1.8% N and 0.18% P by dry mass, against a measured mean of 2.9% N and 0.43% P. For P the gap is more than twofold.
2. **The nodule bacteria are N-poor and P-poor relative to measured bacterial biomass.** The code labels the pool "bacterial C, N, P mass". Measured heterotrophic bacteria have mass N:C 0.14 to 0.24 and P:C 0.003 to 0.06. The shipped `CNND` 0.10 sits below that window, and `CPND` 0.01 sits at the P-limited end.
3. **`GRDM` is not a seed mass for the perennial types.** Its product with planting density is the whole initial plant carbon. It is also the carbon a dead perennial reseeds from, and a perennial dies when that reserve runs out. A 10 g C "seed" has a modeled volume of 50 cm3. For shrubs and spruce it should be calibrated as planting-stock carbon, not mapped to seed mass.
4. **The EcoSIM bases for `CNRSV` and `DMRSV` are real papers, but none of them states the adopted numbers.** For `DMRSV` the compound-class construction costs now give a defensible window of 0.85 to 0.95, which is narrower and higher than EcoSIM's 0.67 to 0.92. `CNRSV` stays provisional.

## Conventions and conversions used throughout

**Tissue carbon fraction.** Dry-mass concentrations are converted to model units (g per g C) with the organ-resolved global means of [Ma 2018](https://doi.org/10.5194/bg-15-693-2018) (4318 species): leaf 0.469, stem 0.479, root 0.456, reproductive organs 0.450 g C per g dry mass. So N:C (g N g C-1) = N concentration (mg g-1) / 1000 / C fraction. Where a paper reports its own C concentration (Niinemets 2007, Vivin 2003), that value is used instead.

**Molar to mass ratios.** Microbial stoichiometry is reported as molar C:N:P. Mass N:C = (molar N/C) × 14.007/12.011 = (molar N/C) × 1.166. Mass P:C = (molar P/C) × 30.974/12.011 = (molar P/C) × 2.579.

**Construction cost to growth yield.** ecosys growth yields `DM*` are g structural C formed per g nonstructural C consumed. Growth respiration is 1 minus the yield (`DMSHT`/`DMSHD`, `grosub.f:679-682`). The literature reports construction cost CC in g glucose per g dry mass. Glucose is 0.400 g C per g (72.06/180.16), so the carbon-basis yield is Yg = C fraction / (0.400 × CC). Two caveats apply whenever this conversion is used. First, published CC includes the cost of reducing nitrate to organic N when nitrate is assumed as the N source, and Vertregt-type estimates also add a 5.3% phloem-translocation surcharge. Neither cost is part of an ecosys organ growth yield as far as the grosub.f lines read here show; nitrate-reduction accounting elsewhere in ecosys was not checked. So CC-derived yields are lower bounds on an ecosys `DM*`, by roughly 0.03 to 0.05. Second, a `DM*` value is not a measured quantity in its own right; it is the conversion efficiency of a tissue whose composition sets it.

**Compound-class costs.** [Poorter 1997](https://doi.org/10.1016/b978-012083490-7/50003-7) give specific construction costs by chemical fraction, as tabulated in Vivin et al. 2003 (Table 1; DOI note in References): nitrogenous compounds 2.48 (nitrate-based), phenolics 2.60, lipids 3.03, carbohydrates 1.17, organic acids 0.91, minerals 0 g glucose per g. Converted with typical elemental C fractions (polysaccharide 0.444 from the formula C6H10O5; protein about 0.53 and triacylglycerol about 0.76, both typical compositions assumed here rather than taken from a cited source), the carbon-basis yields are carbohydrate 0.444/(0.4 × 1.17) = **0.95**, protein 0.53/(0.4 × 2.48) = **0.53**, and lipid 0.76/(0.4 × 3.03) = **0.63**. Organ yields below are mass-weighted mixtures of these. The compositions used for mixtures are illustrative assumptions, stated each time.

**Measured versus model-assumed.** Every row in the "reported values" tables below is a measurement unless marked "derived" (computed here from measured composition or costs) or "model" (another model's parameter, or Grant's own documented value).

## Re-verification of the two EcoSIM adoptions

The EcoSIM review `models/ecosim/reference_bounds/bounds_literature_review_20260715.md` adopted `CNRSV` 0.01 to 0.04 and `DMRSV` 0.67 to 0.92.

| Citation as used by EcoSIM | Crossref check | What the record says | Does it support the adopted number? |
|---|---|---|---|
| Ai et al. 2017, `10.1007/s00344-017-9673-y` | valid: "Responses of Non-structural Carbohydrates and C:N:P Stoichiometry of *Bothriochloa ischaemum* to Nitrogen Addition on the Loess Plateau, China", *J. Plant Growth Regul.* 36:714-722, first author Ze-Min Ai | no abstract in Crossref or Semantic Scholar; the title says it measures nonstructural carbohydrates and organ C:N:P of one C4 grass under N addition | not traceable. It is not a measurement of a reserve-pool N:C, and the "C:N 25 to 100" range attributed to it could not be found in any text available to me |
| Craine et al. 2002, `10.1046/j.1365-2435.2002.00660.x` | valid: "Functional traits, productivity and effects on nitrogen cycling of 33 grassland species", *Funct. Ecol.* 16:563-574, first author J. M. Craine | the abstract reports traits of leaves, roots and whole plants and no storage-tissue N:C | not traceable. It supports the general point that low-N species build low-N tissues, not a reserve window |
| Chiariello et al. 1989, `10.1007/978-94-010-9013-1_15` | valid: "Growth, carbon allocation and cost of plant tissues", chapter in *Plant Physiological Ecology*, pp. 327-365, first author Nona R. Chiariello (Crossref dates the online edition 2000) | no abstract; a methods chapter on measuring tissue cost | consistent with "reserves are cheap to build" in principle, but no number could be traced to it. The 0.67 lower edge of EcoSIM's window is not supported by carbohydrate chemistry (section `DMRSV`) |

Conclusion: the three DOIs are real and correctly attributed, but none of them was read for the specific numbers, and the numbers cannot be found in what is accessible. `DMRSV` is re-derived below from compound costs. `CNRSV` remains provisional.

## Petiole and sheath stoichiometry

### `CNSHE`: petiole (grass leaf-sheath) N:C

**1. Meaning and definition.** N:C mass ratio of the petiole, or for grasses the leaf sheath, in gN gC-1 (record 15, position 2; read at `readq.f:180-182`; writer label "NC ratio in plant petiole (gN/gC)", `readq.f:522-523`). It is a **realized** ratio. Petiole N growth is `GROSHN = GROSHE*CNSHB` (`grosub.f:1775`) with no modulation by N status, unlike leaves (`grosub.f:1774`). After emergence `CNSHB = CNSHW` (`grosub.f:666-670`). `CNSHW = FWODB(0)*CNSTK + FWODB(1)*CNSHE` (`grosub.f:356`), but `FWODB(1)` is set to 1.0 in both branches (`grosub.f:337-347`). So at this commit the petiole ratio is `CNSHE` itself, with no wood weighting. Before emergence the root ratio is used instead (`grosub.f:671-677`). Shipped value 0.02 in all eight types.

**2. What the literature measures.** Petiole N concentration (% dry mass) together with petiole C concentration. N:C = N% / C%. [Niinemets 2007](https://doi.org/10.1093/aob/mcm107) measured laminas, mid-ribs and petioles of 122 species of contrasting leaf size and life form (Table 2, full text read). No grass-sheath N value with units was found among searchable abstracts.

**3. Reported values.**

| Value as reported | Units | Converted (gN gC-1) | Organ, species | Biome | Citation |
|---|---|---|---|---|---|
| petiole N 1.18 ± 0.08 (range 0.34 to 4.44); petiole C 40.05 ± 0.44 | % dry mass | 1.18/40.05 = **0.0295** (range 0.0085 to 0.111 at the mean C) | petioles, 89 petiolate species of 122 | cool temperate, Mediterranean, tropical | [Niinemets 2007](https://doi.org/10.1093/aob/mcm107) |
| mid-rib N 1.42, C 41.00 | % | 0.0346 | mid-ribs | same | same |
| lamina N 2.56, C 43.63 | % | 0.0587 | laminas | same | same |

The measured petiole-to-lamina N:C ratio is 0.0295/0.0587 = 0.50. The shipped needleleaf sample uses `CNSHE`/`CNLF` = 0.02/0.04 = 0.50, the same proportion. `CNLF` is a maximum, so the comparison is approximate.

**4. Derived window.** **0.015 to 0.05 gN gC-1, central 0.03.** The window spans the bulk of the cross-species distribution around the measured petiole mean of 0.0295 and excludes the extreme tails (0.0085 and 0.11). No cold-biome or arctic petiole or sheath data were found, so there is no separate cold window. The model value 0.02 is inside, at about two-thirds of the measured mean, which suits N-poor tundra shrubs.

### `CPSHE`: petiole P:C

**1. Meaning and definition.** P:C of petiole or sheath, gP gC-1 (record 16, position 2, `readq.f:183-185`). **Realized**: `GROSHP = GROSHE*CPSHB` (`grosub.f:1782`), with `CPSHW = CPSHE` for the same `FWODB(1)=1` reason (`grosub.f:357`). Shipped 0.002 in all types.

**2. What the literature measures.** Petiole P concentration. No measured petiole or sheath P value was found in searchable abstracts or accessible full texts. The window is therefore a **proxy**: measured petiole N:C divided by measured N:P mass ratios of comparable tissues.

**3. Reported values (proxy inputs).**

| Value as reported | Units | Converted | Tissue | Citation |
|---|---|---|---|---|
| twig N:P 10.16 (twig N 9.33, P 1.12) | mass ratio; mg g-1 | 0.0295/10.16 = **0.0029** | twigs, 536 woody species | [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049) (abstract) |
| bark N 3.88, P 0.20 (geometric means), N:P 19.38 | mg g-1 | 0.0295/19.38 = **0.0015** | bark, 335 tree species | [Gong 2024](https://doi.org/10.1016/j.scitotenv.2023.168327) (abstract) |
| leaf N 18.9, P 1.2 (global); herbaceous 21.72, 1.64 | mg g-1 | N:P 15.75 gives 0.0019; herbaceous 13.24 gives 0.0022 | leaves | [Tian 2018](https://doi.org/10.1093/nsr/nwx142) (abstract) |

**4. Derived window.** **Keep provisional; working window 0.0015 to 0.004 gP gC-1, central 0.0025.** The model value 0.002 is inside. The upper edge allows for petioles nearer the lamina in P. The window rests on an assumed petiole N:P between 8 and 20; it should be replaced when a measured petiole or sheath P value is found (TRY, the global plant trait database of [Kattge 2011](https://doi.org/10.1111/j.1365-2486.2011.02451.x), may hold petiole P records).

## Stalk P

### `CPSTK`: stalk (stem) P:C

**1. Meaning and definition.** P:C of the stalk, gP gC-1 (record 16, position 3). **Realized**: stalk P growth `GROSTP = GROSTK*CPSTK` (`grosub.f:1783`). It also sets the P:C of the woody part of roots through `CPRTW = FWODR(0)*CPSTK + FWODR(1)*CPRT` (`grosub.f:359`), where `FWODR(0)` is non-zero only for woody types (`grosub.f:337-349`). It sets the P of the initial standing dead `WTSTDP = WTSTDX*CPSTK*CFOPP` (`startq.f:606-607`). The stalk is the whole stem: sapwood and heartwood both grow at this ratio. Shipped 0.0004 for the deciduous and evergreen shrubs, black spruce and the needleleaf sample; 0.001 for the graminoid, moss, lichen and the grass sample.

**2. What the literature measures.** Stem, twig, wood and bark P concentrations, converted with stem C 0.479 ([Ma 2018](https://doi.org/10.5194/bg-15-693-2018)). Twigs (current or young stems with bark) are richer than mature wood, and bark is richer than wood. A woody ecosys stalk accumulates mostly old wood, so its lifetime-average P:C lies toward the wood and bark end. No arctic shrub stem P value was found in accessible text. The Iturrate-Garcia et al. 2020 Siberian shrub study measured stem density, not stem nutrients.

**3. Reported values.**

| Value as reported | Units | Converted (gP gC-1) | Tissue | Biome | Citation |
|---|---|---|---|---|---|
| twig P 1.12 (global mean) | mg g-1 | 1.12/1000/0.479 = **0.00234** | twigs, 536 woody species, 2038 observations | global, all biomes | [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049) (abstract) |
| bark P 0.20 (geometric mean) | mg g-1 | 0.20/1000/0.479 = **0.00042** (stem C fraction assumed for bark) | bark, 335 tree species, 557 sites | global | [Gong 2024](https://doi.org/10.1016/j.scitotenv.2023.168327) (abstract) |
| twig N 9.33 | mg g-1 | N:C 0.0195 (context for `CNSTK`, already reviewed for EcoSIM) | twigs | global | [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049) |

**4. Derived window.** **Woody stalks (shrubs, spruce, needleleaf): 0.0002 to 0.0025 gP gC-1, central 0.0006.** The window runs from below bark (wood is poorer) to the global twig mean. **Non-woody stalks (graminoid culm, moss and lichen "stalk"): 0.0005 to 0.003, central 0.0015.** This is anchored on twig P as the young-tissue proxy, since no herbaceous stem P value with units was found. Both model values (0.0004 woody, 0.001 non-woody) are inside. No cold-biome window: Tian 2018 report higher leaf P at high latitude, which, if it carries over to stems, favors the upper half of each window for tundra.

## Grain (seed) stoichiometry

### `CNGR`: grain N:C

**1. Meaning and definition.** The **maximum** grain N:C, gN gC-1 (record 15, position 7; code comment "maximum N:C ... ratios in grain from PFT file", `grosub.f:3500-3502`). During grain fill, N moves from the stalk reserve to the grain at `XLOCN <= (WTGRB+XLOCC)*CNGR - WTGRBN` (`grosub.f:3537-3539`). So grain N never exceeds `CNGR` × grain C. Grain C filling stops when grain N falls below `ZPGRM*CNGR` with `ZPGRM = 0.75` (`grosub.f:101`, `grosub.f:3507-3512`). **So realized grain N:C lies between 0.75 and 1.0 of `CNGR`.** `CNGR` also sets the N:C of the initial seed reserve `WTRVN = CNGR*WTRVC` and of the first leaf, root and nonstructural pools at planting and reseeding (`startq.f:761-785`). It does **not** set the N demand of grain-directed growth, which uses `CNRSV` (`grosub.f:692`, `grosub.f:1780`). Shipped 0.04 in all types except black spruce (0.02).

**2. What the literature measures.** Seed N concentration (mg g-1 dry mass). Converted with the reproductive-organ C fraction 0.450 ([Ma 2018](https://doi.org/10.5194/bg-15-693-2018)): N:C = N/1000/0.450. Because `CNGR` is a maximum, a measured seed N:C maps to the window [measured, measured/0.75].

**3. Reported values.**

| Value as reported | Units | Converted (gN gC-1) | Implied `CNGR` | Plants | Biome | Citation |
|---|---|---|---|---|---|---|
| seed N 28.95 ± 0.32 (arithmetic mean) | mg g-1 | 28.95/1000/0.450 = **0.0643** | 0.064 to 0.086 | 1652 samples, 446 species, 51 families, 236 sites | typical steppe, desert steppe, alpine meadow; alpine meadow had the highest seed N and P | [Hu 2026](https://doi.org/10.1016/j.pld.2026.03.006) (abstract only) |
| N addition raised seed N by 16.9% | relative | context: seed N responds to site N supply | | alpine meadow community | Qinghai-Tibetan alpine meadow | [Li 2025](https://doi.org/10.1111/1365-2435.70087) (abstract) |
| shipped 0.04 | gN gC-1 | realized 0.030 to 0.040, i.e. seeds at 1.35% to 1.8% N | | ecosys types | | model |
| shipped 0.02 (black spruce) | gN gC-1 | realized 0.015 to 0.020, i.e. 0.68% to 0.9% N | | black spruce sample | | model |

**4. Derived window.** **0.04 to 0.09 gN gC-1, central 0.07.** The upper part (0.064 to 0.086) is the direct mapping of the 446-species mean through the 0.75 floor. The lower edge is widened to 0.04 because only one multi-species dataset was found and its spread is not in the abstract. Cold-biome note: alpine meadow seeds were the N-richest grassland type in Hu 2026, which favors 0.065 to 0.09 for arctic graminoids and forbs. The model value 0.04 sits at the low edge. Black spruce 0.02 sits below; no conifer seed N data were found to test it.

### `CPGR`: grain P:C

**1. Meaning and definition.** The **maximum** grain P:C, gP gC-1 (record 16, position 7). The same mechanics as `CNGR` apply: `XLOCP` is capped by `CPGR` (`grosub.f:3540-3542`), fill stops below `ZPGRM*CPGR` (`grosub.f:3507-3509`), and it sets the initial seed P (`startq.f:762`, `startq.f:770-785`). Realized grain P:C lies between 0.75 and 1.0 of `CPGR`. Shipped 0.004; black spruce 0.002.

**2. What the literature measures.** Seed P concentration, converted with C 0.450.

**3. Reported values.**

| Value as reported | Units | Converted (gP gC-1) | Implied `CPGR` | Citation |
|---|---|---|---|---|
| seed P 4.26 ± 0.05; seed N:P 7.24 | mg g-1 | 4.26/1000/0.450 = **0.00947** | 0.0095 to 0.0126 | [Hu 2026](https://doi.org/10.1016/j.pld.2026.03.006) (abstract only) |
| shipped 0.004 | gP gC-1 | realized 0.003 to 0.004, i.e. seeds at 1.35 to 1.8 mg P g-1 | | model |
| shipped 0.002 (black spruce) | gP gC-1 | realized 0.0015 to 0.002 | | model |

**4. Derived window.** **0.005 to 0.013 gP gC-1, central 0.011.** The direct mapping is 0.0095 to 0.0126; the lower edge is widened for the same thin-evidence reason as `CNGR`. **Both shipped values are below the window.** The shipped N:P of grain (0.04/0.004 = 10 by mass) is above the measured seed N:P of about 7. That suggests the ecosys grain is relatively P-poor, not only N-poor.

## Nodule and canopy symbiont stoichiometry

### `CNND`: nodule bacteria N:C

**1. Meaning and definition.** N:C of the symbiotic bacteria, in root nodules (`INTYP` 1 to 3) or in the canopy (cyanobacteria, `INTYP` 4 to 6; lichens). The code calls the pool "bacterial C, N, P mass" (`grosub.f:4378`, `grosub.f:6225`). Grant's documentation calls it the "maximum nodule structural N concentration", 0.1 g N g C-1 (Appendix F, [F3] and [F12]). It is a **maximum, or target**, ratio:
- N2-fixation demand is the respiration needed to raise bacterial N to `WTNDL*CNND` (`RGN2P`, `grosub.f:6345-6346` for roots, `grosub.f:4483` for the canopy).
- N taken up with growth is capped at `GRNDG*CNND` (`grosub.f:6407-6408`, `grosub.f:4545-4546`).
- Activity is scaled by `FCNPF = min(1, sqrt(N/(C*CNND)), sqrt(P/(C*CPND)))` (`grosub.f:6279-6281`, `grosub.f:4426-4428`).
- The inoculum enters at exactly `CNND` (`grosub.f:6240`, `grosub.f:4387`).

So realized bacterial N:C is at or below `CNND`, and a higher `CNND` means more fixation demand. Shipped 0.10; lichen 0.125.

**2. What the literature measures.** Elemental composition of bacterial biomass (molar C:N:P), converted to mass ratios. No validated measurement of bacteroid or cyanobiont composition inside a nodule or lichen thallus was found, so free-living heterotrophic bacteria are the analog. That is a stated limitation: cyanobacteria and bacteroids store carbon (glycogen, poly-β-hydroxybutyrate), which raises their C:N.

**3. Reported values.** All are measured, from the abstracts.

| Value as reported (molar) | Converted mass N:C | Converted mass P:C | Organisms, conditions | Citation |
|---|---|---|---|---|
| C:N 4.9, C:P 77 | 1.166/4.9 = **0.238** | 2.579/77 = **0.0335** | 13 marine Proteobacteria strains, common garden | [Zimmerman 2014](https://doi.org/10.1111/1462-2920.12329) |
| C:N:P 70:13:1 and 73:14:1 (fast growth) | 0.217 and 0.224 | 0.0368 and 0.0353 | two aquatic strains, chemostats | [Godwin 2017](https://doi.org/10.1002/ecy.1705) |
| C:N:P about 45:9:1 | 0.233 | 0.0573 | marine bacterial assemblages | [Goldman 1987](https://doi.org/10.4319/lo.1987.32.6.1239) |
| C:N:P 102:12:1 (more than 120 lakes) | 0.137 | 0.0253 | freshwater communities | [Cotner 2010](https://doi.org/10.3389/fmicb.2010.00132) |
| C:N:P 875:179:1 (P-limited isolates) | 0.239 | 0.0029 | freshwater isolates | same |
| C:N 5.5, C:P 44.4 | 0.212 | 0.0581 | newly produced bacteria, oligotrophic lake | [Chrzanowski 1996](https://doi.org/10.3354/ame011119) |
| documentation 0.1 | 0.10 | 0.01 | ecosys Appendix F | model |

**4. Derived window.** **0.12 to 0.25 gN gC-1, central 0.21.** Measured bacterial N:C clusters at 0.21 to 0.24. The lower edge is widened to 0.12 to include the N-poorer lake communities (0.137) and carbon-storing symbionts. **The shipped 0.10 is below the window; the lichen value 0.125 is just inside.** Because `CNND` sets fixation demand, the low shipped value caps symbiotic fixation per unit bacterial C below what bacterial composition suggests. This is a candidate for sensitivity testing in the shrub type that carries root-nodule fixation in the Kougarok work. No cold-biome window.

### `CPND`: nodule bacteria P:C

**1. Meaning and definition.** P:C of the same bacteria, gP gC-1. It is a **maximum**: P uptake with growth is capped at `GRNDG*CPND` (`grosub.f:6409-6410`, `grosub.f:4547-4548`), and it enters `FCNPF` and the inoculum as for N (documentation: "maximum nodule structural P concentration", 0.01). Shipped 0.01; lichen 0.0125.

**2. and 3.** Same sources and conversions as `CNND` (table above, mass P:C column): 0.003 (P-limited isolates) to 0.058, with P-replete fast growth at 0.034 to 0.037.

**4. Derived window.** **0.01 to 0.06 gP gC-1, central 0.035.** A maximum should reflect P-sufficient composition, which is 0.025 to 0.058. The lower edge is widened to 0.01 to allow P-poor lake communities and P-limited growth. **Shipped 0.01 and 0.0125 sit at the low edge.** The shipped bacterial N:P (0.1/0.01 = 10 by mass, about 22 molar) matches measured bacterial N:P near 17 molar, so N and P are both low by a similar factor relative to carbon. That is consistent with the bacteria carrying extra carbon.

## Stalk reserve stoichiometry

### `CNRSV`: N:C of stalk reserves

**1. Meaning and definition.** N:C of newly formed stalk reserve, gN gC-1 (record 15, position 4). It is **realized at the moment of growth**:
- Reserve growth N: `GRORSN = GRORSV*CNRSV` (`grosub.f:1777`).
- Grain-partition growth, which also lands in the reserve (`grosub.f:3565`), carries N at `CNRSV`, not `CNGR`: `GROGRN = GROGR*CNRSV` (`grosub.f:1780`). It also enters the shoot N demand per unit growth (`grosub.f:689`, `grosub.f:692`).
- The reserve pool's N then changes by remobilization (`grosub.f:2835`, `grosub.f:2965`), exchange with nonstructural pools (`grosub.f:4221`, `grosub.f:4292`, `grosub.f:4323`, `grosub.f:6656`) and translocation to grain (`grosub.f:3565`).

So `CNRSV` is the composition of the increment, not a cap on the pool. Shipped 0.02.

**2. What the literature measures.** N concentration of perennating storage tissue (rhizomes, stem bases, bark and wood parenchyma in dormancy) together with its C fraction. Storage tissue holds both nonstructural carbohydrate and storage N: [Bollmark 1999](https://doi.org/10.1139/x98-183) found that all perennial organs of *Salix viminalis* stored N and that N reserves rose with N supply. [Kurita 2017](https://doi.org/10.1093/pcp/pcx106) found that poplar twigs store P over winter as phytate. The review of storage by [Chapin 1990](https://doi.org/10.1146/annurev.es.21.110190.002231) is the standard reference but has no abstract to extract from. No accessible source gave storage-organ N in mg g-1 with a C fraction: the Coyne and Bradford 1987 bluestem stem-base data and Chapin et al. 1986 *Eriophorum* data could not be retrieved (HTTP 403 and no abstract).

**3. Reported values.** None with units. EcoSIM's 0.01 to 0.04 is not traceable to its two citations (re-verification section).

**4. Derived window.** **Keep provisional.** Working window 0.01 to 0.04 gN gC-1 (EcoSIM's, now explicitly an inference), central 0.02. The shipped 0.02 is inside. Rationale for the inference: an NSC-dominated pool with some storage protein should sit between woody stalk N:C (`CNSTK` 0.004 in the woody types) and leaf N:C. Next step: TRY records for rhizome and stem-base N, or the Chapin et al. 1986 *Eriophorum vaginatum* fractions paper (`10.2307/2260357`, found in Crossref, not read).

### `CPRSV`: P:C of stalk reserves

**1. Meaning and definition.** P:C of new reserve and grain-partition increments (`grosub.f:1784`, `grosub.f:1787`, `grosub.f:695`, `grosub.f:698`). Realized at growth; the pool drifts as for N. Shipped 0.002.

**2. and 3.** No measured storage-tissue P with units was found. Qualitative support only ([Kurita 2017](https://doi.org/10.1093/pcp/pcx106), phytate as the winter P store in twigs).

**4. Derived window.** **Keep provisional.** Working window 0.001 to 0.004 gP gC-1, central 0.002. This is the `CNRSV` window divided by a storage-tissue N:P of about 10 by mass, the twig value of [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049). The shipped 0.002 is inside.

## Organ growth yields

### `DMSHE`: petiole growth yield

**1. Meaning and definition.** g petiole C formed per g nonstructural C consumed (record 14, position 2; writer label "petiole dry matter C production vs nonstructural C consumption (g g-1)"). It is a **realized** conversion: `GROSHE = PART(2)*CGROS*DMSHB` (`grosub.f:1767`) with `DMSHB = DMSHE` after emergence (`grosub.f:665-666`). It enters the branch growth respiration as `1-DMSHT` (`grosub.f:679-682`). Shipped 0.76 in all types. Grant's documentation gives Yg = 0.24 for "root and other non-foliar" organs (Waring and Running 1998), i.e. a yield of 0.76.

**2. What the literature measures.** Tissue construction cost (g glucose g-1 dry mass), converted with Yg = C fraction/(0.4 × CC). No petiole-specific CC was found. Stems and other non-foliar support tissue are the analog.

**3. Reported values.**

| Value as reported | Units | Converted Yg (gC gC-1) | Tissue | Kind | Citation |
|---|---|---|---|---|---|
| fine-root CC 1.64 ± 0.13 (shrubs and herbs, fertile 1.58 and 1.41; infertile 1.80 and 1.57) | g glucose g-1 | 0.456/(0.4 × 1.64) = **0.70** (range 0.63 at 1.80 to 0.81 at 1.41) | fine roots, 23 woody species and two grasslands | measured | [Martínez 2002](https://doi.org/10.1046/j.1365-3040.2002.00848.x) |
| leaf CC 1.46 (ambient CO2) and 1.41 (elevated CO2), yellow-poplar | g glucose g-1 | 0.469/(0.4 × 1.46) = **0.80**; 0.83 | leaves (context, upper reference) | measured | [Wullschleger 1997](https://doi.org/10.1006/anbo.1997.0434) |
| main stem C 426, N 15.1, ash 61 mg g-1 (young, day 132) | mg g-1 | Vertregt equation: CC 1.305 gives Yg **0.82** (0.86 without the 5.3% translocation term) | grapevine stems | derived from measured composition | Vivin et al. 2003 Table 3, with [Vertregt 1987](https://doi.org/10.1016/s0022-5193(87)80034-6) |
| main stem C 478, N 3.7, ash 46 (lignified, day 249) | mg g-1 | CC 1.520 gives Yg **0.79** (0.83 without translocation) | grapevine stems | derived | same |
| trunk C 477, N 2.4, ash 12 | mg g-1 | CC 1.478 gives Yg **0.81** (0.85) | grapevine trunk wood | derived | same |
| structural carbohydrate cost 1.17; nitrogenous compounds 2.48 | g glucose g-1 | carbohydrate 0.95; protein 0.53 (end members) | compound classes | literature costs | [Poorter 1997](https://doi.org/10.1016/b978-012083490-7/50003-7), via Vivin 2003 Table 1 |
| Yg 0.24 for non-foliar organs | g C g C-1 respired | 0.76 | ecosys documentation (Waring and Running 1998) | model | Grant, ecosys documentation |

The Vertregt and Penning de Vries equation, as given by Vivin 2003 (their Eq. 3), is CC = (5.39 C + 0.80 ash + 5.64 fN N − 1.191)(1 + rT). Here fN = 1 for stems (all N assimilated heterotrophically from nitrate) and rT = 0.053 (translocation). Worked example for the lignified stem: 5.39 × 0.478 + 0.80 × 0.046 + 5.64 × 0.0037 − 1.191 = 1.443; × 1.053 = 1.520; Yg = 0.478/(0.4 × 1.520) = 0.786.

**4. Derived window.** **0.70 to 0.85 gC gC-1, central 0.78.** The lower edge is the mean root and infertile-site cost. The upper edge is non-lignified stem tissue without the nitrate and translocation costs that ecosys does not charge here. The shipped 0.76 is inside and equals Grant's documented non-foliar value. No cold-biome data; the infertile-habitat roots (CC 1.80, Yg 0.63) suggest tundra tissues rich in phenolics sit toward the lower half.

### `DMRSV`: stalk-reserve growth yield (re-verified)

**1. Meaning and definition.** g reserve C formed per g nonstructural C consumed (record 14, position 4). **Realized**: `GRORSV = PART(4)*CGROS*DMRSV` (`grosub.f:1769`), in the branch growth-respiration sum (`grosub.f:680`). For perennials with deciduous or seasonal phenology, half of the leaf and petiole partition is diverted to stalk and reserve at the end of the season (`grosub.f:616-621`), so this yield applies to a large share of late-season growth. Shipped 0.88.

**2. What the literature measures.** The construction cost of storage compounds. The ecosys reserve is nonstructural carbohydrate (starch, fructan, sugar) plus N at `CNRSV`. Its yield is a carbohydrate-protein mixture, computed from the compound costs of [Poorter 1997](https://doi.org/10.1016/b978-012083490-7/50003-7). The underlying biochemistry is [Penning de Vries 1974](https://doi.org/10.1016/0022-5193(74)90119-2) (Crossref-valid, not read).

**3. Reported and derived values.**

| Composition | Cost (g glucose g-1) | C fraction | Yg (gC gC-1) | Kind |
|---|---|---|---|---|
| pure carbohydrate | 1.17 | 0.444 | **0.95** | literature cost, derived yield |
| reserve at N:C 0.02 (protein 5.6% of mass = 6.25 × 0.02 × 0.444) | 0.944 × 1.17 + 0.056 × 2.48 = 1.243 | 0.449 | **0.90** | derived |
| reserve at N:C 0.04 (protein 11.1%) | 1.315 | 0.454 | **0.86** | derived |
| EcoSIM adopted 0.67 to 0.92 | | | | another model's bound; lower edge untraced |

The protein cost of 2.48 assumes nitrate as the N source. Storage protein built from remobilized amino-N costs less, so these yields are slightly conservative.

**4. Derived window.** **0.85 to 0.95 gC gC-1, central 0.90.** The window runs from an N-rich reserve to pure carbohydrate. The shipped 0.88 is inside. **This replaces EcoSIM's 0.67 to 0.92**: the 0.67 lower edge corresponds to a lignified structural tissue, not to an NSC reserve, and none of the three EcoSIM citations states it.

### `DMGR`: grain growth yield

**1. Meaning and definition.** g grain C formed per g nonstructural C consumed (record 14, position 7). **Realized**: `GROGR = PART(7)*CGROS*DMGR` (`grosub.f:1772`), in the growth-respiration sum (`grosub.f:681`). The product is added to the **stalk reserve** (`grosub.f:3565`) and later moved to the grain by `XLOCC` with no further respiration (`grosub.f:3563-3568`). So the whole construction cost of a seed in ecosys is paid at `DMGR`, or at `DMRSV` for carbon that reached the reserve through `PART(4)`. Neither depends on seed composition. Shipped 0.88 in all types, including black spruce.

**2. What the literature measures.** Seed construction cost, which depends on seed composition. [Sinclair 1975](https://doi.org/10.1126/science.189.4202.565) grouped 24 crops into four groups by seed biochemical composition (abstract; the per-group glucose requirements were not accessible). The yields below are computed from compound costs for illustrative compositions.

**3. Derived values.**

| Illustrative seed composition (mass fractions) | Cost (g glucose g-1) | C fraction | Yg |
|---|---|---|---|
| starchy grain: carbohydrate 0.82, protein 0.12, lipid 0.03, minerals 0.03 | 1.348 | 0.450 | **0.84** |
| grassland-herb seed at the Hu 2026 mean N (2.9% N gives protein 0.181), lipid 0.05, minerals 0.05, carbohydrate 0.719 | 1.442 | 0.453 (matches Ma 2018 reproductive 0.450) | **0.79** |
| lipid- and protein-rich seed (conifer-like): lipid 0.35, protein 0.30, carbohydrate 0.30, minerals 0.05 | 2.156 | 0.558 | **0.65** |
| pure carbohydrate limit | 1.17 | 0.444 | 0.95 |

**4. Derived window.** **0.62 to 0.90 gC gC-1, central 0.80.** The window runs from lipid-rich to starchy seeds; the upper edge allows for N supplied as remobilized amino-N rather than nitrate. The shipped 0.88 is inside, at the starchy-seed end. It is plausible for graminoids and high for black spruce and for shrubs with oily seeds; a per-type value near 0.65 for spruce would match a lipid-rich composition. Seed compositions of the Kougarok species were not found, so the per-type split is a hypothesis.

### `DMND`: nodule bacteria growth yield

**1. Meaning and definition.** g bacterial C formed per g nonstructural C used in bacterial growth (record 14, position 9). **Realized**: `GRNDG = CGNDL*DMND`, with growth respiration `CGNDL*(1-DMND)` (`grosub.f:6403-6406` for roots, `grosub.f:4541-4544` for the canopy). Maintenance respiration (`RMNDL`) and the respiration for N2 fixation (`RGN2F`, from `EN2F` = 0.20 g N per g C, `grosub.f:128`) are accounted separately. So `DMND` is a growth yield in the strict sense, excluding maintenance and the cost of fixation. Shipped 0.72. Grant's documentation gives Yn' = 0.67 (Appendix F, [F15], [F16]).

**2. What the literature measures.** Bacterial growth efficiency, BGE = production/(production + respiration). BGE includes maintenance, so it is a lower bound on a strict growth yield. During exponential growth, the gross growth efficiency (GGE) is close to the strict yield.

**3. Reported values.**

| Value as reported | Units | Converted | Conditions | Kind | Citation |
|---|---|---|---|---|---|
| BGE from below 0.05 to 0.6; plateaus near 0.5 in the most eutrophic systems | g C g C-1 | 0.5 to 0.6 is the resource-replete ceiling | natural plankton, 30-year compilation | measured | [del Giorgio 1998](https://doi.org/10.1146/annurev.ecolsys.29.1.503) |
| GGE about 0.40 to 0.50 when substrate C:N > 6; up to 0.94 at substrate C:N 1.5 (amino acids) | fraction | 0.40 to 0.50 for carbohydrate-like substrate with mineral N | marine assemblages, exponential growth | measured | [Goldman 1987](https://doi.org/10.4319/lo.1987.32.6.1239) |
| CUE (carbon-use efficiency) falls with warming and nutrient limitation | concept | direction only | synthesis | review | [Manzoni 2012](https://doi.org/10.1111/j.1469-8137.2012.04225.x) |
| Yn' 0.67 | g C g C-1 | 0.67 | ecosys Appendix F | model | Grant, ecosys documentation |

**4. Derived window.** **0.40 to 0.70 gC gC-1, central 0.55.** The literature window for heterotrophs growing on carbohydrate-like substrate is 0.40 to 0.60. The upper edge is widened to 0.70 because the ecosys yield excludes the maintenance respiration that measured BGE contains. **The shipped 0.72 is slightly above; Grant's documented 0.67 is inside.** This is weakly constrained: no measurement of bacteroid or cyanobiont growth yield in planta was found. Cold-biome note: Manzoni 2012 expect lower CUE under nutrient limitation, which points toward the lower half for tundra.

## Seed size

### `GRMX`: maximum seed size per seed site

**1. Meaning and definition.** Maximum individual seed size, in g (record 8, position 3; `readq.f:124`, `readq.f:132`; writer "(g)", `readq.f:424-425`). Each branch's individual seed size grows toward it after anthesis, `GRWTB <= GRMX` (`grosub.f:3463-3466`). Grain fill stops when total grain C `WTGRB` reaches `GRWTB*GRNOB` (`grosub.f:3483-3485`). `WTGRB` is a C mass, so **`GRMX` is effectively g C per seed**. It is a **maximum**. The number of seed sites is `STMX` × pre-anthesis stalk growth (`grosub.f:3391-3396`), and set seeds are at most `SDMX` × that (`grosub.f:3414-3446`). So **the grain sink per g of pre-anthesis stalk C is the product `STMX`·`SDMX`·`GRMX`**, and `GRMX` is a seed trait only if `STMX` and `SDMX` count real seeds. For the shipped samples the product is nearly constant: needleleaf 1 × 1 × 0.10 = 0.10, grass 5 × 5 × 0.005 = 0.125, black spruce 0.1 × 0.1 × 10 = 0.10 g grain C per g stalk C. Black spruce's 10 g per "seed" with 0.01 sites per g stalk C is a lumped reproductive unit, not a spruce seed. The same holds for the shrubs' 0.1 g C per seed.

**2. What the literature measures.** Seed dry mass (mg per seed), times a seed C fraction of about 0.45 ([Ma 2018](https://doi.org/10.5194/bg-15-693-2018)). Global syntheses establish the scale, not per-species values: [Moles 2007](https://doi.org/10.1111/j.1466-8238.2006.00259.x) found a 320-fold decline in geometric mean seed mass from the equator to 60° latitude (11,481 species-by-site records), driven by growth form and vegetation type. [Moles 2005](https://doi.org/10.1126/science.1104863) found that seed mass divergences track growth-form divergences, with the largest single contribution from the angiosperm-gymnosperm split. No arctic species seed mass with units was retrievable through the search tools. The Seed Information Database (Society for Ecological Restoration, `ser-sid.org`) is a JavaScript application whose backend I did not query, and TRY ([Kattge 2011](https://doi.org/10.1111/j.1365-2486.2011.02451.x), trait "seed dry mass") requires a data request.

**3. Reported values.** None species-specific for the Kougarok types; shipped values are 0.1 (shrubs, needleleaf), 0.005 (graminoid), 0.001 (lichen, moss), 10 (black spruce).

**4. Derived window.** **Keep provisional for all types.** For shrubs and spruce, `GRMX` cannot be mapped to seed mass without also re-expressing `STMX` and `SDMX` as real seed counts; calibrate the product `STMX`·`SDMX`·`GRMX` against reproductive allocation instead. For the graminoid (0.005 g C, about 11 mg dry mass per seed), a mapping to measured sedge and grass seed mass is legitimate once values are obtained: request TRY "seed dry mass" for *Eriophorum vaginatum*, *Carex bigelowii* and *Carex aquatilis*. For mosses and lichens there is no seed; 0.001 g C is a propagule convention.

### `GRDM`: seed size at planting

**1. Meaning and definition.** "Seed C mass (g) from PFT file" (code comment, `startq.f:302`; writer "(gC)", `readq.f:426-427`). It is an **initial state**, used four ways:
- The initial seasonal storage reserve: `WTRVX = WTRVC = GRDM*PP` (`startq.f:759-760`), where `PP` is the plant population of the cell, the planting density `PPX` (plants m-2) times cell area (`startq.f:373`). It carries N and P at `CNGR` and `CPGR` (`startq.f:761-762`). This is the whole initial plant carbon: all other organ pools start at zero.
- The seed geometry: volume `SDVL = GRDM*5.0E-06` m3, i.e. 0.2 g C cm-3, plus a length and an area (`startq.f:304-306`). These are added to the primary root in the seeding layer during germination (`grosub.f:6198-6215`).
- **A perennial dies when its storage reserve `WTRVC` is exhausted** (`grosub.f:6216-6219`).
- A dead perennial reseeds the next day from the same file values (wiki `09b_plant_growth_nutrients_roots_and_turnover/mortality_disturbance_and_seed.md`).

Shipped values: shrubs and black spruce 10, needleleaf sample 1, graminoid 0.005, lichen and moss 0.001.

**2. Is it a real seed mass?** For the annual and herbaceous convention it can be. For the woody perennials it is not. At 10 g C the modeled seed has a volume of 50 cm3 and a diameter of about 4.7 cm (from `startq.f:305`: 2 × (0.75 × 5.0E-05/3.1416)^0.33 = 0.047 m); the graminoid's 0.005 g gives about 3.9 mm and the moss and lichen 0.001 g about 2.3 mm. The EcoSIM Kougarok case, whose plant files carry the same `GRDM` values (Mekonnen et al.'s Kougarok files), measured the consequence: initial plant carbon `PPI × GRDM` was 10 gC m-2 for the shrubs (1 plant m-2 × 10), 0.5 for the graminoid (100 × 0.005) and 0.1 for lichen and moss (100 × 0.001), and that ordering reproduced the early leaf-area response (`use_cases/EcoSIM_Kougarok/memory/logs/20260912a_spinup_and_forcing_to_the_scoring_window.md`, the initial-carbon table). So for perennials `GRDM` is **planting-stock carbon per plant**, and it matters most at establishment and after any die-back.

**3. Reported values.** No seed mass is mapped, for the reasons above; see `GRMX` for the global seed-mass context ([Moles 2007](https://doi.org/10.1111/j.1466-8238.2006.00259.x)).

**4. Derived window.** **Keep provisional.** For the woody perennials, calibrate `GRDM` jointly with planting density against an observed initial biomass or a spin-up target (plant C per m2 at the start of the run), not against seed mass. For the graminoid, the same TRY request as `GRMX` would let 0.005 g be tested as a seed mass, though as a planting-stock value it also sets the graminoid's tiny initial carbon (0.5 gC m-2), which the EcoSIM case flagged as an establishment handicap. For moss and lichen, keep as a propagule convention.

## Gaps and requests

1. Petiole and grass-sheath P, and arctic petiole or sheath N: TRY request (petiole N and P, leaf sheath N and P) for the Kougarok species.
2. Storage-organ N and P (rhizomes, stem bases, overwintering stems) with C fraction, to replace the provisional `CNRSV`/`CPRSV`: Chapin et al. 1986, *J. Ecol.* 74:167 (`10.2307/2260357`, in Crossref, not read); Coyne and Bradford 1987 (`10.2307/3898737`, open copy blocked).
3. Seed mass of *Eriophorum vaginatum*, *Carex* spp., *Betula nana*, *Salix pulchra*, *Rhododendron tomentosum* and *Vaccinium vitis-idaea*, and black spruce: TRY trait "seed dry mass", or the Seed Information Database by direct download.
4. Bacteroid and cyanobiont C:N:P in planta, and in-planta bacteroid growth yield: none found; bounds for `CNND`, `CPND` and `DMND` rest on free-living bacteria.
5. Seed N, P and lipid composition of conifer and ericaceous-shrub seeds, to set per-type `CNGR`, `CPGR` and `DMGR`.

## References

All DOIs below were checked with Crossref (`get_crossref_paper_by_doi`): title, first author and year match the citation as used. "Abstract only" marks values taken from an abstract.

- Amthor, J. S. (2000). The McCree–de Wit–Penning de Vries–Thornley respiration paradigms: 30 years later. *Annals of Botany* 86:1-20. [Amthor 2000](https://doi.org/10.1006/anbo.2000.1175) (cited in the EcoSIM review; context only here)
- Ai, Z.-M., Xue, S., Wang, G.-L., Liu, G.-B. (2017). Responses of non-structural carbohydrates and C:N:P stoichiometry of *Bothriochloa ischaemum* to nitrogen addition on the Loess Plateau, China. *J. Plant Growth Regul.* 36:714-722. [Ai 2017](https://doi.org/10.1007/s00344-017-9673-y) (re-verified; no numbers traceable)
- Bollmark, L., Sennerby-Forsse, L., Ericsson, T. (1999). Seasonal dynamics and effects of nitrogen supply rate on nitrogen and carbohydrate reserves in cutting-derived *Salix viminalis* plants. *Can. J. For. Res.* 29:85-94. [Bollmark 1999](https://doi.org/10.1139/x98-183) (abstract only)
- Chapin, F. S., Schulze, E.-D., Mooney, H. A. (1990). The ecology and economics of storage in plants. *Annu. Rev. Ecol. Syst.* 21:423-447. [Chapin 1990](https://doi.org/10.1146/annurev.es.21.110190.002231) (not read)
- Chiariello, N. R., Mooney, H. A., Williams, K. (1989; online 2000). Growth, carbon allocation and cost of plant tissues. In *Plant Physiological Ecology*, pp. 327-365. [Chiariello 1989](https://doi.org/10.1007/978-94-010-9013-1_15) (re-verified; no numbers traceable)
- Chrzanowski, T. H., Kyle, M., Elser, J. J., Sterner, R. W. (1996). Element ratios and growth dynamics of bacteria in an oligotrophic Canadian shield lake. *Aquat. Microb. Ecol.* 11:119-125. [Chrzanowski 1996](https://doi.org/10.3354/ame011119) (abstract only)
- Cotner, J. B., Hall, E. K., Scott, J. T., Heldal, M. (2010). Freshwater bacteria are stoichiometrically flexible with a nutrient composition similar to seston. *Front. Microbiol.* 1. [Cotner 2010](https://doi.org/10.3389/fmicb.2010.00132) (abstract only)
- Craine, J. M., Tilman, D., Wedin, D., Reich, P., Tjoelker, M., Knops, J. (2002). Functional traits, productivity and effects on nitrogen cycling of 33 grassland species. *Funct. Ecol.* 16:563-574. [Craine 2002](https://doi.org/10.1046/j.1365-2435.2002.00660.x) (re-verified; no reserve numbers)
- del Giorgio, P. A., Cole, J. J. (1998). Bacterial growth efficiency in natural aquatic systems. *Annu. Rev. Ecol. Syst.* 29:503-541. [del Giorgio 1998](https://doi.org/10.1146/annurev.ecolsys.29.1.503) (abstract only)
- Godwin, C. M., Whitaker, E. A., Cotner, J. B. (2017). Growth rate and resource imbalance interactively control biomass stoichiometry and elemental quotas of aquatic bacteria. *Ecology* 98:820-829. [Godwin 2017](https://doi.org/10.1002/ecy.1705) (abstract only)
- Goldman, J. C., Caron, D. A., Dennett, M. R. (1987). Regulation of gross growth efficiency and ammonium regeneration in bacteria by substrate C:N ratio. *Limnol. Oceanogr.* 32:1239-1252. [Goldman 1987](https://doi.org/10.4319/lo.1987.32.6.1239) (abstract only)
- Gong, H., Niu, Y., Niklas, K. J., Huang, H., Deng, J., Wang, Z. (2024). Nitrogen and phosphorus allocation in bark across diverse tree species. *Sci. Total Environ.* 908:168327. [Gong 2024](https://doi.org/10.1016/j.scitotenv.2023.168327) (abstract only; online 2023)
- Hu, N., Zhang, L., Michaletz, S. T., Simovic, M., Peñuelas, J., Sardans, J., Gong, H., Bu, H., Wang, Z. (2026). Scaling and stoichiometry of seed nitrogen and phosphorus across Chinese grasslands. *Plant Diversity* 48:782-790. [Hu 2026](https://doi.org/10.1016/j.pld.2026.03.006) (abstract only)
- Kattge, J. et al. (2011). TRY – a global database of plant traits. *Global Change Biology* 17:2905-2935. [Kattge 2011](https://doi.org/10.1111/j.1365-2486.2011.02451.x) (data-request route; no values used)
- Kurita, Y. et al. (2017). Inositol hexakis phosphate is the seasonal phosphorus reservoir in the deciduous woody plant *Populus alba* L. *Plant Cell Physiol.* 58:1477-1485. [Kurita 2017](https://doi.org/10.1093/pcp/pcx106) (abstract only)
- Li, J. et al. (2025). Multiple global change factors alter the scaling of nitrogen to phosphorus in alpine plants. *Funct. Ecol.* 39:2044-2055. [Li 2025](https://doi.org/10.1111/1365-2435.70087) (abstract only)
- Ma, S. et al. (2018). Variations and determinants of carbon content in plants: a global synthesis. *Biogeosciences* 15:693-702. [Ma 2018](https://doi.org/10.5194/bg-15-693-2018) (abstract)
- Manzoni, S., Taylor, P., Richter, A., Porporato, A., Ågren, G. I. (2012). Environmental and stoichiometric controls on microbial carbon-use efficiency in soils. *New Phytol.* 196:79-91. [Manzoni 2012](https://doi.org/10.1111/j.1469-8137.2012.04225.x) (abstract only)
- Martínez, F., Lazo, Y. O., Fernández-Galiano, R. M., Merino, J. A. (2002). Chemical composition and construction cost for roots of Mediterranean trees, shrub species and grassland communities. *Plant Cell Environ.* 25:601-608. [Martínez 2002](https://doi.org/10.1046/j.1365-3040.2002.00848.x) (abstract only)
- Moles, A. T., Ackerly, D. D., Webb, C. O., Tweddle, J. C., Dickie, J. B., Westoby, M. (2005). A brief history of seed size. *Science* 307:576-580. [Moles 2005](https://doi.org/10.1126/science.1104863) (abstract only)
- Moles, A. T. et al. (2007). Global patterns in seed size. *Global Ecol. Biogeogr.* 16:109-116. [Moles 2007](https://doi.org/10.1111/j.1466-8238.2006.00259.x) (abstract only; online 2006)
- Niinemets, Ü., Portsmuth, A., Tena, D., Tobias, M., Matesanz, S., Valladares, F. (2007). Do we underestimate the importance of leaf size in plant economics? Disproportional scaling of support costs within the spectrum of leaf physiognomy. *Ann. Bot.* 100:283-303. [Niinemets 2007](https://doi.org/10.1093/aob/mcm107) (full text, Table 2)
- Penning de Vries, F. W. T., Brunsting, A. H. M., van Laar, H. H. (1974). Products, requirements and efficiency of biosynthesis: a quantitative approach. *J. Theor. Biol.* 45:339-377. [Penning de Vries 1974](https://doi.org/10.1016/0022-5193(74)90119-2) (not read; background)
- Poorter, H., Villar, R. (1997). The fate of acquired carbon in plants: chemical composition and construction costs. In *Plant Resource Allocation*, pp. 39-72. [Poorter 1997](https://doi.org/10.1016/b978-012083490-7/50003-7) (values read as tabulated in Vivin et al. 2003, Table 1)
- Sinclair, T. R., de Wit, C. T. (1975). Photosynthate and nitrogen requirements for seed production by various crops. *Science* 189:565-567. [Sinclair 1975](https://doi.org/10.1126/science.189.4202.565) (abstract only)
- Tian, D. et al. (2018). Global leaf nitrogen and phosphorus stoichiometry and their scaling exponent. *Natl. Sci. Rev.* 5:728-739. [Tian 2018](https://doi.org/10.1093/nsr/nwx142) (abstract only; online 2017)
- Vertregt, N., Penning de Vries, F. W. T. (1987). A rapid method for determining the efficiency of biosynthesis of plant biomass. *J. Theor. Biol.* 128:109-119. [Vertregt 1987](https://doi.org/10.1016/s0022-5193(87)80034-6) (equation as reproduced by Vivin et al. 2003)
- Wang, Z., Niklas, K. J., Ma, Z., Jiang, D., Deng, J. (2022). The 2/3 scaling of twig nitrogen to phosphorus in woody plants. *Forest Ecosystems* 9:100049. [Wang 2022](https://doi.org/10.1016/j.fecs.2022.100049) (abstract only)
- Wullschleger, S. D. et al. (1997). Energetic costs of tissue construction in yellow-poplar and white oak trees exposed to long-term CO2 enrichment. *Ann. Bot.* 80:289-297. [Wullschleger 1997](https://doi.org/10.1006/anbo.1997.0434) (abstract only)
- Zimmerman, A. E., Allison, S. D., Martiny, A. C. (2014). Phylogenetic constraints on elemental stoichiometry and resource allocation in heterotrophic marine bacteria. *Environ. Microbiol.* 16:1398-1410. [Zimmerman 2014](https://doi.org/10.1111/1462-2920.12329) (abstract only; online 2013)

**Not Crossref-validated, used as a secondary source only:** Vivin, P., Castelan-Estrada, M., Gaudillère, J. P. (2003). Seasonal changes in chemical composition and construction costs of grapevine tissues. *Vitis* 42:5-12. DOI `10.5073/vitis.2003.42.5-12` is not in Crossref (the Crossref lookup returned nothing). It resolves through doi.org to `https://ojs.openagrar.de/index.php/VITIS/article/view/4379`, the article whose open PDF was read (Tables 1 and 3). Its tissue C, N and ash values feed only the "derived" stem yields for `DMSHE`, and its Table 1 is cited for the Poorter and Villar compound costs. Drop those rows if a strictly Crossref-only evidence base is required; the `DMSHE` window then rests on Martínez 2002 and the compound-class end members and does not change.

DOIs validated via Crossref on 2026-11-28.
