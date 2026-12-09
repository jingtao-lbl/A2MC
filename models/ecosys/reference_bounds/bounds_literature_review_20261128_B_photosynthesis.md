# ecosys parameter-bounds review, part B: photosynthesis

**Author:** Jing Tao with Claude
**Date:** 2026-11-28
**Scope:** the eleven photosynthesis fields of record 2 of the ecosys plant-type file (`f77src/ecosys_core/readq.f:88-91`): VCMX, VOMX, VCMX4, XKCO2, XKO2, XKCO24, RUBP, PEPC, ETMX, CHL, CHL4. FCO2, the last field of the same record, is out of scope here.
**Model source read:** `f77src/ecosys_core/` of the ecosys source at commit `8e15619` (`readq.f`, `stomate.f`, `startq.f`, `grosub.f`). **Documentation read:** Grant's ecosys documentation, extracted text at the ecosys model description `ecosys_documentation.pdf` at the root of the ecosys source tree (page numbers are the PDF's) (equations C6 to C12 and the Appendix C variable table, pages 40 to 51).
**Method:** the repository skill `.claude/skills/literature-review/SKILL.md`, parameter-bounds mode. Every window below is in **plant-type FILE units**, the units of the number typed in the file, before the read-time scaling.

## Summary

| Parameter | Shipped value | Derived window (file units) | Central | Main sources | Shipped value inside? |
|---|---|---|---|---|---|
| VCMX | 45 | C3: [28, 65]; C4: [60, 110] µmol CO2 g⁻¹ Rubisco s⁻¹ | C3 47; C4 65 | [Orr 2016](https://doi.org/10.1104/pp.16.00750), [Bouvier 2021](https://doi.org/10.1093/molbev/msab079), [Rogers 2014](https://doi.org/10.1007/s11120-013-9818-1) via [Rogers 2017](https://doi.org/10.1111/nph.14740) | yes |
| VOMX | 9.5 | [9.5, 19] µmol O2 g⁻¹ Rubisco s⁻¹ (ratio VOMX/VCMX in [0.21, 0.42]); with XKCO2 = 12.5 and XKO2 = 500 held, only [17, 20] passes the compensation-point check | 12.6 (ratio 0.28) | [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x), [Bernacchi 2002](https://doi.org/10.1104/pp.008250), [Bouvier 2021](https://doi.org/10.1093/molbev/msab079), [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237) | on the lower edge; **fails** the joint compensation-point check |
| VCMX4 | 0 | provisional, indicative [150, 700] µmol g⁻¹ PEPC s⁻¹ | 380 | [Mareš 1979](https://doi.org/10.1135/cccc19791835), [Uedan 1976](https://doi.org/10.1104/pp.57.6.906) | not applicable (inactive in all 8 shipped C3 types) |
| XKCO2 | 12.5 | C3: [7, 25] µM; C4: [19, 40] µM | C3 13; C4 30 | [Orr 2016](https://doi.org/10.1104/pp.16.00750), [Bouvier 2021](https://doi.org/10.1093/molbev/msab079), [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x) | yes |
| XKO2 | 500 | [200, 600] µM | 450 | [Bouvier 2021](https://doi.org/10.1093/molbev/msab079), [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237), [Bernacchi 2002](https://doi.org/10.1104/pp.008250) | yes |
| XKCO24 | 0 | [1.5, 6] µM aqueous CO2 equivalent | 3 | [Boyd 2015](https://doi.org/10.1104/pp.15.00586), [DiMario 2019](https://doi.org/10.1093/jxb/ery403) via [von Caemmerer 2021](https://doi.org/10.1093/jxb/erab266), [Uedan 1976](https://doi.org/10.1104/pp.57.6.906) | not applicable (inactive) |
| RUBP | 0.125 | C3: [0.06, 0.34]; C4: [0.05, 0.09] (g Rubisco per g leaf protein, protein = 6.25 x leaf N) | C3 0.20; C4 0.07 | [Sage 1987](https://doi.org/10.1104/pp.85.2.355), [Seemann 1987](https://doi.org/10.1104/pp.84.3.796), [Rogers 2017](https://doi.org/10.1111/nph.14740), [Evans 2019](https://doi.org/10.1093/jxb/ery366) | yes (lower half) |
| PEPC | 0 | [0.02, 0.05] | 0.03 | [Sage 1987](https://doi.org/10.1104/pp.85.2.355) | not applicable (inactive) |
| ETMX | 405 (450 black spruce) | [180, 480] µmol e⁻ g⁻¹ chlorophyll s⁻¹ | 340 | [Graefe 2022](https://doi.org/10.3389/fpls.2022.889709) | yes, both |
| CHL | 0.025 | [0.01, 0.06] (g chlorophyll pigment per g leaf protein) | 0.026 | [Walker 2018](https://doi.org/10.1104/pp.17.01401), [Seemann 1987](https://doi.org/10.1104/pp.84.3.796) | yes |
| CHL4 | 0 | provisional (no direct measurement maps to it) | none | none | not applicable (inactive) |

Three findings matter more than any single window:

1. **The basis.** The file value of VCMX (and VOMX, VCMX4, ETMX) is a specific activity per gram of enzyme or pigment MASS, where that mass is the parameter fraction times 6.25 times leaf N. The x2.5 applied on read converts it to per gram of enzyme carbon under ecosys's own protein C:N of 2.5, which implies an enzyme carbon fraction of 0.40. Details in the next section.
2. **Three pairs are perfectly confounded in the code.** RUBP multiplies both VCMX and VOMX, and CHL multiplies only ETMX (CHL4 likewise multiplies ETMX for the C4 mesophyll). A Morris or Sobol design that varies both members of a pair spends samples on one degree of freedom. The identifiable quantities are $\mathrm{VCMX}\cdot\mathrm{RUBP}$, $\mathrm{VOMX}/\mathrm{VCMX}$ and $\mathrm{ETMX}\cdot\mathrm{CHL}$.
3. **The shipped set gives a CO2 compensation point about half the measured one.** With the shipped VCMX, VOMX, XKCO2 and XKO2, the model's photorespiratory compensation point at 25 °C is 20.7 µmol mol⁻¹ against 37 to 43 µmol mol⁻¹ measured in vivo. This is a joint constraint on four parameters, set out in the joint-constraints section below, and it is the strongest literature signal in this file.

## 1. The basis: what a file value means, read from the source and the documentation

### 1.1 The code chain

- `readq.f:88-91` reads VCMX, VOMX, VCMX4, XKCO2, XKO2, XKCO24, RUBP, PEPC, ETMX, CHL, CHL4 and FCO2 from record 2. The source comments give VCMX as "specific rubisco carboxylation activity (umol g-1 s-1)", VCMX4 as "specific PEP carboxylase activity (umol g-1 s-1)", XKCO2, XKO2, XKCO24 as "Km for VCMX, VOMX, VCMX4 (uM)", RUBP and PEPC as "fraction of leaf protein in rubisco, PEP carboxylase", ETMX as "specific chlorophyll activity (umol e- g-1 s-1)", CHL as "fraction of leaf protein in mesophyll(C3), bundle sheath(C4) chlorophyll" and CHL4 as "fraction of leaf protein in mesophyll chlorophyll(C4)".
- `readq.f:563-566` multiplies VCMX, VOMX, VCMX4 and ETMX by 2.5 ("RE-CALCULATE PLANT INPUTS IN MODEL UNITS"). The Km values and the four fractions are used as read.
- `stomate.f:433-434` (C3) and `stomate.f:363-364` (C4 bundle sheath): $\mathrm{VCDN}=\mathrm{RUBP}\cdot\mathrm{WSDN}$ and $\mathrm{ETDN}=\mathrm{CHL}\cdot\mathrm{WSDN}$. `stomate.f:209-210` (C4 mesophyll): $\mathrm{VCDN4}=\mathrm{PEPC}\cdot\mathrm{WSDN}$ and $\mathrm{ETDN4}=\mathrm{CHL4}\cdot\mathrm{WSDN}$.
- `stomate.f:450-451`: $\mathrm{VCGRO}=\mathrm{VCMX}\cdot\mathrm{TFN1}\cdot\mathrm{VCDN}$ and $\mathrm{VOGRO}=\mathrm{VOMX}\cdot\mathrm{TFN2}\cdot\mathrm{VCDN}$. `stomate.f:470`: $\mathrm{ETGRO}=\mathrm{ETMX}\cdot\mathrm{TFNE}\cdot\mathrm{ETDN}$. `stomate.f:224`: $\mathrm{VCGR4}=\mathrm{VCMX4}\cdot\mathrm{TFN1}\cdot\mathrm{VCDN4}$.
- `stomate.f:191`: $\mathrm{WSDN}=\mathrm{WSLF}/\mathrm{ARLF}$, "leaf protein surficial density", where WSLF is the node's "protein mass".
- `grosub.f:1860-1861`: $\mathrm{WSLF}\mathrel{+}=\min(\mathrm{GRON}\cdot\mathrm{CNWS},\ \mathrm{GROP}\cdot\mathrm{CPWS})$, with GRON the leaf N growth in g N, and `startq.f:72-73`: $\mathrm{CNWS}=2.5$ ("protein:N ratio"), $\mathrm{CPWS}=25$. So, when N rather than P limits, WSLF is 2.5 times leaf N.

### 1.2 What the documentation says the units are

- Equation C12 calls this quantity "growth of remobilizable leaf protein **C**", with $N_\mathrm{prot}$ = 0.4 "g N C⁻¹" (the N content of protein). So WSLF is leaf protein carbon in g C m⁻², and $1/N_\mathrm{prot}=2.5$ is the CNWS of the code. (The Appendix C table gives the unit of $M_{L,\mathrm{prot}}$ as "g N m⁻²", which contradicts both C12 and the code; I treat it as a typo.)
- Equation C6b: $V_{b\max}=V_b'\,F_\mathrm{rubisco}\,M_{L,\mathrm{prot}}/A\cdot f_{tb}\,f_{iC}$, and C8b: $J_{\max}=V_j'\,F_\mathrm{chlorophyll}\,M_{L,\mathrm{prot}}/A\cdot f_{tj}\,f_{iC}$.
- Appendix C table: $V_b'$ "specific rubisco carboxylation at 25 °C, µmol g⁻¹ rubisco s⁻¹, 45, Farquhar et al. (1980)"; $V_o'$ "specific rubisco oxygenation at 25 °C, µmol g⁻¹ rubisco s⁻¹, 9.5, Farquhar et al. (1980)"; $V_j'$ "specific chlorophyll e⁻ transfer at 25 °C, µmol g⁻¹ chlorophyll s⁻¹, 450, Farquhar et al. (1980)"; $J_{\max}'$ 400 µmol g⁻¹ s⁻¹ (used for C4); $V_{b\max(m4)}'$ "PEP carboxylase specific activity in C4 mesophyll" 150 µmol g⁻¹ s⁻¹; $K_c$ 12.5 µM "at 25 °C and zero O2", Farquhar et al. (1980); $K_o$ 500 µM at 25 °C, Farquhar et al. (1980); $K_{c(m4)}$ 3.0 µM at 25 °C, Lawlor (1993); $K_{c(b4)}$ 30.0 µM (C4 bundle sheath), Lawlor (1993); $F_\mathrm{rubisco}$ 0.125; $F_\mathrm{chl}$ 0.025; $[N_{\mathrm{chl}(m4)}]'$ and $[N_{\mathrm{chl}(b4)}]'$ 0.05 "ratio of chlorophyll N ... to total leaf N"; $[N_{\mathrm{pep}(m4)}]'$ 0.025 and $[N_{\mathrm{rub}(b4)}]'$ 0.025 "ratio of ... N to total leaf N".

### 1.3 The reading, confirmed

Inside the code, WSDN is g of protein **carbon** per m², so VCDN = RUBP x WSDN is g of Rubisco carbon per m², and the internal rate constant $2.5\cdot\mathrm{VCMX}$ must be µmol CO2 per g Rubisco **C** per s. The documentation says the file value is per g of Rubisco (enzyme mass). The factor 2.5 is therefore g enzyme mass per g enzyme C, an **implied enzyme carbon mass fraction of 1/2.5 = 0.40**. The same holds for VOMX, VCMX4 (per g PEPC) and ETMX (per g chlorophyll).

The two factors of 2.5 compose. At 25 °C, with no N or P feedback and N limiting protein growth:

$$\mathrm{VCGRO} = 2.5\,\mathrm{VCMX}\cdot\mathrm{RUBP}\cdot 2.5\,N_a = \mathrm{VCMX}\cdot(\mathrm{RUBP}\cdot 6.25\,N_a)$$

where $N_a$ is leaf N in g N m⁻². So **the file VCMX is a specific activity per g of Rubisco protein, with Rubisco protein mass = RUBP x 6.25 x leaf N**. The factor 6.25 is the classic protein-to-N conversion. It matches the Rubisco-to-Rubisco-N mass ratio of 6.22 g g⁻¹ that [Rogers 2014](https://doi.org/10.1007/s11120-013-9818-1) gives (quoted in [Rogers 2017](https://doi.org/10.1111/nph.14740), equation 5 methods) to within 0.5 %. Two consequences:

- **RUBP maps directly onto the measured "fraction of leaf N in Rubisco"** (FLNR), because $6.25/6.22=1.005$. It does not map onto "fraction of soluble protein", which is roughly twice as large (section 3.7).
- **VCMX maps directly onto measured Rubisco specific activity per mg of purified enzyme**, or onto $k_\mathrm{cat}$ times sites per holoenzyme divided by holoenzyme mass (section 3.1). ETMX maps onto electron transport per g of chlorophyll pigment on the same logic (section 3.9).

ecosys's split of the 6.25 as 2.5 x 2.5 is not the physical split. Real protein is about 16 % N (Rogers' 6.22 g g⁻¹ means 16.1 % N), so ecosys's C:N of 2.5 combined with 16.1 % N implies 40 % C, below the roughly 50 % C of real protein. Only the product reaches the measurables, so this does not bias the windows here. It does mean that **EcoSIM's published bounds for VCMX, VOMX, VCMX4 and ETMX are on a different basis and must not be reused.** EcoSIM scales these fields by 1.92 and 1.35, which are the reciprocals of about 0.52 (a protein carbon fraction) and 0.74 (the carbon fraction of chlorophyll a, C55H72MgN4O5), so its file values mean something else.

### 1.4 Temperature reference: "25 °C" is shifted by the thermal zone

TFN1, TFN2 and TFNE (`stomate.f:105-113`) and the Km factors (`stomate.f:120-121`) are evaluated at $T_{KCO}=T_{KCZ}+\mathrm{OFFST}$, with $\mathrm{OFFST}=2.667\,(2.5-\mathrm{ZTYPI})$ (`startq.f:282-283`). At $T_{KCO}$ = 298.15 K I computed TFN1 = 0.9999, TFN2 = 0.9999, TFNE = 0.9998, the Kc factor 0.9999 and the Ko factor 0.9989, so all equal 1. The file values are therefore the rates at a canopy temperature of 25 °C minus OFFST:

| ZTYPI (shipped types) | OFFST (K) | canopy temperature at which the file value applies |
|---|---|---|
| 0 (lich62, moss62) | 6.67 | 18.3 °C |
| 0.4 (ndlf62) | 5.60 | 19.4 °C |
| 0.5 (bdlf62) | 5.33 | 19.7 °C |
| 1.0 (bspruce2*, ndlf62*) | 4.00 | 21.0 °C |
| 1.2 (gr3s62*) | 3.47 | 21.5 °C |
| 1.5 (gr3s62) | 2.67 | 22.3 °C |

Literature values at 25 °C are used below without conversion. That treats the thermal shift as acclimation: the plant type's capacity at its reference temperature is taken to equal a typical plant's capacity at 25 °C. The CO2 and O2 solubilities (`stomate.f:88-89`) use the unshifted canopy temperature. The code's Kc activation energy is 40 kJ mol⁻¹ (`stomate.f:120`), while the documentation table lists 55 kJ mol⁻¹ (Bernacchi); the code governs.

### 1.5 What the Michaelis constants are compared against

`stomate.f:90-91`: $\mathrm{CO2L}=\mathrm{CO2I}\cdot\mathrm{SCO2}$ and $\mathrm{O2L}=\mathrm{O2I}\cdot\mathrm{SO2}$, labelled "intercellular CO2, O2 concentrations (uM)". These are **aqueous concentrations in equilibrium with the intercellular gas**, with $\mathrm{SCO2}=\exp(-2.621-0.0317\,T_c)$ and $\mathrm{SO2}=\exp(-6.175-0.0211\,T_c)$ in µM per µmol mol⁻¹. At 25 °C: SCO2 = 0.03293 and SO2 = 0.001228, so the C3 O2 setting of 210 000 µmol mol⁻¹ (`startq.f:77`) gives O2L = 257.8 µM. XKCO2 and XKO2 enter VGRO as $K_c(1+O/K_o)$ against CO2L (`stomate.f:122`, `stomate.f:454-456`). There is **no mesophyll conductance step**: CO2 at Rubisco is taken to be the intercellular value. Hence:

- in vitro Km values measured in solution, in µM, map directly;
- in vivo values fitted on the intercellular (Ci) basis map after multiplying by the model's own solubility, which is the conversion I use throughout (gas-phase value x 0.03293 for CO2, x 0.001228 for O2, at 25 °C);
- in vivo values fitted on the chloroplast (Cc) basis assume a mesophyll conductance the model does not have, so they are shown for completeness but weighted less.

XKCO24 is compared with the same CO2L (`stomate.f:225-226`), so it is a PEPC Km on an **aqueous CO2 basis**, although PEPC's substrate is bicarbonate (section 3.6).

### 1.6 Identifiability

- $\mathrm{VCGRO}\propto\mathrm{VCMX}\cdot\mathrm{RUBP}$ and $\mathrm{VOGRO}\propto\mathrm{VOMX}\cdot\mathrm{RUBP}$. The compensation point (`stomate.f:452`) depends on $\mathrm{VOMX}/\mathrm{VCMX}$ only, since RUBP cancels. So scaling RUBP is the same as scaling VCMX and VOMX together.
- $\mathrm{ETGRO}\propto\mathrm{ETMX}\cdot\mathrm{CHL}$ (C3 and C4 bundle sheath), $\mathrm{ETGR4}\propto\mathrm{ETMX}\cdot\mathrm{CHL4}$ (C4 mesophyll).
- RUBP, CHL, CHL4 and PEPC appear nowhere in the f77 tree outside `stomate.f` and the read (checked with a bounded grep of `f77src/`), so these products are exact, not approximate.

Recommendation for a sensitivity design: vary VCMX (or RUBP), not both; vary ETMX (or CHL), not both; and sample VOMX as a ratio to VCMX.

## 2. Joint constraints the literature puts on several parameters at once

### 2.1 The photorespiratory compensation point (VCMX, VOMX, XKCO2, XKO2)

`stomate.f:452`: $\Gamma^* = 0.5\,O\,\dfrac{\mathrm{VOMX}}{\mathrm{VCMX}}\,\dfrac{\mathrm{XKCO2}}{\mathrm{XKO2}}$ at 25 °C (the RUBP and temperature factors cancel or equal 1). With the shipped values, $(9.5/45)(12.5/500)=0.00528$, so $\Gamma^*=0.5\times 257.8\times 0.00528=0.680$ µM, which is **20.7 µmol mol⁻¹** in the gas phase ($0.680/0.03293$). The implied Rubisco specificity is $S_{c/o}=(\mathrm{VCMX}/\mathrm{XKCO2})/(\mathrm{VOMX}/\mathrm{XKO2})=189$.

Measured values: $\Gamma^*$ = 42.75 µmol mol⁻¹ (Ci basis, in vivo, tobacco; [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x), value as tabulated by [Kim 2013](https://doi.org/10.21273/JASHS.138.2.149) because the original is paywalled) and 37.43 (Cc basis; [Bernacchi 2002](https://doi.org/10.1104/pp.008250), Table I). In vitro, $S_{c/o}$ of C3 plant Rubiscos has a median of 98 and occupies about 80 to 120 ([Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237)); the C3 mean is 89.9 and the C4 mean 78.7 ([Bouvier 2021](https://doi.org/10.1093/molbev/msab079)); [Orr 2016](https://doi.org/10.1104/pp.16.00750) report 82 to 111 at 25 °C across 75 species. $S_{c/o}=98$ gives $\Gamma^*=0.5\times 257.8/98=1.32$ µM = 40.0 µmol mol⁻¹, in line with the in vivo values.

So the product $(\mathrm{VOMX}/\mathrm{VCMX})(\mathrm{XKCO2}/\mathrm{XKO2})$ should be **0.0096 to 0.0109** ($2\Gamma^*/O$ for $\Gamma^*$ = 37.4 to 42.8 µmol mol⁻¹), against 0.0053 shipped. The individual windows in section 3 each contain their shipped value, but the combination does not pass. Any one of the four parameters can restore it: for example VOMX of 17 to 20 at the other three shipped values, or XKCO2/XKO2 of 0.045 to 0.052 at the shipped VOMX/VCMX of 0.211. A calibration should apply this as a **joint acceptance check**: reject, or at least flag, samples whose model $\Gamma^*(25\,°\mathrm{C})$ falls outside about 35 to 45 µmol mol⁻¹. I could not read Farquhar et al. (1980), which the documentation cites for all four values, so I cannot say whether the original pairing differed; the documentation's own Kc and Ko are what produce the low value.

### 2.2 The Jmax to Vcmax ratio (VCMX, RUBP, ETMX, CHL)

At 25 °C, $J_{\max}/V_{c\max}=(\mathrm{ETMX}\cdot\mathrm{CHL})/(\mathrm{VCMX}\cdot\mathrm{RUBP})$ = 1.80 with ETMX 405 and 2.00 with ETMX 450. Literature ratios: 2.53 ± 0.04 (standard error) for seven Arctic tundra species at Utqiaġvik (Barrow), Alaska, fitted on the Ci basis with $A_j=J(C_i-\Gamma^*)/(4C_i+8\Gamma^*)$ ([Rogers 2017](https://doi.org/10.1111/nph.14740)); and $2.59-0.035\,T_g$ with $T_g$ the growth temperature in °C, which is the form of [Kattge 2007](https://doi.org/10.1111/j.1365-3040.2007.01690.x) used by the Community Land Model (as tabulated in [Rogers 2017](https://doi.org/10.1111/nph.14740), Table 1). That gives 2.59 at 0 °C to 1.72 at 25 °C. ecosys's electron-limited rate uses $(C_c-\Gamma)/(4.5C_c+10.5\Gamma)$ (`stomate.f:471-473`, documentation C7b), which needs 12.5 % more electrons per CO2 at high CO2 than the 4 and 8 form. A ratio fitted with the 4 and 8 form therefore corresponds to an ecosys ratio about 1.125 times larger: Rogers' 2.53 becomes about 2.85. On that reading the shipped tundra types (ratio 1.8 to 2.0) sit below the Arctic measurement. This is a joint check on ETMX x CHL against VCMX x RUBP, not a bound on ETMX alone.

### 2.3 Vcmax per unit leaf N (VCMX x RUBP)

$\mathrm{VCGRO}/N_a=6.25\,\mathrm{VCMX}\cdot\mathrm{RUBP}$ = 35.2 µmol CO2 (g N)⁻¹ s⁻¹ shipped. With Rogers' constants ($V_{c\max}/N_a=\mathrm{FLNR}\times 6.22\times 47.3$), FLNR of 0.06 to 0.34 gives 17.7 to 100 µmol (g N)⁻¹ s⁻¹; the shipped product corresponds to FLNR = 0.12.

## 3. Parameter by parameter

### 3.1 VCMX: specific Rubisco carboxylation activity

**Meaning and units.** Maximum carboxylation turnover of Rubisco per gram of Rubisco protein (Rubisco protein = RUBP x 6.25 x leaf N) at the plant type's reference temperature (section 1.4). File units µmol CO2 g⁻¹ Rubisco s⁻¹; internally x2.5 per g Rubisco C. Shipped: 45 in all 8 types.

**What is measured and how it maps.** The catalytic turnover $k_\mathrm{cat}^c$ (mol CO2 per mol active site per s, at 25 °C, fully carbamylated enzyme) and the specific activity of purified enzyme (µmol mg⁻¹ min⁻¹). Plant Rubisco is a hexadecamer of eight large and eight small subunits, about 520 kDa ([Saschenbrecker 2007](https://doi.org/10.1016/j.cell.2007.04.025), abstract: "approximately 520 kDa complex composed of eight large subunits (RbcL) and eight small subunits (RbcS)"; [Evans 2019](https://doi.org/10.1093/jxb/ery366): "eight large and eight small subunits"). One active site per large subunit gives 8 sites per holoenzyme, so

$$\mathrm{VCMX}=k_\mathrm{cat}^c\times\frac{8\ \mathrm{mol\ sites}}{M\ \mathrm{g}}\times 10^6 = 15.4\,k_\mathrm{cat}^c\ \ (M=520\ \mathrm{kDa})\quad\text{or}\quad 14.5\,k_\mathrm{cat}^c\ \ (M=550\ \mathrm{kDa}).$$

A specific activity in µmol mg⁻¹ min⁻¹ converts by x1000/60. Because the model has no Rubisco activation state, the effective file value equals $k_\mathrm{cat}$ times the in vivo activation fraction; the lower end of the window accommodates partial activation.

**Reported values.**

| Value as reported | Units | Converted (file units) | Species or type | Source |
|---|---|---|---|---|
| 1.9 (lowest) to 7.1 (highest) | s⁻¹ per site, 25 °C | 28 to 109 | 75 species; lowest a C3 (*Euphorbia helioscopia*), highest a C4 grass (*Eragrostis tef*); group means 3.1 to 4.0 | [Orr 2016](https://doi.org/10.1104/pp.16.00750) |
| mean 3.2 (C3, n = 107); 4.2 (C4, n = 21) | s⁻¹ | C3 46.5 to 49.2; C4 61.1 to 64.6 | angiosperms | [Bouvier 2021](https://doi.org/10.1093/molbev/msab079) |
| ≈3 | s⁻¹, 25 °C, pH near 8 | 44 to 46 | spinach (C3) | [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237) |
| 5.44 ± 0.44 | mol CO2 mol⁻¹ site s⁻¹, 25 °C | 79 to 84 | *Setaria viridis* (C4) | [Boyd 2015](https://doi.org/10.1104/pp.15.00586) |
| 47.3 | µmol CO2 g⁻¹ Rubisco s⁻¹, 25 °C | 47.3 (direct; implies $k_\mathrm{cat}$ 3.07 to 3.25) | a global constant compiled for land models (a literature-derived assumption, not one measurement) | [Rogers 2014](https://doi.org/10.1007/s11120-013-9818-1), as quoted in [Rogers 2017](https://doi.org/10.1111/nph.14740) |
| C4 about 2-fold higher than C3 | µmol CO2 mg⁻¹ enzyme min⁻¹ (abstract only) | ratio only | C3 vs C4 species | [Seemann 1984](https://doi.org/10.1104/pp.74.4.791) |
| C4 and cool-climate C3 Rubiscos have higher $k_\mathrm{cat}$ than warm-climate C3 (abstract only) | | qualitative | 17 C3 and C4 species | [Sage 2002](https://doi.org/10.1093/jexbot/53.369.609) |

**Derived window.** C3: **[28, 65]**, central **47**. The lower edge is the lowest measured C3 $k_\mathrm{cat}$ (1.9 s⁻¹); the upper edge is the C4 mean (4.2 s⁻¹), which C3 enzymes rarely exceed, with cool-climate C3 types (relevant to tundra) expected in the upper half per [Sage 2002](https://doi.org/10.1093/jexbot/53.369.609). The central value is Rogers' 47.3, which also equals the C3 mean $k_\mathrm{cat}$ of 3.2 converted. C4 (the C4 code path reuses VCMX for the bundle-sheath Rubisco): **[60, 110]**, central **65**. **Shipped 45 is inside.** Keep VCMX and RUBP from being varied together (section 1.6).

### 3.2 VOMX: specific Rubisco oxygenation activity

**Meaning and units.** Maximum oxygenation turnover per g Rubisco protein, same basis and temperature reference as VCMX. File units µmol O2 g⁻¹ Rubisco s⁻¹, x2.5 on read. Shipped 9.5 (ratio to VCMX 0.211).

**What is measured and how it maps.** $k_\mathrm{cat}^o$ maps exactly like $k_\mathrm{cat}^c$, so the clean measurable is the ratio $\mathrm{VOMX}/\mathrm{VCMX}=k_\mathrm{cat}^o/k_\mathrm{cat}^c$. From a measured set of $K_c$, $K_o$ and $S_{c/o}$, $k_\mathrm{cat}^o/k_\mathrm{cat}^c=K_o/(K_c\,S_{c/o})$; from an in vivo set of $K_c$, $K_o$ and $\Gamma^*$, $V_{o\max}/V_{c\max}=2\Gamma^* K_o/(O\,K_c)$ (all on one basis).

**Reported values.**

| Value as reported | Units | Converted ratio VOMX/VCMX | VOMX at VCMX = 45 | Context | Source |
|---|---|---|---|---|---|
| Kc 404.9 µmol mol⁻¹, Ko 278.4 mmol mol⁻¹, Γ* 42.75 µmol mol⁻¹ | gas, Ci basis, 25 °C, in vivo | 0.280 | 12.6 | tobacco | [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x) (values via [Kim 2013](https://doi.org/10.21273/JASHS.138.2.149)) |
| Kc 272.38, Ko 165.82, Γ* 37.43 | Cc basis, 25 °C, in vivo | 0.217 | 9.8 | tobacco | [Bernacchi 2002](https://doi.org/10.1104/pp.008250) |
| Kc 15.4 µM, Ko 481.0 µM, Sc/o 89.9 (C3 means); 19.0, 466.7, 78.7 (C4 means) | aqueous, in vitro | C3 0.347; C4 0.312 | 15.6; 14.0 | angiosperms | [Bouvier 2021](https://doi.org/10.1093/molbev/msab079) |
| kcat,C "4 times greater than kcat,O on average"; spinach Kc ≈12 µM, Ko median ≈470 µM, C3 Sc/o median 98 | in vitro, 25 °C | about 0.25 (all Form I); spinach about 0.40 | 11.3; 18 | all Rubiscos; spinach | [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237) |
| 9.5 / 45 | file values | 0.211 | 9.5 | ecosys documentation, attributed to Farquhar et al. 1980 (not read: paywalled) | documentation; [Farquhar 1980](https://doi.org/10.1007/BF00386231) |

**Derived window.** Ratio **[0.21, 0.42]**, central **0.28** (Bernacchi 2001, the Ci-basis in vivo set, which matches the model's lack of a mesophyll conductance). At VCMX = 45: **[9.5, 19]**, central **12.6**. Shipped 9.5 is on the lower edge. **But it fails the joint compensation-point check of section 2.1**: with XKCO2 = 12.5 and XKO2 = 500 held at their shipped values, only VOMX of about 17 to 20 (ratio 0.38 to 0.44) gives a measured-like Γ*. Sample VOMX as a ratio to VCMX and apply that check.

### 3.3 XKCO2: Michaelis constant of Rubisco for CO2 at zero O2

**Meaning and units.** $K_c$ in µM aqueous CO2, compared with CO2L, the aqueous CO2 in equilibrium with intercellular air (section 1.5). Shipped 12.5. In C4 types the same field serves the bundle-sheath Rubisco against the bundle-sheath CO2 (`stomate.f:384-392`).

**Reported values.**

| Value as reported | Units | Converted (µM) | Context | Source |
|---|---|---|---|---|
| mean 15.4 (C3), 19.0 (C4) | µM, in vitro | 15.4; 19.0 | 107 C3, 21 C4 angiosperms | [Bouvier 2021](https://doi.org/10.1093/molbev/msab079) |
| 7 (rice, highest affinity) to about 34 to 37 (C4 grasses) | µM, 25 °C | 7 to 37 | 75 species | [Orr 2016](https://doi.org/10.1104/pp.16.00750) |
| ≈12 | µM | 12 | spinach | [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237) |
| 404.9 | µmol mol⁻¹, Ci basis, in vivo | 13.3 | tobacco | [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x) (via [Kim 2013](https://doi.org/10.21273/JASHS.138.2.149)) |
| 272.38 | Cc basis, in vivo | 9.0 | tobacco | [Bernacchi 2002](https://doi.org/10.1104/pp.008250) |
| 94.7 Pa | gas, in vitro | 31.2 | *Setaria viridis* (C4) | [Boyd 2015](https://doi.org/10.1104/pp.15.00586) |
| 1210 µbar | gas, C4 model default | 39.8 | C4 (*S. viridis* based) | [von Caemmerer 2021](https://doi.org/10.1093/jxb/erab266) |

**Derived window.** C3: **[7, 25] µM**, central **13** (the Ci-basis in vivo value; spinach 12; C3 in vitro mean 15.4). The upper edge sits above the C3 mean to allow cool-climate C3 Rubiscos with higher $k_\mathrm{cat}$ and correspondingly higher $K_c$ ([Sage 2002](https://doi.org/10.1093/jexbot/53.369.609)). C4: **[19, 40] µM**, central **30** (the documentation's own C4 bundle-sheath value). **Shipped 12.5 is inside.** See section 2.1 for its joint role in Γ*.

### 3.4 XKO2: Michaelis constant of Rubisco for O2

**Meaning and units.** $K_o$ in µM aqueous O2, compared with O2L (257.8 µM at 25 °C for C3 air). Shipped 500.

**Reported values.**

| Value as reported | Units | Converted (µM) | Context | Source |
|---|---|---|---|---|
| mean 481.0 (95 % CI 457 to 506) C3; 466.7 (CI 379 to 575) C4 | µM, in vitro | 481; 467 | angiosperms (C4 more variable) | [Bouvier 2021](https://doi.org/10.1093/molbev/msab079) |
| median ≈470 | µM, in vitro, 25 °C | 470 | all Rubiscos in the data set | [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237) |
| 278.4 | mmol mol⁻¹, Ci basis, in vivo | 342 | tobacco | [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x) (via [Kim 2013](https://doi.org/10.21273/JASHS.138.2.149)) |
| 165.82 | Cc basis, in vivo | 204 | tobacco | [Bernacchi 2002](https://doi.org/10.1104/pp.008250) |
| 28.9 kPa | gas, in vitro | 355 | *S. viridis* (C4) | [Boyd 2015](https://doi.org/10.1104/pp.15.00586) |
| 292 mbar | gas, C4 model default | 359 | C4 | [von Caemmerer 2021](https://doi.org/10.1093/jxb/erab266) |

**Derived window.** **[200, 600] µM**, central **450**, for C3 and C4 alike (their means do not differ significantly, [Bouvier 2021](https://doi.org/10.1093/molbev/msab079)). The lower edge is the in vivo Cc-basis estimate; the upper edge is about 25 % above the in vitro C3 mean. **Shipped 500 is inside.**

### 3.5 VCMX4: specific PEP carboxylase activity (C4 only)

**Meaning and units.** Maximum PEP carboxylation rate per g PEPC protein (PEPC protein = PEPC x 6.25 x leaf N), file units µmol CO2 g⁻¹ PEPC s⁻¹, x2.5 on read, used only when ICTYP = 4. The documentation's C4 value is 150. Shipped 0 in all 8 types (all C3).

**What is measured and how it maps.** Specific activity of purified C4 PEPC per mg protein; maize PEPC is a tetramer of about 400 kDa ([Uedan 1976](https://doi.org/10.1104/pp.57.6.906), abstract: "molecular weight ... of 400,000 daltons", "four identical or similar polypeptide chains", subunit 99 000). In vivo, $V_{p\max}$ per area divided by PEPC protein per area.

| Value as reported | Units | Converted (file units) | Context | Source |
|---|---|---|---|---|
| 23 | U mg⁻¹ (µmol min⁻¹ mg⁻¹), assay temperature not in abstract | 383 | purified maize PEPC (abstract only) | [Mareš 1979](https://doi.org/10.1135/cccc19791835) |
| 450 ± 16 | µmol m⁻² s⁻¹ in vitro, 25 °C | per-mass value needs PEPC content, not reported in the part read | *S. viridis* | [Boyd 2015](https://doi.org/10.1104/pp.15.00586) |
| 200 | µmol m⁻² s⁻¹, C4 model default | as above | C4 | [von Caemmerer 2021](https://doi.org/10.1093/jxb/erab266) |
| PEPC 2 to 5 % of leaf N | fraction | used for PEPC (3.8) | *Amaranthus retroflexus* | [Sage 1987](https://doi.org/10.1104/pp.85.2.355) (abstract only) |

**Derived window.** **Provisional.** Indicative **[150, 700]**, central **380**. The purified-enzyme value (383) is the only direct mapping found, and its assay temperature is not known from the abstract. The in vivo route (200 to 450 µmol m⁻² s⁻¹ over 2 to 5 % of a typical 1.5 to 2 g N m⁻² as PEPC protein) gives a few hundred to about a thousand and is too loosely paired to bound it. The documentation's 150 sits at the low end. Irrelevant to the shipped C3 types.

### 3.6 XKCO24: Michaelis constant of PEPC (C4 only)

**Meaning and units.** Compared with CO2L (`stomate.f:225-226`), so it is the PEPC half-saturation expressed as **aqueous CO2 in µM**, although PEPC uses bicarbonate. No temperature function is applied. Documentation value 3.0 µM (Lawlor 1993); shipped 0.

**How it maps.** A bicarbonate Km converts to a CO2 basis through the carbonic anhydrase equilibrium, $K_{CO_2}=K_{HCO_3^-}/10^{(pH-pK_a)}$. [Boyd 2015](https://doi.org/10.1104/pp.15.00586) use pH 7.2 and pK_a 6.12 for the mesophyll cytosol at 25 °C, a divisor of 12.0. A gas-phase Kp converts with SCO2 = 0.03293.

| Value as reported | Units | Converted (µM CO2) | Context | Source |
|---|---|---|---|---|
| 62.8 ± 5.0 (table), 60.2 (text); 16.0 ± 1.3 Pa CO2 | µM HCO3⁻; Pa, 25 °C | 5.2 | *S. viridis* | [Boyd 2015](https://doi.org/10.1104/pp.15.00586) |
| 82 | µbar CO2 | 2.7 | C4 *Flaveria trinervia* PEPC, adopted as the model default | [DiMario 2019](https://doi.org/10.1093/jxb/ery403), value as tabulated by [von Caemmerer 2021](https://doi.org/10.1093/jxb/erab266) |
| 0.02 | mM HCO3⁻ (abstract only) | 1.7 (using Boyd's pH and pK_a) | maize | [Uedan 1976](https://doi.org/10.1104/pp.57.6.906) |

**Derived window.** **[1.5, 6] µM**, central **3** (the documentation's 3.0 sits in the middle). The conversion depends on the assumed cytosolic pH; one pH unit shifts it tenfold, so the window holds only for pH near 7.2. Inactive in the shipped types.

### 3.7 RUBP: fraction of leaf protein in Rubisco

**Meaning and units.** g Rubisco per g leaf protein, where ecosys leaf protein = 6.25 x leaf N (2.5 g protein C per g N, times 2.5). Because Rubisco is 16.1 % N ([Rogers 2014](https://doi.org/10.1007/s11120-013-9818-1): 6.22 g Rubisco per g Rubisco N), **RUBP equals the fraction of total leaf N in Rubisco** (FLNR) to within 0.5 %. Shipped 0.125.

**The denominator trap.** Rubisco "represents about 40% of soluble protein" (Eckardt et al. 1997, quoted by [Evans 2019](https://doi.org/10.1093/jxb/ery366)) "or 20% of leaf nitrogen" (Evans and Seemann 1984, same source). The model's denominator is total leaf N, so soluble-protein fractions must not be used; they are about twice too large.

| Value as reported | Units | Converted (RUBP) | Context | Source |
|---|---|---|---|---|
| 10 to 27 % | of leaf N | 0.10 to 0.27 | *Chenopodium album* (C3) over leaf N | [Sage 1987](https://doi.org/10.1104/pp.85.2.355) (abstract only) |
| 5 to 9 % | of leaf N | 0.05 to 0.09 | *Amaranthus retroflexus* (C4) | [Sage 1987](https://doi.org/10.1104/pp.85.2.355) (abstract only) |
| 6 % (low light) to 20 % (high light); 6 to 11 % | of leaf N | 0.06 to 0.20; 0.06 to 0.11 | *Phaseolus vulgaris* (sun); *Alocasia macrorrhiza* (shade) | [Seemann 1987](https://doi.org/10.1104/pp.84.3.796) (abstract only) |
| about 20 % | of leaf N | 0.20 | generalized C3 leaf | [Evans 2019](https://doi.org/10.1093/jxb/ery366) |
| up to 34 % (*Arctophila fulva*); seven-species mean about 30 % above the CLM Arctic value | of leaf N, derived from Vcmax25 and Na with Rogers' constants | up to 0.34 | Arctic tundra, Utqiaġvik, Alaska | [Rogers 2017](https://doi.org/10.1111/nph.14740) |

**Derived window.** C3: **[0.06, 0.34]**, central **0.20**. The window spans shade to high-light, high-N leaves; tundra species sit high ([Rogers 2017](https://doi.org/10.1111/nph.14740)). C4: **[0.05, 0.09]**, central **0.07**. **Shipped 0.125 is inside (lower half).** RUBP is confounded with VCMX (section 1.6); if VCMX is calibrated, hold RUBP, or vice versa.

### 3.8 PEPC: fraction of leaf protein in PEP carboxylase (C4 only)

**Meaning and units.** g PEPC per g leaf protein (6.25 x leaf N basis), so the fraction of leaf N in PEPC if PEPC is about 16 % N (not verified for PEPC). Documentation value 0.025 ($[N_{\mathrm{pep}(m4)}]'$); shipped 0.

**Reported values.** 2 to 5 % of leaf N in *Amaranthus retroflexus* (C4), with the PEPC-to-Rubisco activity ratio 4 to 7 ([Sage 1987](https://doi.org/10.1104/pp.85.2.355), abstract only).

**Derived window.** **[0.02, 0.05]**, central **0.03**, from a single species; widen if a second C4 source is added. Inactive in the shipped types.

### 3.9 ETMX: specific chlorophyll electron transport activity

**Meaning and units.** Light-saturated electron transport per g of chlorophyll, with chlorophyll mass = CHL x 6.25 x leaf N, at the reference temperature. File units µmol e⁻ g⁻¹ chlorophyll s⁻¹, x2.5 on read. Shipped 405 (450 in black spruce, bspruce2*). The documentation lists $V_j'$ = 450, attributed to Farquhar et al. (1980).

**What "chlorophyll" means here.** Two readings are possible: pigment mass, or pigment-protein complexes. The numbers decide it. Chlorophyll-associated protein N is 8 to 22 % of leaf N ([Walker 2018](https://doi.org/10.1104/pp.17.01401)), which on the model's basis would be CHL of 0.08 to 0.22, three to nine times the documented 0.025. The pigment reading instead gives CHL of about 0.026 for field soybean (section 3.10), matching 0.025, and puts ETMX in the range of measured electron transport per g of pigment (below). **I therefore read "chlorophyll" as pigment mass (chlorophyll a + b).**

**How it maps.** Electron transport capacity per mol chlorophyll converts with the molar mass of chlorophyll a, 893.5 g mol⁻¹ (C55H72MgN4O5): 1 mmol e⁻ (mol Chl)⁻¹ s⁻¹ = 1.119 µmol e⁻ g⁻¹ s⁻¹.

| Value as reported | Units | Converted (file units) | Context | Source |
|---|---|---|---|---|
| 161 (150 to 174) | mmol e⁻ (mol Chl)⁻¹ s⁻¹, fitted minimum capacity | 180 | cucumber, constant low light | [Graefe 2022](https://doi.org/10.3389/fpls.2022.889709) |
| 304 (273 to 336) | mmol e⁻ (mol Chl)⁻¹ s⁻¹, fitted | 340 | greenhouse tomato crop | [Graefe 2022](https://doi.org/10.3389/fpls.2022.889709) |
| ratio of maximum to minimum capacity per Chl = 2.6 (Evans and Seemann 1989, as used by Graefe) | dimensionless | 161 x 2.6 = 419 mmol mol⁻¹ s⁻¹ = 468 | bulk leaves of several species | [Graefe 2022](https://doi.org/10.3389/fpls.2022.889709) |
| 155 | mol e⁻ (mol cyt f)⁻¹ s⁻¹ | not convertible without a cyt f to Chl ratio | generalized C3 leaf | [Evans 2019](https://doi.org/10.1093/jxb/ery366) |
| 405; 450 | file values | 405 = 362 mmol mol⁻¹ s⁻¹; 450 = 402 | ecosys shipped types | this repository |

**Derived window.** **[180, 480]**, central **340**: shade-acclimated per-chlorophyll capacity at the bottom, sun-leaf capacity at the top. **Shipped 405 and 450 are both inside**, in the upper (sun-leaf) half. The per-chlorophyll values above are fitted model parameters built on measurements, not direct assays, so the window rests on two studies; treat it as moderately constrained. ETMX is confounded with CHL (section 1.6), and the Jmax-to-Vcmax check of section 2.2 constrains ETMX x CHL jointly.

### 3.10 CHL: fraction of leaf protein in chlorophyll

**Meaning and units.** g chlorophyll (pigment, section 3.9) per g leaf protein (6.25 x leaf N basis). In C3 types it is the mesophyll chlorophyll; in C4 types the bundle-sheath chlorophyll. Shipped 0.025.

**How it maps.** $\mathrm{CHL}=(\text{g Chl per g leaf N})/6.25$. Chlorophyll itself carries N (four N atoms; "0.06 g N mmol Chl⁻¹", [Walker 2018](https://doi.org/10.1104/pp.17.01401)), about 6.3 % of its mass, but the model counts it inside protein, which is a small inconsistency of no consequence for the window. A second mapping uses the Rubisco-to-chlorophyll mass ratio, since in the model it equals RUBP/CHL (5.0 g g⁻¹ shipped).

| Value as reported | Units | Converted (CHL) | Context | Source |
|---|---|---|---|---|
| 1.75 g N m⁻² and 320 µmol Chl m⁻² (Ainsworth et al. 2007, as cited) | per leaf area | 320e-6 x 893.5 / 1.75 = 0.163 g Chl (g N)⁻¹, so CHL = 0.026 | field soybean | [Walker 2018](https://doi.org/10.1104/pp.17.01401) |
| Chl about 100 to 500 µmol m⁻² across 67 accessions | per leaf area | 0.008 to 0.041 if leaf N were 1.75 g m⁻² throughout (not paired; illustrative) | soybean panel | [Walker 2018](https://doi.org/10.1104/pp.17.01401) |
| Rubisco/Chl 6 g g⁻¹ (high N) to 1.5 (low N); 2 to 0.5 | mass ratio | RUBP/CHL: shipped 5.0 sits near the sun, high-N end | *Phaseolus vulgaris*; *Alocasia macrorrhiza* (shade) | [Seemann 1987](https://doi.org/10.1104/pp.84.3.796) (abstract only) |

**Derived window.** **[0.01, 0.06]**, central **0.026**, for canopies of sun-exposed leaves; shade-adapted understory types could justify up to about 0.12 (Rubisco/Chl near 0.5 at RUBP near 0.06). The lichen and moss types (lich62, moss62) have no vascular-plant data here; the window is a placeholder for them. **Shipped 0.025 is inside.** Confounded with ETMX (section 1.6).

### 3.11 CHL4: fraction of leaf protein in C4 mesophyll chlorophyll (C4 only)

**Meaning and units.** As CHL, for the C4 mesophyll; it pairs with ETMX to give the C4 mesophyll electron transport (`stomate.f:239`). Documentation value 0.05 ($[N_{\mathrm{chl}(m4)}]'$, "ratio of chlorophyll N in C4 mesophyll to total leaf N", the same 0.05 for the bundle sheath). Shipped 0.

**Derived window.** **Provisional.** No source found reports the mesophyll share of C4 leaf chlorophyll on a leaf-N basis. Note also that the documentation states its C4 chlorophyll terms as "chlorophyll N per leaf N", which is a different quantity from the C3 "fraction of leaf protein in chlorophyll" the code applies to both. A bound would need a measured C4 mesophyll/bundle-sheath chlorophyll split together with total chlorophyll per N; until then, a pragmatic placeholder is that CHL + CHL4 for a C4 type should fall inside the C3 CHL window of section 3.10. Inactive in the shipped types.

## 4. Notes

- **The four C4-only fields (VCMX4, XKCO24, PEPC, CHL4) are inactive in all 8 shipped plant types** (ICTYP = 3 for all; `shipped_plant_type_values.tsv`). They have no effect on any output of a case built from these types and should be left out of its sensitivity design.
- **Measured versus assumed.** Measured: the $k_\mathrm{cat}$, Km, specificity and Γ* values (Orr, Bouvier, Flamholz, Bernacchi, Boyd), the N fractions (Sage, Seemann), the soybean chlorophyll and N (Walker). Literature-derived constants used by other models: Rogers' 47.3 and 6.22, the von Caemmerer C4 defaults, the Kattge and Knorr acclimation formula as implemented in CLM. Fitted model parameters built on data: Graefe's per-chlorophyll capacities.
- **Abstract-only or secondary values** are flagged in the tables: Sage 1987, Seemann 1987, Seemann 1984, Sage 2002, Uedan 1976 and Mareš 1979 were read as abstracts; the Bernacchi 2001 constants come from the table in Kim 2013; the DiMario 2019 Kp comes from von Caemmerer 2021's table. Farquhar et al. 1980, the documentation's source for VCMX, VOMX, ETMX, XKCO2 and XKO2, was not readable (paywalled), so whether ecosys's pairing of 12.5 and 500 with the 0.21 ratio follows the original could not be checked.
- **Documentation versus code**, recorded rather than resolved: the C4 bundle-sheath Rubisco has its own documented constants ($V_{b\max(b4)}'$ 75, $[N_{\mathrm{rub}(b4)}]'$ 0.025, $K_{c(b4)}$ 30 µM) but the code reuses VCMX, RUBP and XKCO2 for it; the Kc activation energy is 40 kJ mol⁻¹ in the code and 55 kJ mol⁻¹ in the documentation table; the table's unit for $M_{L,\mathrm{prot}}$ ("g N m⁻²") contradicts equation C12 and the code (g C m⁻²).

## References

- Bernacchi CJ, Singsaas EL, Pimentel C, Portis AR Jr, Long SP (2001). Improved temperature response functions for models of Rubisco-limited photosynthesis. *Plant, Cell & Environment* 24:253-259. [Bernacchi 2001](https://doi.org/10.1111/j.1365-3040.2001.00668.x) (25 °C constants taken from the table in Kim 2013)
- Bernacchi CJ, Portis AR, Nakano H, von Caemmerer S, Long SP (2002). Temperature response of mesophyll conductance. Implications for the determination of Rubisco enzyme kinetics and for limitations to photosynthesis in vivo. *Plant Physiology* 130:1992-1998. [Bernacchi 2002](https://doi.org/10.1104/pp.008250)
- Bouvier JW, Emms DM, Rhodes T, et al. (2021). Rubisco adaptation is more limited by phylogenetic constraint than by catalytic trade-off. *Molecular Biology and Evolution* 38:2880-2896. [Bouvier 2021](https://doi.org/10.1093/molbev/msab079)
- Boyd RA, Gandin A, Cousins AB (2015). Temperature response of C4 photosynthesis: biochemical analysis of Rubisco, phosphoenolpyruvate carboxylase and carbonic anhydrase in *Setaria viridis*. *Plant Physiology* 169:1850-1861. [Boyd 2015](https://doi.org/10.1104/pp.15.00586)
- DiMario RJ, Cousins AB (2019). A single serine to alanine substitution decreases bicarbonate affinity of phosphoenolpyruvate carboxylase in C4 *Flaveria trinervia*. *Journal of Experimental Botany* 70:995-1004 (published online 2018-12-04). [DiMario 2019](https://doi.org/10.1093/jxb/ery403) (value via von Caemmerer 2021)
- Evans JR, Clarke VC (2019). The nitrogen cost of photosynthesis. *Journal of Experimental Botany* 70:7-15 (published online 2018-10-23). [Evans 2019](https://doi.org/10.1093/jxb/ery366)
- Farquhar GD, von Caemmerer S, Berry JA (1980). A biochemical model of photosynthetic CO2 assimilation in leaves of C3 species. *Planta* 149:78-90. [Farquhar 1980](https://doi.org/10.1007/BF00386231) (cited as the documentation's source; not read)
- Flamholz AI, Prywes N, Moran U, et al. (2019). Revisiting trade-offs between Rubisco kinetic parameters. *Biochemistry* 58:3365-3376. [Flamholz 2019](https://doi.org/10.1021/acs.biochem.9b00237)
- Graefe J, Yu W, Körner O (2022). A photosynthetic light acclimation model accounting for the effects of leaf age, chlorophyll content, and intra-leaf radiation transfer. *Frontiers in Plant Science* 13. [Graefe 2022](https://doi.org/10.3389/fpls.2022.889709)
- Kattge J, Knorr W (2007). Temperature acclimation in a biochemical model of photosynthesis: a reanalysis of data from 36 species. *Plant, Cell & Environment* 30:1176-1190. [Kattge 2007](https://doi.org/10.1111/j.1365-3040.2007.01690.x) (formula via Rogers 2017, Table 1)
- Kim S-H, Jeong JH, Nackley LL (2013). Photosynthetic and transpiration responses to light, CO2, temperature, and leaf senescence in garlic: analysis and modeling. *Journal of the American Society for Horticultural Science* 138:149-156. [Kim 2013](https://doi.org/10.21273/JASHS.138.2.149)
- Mareš J, Barthová J, Leblová S (1979). Purification and properties of phosphoenolpyruvate carboxylase from green leaves of maize. *Collection of Czechoslovak Chemical Communications* 44:1835-1840. [Mareš 1979](https://doi.org/10.1135/cccc19791835) (abstract only)
- Orr DJ, Alcântara A, Kapralov MV, Andralojc PJ, Carmo-Silva E, Parry MAJ (2016). Surveying Rubisco diversity and temperature response to improve crop photosynthetic efficiency. *Plant Physiology* 172:707-717. [Orr 2016](https://doi.org/10.1104/pp.16.00750)
- Rogers A (2014). The use and misuse of Vc,max in Earth System Models. *Photosynthesis Research* 119:15-29 (published online 2013-04-07). [Rogers 2014](https://doi.org/10.1007/s11120-013-9818-1) (constants via Rogers 2017)
- Rogers A, Serbin SP, Ely KS, Sloan VL, Wullschleger SD (2017). Terrestrial biosphere models underestimate photosynthetic capacity and CO2 assimilation in the Arctic. *New Phytologist* 216:1090-1103. [Rogers 2017](https://doi.org/10.1111/nph.14740) (read as the accepted manuscript, BNL-114195-2017-JA)
- Sage RF (2002). Variation in the kcat of Rubisco in C3 and C4 plants and some implications for photosynthetic performance at high and low temperature. *Journal of Experimental Botany* 53:609-620. [Sage 2002](https://doi.org/10.1093/jexbot/53.369.609) (abstract only)
- Sage RF, Pearcy RW, Seemann JR (1987). The nitrogen use efficiency of C3 and C4 plants. III. Leaf nitrogen effects on the activity of carboxylating enzymes in *Chenopodium album* (L.) and *Amaranthus retroflexus* (L.). *Plant Physiology* 85:355-359. [Sage 1987](https://doi.org/10.1104/pp.85.2.355) (abstract only)
- Saschenbrecker S, Bracher A, Rao KV, Rao BV, Hartl FU, Hayer-Hartl M (2007). Structure and function of RbcX, an assembly chaperone for hexadecameric Rubisco. *Cell* 129:1189-1200. [Saschenbrecker 2007](https://doi.org/10.1016/j.cell.2007.04.025) (abstract only)
- Seemann JR, Badger MR, Berry JA (1984). Variations in the specific activity of ribulose-1,5-bisphosphate carboxylase between species utilizing differing photosynthetic pathways. *Plant Physiology* 74:791-794. [Seemann 1984](https://doi.org/10.1104/pp.74.4.791) (abstract only)
- Seemann JR, Sharkey TD, Wang J, Osmond CB (1987). Environmental effects on photosynthesis, nitrogen-use efficiency, and metabolite pools in leaves of sun and shade plants. *Plant Physiology* 84:796-802. [Seemann 1987](https://doi.org/10.1104/pp.84.3.796) (abstract only)
- Uedan K, Sugiyama T (1976). Purification and characterization of phosphoenolpyruvate carboxylase from maize leaves. *Plant Physiology* 57:906-910. [Uedan 1976](https://doi.org/10.1104/pp.57.6.906) (abstract only)
- von Caemmerer S (2021). Updating the steady-state model of C4 photosynthesis. *Journal of Experimental Botany* 72:6003-6017. [von Caemmerer 2021](https://doi.org/10.1093/jxb/erab266)
- Walker BJ, Drewry DT, Slattery RA, VanLoocke A, Cho YB, Ort DR (2018). Chlorophyll can be reduced in crop canopies with little penalty to photosynthesis. *Plant Physiology* 176:1215-1232 (published online 2017-10-23). [Walker 2018](https://doi.org/10.1104/pp.17.01401)

DOIs validated via Crossref on 2026-11-28 (title, first author and year checked for each; where the online and issue years differ, both are given above).
