**Source pin:** ecosys commit 8e15619 (master)
**Scope:** N and P mineralization and immobilization, nitrification and its inhibition, heterotrophic and nitrifier denitrification, N2O and N2 production, chemodenitrification, and the mineral N and P changes `NITRO` exports
**Last verified:** 2026-11-27

# Nitrogen and phosphorus transformations

ecosys has no explicit gross mineralization flux. Organic N and P reach the mineral pools in four steps inside `NITRO`: solid, residue and adsorbed organic N and P decompose to dissolved organic N and P (DON, DOP) in proportion to C ([organic_matter_pools_and_decomposition.md](organic_matter_pools_and_decomposition.md)); microbes take up DON and DOP with DOC ([microbial_functional_groups.md](microbial_functional_groups.md)); the nonstructural N and P that exceed a fixed fraction of nonstructural C are released as NH4 and H2PO4; and a shortfall is met by NH4, then NO3, then H2PO4 and HPO4 uptake from the soil solution. Net mineralization is therefore the balance of decomposition, DON uptake and microbial demand, and it is computed per functional group `N` in each complex `K`. Free-living N2 fixation, which adds to the same nonstructural N pool, is on [n2_fixation_free_living.md](n2_fixation_free_living.md).

Mineral N and P are held in two zones, the non-band soil and the fertilizer band, with volume fractions `VLNH4`, `VLNHB`, `VLNO3`, `VLNOB`, `VLPO4`, `VLPOB` (f77src/ecosys_core/nitro.f:263-302). The band fraction is non-zero only where banded fertilizer was applied (f77src/ecosys_core/hour1.f:3150-3165); otherwise all band terms below are zero. NO2 uses the NO3 zone fractions (f77src/ecosys_core/nitro.f:284-285).

## Mineralization and immobilization of NH4 and NO3

The demand of each group is its nonstructural N deficit (f77src/ecosys_core/nitro.f:1750):

$$\mathrm{RINHP}=\mathrm{OMC}(3)\cdot\mathrm{CNOMC}(3)-\mathrm{OMN}(3)$$

where `CNOMC(3)` is 0.1755 g N g-1 C for bacteria and 0.117 for fungi (f77src/ecosys_core/starts.f:212-225). A negative `RINHP` is net mineralization: the excess is released as NH4 split by volume between the non-band and band zones, `RINH4=RINHP*FNH4S`, `RINB4=RINHP*FNHBS` (f77src/ecosys_core/nitro.f:1763-1767). A positive `RINHP` is an immobilization demand, met first from NH4 (f77src/ecosys_core/nitro.f:1751-1762):

$$\mathrm{RINHX}=\min\left(\mathrm{RINHP},\ \mathrm{BIOA}\cdot\mathrm{OMA}\cdot\mathrm{TFNG}\cdot\mathrm{Z4MX}\right),\qquad \mathrm{RINHO}=\mathrm{FNH4S}\cdot\mathrm{RINHX}\cdot\frac{C_X}{C_X+\mathrm{Z4KU}},\quad C_X=\max(0,\mathrm{CNH4S}-\mathrm{Z4MN})$$

$$\mathrm{RINH4}=\min\left(\mathrm{FNH4X}\cdot\max(0,\mathrm{ZNH4S}-\mathrm{Z4MN}\cdot\mathrm{VOLW}\cdot\mathrm{FNH4S}),\ \mathrm{RINHO}\right)$$

with the band term `RINB4` built the same way. `BIOA` is microbial surface area, 3.0 from the PARAMETER expression `BIOS*12.57*ORAD**2` with `ORAD=1.0E-06` m (f77src/ecosys_core/nitro.f:86-87). `Z4MX=5.0E-03` g N m-2 h-1, `Z4KU=0.40` and `Z4MN=0.0125` g N m-3 (f77src/ecosys_core/nitro.f:108-109, f77src/ecosys_core/nitro.f:129-130). `TFNG` is the temperature and water function and `FNH4X` the group's competitive share of last hour's total NH4 demand, roots included (see the competition section of [microbial_functional_groups.md](microbial_functional_groups.md)). `RINHO` is recorded as this hour's demand for the next hour's competition.

Any demand left after NH4 is met from NO3 with the same form, `RINOP=max(0,RINHP-RINH4-RINB4)`, `ZOMX=5.0E-03`, `ZOKU=0.35`, `ZOMN=0.03` (f77src/ecosys_core/nitro.f:1798-1816, f77src/ecosys_core/nitro.f:130). Uptake enters the nonstructural pool together with DON uptake and N2 fixation (f77src/ecosys_core/nitro.f:3286-3287).

## Mineralization and immobilization of H2PO4 and HPO4

The P deficit `RIPOP=OMC(3)*CPOMC(3)-OMP(3)` is treated the same way with `HPMX=1.0E-03` g P m-2 h-1, `HPKU=0.075` and `HPMN=0.002` g P m-3 against H2PO4 (f77src/ecosys_core/nitro.f:1848-1866, f77src/ecosys_core/nitro.f:131). Only one tenth of the remaining demand is offered to HPO4, `RIP1P=0.1*max(0,RIPOP-RIPO4-RIPOB)` (f77src/ecosys_core/nitro.f:1894-1912). Net P mineralization is released entirely as H2PO4, because when `RIPOP<0` the two zone shares sum to `RIPOP` and the HPO4 term is zero (f77src/ecosys_core/nitro.f:1864-1865, f77src/ecosys_core/nitro.f:1894).

## Surface residue microbes draw on the top soil layer

Microbes in the residue layer (`L=0`) meet any demand left after their own layer from the top soil layer `NU` (f77src/ecosys_core/nitro.f:1941-2086). The residual demands are `RINHPR=RINHP-RINH4-RINO3` for NH4 (f77src/ecosys_core/nitro.f:1942), then NO3 (f77src/ecosys_core/nitro.f:1989), `RIPOPR=RIPOP-RIPO4` for H2PO4 (f77src/ecosys_core/nitro.f:2027) and one tenth of the rest for HPO4 (f77src/ecosys_core/nitro.f:2067), each against the band-plus-non-band total in layer `NU` and its own share of demand (`FNH4XR` and the others, f77src/ecosys_core/nitro.f:658-683). These amounts are added to the residue microbes' nonstructural N and P (f77src/ecosys_core/nitro.f:3290-3293) and charged to layer `NU`'s mineral pools, because the arrays `RINH4R`, `RINO3R`, `RIPO4R`, `RIP14R` set during the `L=0` pass are added into `NU`'s totals when the loop reaches `L=NU` (f77src/ecosys_core/nitro.f:3388-3393). The `L=NU` aggregation also reads these arrays for `K=3` and `K=4`, which the `L=0` pass never assigns; they hold zero because the GNU build compiles with `-finit-local-zero` (cmake/Modules/set_up_compilers.cmake:52-54), so a compiler without that flag could leave them undefined.

Three asymmetries in this block (source observations, not documented intent):

| Line | Code | Observation |
|---|---|---|
| f77src/ecosys_core/nitro.f:1993 | `RINOOR=AMAX1(RINOPR,BIOA*OMA*TFNG*ZOMX)*(...)` | the NH4 analog (f77src/ecosys_core/nitro.f:1946) and both P analogs (f77src/ecosys_core/nitro.f:2031, f77src/ecosys_core/nitro.f:2071) use `AMIN1`; with `AMAX1` the NO3 capacity of residue microbes is at least their remaining demand, still capped by availability at f77src/ecosys_core/nitro.f:1999-2000 |
| f77src/ecosys_core/nitro.f:1942 | `RINHPR=RINHP-RINH4(N,K)-RINO3(N,K)` | subtracts the non-band uptake only, and is not floored at zero, so net mineralization in a banded residue layer passes a negative residual to layer `NU` |
| f77src/ecosys_core/nitro.f:2027 | `RIPOPR=RIPOP-RIPO4(N,K)` | same pattern for P |

## The net mineralization output

Every group's NH4 and NO3 exchange, including the residue-to-`NU` terms, is added to `TRINH4` (immobilization positive, mineralization negative) and every P exchange to `TRIPO4` (f77src/ecosys_core/nitro.f:1769, f77src/ecosys_core/nitro.f:1817, f77src/ecosys_core/nitro.f:1867, f77src/ecosys_core/nitro.f:1913, f77src/ecosys_core/nitro.f:1959, f77src/ecosys_core/nitro.f:2005, f77src/ecosys_core/nitro.f:2043, f77src/ecosys_core/nitro.f:2083). Both are reset on day 1 of each year (f77src/ecosys_core/day.f:82-83, f77src/ecosys_core/day.f:132-133) and written as the daily soil columns `NET_N_MIN=-TRINH4/AREA` and `NET_P_MIN=-TRIPO4/AREA` (f77src/ecosys_core/fouts.f:457, f77src/ecosys_core/fouts.f:513, f77src/ecosys_core/outsd.f:444, f77src/ecosys_core/outsd.f:728), so a positive column value is cumulative net mineralization since 1 January. NH4 consumed by nitrifiers is not in `TRINH4`.

## Nitrification

NH3 oxidizers (`K=5`, `N=1`) oxidize NH4 in each zone (f77src/ecosys_core/nitro.f:975-992):

$$\mathrm{VMXX}=\mathrm{VMXH}\cdot\mathrm{TFNG}\cdot\mathrm{FCNP}\cdot\mathrm{XCO2}\cdot\mathrm{OMA},\qquad \mathrm{VMXA}=\frac{\mathrm{VMXX}}{1+\mathrm{VMXX}/(\mathrm{VHKI}\cdot\mathrm{VOLWZ})}$$

$$\mathrm{RNNH4}=\max\left(0,\ \min\left(\mathrm{VMXA}\cdot\mathrm{FNH4S}\frac{\mathrm{CNH4S}}{\mathrm{CNH4S}+\mathrm{ZHKM}},\ \mathrm{FNH4}\cdot\mathrm{ZNH4S}\right)\right)\cdot\mathrm{ZNFN4S}$$

`VMXH=0.375` g C g-1 C h-1, `VHKI=15.0` g N m-3 and `ZHKM=1.4` g N m-3 (f77src/ecosys_core/nitro.f:126-128, f77src/ecosys_core/nitro.f:133). `VOLWZ` is the biologically active water volume (see [environmental_controls_and_rate_constants.md](environmental_controls_and_rate_constants.md)), so the rate saturates when little water holds much nitrifier biomass. Respiration is `RVOXP*ECNH*ECHZ` with `ECNH=0.30` and `ECHZ=EO2X=0.4`, and O2 demand is `2.667*RGOMP+3.429*RVOXP` (f77src/ecosys_core/nitro.f:992, f77src/ecosys_core/nitro.f:1001-1002). The rate actually applied to NH4 is O2-limited, `RVOXA(1)=RVOXPA*WFN` (f77src/ecosys_core/nitro.f:1378-1381).

NO2 oxidizers (`K=5`, `N=2`) follow the same form without the `VHKI` saturation, with `VMXN=0.25`, `ZNKM=1.4`, `ECNO=0.10` and O2 demand `2.667*RGOMP+1.143*RVOXP` (f77src/ecosys_core/nitro.f:1057-1079). Their NO2 affinity term is weighted by the NH4 zone fractions `FNH4S`, `FNHBS` rather than the NO2 fractions `FNO2S`, `FNO2B` (f77src/ecosys_core/nitro.f:1059-1060), which matters only when a band exists.

**Nitrification inhibitor.** A fertilizer of type `IR0` 3 or 4 in the management file sets `ZNFN0=ZNFNI=1` in the application layer (f77src/ecosys_core/hour1.f:3664-3673; `IR0` is documented in `02_inputs_and_initialization/management_files.md`). In that case the NH4 oxidation multiplier is `ZNFN4S=ZNFN0-ZNFNI/(1+CNH4S/ZHKI)` with `ZHKI=7.0E+03` g N m-3, and `ZNFNI` decays each hour by the factor `1-RNFNI*TFNX` with `RNFNI=2.0E-04` (f77src/ecosys_core/nitro.f:946-953, f77src/ecosys_core/nitro.f:133). Without an inhibitor `ZNFN4S=1`.

## Heterotrophic denitrification

Only the facultative anaerobes (`N=2`) in `K<=4` denitrify, and only when they have an O2 demand (f77src/ecosys_core/nitro.f:1415-1416). The electrons not accepted by O2 set the NO3 reduction demand, `VMXD3=0.875*ROXYD` with `ROXYD=max(0,ROXYM-ROXYO)` (f77src/ecosys_core/nitro.f:1455-1456; 0.875 g N per g O2 is the electron equivalence of two electrons per N). The chain then runs NO3 to NO2 to N2O to N2, each step taking the demand the previous step left (f77src/ecosys_core/nitro.f:1456-1614):

| Step | Demand | Affinity and competition | Product inhibition | DOC limit | Source |
|---|---|---|---|---|---|
| NO3 to NO2 | `VMXD3` | `C3/(C3+Z3KM)/(1+C2*Z3KM/(C3*Z2KM))`, NO2 competes with NO3 | `FVMXDX=1/(1+VMXDXT/(VMKI*VOLWZ*FOSRH))` | `(OQC*FOQC-RGOCP*WFN)/ECN3` | f77src/ecosys_core/nitro.f:1456-1490 |
| NO2 to N2O | `VMXD2=VMXD3-RDNOT` | `C2/(C2+Z2KM)/(1+CN2O*Z2KM/(C2*Z1KM))` | same form | remaining DOC `/ECN2` | f77src/ecosys_core/nitro.f:1529-1565 |
| N2O to N2 | `VMXD1=(VMXD2-RDN2T)*2.0` | `CN2O/(CN2O+Z1KM)` | same form | remaining DOC `/ECN1` | f77src/ecosys_core/nitro.f:1597-1614 |

`Z3KM=Z2KM=1.4` and `Z1KM=0.014` g N m-3, `VMKI=0.25` g N m-3, `ECN3=ECN2=0.857`, `ECN1=0.429` (f77src/ecosys_core/nitro.f:128-133). Each step is the minimum of its inhibited demand, its DOC limit and its competitive share of the substrate, the NO2 and N2O substrates including what the previous step produced this hour (f77src/ecosys_core/nitro.f:1554-1559, f77src/ecosys_core/nitro.f:1607-1609). Denitrification respiration is `RGOMD=ECN3*RDNO3+ECN2*RDNO2+ECN1*RDN2O` (summed over zones, f77src/ecosys_core/nitro.f:1612-1613), which brings its own DOC uptake `RGOMD/ENOX` (f77src/ecosys_core/nitro.f:2171).

## Nitrifier denitrification

NH3 oxidizers short of O2 use NO2 as acceptor (f77src/ecosys_core/nitro.f:1637-1703): `VMXD4=0.875*ROXYD*XCO2`, NO2 affinity with `Z2KM`, product inhibition with `VMKI*VOLWZ`, against NO2 present plus this hour's nitrification. Each unit of NO2 reduced (to N2O) adds 0.333 units of NH4 oxidation (f77src/ecosys_core/nitro.f:1702-1703). The respiration is `RDNOT*ECNO*ENOX` (f77src/ecosys_core/nitro.f:1696).

## Chemodenitrification

Nitrous acid is decomposed abiotically at `VMXC4S=7.5E-02*CHNO2*VOLWM*FNO3S*TFNX` (f77src/ecosys_core/nitro.f:2500-2501), with `CHNO2=CNO2S*10**(-(pH-3))/0.5` (f77src/ecosys_core/nitro.f:478-480), so the rate rises tenfold per pH unit decrease. Of the NO2 decomposed, 10 percent becomes N2O, 80 percent NO3 and 10 percent DON (f77src/ecosys_core/nitro.f:2504-2508); the DON is spread over complexes by `FORC` (f77src/ecosys_core/nitro.f:3107).

## Exported mineral N and P changes

| Export | Expression | Source |
|---|---|---|
| `XNH4S` | `-TRINH-RVOXA(1)` | f77src/ecosys_core/nitro.f:3520 |
| `XNO3S` | `-TRINO+RVOXA(2)-TRDN3+RCNO3` | f77src/ecosys_core/nitro.f:3521 |
| `XNO2S` | `RVOXA(1)-RVOXA(2)+TRDN3-TRDN2-RCNO2` | f77src/ecosys_core/nitro.f:3522 |
| `XH2PS`, `XH1PS` | `-TRIPO`, `-TRIP1` | f77src/ecosys_core/nitro.f:3523-3524 |
| band counterparts `XNH4B`, `XNO3B`, `XNO2B`, `XH2BS`, `XH1BS` | same with band terms | f77src/ecosys_core/nitro.f:3525-3529 |
| `RN2O` | `-TRDN2-TRD2B-RCN2O-RCN2B+TRDNO`, net N2O uptake (negative is production) | f77src/ecosys_core/nitro.f:3460 |
| `RN2G` | `-TRDNO`, minus the N2 produced | f77src/ecosys_core/nitro.f:3459 |
| `XN2GS` | free-living N2 fixation | f77src/ecosys_core/nitro.f:3530 |

All NO2 reduced by denitrifiers and nitrifiers is counted as N2O production. The per-group totals are summed over all groups and complexes (f77src/ecosys_core/nitro.f:3375-3426). `TRNSFR` applies the gas terms as aqueous sinks within its sub-steps (f77src/ecosys_core/trnsfr.f:640-672) and `REDIST` applies the solute changes (folder `06_state_update`); `N2_FLUX` on the output tapes is this `RN2G` production, not a surface flux (`11_outputs_and_checkpoints/soil_daily_columns.md`). An H+ production term for the salt chemistry is commented out (f77src/ecosys_core/nitro.f:3533-3536). Mineral N and P chemistry (sorption, precipitation, volatilization) is `SOLUTE`, folder `08_soil_chemistry`.
