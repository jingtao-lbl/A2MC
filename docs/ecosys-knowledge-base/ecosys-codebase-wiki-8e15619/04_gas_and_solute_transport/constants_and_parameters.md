**Source pin:** ecosys commit 8e15619 (master)
**Scope:** Hard-coded constants and input-file variables that control gas and solute transport in `trnsfr.f`, with the constants it inherits from `hour1.f`, `starts.f` and `watsub.f`, and the collected list of source surprises
**Last verified:** 2026-11-27

# Constants and parameters

None of the constants below is read from an input file. A calibration that wants to vary one must change the source (see the `model-evolution` workflow); the input-file variables are in the last table and are documented field by field in `02_inputs_and_initialization/` and `../../ecosys_input_fields_8e15619.yaml`.

## Constants declared in trnsfr.f

| Name | Value | Where | What it controls |
|---|---|---|---|
| `VFLWX` | 0.5 | `f77src/ecosys_core/trnsfr.f:191` | largest fraction of a compartment's content that advection can move through one face in one sub-step (micropore, macropore, runoff, snow drift, gas displacement, edge fluxes), and cap on the water velocity in the dispersion term (`f77src/ecosys_core/trnsfr.f:3275`, `f77src/ecosys_core/trnsfr.f:3497`, `f77src/ecosys_core/trnsfr.f:2342`, `f77src/ecosys_core/trnsfr.f:4556`) |
| `XFRS` | 0.05 | `f77src/ecosys_core/trnsfr.f:191` | largest macropore water, as a fraction of layer volume `VOLT`, counted in macropore-micropore mixing (`f77src/ecosys_core/trnsfr.f:2115`, `f77src/ecosys_core/trnsfr.f:4295`) |
| `DPN4` | 5.7E-07 | `f77src/ecosys_core/trnsfr.f:191` | declared but not used anywhere in `trnsfr.f` |
| boundary-layer multipliers | CO2 0.74, CH4 1.04, O2 0.83, N2 0.86, N2O 0.74, NH3 1.02, H2 2.08 | `f77src/ecosys_core/trnsfr.f:881-887` | per-gas scaling of `PARG(M)*XNPT` in the gas-phase soil-atmosphere exchange; no comment in the source |
| half-cell factor | 2.0 | `f77src/ecosys_core/trnsfr.f:4471`, `f77src/ecosys_core/trnsfr.f:4474` | interior gas conductance uses half-thickness paths; the soil-surface gas conductance has no such factor (`f77src/ecosys_core/trnsfr.f:2817`) |
| half-layer factor | 0.5 | `f77src/ecosys_core/trnsfr.f:1255-1256`, `f77src/ecosys_core/trnsfr.f:1391-1392` | path length of the aqueous exchange through the litter and soil water surface |
| molar masses | 14.0 (N), 31.0 (P) | `f77src/ecosys_core/trnsfr.f:326-335`, `f77src/ecosys_core/trnsfr.f:416-459`, `f77src/ecosys_core/trnsfr.f:726-735` | convert rain and irrigation concentrations from mole units to g N and g P |
| bubble molar masses | 12, 12, 32, 28, 28, 14, 2 for CO2, CH4, O2, N2, N2O, NH3, H2 | `f77src/ecosys_core/trnsfr.f:4873-4879` | convert dissolved g to moles for the bubbling test |
| `1.2194E+04` | mol K m-3 | `f77src/ecosys_core/trnsfr.f:4913` | moles of gas per m3 per kelvin at one atmosphere in the bubbling capacity `VTATM`; close to 101325 Pa divided by the gas constant |
| bubble fraction | 0.5 | `f77src/ecosys_core/trnsfr.f:4923` | share of the supersaturation removed per water sub-step |

## Constants inherited from starts.f

| Name | Value | Where | What it controls |
|---|---|---|---|
| `THETX` | 1.0E-03 | `f77src/ecosys_core/starts.f:93` | minimum air-filled porosity for any gas-phase flux and for air-water exchange (`f77src/ecosys_core/trnsfr.f:2803`, `f77src/ecosys_core/trnsfr.f:4454-4455`, `f77src/ecosys_core/trnsfr.f:4645`) |
| `POROQ` | 0.66 | `f77src/ecosys_core/starts.f:58` | tortuosity factor in every gas-phase conductance (`f77src/ecosys_core/trnsfr.f:2817`, `f77src/ecosys_core/trnsfr.f:4471`) |
| dispersivity | `DISP=0.20*DIST**1.07` | `f77src/ecosys_core/starts.f:690`, `f77src/ecosys_core/starts.f:695` | dispersion added to aqueous diffusion, multiplied by the capped water velocity (`f77src/ecosys_core/trnsfr.f:3496-3497`) |
| `PSIHY` | -2500.0 MPa | `f77src/ecosys_core/starts.f:36`, `f77src/ecosys_core/starts.f:56` | hygroscopic potential that sets `THETY` (`f77src/ecosys_core/hour1.f:856-857`), below which aqueous diffusion and bubbling stop (`f77src/ecosys_core/trnsfr.f:3347-3348`, `f77src/ecosys_core/trnsfr.f:4872`) |
| `XNPD` | `600.0*XNPG` | `f77src/ecosys_core/starts.f:81` | time-step factor in the air-water rate constant `DFGS` |

## Diffusivities from hour1.f

Values are in m2 h-1 at 298.15 K (`f77src/ecosys_core/hour1.f:64-79`). Gas values are scaled by `(TKS/298.15)**1.75` and aqueous values by `(TKS/298.15)**6` each hour (`f77src/ecosys_core/hour1.f:1773-1774`), then by `XNPG` or `XNPH` in `TRNSFR` (`f77src/ecosys_core/trnsfr.f:769-788`).

| Species | Gas | Aqueous | Notes |
|---|---|---|---|
| CO2 | `CGSG=4.68E-02` | `CLSG=4.25E-06` | litter value `CLSGL(0)` never assigned (`f77src/ecosys_core/hour1.f:2236-2247`) |
| CH4 | `CHSG=7.80E-02` | `CQSG=7.08E-06` | |
| O2 | `OGSG=6.43E-02` | `OLSG=8.57E-06` | |
| N2 | `ZGSG=5.57E-02` | `ZLSG=7.34E-06` | |
| N2O | `Z2SG=5.57E-02` | `ZVSG=5.72E-06` | the surface volatilization code uses `ZNSG` instead (`f77src/ecosys_core/trnsfr.f:1261`, `f77src/ecosys_core/trnsfr.f:1397`) |
| NH3 | `ZHSG=6.67E-02` | `ZNSG=4.00E-06` | also used for NH4 (`f77src/ecosys_core/trnsfr.f:3502`); the surface volatilization code uses `ZVSG` (`f77src/ecosys_core/trnsfr.f:1262`, `f77src/ecosys_core/trnsfr.f:1398`) |
| H2 | `HGSG=5.57E-02` | `HLSG=7.34E-06` | both equal to the N2 values (`f77src/ecosys_core/hour1.f:79`) |
| NO3, NO2 | | `ZOSG=6.00E-06` | one value for both (`f77src/ecosys_core/trnsfr.f:3503`) |
| H2PO4, HPO4 | | `POSG=3.00E-06` | one value for both (`f77src/ecosys_core/trnsfr.f:3504`) |
| DOC, DON, DOP | | `OCSG=ONSG=OPSG=1.0E-08` | two to three orders of magnitude below the mineral solutes |
| acetate | | `OASG=3.64E-06` | |

## Solubilities from hour1.f

The Ostwald coefficient of each gas in soil water is `S*X/EXP(A*X*CSTR)*EXP(a-b*TCS)*FH2O`, with ionic strength `CSTR`, temperature `TCS` in degrees C and `FH2O=5.56E+04/(5.56E+04+CION)` (`f77src/ecosys_core/hour1.f:1862-1876`); in litter water the salting and activity terms are omitted (`f77src/ecosys_core/hour1.f:2207-2213`). Constants at `f77src/ecosys_core/hour1.f:86-89`.

| Gas | `S*X` | `A*X` | a | b |
|---|---|---|---|---|
| CO2 | `SCO2X=7.391E-01` | `ACO2X=0.14` | 0.843 | 0.0281 |
| CH4 | `SCH4X=3.156E-02` | `ACH4X=0.14` | 0.597 | 0.0199 |
| O2 | `SOXYX=2.925E-02` | `AOXYX=0.31` | 0.516 | 0.0172 |
| N2 | `SN2GX=1.510E-02` | `AN2GX=0.23` | 0.456 | 0.0152 |
| N2O | `SN2OX=5.241E-01` | `AN2OX=0.23` | 0.897 | 0.0299 |
| NH3 | `SNH3X=2.852E+02` | `ANH3X=0.07` | 0.513 | 0.0171 |
| H2 | `SH2GX=3.156E-02` | `AH2GX=0.14` | 0.597 | 0.0199 |

The H2 constants equal the CH4 constants. Atmospheric ppm values are converted to g m-3 with `5.36E-04` (CO2, CH4), `1.43E-03` (O2), `1.25E-03` (N2, N2O), `6.25E-04` (NH3) and `8.92E-05` (H2) times `273.15/TKA` (`f77src/ecosys_core/hour1.f:144-150`).

## Constants from watsub.f used by this routine

These are documented with their routine in `03_soil_water_and_energy`; they are listed here because they set how fast gases dissolve and how fast solutes diffuse.

| Name | Value | Where | What it controls |
|---|---|---|---|
| `Z1S`, `Z2SW`, `Z2SD`, `Z3SX` | 0.010, 12.0, 12.0, 0.50 | `f77src/ecosys_core/watsub.f:78` | soil air-water rate constant `DFGS=TFND1*XNPD*Z1S*EXP(-Z2S*(THETWA-Z3S))`, `Z3S=MAX(Z3SX,FC/POROS)` (`f77src/ecosys_core/watsub.f:873-879`) |
| `Z1R`, `Z2RW`, `Z2RD`, `Z3R` | 0.01, 12.0, 12.0, 0.50 | `f77src/ecosys_core/watsub.f:79` | litter air-water rate constant (`f77src/ecosys_core/watsub.f:768-773`) |
| micropore tortuosity | `0.7*THETWT**2*(1-FHOL)` | `f77src/ecosys_core/watsub.f:894` | aqueous diffusion in micropores |
| macropore tortuosity | `MIN(1.0,2.8*THETWH**3)*FHOL` | `f77src/ecosys_core/watsub.f:900` | aqueous diffusion in macropores |
| litter tortuosity | `0.7*THETWT**2` | `f77src/ecosys_core/watsub.f:783` | aqueous diffusion in litter |

## Input-file variables that reach this routine

| Variable | File and record | Role in TRNSFR | Documented on |
|---|---|---|---|
| `NPX`, `NPY` | options file record 11 | numbers of water and gas sub-steps, `NPH=NPX`, `NPT=NPY` (`f77src/ecosys_core/starts.f:67-69`) | `02_inputs_and_initialization/weather_and_options_files.md` |
| `OXYEG`, `Z2GEG`, `CO2EIG`, `CH4EG`, `Z2OEG`, `ZNH3EG` | site file record 2 | atmospheric concentrations `C*E` at the soil and litter surface, litter air, and air-equilibrium gases in rain and irrigation (`f77src/ecosys_core/readi.f:76`, `f77src/ecosys_core/hour1.f:144-170`) | `02_inputs_and_initialization/site_and_topography_files.md` |
| `NCNG` | site file record 3 | first direction of the flux loop: lateral coupling on or off (`f77src/ecosys_core/readi.f:77`, `f77src/ecosys_core/trnsfr.f:3157`) | same |
| `ISALTG` | site file record 3 | whether `TRNSFRS` adds salt solutes (`f77src/ecosys_core/trnsfrs.f:331`) | same |
| `RCHQNG`, `RCHQEG`, `RCHQSG`, `RCHQWG` | site file record 4 | runoff out through each edge allowed when non-zero (`f77src/ecosys_core/readi.f:78`, `f77src/ecosys_core/trnsfr.f:5111`) | same |
| `RCHGNUG` ... `RCHGWTG`, `RCHGDG` | site file record 4 | copied into `RCHGFU`, `RCHGFT` but not read in `TRNSFR`; they act through the water fluxes of `WATSUB` (`f77src/ecosys_core/trnsfr.f:5017-5018`) | same |
| `DHI`, `DVI` | site file | cell widths, hence face areas and lateral distances (`f77src/ecosys_core/starts.f:494-498`, `f77src/ecosys_core/starts.f:688`) | same |
| layer depths, bulk density `BKDS`, macropore fraction `FHOL`, field capacity `FC` | soil file | thicknesses, porosity and the `BKDS>0` gate of surface gas exchange, the micropore and macropore tortuosity split, and `Z3S` (`f77src/ecosys_core/trnsfr.f:2804`, `f77src/ecosys_core/watsub.f:873`, `f77src/ecosys_core/watsub.f:894`) | `02_inputs_and_initialization/soil_file.md` |
| initial `CNH4`, `CNO3`, `CPO4` | soil file | through `STARTE`, the concentrations `CN4U`, `CNOU`, `CH2PU` carried by water entering through a grid edge or the bottom (`f77src/ecosys_core/readi.f:556`, `f77src/ecosys_core/starte.f:1655-1693`, `f77src/ecosys_core/trnsfr.f:5332-5353`) | same |
| `CN4RIG`, `CNORIG`, `CPORG` | weather file precipitation-chemistry record | rain NH4, NO3, H2PO4 concentrations `CN4R`, `CNOR`, `CPOR`, re-speciated by `STARTE` and scaled by the climate-change factors in `WTHR` (`f77src/ecosys_core/reads.f:231`, `f77src/ecosys_core/reads.f:700-704`, `f77src/ecosys_core/starte.f:1545`, `f77src/ecosys_core/wthr.f:420-421`) | `02_inputs_and_initialization/weather_and_options_files.md` |
| `CN4QX`, `CNOQX`, `CPOQX` and the rest | irrigation records of the soil management files | irrigation concentrations by day, `CN4Q(I)`, `CNOQ(I)`, `CPOQ(I)` (`f77src/ecosys_core/trnsfr.f:417-426`, `f77src/ecosys_core/trnsfr.f:726-735`) | `02_inputs_and_initialization/management_files.md` |

## Source surprises, collected

Each is what the code does as written at this commit.

| Surprise | Effect | Citation |
|---|---|---|
| `CLSGL(0)`, the litter aqueous CO2 diffusivity, is never assigned | litter CO2 has no water-surface exchange and litter-soil CO2 diffusion reduces to dispersion, if the compiler zero-fills COMMON | `f77src/ecosys_core/trnsfr.f:604`, `f77src/ecosys_core/hour1.f:1354`, `f77src/ecosys_core/hour1.f:1783`, `f77src/ecosys_core/hour1.f:2236-2247` |
| N2O and NH3 aqueous diffusivities swapped in surface volatilization | N2O coefficient 30 percent low, NH3 43 percent high, at litter and soil surface | `f77src/ecosys_core/trnsfr.f:1261-1262`, `f77src/ecosys_core/trnsfr.f:1397-1398` |
| H2 macropore diffusion uses the NH4/NH3 conductance | H2 moves in macropores with `ZNSG` instead of `HLSG` | `f77src/ecosys_core/trnsfr.f:3956` |
| edge and bottom inflow of NH4, NH3, NO3, HPO4, H2PO4 omits the factor 14 or 31 | entering water carries N at 1/14 and P at 1/31 of the initial soil-solution concentration | `f77src/ecosys_core/trnsfr.f:5332-5353`, `f77src/ecosys_core/starte.f:1730-1737` |
| edge and bottom inflow carries no dissolved gas or organic solute; run-on O2 `COXU=0` | water from outside the grid is O2-free | `f77src/ecosys_core/trnsfr.f:5326-5331`, `f77src/ecosys_core/trnsfr.f:5188-5197`, `f77src/ecosys_core/starte.f:1652` |
| run-on gas concentrations are scalars overwritten in the `STARTE` layer loop | they hold the last layer and cell initialized | `f77src/ecosys_core/blk2c.h:15`, `f77src/ecosys_core/starte.f:1650-1654` |
| edge gas expulsion computed on one gas step per water step with a per-gas-step water flux | gas leaving through edges with entering water is `1/NPT` of the displaced volume | `f77src/ecosys_core/trnsfr.f:5098`, `f77src/ecosys_core/trnsfr.f:5512`, `f77src/ecosys_core/trnsfr.f:5555-5587` |
| macropore advection downward reads the macropore-micropore exchange of the surface layer `NU` for every source layer | the correction is right for the top layer only | `f77src/ecosys_core/trnsfr.f:3610-3613` |
| macropore-micropore "diffusive" exchange uses no diffusivity | a volume-weighted relaxation by `XNPH` per water step | `f77src/ecosys_core/trnsfr.f:4281-4283`, `f77src/ecosys_core/trnsfr.f:4294-4299` |
| subsurface conductances `XDPTH`, `DISP` are set once at start-up | solute diffusion keeps initial geometry while gas conductance follows current layer thickness | `f77src/ecosys_core/starts.f:688-690`, `f77src/ecosys_core/trnsfr.f:4471-4476` |
| bubbling threshold is one atmosphere at every depth | no hydrostatic pressure below the water table | `f77src/ecosys_core/trnsfr.f:4913`, `f77src/ecosys_core/trnsfr.f:4922` |
| computed but unused: `FLVM` (air-volume change), `FLWU` (root water uptake), `CHY0` (H+ concentration), `CNH3S0`, `CNH4S0`, `XN`, `RCHGFU`, `RCHGFT`, `DPN4` | no pressure-driven air flow and no NH3/NH4 re-equilibration inside the sub-steps | `f77src/ecosys_core/trnsfr.f:1230`, `f77src/ecosys_core/trnsfr.f:666`, `f77src/ecosys_core/trnsfr.f:665`, `f77src/ecosys_core/trnsfr.f:3040-3043`, `f77src/ecosys_core/trnsfr.f:5015-5018`, `f77src/ecosys_core/trnsfr.f:191` |
