# ecosys root uptake kinetics: literature bounds for UPMX*, UPKM* and UPMN* (plant-type file records 10-12)

**Author:** Jing Tao with Claude
**Date:** 2026-11-28
**Scope:** one part of the parameter-bounds literature review for the ecosys land model (R. F. Grant, Fortran 77), feeding the model-level record `models/ecosys/reference_bounds/`. Method: the repository skill `.claude/skills/literature-review/SKILL.md`, parameter-bounds mode.
**Parameters:** the nine root nutrient-uptake parameters read from records 10 to 12 of the plant-type file (`readq.f:154-156`): maximum uptake rates UPMXZH, UPMXZO, UPMXPO; Michaelis-Menten constants UPKMZH, UPKMZO, UPKMPO; minimum concentrations for uptake UPMNZH, UPMNZO, UPMNPO, for ammonium (NH4), nitrate (NO3) and dihydrogen phosphate (H2PO4).
**Source tree read:** `f77src/ecosys_core/` of the ecosys source at commit `8e15619` (`readq.f`, `startq.f`, `uptake.f`, `grosub.f`, `hour1.f`, `solute.f`, `nitro.f`, `wthr.f`), the extracted ecosys documentation the ecosys model description `ecosys_documentation.pdf` at the root of the ecosys source tree (page numbers are the PDF's) (Appendix C table), and the shipped plant-type values `shipped_plant_type_values.tsv` in this folder.

## 1. Summary

All windows are in the model's own units, verified in the source (Section 2): maxima in g N or g P per m2 of root (or mycorrhizal) SURFACE per hour at the 25 C reference of the root temperature function and at the 5 % root-protein reference; constants and minima in g N or g P per m3 of soil water.

| parameter | shipped value (8 types) | derived window, all plant types | cold-biome window | central | shipped value inside? | main evidence |
|---|---|---|---|---|---|---|
| UPMXZH | 0.005 (moss 0.0005, lichen 0) | 0.001 to 0.015 g N m-2 h-1 | 0.001 to 0.012 | 0.004 | yes, near the centre (moss and lichen: provisional) | [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2) via [Zhu 2016](https://doi.org/10.1002/2016jg003554); [Marion 1990](https://doi.org/10.1111/j.1600-0587.1990.tb00588.x); [Kronzucker 1996](https://doi.org/10.1104/pp.110.3.773); [Brix 2002](https://doi.org/10.1093/jxb/erf106) |
| UPMXZO | 0.005 (moss 0.0005, lichen 0) | 0.0005 to 0.012 g N m-2 h-1 (weakly constrained) | needleleaf: 0.0001 to 0.002 | 0.003 | yes for broadleaf and graminoid; above the needleleaf window | [Kronzucker 1995](https://doi.org/10.1104/pp.109.1.319); [Brix 2002](https://doi.org/10.1093/jxb/erf106); [Zerihun 2001](https://doi.org/10.1046/j.1365-2486.2001.00384.x) |
| UPMXPO | 0.001 (all 8, including moss and lichen) | 0.0004 to 0.008 g P m-2 h-1 | same window (no direct cold per-area data) | 0.002 | yes, lower third | [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5); [Kelly 2001](https://doi.org/10.1093/forestscience/47.3.397) |
| UPKMZH | 0.40 | 0.06 to 3.5 g N m-3 (4 to 250 µM) | 0.28 to 3.5 (20 to 250 µM) | 0.4 (cold: 1.0) | yes | [Kronzucker 1996](https://doi.org/10.1104/pp.110.3.773); [Jongbloed 1991](https://doi.org/10.1111/j.1399-3054.1991.tb00116.x); [Marion 1990](https://doi.org/10.1111/j.1600-0587.1990.tb00588.x); [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2) |
| UPKMZO | 0.35 | 0.06 to 1.4 g N m-3 (4 to 100 µM) | 0.21 to 1.4 (white spruce) | 0.35 | yes | [Kronzucker 1995](https://doi.org/10.1104/pp.109.1.319); [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) |
| UPKMPO | 0.075 (documentation: 0.125) | 0.028 to 0.51 g P m-3 (0.9 to 16.4 µM); upper end 1.3 only if high-concentration assays are trusted | 0.074 to 0.51 (Scots pine) | 0.12 | yes, both 0.075 and 0.125 | [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5); [Van Tichelen 2000](https://doi.org/10.1034/j.1399-3054.2000.110113.x) |
| UPMNZH | 0.0125 | 0.006 to 0.06 g N m-3 (0.4 to 4 µM) | no cold data | 0.0125 | yes | [Brix 2002](https://doi.org/10.1093/jxb/erf106); [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) |
| UPMNZO | 0.03 | 0.015 to 0.06 g N m-3 (1.1 to 4.3 µM) | no cold data | 0.03 | yes, centre | [Warncke 1974](https://doi.org/10.2134/jeq1974.00472425000300010009x); [Brix 2002](https://doi.org/10.1093/jxb/erf106); [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) |
| UPMNPO | 0.002 | 0.002 to 0.03 g P m-3 (0.065 to 1 µM) | 0.002 to 0.03 (Scots pine) | 0.008 | at the lower edge; defensible only through the mycorrhizal pathway | [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5); [Van Tichelen 2000](https://doi.org/10.1034/j.1399-3054.2000.110113.x) |

Three findings matter beyond the individual windows. First, the reader's comment in `readq.f:150-152` labels UPKM* and UPMN* "uM", but the source compares them directly with concentrations held in g per m3 of water, so they are g N or g P per m3, and the documentation's table agrees. Second, the maxima are per unit ROOT SURFACE area, which is the unit of Barber-type mechanistic uptake studies, so for P they can be bounded directly from measured per-area values rather than kept provisional as the EcoSIM sister review did. Third, ecosys computes root surface from root carbon with its own geometry, which gives a model-consistent way to convert per-root-mass Vmax values (the usual unit of physiological and arctic studies) into UPMX* (Section 2.4).

## 2. Model definition, verified in the source

### 2.1 How the nine parameters enter the uptake calculation

The plant-type file supplies one value of each parameter for roots (`N=1`, `readq.f:154-156`), and `startq.f:337-345` copies the same nine values to the mycorrhizal population (`N=2`), whose radius is fixed at 5.0e-6 m (`startq.f:334-335`). So every window below applies to both roots and mycorrhizal hyphae.

For each root or mycorrhizal population in each rooted layer, the potential uptake per plant is (`uptake.f:1999-2001`, NH4 in the non-band zone; NO3 `uptake.f:2158-2160`; H2PO4 `uptake.f:2337-2339`; HPO4 uses $0.1\,U_{PMXPO}$, `uptake.f:2478-2479`):

$$U_{MXP} = U_{PMXZH} \cdot A_{RTARP} \cdot F_{WSRT} \cdot f_{T4} \cdot V_{L} \cdot \min(F_{CUP}, F_{ZUP}), \qquad U_{MX} = U_{MXP} \cdot W_{FR}$$

with $A_{RTARP}$ the root surface area per plant, $F_{WSRT}$ the root protein factor, $f_{T4}$ (TFN4) the root temperature function, $V_L$ the fraction of soil volume in the non-band or band zone, $F_{CUP}$ the limitation by nonstructural carbon available for active-uptake respiration, $F_{ZUP}$ (or $F_{PUP}$ for P) product inhibition by root nonstructural N or P, and $W_{FR}$ the oxygen constraint.

The actual uptake $U$ is the smaller root of a quadratic (`uptake.f:2018-2026`; NO3 and P analogues at `uptake.f:2179`, `2258`, `2356-2362`, `2499`): $U^2 + B\,U + C = 0$ with $X = (D + R_{MF})\,C_s$, $Y = D\,C_{min}$, $B = -U_{MX} - D\,K_m - X + Y$ and $C = (X - Y)\,U_{MX}$, where $C_s$ is the soil-solution concentration, $D$ the radial diffusion conductance and $R_{MF}$ the mass-flow term. Writing transport to the root as $U = X - D\,C_r$ (so $C_r$ is the concentration at the root surface) and active uptake as

$$U = U_{MX}\,\frac{C_r - C_{min}}{K_m + C_r - C_{min}}$$

and eliminating $C_r$ gives exactly this quadratic. So ecosys uses the Nielsen and Barber-Cushman form of the uptake kinetics, in which $K_m$ is defined relative to the concentration above $C_{min}$, and the three parameter groups map one to one onto the Barber-Cushman parameters $I_{max}$ (per root surface), $K_m$ and $C_{min}$. Uptake is gated off when $C_s \le C_{min}$ (`uptake.f:1984-1985`), and the amount available is reduced by $C_{min}$ times the water volume (`uptake.f:2026-2027`).

### 2.2 Units

- **RTARP is root surface area per plant.** `grosub.f:6144-6151`: `RTAR = 6.283*RRAD1*RTLGX + 6.283*RRAD2*RTLGL` (lateral surface $2\pi r L$ of primary and secondary roots, radius in m, length in m) and `RTARP = RTAR/PP`. The comment at `uptake.f:1993` says "RTARP=root surface area per plant from grosub.f". UPMX* times RTARP gives g per plant per hour, so **UPMX* is g N or g P per m2 of root (or hyphal) surface per hour**, not per m2 of ground.
- **The concentrations are g per m3 of water.** `hour1.f:1642-1665`: `CNH4S = ZNH4S/(VOLW*VLNH4)`, `CNO3S = ZNO3S/(VOLW*VLNO3)`, `CH2P4 = H2PO4/(VOLW*VLPO4)`. ZNH4S and ZNO3S are in g N (`solute.f:3209` and `3296` divide them by 14.0 to get mol), H2PO4 is in g P (`hour1.f:1665-1668` multiplies only the mol-based ion pairs by 31.0 before adding H1PO4 and H2PO4), and VOLW is the water volume in m3. In the quadratic, $K_m$ and $C_{min}$ are added to and subtracted from $C_s$ with no conversion, so **UPKM* and UPMN* are g N or g P per m3 of water**, despite the "uM" in the `readq.f:150-152` comment. The microbial kinetics block uses the same convention explicitly ("g N m-2 h-1, g N m-3", `nitro.f:108-113`).
- **Documentation agrees.** The Appendix C table of `ecosys_documentation.txt` gives KNH4 0.40 g N m-3, KNO3 0.35 g N m-3, KPO4 0.125 g P m-3, [NH4+mn] 0.0125 g N m-3, [NO3-mn] 0.03 g N m-3, [H2PO4-mn] 0.002 (labelled "g N m-3", a typo for g P), and U'NH4 = U'NO3 = U'PO4 = 5.0e-3 "g N m-2 h-1" (again "g N" for the P row), all cited to Barber and Silberbush (1984) ([Barber 1984](https://doi.org/10.2134/asaspecpub49.c4)). These are Grant's model choices citing a review chapter, not measurements. The shipped files differ from the documentation in two places: UPMXPO is 0.001, not 5e-3, and UPKMPO is 0.075, not 0.125.

Conversions used throughout: 1 µM NH4-N or NO3-N = 0.014007 g N m-3; 1 µM P = 0.030974 g P m-3; 1 pmol cm-2 s-1 = 1e-12 x 1e4 x 3600 mol m-2 h-1 = 3.6e-5 mol m-2 h-1, which is 5.04e-4 g N m-2 h-1 or 1.115e-3 g P m-2 h-1; 1 µmol cm-2 h-1 = 0.140 g N m-2 h-1 or 0.310 g P m-2 h-1. On these bases the shipped values are: UPMXZH 0.005 = 9.9 pmol cm-2 s-1; UPMXPO 0.001 = 0.90 pmol cm-2 s-1; UPKMZH 0.40 = 28.6 µM; UPKMZO 0.35 = 25.0 µM; UPKMPO 0.075 = 2.42 µM (documentation 0.125 = 4.04 µM); UPMNZH 0.0125 = 0.89 µM; UPMNZO 0.03 = 2.14 µM; UPMNPO 0.002 = 0.065 µM.

### 2.3 The reference state of UPMX*: temperature and protein

- **Temperature.** `uptake.f:957-963`: $f_{T4} = \exp(25.229 - 62500/(R T'))/A$ with $T' = T_s + \mathrm{OFFST}$ in K and $A = 1 + \exp((197500 - 710\,T')/(R T')) + \exp((710\,T' - 222500)/(R T'))$; the comment calls it "temperature function for canopy, root growth (25 oC = 1)". Evaluated: $f_{T4}$ = 1.000 at 25 C, 0.651 at 20 C, 0.403 at 15 C, 0.219 at 10 C, 0.083 at 5 C, 1.458 at 30 C (OFFST = 0). The thermal-adaptation offset is OFFST = 2.667 (2.5 - ZTYP) C (`startq.f:283`, updated in `wthr.f:370`); the shipped ZTYPI of 0 to 1.5 give OFFST of 6.7 to 2.7 C. For a cold-zone type, UPMX* is therefore the rate at a soil temperature of 25 - OFFST, that is 18.3 to 22.3 C, and at 10 C soil such a type runs at $f_{T4}$ = 0.36 to 0.48 of UPMX*. A measured Imax at temperature T is converted to the parameter by dividing by $f_{T4}(T)$ when the source temperature is known.
- **Protein.** `uptake.f:1031-1046`: $F_{WSRT}$ = (root protein concentration)/0.05, with the protein concentration capped at CWSRT = min(2.5 CNRT, 25 CPRT) (`startq.f:74-75`). For the shipped CNRT and CPRT this cap is 0.05 (0.0625 for `gr3s62`), so UPMX* is the rate at the 5 % protein reference and the realised maximum is at most 1.0 (1.25 for `gr3s62`) times UPMX*. Measured Imax on nutrient-starved or N-deprived plants (common in kinetics assays) is an up-regulated capacity, which argues for reading measured values as upper-half rather than central estimates.

### 2.4 Model-consistent conversion of per-mass Vmax

ecosys grows root length from root carbon with a specific length `RTLG1X = DMVL/(π r²)` and `DMVL = 1.0e-6/(0.05 (1 - PORT))` m3 per g C (`startq.f:358-359`). The surface per gram of root carbon is therefore $2\,\mathrm{DMVL}/r = 2\times10^{-6}/(0.05\,(1-\mathrm{PORT})\,r)$ m2 g C-1. With the shipped PORT = 0.05 (0.25 for `bspruce2*`, 0 for moss and lichen) this is 0.42 m2 g C-1 for the secondary-root radius r = 1e-4 m and 0.17 m2 g C-1 for the primary-root radius r = 2.5e-4 m. Taking a root carbon fraction of 0.45 g C per g dry weight (an assumption, stated so the arithmetic can be redone), the model's specific root area is about 760 to 1900 cm2 per g root dry weight (DW), which brackets the 800 cm2 g-1 DW that [Zhu 2016](https://doi.org/10.1002/2016jg003554) used for tundra roots. For a fresh-weight (FW) basis the cylinder geometry with tissue density 1 g cm-3 gives $2/(r\rho)$ = 80 to 200 cm2 g-1 FW for r = 0.25 to 0.1 mm. A per-mass Vmax $V$ (µmol g-1 h-1) maps to the parameter as

$$U_{PMX} = \frac{V}{\mathrm{SRA}}\times 10^{-6}\times 10^{4}\times M \quad [\mathrm{g\ m^{-2}\ h^{-1}}]$$

with SRA in cm2 g-1 and $M$ = 14.007 or 30.974. This is the conversion under which the calibrated parameter reproduces the measured per-mass uptake inside the model, because ecosys derives RTARP from root carbon with the same geometry.

## 3. Maximum uptake rates

### 3.1 UPMXZH: maximum NH4 uptake rate

**Physical meaning and units.** The maximum active NH4 influx across a unit of root or hyphal surface when NH4 at the surface is non-limiting, at the 25 C reference of $f_{T4}$, 5 % root protein, and no carbon or product limitation. Units g N m-2 (root surface) h-1. Shipped: 0.005 for all vascular types, 0.0005 for `moss62`, 0 for `lich62`.

**What the literature measures and how it maps.** Barber-type depletion studies report Imax per root surface (mol cm-2 s-1), which maps directly (x 5.04e-4 per pmol cm-2 s-1). Physiological tracer studies (13N, 15N, methylamine) report Vmax per gram of root and map through Section 2.4. For NH4 I found no accessible per-area Barber-type crop value: [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) measured NH4 and NO3 influx per unit root in maize, but its abstract gives no Imax number and the paper is paywalled. The arctic value of [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2) is per root surface and maps directly.

**Reported values.**

| value as reported | units as reported | converted, g N m-2 h-1 | species, plant type | biome, conditions | citation |
|---|---|---|---|---|---|
| 0.35e-6 (range 0.5e-7 to 0.5e-6) | g N cm-2 root surface h-1 | 3.5e-3 (5e-4 to 5e-3), x 1e4 | Eriophorum (tussock sedge) | arctic Alaska; Michaelis-Menten fit to NH4 uptake in cuvettes of increasing concentration; temperature not given in the secondary source | [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2), values as quoted by [Zhu 2016](https://doi.org/10.1002/2016jg003554) (secondary; Leadley not read) |
| 22.1 | µmol h-1 g-1 root (DW assumed for excised roots; the abstract gives "g-1") | 1.6e-3 to 4.1e-3 (SRA 760 to 1900 cm2 g-1 DW) | Eriophorum vaginatum, field-grown excised roots | arctic tundra, 5 to 20 C, "no consistent temperature effect" | [Marion 1990](https://doi.org/10.1111/j.1600-0587.1990.tb00588.x) (abstract only) |
| 1.9 to 2.4 (HATS, high-affinity transport system) | µmol g-1 h-1 (FW, the authors' laboratory convention; the abstract gives only "g-1") | 1.3e-3 to 4.2e-3 (SRA 80 to 200 cm2 g-1 FW); 1.4e-4 to 4.4e-4 if the basis were DW | Picea glauca (white spruce) seedlings, N-deprived | boreal conifer, solution culture | [Kronzucker 1996](https://doi.org/10.1104/pp.110.3.773) (abstract only) |
| 30.9 (at pH 6.5) | µmol h-1 g-1 root DW | 2.3e-3 to 5.7e-3 (SRA 760 to 1900) | Typha latifolia | wetland graminoid, hydroponics | [Brix 2002](https://doi.org/10.1093/jxb/erf106) (abstract only) |

Supporting, unquantified: arctic species all had higher Vmax for NH4 (measured with methylamine) than for any amino acid, and deciduous shrubs had higher uptake than evergreen shrubs ([Kielland 1994](https://doi.org/10.2307/1940891), abstract only); NH4 uptake capacity of temperate tree seedlings was higher than NO3 capacity and correlated with relative growth rate ([Zerihun 2001](https://doi.org/10.1046/j.1365-2486.2001.00384.x)). For the temperature conversion, the high-affinity NH4 influx of rice had a Q10 above 2.4 between 5 and 10 C ([Wang 1993](https://doi.org/10.1104/pp.103.4.1259), abstract only), consistent with the steep ecosys $f_{T4}$, whereas field-grown E. vaginatum roots showed no consistent temperature effect over 5 to 20 C ([Marion 1990](https://doi.org/10.1111/j.1600-0587.1990.tb00588.x)).

**Derived bound.** Window **0.001 to 0.015 g N m-2 h-1**, central **0.004**. Rationale: the four independent studies give 1.3e-3 to 5.7e-3 at their measurement temperatures (Leadley's within-study range extends to 5e-4), with study centres of 2.5e-3 to 4e-3; the lower bound sits at the low end of the central values, and the upper bound allows for referencing cold-measured or room-temperature values to 25 C (5.8e-3 / $f_{T4}$(15 C) = 5.8e-3 / 0.40 = 0.0145). Cold-biome window **0.001 to 0.012**, central 0.004: the tundra measurements are 5e-4 to 5e-3 at field temperatures; if ecosys's Arrhenius form applies, a cold-zone type at 10 C soil runs at $f_{T4}$ = 0.36 to 0.48, so the 25 C-referenced parameter could be up to about 0.01 to 0.012, while the temperature insensitivity found by Marion and Kummerow argues for the measured values themselves. The shipped 0.005 sits inside both windows. **Moss (0.0005) and lichen (0): keep provisional.** No per-area cryptogam NH4 kinetics were found; ecosys gives these types a rhizoid-scale radius (RRAD2M = 5e-6 m), for which the per-area mapping above does not obviously hold.

### 3.2 UPMXZO: maximum NO3 uptake rate

**Physical meaning and units.** As UPMXZH, for NO3 (`uptake.f:2158-2160`). Units g N m-2 (root surface) h-1. Shipped: equal to UPMXZH for every type (0.005; moss 0.0005; lichen 0).

**What the literature measures and how it maps.** As for NH4. The Barber-lineage NO3 studies ([Warncke 1974](https://doi.org/10.2134/jeq1974.00472425000300010009x), [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x)) report NO3 influx per unit root, but their abstracts give only concentrations, not Imax numbers, and the papers are paywalled.

**Reported values.**

| value as reported | units as reported | converted, g N m-2 h-1 | species, plant type | biome, conditions | citation |
|---|---|---|---|---|---|
| 0.1 (constitutive HATS, uninduced) to 0.7 (induced, combined saturable systems) | µmol g-1 h-1 (FW convention, see 3.1) | 7.0e-5 to 1.2e-3 (SRA 80 to 200 cm2 g-1 FW); 7e-6 to 1.3e-4 if DW | Picea glauca seedlings | boreal conifer | [Kronzucker 1995](https://doi.org/10.1104/pp.109.1.319) (abstract only) |
| 31.7 (at pH 5.0) | µmol h-1 g-1 root DW | 2.3e-3 to 5.8e-3 (SRA 760 to 1900) | Typha latifolia | wetland graminoid | [Brix 2002](https://doi.org/10.1093/jxb/erf106) (abstract only) |

Supporting, unquantified: white spruce has "much higher uptake capacity for NH4 than for NO3" ([Kronzucker 1996](https://doi.org/10.1104/pp.110.3.773)); six temperate tree species had higher Vmax for NH4 than for NO3, with larger interspecific differences for NO3 ([Zerihun 2001](https://doi.org/10.1046/j.1365-2486.2001.00384.x)); arctic species of mesic and xeric habitats can take up and assimilate NO3 ([Atkin 1996](https://doi.org/10.1111/j.1365-3040.1996.tb00404.x)).

**Derived bound.** Window **0.0005 to 0.012 g N m-2 h-1**, central **0.003**, **weakly constrained** (two quantitative studies). Rationale: Typha's NO3 capacity equals its NH4 capacity, while conifers sit one to two orders of magnitude lower; the upper bound mirrors UPMXZH's temperature allowance. For needleleaf types use **0.0001 to 0.002**. The shipped 0.005 is inside the general window but above the needleleaf window, and setting UPMXZO = UPMXZH is contradicted by every woody-plant study found; a calibration should sample UPMXZO at or below UPMXZH for woody types.

### 3.3 UPMXPO: maximum H2PO4 uptake rate

**Physical meaning and units.** The maximum active H2PO4 influx per unit root or hyphal surface (`uptake.f:2337-2339`); HPO4 uptake uses 0.1 UPMXPO (`uptake.f:2478-2479`). Units g P m-2 (root surface) h-1. Shipped: 0.001 for all 8 types, including moss and lichen (which have zero N maxima).

**What the literature measures and how it maps.** Barber-type depletion of P from solution by intact plants gives Imax per root surface directly; 1 pmol cm-2 s-1 = 1.115e-3 g P m-2 h-1.

**Reported values.**

| value as reported | units as reported | converted, g P m-2 h-1 | species, plant type | biome, conditions | citation |
|---|---|---|---|---|---|
| 3.83 to 6.59 (V4 and V7 stages); 1.25 to 1.91 (V12); 0.42 to 1.14 (R1 to R6) | pmol cm-2 s-1 per root surface area (four hybrids, 1952 to 2023 releases) | 4.3e-3 to 7.3e-3; 1.4e-3 to 2.1e-3; 4.7e-4 to 1.3e-3 | Zea mays | crop; sand-culture hydroponics, grow room 22 C night and 35 C day, uptake-solution temperature not stated | [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) (full text read, Table 5) |
| 5.5e-6 | µmol cm-2 s-1 | 6.1e-3 (= 5.5 pmol cm-2 s-1) | Acer rubrum seedlings | temperate deciduous tree; intact-seedling depletion | [Kelly 2001](https://doi.org/10.1093/forestscience/47.3.397) (abstract only) |
| 21.6 to 26.5 (back-calculated by Ampong et al. from Vmax per root DW; my own back-calculation from Tables 1 and 2 gives about 23) | pmol cm-2 s-1 | 0.024 to 0.030 at 30 C; 0.0165 to 0.020 after dividing by $f_{T4}$(30 C) = 1.46 | Zea mays, six varieties, P-starved 24 h | crop; depletion from 260 µM P, 30 C | [Machado 2004](https://doi.org/10.1590/s0103-90162004000100012) (full text read), back-calculation in [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) |

[Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) argue that the high initial concentration in [Machado 2004](https://doi.org/10.1590/s0103-90162004000100012) violates the conditions for a reliable estimate, which explains its 5-fold higher Imax and 16-fold higher Km; they also show that per-area Imax falls steeply with plant age, and that it was higher than the older values of Jungk and Barber (1975) at comparable ages. The cold-biome evidence is qualitative: cold-origin ecotypes of marsh plants have higher P absorption capacity at a given measurement temperature and lower temperature sensitivity ([Chapin 1974](https://doi.org/10.2307/1935449), abstract only), and P absorption of excised tundra and taiga roots "was not strongly reduced at low temperature", with an optimum near 20 C in E. vaginatum ([Chapin 1982](https://doi.org/10.1111/j.1600-0587.1982.tb01032.x), abstract only). Neither abstract gives a per-area number.

**Derived bound.** Window **0.0004 to 0.008 g P m-2 h-1**, central **0.002** (the geometric midpoint of the direct per-area measurements). Rationale: the window spans the direct per-area measurements made at low initial concentrations, from mature-stage maize roots to young maize and red maple seedlings; the high-concentration value is excluded on Ampong et al.'s methodological argument, and would extend the upper end to about 0.02 only if trusted. Cold-biome window: the same, with no direct cold per-area data; Chapin's results say that cold adaptation raises capacity at a given temperature, which ecosys represents through OFFST rather than through UPMXPO. The shipped 0.001 sits inside, in the lower third, matching mature-root (R1 to R6) values; the documentation's 5e-3 also sits inside, matching young-root values.

## 4. Michaelis-Menten constants

A general caveat for all three: ecosys's $K_m$ is defined relative to $C - C_{min}$ (Section 2.1), while most physiological studies fit $V C/(K_m + C)$. The two coincide when $C_{min} \ll K_m$, which holds for NH4 and NO3; for P, where $K_m$ is 1 to 16 µM and $C_{min}$ 0.2 to 1 µM, the difference can be 10 to 50 %.

### 4.1 UPKMZH: Michaelis-Menten constant for NH4 uptake

**Physical meaning and units.** The NH4 concentration above $C_{min}$ at the root surface at which active uptake is half of its maximum. Units g N m-3 of water (Section 2.2). Shipped: 0.40 (28.6 µM) for all types.

**What the literature measures and how it maps.** Km in µM (µmol L-1) times 0.014007 gives g N m-3. Assays on excised roots over 0 to 250 µM can mix the high- and low-affinity systems, which inflates the apparent Km; tracer studies separate them.

**Reported values.**

| value as reported | units | converted, g N m-3 | species, plant type | biome, conditions | citation |
|---|---|---|---|---|---|
| 20 to 40 (HATS) | µM | 0.28 to 0.56 | Picea glauca seedlings | boreal conifer | [Kronzucker 1996](https://doi.org/10.1104/pp.110.3.773) (abstract only) |
| 6, 35, 55 | µM | 0.084, 0.49, 0.77 | ectomycorrhizal fungi Laccaria bicolor, Lactarius rufus, Lactarius hepaticus (from Douglas-fir stands) | temperate conifer forest; pure fungal cultures | [Jongbloed 1991](https://doi.org/10.1111/j.1399-3054.1991.tb00116.x) (abstract only) |
| 191 | µM | 2.68 | Eriophorum vaginatum, field-grown excised roots | arctic tundra, 5 to 20 C | [Marion 1990](https://doi.org/10.1111/j.1600-0587.1990.tb00588.x) (abstract only) |
| 1.4 (range 0.7 to 3.5) | g N m-3 | 1.4 (0.7 to 3.5), equal to 100 µM (50 to 250) | Eriophorum (tussock sedge) | arctic Alaska | [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2) as quoted by [Zhu 2016](https://doi.org/10.1002/2016jg003554) (secondary) |
| influx saturated above 21 µM N and ceased at 4 µM, for NH4 and NO3 | µM | implies $K_m \lesssim$ 4 µM above $C_{min}$ (my inference: if influx at 21 µM is at least 80 % of the maximum, then 17/($K_m$ + 17) ≥ 0.8), about 0.06 | Zea mays, 15 to 58 days old | crop; growth chamber | [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) (abstract only) |

Context: across 77 studies, microorganisms had lower Km for NH4, NO3 and amino acids than roots ([Kuzyakov 2013](https://doi.org/10.1111/nph.12235), abstract only); [Zhu 2016](https://doi.org/10.1002/2016jg003554) quote the microbial Km from that analysis as 0.67 g N m-3 (0.39 to 0.95).

**Derived bound.** Window **0.06 to 3.5 g N m-3** (4 to 250 µM), central **0.4**. Cold-biome window **0.28 to 3.5** (20 to 250 µM: boreal spruce, ectomycorrhizal fungi, arctic sedge), central **1.0** (geometric midpoint). Rationale: the lower end rests on maize and the most affine ectomycorrhizal fungus; the upper end on the arctic excised-root and cuvette assays, whose Km may include low-affinity uptake. The shipped 0.40 sits inside both windows, at the lower quarter of the cold window. Because ecosys applies one Km to roots and mycorrhizae, the fungal values argue against moving it far above 0.5 for mycorrhizal types.

### 4.2 UPKMZO: Michaelis-Menten constant for NO3 uptake

**Physical meaning and units.** As UPKMZH, for NO3. Units g N m-3. Shipped: 0.35 (25.0 µM).

**Reported values.**

| value as reported | units | converted, g N m-3 | species | conditions | citation |
|---|---|---|---|---|---|
| about 15 (constitutive HATS); about 100 (NO3-inducible HATS) | µM | 0.21; 1.40 | Picea glauca seedlings | boreal conifer | [Kronzucker 1995](https://doi.org/10.1104/pp.109.1.319) (abstract only) |
| saturation above 21 µM N, cessation at 4 µM (NH4 and NO3 runs) | µM | $K_m \lesssim$ 0.06 (inference, see 4.1) | Zea mays | crop | [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) (abstract only) |

Barley NO3 influx was saturable below 1 mM with Vmax and Km depending on induction ([Siddiqi 1990](https://doi.org/10.1104/pp.93.4.1426)), and Typha's NO3 half-saturation constant rose with pH ([Brix 2002](https://doi.org/10.1093/jxb/erf106)); neither abstract gives Km numbers.

**Derived bound.** Window **0.06 to 1.4 g N m-3** (4 to 100 µM), central **0.35**; boreal (white spruce) **0.21 to 1.4**. Thin: two quantitative sources. The shipped 0.35 sits inside, between the constitutive and inducible high-affinity systems.

### 4.3 UPKMPO: Michaelis-Menten constant for H2PO4 uptake

**Physical meaning and units.** As above, for H2PO4 (`uptake.f:2350-2360`, where $B = -U_{MX} - D_{H2P} K_m - X + Y$ with $X = (D_{H2P} + R_{MF})\,C_{H2P4}$). Units g P m-3. Shipped: 0.075 (2.42 µM); documentation 0.125 (4.04 µM).

**Reported values.**

| value as reported | units | converted, g P m-3 | species, plant type | conditions | citation |
|---|---|---|---|---|---|
| 0.90 to 2.45 (V4, V7); 2.63 to 7.92 (V12 to R6) | µM | 0.028 to 0.076; 0.081 to 0.245 | Zea mays, four hybrids | crop; low initial P (1 mg L-1 at V7) | [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) (full text, Table 5) |
| 7.8 to 16.4 (non-mycorrhizal); 2.4 to 7.2, 5.1 to 12.3, 4.6 to 10.1 (with Paxillus involutus, Suillus bovinus, Thelephora terrestris) | µM | 0.24 to 0.51; 0.074 to 0.38 | Pinus sylvestris seedlings, P-limited | boreal conifer; depletion over 160 to 0.2 µM | [Van Tichelen 2000](https://doi.org/10.1034/j.1399-3054.2000.110113.x) (abstract only) |
| 15.0 | printed as µmol mL-1 (that would be 15 mM, implausible; read as µM) | 0.46 if µM | Acer rubrum seedlings | temperate tree | [Kelly 2001](https://doi.org/10.1093/forestscience/47.3.397) (abstract only; unit flagged) |
| 20 to 41 (group means 29.4 and 37.9) | µmol L-1 | 0.62 to 1.27 | Zea mays, six varieties | 30 C, initial 260 µM P (high-concentration design) | [Machado 2004](https://doi.org/10.1590/s0103-90162004000100012) (full text) |
| 2.59e-2 | mM | 0.80 (25.9 µM) | Capsicum chinense | horticultural; initial 0.01 to 1 mM P | [Yam-Chimal 2022](https://doi.org/10.3390/agriculture12091389) (abstract only) |

At low temperature, roots of marsh plants showed higher affinity for phosphate than at warm temperature ([Chapin 1974](https://doi.org/10.2307/1935449)).

**Derived bound.** Window **0.028 to 0.51 g P m-3** (0.9 to 16.4 µM), central **0.12** (geometric midpoint, which coincides with the documentation's 0.125). The two high-concentration designs (0.62 to 1.27) are reported but excluded on the methodological argument of [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5); trusting them would raise the upper end to about 1.3. Boreal window (Scots pine, roots and ectomycorrhizal roots) **0.074 to 0.51**. Both 0.075 and 0.125 sit inside.

## 5. Minimum concentrations for uptake

### 5.1 UPMNZH: minimum NH4 concentration for uptake

**Physical meaning and units.** The concentration at the root surface below which net NH4 uptake is zero (the Barber $C_{min}$); also the gate on the soil concentration (`uptake.f:1984-1985`) and the residual left unavailable (`uptake.f:2026`). Units g N m-3. Shipped: 0.0125 (0.89 µM).

**Reported values.**

| value as reported | units | converted, g N m-3 | species | conditions | citation |
|---|---|---|---|---|---|
| about 0.8 (independent of pH) | mmol m-3 (= µM) | 0.011 | Typha latifolia | wetland graminoid, hydroponics | [Brix 2002](https://doi.org/10.1093/jxb/erf106) (abstract only) |
| 4 (influx ceased; NH4 and NO3 runs, little change with age) | µM N | 0.056 | Zea mays | crop | [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) (abstract only) |

**Derived bound.** Window **0.006 to 0.06 g N m-3** (0.4 to 4 µM), central **0.0125**. Rationale: two measurements, so the lower end is widened by a factor of 2 below the Typha value. No cold-biome data were found. The shipped 0.0125 sits inside and matches the Typha value within 10 %.

### 5.2 UPMNZO: minimum NO3 concentration for uptake

**Physical meaning and units.** As UPMNZH, for NO3. Units g N m-3. Shipped: 0.03 (2.14 µM).

**Reported values.**

| value as reported | units | converted, g N m-3 | species | conditions | citation |
|---|---|---|---|---|---|
| 1.7, 2.7, 2.4, 1.4; corn cultivars 2, 2, 4 | µM | 0.024, 0.038, 0.034, 0.020; 0.028, 0.028, 0.056 | forage sorghum, grain sorghum, soybean, bromegrass; Zea mays | crop and forage grass, solution culture | [Warncke 1974](https://doi.org/10.2134/jeq1974.00472425000300010009x) (abstract only) |
| about 2.8 | mmol m-3 | 0.039 | Typha latifolia | wetland graminoid | [Brix 2002](https://doi.org/10.1093/jxb/erf106) (abstract only) |
| 4 | µM N | 0.056 | Zea mays | crop | [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x) (abstract only) |

**Derived bound.** Window **0.015 to 0.06 g N m-3** (1.1 to 4.3 µM), central **0.03**. Rationale: eight values across six species span 1.4 to 4 µM; the window adds a small margin at both ends. No cold-biome data. The shipped 0.03 sits at the centre.

### 5.3 UPMNPO: minimum H2PO4 concentration for uptake

**Physical meaning and units.** As above, for H2PO4 (gate `uptake.f:2322-2323`, quadratic `2357`, residual `2364`). Units g P m-3. Shipped: 0.002 (0.065 µM), equal to the documentation.

**Reported values.**

| value as reported | units | converted, g P m-3 | species, plant type | conditions | citation |
|---|---|---|---|---|---|
| 0.22 to 1.00 (no difference among hybrids or stages) | µM | 0.0068 to 0.031 | Zea mays | crop, low initial P | [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) (full text, Table 5) |
| non-mycorrhizal plants depleted P to 1 to 2 µM in 18 h; ectomycorrhizal (P. involutus) to below 0.2 µM within 4 to 5 h | µM (depletion end points, upper bounds on Cmin) | at most 0.031 to 0.062; below 0.0062 | Pinus sylvestris | boreal conifer | [Van Tichelen 2000](https://doi.org/10.1034/j.1399-3054.2000.110113.x) (abstract only) |
| 0.001 | printed as µmol mL-1 (1 µM as printed; 0.001 µM if the unit is µmol L-1, as the Km unit suggests) | 0.031 or 3.1e-5 | Acer rubrum | temperate tree; described as uptake "at extremely low solution concentrations" | [Kelly 2001](https://doi.org/10.1093/forestscience/47.3.397) (abstract only; unit flagged) |
| 1.5 to 6.0 (high coefficient of variation) | µmol L-1 | 0.047 to 0.19 | Zea mays | high-concentration design, 30 C | [Machado 2004](https://doi.org/10.1590/s0103-90162004000100012) (full text; Table 1 extracted from the PDF in reversed character order, read with care) |

**Derived bound.** Window **0.002 to 0.03 g P m-3** (0.065 to 1 µM), central **0.008** (about 0.25 µM, the young-root maize value). Rationale: direct non-mycorrhizal root measurements give 0.007 to 0.031; ectomycorrhizal pine roots deplete below 0.006, and ecosys applies the same value to its mycorrhizal population, so the lower end is extended to the documented model value. The shipped 0.002 sits at the lower edge: inside only because of the mycorrhizal evidence. For a calibration of root-only uptake, a lower bound of about 0.005 is better supported.

## 6. Comparison with the EcoSIM sister review

The EcoSIM review (`models/ecosim/reference_bounds/bounds_literature_review_20260712.md`) found that EcoSIM's UPKMPO is in g P m-3 despite a "uM" unit label, adopted 1.5 to 35 µM (0.046 to 1.08 g P m-3), and kept the UPMX* maxima provisional because the published Vmax values it found were per root mass.

- **Unit basis: confirmed for ecosys** independently from its own source (Section 2.2), for all six concentration parameters, not just UPKMPO.
- **UPKMPO window: narrowed at the top, extended at the bottom.** The measurements found here span 0.9 to 16.4 µM in designs started at low concentration; values of 20 to 41 µM come from designs started at 260 µM to 1 mM, which [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) show inflate Km. The EcoSIM upper end of 35 µM therefore rests on that inflated class. I propose 0.028 to 0.51 g P m-3, with 1.3 as an extended upper end only if those designs are trusted.
- **UPMX*: no longer provisional for P, bounded for NH4.** UPMXPO is bounded from direct per-area Barber-type measurements ([Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5), [Kelly 2001](https://doi.org/10.1093/forestscience/47.3.397)). UPMXZH is bounded from one arctic per-area estimate plus per-mass values converted with ecosys's own root geometry (Section 2.4). UPMXZO remains weakly constrained.

## 7. Gaps and caveats

- **Abstract-only values.** Most values come from abstracts, because the full texts are paywalled (Wiley, Springer, JSTOR) and no paywall was bypassed. Full texts read: [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5) (Europe PMC open access), [Machado 2004](https://doi.org/10.1590/s0103-90162004000100012) (SciELO), [Zhu 2016](https://doi.org/10.1002/2016jg003554) (OSTI repository copy) and [Riley 2021](https://doi.org/10.1088/1748-9326/ac0e63) (open access). The Plant Physiology papers are in PMC, but the PMC pages returned a browser check to the automated fetch.
- **Fresh versus dry weight.** The white spruce Vmax values are read as per g FW, following the Glass laboratory's convention; the abstracts say only "g-1". If they were per g DW, the converted spruce maxima would be about 10 times lower and would sit below the UPMXZH window.
- **Leadley et al. species label.** [Zhu 2016](https://doi.org/10.1002/2016jg003554) attribute the per-area NH4 kinetics to Eriophorum angustifolium, citing [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2), whose title concerns E. vaginatum. Both are arctic tussock or wet-sedge Eriophorum; the values are reported here as Eriophorum, from the secondary source.
- **Kelly and Kelly units.** The P Km and Cmin are printed in µmol mL-1, which gives an implausible 15 mM Km; the values are read as µM and flagged.
- **Temperature referencing.** Most sources do not state the assay temperature in their abstracts. Barber-type assays were taken as near the 25 C reference, which is uncertain by roughly x 0.65 to x 1.5 over 20 to 30 C.
- **Cryptogams.** No usable N or P kinetics were found for mosses or lichens ([Kielland 1997](https://doi.org/10.1080/11956860.1997.11682379) exists but its abstract carries no numbers); the moss and lichen maxima are left provisional. The shipped files give lichen zero N maxima but the vascular P maximum, which is worth checking with the model's developers.
- **Context, not evidence.** [Riley 2021](https://doi.org/10.1088/1748-9326/ac0e63), an ecosys tundra application by Grant's group, models evergreen shrubs as having lower nutrient-acquisition capacity than deciduous shrubs, but its plant parameters are in a supplement that was not read; no values are taken from it.

## References

- [Ampong 2026](https://doi.org/10.1186/s12870-026-09577-5): Ampong K, Penn C, Camberato J, Quinn D, Zhang C, Reinhart K, Williams M. Phosphorus influx characteristics of maize at various growth stages. BMC Plant Biology 26.
- [Atkin 1996](https://doi.org/10.1111/j.1365-3040.1996.tb00404.x): Atkin OK. Reassessing the nitrogen relations of Arctic plants: a mini-review. Plant, Cell and Environment 19: 695-704.
- [Barber 1984](https://doi.org/10.2134/asaspecpub49.c4): Barber SA, Silberbush M. Plant root morphology and nutrient uptake. In: Roots, Nutrient and Water Influx, and Plant Growth, ASA Special Publication 49, pp. 65-87. (Cited by the ecosys documentation for its uptake parameters; not read.)
- [Brix 2002](https://doi.org/10.1093/jxb/erf106): Brix H, Dyhr-Jensen K, Lorenzen B. Root-zone acidity and nitrogen source affects Typha latifolia L. growth and uptake kinetics of ammonium and nitrate. Journal of Experimental Botany 53: 2441-2450.
- [Chapin 1974](https://doi.org/10.2307/1935449): Chapin FS. Morphological and physiological mechanisms of temperature compensation in phosphate absorption along a latitudinal gradient. Ecology 55: 1180-1198.
- [Chapin 1982](https://doi.org/10.1111/j.1600-0587.1982.tb01032.x): Chapin FS, Tryon PR. Phosphate absorption and root respiration of different plant growth forms from northern Alaska. Holarctic Ecology (Ecography) 5: 164-171.
- [Edwards 1976](https://doi.org/10.2134/agronj1976.00021962006800010005x): Edwards JH, Barber SA. Nitrogen uptake characteristics of corn roots at low N concentration as influenced by plant age. Agronomy Journal 68: 17-19.
- [Jongbloed 1991](https://doi.org/10.1111/j.1399-3054.1991.tb00116.x): Jongbloed RH, Clement JMAM, Borst-Pauwels GWFH. Kinetics of NH4+ and K+ uptake by ectomycorrhizal fungi. Effect of NH4+ on K+ uptake. Physiologia Plantarum 83: 427-432.
- [Kelly 2001](https://doi.org/10.1093/forestscience/47.3.397): Kelly JM, Kelly JK. Phosphorus and potassium uptake kinetics in red maple seedlings. Forest Science 47: 397-402.
- [Kielland 1994](https://doi.org/10.2307/1940891): Kielland K. Amino acid absorption by arctic plants: implications for plant nutrition and nitrogen cycling. Ecology 75: 2373-2383.
- [Kielland 1997](https://doi.org/10.1080/11956860.1997.11682379): Kielland K. Role of free amino acids in the nitrogen economy of arctic cryptogams. Écoscience 4: 75-79. (Cited only as a gap; no values used.)
- [Kronzucker 1995](https://doi.org/10.1104/pp.109.1.319): Kronzucker HJ, Siddiqi MY, Glass ADM. Kinetics of NO3- influx in spruce. Plant Physiology 109: 319-326.
- [Kronzucker 1996](https://doi.org/10.1104/pp.110.3.773): Kronzucker HJ, Siddiqi MY, Glass ADM. Kinetics of NH4+ influx in spruce. Plant Physiology 110: 773-779.
- [Kuzyakov 2013](https://doi.org/10.1111/nph.12235): Kuzyakov Y, Xu X. Competition between roots and microorganisms for nitrogen: mechanisms and ecological relevance. New Phytologist 198: 656-669.
- [Leadley 1997](https://doi.org/10.1890/0012-9615%281997%29067%5B0001%3Aamonub%5D2.0.co%3B2): Leadley PW, Reynolds JF, Chapin FS. A model of nitrogen uptake by Eriophorum vaginatum roots in the field: ecological implications. Ecological Monographs 67: 1-22. (Values taken from Zhu et al. 2016; not read.)
- [Machado 2004](https://doi.org/10.1590/s0103-90162004000100012): Machado CTT, Furlani AMC. Kinetics of phosphorus uptake and root morphology of local and improved varieties of maize. Scientia Agricola 61: 69-76.
- [Marion 1990](https://doi.org/10.1111/j.1600-0587.1990.tb00588.x): Marion GM, Kummerow J. Ammonium uptake by field-grown Eriophorum vaginatum roots under laboratory and simulated field conditions. Holarctic Ecology (Ecography) 13: 50-55.
- [Riley 2021](https://doi.org/10.1088/1748-9326/ac0e63): Riley WJ, Mekonnen ZA, Tang J, Zhu Q, Bouskill NJ, Grant RF. Non-growing season plant nutrient uptake controls Arctic tundra vegetation composition under future climate. Environmental Research Letters 16: 074047.
- [Siddiqi 1990](https://doi.org/10.1104/pp.93.4.1426): Siddiqi MY, Glass ADM, Ruth TJ, Rufty TW. Studies of the uptake of nitrate in barley. I. Kinetics of 13NO3- influx. Plant Physiology 93: 1426-1432.
- [Van Tichelen 2000](https://doi.org/10.1034/j.1399-3054.2000.110113.x): Van Tichelen KK, Colpaert JV. Kinetics of phosphate absorption by mycorrhizal and non-mycorrhizal Scots pine seedlings. Physiologia Plantarum 110: 96-103.
- [Wang 1993](https://doi.org/10.1104/pp.103.4.1259): Wang MY, Siddiqi MY, Ruth TJ, Glass ADM. Ammonium uptake by rice roots. II. Kinetics of 13NH4+ influx across the plasmalemma. Plant Physiology 103: 1259-1267.
- [Warncke 1974](https://doi.org/10.2134/jeq1974.00472425000300010009x): Warncke DD, Barber SA. Nitrate uptake effectiveness of four plant species. Journal of Environmental Quality 3: 28-30.
- [Yam-Chimal 2022](https://doi.org/10.3390/agriculture12091389): Yam-Chimal C, Ramírez-y-Avilés L, Navarro-Alberto J, Solorio-Sánchez F, Villanueva-Couoh E, Noh-Medina J. Kinetics of phosphorus uptake through roots of habanero pepper (Capsicum chinense Jacq. cv. Mayapán). Agriculture 12: 1389.
- [Zerihun 2001](https://doi.org/10.1046/j.1365-2486.2001.00384.x): Zerihun A, BassiriRad H. Interspecies variation in nitrogen uptake kinetic responses of temperate forest species to elevated CO2: potential causes and consequences. Global Change Biology 7: 211-222.
- [Zhu 2016](https://doi.org/10.1002/2016jg003554): Zhu Q, Iversen CM, Riley WJ, Slette IJ, Vander Stel HM. Root traits explain observed tundra vegetation nitrogen uptake patterns: implications for trait-based land models. Journal of Geophysical Research: Biogeosciences 121: 3101-3112.

DOIs validated via Crossref on 2026-11-28.
