# DVM-DOS-TEM bounds from the literature: moss leaf and shrub stem maintenance respiration intercepts

**Date:** 2026-12-01<br>
**Author:** Jing Tao with Claude Code<br>
**Model:** DVM-DOS-TEM at `a0d37bcb`<br>
**Asked by:** the case `DVM-DOS-TEM_Kougarok`, whose round 1 ended with both mosses' leaf intercepts `krb(0)` of plant types 7 and 8 and the deciduous shrub's stem intercept `krb(1)` of plant type 1 at their upper bounds (board items T13 and T11)

## What the parameter is, in the model's terms

Maintenance respiration of a compartment is $R_m = \min(0.10\,C,\ \max(0,\ k_r\,C\,f))$ per month, with $k_r = \exp(k_{ra} C + k_{rb})$ and $f = Q_{10}^{T/10}$, $Q_{10} = a_0 + a_1 T + a_2 T^2 + a_3 T^3$ from the `raq10a0..3` lines of `cmt_bgcvegetation.txt`, $T$ the month's air temperature (`src/Vegetation_Bgc.cpp:221`, `:883-892`, `:955-970` at `a0d37bcb`; the wiki's `03_vegetation_bgc/gpp_npp_and_respiration.md`, section 3). So $\exp(k_{rb})$ is the fraction of the compartment's carbon respired per month at 0 degC, $k_{ra} C$ being of order $10^{-3}$ at tundra carbon. A published rate converts to $k_{rb} = \ln(\text{fraction per month at 0 degC})$. With community type 5's coefficients $Q_{10}$ is 2.02 at 10 degC, so a $Q_{10}$ of 2.0 is used to bring a rate measured at another temperature to 0 degC; the sensitivity to that choice is given. The cap, 10 percent of the compartment's carbon a month, corresponds to $k_{rb} = -2.30$ at 0 degC.

Conversions: 1 mg CO2 g-1 h-1 is 6.550 mg C g-1 d-1; with 0.45 g C per g dry mass for moss and a 30-day month, that is 43.7 percent of moss carbon a month. 1 nmol CO2 g-1 s-1 is 6.92 percent a month. 1 nmol C mol-1 C s-1 is 0.259 percent a month.

## Mosses

The published values are total dark respiration (growth and maintenance) of apical or green tissue at full hydration in short laboratory runs, so they bound maintenance respiration from above. None gives a Q10.

| Species | Rate as published | Temperature | Implied krb (Q10 2) | Source |
|---|---|---|---|---|
| Sphagnum girgensohnii, russowii, magellanicum, angustifolium, wulfianum (July) | 0.831 to 0.996 mg g-1 h-1 | 20 degC | -2.40 to -2.22 | Kangas et al. (2014), Table 4b |
| Sphagnum riparium (July) | 1.645 mg g-1 h-1 | 20 degC | -1.72 | Kangas et al. (2014), Table 4b |
| Sphagnum girgensohnii (May, the seasonal high) | 1.369 mg g-1 h-1 | 20 degC | -1.90 | Kangas et al. (2014), Table 4c |
| Pleurozium schreberi | 0.132 mg g-1 h-1 | 20 degC | -4.24 | Kangas et al. (2014), Table 4b |
| Hylocomium splendens | 0.010 mg g-1 h-1, standard error 0.159 | 20 degC | -6.82, not distinguishable from zero | Kangas et al. (2014), Table 4b |
| Sphagnum subsecundum, taiga near Fairbanks | 0.24 mg CO2 g-1 h-1 | 15 degC | -3.30 | Skre and Oechel (1981), abstract |
| Hylocomium splendens, taiga near Fairbanks | 0.57 mg CO2 g-1 h-1 | 15 degC | -2.43 | Skre and Oechel (1981), abstract |
| Hylocomium, Ptilium and Actinothuidium pooled, subalpine fir forest at 3,640 m | 11.88 to 21.53 nmol CO2 g-1 s-1 | 15 degC | -1.24 to -0.64 | Wang et al. (2017), Table 3 |

The Kangas et al. (2014) unit is printed as mg g-1 h-1 without naming CO2; mg CO2 is assumed, and mg C would raise those rates 3.67-fold. With a Q10 of 1.5 the Kangas Sphagnum values give -1.83 to -1.14, with a Q10 of 3 they give -3.21 to -2.53.

**Ranges.** Sphagnum: -3.30 to -1.72 at Q10 2, -3.30 to -1.14 across Q10 1.5 to 3. Feather mosses of boreal and taiga sites: -4.24 to -2.43, the near-zero Hylocomium estimate aside; the subalpine site alone reaches -1.24 to -0.64.

## Woody stems

No measured stem respiration of a tundra deciduous shrub (Betula nana, Betula glandulosa, Salix or Alnus) was found. The nearest convertible value is boreal tree sapwood maintenance respiration, 0.5 to 2.7 nmol C mol-1 sapwood C s-1 at 15 degC for aspen, black spruce and jack pine (Lavigne and Ryan, 1997, abstract), which gives krb -7.69 to -6.00 at Q10 2, -7.26 to -5.57 at Q10 1.5 and -8.30 to -6.61 at Q10 3. Shrub stems are thin and carry more living tissue per unit carbon than a trunk, and branch rates exceed stem rates per volume in beech (Damesin et al., 2002, abstract), so a shrub stem's rate per unit carbon is probably higher than these by an amount no source found quantifies.

## What this says about the Kougarok case's round-1 values

- `krb(0)` of plant type 8 (Sphag), -1.8: inside the Sphagnum range.
- `krb(0)` of plant type 7 (Feather), -1.1: above every boreal and taiga feather-moss value; only the subalpine site reaches it. A value this high is more likely a compensation for another process than a property of the moss.
- `krb(1)` of plant type 1 (Betula), -6.8: inside the boreal stem range at every Q10 from 1.5 to 3.

## Not verified

The Kangas et al. (2014) unit, as above. The full texts of Skre and Oechel (1981), Lavigne and Ryan (1997) and Damesin et al. (2002) were not available; their values are from the abstracts. Ten further moss respiration papers were identified but their full texts could not be read, and their abstracts carry no rates.

## References

Each entry's title, authors, volume and pages were checked against its Crossref record on 2026-12-01.

- Damesin, C., Ceschia, E., Le Goff, N., Ottorini, J.-M., Dufrene, E. (2002). Stem and branch respiration of beech: from tree measurements to estimations at the stand level. New Phytologist 153, 159-172. doi:10.1046/j.0028-646x.2001.00296.x
- Kangas, L., Maanavilja, L., Hajek, T., Juurola, E., Chimner, R.A., Mehtatalo, L., Tuittila, E.-S. (2014). Photosynthetic traits of Sphagnum and feather moss species in undrained, drained and rewetted boreal spruce swamp forests. Ecology and Evolution 4, 381-396. doi:10.1002/ece3.939
- Lavigne, M.B., Ryan, M.G. (1997). Growth and maintenance respiration rates of aspen, black spruce and jack pine stems at northern and southern BOREAS sites. Tree Physiology 17, 543-551. doi:10.1093/treephys/17.8-9.543
- Skre, O., Oechel, W.C. (1981). Moss functioning in different taiga ecosystems in interior Alaska. Oecologia 48, 50-59. doi:10.1007/BF00346987
- Wang, Z., Bader, M.Y., Liu, X., Zhu, Z., Bao, W. (2017). Comparisons of photosynthesis-related traits of 27 abundant or subordinate bryophyte species in a subalpine old-growth fir forest. Ecology and Evolution 7, 7454-7461. doi:10.1002/ece3.3277
