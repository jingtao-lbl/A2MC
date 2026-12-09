**Source pin:** ecosys commit 8e15619 (master)
**Scope:** State update of dissolved solutes, gases, salts, exchangeable ions, precipitates and sediment in the snowpack, the surface residue layer and the soil layers (`REDIST`)
**Last verified:** 2026-11-27

# Solute, gas and sediment state

Every solute and gas pool is updated once per hour by adding the net of the fluxes and reaction rates the earlier routines left behind: transport from `TRNSFR` and, with the salt option, `TRNSFRS` (`04_gas_and_solute_transport`, `05_salt_transport_and_erosion`), microbial production and uptake from `NITRO` (`07_soil_biology`), root exchange summed in `EXTRACT` (`10_plant_exchange`), and equilibrium reactions from `SOLUTE` (`08_soil_chemistry`). The transport terms are face sums built with the conventions in `lateral_and_boundary_fluxes_in_the_update.md`. Dissolved N and P and the gases are in g of N, P or the gas; exchangeable ions, precipitates and the salt ions are in mol, converted with 14 or 31 g per mol when they are added to the N and P stocks (`f77src/ecosys_core/redist.f:4962`, `f77src/ecosys_core/redist.f:4988-4993`) and weighted by charge when they are added to the ion stock (`f77src/ecosys_core/redist.f:5348-5367`).

## Soil layers

For each layer `L=NU..NL` (`f77src/ecosys_core/redist.f:4422`), each micropore pool gains a sum of terms from this list:

| Term | Meaning | Producer |
|---|---|---|
| `T*FLS`, `T*FLB` | net transport across the layer's faces in non-band and band soil | `TRNSFR` (summed at `f77src/ecosys_core/redist.f:2694-2783`) |
| `X*DFG` | dissolution from (positive) or volatilization to the soil air | `TRNSFR` (comment `f77src/ecosys_core/trnsfr.f:3093`) |
| `R*O` (`RCO2O`, `RCH4O`, `RUPOXO`, `RN2G`, `RN2O`, `RH2GO`) and `X*S` (`XNH4S`, `XNO3S`, `XNO2S`, `XH2PS`, `XH1PS`), `XN2GS` | microbial uptake (subtracted) and net mineral-N and P change; `XN2GS` is N2 fixation | `NITRO` (comments `f77src/ecosys_core/trnsfr.f:211-228`) |
| `TUP*` | root-soil gas and solute exchange, subtracted | `EXTRACT` (`f77src/ecosys_core/extract.f:172`) |
| `R*FLU`, `R*FBU` | solute carried by the subsurface water flux `FLU` | `TRNSFR` (comment `f77src/ecosys_core/trnsfr.f:711`) |
| `X*FXS`, `X*FXW`, `X*FXB` | macropore-to-micropore exchange (added to micropores, subtracted from macropores) | `TRNSFR` |
| `TR*` | equilibrium reactions (dissolution, precipitation, exchange) | `SOLUTE` (comments `f77src/ecosys_core/solute.f:2367-2370`) |
| `X*BBL` | bubble release (negative) | `TRNSFR` |

The update lines, in order:

| Pools | Citation |
|---|---|
| CO2, CH4, O2, N2, N2O, H2 in solution | `f77src/ecosys_core/redist.f:4582-4590`, `f77src/ecosys_core/redist.f:4607-4612`, `f77src/ecosys_core/redist.f:4622-4624` |
| NH3, NH4, NO3, NO2, HPO4, H2PO4 in non-band soil | `f77src/ecosys_core/redist.f:4625-4660` |
| the same in fertilizer bands | `f77src/ecosys_core/redist.f:4661-4677` |
| exchangeable NH4, anion sites, adsorbed phosphate (non-band and band) | `f77src/ecosys_core/redist.f:4684-4695` |
| phosphate precipitates (non-band and band) | `f77src/ecosys_core/redist.f:4709-4718` |
| macropore solutes and dissolved gases | `f77src/ecosys_core/redist.f:4722-4739` |
| soil air: CO2, CH4, O2, N2, N2O, NH3, H2 | `f77src/ecosys_core/redist.f:4768-4775` |
| salt ions in solution, macropores, exchange sites (salt option `ISALTG`) | `f77src/ecosys_core/redist.f:5128-5344` |

Two diagnostic copies are kept for the next hour's flux routines: the gas-phase fluxes `ROXYF`, `RCO2F`, `RCH4F` and the dissolved O2 and CH4 supply `ROXYL`, `RCH4L` (`f77src/ecosys_core/redist.f:4776-4782`). The heterotrophic respiration total `THRE` gains `RCO2O+RCH4O` and the denitrification N2 totals `UN2GG`, `HN2GG` gain `RN2G` (`f77src/ecosys_core/redist.f:4678-4680`).

### Bubbles

Before the update, `REDIST` finds `LG`, the deepest layer connected to the surface through a gas phase: a layer counts when its air-filled porosity `THETP` is at least `THETX=1.0E-03` (`f77src/ecosys_core/starts.f:93`) and no layer above it is either too wet or over-pressured, `VTGAS>VTATM` with `VTATM=1.2194E+04*VOLP/TKS` mol (`f77src/ecosys_core/redist.f:1457-1467`). Gas released as bubbles from a layer goes to the soil air of layer `min(L,LG)`; if no layer has a connected gas phase (`LG=0`) it leaves to the atmosphere and is booked as surface exchange (`f77src/ecosys_core/redist.f:4808-4836`). When `LG<L` the stock totals are reduced to match (`f77src/ecosys_core/redist.f:4828-4835`).

### Electrical conductivity

With the salt option, the conductivity of the soil solution `ECND` is a weighted sum of ion concentrations per unit water, with coefficients 0.337 (H+), 0.192 (OH-), 0.056 (Al3+), 0.051 (Fe3+), 0.060 (Ca2+), 0.053 (Mg2+), 0.050 (Na+), 0.070 (K+), 0.072 (CO3), 0.044 (HCO3), 0.080 (SO4), 0.076 (Cl-), 0.071 (NO3) (`f77src/ecosys_core/redist.f:5398-5422`).

## Surface residue layer (layer 0)

The residue's dissolved pools gain the vertical exchange with the layer below (`X*FLS(3,0)`), volatilization `X*DFR`, the gas exchange term `X*DFG(0)`, microbial terms and equilibrium reactions (`f77src/ecosys_core/redist.f:3783-3812`); gases diffusing directly from the atmosphere into the top soil layer, `X*DFS`, are added to layer `NU` at the same place (`f77src/ecosys_core/redist.f:3813-3820`). Exchangeable and precipitated phosphate in the residue follow `SOLUTE` (`f77src/ecosys_core/redist.f:3861-3871`), salt ions the vertical salt flux (`f77src/ecosys_core/redist.f:4330-4374`). Net overland runoff of DOC, gases, N, P and salts is added last, but only when the net runoff water `TQR` is not negligible (`f77src/ecosys_core/redist.f:3909-3982`; see defect 6 in `lateral_and_boundary_fluxes_in_the_update.md`).

## Snowpack

Each snow layer's dissolved CO2, CH4, O2, N2, N2O, NH4, NH3, NO3 and phosphate (and the salt ions) gain the net vertical flux within the pack (`f77src/ecosys_core/redist.f:3342-3405`); the lowest layer's net already has the transfer into the residue and the top soil layer removed (`f77src/ecosys_core/redist.f:2148-2182`). Drift solutes enter layer 1 when net snow drift `TQS` is non-zero (`f77src/ecosys_core/redist.f:4102-4155`). When snow layers are re-layered the solutes move with the snow (`f77src/ecosys_core/redist.f:5530-5652`). When layer 1 melts out, its water and ice go to the soil (`water_heat_and_ice_state.md`), but no solute is moved in that block (`f77src/ecosys_core/redist.f:3430-3481`).

## Sediment

| Step | What happens | Citation |
|---|---|---|
| Net sediment per cell | with erosion on (`IERSNG` 1 or 3), the net of sand, silt, clay, exchange capacities, fertilizer, exchangeable ions, precipitates and organic pools carried by `XSEDER` and its components is summed for the surface layer | `f77src/ecosys_core/redist.f:2407-2645` |
| Applied to the top soil layer | `SAND`, `SILT`, `CLAY`, `XCEC`, `XAEC`, fertilizer, exchangeable ions, precipitates and organic pools of layer `NU` gain the net; `TSED` accumulates the net mass | `f77src/ecosys_core/redist.f:3986-4098` |
| Surface elevation | the net mass moves every layer boundary | `soil_layer_geometry.md` |
| Edge losses | sediment and its load leaving the grid are booked into `TSEDOU`, `USEDOU` and the C, N, P and ion loss totals | `f77src/ecosys_core/redist.f:718-848` |
| Pond settling | a fraction `FSINK=min(1,VLS/DLYR)` of the minerals, fertilizer, exchangeable ions, precipitates and organic pools of a pond layer moves to the first non-empty layer below | `f77src/ecosys_core/redist.f:293-507` |

Settling runs for every layer with zero bulk density and non-zero thickness, from `NL-1` up to 0 (`f77src/ecosys_core/redist.f:293-294`); `VLS` is a Stokes velocity from particle density, the median particle size `D50` and water viscosity (`f77src/ecosys_core/hour1.f:1108-1112`).

## Stock totals written for the balance check

At the end of the snowpack, residue and soil updates the current stocks are added to the grid totals that `EXEC` compares (`mass_balance_accounting.md`): CO2 and CH4 in `TLCO2G`, O2 in `OXYGSO`, N2, N2O and NH3 gas in `TLN2G`, ammonium in `TLNH4`, nitrate and nitrite in `TLNO3`, phosphate in `TLPO4`, H2 in `TLH2G`, salt ions in `TION` (`f77src/ecosys_core/redist.f:4166-4211`, `f77src/ecosys_core/redist.f:4284-4392`, `f77src/ecosys_core/redist.f:4941-4996`, `f77src/ecosys_core/redist.f:5346-5370`). Root-aerenchyma gases `TLCO2P`, `TLOXYP` and the others are part of the soil stock (`f77src/ecosys_core/redist.f:4941-4956`).

## Hard-coded constants

| Name | Value | file:line | What it controls |
|---|---|---|---|
| `THETX` | 1.0E-03 | `f77src/ecosys_core/starts.f:93` | minimum air-filled porosity for a layer to count as connected to the surface for bubbles |
| `VTATM` factor | 1.2194E+04 | `f77src/ecosys_core/redist.f:1464` | mol of gas per m3 of air per K at atmospheric pressure (`VTATM=1.2194E+04*VOLP/TKS`) |
| molar masses | 12 (C), 32 (O2), 28 (N2, N2O as N), 14 (NH3 as N), 2 (H2) | `f77src/ecosys_core/redist.f:1457-1463` | gas content conversion for the bubble test |
| P factors | 31, 62, 93 | `f77src/ecosys_core/redist.f:4990-4993` | g P per mol of mono-, di- and tri-phosphate precipitates in the P stock |
| EC coefficients | 0.337 to 0.080 (13 ions) | `f77src/ecosys_core/redist.f:5399-5411` | conductivity per unit concentration |
