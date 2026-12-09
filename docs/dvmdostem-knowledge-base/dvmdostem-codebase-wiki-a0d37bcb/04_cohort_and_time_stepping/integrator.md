**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The `Integrator` class: the state vector of the carbon and nitrogen integration (which pools and fluxes, in what order), the Runge-Kutta-Fehlberg method, its step-size control and tolerance, what happens when it does not converge, and how the vegetation and soil parts are integrated.
**Last verified:** 2026-11-18

# The integrator of the carbon and nitrogen pools

## What it does

`Integrator` advances the carbon and nitrogen pools by one month. It is an adaptive-step Runge-Kutta-Fehlberg integrator: the header describes the class as implementing a "Runge-Kutta Method for integration of TEM equations" and cites Fehlberg's 1969 NASA report on "Low-order classical Runge-Kutta Formulas with step size control" (`include/Integrator.h:4-19`).

The integrator contains no ecology. It asks `Vegetation_Bgc` or `Soil_Bgc` for the rates of change at a given state (`Integrator::delta`, `src/Integrator.cpp:510-543`) and turns those rates into the state at the end of the month. Time inside the integrator is a fraction of the month: it starts at 0.0 and ends at 1.0, and the initial step is the whole month, `dt = 1.0` (`src/Integrator.cpp:263-264`, `src/Integrator.cpp:271`). The rates returned by the biogeochemistry modules are therefore rates per month.

## One class, two uses

The same class integrates either the vegetation of one PFT or the soil of the pixel, never both at once. A cohort owns eleven instances: `Integrator vegintegrator[NUM_PFT]` and `Integrator solintegrator` (`include/Cohort.h:122-123`). Each vegetation instance is wired to its PFT's `BgcData` and `Vegetation_Bgc`, and the soil instance to `bdall` and `Soil_Bgc` (`src/Cohort.cpp:200-206`).

Two boolean members select what an instance does (`include/Integrator.h:101-102`). `updateMonthlyVbgc` sets `vegbgc = true; soibgc = false` (`src/Integrator.cpp:194-196`) and `updateMonthlySbgc` sets the opposite (`src/Integrator.cpp:213-214`). Every routine that touches the vector then branches on these two flags. The file header explains the design: "vegetation, soil are integrated separately, because vegetation may have multple PFTs, but all of which share ONE soil. Here, the code only deals with ONE PFT and/or ONE SOIL" and warns that "the 'bd' (BgcData) for veg and soil may not be same - be cautious here!" (`src/Integrator.cpp:9-16`).

### The order within a month and what "separately" implies

`Cohort::updateMonthly_Bgc` integrates the vegetation of every active PFT in index order, then sums the PFTs into `bdall`, then integrates the soil (`src/Cohort.cpp:717-746`). The coupling between the two is therefore sequential within the month:

- The vegetation integration of PFT `ip` uses the soil state that `bd[ip]` holds at the start of the month, copied from `bdall` by `assignSoilBd2pfts_monthly` (`src/Cohort.cpp:922`, `src/Cohort.cpp:751` of the preceding month).
- The soil integration uses the month's litterfall and plant nitrogen extraction as totals already integrated over the month, summed over PFTs by `getBd4allveg_monthly` (`src/Cohort.cpp:732`). For example `Soil_Bgc::deltan` reads `bd->m_soi2v.nextract[il]`, a monthly flux, as a constant during the soil integration (`src/Soil_Bgc.cpp:706-710`).

Two lines commented out in `Integrator::delta` record that the hand-over of the vegetation-to-soil fluxes "will be done out of this module, because veg-> has to integrate" (`src/Integrator.cpp:526-527`).

## The vector: pools and fluxes together

The integration vector `y` holds both the pools and the fluxes. Each flux has its own slot that starts the month at zero and is integrated with its rate as derivative, so at the end of the month the slot contains the flux accumulated over the month. This is how monthly fluxes such as gross primary production are produced: they are not computed after the fact from the pools but integrated alongside them with the same step sequence.

Both entry points first set all `NUMEQ` slots to 0.0 (`src/Integrator.cpp:199-201`, `src/Integrator.cpp:218-220`), then copy only the pools from `BgcData` into the vector (`c2ystate_veg`, `src/Integrator.cpp:234-243`; `c2ystate_soi`, `src/Integrator.cpp:245-257`). After the integration both the pools and the fluxes are copied back (`src/Integrator.cpp:208-209`, `src/Integrator.cpp:230-231`).

The vector and all work arrays are single precision, `float y[NUMEQ]` (`include/Integrator.h:149-169`), while the members of `BgcData` are `double` (`include/states.h:67-83`). The pools are therefore converted from double to single precision and back every month.

### Sizes

The sizes are defined in `include/temconst.h` in terms of `NUM_PFT_PART = 3` (`include/cohortconst.h:7`) and `MAX_SOI_LAY = 22` (`include/layerconst.h:23`).

| Constant | Definition | Value | Source |
|---|---|---|---|
| `NUM_VEG_STATE` | `2*NUM_PFT_PART + 3` | 9 | `include/temconst.h:13-15` |
| `NUM_VEG_FLUX` | `11*NUM_PFT_PART + 2` | 35 | `include/temconst.h:25-27` |
| `NUMEQ_VEG` | `NUM_VEG_STATE + NUM_VEG_FLUX` | 44 | `include/temconst.h:35` |
| `NUM_SOI_STATE` | `6*MAX_SOI_LAY + 2` | 134 | `include/temconst.h:18-19` |
| `NUM_SOI_FLUX` | `6*MAX_SOI_LAY + 4` | 136 | `include/temconst.h:30-32` |
| `NUMEQ_SOI` | `NUM_SOI_STATE + NUM_SOI_FLUX` | 270 | `include/temconst.h:36` |
| `NUMEQ` | `NUMEQ_SOI` | 270 | `include/temconst.h:37` |

All arrays are dimensioned `NUMEQ`, the larger of the two; the comment says "NUMEQ must be the larger number of NUMEQ_VEG, NUMEQ_SOI" (`include/temconst.h:37-38`). The vegetation integration passes `NUMEQ_VEG` as the number of equations and the soil integration passes `NUMEQ_SOI` (`src/Integrator.cpp:206`, `src/Integrator.cpp:227`).

### Vegetation vector (44 slots)

The index of each variable is an enumerator of `vegvarkey` (`include/Integrator.h:40-64`). In the tables below a block of three slots is in compartment order leaf, stem, root (`include/cohortconst.h:9`).

| Slots | Enumerator | Kind | Member of the PFT's `BgcData` | Meaning as commented in the source |
|---|---|---|---|---|
| 0-2 | `I_VEGC` | pool | `m_vegs.c[i]` | vegetation carbon pools |
| 3-5 | `I_STRN` | pool | `m_vegs.strn[i]` | vegetation (structural) nitrogen pools |
| 6 | `I_LABN` | pool | `m_vegs.labn` | vegetation labile nitrogen |
| 7 | `I_DEADC` | pool | `m_vegs.deadc` | non-living vegetation carbon |
| 8 | `I_DEADN` | pool | `m_vegs.deadn` | non-living vegetation nitrogen |
| 9-11 | `I_INGPP` | flux | `m_a2v.ingpp[i]` | GPP not limited by nutrient availability |
| 12-14 | `I_INNPP` | flux | `m_a2v.innpp[i]` | NPP not limited by nutrient availability |
| 15-17 | `I_GPP` | flux | `m_a2v.gpp[i]` | actual GPP |
| 18-20 | `I_NPP` | flux | `m_a2v.npp[i]` | actual NPP |
| 21-23 | `I_RM` | flux | `m_v2a.rm[i]` | plant maintenance respiration |
| 24-26 | `I_RG` | flux | `m_v2a.rg[i]` | plant growth respiration |
| 27-29 | `I_LTRC` | flux | `m_v2soi.ltrfalc[i]` | litterfall carbon |
| 30-32 | `I_SNUP` | flux | `m_soi2v.snuptake[i]` | vegetation nitrogen uptake for structural components |
| 33-35 | `I_NMBOL` | flux | `m_v2v.nmobil[i]` | nitrogen mobilization by vegetation |
| 36-38 | `I_NRSRB` | flux | `m_v2v.nresorb[i]` | nitrogen resorption by vegetation |
| 39-41 | `I_LTRN` | flux | `m_v2soi.ltrfaln[i]` | litterfall nitrogen |
| 42 | `I_INNUP` | flux | `m_soi2v.innuptake` | vegetation N uptake at full capacity without interaction from C |
| 43 | `I_LNUP` | flux | `m_soi2v.lnuptake` | vegetation nitrogen uptake for labile components |

The meanings are the comments beside the name strings in the constructor (`src/Integrator.cpp:62-108`). The mapping of pool slots to members is `c2ystate_veg` and `y2cstate_veg` (`src/Integrator.cpp:234-243`, `src/Integrator.cpp:438-452`); the mapping of flux slots is `y2cflux_veg` (`src/Integrator.cpp:474-491`). The slot numbers follow from the enumerators with `NUM_VEG_STATE = 9`: for example `I_GPP = NUM_VEG_STATE + 2 * NUM_PFT_PART = 15` (`include/Integrator.h:49`).

The derivatives of the pools are computed by `Vegetation_Bgc::deltastate` from the flux derivatives (`src/Vegetation_Bgc.cpp:743-762`):

$$\frac{dC_i}{dt} = \mathrm{NPP}_i - \mathrm{LTRC}_i$$

$$\frac{dN^{str}_i}{dt} = \mathrm{SNUP}_i + \mathrm{NMBOL}_i - \mathrm{LTRN}_i - \mathrm{NRSRB}_i, \qquad \frac{dN^{lab}}{dt} = \mathrm{LNUP} + \sum_i \left(\mathrm{NRSRB}_i - \mathrm{NMBOL}_i\right)$$

The two nitrogen equations are evaluated only when the nitrogen feedback is on (`src/Vegetation_Bgc.cpp:750`). Dead carbon and dead nitrogen change at the rates `d2wdebrisc` and `d2wdebrisn` (`src/Vegetation_Bgc.cpp:744`, `src/Vegetation_Bgc.cpp:751`).

### Soil vector (270 slots)

The index of each variable is an enumerator of `soivarkey` (`include/Integrator.h:68-95`). A block of 22 slots is one slot per soil layer, top layer first.

| Slots | Enumerator | Kind | Member of `bdall` | Meaning as commented in the source |
|---|---|---|---|---|
| 0-21 | `I_L_RAWC` | pool | `m_sois.rawc[il]` | soil raw material carbon |
| 22-43 | `I_L_SOMA` | pool | `m_sois.soma[il]` | soil active SOM carbon |
| 44-65 | `I_L_SOMPR` | pool | `m_sois.sompr[il]` | soil physically-resistant SOM carbon |
| 66-87 | `I_L_SOMCR` | pool | `m_sois.somcr[il]` | soil chemically-resistant SOM carbon |
| 88-109 | `I_L_ORGN` | pool | `m_sois.orgn[il]` | soil organic nitrogen |
| 110-131 | `I_L_AVLN` | pool | `m_sois.avln[il]` | soil available nitrogen |
| 132 | `I_WDEBRISC` | pool | `m_sois.wdebrisc` | wood debris C |
| 133 | `I_WDEBRISN` | pool | `m_sois.wdebrisn` | wood debris N |
| 134-155 | `I_L_RH_RAW` | flux | `m_soi2a.rhrawc[il]` | soil rh (heterotrophic respiration) of raw carbon |
| 156-177 | `I_L_RH_SOMA` | flux | `m_soi2a.rhsoma[il]` | respiration of active SOM |
| 178-199 | `I_L_RH_SOMPR` | flux | `m_soi2a.rhsompr[il]` | respiration of physically-resistant SOM |
| 200-221 | `I_L_RH_SOMCR` | flux | `m_soi2a.rhsomcr[il]` | respiration of chemically-resistant SOM |
| 222-243 | `I_L_NMIN` | flux | `m_soi2soi.netnmin[il]` | soil net N mineralization |
| 244-265 | `I_L_NIMMOB` | flux | `m_soi2soi.nimmob[il]` | nitrogen immobilization |
| 266 | `I_RH_WD` | flux | `m_soi2a.rhwdeb` | woody debris respiration |
| 267 | `I_ORGNLOSS` | flux | `m_soi2l.orgnlost` | total organic nitrogen loss |
| 268 | `I_AVLNLOSS` | flux | `m_soi2l.avlnlost` | total inorganic nitrogen loss |
| 269 | (none) | | | not assigned to any variable |

The pool mapping is `c2ystate_soi` and `y2cstate_soi` (`src/Integrator.cpp:245-257`, `src/Integrator.cpp:454-472`) and the flux mapping is `y2cflux_soi` (`src/Integrator.cpp:493-507`). The meanings are the comments in the constructor (`src/Integrator.cpp:110-150`).

Slot 269 exists because `NUM_SOI_FLUX` is defined with `+ 4`, commented "RH_WDERIS, AVLNIN, ORGNIN, AVLNLOST" (`include/temconst.h:30-32`), while the enumeration defines three scalar fluxes after the layered ones: `I_RH_WD`, `I_ORGNLOSS` and `I_AVLNLOSS` (`include/Integrator.h:90-93`). The comment in `temconst.h` and the enumeration disagree about which scalar fluxes exist; the code integrates the three in the enumeration.

**The soil vector always covers all 22 layer slots.** `updateMonthlySbgc` takes the number of soil layers as argument and stores it in `numsl`, which the header describes as the "actual number of soil layers" (`src/Integrator.cpp:212-215`, `include/Integrator.h:115`). The only caller passes the constant `MAX_SOI_LAY`, not the actual count `cd.m_soil.numsl` (`src/Cohort.cpp:745`). The loops over layers in the integrator therefore run over all 22 slots, including those below the last existing layer.

## Evaluating the derivatives: `delta`

`Integrator::delta(pstate, pdstate)` (`src/Integrator.cpp:510-543`) is the right-hand side of the system. It takes a trial state and returns the derivative of every slot.

For vegetation (`src/Integrator.cpp:511-524`):

1. `y2tcstate_veg(pstate)` copies the trial pools into the temporary state `veg->tmp_vegs` of the `Vegetation_Bgc` object (`src/Integrator.cpp:548-557`). Only pools are copied; the comment says fluxes and diagnostics "will be recalculated again based on state variabels" (`src/Integrator.cpp:513-514`).
2. `veg->delta()` computes the carbon fluxes (`src/Vegetation_Bgc.cpp:350`).
3. `veg->deltanfeed()` computes the nitrogen fluxes and the nitrogen limitation, inside an `if(nfeed)` block (`src/Vegetation_Bgc.cpp:491-492`).
4. `veg->deltastate()` computes the pool derivatives (`src/Vegetation_Bgc.cpp:743`).
5. `dc2ystate_veg(pdstate)` and `dc2yflux_veg(pdstate)` copy the pool derivatives `veg->del_vegs` and the flux derivatives `veg->del_a2v`, `del_v2a`, `del_v2soi`, `del_soi2v`, `del_v2v` into the derivative vector (`src/Integrator.cpp:574-583`, `src/Integrator.cpp:599-616`).

For soil (`src/Integrator.cpp:529-542`) the same pattern is used with `y2tcstate_soi` (`src/Integrator.cpp:559-571`), `ssl->deltac()` (`src/Soil_Bgc.cpp:600`), `ssl->deltan()` (`src/Soil_Bgc.cpp:676`), `ssl->deltastate()` (`src/Soil_Bgc.cpp:768`), and `dc2ystate_soi` and `dc2yflux_soi` (`src/Integrator.cpp:585-597`, `src/Integrator.cpp:618-633`).

`delta` takes no time argument, so the system is autonomous within a month: the derivatives depend on the trial pools and on the monthly environment that `prepareIntegration` set up before the integration started (`src/Cohort.cpp:719`, `src/Cohort.cpp:742-743`), not on the position within the month.

The names follow a fixed scheme that also appears in the biogeochemistry topics: `tmp_` is the trial state handed to the module, `del_` is a derivative returned by it, and `m_` is the monthly value in `BgcData` that the integration starts from and ends in.

## The method: `rkf45`

`Integrator::rkf45(numeq, pstate, pdt)` (`src/Integrator.cpp:336-428`) performs one trial step of size $h$ = `pdt` from the state $y$ = `pstate`. It evaluates the derivative six times. Writing $k_1 \ldots k_6$ for the arrays `f11`, `f2`, `f3`, `f4`, `f5`, `f6`:

$$k_1 = f(y)$$

$$k_2 = f\!\left(y + \tfrac{h}{4} k_1\right)$$

$$k_3 = f\!\left(y + h\,(a_{31} k_1 + a_{32} k_2)\right)$$

$$k_4 = f\!\left(y + h\,(a_{41} k_1 + a_{42} k_2 + a_{43} k_3)\right)$$

$$k_5 = f\!\left(y + h\,(a_{51} k_1 + a_{52} k_2 + a_{53} k_3 + a_{54} k_4)\right)$$

$$k_6 = f\!\left(y + h\,(b_{61} k_1 + b_{62} k_2 + b_{63} k_3 + b_{64} k_4 + b_{65} k_5)\right)$$

The quarter step of the second stage is `ptdt = pdt * 0.25` (`src/Integrator.cpp:349`, `src/Integrator.cpp:353`); the other stages are at `src/Integrator.cpp:362-366`, `src/Integrator.cpp:377-381`, `src/Integrator.cpp:392-396` and `src/Integrator.cpp:407-411`. Two estimates of the end state are then formed (`src/Integrator.cpp:351-352`, `src/Integrator.cpp:374-375`, `src/Integrator.cpp:389-390`, `src/Integrator.cpp:404-405`, `src/Integrator.cpp:419-421`):

$$y^{(4)} = y + h\,(a_1 k_1 + a_3 k_3 + a_4 k_4 + a_5 k_5) \quad\text{(array `dum4`)}$$

$$y^{(5)} = y + h\,(b_1 k_1 + b_3 k_3 + b_4 k_4 + b_5 k_5 + b_6 k_6) \quad\text{(array `dum5`)}$$

and the error estimate of each slot is their absolute difference, `error[i] = fabs( dum4[i] - dum5[i] )` (`src/Integrator.cpp:423-425`).

The coefficients are static members initialized at `src/Integrator.cpp:26-51`. Their decimal values equal the classical Fehlberg fractions to the printed precision; the fractions in the table are this page's identification, the decimals are the source.

| Coefficient | Value in the source | Equals | Coefficient | Value in the source | Equals |
|---|---|---|---|---|---|
| `a1` | 0.115740741 | 25/216 | `b1` | 0.118518519 | 16/135 |
| `a3` | 0.548927875 | 1408/2565 | `b3` | 0.518986355 | 6656/12825 |
| `a4` | 0.535331384 | 2197/4104 | `b4` | 0.50613149 | 28561/56430 |
| `a5` | -0.20 | -1/5 | `b5` | -0.18 | -9/50 |
| `a31` | 0.09375 | 3/32 | `b6` | 0.036363636 | 2/55 |
| `a32` | 0.28125 | 9/32 | `b61` | -0.296296296 | -8/27 |
| `a41` | 0.879380974 | 1932/2197 | `b62` | 2.0 | 2 |
| `a42` | -3.277196177 | -7200/2197 | `b63` | -1.381676413 | -3544/2565 |
| `a43` | 3.320892126 | 7296/2197 | `b64` | 0.45297271 | 1859/4104 |
| `a51` | 2.032407407 | 439/216 | `b65` | -0.275 | -11/40 |
| `a52` | -8.0 | -8 | | | |
| `a53` | 7.173489279 | 3680/513 | | | |
| `a54` | -0.2058966866 | -845/4104 | | | |

With these coefficients `dum4` is the fourth-order estimate and `dum5` the fifth-order one. **The state that is kept when a step is accepted is `dum4`, the fourth-order estimate** (`src/Integrator.cpp:303-306`); the fifth-order estimate is used only to measure the error.

### The negative-pool test inside a step

After each of the five intermediate states is formed, and before the derivative is evaluated at it, `checkPools()` is called; if it reports a negative pool the routine returns `false` at once (`src/Integrator.cpp:355-358`, `src/Integrator.cpp:368-371`, `src/Integrator.cpp:383-386`, `src/Integrator.cpp:398-401`, `src/Integrator.cpp:413-416`). The comment on the routine reads "Returns False if any pools go negative, otherwise, True" (`src/Integrator.cpp:335`).

`checkPools` (`src/Integrator.cpp:643-716`) inspects the intermediate state `ydum`, and only pools, never flux slots.

| Mode | Pools tested always | Pools tested only when nitrogen feedback is on |
|---|---|---|
| vegetation | `I_VEGC+i` for the three compartments, `I_DEADC` (`src/Integrator.cpp:648-662`) | `I_STRN+i`, `I_LABN`, `I_DEADN` (`src/Integrator.cpp:653-657`, `src/Integrator.cpp:664-672`) |
| soil | `I_L_RAWC+il`, `I_L_SOMA+il`, `I_L_SOMPR+il`, `I_L_SOMCR+il` for every layer slot, `I_WDEBRISC`, `I_WDEBRISN` (`src/Integrator.cpp:677-692`, `src/Integrator.cpp:705-711`) | `I_L_AVLN+il`, `I_L_ORGN+il` (`src/Integrator.cpp:694-702`) |

The test is applied to the five intermediate states. The final estimates `dum4` and `dum5` are formed after the last call (`src/Integrator.cpp:420-421`) and are not passed through `checkPools`.

## Step-size control: `adapt`

`Integrator::adapt(pstate, numeq)` (`src/Integrator.cpp:261-333`) drives the trial steps across the month. Its comment reads "Has some mechanism to check error and change step-size accordingly" (`src/Integrator.cpp:260`).

### The loop

Starting from `time = 0.0` and `dt = 1.0` (`src/Integrator.cpp:263-264`), the outer loop runs `while ( time != 1.0 )` (`src/Integrator.cpp:271`). In each pass:

1. A trial step is made: `bool testavln = rkf45(numeq, pstate, dt)` (`src/Integrator.cpp:278`).
2. If the trial produced no negative pool, the error is tested: `test = boundcon(dum4, error, ptol)`. Otherwise `test = testavln`, that is `false`, which converts to 0 and equals `REJECT` (`src/Integrator.cpp:280-284`, `src/Integrator.cpp:53`).
3. If the step size has reached the floor, the step is accepted regardless (see "When it does not converge" below) (`src/Integrator.cpp:289-300`).
4. If `test == ACCEPT`: the state becomes `dum4`, `time += dt`, and the step size may be doubled (`src/Integrator.cpp:303-315`). Otherwise the step size is halved, `dt *= 0.500`, and the trial is repeated from the same state (`src/Integrator.cpp:316-318`).

### Growing the step

After an accepted step the step is doubled when both conditions of this test hold (`src/Integrator.cpp:310-315`):

```
fpart = modf( (0.01 + (time/(2.0*dt))), &ipart );
if ( fpart < 0.1 && dt < 1.0) {
  dt *= 2.0;
}
```

`fpart` is the fractional part of `time/(2*dt)` plus 0.01, so the condition `fpart < 0.1` holds when the elapsed time is a whole multiple of twice the current step. Because every step size is 1.0 divided by a power of two, this keeps the steps aligned on a binary subdivision of the month, and it is what allows the exact comparison `time != 1.0` to terminate the loop. The step is never increased above 1.0, and it grows by at most one doubling per accepted step.

### The tolerance: `boundcon`

`Integrator::boundcon(ptstate, err, ptol)` (`src/Integrator.cpp:721-950`) decides whether the error of a trial step is acceptable. For each tested slot $i$ it computes (for example `src/Integrator.cpp:731-733`)

$$\mathit{same}_i = \mathit{err}_i - \left|\,\mathit{ptol}\cdot y^{(4)}_i\right|$$

and the step fails if $\mathit{same}_i > 10^{-10}$ for any tested slot (`zero = 1.e-10`, `src/Integrator.cpp:724`). The criterion is therefore a relative one: the difference between the fourth-order and fifth-order estimates must not exceed the fraction `ptol` of the fourth-order value, with an absolute slack of $10^{-10}$. A commented-out line shows the earlier form without the slack and notes that it "may have issues if the err is very small while ptstate is 0" (`src/Integrator.cpp:730`).

**The tolerance is 0.01**, a local variable of `adapt`: `float ptol = 0.01;` (`src/Integrator.cpp:268`). The member `inittol` is also set to 0.01 in the constructor (`src/Integrator.cpp:57`) but a `git grep` for `inittol` over `src` and `include` finds only that assignment and its declaration (`include/Integrator.h:141`); it is not used. The tolerance is a constant of the code, not a parameter or a configuration setting.

The error test is applied to flux slots as well as pool slots, since fluxes are integrated variables.

| Mode | Slots tested always | Slots tested only when nitrogen feedback is on |
|---|---|---|
| vegetation | per compartment: `I_VEGC`, `I_INGPP`, `I_INNPP`, `I_GPP`, `I_NPP`, `I_RM`, `I_RG`, `I_LTRC`; and `I_DEADC` (`src/Integrator.cpp:729-784`) | per compartment: `I_STRN`, `I_SNUP`, `I_NMBOL`, `I_NRSRB`, `I_LTRN`; and `I_LABN`, `I_DEADN`, `I_INNUP`, `I_LNUP` (`src/Integrator.cpp:787-843`) |
| soil | per layer slot: `I_L_RAWC`, `I_L_SOMA`, `I_L_SOMPR`, `I_L_SOMCR`, `I_L_RH_RAW`, `I_L_RH_SOMA`, `I_L_RH_SOMPR`, `I_L_RH_SOMCR`; and `I_WDEBRISC`, `I_WDEBRISN`, `I_RH_WD` (`src/Integrator.cpp:849-916`) | per layer slot: `I_L_ORGN`, `I_L_AVLN`, `I_L_NIMMOB`, `I_L_NMIN` (`src/Integrator.cpp:919-946`) |

The two soil loss fluxes `I_ORGNLOSS` and `I_AVLNLOSS` are integrated but are not in either list, so they never cause a rejection.

### An observation: the return value for slot 0 equals `ACCEPT`

`boundcon` starts with `test = ACCEPT` and, on the first slot that fails, returns the slot's index plus one: `return test = vegvarkey(I_VEGC)+1+i;` (`src/Integrator.cpp:722`, `src/Integrator.cpp:734`). The comment on the routine says it "Returns the index/key of the first variable it encounteres with error above some threshold" (`src/Integrator.cpp:718-720`). The caller treats the result as accepted when it equals `ACCEPT` (`src/Integrator.cpp:303`), and the two constants are `int REJECT = 0; int ACCEPT = 1;` (`src/Integrator.cpp:53-54`).

For the slot with index 0 the returned value is 0 + 1 + 0 = 1, which is `ACCEPT`. Index 0 is `I_VEGC` with compartment 0, leaf carbon, in vegetation mode (`include/Integrator.h:41`, `include/cohortconst.h:9`) and `I_L_RAWC` with layer 0, raw carbon of the top soil layer slot, in soil mode (`include/Integrator.h:69`, `src/Integrator.cpp:853`). Both are the first test executed in their mode. As written, when the error of leaf carbon (or of top-layer raw carbon) exceeds the tolerance, the routine returns at once with a value the caller reads as acceptance, and the remaining slots are not tested for that trial step. Every other slot returns a value of 2 or more, which the caller reads as not accepted and answers by halving the step.

This is a reading of the code as pinned; the page does not assess how often the condition arises in a run.

## When it does not converge

There is a floor on the step size and a cap on how often the floor may be used.

**The floor.** The constructor sets `maxit = 20` (`src/Integrator.cpp:58`). After every trial, if `dt <= pow(0.5, maxit)`, the result is accepted whatever the error test or the negative-pool test said: `test = ACCEPT; mflag = 1;` (`src/Integrator.cpp:289-291`). The floor is $0.5^{20} \approx 9.54 \times 10^{-7}$ of a month; the comment beside it gives "~0.00000095357". The comment above reads "Step size is already super small - accept the result" (`src/Integrator.cpp:288`).

What is accepted in that case depends on why the trial failed. `rkf45` sets `dum4` to a copy of the incoming state at its start (`src/Integrator.cpp:343`) and overwrites it with the fourth-order estimate only at its end (`src/Integrator.cpp:420`). If the trial ended early because an intermediate pool was negative, `dum4` still equals the incoming state, so the forced acceptance advances `time` by `dt` while leaving every pool and every accumulated flux unchanged (`src/Integrator.cpp:303-308`). If the trial completed and failed only the error test, the fourth-order estimate is taken with its error above tolerance.

**The cap.** The constructor sets `maxitmon = 100` (`src/Integrator.cpp:59`). A counter `nintmon` is incremented at every forced acceptance, and at the first one the state before that step is saved in `oldstate` (`src/Integrator.cpp:293-299`). When the counter reaches `maxitmon`, the month is abandoned (`src/Integrator.cpp:320-327`):

```
if ( nintmon == maxitmon ) {
  time = 1.0;
  blackhol = 1;
  for( i = 0; i < numeq; i++ ) {
    pstate[i] = oldstate[i];
  }
}
```

The whole vector, pools and accumulated fluxes alike, is reset to what it was just before the first forced step, and `time` is set to 1.0 so that the loop ends. The pools then carry into the next month with the changes accumulated up to that point only, and the monthly fluxes are those accumulated up to that point, not those of a whole month.

**Neither outcome is reported.** `adapt` returns `mflag`, which is 1 if any step was forced (`src/Integrator.cpp:332`); the comment at its declaration reads "not sure what this is used for?" (`src/Integrator.cpp:265`). Both callers discard the return value: `adapt(y, NUMEQ_VEG);` and `adapt(y, NUMEQ_SOI);` (`src/Integrator.cpp:206`, `src/Integrator.cpp:227`). The flag `blackhol` is assigned at `src/Integrator.cpp:269` and `src/Integrator.cpp:322`, and a `git grep` for `blackhol` over `src` and `include` finds no other use besides its declaration (`include/Integrator.h:140`). No log message is written in `adapt`, and no exception is thrown. A month in which the integrator hit the floor or the cap is indistinguishable, from outside the class, from a month that converged.

## Writing the result back

After `adapt` returns, the vector is copied into `BgcData` (`src/Integrator.cpp:208-209`, `src/Integrator.cpp:230-231`). Two corrections are applied during the copy of the pools.

**Negative available nitrogen in the soil.** For each layer, if `y[I_L_AVLN+il] < 0`, the deficit plus 0.001 is taken from organic nitrogen and available nitrogen is set to 0.001: `y[I_L_ORGN+il] += y[I_L_AVLN+il] - 0.001; y[I_L_AVLN+il] = 0.001;` (`src/Integrator.cpp:461-464`). Both members are written after the correction (`src/Integrator.cpp:466-467`), so the sum of the two is conserved. The comment dates the correction: "add by shuhua Dec 8 2007".

**Negative labile nitrogen in the vegetation.** If `y[I_LABN] < 0`, the code writes `y[I_STRN] += y[I_LABN] - 0.001; y[I_LABN] = 0.001;` (`src/Integrator.cpp:444-447`), the same pattern, taking the deficit from the structural nitrogen of compartment 0 (leaf). Here, however, the structural nitrogen members have already been written to `BgcData` by the loop that precedes the correction (`src/Integrator.cpp:439-442`), and `y[I_STRN]` is not copied again afterwards. As written, the labile pool is raised to 0.001 (`src/Integrator.cpp:449`) and the compensating reduction of leaf structural nitrogen stays in the local vector and does not reach `bd->m_vegs.strn[0]`.

When the nitrogen feedback is on, `checkPools` rejects intermediate states with negative nitrogen pools, so a negative value can reach these corrections only through the final estimate, which is not tested, or through a forced acceptance. When the nitrogen feedback is off, the nitrogen pools are not tested at all (`src/Integrator.cpp:653`, `src/Integrator.cpp:664`, `src/Integrator.cpp:694`).

## Members that are set or declared but not used

A reader tracing the class will meet several members that play no part in the computation at this commit.

| Member | Status | Evidence |
|---|---|---|
| `syint` | set to 1 in the constructor and tested with `if ( syint == 1 )` inside the time loop; nothing changes it. The header comments "Appears to be unused??" | `src/Integrator.cpp:60`, `src/Integrator.cpp:274`, `include/Integrator.h:146` |
| `inittol` | set to 0.01, never read | `src/Integrator.cpp:57`, `include/Integrator.h:141` |
| `blackhol` | assigned, never read | `src/Integrator.cpp:269`, `src/Integrator.cpp:322` |
| `retry` | declared, not referenced in `src/Integrator.cpp` | `include/Integrator.h:144` |
| `dumy[NUMEQ]` | declared, not referenced in `src/Integrator.cpp` | `include/Integrator.h:154` |
| `predstr_veg`, `predstr_soi` | name strings of every slot, filled in the constructor; their only use in `adapt` is a commented-out diagnostic print | `include/Integrator.h:98-99`, `src/Integrator.cpp:62-150`, `src/Integrator.cpp:286` |

`report_array` (`src/Integrator.cpp:168-191`) writes the raw carbon slots and the four respiration blocks of the vector to the log at debug level; its own first message labels the report "(incomplete)". It is called before and after the soil integration, again inside `y2cflux_soi`, and at the end of every `dc2yflux_soi`, that is once per derivative evaluation of the soil system (`src/Integrator.cpp:226`, `src/Integrator.cpp:228`, `src/Integrator.cpp:494`, `src/Integrator.cpp:632`).

## Summary

| Question | Answer | Source |
|---|---|---|
| What is integrated? | Pools and monthly fluxes together, in one vector of 44 slots per PFT for vegetation and 270 slots for soil | `include/temconst.h:35-36` |
| Over what interval? | One month, as time 0.0 to 1.0 | `src/Integrator.cpp:263-271` |
| Which method? | Runge-Kutta-Fehlberg with six derivative evaluations per trial step; the fourth-order estimate is kept | `src/Integrator.cpp:336-428`, `src/Integrator.cpp:303-306` |
| Initial step? | The whole month | `src/Integrator.cpp:264` |
| Step control? | Halve on rejection; double after an accepted step when the elapsed time is a multiple of twice the step | `src/Integrator.cpp:310-318` |
| Tolerance? | Relative, 0.01, plus an absolute slack of 1e-10; hard-coded | `src/Integrator.cpp:268`, `src/Integrator.cpp:724` |
| Other rejection cause? | A negative pool in any intermediate state | `src/Integrator.cpp:643-716` |
| Smallest step? | $0.5^{20}$ of a month, below which a trial is accepted unconditionally | `src/Integrator.cpp:58`, `src/Integrator.cpp:289-291` |
| Failure? | After 100 forced steps the month ends early with the state before the first forced step; no message, flag or exception reaches the caller | `src/Integrator.cpp:59`, `src/Integrator.cpp:320-327` |
| Vegetation and soil together? | No. Each PFT's vegetation is integrated on its own, then the soil, coupled through monthly totals | `src/Cohort.cpp:717-746` |
| Precision? | Single | `include/Integrator.h:149` |
