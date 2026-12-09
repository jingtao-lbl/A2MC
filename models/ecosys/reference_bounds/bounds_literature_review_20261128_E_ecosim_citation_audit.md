# Citation audit: the EcoSIM parameter-bounds literature claims that the ecosys record may reuse

**Date:** 2026-11-28
**Scope:** for each of the 21 cited works, check (1) that the DOI resolves in Crossref to the paper named, and (2) whether the paper actually reports the specific claim attributed to it. This audit does not judge whether any bound is a good idea.

## How the checks were done

- **DOI validation:** every DOI was resolved with the paper-search tool `get_crossref_paper_by_doi` (Crossref metadata). For two records the print and online dates were read from the Crossref REST API directly.
- **Text sources, in order of preference:** the publisher's open-access PDF or XML (all Copernicus *Biogeosciences* papers), an author or institutional repository copy found through the OpenAlex open-access locations (OSTI, Leiden University repository, HAL via Semantic Scholar, Australian National University repository), the PubMed abstract, the Crossref or OpenAlex abstract, and the publisher's public landing page. Text was extracted from PDFs with `pypdf` and searched for the exact numbers.
- **Paywalls were not bypassed.** Wiley (`onlinelibrary.wiley.com`), Oxford Academic and SpringerLink full texts that are subscription-only were not read; no shadow-library tool was used. Where only the abstract was available the verdict says so.
- **Two quotes were obtained through a summarizing web-fetch tool** rather than read directly from a file I extracted myself: the Reich and Oleksyn (2004) passages from the PubMed Central page, and the equation in the Annals of Botany cycad paper used as secondary evidence under claim 17. These are marked where they are used.

Verdict key: **SUPPORTED** (the paper says it; passage quoted or closely paraphrased with its location), **PARTLY** (some of the claim is there, some is not or is stated differently), **NOT SUPPORTED** (the paper says something else, or the readable text does not contain it), **CANNOT VERIFY** (paywalled or no text found; what was tried is listed).

---

## Claim 1. Ma et al. 2018, plant carbon content

**Claim:** global synthesis of plant carbon content, about 4,318 species; mean C content leaf 46.9%, stem 47.9%, root 45.6%.

**Crossref:** 10.5194/bg-15-693-2018, "Variations and determinants of carbon content in plants: a global synthesis", first author Suhui Ma, 2018, *Biogeosciences* 15(3): 693-702. DOI valid.

**Verdict: SUPPORTED** (abstract and full text).

**Evidence:** Abstract: "we conducted a global analysis of the plant C content by synthesizing data from 4318 species ... Plant organ C contents ranged from 45.0 % in reproductive organs to 47.9 % in stems at global scales ... Plant C content in leaves (global mean of 46.9 %) was higher than that in roots (45.6 %)." Full text, Section 3.1 (journal p. 695): "Arithmetic means of C content for reproductive organ, root, leaf, and stem were 45.01, 45.64, 46.85, and 47.88 %, respectively (Fig. 2, Table 1)", from "a total of 24 326 records of 4318 species in 1694" (Methods). Table 1 "All" row gives root 45.64 ± 4.95 (n = 2306), leaf 46.85 ± 3.98 (n = 18 124), stem 47.88 ± 3.49 (n = 3754). These are arithmetic means of percent of dry mass.

---

## Claim 2. Zhao et al. 2018, Tibetan Plateau shrub leaf stoichiometry

**Claim:** shrubs on the Tibetan Plateau, 125 sites, 523-4685 m; leaf N geometric mean 18.6 mg/g; leaf C:N 11.7-46.9 (mean about 25.3); leaf P geometric mean 1.50 mg/g; leaf C:P 113.8-646.5.

**Crossref:** 10.5194/bg-15-2033-2018, "Shrub type dominates the vertical distribution of leaf C : N : P stoichiometry across an extensive altitudinal gradient", first author Wenqiang Zhao, 2018, *Biogeosciences* 15(7): 2033-2053. DOI valid.

**Verdict: SUPPORTED** (abstract for sites and altitude; full text for the numbers).

**Evidence:** Abstract: "we analyzed the shrub leaf C, N and P patterns in 125 mountainous sites over an extensive altitudinal gradient (523–4685 m) on the Tibetan Plateau." Full text, Section 3.1 "Variations of leaf C, N, P and C : N : P ratios" (PDF p. 4, journal p. 2036): "Leaf C, N and P contents for all shrubs ranged from 358.2 to 539.8, 9.7 to 39.4 and 0.69 to 3.43 mg g−1, respectively (Supplement). The element ratios varied greatly with a range of 11.7–46.9 for C : N, 113.8–646.5 for C : P, and 2.86–22.16 for N : P. The geometric means were 468.9 mg g−1 for C, 18.6 mg g−1 for N and 1.50 mg g−1 for P, while those for C : N, C : P and N : P were 25.3, 312.0 and 12.3, respectively." Table 1 "All samples" row (n = 125): N 18.6 ± 5.9, P 1.50 ± 0.59, C:N 25.3 ± 7.8, C:P 312.0 ± 113.5. Note that the C:N "mean about 25.3" is a geometric mean, like the N and P values.

---

## Claim 3. Reich and Oleksyn 2004, leaf N and P versus temperature and latitude

**Claim:** leaf N and P increase toward cold, high latitudes; about 1,280 species and 452 sites.

**Crossref:** 10.1073/pnas.0403588101, "Global patterns of plant leaf N and P in relation to temperature and latitude", first author Peter B. Reich, 2004, *Proceedings of the National Academy of Sciences* 101(30): 11001-11006. DOI valid.

**Verdict: PARTLY** (abstract, plus the PubMed Central full text read through the fetch tool).

**Evidence:** The counts are right. Abstract: "A global data set including 5,087 observations of leaf nitrogen (N) and phosphorus (P) for 1,280 plant species at 452 sites". The general direction is right: "leaf N and P decline and the N/P ratio increases toward the equator as average temperature and growing season length increase." But the paper explicitly does **not** say the increase continues to the coldest, highest latitudes. Abstract: leaf N and P "increase from the tropics to the cooler and drier midlatitudes ... and then plateau or decrease at high latitudes because of cold temperature effects on biogeochemistry." Results and Discussion (PMC503733, quoted through the fetch tool): "There is also a tendency for leaf N to be lower at the coldest MAT"; "Groups appear to differ in whether leaf N declines or plateaus at the coldest MAT"; Discussion refers to "the tendency of N or P to plateau or even decline at the coldest temperatures." A bound that assumes the highest leaf N and P at arctic sites is therefore not what this paper reports.

---

## Claim 4. Wang et al. 2019, global fine-root N and P

**Claim:** global fine-root N and P; geometric means fine-root N 10.84 mg/g and P 0.94 mg/g; about 1,890 observations, 763 species, 433 sites; spread across groups roughly 6-16 mg/g N and 0.5-1.5 mg/g P.

**Crossref:** 10.1111/1365-2435.13434, "The scaling of fine root nitrogen versus phosphorus in terrestrial plants: A global synthesis", first author Zhiqiang Wang, 2019, *Functional Ecology* 33(11): 2081-2094. DOI valid.

**Verdict: PARTLY** (the headline numbers are supported by the abstract; the group spread could not be verified).

**Evidence:** Abstract: "We used a global dataset comprising 1,890 observations for a total of 763 terrestrial plant species in 123 families (spanning 433 sites world‐wide) ... The global geometric mean values of fine root N and P concentrations and N:P ratios were 10.84 mg/g, 0.94 mg/g and 11.55, respectively. Fine root N and P concentrations and N:P ratios varied both within and across plant groups and ecosystems." The abstract gives no group-level values, so the "roughly 6-16 mg/g N and 0.5-1.5 mg/g P" spread is unverified. What I tried: OpenAlex lists only the publisher's free-to-read PDF ("bronze"); `curl`, the web-fetch tool and Semantic Scholar's reader all received HTTP 403 from Wiley for the PDF and the full-text HTML; CORE and Europe PMC have no copy.

---

## Claim 5. Iversen et al., "The unseen iceberg: plant roots in arctic tundra"

**Claim:** roots dominate tundra plant biomass; tundra root traits quantified for few species. Also record the correct year.

**Crossref:** 10.1111/nph.13003, "The unseen iceberg: plant roots in arctic tundra", first author Colleen M. Iversen, *New Phytologist* 205(1): 34-58. DOI valid. **Year:** Crossref gives published online 10 September 2014 and published in print January 2015 (volume 205, issue 1). The volume citation is therefore **Iversen et al. 2015**; "2014" is the online Early View date, and the Early View PDF (OSTI 1185387) carries the running header "New Phytologist (2014)".

**Verdict: SUPPORTED** (abstract and full text, OSTI copy), with one wording caution.

**Evidence:** Abstract: "Across all tundra ecosystems, belowground plant biomass exceeded aboveground biomass, with the exception of polar desert tundra" and root traits "have only been quantified for a small fraction of tundra plants." Section IV.1 "Biomass": "Across the arctic tundra, belowground plant biomass exceeded aboveground biomass (Fig. 2) ... some studies estimated that up to 90% of vascular plant biomass in tundra was belowground", with the barren polar desert and semidesert tundra as "a conspicuous exception"; "The ratio of belowground to aboveground biomass for tundra PFTs ranged from a median of 0.7 for forbs to 5.1 for sedges (Table 1; Fig. 3)." Caution: the paper's statement is about *belowground* biomass, not roots alone, and the forb median ratio of 0.7 means belowground mass does not exceed aboveground mass for every plant functional type.

---

## Claim 6. Kerkhoff et al. 2005, stem versus leaf stoichiometry

**Claim:** stem N much lower than leaf N; woody stem C:N about 100-350 (N:C 0.003-0.01 g/g); herbaceous stems C:N about 20-100.

**Crossref:** 10.1111/j.1466-822x.2005.00187.x, "Plant allometry, stoichiometry and the temperature‐dependence of primary productivity", first author Andrew J. Kerkhoff, 2005, *Global Ecology and Biogeography* 14(6): 585-598. DOI valid.

**Verdict: CANNOT VERIFY.**

**Evidence:** The abstract is about a scaling model of "potentially adaptive variation in leaf and whole‐plant nutrient content" and finds that "foliar stoichiometry (N : P) and 'nitrogen productivity' ... vary systematically across global scale temperature gradients." It contains no stem N, no stem C:N or N:C values, and no woody versus herbaceous stem comparison. What I tried: OpenAlex and Semantic Scholar list no open-access copy; CORE has only metadata; Wiley returned HTTP 403 for the full text. **A lead, not a verified finding:** the companion paper Kerkhoff, Fagan, Elser and Enquist (2006), "Phylogenetic and growth form variation in the scaling of nitrogen and phosphorus in the seed plants", *American Naturalist*, doi 10.1086/507879, has an abstract that does cover "the N and P contents of leaves, stems, roots, and reproductive structures of 1,287 species" and "differences ... between woody and herbaceous taxa". If the stem numbers came from a Kerkhoff compilation, that paper is the more likely source; its full text was not checked here.

---

## Claim 7. Amthor 2000, growth yield

**Claim:** growth yield (growth conversion efficiency) about 0.7-0.85 for whole plants; leaves at the low end, roots at the high end.

**Crossref:** 10.1006/anbo.2000.1175, "The McCree–de Wit–Penning de Vries–Thornley Respiration Paradigms: 30 Years Later", first author J. Amthor, 2000, *Annals of Botany* 86(1): 1-20. DOI valid.

**Verdict: CANNOT VERIFY.**

**Evidence:** The abstract (from OpenAlex) describes the growth-and-maintenance and the "general paradigm" frameworks for respiration and lists the processes respiration supports (biosynthesis, translocation, ion uptake, N and S assimilation, protein turnover, ion-gradient maintenance). It gives no growth-yield values and no organ comparison. What I tried: the Oxford Academic landing page shows the abstract only and requires a subscription; OpenAlex and Semantic Scholar list no open-access copy; Semantic Scholar's reader received HTTP 403.

---

## Claim 8. Morison and Gifford 1983, ci/ca in C3 and C4 grasses

**Claim:** C3 intercellular/ambient CO2 ratio about 0.8-0.9 at low vapour-pressure deficit falling to about 0.7 at high VPD; C4 about 0.3-0.5 (or about 0.5 at high VPD).

**Crossref:** 10.1104/pp.71.4.789, "Stomatal Sensitivity to Carbon Dioxide and Humidity", first author James I. L. Morison, 1983, *Plant Physiology* 71(4): 789-796. DOI valid (PubMed 16662909 gives the full title as "... a comparison of two C3 and two C4 grass species").

**Verdict: PARTLY** (abstract, PubMed).

**Evidence:** Abstract: "At small VPD, the ratio of intercellular to ambient CO(2) concentration, C(i)/C(a), was similar in all species (0.8-0.9) but declined with increasing VPD, so that, at large VPD, C(i)/C(a) was 0.7 and 0.5 (approximately) in C(3) and C(4) species, respectively." The C3 half of the claim is supported, and so is "about 0.5 at high VPD" for C4. The "C4 about 0.3-0.5" range is **not** supported: the paper reports about 0.5 at large VPD and the same 0.8-0.9 as C3 at small VPD, with no value near 0.3 in the abstract. The study covers only two C3 and two C4 grass species. The PubMed Central PDF (PMC1066124) was blocked by a browser check, so the figures were not inspected.

---

## Claim 9. Keller et al. 2017, C3 ci/ca over the 20th century

**Claim:** C3 leaf ci/ca about 0.7-0.8 globally, nearly constant over the 20th century.

**Crossref:** 10.5194/bg-14-2641-2017, "20th century changes in carbon isotopes and water-use efficiency: tree-ring-based evaluation of the CLM4.5 and LPX-Bern models", first author Kathrin M. Keller, 2017, *Biogeosciences* 14(10): 2641-2673. DOI valid.

**Verdict: PARTLY** (full text).

**Evidence:** "Nearly constant" is supported, for C3 trees: abstract, "A compilation of 76 tree-ring records, mainly from Europe, boreal Asia, and western North America, suggests on average small 20th century changes in isotopic discrimination and in ci∕ca"; Section 4 (PDF p. 20): "Small or no changes in discrimination of C3 plants imply that ci/ca remained roughly unchanged over the 20th century"; Conclusions (PDF p. 23): "The tree-ring results suggest, on average, constant ci/ca over the 20th century." The **value** is not 0.7-0.8: the only observation-based global value is in Section 3.3 (PDF p. 13), where the global C3 leaf δ13C compilation (Cornwell et al. 2016) "correspond[s] to a ratio between internal and atmospheric partial pressure, ci/ca, of 0.67 for the leaf data and of 0.63 and 0.61 for CLM4.5 and LPX, respectively." The number 0.8 appears only as a model setting (PDF p. 5): in LPX-Bern "λ [ci/ca] is set equal to 0.8 following Sitch et al. (2003) to approximate non-water-stressed conditions." So the paper supports about 0.67 as the global C3 leaf value, not 0.7-0.8.

---

## Claim 10. Duursma et al. 2018, minimum leaf conductance compilation

**Claim:** compilation of leaf minimum conductance gmin; typical values about 1-10 mmol m-2 s-1, median about 3-4.

**Crossref:** 10.1111/nph.15395, "On the minimum leaf conductance: its role in models of plant water use, and ecological and environmental controls", first author Remko A. Duursma, 2018 (online 25 August 2018; print *New Phytologist* 221(2): 693-705, 2019). DOI valid.

**Verdict: PARTLY** (full text, the HAL repository copy hal-02627387 retrieved through Semantic Scholar).

**Evidence:** The compilation exists: "Data on minimum conductance (gmin) from MLD [mass loss of detached leaves] were compiled from 40 original papers ... The database includes a total of 221 species (136 Angiosperm, 49 Gymnosperm, 1 Pteridophyte) from 57 taxonomic families, with woody species making up c. two-thirds of the data", on a projected-area basis. The central value it reports is a **mean**, not a median: "Cuticular conductance averaged 0.45 mmol m−2 s−1, 10-fold lower than gmin (4.9 mmol m−2 s−1)", and the Fig. 2(a) caption gives a "log-normal distribution curve (mean=4.89, SD=2.67)" fitted to the n = 221 species averages. The word "median" does not occur in the text, and no 1-10 mmol m-2 s-1 range is stated in words; the Fig. 2(a) histogram is drawn on a log axis from 0.1 to 100 mmol m-2 s-1. The order of magnitude in the claim is consistent with the paper, but "median about 3-4" is not something the paper reports, and its own central value (4.9) is above that. The paper also reports that grasses (Poales) have higher gmin than other orders and that gmin was not clearly related to climate of origin.

---

## Claim 11. Márquez et al. 2021, cuticular conductance

**Claim:** cuticular/minimum conductance measurements consistent with the above.

**Crossref:** 10.1111/nph.17588, "Cuticular conductance of adaxial and abaxial leaf surfaces and its relation to minimum leaf surface conductance", first author Diego A. Márquez, 2021 (online 23 July 2021; print *New Phytologist* 233(1): 156-168, 2022). DOI valid.

**Verdict: PARTLY** (full text, Australian National University repository copy of the published version).

**Evidence:** This is a methods paper (the "Red-Light method") on two amphistomatous crop species, *Capsicum annuum* and *Helianthus annuus*; it is not a compilation. Per-surface cuticular conductance gcw is plotted in Fig. 4 on axes from 0 to 10 (or 12.5) mmol m−2 s−1, and dark-acclimated leaf-surface conductance in Fig. 6 on an axis from 0 to 30 mmol m−2 s−1. The text says a simpler calculation gives "an estimate of gcw 7% to 12% (0.5 to 1 mmol m−2 s−1) lower than results using the Red-Light-Full equation", which implies gcw values of roughly 4-14 mmol m−2 s−1 (my arithmetic, not the paper's statement), and "The minimum conductance of each leaf surface (glw-min) was generally about 5–10% greater than the value of gcw." So the values are of the same order as Duursma et al.'s gmin, but the paper gives no summary statistic to compare with, covers only two crop species, and explicitly concludes that "glw-min is not a reliable approximation of gcw." Exact bar heights could not be read from the extracted text.

---

## Claim 12. Iversen et al. 2017, Fine-Root Ecology Database (FRED)

**Claim:** first-order fine-root diameters span about 0.1-1.0 mm; arctic graminoid/sedge absorptive roots about 0.1-0.2 mm diameter.

**Crossref:** 10.1111/nph.14486, "A global Fine‐Root Ecology Database to address below‐ground challenges in plant ecology", first author Colleen M. Iversen, 2017, *New Phytologist* 215(1): 15-26. DOI valid.

**Verdict: NOT SUPPORTED** (full text, Leiden University repository copy of the published version).

**Evidence:** This is a Viewpoint introducing the database. Its text contains no numerical fine-root diameter range and no statement about arctic graminoid or sedge root diameters. The diameter-related content is: fine roots defined as "< 2 mm in diameter"; a definition of "absorptive fine roots" as "the most distal, short-lived root orders"; and Fig. 3, for **woody plants only**, showing that "fine-root diameter increased and fine-root N concentration declined as root order increased." The only graminoid content is Fig. 2, which gives fine-root C:N by plant functional type and biome (for example "Graminoid (C3) ... Boreal and polar (n = 104, C : N = 55)"), not diameter. The Fig. 3 axis tick values could not be read from the extracted text, so a diameter range might appear only graphically there, but it would concern woody plants, not arctic sedges. If these numbers came from querying the FRED database itself, they should be cited as a FRED data extraction (with the FRED version), not to this paper.

---

## Claim 13. van der Kolk et al. 2016, NUCOM-tundra Table A1

**Claim:** Table A1 gives specific root length graminoid 37.5 m/g and dwarf shrub 141.0 m/g, and specific leaf area graminoid 0.0060 and dwarf shrub 0.0139 m2/g dry mass, sourced from Shaver and Chapin. Note whether these are measurements or that model's parameter choices.

**Crossref:** 10.5194/bg-13-6229-2016, "Potential Arctic tundra vegetation shifts in response to changing temperature, precipitation and permafrost thaw", first author Henk-Jan van der Kolk, 2016, *Biogeosciences* 13(22): 6229-6245. DOI valid.

**Verdict: PARTLY** (full text; column placement confirmed from the publisher's XML).

**Evidence:** Table A1 (Appendix A, journal p. 6240) is titled "Plant functional type parameter values in NUCOM-tundra", with columns Moss, Gram., Shrub and Source. The XML places the values as follows. SLA, "specific leaf area", unit m2 g−1: Moss empty, Gram. 0.0060, Shrub 0.0139, Source "Shaver and Chapin (1991)". SRL, "specific root length", unit m g−1: Moss empty, Gram. 37.5, Shrub 141.0, Source "Eissenstat et al. (2000) (Gram.); Pettersson et al. (1993) (Shrub)". So all four numbers and their PFT assignments are correct, and the shrub PFT is the model's dwarf shrub (the text describes "deciduous dwarf shrubs (e.g. Betula nana)"). Two parts of the claim are wrong or need restating:

- **Source:** only the SLA values are attributed to Shaver and Chapin (1991). The SRL values come from Eissenstat et al. (2000) for graminoids and Pettersson et al. (1993) for shrubs.
- **Nature of the values:** these are the model's parameter values, taken from the cited literature. They are not measurements made in this study. Other rows in the same table are marked "calibrated". The table's unit is m2 g−1; "dry mass" is implied but not written.

---

## Claim 14. Freschet et al. 2017, global fine-root trait drivers

**Claim:** about 1,115 species; plant functional type and temperature are dominant controls of fine-root traits; herbaceous species have finer roots; warmer climates favour thicker roots.

**Crossref:** 10.1111/1365-2745.12769, "Climate, soil and plant functional types as drivers of global fine‐root trait variation", first author Grégoire T. Freschet, 2017, *Journal of Ecology* 105(5): 1182-1196. DOI valid.

**Verdict: SUPPORTED** (abstract; consistent with the full-text postprint from the Leiden repository).

**Evidence:** Abstract: "We compiled a world‐wide fine‐root trait dataset, featuring 1115 species"; "a particularly strong positive effect of temperature on fine‐root diameter and negative effect on specific root length (SRL)"; "Fine‐roots from herbaceous species are on average finer and have higher SRL than those of woody species"; Synthesis: "Climate, particularly temperature, and plant functional types were the two strongest predictors of fine‐root trait variation." The postprint Discussion adds: "Overall, temperature has the strongest link to fine-root trait variation."

---

## Claim 15. Colmer 2003, root aerenchyma and porosity

**Claim:** roots of many wetland species have aerenchyma with porosity reaching up to 55% of root volume; non-wetland roots much lower.

**Crossref:** 10.1046/j.1365-3040.2003.00846.x, "Long‐distance transport of gases in plants: a perspective on internal aeration and radial oxygen loss from roots", first author T. D. Colmer, 2003, *Plant, Cell & Environment* 26(1): 17-36. DOI valid.

**Verdict: PARTLY** (abstract; the wetland half is supported, the non-wetland half could not be checked).

**Evidence:** Abstract: "Roots of many (but not all) wetland species contain large volumes of aerenchyma (e.g. root porosity can reach 55%)". The abstract gives no porosity value for non-wetland species, so "non-wetland roots much lower" is unverified here. What I tried: OpenAlex lists the publisher PDF as open access ("hybrid"), but `curl`, the web-fetch tool and Semantic Scholar's reader all received HTTP 403 from Wiley; CORE has no copy.

---

## Claim 16. Striker et al. 2007, root porosity versus diameter and flooding

**Claim:** root porosity rises with root diameter and flooding in grass and sedge types.

**Crossref:** 10.1111/j.1365-3040.2007.01639.x, "Trade‐off between root porosity and mechanical strength in species with different types of aerenchyma", first author G. G. Striker, 2007, *Plant, Cell & Environment* 30(5): 580-589. DOI valid.

**Verdict: SUPPORTED** (abstract), with a scope note.

**Evidence:** Abstract: four species of contrasting root structure were studied, "*Paspalidium geminatum* (graminaceous type), *Cyperus eragrostis* (cyperaceous type), *Rumex crispus* (*Rumex* type) and *Plantago lanceolata* (*Apium* type)", over 0 to 30 days of control and flooded conditions. "For each species, the proportion of root cortex was positively associated with the increment of root diameter, contributing to the increase in root porosity under both control and flooded conditions. Moreover, cell lysis produced an additional increase in root porosity in most species under flooded conditions (except *R. crispus*)." Scope: one species stands for each structural type (one grass, one sedge), and none is arctic. The full text was not read (Wiley 403; the CONICET repository record could not be resolved to a file).

---

## Claim 17. Bartlett, Scoffoni and Sack 2012, turgor loss point meta-analysis

**Claim:** meta-analysis of 317 species, 72 studies; turgor loss point pi_tlp = 0.832*pi_o - 0.631; wet biomes least negative. Also extract, if available, osmotic potential at full turgor (pi_o) values or ranges by biome or growth form.

**Crossref:** 10.1111/j.1461-0248.2012.01751.x, "The determinants of leaf turgor loss point and prediction of drought tolerance of species and biomes: a global meta‐analysis", first author Megan K. Bartlett, 2012, *Ecology Letters* 15(5): 393-405. DOI valid.

**Verdict: PARTLY** (abstract only). The species and study counts are supported; the equation is very probably attributed to the wrong Bartlett et al. 2012 paper; the pi_o values by biome could not be extracted.

**Evidence:**

- **Counts:** abstract: "A meta‐analysis of 317 species from 72 studies showed that πtlp was strongly correlated with water availability within and across biomes."
- **Wet biomes least negative:** the abstract states the correlation with water availability, but not the direction or a biome ranking in words. The direction is consistent with the paper, but no passage stating it could be read.
- **Equation:** the abstract describes "new equations giving both πtlp and relative water content at turgor loss point (RWCtlp) as explicit functions of osmotic potential at full turgor (πo) and bulk modulus of elasticity (ε)", meaning a function of both πo and ε, not a one-variable linear regression. Secondary evidence, read through the fetch tool, points elsewhere: the open-access paper "Correlations between leaf economics, mechanical resistance and drought tolerance across 41 cycad species" (*Annals of Botany* 2022, doi 10.1093/aob/mcab146, Methods) gives "π_tlp = 0.832 × π_osm – 0.631" and attributes it to "Bartlett et al. 2012b", whose reference-list entry is "Rapid determination of comparative drought tolerance traits: using an osmometer to predict turgor loss point", *Methods in Ecology and Evolution* 3: 880-888. Crossref confirms that paper as doi 10.1111/j.2041-210X.2012.00230.x (Bartlett, Scoffoni, Ardy, Zhang, Sun, Cao and Sack). Its abstract says πosm "could also be used to predict πtlp (r2 = 0·86)", but the coefficients are not in that abstract. On this evidence, the 0.832 and −0.631 equation is an **osmometer calibration** relating osmometer-measured osmotic potential (π_osm) to πtlp. It belongs to the *Methods in Ecology and Evolution* paper, not the *Ecology Letters* meta-analysis, and its input is π_osm, not pressure-volume-curve πo. I could not read the *Ecology Letters* full text, so I cannot rule out that it also prints this equation.
- **pi_o by biome or growth form:** not available. The full text is paywalled; OpenAlex, OpenAIRE and Semantic Scholar list no open copy, and Semantic Scholar's reader received HTTP 403.

---

## Claim 18. Kunert and Tomaskova 2020, Central European woody species

**Claim:** pi_tlp of wet-habitat species about -1.70 to -1.76 MPa; native-species mean -2.33 +/- 0.33 MPa. Check whether these are pi_tlp or pi_o.

**Crossref:** 10.1093/jpe/rtaa059, "Leaf turgor loss point at full hydration for 41 native and introduced tree and shrub species from Central Europe", first author Norbert Kunert, 2020, *Journal of Plant Ecology* 13(6): 754-756. DOI valid.

**Verdict: PARTLY** (abstract).

**Evidence:** Abstract: "The osmometric rapid assessment method was used to measure the leaf osmotic potential at full hydration (πosm) of sun-exposed leaves and converted to πtlp. Mean πtlp of the native species was −2.33 ± 0.33 MPa. The less negative πtlp was found in the introduced species *Aesculus hypocastania* and was at −1.70 ± 0.11 MPa ... the two native species *Illex aquifolium* and *Alnus glustinosa* are species naturally associated with moist habitats and are characterized by the least negative πtlp of −1.75 ± 0.02 and −1.76 ± 0.03 MPa, respectively." (The species spellings are the abstract's.)

- **The values are πtlp, not πo.** The measured quantity was osmometer osmotic potential at full hydration (πosm), but every number in the abstract is the converted πtlp. The title's "at full hydration" describes the measurement, not the reported variable. The abstract gives no πosm values.
- **The wet-habitat range is slightly misstated.** Only −1.75 and −1.76 MPa belong to the two moist-habitat natives. The −1.70 MPa value is *Aesculus hippocastanum*, an introduced species that the paper does not describe as a wet-habitat species.
- **For the reusing model, whose parameter is π at full hydration:** if the conversion used was the osmometer calibration discussed under claim 17 (the abstract does not name it), the implied πosm would be (πtlp + 0.631)/0.832, about −1.35 MPa for −1.75 and about −2.04 MPa for −2.33. This back-calculation is my inference and is not reported by the paper.

---

## Claim 19. Evans 1989, Rubisco share of leaf N

**Claim:** rubisco holds about 25% of leaf N (about 50% of soluble protein) in C3 leaves.

**Crossref:** 10.1007/bf00377192, "Photosynthesis and nitrogen relationships in leaves of C3 plants", first author John R. Evans, 1989, *Oecologia* 78(1): 9-19. DOI valid.

**Verdict: CANNOT VERIFY** (the numbers); the abstract is consistent in general terms.

**Evidence:** PubMed abstract (PMID 28311896): "The photosynthetic capacity of leaves is related to the nitrogen content primarily bacause [sic] the proteins of the Calvin cycle and thylakoids represent the majority of leaf nitrogen ... Within species there are strong linear relationships between nitrogen and both RuBP carboxylase and chlorophyll. With increasing nitrogen per unit leaf area, the proportion of total leaf nitrogen in the thylakoids remains the same while the proportion in soluble protein increases." The abstract gives neither the 25% of leaf N nor the 50% of soluble protein. What I tried: SpringerLink redirects to an institutional login; OpenAlex and Semantic Scholar mark it closed, and Semantic Scholar's abstract is withheld by the publisher.

---

## Claim 20. Chiariello, Mooney and Williams, construction costs

**Claim:** construction costs; storage/reserve compounds cheaper to build than structural tissue.

**Crossref:** 10.1007/978-94-010-9013-1_15, book chapter "Growth, carbon allocation and cost of plant tissues", first author Nona R. Chiariello, in *Plant Physiological Ecology*, Springer Netherlands, pp. 327-365, ISBN 9780412407307 / 9789401090131. DOI valid. **Date:** Crossref and the landing page give 2000 ("© 2000 Kluwer Academic Publishers"), which is the Springer Netherlands reissue. The chapter is conventionally cited as 1989, the original edition (Pearcy, Ehleringer, Mooney and Rundel, eds., *Plant Physiological Ecology: Field Methods and Instrumentation*). The chapter's own reference list cites 1989 works "in press", which is consistent with that. Citing it as "1989" with this DOI is acceptable, but the DOI record says 2000.

**Verdict: CANNOT VERIFY.**

**Evidence:** The public landing-page abstract reads: "In this chapter, we focus on methods to analyze one type of growth — the increase in dry mass of plants or plant parts through time ... In some studies, the control of photosynthate partitioning may be of critical interest in understanding growth, while in others, it may be the relative costs of twigs versus leaves." It says nothing about storage compounds being cheaper than structural tissue. The chapter itself is subscription content ("This is a preview of subscription content").

---

## Claim 21. Ai et al. 2017 and Craine et al. 2002, low-N reserve tissue and grassland C:N

**Claim:** reserve/storage tissue is low-N; grassland tissue C:N about 25-100.

**Crossref (a):** 10.1007/s00344-017-9673-y, "Responses of Non-structural Carbohydrates and C:N:P Stoichiometry of Bothriochloa ischaemum to Nitrogen Addition on the Loess Plateau, China", first author Ze-Min Ai, 2017, *Journal of Plant Growth Regulation* 36(3): 714-722. DOI valid.

**Crossref (b):** 10.1046/j.1365-2435.2002.00660.x, "Functional traits, productivity and effects on nitrogen cycling of 33 grassland species", first author J. M. Craine, 2002, *Functional Ecology* 16(5): 563-574. DOI valid.

**Verdict: CANNOT VERIFY** (neither abstract contains the claim, and both full texts are paywalled).

**Evidence:**

- **Ai et al. 2017** (abstract from the SpringerLink landing page): a single-species study of the grass *Bothriochloa ischaemum* under four N addition levels. "N addition had no significant effect on the C:N:P ratios in the plant tissues, except for the aboveground biomass N:P ratio which increased significantly ... N is not likely the limiting nutrient ... when biomass N:P ratios are between 25.5 and 27.1 ... Both above- and belowground NSC concentrations varied significantly with N addition, with maxima of 102.4 g kg−1 in N1 and 49.6 g kg−1 in N2." The abstract gives no tissue C:N values, no 25-100 range, and no statement that reserve tissue is low in N.
- **Craine et al. 2002** (Crossref abstract): 87 traits for 33 grassland species in 5-year monocultures. "Low‐N species maintained greater biomass than high‐N species, more by producing tissues with low N concentrations and greater longevity than by acquiring more N." This is about low-N tissues in general, not storage or reserve tissue, and the abstract gives no C:N range.
- **Not tried:** both full texts are subscription-only (Springer; Wiley returned 403), and OpenAlex lists no open copy of either.
- **Single-paper support:** neither paper, as far as can be read, is a direct source for "reserve tissue is low-N". A 25-100 C:N range across grassland tissues could plausibly be read off Craine et al.'s trait tables, but that was not verified.

---

## Summary table

| Claim | Paper | DOI valid | Verdict |
|---|---|---|---|
| 1 | Ma et al. 2018, *Biogeosciences* | yes | SUPPORTED |
| 2 | Zhao et al. 2018, *Biogeosciences* | yes | SUPPORTED |
| 3 | Reich and Oleksyn 2004, *PNAS* | yes | PARTLY: counts right; N and P plateau or decline at the coldest, highest-latitude sites |
| 4 | Wang et al. 2019, *Functional Ecology* | yes | PARTLY: global means and counts right; the group spread could not be verified (Wiley 403) |
| 5 | Iversen et al. 2015 (online 2014), *New Phytologist* | yes | SUPPORTED: the claim is about *belowground* biomass; cite as 2015, vol. 205(1): 34-58 |
| 6 | Kerkhoff et al. 2005, *Global Ecology and Biogeography* | yes | CANNOT VERIFY: abstract has no stem data; Kerkhoff et al. 2006 *American Naturalist* is the likelier source |
| 7 | Amthor 2000, *Annals of Botany* | yes | CANNOT VERIFY (paywalled; abstract has no numbers) |
| 8 | Morison and Gifford 1983, *Plant Physiology* | yes | PARTLY: C3 values right; C4 is 0.8-0.9 at low VPD and about 0.5 at high VPD, never 0.3 |
| 9 | Keller et al. 2017, *Biogeosciences* | yes | PARTLY: constant over the century is right; the global C3 leaf value is 0.67, and 0.8 is only a model setting |
| 10 | Duursma et al. 2018, *New Phytologist* | yes | PARTLY: 221 species; the paper reports a mean of 4.9 mmol m-2 s-1, and no median or 1-10 range in words |
| 11 | Márquez et al. 2021, *New Phytologist* | yes | PARTLY: same order of magnitude, from two crop species only; not a compilation |
| 12 | Iversen et al. 2017 (FRED), *New Phytologist* | yes | NOT SUPPORTED: no diameter range and no arctic sedge diameter in the text |
| 13 | van der Kolk et al. 2016, *Biogeosciences* | yes | PARTLY: numbers right; model parameters, not measurements; SRL is from Eissenstat 2000 and Pettersson 1993, not Shaver and Chapin |
| 14 | Freschet et al. 2017, *Journal of Ecology* | yes | SUPPORTED |
| 15 | Colmer 2003, *Plant, Cell & Environment* | yes | PARTLY: the wetland 55% is right; the non-wetland half could not be checked (Wiley 403) |
| 16 | Striker et al. 2007, *Plant, Cell & Environment* | yes | SUPPORTED: one grass and one sedge species, not arctic |
| 17 | Bartlett, Scoffoni and Sack 2012, *Ecology Letters* | yes | PARTLY: 317 species and 72 studies right; the equation is very probably from Bartlett et al. 2012 *Methods in Ecology and Evolution* and takes osmometer π_osm as input; pi_o by biome not available |
| 18 | Kunert and Tomaskova 2020, *Journal of Plant Ecology* | yes | PARTLY: values are πtlp, not πo; −1.70 is an introduced species not described as wet-habitat |
| 19 | Evans 1989, *Oecologia* | yes | CANNOT VERIFY: the 25% and 50% figures are not in the abstract; full text paywalled |
| 20 | Chiariello, Mooney and Williams, book chapter (Crossref 2000; original 1989) | yes | CANNOT VERIFY (subscription chapter) |
| 21 | Ai et al. 2017, *Journal of Plant Growth Regulation*; Craine et al. 2002, *Functional Ecology* | yes (both) | CANNOT VERIFY: neither abstract states the claim; full texts paywalled |

All 22 DOIs resolve in Crossref to the paper named: claims 1 to 20 have one each and claim 21 has two.
