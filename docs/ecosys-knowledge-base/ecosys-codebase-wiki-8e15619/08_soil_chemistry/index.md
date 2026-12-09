**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Soil chemistry: topic map for `starte.f` (initial soil, rain and irrigation chemistry) and `solute.f` (hourly solute transformations), the soil-file inputs they use, the salt option, and the behaviors a calibration must know
**Last verified:** 2026-11-27

# 08 Soil chemistry

This section documents the two routines that hold the inorganic soil chemistry of ecosys: `STARTE` (`f77src/ecosys_core/starte.f:1`), whose header says it "initializes all soil chemistry variables" (`f77src/ecosys_core/starte.f:3`), and `SOLUTE` (`f77src/ecosys_core/solute.f:1`), which "calculates all solute transformations from thermodynamic equilibria" (`f77src/ecosys_core/solute.f:3-4`). Every line number refers to ecosys commit `8e15619314a09668ccac0b515783b023cdb6dab6`; paths are relative to the ecosys source root. Microbial transformations (mineralization, nitrification, denitrification) are in [07_soil_biology](../07_soil_biology/index.md); lateral and vertical solute transport, including the extra salt fluxes, is in [05_salt_transport_and_erosion](../05_salt_transport_and_erosion/index.md); the soil file itself is in [02_inputs_and_initialization](../02_inputs_and_initialization/soil_file.md).

## Pages in this section

| Page | What it covers |
|---|---|
| [initial_soil_chemistry.md](initial_soil_chemistry.md) | `STARTE`: when each of its three branches (rain, irrigation, soil) runs, which soil-file rows it reads, the initial ionic strength and gas solubility, the closed-form phosphate sorption, the initial cation partition, the 1000-step relaxation toward equilibrium, and the state variables it writes |
| [phosphorus_sorption_and_precipitation.md](phosphorus_sorption_and_precipitation.md) | Hourly phosphate chemistry in `SOLUTE`: band and non-band zones, the five phosphate minerals, anion exchange on R-OH sites, H2PO4/HPO4 speciation, the surface-litter variant, and the band geometry |
| [ammonium_urea_and_cation_exchange.md](ammonium_urea_and_cation_exchange.md) | Urea hydrolysis and its inhibitor, fertilizer dissolution, NH4 concentrations from the other modules' hourly totals, Gapon cation exchange, NH4/NH3 speciation, the litter exchanger |
| [which_reactions_run_without_the_salt_option.md](which_reactions_run_without_the_salt_option.md) | The salt switch `ISALTG`; reaction-by-reaction table of what runs with and without it; pH held at the soil-file value; carbonate, activity coefficients, ion pairs, Al and Fe hydroxides, calcite and gypsum |
| [equilibrium_constants.md](equilibrium_constants.md) | Every hard-coded constant in both files: dissolution and dissociation constants, the derived constants built from them, gas solubility coefficients, rate factors and caps, with value, line and reaction; how far each reaction moves per hour |

## Where the two routines run

| Routine | When | What it hands on | Citation |
|---|---|---|---|
| `STARTE` | once per scene, after `STARTQ` and before the daily loop; its soil branch only on the first scene of a run that is not a restart | concentrations of rain and irrigation water; initial soil solute masses, exchangeable ions, precipitates and gases | `f77src/ecosys_driver/soil.f:82-85`, `f77src/ecosys_core/starte.f:122` |
| `SOLUTE` | every hour, after `EXTRACT` and before `TRNSFR` | hourly transformation fluxes `TR*` per layer, which `HOUR1` zeroes each hour and `REDIST` adds to the state | `f77src/ecosys_driver/soil.f:146-149`, `f77src/ecosys_core/hour1.f:1278-1285`, `f77src/ecosys_core/redist.f:4625-4630`, `f77src/ecosys_core/redist.f:4684` |

`SOLUTE` loops over every cell and every layer from `NU` to `NL` independently (`f77src/ecosys_core/solute.f:105-107`) and skips a layer with no liquid water (`f77src/ecosys_core/solute.f:108-109`), then treats the surface litter layer 0 (`f77src/ecosys_core/solute.f:3585`). It moves nothing between layers or cells; that is done by `TRNSFR` and `TRNSFRS`. Because it reads the hourly totals of `NITRO`, `UPTAKE` and `EXTRACT` before they are applied (for example `-TUPNH4+XNH4S` at `f77src/ecosys_core/solute.f:275`), its concentrations anticipate the other modules' changes for the same hour.

## Units used throughout

Solution concentrations are mol m-3 of water: masses are divided by the water volume (`f77src/ecosys_core/solute.f:277`, `f77src/ecosys_core/solute.f:457-468`), and H+ is `10**(-(pH-3))` (`f77src/ecosys_core/solute.f:619`), which is mol m-3 because 1 mol L-1 equals 1000 mol m-3. The constants are expressed on the same basis (for example the NH4 dissociation constant `DPN4=5.7E-07`, `f77src/ecosys_core/solute.f:51`; see [equilibrium_constants.md](equilibrium_constants.md)). Exchangeable and precipitated amounts are mol per Mg of soil inside the routine (divided by the soil mass `BKVL` at `f77src/ecosys_core/solute.f:339-348` and `f77src/ecosys_core/solute.f:572-590`). The stored masses carry N and P as g N and g P (the factors 14 and 31 at `f77src/ecosys_core/solute.f:274`, `f77src/ecosys_core/solute.f:334`), and every other ion as mol (`f77src/ecosys_core/starte.f:1749-1781`).

## Soil-file inputs the chemistry uses

Variable names are those of the soil-file reader; rows, units and the conversion to mol Mg-1 are on [soil_file.md](../02_inputs_and_initialization/soil_file.md).

| Soil-file variable (row) | Used by | How | Citation |
|---|---|---|---|
| `PH` (12) | `STARTE` and `SOLUTE`, every hour | sets H+ and OH-; never recomputed by the chemistry (see [which_reactions_run_without_the_salt_option.md](which_reactions_run_without_the_salt_option.md)) | `starte.f:149`, `solute.f:619`, `solute.f:2277`, `solute.f:2672` |
| `PH(0)` (header, position 4) | `SOLUTE`, litter | pH of the surface litter | `solute.f:3729` |
| `CEC` (13) | `STARTE` | exchange capacity `XCEC=max(CNH4,CEC)*BKVL`; afterwards changed only where `REDIST` moves soil material | `starte.f:147`, `redist.f:309-320`, `redist.f:8744` |
| `AEC` (14) | `STARTE` | phosphate sorption capacity `XAEC=max(CPO4,AEC)*BKVL` | `starte.f:148`, `starte.f:292` |
| `CNH4` (19) | `STARTE` | soluble plus exchangeable NH4, all placed on the exchanger first, then desorbed | `starte.f:128`, `starte.f:386` |
| `CNO3` (20) | `STARTE` | soluble NO3, no reaction | `starte.f:129`, `starte.f:1734` |
| `CPO4` (21) | `STARTE` | soluble plus adsorbed phosphate, split by a closed-form sorption equilibrium | `starte.f:130`, `starte.f:291-320` |
| `CAL`, `CFE` (22, 23) | `STARTE`; `SOLUTE` every hour without the salt option | capped by the Al(OH)3 and Fe(OH)3 solubility at the layer pH; a negative value means "use the solubility limit" | `starte.f:233-242`, `solute.f:2674-2683` |
| `CCA` (24) | `STARTE`; `SOLUTE` every hour without the salt option | capped by calcite solubility at the current CO2; a negative value is also treated as unknown | `starte.f:243-247`, `solute.f:2692-2696` |
| `CMG`, `CNA`, `CKA`, `CSO4`, `CCL` (25-29) | `STARTE` | initial solute masses of the other major ions | `starte.f:134-138`, `starte.f:1753-1758` |
| `CALPO`, `CFEPO`, `CCAPD`, `CCAPH` (30-33) | `STARTE` | initial AlPO4, FePO4, CaHPO4 and apatite | `starte.f:139-142`, `starte.f:359-362` |
| `CALOH`, `CFEOH`, `CCACO`, `CCASO` (34-37) | `STARTE` | initial Al(OH)3, Fe(OH)3, CaCO3 and CaSO4 | `starte.f:143-146`, `starte.f:355-358` |
| `GKC4`, `GKCH`, `GKCA`, `GKCM`, `GKCN`, `GKCK` (38-43) | `STARTE` and `SOLUTE`, every hour | Gapon selectivity coefficients Ca-NH4, Ca-H, Ca-Al, Ca-Mg, Ca-Na, Ca-K; `GKCA` also serves Fe | `starte.f:368-379`, `solute.f:1741-1754`, `solute.f:2986-2999` |
| `CORGC` (15), through the layer organic C `ORGC` | `STARTE` and `SOLUTE` with the salt option, and the litter exchanger | carboxyl exchange sites `COOH*ORGC` | `starte.f:337`, `solute.f:583`, `solute.f:3821` |
| `BKDSI` (3) and `THW` (44), through the soil mass `BKVL` and water volume `VOLW` | both | convert concentrations to masses | `starte.f:1730-1736`, `starte.f:1873-1905` |
| `RSN(2,L)` (53), manure N, through `OSN(1,2,L)` | `STARTE` | half of the N in the manure protein fraction becomes soluble NH4 at the start | `starte.f:1915-1916`, `starts.f:926-930` |

Inputs from other files: the salt option `ISALTG`, atmospheric gas concentrations, the mean annual air temperature `ATCA` and the water table come from the site file ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)); rain chemistry `PHR`, `CN4R` to `CCLR` from the weather file (`f77src/ecosys_core/reads.f:699-713`); irrigation chemistry `PHQ`, `CN4Q` to `CCLQ` from the irrigation file ([management_files.md](../02_inputs_and_initialization/management_files.md)).

## The first A2MC case: a five-cell hillslope transect

Each transect position is a cell with its own soil file (one topography block per position), so pH, CEC, AEC, the solute rows and the Gapon coefficients can differ by position and by layer. The chemistry of one position never sees another position's chemistry directly: `SOLUTE` has no lateral term, and solutes reach a neighbor only through transport. The salt option, by contrast, is a single scalar for the whole grid (`ISALTG` in the common block, `f77src/ecosys_core/blkc.h:10`, read once at `f77src/ecosys_core/readi.f:77`), so all five positions run the same set of reactions. The shipped sample site file sets `ISALTG=0` ([site_and_topography_files.md](../02_inputs_and_initialization/site_and_topography_files.md)).

## What a calibration must know

1. **pH is an input, not a result.** Both branches set H+ from the soil-file `PH` at every hour (`f77src/ecosys_core/solute.f:619`, `f77src/ecosys_core/solute.f:2672`); with the salt option the H+ produced by the reactions is reset to that value at the end of the step (`f77src/ecosys_core/solute.f:2277-2282`). The only other writer of `PH` is `REDIST`, when it moves matter between layers whose boundaries change (`f77src/ecosys_core/redist.f:7028`, `f77src/ecosys_core/redist.f:7131`). The microbial H+ source `XZHYS` is zeroed every hour (`f77src/ecosys_core/hour1.f:1277`) and its only assignment in `NITRO` is commented out (`f77src/ecosys_core/nitro.f:3533-3536`). Perturbing pH in the soil file changes the chemistry for the whole run.
2. **Without the salt option, Al, Fe and Ca come from the soil file every hour.** `SOLUTE` reads `CAL`, `CFE` and `CCA` from the soil-file arrays, not from the evolving solute masses (`f77src/ecosys_core/solute.f:2674-2696`), and those arrays are written only by the reader (`f77src/ecosys_core/readi.f:291-293`, `f77src/ecosys_core/readi.f:559-561`). They control which phosphate mineral precipitates.
3. **The hourly chemistry is a rate-limited step, not an equilibrium solve.** `SOLUTE` runs one pass per hour (`MRXN=1`, `f77src/ecosys_core/solute.f:88`), and each reaction moves a fixed fraction of its distance to equilibrium: 0.25 to 0.5 % per hour for precipitation and dissolution, 5 % for exchange (`f77src/ecosys_core/solute.f:88-90`). These fractions are hard-coded. Details: [equilibrium_constants.md](equilibrium_constants.md).
4. **No constant depends on temperature.** The equilibrium constants are `PARAMETER` values (`f77src/ecosys_core/solute.f:47-83`) and no soil temperature appears in `SOLUTE`; only urea hydrolysis carries a microbial temperature factor (`f77src/ecosys_core/solute.f:191`). Gas solubility in `STARTE` uses the mean annual air temperature (`f77src/ecosys_core/starte.f:198-219`).
5. **The soil branch of `STARTE` runs once.** It requires the first scene and no restart (`DATA(20).EQ.'NO'.AND.IGO.EQ.0`, `f77src/ecosys_core/starte.f:122`); `IGO` is incremented after every scene (`f77src/ecosys_driver/main.f:107`). A later scene that re-runs `STARTS` (`f77src/ecosys_driver/soil.f:34`) does not re-equilibrate the soil chemistry.
6. **Exchange capacities do not follow organic matter.** `XCEC` and `XAEC` are set by `STARTE` and changed afterwards only where `REDIST` moves soil material: sediment sinking in a pond, erosion deposition, changes of layer boundaries and tillage mixing (`f77src/ecosys_core/redist.f:309-320`, `f77src/ecosys_core/redist.f:3995-3996`, `f77src/ecosys_core/redist.f:6274-6275`, `f77src/ecosys_core/redist.f:8744-8746`). Decomposition of soil organic matter does not change them.
7. **The surface litter always runs the reduced chemistry,** with or without the salt option: phosphate precipitation and NH4 exchange only, with precipitate amounts capped by fractions of litter carbon (`f77src/ecosys_core/solute.f:3580-3929`).
