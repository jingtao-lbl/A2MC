**Source pin:** ecosys commit 8e15619 (master)
**Scope:** The stock sums and cumulative input and output totals that `REDIST` fills, the daily mass and energy balance check in `EXEC` that reads them, the ecosystem flux totals assembled at the end of `REDIST`, and the places where the update is known not to close the balance
**Last verified:** 2026-11-27

# Mass balance accounting

`EXEC` is called once per day after the 24 hourly calls of `REDIST` (`f77src/ecosys_driver/soil.f:102`, `f77src/ecosys_driver/soil.f:168`, `f77src/ecosys_driver/soil.f:187`, `f77src/ecosys_driver/soil.f:213`). Its header says it "takes mass balance variables calculated in 'REDIST' and performs mass balance checks at the end of each day" (`f77src/ecosys_core/exec.f:2-5`). Two kinds of variable feed it, both grid totals summed over every cell:

- **Stock sums** (`VOLWSO`, `HEATSO`, `OXYGSO`, `TLRSDC` and the others) hold the current content of the whole grid. `HOUR1` zeroes them at the start of every hour (`f77src/ecosys_core/hour1.f:114-130`) and `REDIST` rebuilds them from the updated state.
- **Cumulative totals** (`CRAIN`, `CRUN`, `HEATIN`, `TCOU` and the others) hold everything that has entered or left the grid since the start of the run. `STARTS` zeroes them once (`f77src/ecosys_core/starts.f:100-125`) and `REDIST`, `HOUR1`, `NITRO` and `GROSUB` add to them.

## The check

On the first day of a run, of a scene and the day after the last day (`I.EQ.IBEGIN.OR.I.EQ.ISTART.OR.I.EQ.ILAST+1`) the reference values are stored (`f77src/ecosys_core/exec.f:17-25`); on every output day (`(I/IOUT)*IOUT.EQ.I`) the change since the reference, divided by the grid area `TAREA`, is written to Fortran unit 18 and flagged when it exceeds 1.0E-06; after a flag the reference is reset, so each error is reported once (`f77src/ecosys_core/exec.f:29-81`). The unit-18 messages read, for example, "CARBON BALANCE LOST ON DAY, YEAR" (`f77src/ecosys_core/exec.f:49`). The threshold is 1 microgram per m2 for C, N, P and O2, 1 micrometre of water and 1 J m-2 of heat ("errors of > 1UG", `f77src/ecosys_core/exec.f:5`; "1UG OR 1 J", `f77src/ecosys_core/exec.f:44`).

| Balance | `EXEC` expression (stock minus inputs plus outputs) | Citation |
|---|---|---|
| water `TLW` | `VOLWSO-CRAIN+CRUN+CEVAP+VOLWOU` | `f77src/ecosys_core/exec.f:18` |
| heat `TLH` | `HEATSO-HEATIN+HEATOU` | `f77src/ecosys_core/exec.f:19` |
| oxygen `TLO` | `OXYGSO-OXYGIN+OXYGOU` | `f77src/ecosys_core/exec.f:20` |
| carbon `TLC` | `TLRSDC+TLORGC+TLCO2G-CO2GIN+TCOU-TORGF-XCSN` | `f77src/ecosys_core/exec.f:21` |
| nitrogen `TLN` | `TLRSDN+TLORGN+TLN2G+TLNH4+TLNO3-ZN2GIN-TZIN+TZOU-TORGN-XZSN` | `f77src/ecosys_core/exec.f:22` |
| phosphorus `TLP` | `TLRSDP+TLORGP+TLPO4-TPIN+TPOU-TORGP-XPSN` | `f77src/ecosys_core/exec.f:23` |
| ions `TLI` | `TION-TIONIN+TIONOU` | `f77src/ecosys_core/exec.f:24` |

Plants are outside these balances: plant C, N and P enter only through `XCSN`, `XZSN`, `XPSN`, the cumulative litterfall minus net root uptake (`f77src/ecosys_core/redist.f:3714-3716`, `f77src/ecosys_core/extract.f:44`, `f77src/ecosys_core/extract.f:318`). H2 (`TLH2G`, `H2GIN`, `H2GOU`) and sediment (`TSEDSO`, `TSEDOU`) are summed by `REDIST` but not checked; the commented-out writes at the end of `REDIST` show the intended H2 and sediment balances (`f77src/ecosys_core/redist.f:9390-9404`).

## Where each term is written in `REDIST`

| Term | Meaning | `REDIST` lines | Other writers |
|---|---|---|---|
| `VOLWSO` | water and ice (as water) in snow, residue, canopy, plants and soil | `f77src/ecosys_core/redist.f:4168`, `f77src/ecosys_core/redist.f:4280-4281`, `f77src/ecosys_core/redist.f:4932-4934` | |
| `CRAIN` | precipitation, irrigation and litterfall water | `f77src/ecosys_core/redist.f:223`, `f77src/ecosys_core/redist.f:3547` | |
| `CRUN` | surface runoff and snow drift across grid edges | `f77src/ecosys_core/redist.f:587`, `f77src/ecosys_core/redist.f:1083` | |
| `CEVAP` | decreased by the hourly evaporation and transpiration `TEVAPG+TEVAPP` | `f77src/ecosys_core/redist.f:3550` | |
| `VOLWOU` | subsurface flow across edges and the bottom, minus subsurface irrigation | `f77src/ecosys_core/redist.f:861`, `f77src/ecosys_core/redist.f:3552` | plant water (`f77src/ecosys_core/grosub.f:7975`, `f77src/ecosys_core/grosub.f:8519`, `f77src/ecosys_core/grosub.f:9014`) |
| `HEATSO` | heat content of residue, snow, canopy water and soil | `f77src/ecosys_core/redist.f:3529`, `f77src/ecosys_core/redist.f:4171`, `f77src/ecosys_core/redist.f:4283`, `f77src/ecosys_core/redist.f:4938`, `f77src/ecosys_core/redist.f:8488` | |
| `HEATIN` | surface heat input, heat with precipitation and litter water, latent heat of freeze-thaw, heat of root water, temperature resets | `f77src/ecosys_core/redist.f:224`, `f77src/ecosys_core/redist.f:3295`, `f77src/ecosys_core/redist.f:3516-3519`, `f77src/ecosys_core/redist.f:3530`, `f77src/ecosys_core/redist.f:3559-3564`, `f77src/ecosys_core/redist.f:4798`, `f77src/ecosys_core/redist.f:8487` | |
| `HEATOU` | heat in runoff, drift, subsurface flow across edges, minus subsurface irrigation heat | `f77src/ecosys_core/redist.f:590`, `f77src/ecosys_core/redist.f:857`, `f77src/ecosys_core/redist.f:1086`, `f77src/ecosys_core/redist.f:3565` | disturbance (`f77src/ecosys_core/nitro.f:4036`) |
| `OXYGSO` | O2 in snow, residue, soil solution, soil air and roots | `f77src/ecosys_core/redist.f:4174`, `f77src/ecosys_core/redist.f:4290`, `f77src/ecosys_core/redist.f:4831`, `f77src/ecosys_core/redist.f:4953-4954` | |
| `OXYGIN`, `OXYGOU` | O2 from the atmosphere and roots; O2 lost across edges and consumed | `f77src/ecosys_core/redist.f:3592`, `f77src/ecosys_core/redist.f:4847`; `f77src/ecosys_core/redist.f:627`, `f77src/ecosys_core/redist.f:933`, `f77src/ecosys_core/redist.f:1098`, `f77src/ecosys_core/redist.f:3594`, `f77src/ecosys_core/redist.f:4849` | fire (`f77src/ecosys_core/nitro.f:4055-4056`) |
| `TLRSDC`, `TLORGC` | residue C (layer 0 and soil pools `K<=2`) and soil organic C (`K>=3`) | `f77src/ecosys_core/redist.f:4274`, `f77src/ecosys_core/redist.f:5108`; `f77src/ecosys_core/redist.f:5114` | |
| `TLCO2G` | CO2 and CH4 in snow, residue, soil solution, soil air and roots | `f77src/ecosys_core/redist.f:4172`, `f77src/ecosys_core/redist.f:4285`, `f77src/ecosys_core/redist.f:4829`, `f77src/ecosys_core/redist.f:4943` | |
| `CO2GIN` | net CO2 and CH4 uptake from the atmosphere (negative when the soil emits) | `f77src/ecosys_core/redist.f:3583`, `f77src/ecosys_core/redist.f:4837` | fire (`f77src/ecosys_core/nitro.f:4054`) |
| `TCOU` | C lost across edges in runoff, sediment and subsurface flow, root CO2 terms, minus C in subsurface irrigation | `f77src/ecosys_core/redist.f:617`, `f77src/ecosys_core/redist.f:781`, `f77src/ecosys_core/redist.f:915`, `f77src/ecosys_core/redist.f:1091`, `f77src/ecosys_core/redist.f:3584`, `f77src/ecosys_core/redist.f:4838-4839` | removal by disturbance (`f77src/ecosys_core/nitro.f:4046`) |
| `TORGF`, `TORGN`, `TORGP` | organic amendments added | none | `f77src/ecosys_core/hour1.f:3626-3628` |
| N: `TLRSDN`, `TLORGN`, `TLN2G`, `TLNH4`, `TLNO3` | N stocks | `f77src/ecosys_core/redist.f:4175-4177`, `f77src/ecosys_core/redist.f:4276`, `f77src/ecosys_core/redist.f:4292-4319`, `f77src/ecosys_core/redist.f:4832`, `f77src/ecosys_core/redist.f:4958-4983`, `f77src/ecosys_core/redist.f:5110`, `f77src/ecosys_core/redist.f:5116` | |
| N: `ZN2GIN`, `TZIN`, `TZOU` | N gas exchange with the atmosphere; N in rain and irrigation; N lost | `f77src/ecosys_core/redist.f:3641`, `f77src/ecosys_core/redist.f:4855`; `f77src/ecosys_core/redist.f:3631`; `f77src/ecosys_core/redist.f:618`, `f77src/ecosys_core/redist.f:782`, `f77src/ecosys_core/redist.f:916`, `f77src/ecosys_core/redist.f:1092`, `f77src/ecosys_core/redist.f:3632` | fertilizer (`f77src/ecosys_core/hour1.f:3371`), disturbance (`f77src/ecosys_core/nitro.f:4047`, `f77src/ecosys_core/nitro.f:4057`) |
| P: `TLRSDP`, `TLORGP`, `TLPO4`, `TPIN`, `TPOU` | P stocks, inputs, losses | `f77src/ecosys_core/redist.f:4178`, `f77src/ecosys_core/redist.f:4278`, `f77src/ecosys_core/redist.f:4327`, `f77src/ecosys_core/redist.f:4378`, `f77src/ecosys_core/redist.f:4994`, `f77src/ecosys_core/redist.f:5112`, `f77src/ecosys_core/redist.f:5118`, `f77src/ecosys_core/redist.f:5312`; `f77src/ecosys_core/redist.f:3681`; `f77src/ecosys_core/redist.f:619`, `f77src/ecosys_core/redist.f:674`, `f77src/ecosys_core/redist.f:783`, `f77src/ecosys_core/redist.f:917`, `f77src/ecosys_core/redist.f:959`, `f77src/ecosys_core/redist.f:1093`, `f77src/ecosys_core/redist.f:1103`, `f77src/ecosys_core/redist.f:3682` | fertilizer (`f77src/ecosys_core/hour1.f:3372`), disturbance (`f77src/ecosys_core/nitro.f:4048`, `f77src/ecosys_core/nitro.f:4058`) |
| ions: `TION`, `TIONIN`, `TIONOU` | charge-weighted salt ions in stock, in, out (salt option) | `f77src/ecosys_core/redist.f:4194`, `f77src/ecosys_core/redist.f:4391`, `f77src/ecosys_core/redist.f:5369`; `f77src/ecosys_core/redist.f:3749`; `f77src/ecosys_core/redist.f:676`, `f77src/ecosys_core/redist.f:840`, `f77src/ecosys_core/redist.f:999`, `f77src/ecosys_core/redist.f:1118`, `f77src/ecosys_core/redist.f:3778`, `f77src/ecosys_core/redist.f:4891` | fertilizer (`f77src/ecosys_core/hour1.f:3373`) |
| not checked: `TLH2G`, `H2GIN`, `H2GOU`, `TSEDSO`, `TSEDOU` | H2 and sediment | `f77src/ecosys_core/redist.f:4288`, `f77src/ecosys_core/redist.f:4834`, `f77src/ecosys_core/redist.f:4946`; `f77src/ecosys_core/redist.f:3599`, `f77src/ecosys_core/redist.f:4852`; `f77src/ecosys_core/redist.f:629`, `f77src/ecosys_core/redist.f:936`, `f77src/ecosys_core/redist.f:3601`, `f77src/ecosys_core/redist.f:4854`; `f77src/ecosys_core/redist.f:4940`, `f77src/ecosys_core/redist.f:5120`; `f77src/ecosys_core/redist.f:721` | |

Sign convention: inputs (`CRAIN`, `HEATIN`, `OXYGIN`, `CO2GIN`, `ZN2GIN`, `TZIN`, `TPIN`, `TIONIN`) grow with gains, outputs (`CRUN`, `VOLWOU`, `HEATOU`, `OXYGOU`, `TCOU`, `TZOU`, `TPOU`, `TIONOU`) grow with losses; `CEVAP` is decreased by the hourly `TEVAPG+TEVAPP` (`f77src/ecosys_core/redist.f:3549-3550`) and enters the water balance with the outputs. Edge fluxes are converted to this convention with the direction sign `XN` (`lateral_and_boundary_fluxes_in_the_update.md`).

## Ecosystem flux totals

At the end of each cell `REDIST` also adds the hourly surface fluxes into the per-cell totals the output reads (`f77src/ecosys_core/redist.f:8153-8165`): net radiation `TRN`, latent and sensible heat `TLE`, `TSH`, ground heat `TGH`, the canopy shares `TLEC`, `TSHC`, the net canopy plus soil CO2 exchange `TCNET=TCCAN+HCO2G`, ecosystem respiration `RECO`, cumulative canopy C `TCAN`, net primary production `TNPP=TGPP+TRAU`, and net biome production `TNBP=TCAN+UCO2G+UCH4G-UDOCQ-UDICQ-UDOCD-UDICD+TXCO2`. `HCO2G` and `UCO2G` hold the surface and root CO2 exchange of the hour and of the run (`f77src/ecosys_core/redist.f:3579-3580`, `f77src/ecosys_core/redist.f:4840-4841`; `HCO2G` zeroed hourly at `f77src/ecosys_core/hour1.f:1143`), `TXCO2` the C of this hour's CO2 change from solute equilibria, `12*TBCO2` summed over layers (`f77src/ecosys_core/redist.f:4846`, zeroed for each cell at `f77src/ecosys_core/redist.f:199`; `TBCO2` is set in `f77src/ecosys_core/solute.f:2614-2620`). How these appear in the output files and their reset periods are in `11_outputs_and_checkpoints/soil_daily_columns.md`.

## Known breaks in the balance

Each item is a reading of this commit, not a run result. Items marked "state" change the simulated pools; items marked "book" change only the accounting, which makes `EXEC` flag an error or makes an output column wrong.

| Item | Effect | Kind | Citation |
|---|---|---|---|
| Temperature clamps: a new temperature that differs from the old by more than 2.5 percent is discarded without booking the energy | thermal balance | state | `f77src/ecosys_core/redist.f:3462-3464`, `f77src/ecosys_core/redist.f:3506-3509`, `f77src/ecosys_core/redist.f:4487-4489` |
| Snow layers below `ZEROS2` are zeroed | water, heat, solute balance (small) | state | `f77src/ecosys_core/redist.f:3319-3332` |
| Runoff gate from the last sub-step applied to hourly sums | water and solute balance on sloping grids | state | `f77src/ecosys_core/redist.f:1701`, `f77src/ecosys_core/watsub.f:4522-4527` |
| Complex salt species in runoff re-added instead of debited | ion balance | state | `f77src/ecosys_core/redist.f:1853-1881` |
| Sediment debited from the wrong cell for westward or northward erosion | sediment, C, N, P on multi-cell grids | state | `f77src/ecosys_core/redist.f:2485-2560` |
| Runoff and drift solutes dropped when net water flux is zero | C, N, P, ion balance | state | `f77src/ecosys_core/redist.f:3909`, `f77src/ecosys_core/redist.f:4102` |
| Snow-drift edge block reads stale indices for interior cells | water, heat, C, N, P, O2 balance and `URUN` | book | `f77src/ecosys_core/redist.f:1080-1122` |
| Snow-drift block books runoff solutes into `UDICQ`, `UDINQ`, `UDIPQ` | `TNBP` and dissolved-loss outputs | book | `f77src/ecosys_core/redist.f:1094-1096` |
| Equilibrium CO2 enters `TNBP` twice: `12*TBCO2` is subtracted from the subsurface DIC loss `UDICD` and also added as `TXCO2`, and `TNBP` uses `-UDICD+TXCO2` | `TNBP` (the current hour's equilibrium CO2 double-counted) | book | `f77src/ecosys_core/redist.f:4845-4846`, `f77src/ecosys_core/redist.f:8163-8165` |
| Non-band fertilizer nitrate counted twice, band fertilizer nitrate omitted, in the soil NO3 stock: `ZOF=14.0*(ZNO3FA+ZNO3FA)` | N balance when fertilizer nitrate changes | book | `f77src/ecosys_core/redist.f:4982` |
| `XAL4HS` counted twice, `XFE4HS` omitted, in edge macropore salt loss | ion balance | book | `f77src/ecosys_core/redist.f:997` |
| H2 runoff loss added with the opposite sign to subsurface H2 loss | H2 (not checked) | book | `f77src/ecosys_core/redist.f:629`, `f77src/ecosys_core/redist.f:936` |
| Frost-heave diagnostics `TDVOLI`, `UDVOLI` read `DVOLI(L)` with the loop index `L` of an earlier, finished loop | diagnostics only | book | `f77src/ecosys_core/redist.f:5803-5806` |

For calibration this means a run that reports "THERMAL BALANCE LOST" on unit 18 may only be hitting the temperature clamps, and a multi-cell winter run that reports "WATER BALANCE LOST" may only be hitting the snow-drift bookkeeping; neither alone shows that the simulated stocks are wrong. The state items do change stocks and can bias a calibration target directly.
