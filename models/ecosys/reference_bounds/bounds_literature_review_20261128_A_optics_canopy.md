# ecosys parameter-bounds review A: leaf optics and canopy geometry

**Scope.** Literature windows for eight ecosys plant-type-file parameters: the leaf optical properties ALBR, ALBP, TAUR and TAUP (record 3), the four leaf-inclination class fractions CLASS(1..4) and the initial clumping factor CFI (record 7), and the leaf length-to-width ratio WDLF (record 4). It is written for the model-level record `models/ecosys/reference_bounds/`, following the parameter-bounds mode of the repository skill `.claude/skills/literature-review/SKILL.md`.

**Model source.** ecosys is R. F. Grant's Fortran 77 soil-plant-atmosphere model. The source read is the checkout at the ecosys source tree at commit `8e15619`, `f77src/ecosys_core/`, and the line numbers below refer to it. The codebase wiki is `docs/ecosys-knowledge-base/ecosys-codebase-wiki-8e15619/` in the A2MC repository.

**Abbreviations used throughout.** PFT is plant functional type. VIS is the visible band (400-700 nm) and PAR is photosynthetically active radiation (the same band, counted as photons). NIR is the near- and shortwave-infrared band (about 700-2500 nm) and SW is the whole solar shortwave band (VIS plus NIR). R is reflectance, T is transmittance and SSA is single-scattering albedo (R plus T). CI is the foliage clumping index (Omega; 1 means leaves are randomly placed, below 1 means clumped) and LAI is leaf area index. TRAC (Tracing Radiation and Architecture of Canopies) is an optical instrument that measures canopy gap sizes. CLM is the Community Land Model. BOREAS is the Boreal Ecosystem-Atmosphere Study, a 1993-1996 field campaign in Saskatchewan and Manitoba, Canada.

**Shipped plant types the model values refer to.** These are the eight plant-type files in the table `shipped_plant_type_values.tsv` in this folder:

- `bdlf62`, arctic deciduous shrub
- `gr3s62`, graminoid
- `lich62`, lichen
- `moss62`, moss
- `ndlf62`, arctic evergreen shrub
- `bspruce2*`, black spruce, a model sample
- `gr3s62*`, grass, a model sample
- `ndlf62*`, needleleaf, a model sample

**Grant's documentation.** The model description gives no value for any of these eight parameters. That is the extracted text at the ecosys model description `ecosys_documentation.pdf` at the root of the ecosys source tree (page numbers are the PDF's), searched for clumping, albedo, reflectance, transmittance, inclination, azimuth and length-to-width. The only related text is the subscript list on page 29 (and again on page 40) of the extracted file, which defines "m leaf azimuth", "n leaf inclination" and "o leaf exposure (sunlit vs. shaded)". The radiation and photosynthesis equations index leaf surfaces by those subscripts, but the document gives no parameter value for leaf optics, inclination classes or clumping.

## Summary table

"Inside?" compares the shipped model values with the derived literature window. Every window is a literature envelope, not a calibrated posterior.

| Parameter | Model-level window | Cold-biome window | Central | Shipped model values inside? |
|---|---|---|---|---|
| ALBR (leaf SW reflectance) | 0.12 to 0.31 | woody 0.22 to 0.28; graminoid 0.12 to 0.15 | 0.25 woody, 0.14 graminoid | 0.15: inside for graminoid, below the woody band. Black spruce 0.10: below the window |
| ALBP (leaf PAR reflectance) | 0.04 to 0.11 | 0.04 to 0.09 | 0.08 woody, 0.045 graminoid | 0.075: inside. Black spruce 0.05: inside, but below the boreal needle mean of 0.09 |
| TAUR (leaf SW transmittance) | 0.15 to 0.28 | 0.17 to 0.27 | 0.21 | 0.15: at the lower edge. Black spruce 0.10: below |
| TAUP (leaf PAR transmittance) | 0.03 to 0.08 | 0.04 to 0.06 | 0.05 | 0.075: inside, near the top. Black spruce 0.05: central |
| ALBP+TAUP (PAR scattering) | 0.12 to 0.25 | 0.14 to 0.25 | 0.15 | 0.15: inside. Black spruce 0.10: below (PAR absorptance 0.90 against 0.75 to 0.86 measured) |
| CLASS(1..4) (leaf-angle fractions) | mean leaf angle 35 to 68 degrees | broadleaf shrub 35 to 54 degrees; graminoid 47 to 68 degrees | see section 2 | uniform 0.25 x 4 (mean 45 degrees): inside. Graminoid 0, 0, 0.5, 0.5 (mean 67.5 degrees): matches the measured grass mean |
| CFI (initial clumping factor) | 0.45 to 1.0 | conifer 0.45 to 0.65; deciduous broadleaf 0.65 to 0.90 | 0.55 conifer, 0.75 deciduous | Black spruce 0.5 and needleleaf sample 0.475: inside. Deciduous shrub 0.7: inside. Evergreen shrub 0.45: at the edge of the conifer window, and no tundra evergreen data exist. Graminoid 0.9 and lichen/moss 1.0: provisional |
| WDLF (leaf length:width) | graminoid at least 14; broad dicot leaves about 1.3 to 4.5 | no tundra measurements found | provisional | Graminoid 5: below the linear-blade threshold. Others: provisional |

## 1. Leaf optical properties: ALBR, ALBP, TAUR, TAUP

### 1.1 Physical meaning and model definition

**The four parameters.** All four are dimensionless fractions of incident radiation, for a single leaf:

- ALBR is the leaf's reflectance over the whole solar shortwave band.
- ALBP is its reflectance in the PAR band.
- TAUR is its shortwave transmittance.
- TAUP is its PAR transmittance.

**How they are read.** `READQ` reads them in the order ALBR, ALBP, TAUR, TAUP (`readq.f:97-98`; the comment at `readq.f:95` misspells the first name as ALBP). On read, the code forms the absorptivities ABSR = 1 - ALBR - TAUR and ABSP = 1 - ALBP - TAUP. It then divides each of the four values by the absorptivity of its own band (`readq.f:567-572`). `HOUR1` later multiplies each layer's absorbed flux by those rescaled ratios to rebuild the reflected and transmitted fluxes. So the value in the file is the physical single-leaf reflectance or transmittance, and ALBR + TAUR < 1 and ALBP + TAUP < 1 are hard requirements, since equality divides by zero. The wiki page `01_overview_and_run_control/canopy_radiation_and_management_events.md` describes the full scattering pass.

**How the model splits shortwave.** The visible share of shortwave is fixed at CDIR = 0.42 for the direct solar beam and CDIF = 0.58 for the diffuse sky (`wthr.f:46-50`, applied at `wthr.f:211-212`). I use those two fractions as the weights that convert band-resolved measurements into ecosys's broadband ALBR and TAUR:

$$\mathrm{ALBR} \approx f\,R_{VIS} + (1-f)\,R_{NIR}, \qquad \mathrm{TAUR} \approx f\,T_{VIS} + (1-f)\,T_{NIR}, \qquad f \in [0.42,\,0.58].$$

**Caveat on the NIR mean.** The NIR means in the source cover about 701-2500 nm. If they are plain spectral averages rather than solar-weighted ones, they underweight the 700-1300 nm region, where both leaf scattering and solar energy are highest. In that case the true solar-weighted broadband values would be somewhat higher than the converted values below, which pushes the comparison further in the direction reported here.

### 1.2 What the literature measures

**What is measured.** Leaf-level directional-hemispherical reflectance and transmittance spectra, taken with an integrating sphere and compiled in spectral libraries. The main synthesis is [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019). It harmonized measured leaf and needle spectra by PFT from these sources:

- the LOPEX93 library (45 species)
- the ANGERS library (39 species; described in [Feret 2008](https://doi.org/10.1016/j.rse.2008.02.012))
- 25 boreal tree species from [Hovi 2017](https://doi.org/10.14214/sf.7753)
- boreal leaves and needles from [Lukes 2013](https://doi.org/10.1080/2150704x.2013.782112)
- EcoSIS spectra of arctic C3 grasses measured at Toolik, Alaska

It then compared them with the CLM5 defaults.

**Measured versus assumed.** The CLM5 optical table is a model parameter set, inherited from the 1989 Simple Biosphere model table of Dorman and Sellers. It is not a measurement, and it appears below only as a labelled comparison.

**Other sources.** The BOREAS needle and leaf measurements report leaf PAR absorptance directly, as fAPAR (the fraction of absorbed PAR), which equals 1 - ALBP - TAUP.

### 1.3 Reported values

The Majasalmi rows give measured means from spectral libraries. The text quoted there reads "for NET boreal the respective values were 0.09 and 0.05" (VIS R and T) and "for NET temperate (NET boreal) the mean RNIR was 0.41 (0.41) and mean TNIR was 0.31 (0.33)". In the PFT names, NET is needleleaf evergreen tree, BDT is broadleaf deciduous tree or shrub, and BET is broadleaf evergreen tree.

| Source | PFT or species | R_VIS | T_VIS | R_NIR | T_NIR | Converted ALBR (f 0.42 to 0.58) | Converted TAUR | Notes |
|---|---|---|---|---|---|---|---|---|
| [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019) | NET boreal needles | 0.09 | 0.05 | 0.41 | 0.33 | 0.224 to 0.276 | 0.168 to 0.212 | measured; n = 18 |
| same | NET temperate needles | 0.08 | 0.04 | 0.41 | 0.31 | 0.219 to 0.271 | 0.153 to 0.197 | measured |
| same | BDT boreal leaves (boreal deciduous shrubs grouped here) | 0.09 | 0.05 | 0.40 | 0.42 | 0.220 to 0.270 | 0.205 to 0.265 | measured; no separate boreal-shrub value |
| same | BDT temperate leaves | 0.08 | 0.06 | 0.42 | 0.43 | 0.223 to 0.277 | 0.215 to 0.275 | measured |
| same | BET temperate leaves | 0.11 | 0.06 | 0.46 | 0.33 | 0.257 to 0.313 | 0.173 to 0.217 | measured |
| same | C3 arctic grass (Toolik, Alaska) | 0.04 | not measured | 0.23 | not measured | 0.120 to 0.150 | 0.197 to 0.253 (crop proxy) | reflectance only; note a |
| same | C3 grass | 0.05 | not measured | 0.34 | not measured | 0.172 to 0.218 | 0.197 to 0.253 (crop proxy) | note a |
| same, CLM5 default | NET (needleleaf) | 0.07 | 0.05 | 0.35 | 0.10 | not converted | not converted | assumed model parameter |
| same, CLM5 default | BDT and BET | 0.10 | 0.05 | 0.45 | 0.25 | not converted | not converted | assumed model parameter |
| [Middleton 1996](https://doi.org/10.1109/igarss.1996.516549) | black spruce needles, BOREAS | fAPAR 0.75 to 0.78 | | | | | | so ALBP + TAUP = 0.22 to 0.25; jack pine 0.80 to 0.84; abstract only |
| [Middleton 1997a](https://doi.org/10.1080/07038992.1997.10855193) | black spruce and jack pine needles, BOREAS | fAPAR 0.76 to 0.86 | | | | | | so ALBP + TAUP = 0.14 to 0.24; black spruce lower than jack pine all season; abstract only |
| [Middleton 1997b](https://doi.org/10.1029/97jd02560) | five BOREAS tower sites, June/July | fAPAR about 0.80 broadleaves, about 0.83 conifer needles | | | | | | so ALBP + TAUP about 0.17 to 0.20; abstract only |

Note a (grass rows): the paper prints the grass values as "0.04 (0.23), 0.05 (0.34), 0.07 (0.27), and 0.08 (0.42)" under the label R_VIS (T_VIS). The bracketed numbers are NIR reflectance, not VIS transmittance, for two reasons. The paper's own suggested grass R_NIR of "∼0.28" equals the mean of 0.23, 0.34 and 0.27. And it proposes taking grass T_VIS and T_NIR "based on respective crop values (i.e., 0.05 and 0.40)". The grass TAUR in the table therefore uses T_VIS 0.05 and T_NIR 0.40, the paper's crop-based proposal, as a proxy.

**Arithmetic for the NET boreal row.** ALBR = 0.42 x 0.09 + 0.58 x 0.41 = 0.276 at f = 0.42, and 0.58 x 0.09 + 0.42 x 0.41 = 0.224 at f = 0.58. TAUR = 0.42 x 0.05 + 0.58 x 0.33 = 0.212, and 0.58 x 0.05 + 0.42 x 0.33 = 0.168.

**Shoot-level scattering in conifers.** [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019) report that shoot-level SSA averaged about 32% lower than needle SSA in VIS and about 10% lower in NIR. Even so, measured shoot NIR SSA stayed 44.4% (NET) above the CLM default. Applied to the needle values here, shoot-level effective scattering lowers the conifer NIR SSA from 0.74 to about 0.67, still far above the ecosys black spruce value of ALBR + TAUR = 0.20.

### 1.4 Derived windows

**ALBP: model-level 0.04 to 0.11, central 0.08.** Cold-biome window 0.04 to 0.09: boreal needles and leaves 0.09, arctic grass 0.04. Rationale: VIS reflectance is the best-constrained leaf optical property; the measured PFT means span 0.04 to 0.11, and the CLM VIS defaults fall in the same range. The model's 0.075 sits inside. The black spruce sample's 0.05 is inside the model-level window but below the boreal needle mean of 0.09.

**TAUP: model-level 0.03 to 0.08, central 0.05.** Cold-biome window 0.04 to 0.06. Rationale: measured VIS transmittance of trees is 0.04 to 0.06, and grass transmittance was not measured in this synthesis. The window is widened by 0.01 to 0.02 on each side for that gap.

**PAR absorptance check, ALBP + TAUP: 0.12 to 0.25, central 0.15.** Spectral-library means give 0.13 to 0.17. The BOREAS integrating-sphere fAPAR values give 0.14 to 0.25, and black spruce sits at the high-scattering end (fAPAR 0.75 to 0.78). The shipped 0.075 + 0.075 = 0.15 is central. The black spruce sample's 0.05 + 0.05 = 0.10 gives a PAR absorptance of 0.90, which is above every measurement found (0.75 to 0.87).

**ALBR: model-level 0.12 to 0.31.** Cold-biome window 0.22 to 0.28 for woody types and 0.12 to 0.15 for graminoids; central 0.25 for woody types, 0.14 for graminoids. Rationale: broadband leaf reflectance is dominated by NIR reflectance of 0.40 to 0.46 in trees and shrubs, and 0.23 in the one arctic-grass dataset. The shipped 0.15 fits graminoids but sits below every woody value. The black spruce 0.10 is below the window.

**TAUR: model-level 0.15 to 0.28, central 0.21.** Cold-biome window 0.17 to 0.27. Rationale: NIR transmittance is 0.31 to 0.43 in measured trees. The grass value rests on a crop proxy, so it is weaker evidence. The shipped 0.15 is at the floor and black spruce's 0.10 is below it.

**Implication for absorbed shortwave.** The measured leaves absorb 0.45 to 0.68 of shortwave (ABSR). ecosys's shipped values give ABSR = 0.70, and black spruce gives 0.80. The model's leaves therefore absorb more shortwave and scatter less NIR than measured leaves do. This is the same direction as the NIR bias [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019) found in CLM.

**Joint constraint.** Any sampled combination must keep ALBR + TAUR < 1 and ALBP + TAUP < 1. Both hold everywhere inside these windows: the largest sums are 0.59 for shortwave and 0.19 for PAR.

**Lichen and moss: no clean literature analogue; keep provisional.** ecosys treats a lichen or moss shoot as a leaf. Measured lichen and moss reflectance comes from intact mats, which is a canopy-level quantity that includes multiple scattering inside the mat. Transmittance through a mat is not a single-element property. Spectral libraries do exist: [Rees 2004](https://doi.org/10.1016/j.rse.2003.12.009) covers subarctic lichens from 400 to 2400 nm, but the abstract is unavailable and no values were read. [Kuusinen 2020](https://doi.org/10.1016/j.rse.2020.111955) covers 12 boreal ground lichens; from the abstract only, it reports large within-species variation and that dry samples reflect more than moist ones in the shortwave infrared. Turning those into single-element R and T would need a radiative-transfer inversion, which was not done here.

**Follow-up sources not read for numbers.** [Heim 2023](https://doi.org/10.1029/2023jg007657) measured leaf fAPAR of the tundra shrubs *Betula nana* and *Salix pulchra* under warming and fertilization; the publisher blocked the full text and the abstract gives no number. It is the most direct arctic-shrub check on ALBP + TAUP. The spectral libraries of [Hovi 2017](https://doi.org/10.14214/sf.7753) and [Lukes 2013](https://doi.org/10.1080/2150704x.2013.782112) give per-species spectra in plots and in the SPECCHIO spectral information system, but no tabulated band means.

## 2. Leaf inclination classes: CLASS(1..4)

### 2.1 Physical meaning and model definition

**What CLASS holds.** CLASS(1..4) are the fractions of leaf area in four inclination classes, angles measured from horizontal, dimensionless. They are read at `readq.f:130`. The class sines are ZSIN = 0.195, 0.556, 0.831 and 0.981 (`starts.f:139-142`), which are the sines of 11.25, 33.75, 56.25 and 78.75 degrees. So the four classes are 0-22.5, 22.5-45, 45-67.5 and 67.5-90 degrees, and the "45, 67.5, 90" in the reader comment are upper bounds.

**Where it acts.** CLASS does two things:

- It splits each node's layer leaf area into the four classes, with SURF = CLASS(N) x 0.25 x ARLFL, where the 0.25 spreads the area over four azimuths (`grosub.f:3349-3350`).
- It sets the vertical extent of each leaf segment, YLGLF = ZSIN(N) x CLASS(N) x XLGLF (`grosub.f:3168`), which in turn sets canopy height (`grosub.f:3226`).

**No sum check.** The source does not check that the four values sum to 1. A set that does not sum to 1 changes both the radiation-intercepting area and the leaf height. Because of the second effect, changing CLASS changes canopy height as well as light interception: the vertical-extent factor, the sum of ZSIN x CLASS, is 0.641 for the uniform set and 0.906 for the graminoid set (0, 0, 0.5, 0.5).

### 2.2 What the literature measures and how it maps

**What is measured.** Leaf inclination angle distributions, by clinometer, levelled photography or terrestrial lidar. They are summarized as a mean leaf angle, a two-parameter beta distribution, or a de Wit (1965) type. The de Wit types are defined in [Chianucci 2022](https://doi.org/10.1101/2022.10.28.513998), which describes, for example, "uniform canopies are characterized by equal proportion of leaf inclination angles for any angle". The de Wit 1965 book, *Photosynthesis of leaf canopies* (Wageningen), has no DOI and is not linked.

**How a measured distribution maps to the four classes.** Integrate the distribution's density over each 22.5-degree class. For a source that reports only a mean angle, I fit the one-parameter ellipsoidal distribution of [Campbell 1990](https://doi.org/10.1016/0168-1923(90)90030-a): g(theta) proportional to x^3 sin(theta) / (cos^2(theta) + x^2 sin^2(theta))^2. x is solved numerically so that the distribution's mean equals the reported mean, and the classes are integrated numerically. Only the title and DOI of that paper were seen; the density is the standard ellipsoidal form, and x = 1 reproduces the spherical case exactly, which is a check on it.

**Exact class fractions of the de Wit types.** These follow directly from the analytic densities.

| de Wit type | CLASS(1) 0-22.5 | CLASS(2) 22.5-45 | CLASS(3) 45-67.5 | CLASS(4) 67.5-90 | Mean angle (degrees) |
|---|---|---|---|---|---|
| planophile | 0.475 | 0.343 | 0.157 | 0.025 | 26.8 |
| uniform | 0.250 | 0.250 | 0.250 | 0.250 | 45.0 |
| plagiophile | 0.091 | 0.409 | 0.409 | 0.091 | 45.0 |
| extremophile | 0.409 | 0.091 | 0.091 | 0.409 | 45.0 |
| spherical | 0.076 | 0.217 | 0.324 | 0.383 | 57.3 |
| erectophile | 0.025 | 0.157 | 0.343 | 0.475 | 63.2 |

**The shipped sets read this way.** The ecosys uniform set (0.25 x 4) is exactly de Wit "uniform", with a mean of 45 degrees. The graminoid set (0, 0, 0.5, 0.5) has a mean of 67.5 degrees from the class midpoints, and it is more extreme than erectophile because it puts no leaf area below 45 degrees.

### 2.3 Reported values and their class mapping

| Source | Vegetation | Reported mean leaf angle | Fitted ellipsoid x | CLASS(1..4) implied | Measured or derived |
|---|---|---|---|---|---|
| [Li 2025](https://doi.org/10.5194/essd-17-1347-2025) | deciduous broadleaf forest, field data | 34.94 degrees | 2.28 | 0.37, 0.33, 0.17, 0.12 | measured compilation |
| [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019), from the dataset of [Chianucci 2018](https://doi.org/10.1007/s13595-018-0730-x) | BDT/S temperate and boreal (trees and shrubs) | 36.0 degrees | 2.19 | 0.35, 0.34, 0.18, 0.13 | measured, mean of species means |
| [Li 2025](https://doi.org/10.5194/essd-17-1347-2025) | grassland, global product | 47.12 degrees; measured spread SD 20.44 degrees | 1.46 | 0.17, 0.31, 0.28, 0.24 | gap-filled product |
| same | shrubland, global product | 49.23 degrees | 1.35 | 0.15, 0.30, 0.29, 0.26 | gap-filled product; note b |
| same | northern tundra at about 76.5 degrees N | 53.48 ± 3.20 degrees | 1.16 | 0.11, 0.26, 0.31, 0.32 | gap-filled product; mean leaf angle increases with latitude |
| [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019) | grasses | chi_L = -0.23, about 67.4 degrees | 0.64 | 0.03, 0.10, 0.28, 0.59 | measured; chi_L is the leaf-angle departure index CLM uses |
| CLM5 default | BDT temperate and boreal | about 51.3 degrees | not fitted | not fitted | assumed model parameter |
| CLM5 default | grasses | chi_L = -0.30, about 69.5 degrees | not fitted | not fitted | assumed model parameter |

Note b: [Li 2025](https://doi.org/10.5194/essd-17-1347-2025) state that their derived mean leaf angles for deciduous broadleaf forest, deciduous needleleaf forest, broadleaf crops and shrubland are about 10 degrees higher than the measured values. For shrubland that puts the measured mean near 39 degrees, which agrees with the 35-36 degree broadleaf measurements. The paper compiled 5554 leaf-angle records of 1194 species from the TRY plant trait database, the literature and photographs.

### 2.4 Derived window

**Model-level window: mean leaf angle 35 to 68 degrees.** Express a sampled CLASS set by its mean angle, and generate the four fractions from the ellipsoidal family, with x running from 2.3 (mean 35 degrees) to 0.64 (mean 67.4 degrees). That is a one-dimensional, physically consistent sampling axis that always sums to 1. Sampling four independent fractions would not guarantee that.

**Broadleaf and deciduous shrubs: 35 to 54 degrees, central about 40 degrees.** The bottom is the measured broadleaf means (35-36 degrees). The top is the predicted tundra value (53.5 degrees), which is likely about 10 degrees high according to the paper's own note. The shipped uniform set (45 degrees) is inside the window.

**Graminoids: 47 to 68 degrees, central 67 degrees.** The top is the measured grass mean; the bottom is the grassland product. The shipped 0, 0, 0.5, 0.5 matches the measured grass mean angle (67.5 against 67.4 degrees) but drops the 0-45 degree tail, which is about 0.13 of leaf area under the fitted distribution. The equal-mean ellipsoid (0.03, 0.10, 0.28, 0.59) is the literature-consistent replacement if the tail matters.

**Evergreen dwarf shrubs and needleleaf types: provisional.** No tundra evergreen-shrub angle data were found. [Li 2025](https://doi.org/10.5194/essd-17-1347-2025) give 47.13 degrees for evergreen needleleaf forest, but from the gap-filled product.

**Lichen and moss: no clean analogue; keep provisional.** A mat has no leaf inclination in the measured sense.

## 3. Initial clumping factor: CFI

### 3.1 Physical meaning and model definition

**What CFI sets.** CFI is a dimensionless foliage clumping factor, where 1 means random placement. It is read at `readq.f:130` and copied to CF when a plant is initialized (`startq.f:61`). Each hour `HOUR1` reduces it with the plant's own leaf area index, CFX = CF x (1 - 0.025 x ARLFP/AREA) (`hour1.f:2426-2427`), and multiplies every inclination class's leaf area by CFX in radiation interception (`hour1.f:2587`, again at `hour1.f:2852`) and in the clumped leaf area that photosynthesis uses (`uptake.f:171-175`, per the wiki page `10_plant_exchange/canopy_energy_and_water_balance.md`).

**Mapping to a measured clumping index.** The model's effective clumping is CFX, which equals the measured clumping index. So CFI = Omega / (1 - 0.025 x LAI). At tundra LAI (0.5 to 1.5) the divisor is 0.96 to 0.99, which is negligible. For a black spruce stand at LAI 4 it is 0.90, so a measured Omega of 0.50 corresponds to CFI = 0.56.

### 3.2 What the literature measures

**What is measured.** The foliage clumping index Omega, defined by effective LAI = Omega x LAI. It is measured with TRAC gap-size distributions or digital hemispherical photography, or retrieved from multi-angle satellite data.

**Two scales for conifers.** For conifers, TRAC measures the element (shoot) clumping index Omega_E, which covers scales larger than the shoot. Clumping of needles within a shoot is the needle-to-shoot area ratio gamma_E, and the total is Omega = Omega_E / gamma_E. Because ecosys's black spruce leaf area is needle area, CFI should carry the total.

### 3.3 Reported values

| Source | Vegetation | Value as reported | Converted to total Omega | Site or biome | Notes |
|---|---|---|---|---|---|
| [Chen 1999](https://doi.org/10.3334/ornldaac/294), BOREAS RSS-07 dataset guide | most conifer stands | shoot clumping index "about 0.70-0.80"; gamma "about 1.3 to 1.5" | 0.70/1.5 = 0.47 to 0.80/1.3 = 0.62 | BOREAS boreal forest (jack pine, black spruce) | measured with TRAC and shoot samples; guide text read in full |
| same | conifer and deciduous stands | "usually 0.5"; effective LAI "about 50% of the true LAI for conifers and 75% of the true LAI for deciduous" | conifer about 0.5; deciduous about 0.75 | BOREAS | measured |
| [Chen 1997](https://doi.org/10.1029/97jd01107) | boreal forests | TRAC clumping index; black spruce LAI 1 to 6 | not given in the abstract | BOREAS | abstract only; method source for the dataset above |
| [Schraik 2023](https://doi.org/10.1016/j.agrformet.2023.109564) | 38 boreal, hemiboreal and temperate European stands | CI 0.6 to 0.9 above the 20 cm voxel scale; lowest in conifers, highest in boreal broadleaved stands | conifers, times 1/gamma (1.3 to 1.5): about 0.40 to 0.69 | Finland, Estonia, Czechia | terrestrial lidar; abstract only; excludes within-shoot clumping |

**Global clumping-index maps, not read for numbers.** The maps of [Chen 2005](https://doi.org/10.1016/j.rse.2005.05.003), [He 2012](https://doi.org/10.1016/j.rse.2011.12.008) and [Wei 2019](https://doi.org/10.1016/j.rse.2019.111296) report Omega by land-cover class, including shrubland and grassland. Their publisher abstracts are elided in every index tried and the full texts were not reachable, so no per-class value from them is used here. From the abstract only, [Wei 2019](https://doi.org/10.1016/j.rse.2019.111296) state that clumping varies most through the season in deciduous broadleaf forest and deciduous shrubs. These maps are the next source to read for the graminoid and shrub windows.

**No field clumping measurement for tundra shrubs, sedges, lichens or mosses was found.**

### 3.4 Derived window

**Model-level window: 0.45 to 1.0.**

**Conifer, needleleaf and black spruce: 0.45 to 0.65, central 0.55.** Rationale: Omega_E / gamma_E from the BOREAS measurements is 0.47 to 0.62, and the lidar range divided by gamma reaches 0.40 to 0.69. The shipped black spruce 0.5 and needleleaf sample 0.475 are inside.

**Deciduous broadleaf, including deciduous shrubs: 0.65 to 0.90, central 0.75.** Rationale: the BOREAS deciduous stands give about 0.75 (aspen), and boreal broadleaved stands reach 0.9 in the lidar study. The shipped arctic deciduous shrub 0.7 is inside. This is a forest-derived analogue, since no tundra shrub measurement was found.

**Arctic evergreen shrub, shipped 0.45: provisional.** That value sits at the bottom of the conifer window. Tundra evergreen dwarf shrubs are not conifers, though some, such as crowberry, have needle-like leaves. No measurement was found, so the conifer-to-deciduous span 0.45 to 0.75 is the honest provisional range.

**Graminoid, shipped 0.9: provisional, window 0.7 to 1.0.** No graminoid field measurement was reachable. Tussock-forming sedges are clumped at the tussock scale, so 1.0 (random) is an upper bound rather than a default.

**Lichen and moss, shipped 1.0: no clean analogue; keep provisional.** A continuous ground mat is closer to a flat layer than to a turbid medium.

## 4. Leaf length-to-width ratio: WDLF

### 4.1 Physical meaning and model definition

**What WDLF sets.** WDLF is the dimensionless ratio of leaf length to leaf width, read in record 4 (`readq.f:105`, `readq.f:112`). `GROSUB` computes the leaf length at each node as XLGLF = sqrt(WDLF x ARLF / (PP x FNOD)) (`grosub.f:3151-3152`), where ARLF/PP is the node's leaf area per plant. It then raises leaf segments by ZSIN x CLASS x XLGLF (`grosub.f:3168`), and the top of the highest leaf sets canopy height ZC (`grosub.f:3226`). So WDLF acts on canopy height and on the vertical placement of leaf area, not on radiation directly.

**The effective leaf differs by growth form.** FNOD is 1 for plant types with IGTYP of 1 or less, which covers graminoids, and for non-woody plants. For woody perennials it is max(1, 0.04/XRLA) (`startq.f:258-268`). So for a graminoid XLGLF is the length of one leaf at the node, and for a woody type it is the length of an effective element that can stand for several leaves. That makes measured leaf aspect a direct analogue only for graminoids.

### 4.2 What the literature measures and how it maps

**What is measured.** Leaf length L and width W, from floras or trait databases such as the TRY leaf-length and leaf-width traits, which are request-based. The model treats a leaf as a rectangle (area = L x W'), while a real leaf has area A = k x L x W, where k is the leaf-shape correction factor.

**The conversion.** For the model to reproduce the real leaf length at the real leaf area:

$$L^2 = \mathrm{WDLF}\cdot A = \mathrm{WDLF}\cdot k\,L\,W \;\Rightarrow\; \mathrm{WDLF} = \frac{L/W}{k}.$$

**Values of k.** [Schrader 2021](https://doi.org/10.1093/aob/mcab078) measured k for 3125 leaves of 780 taxa (their Table 1): linear 0.71, lanceolate 0.70, elliptic 0.69, oblong 0.73, orbicular 0.71, ovate 0.67, obovate 0.67, oblanceolate 0.64 and oblate 0.79. Most simple leaves have k = 0.64 to 0.79, so WDLF is about 1.3 to 1.6 times the botanical length:width ratio.

### 4.3 Reported values

| Source | Shape class | L:W as defined | k | WDLF equivalent, (L/W)/k |
|---|---|---|---|---|
| [Schrader 2021](https://doi.org/10.1093/aob/mcab078) | oblate | 1:1 to 1.2:1 | 0.79 | 1.3 to 1.5 |
| same | ovate or obovate | under 3:1 | 0.67 | 1.5 to 4.5 |
| same | lanceolate or oblanceolate | 3:1 to 10:1 | 0.64 to 0.70 | 4.3 to 15.6 |
| same | linear | over 10:1 | 0.71 | over 14 |

These are shape-class definitions, not measurements of tundra species. [Ocheltree 2012](https://doi.org/10.1111/j.1365-3040.2011.02470.x) describe the grass growth form qualitatively as "long, narrow leaves". No measured leaf length and width for tundra sedges, arctic grasses or tundra shrubs was found in the indexed literature within this search.

### 4.4 Derived window

**Graminoid: at least 14; upper bound provisional; shipped 5 is below the window.** Rationale: graminoid blades are linear in the botanical sense (over 10:1), which with k = 0.71 gives WDLF of at least 14. The shipped 5 corresponds to an L:W of 5 x 0.71 = 3.6, which is a lanceolate leaf. Raising WDLF from 5 to 14 lengthens each graminoid leaf by sqrt(14/5) = 1.67 times, and canopy height with it. So before widening this bound, check the graminoid canopy height against observations; the shipped 5 may be a height compensation rather than a leaf-shape claim. Measured species values from TRY or a regional flora would set the upper bound.

**Broadleaf dicot shrubs, deciduous and evergreen: provisional, indicative 1.3 to 4.5.** That range covers leaves with L:W under 3. The shipped 2.5 is inside it. It stays provisional because the woody effective element is not a single leaf.

**Black spruce and needleleaf, shipped 4 and 2.5: no clean literature analogue; keep provisional.** A conifer needle has L:W well over 10, but the model's woody node element is a cluster of needles, so needle aspect does not map onto it.

**Lichen and moss, shipped 1: no clean analogue; keep provisional.**

## 5. Notes

- Two windows rest on converted rather than direct measurements: ALBR and TAUR, converted from VIS and NIR bands with the model's own weights, and CLASS, fitted to mean leaf angles. The arithmetic is shown so each conversion can be re-run.
- The tundra-specific gaps are real, not search artefacts I could close with the tools available. They are clumping for tundra shrubs and sedges, leaf aspect for tundra species, and single-element optics for lichen and moss. The most likely sources are the global clumping maps (publisher full text), Heim 2023 (publisher full text), the TRY leaf-dimension traits (request) and the SPECCHIO lichen and boreal libraries (download).
- Sources where only the abstract was read are marked "abstract only" in the tables. The full text read was Majasalmi 2019 (GMD text, with table cells taken from the text rather than the table images), Li 2025 (ESSD text), Schrader 2021 Table 1 and the BOREAS RSS-07 guide.

## References

- [Campbell 1990](https://doi.org/10.1016/0168-1923(90)90030-a). G. S. Campbell. Derivation of an angle density function for canopies with ellipsoidal leaf angle distributions. Agricultural and Forest Meteorology 49, 173-176. Title and DOI only; used for the standard ellipsoidal density form.
- [Chen 1997](https://doi.org/10.1029/97jd01107). J. M. Chen, P. M. Rich, S. T. Gower, J. M. Norman, S. Plummer. Leaf area index of boreal forests: theory, techniques, and measurements. Journal of Geophysical Research: Atmospheres 102, 29429-29443. Abstract only.
- [Chen 1999](https://doi.org/10.3334/ornldaac/294). J. M. Chen, J. Cihlar, M. Penner. BOREAS RSS-07 LAI, gap fraction, and FPAR data. ORNL DAAC dataset; the guide text `RSS07_Ground_LAI_FPAR.txt` was read in full.
- [Chen 2005](https://doi.org/10.1016/j.rse.2005.05.003). J. M. Chen, C. H. Menges, S. G. Leblanc. Global mapping of foliage clumping index using multi-angular satellite data. Remote Sensing of Environment 97, 447-457. Not read; pointer only.
- [Chianucci 2018](https://doi.org/10.1007/s13595-018-0730-x). F. Chianucci, J. Pisek, K. Raabe, L. Marchino, C. Ferrara, P. Corona. A dataset of leaf inclination angles for temperate and boreal broadleaf woody species. Annals of Forest Science 75. Abstract only; its values reach this review through Majasalmi 2019.
- [Chianucci 2022](https://doi.org/10.1101/2022.10.28.513998). F. Chianucci, L. Cesaretti. LAD: an R package to estimate leaf angle distribution from measured leaf inclination angles. bioRxiv preprint; text read for the de Wit type definitions.
- [Feret 2008](https://doi.org/10.1016/j.rse.2008.02.012). J.-B. Feret and others. PROSPECT-4 and 5: advances in the leaf optical properties model separating photosynthetic pigments. Remote Sensing of Environment 112, 3030-3043. Cited as the description of the ANGERS leaf optical dataset; not read.
- [He 2012](https://doi.org/10.1016/j.rse.2011.12.008). L. He, J. M. Chen, J. Pisek, C. B. Schaaf, A. H. Strahler. Global clumping index map derived from the MODIS BRDF product. Remote Sensing of Environment 119, 118-130. Not read; pointer only.
- [Heim 2023](https://doi.org/10.1029/2023jg007657). R. J. Heim and others. Deciduous tundra shrubs shift toward more acquisitive light absorption strategy under climate change treatments. Journal of Geophysical Research: Biogeosciences 128. Abstract only; no values used.
- [Hovi 2017](https://doi.org/10.14214/sf.7753). A. Hovi, P. Raitio, M. Rautiainen. A spectral analysis of 25 boreal tree species. Silva Fennica 51. Text read; band means appear only in plots.
- [Kuusinen 2020](https://doi.org/10.1016/j.rse.2020.111955). N. Kuusinen, J. Juola, B. Karki, S. Stenroos, M. Rautiainen. A spectral analysis of common boreal ground lichen species. Remote Sensing of Environment 247, 111955. Abstract only.
- [Li 2025](https://doi.org/10.5194/essd-17-1347-2025). S. Li, H. Fang. Mapping global leaf inclination angle (LIA) based on field measurement data. Earth System Science Data 17, 1347-1366. Text read.
- [Lukes 2013](https://doi.org/10.1080/2150704x.2013.782112). P. Lukes, P. Stenberg, M. Rautiainen, M. Mottus, K. M. Vanhatalo. Optical properties of leaves and needles for boreal tree species in Europe. Remote Sensing Letters 4, 667-676. Abstract only.
- [Majasalmi 2019](https://doi.org/10.5194/gmd-12-3923-2019). T. Majasalmi, R. M. Bright. Evaluation of leaf-level optical properties employed in land surface models. Geoscientific Model Development 12, 3923-3938. Text read; table cells taken from verbatim prose.
- [Middleton 1996](https://doi.org/10.1109/igarss.1996.516549). E. M. Middleton, S. S. Chan, M. A. Mesarch, E. A. Walter-Shea. A revised measurement methodology for spectral optical properties of conifer needles. IGARSS '96, 1005-1009. Abstract only.
- [Middleton 1997a](https://doi.org/10.1080/07038992.1997.10855193). E. M. Middleton, S. S. Chan, R. J. Rusin, S. K. Mitchell. Optical properties of black spruce and jack pine needles at BOREAS sites in Saskatchewan, Canada. Canadian Journal of Remote Sensing 23, 108-119. Abstract only.
- [Middleton 1997b](https://doi.org/10.1029/97jd02560). E. M. Middleton, J. H. Sullivan, B. D. Bovard, A. J. Deluca, S. S. Chan, T. A. Cannon. Seasonal variability in foliar characteristics and physiology for boreal forest species at the five Saskatchewan tower sites during the 1994 Boreal Ecosystem-Atmosphere Study. Journal of Geophysical Research: Atmospheres 102, 28831-28844. Abstract only.
- [Ocheltree 2012](https://doi.org/10.1111/j.1365-3040.2011.02470.x). T. W. Ocheltree, J. B. Nippert, P. V. V. Prasad. Changes in stomatal conductance along grass blades reflect changes in leaf structure. Plant, Cell and Environment 35, 1040-1049. Abstract only; qualitative.
- [Rees 2004](https://doi.org/10.1016/j.rse.2003.12.009). W. G. Rees and others. Reflectance spectra of subarctic lichens between 400 and 2400 nm. Remote Sensing of Environment 90, 281-292. Not read; pointer only.
- [Schraik 2023](https://doi.org/10.1016/j.agrformet.2023.109564). D. Schraik, D. Wang, A. Hovi, M. Rautiainen. Quantifying stand-level clumping of boreal, hemiboreal and temperate European forest stands using terrestrial laser scanning. Agricultural and Forest Meteorology 339, 109564. Abstract only.
- [Schrader 2021](https://doi.org/10.1093/aob/mcab078). J. Schrader, P. Shi, D. L. Royer, D. J. Peppe, R. V. Gallagher, Y. Li, R. Wang, I. J. Wright. Leaf size estimation based on leaf length, width and shape. Annals of Botany 128, 395-406. Table 1 read.
- [Wei 2019](https://doi.org/10.1016/j.rse.2019.111296). S. Wei, H. Fang, C. B. Schaaf, L. He, J. M. Chen. Global 500 m clumping index product derived from MODIS BRDF data (2001-2017). Remote Sensing of Environment 232, 111296. Abstract only.

DOIs validated via Crossref on 2026-11-28.
