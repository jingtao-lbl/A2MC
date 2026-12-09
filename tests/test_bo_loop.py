"""The S3 dry loop, `tools/bayesian_optimization/bo_loop.py` (docs/42 stage S3, docs/45 test 15).

What matters here is not that the command runs. It is that every row of an ensemble is labelled
by the case's viability declaration (`models/surrogate/viability.py`): a finished run whose
declared collapse state holds teaches the classifier and nothing else, a run that did not finish,
crashed or produced an impossible value is refused with its route rather than taught to anything,
and the classifier is fitted only when the declaration says one may be; that the matrix it writes
is the one `scripts/materialize_adapter_ensemble.py` reads, in the parameter list's box; that the
same seed reproduces the same proposal; that it refuses rather than guesses; and that each outcome
has its own exit code.

The synthetic ensemble below carries valid rows, five rows collapsed by the declared rule on the
extracted state `live_C` (two of them with a poor NPP and three with a poor Fs, so a fit test
cannot be mistaken for a collapse test), and the baseline case 0. The kinds of unresolved run are
set into a copy of it by the refusal test.

Every test is written so that it fails if the behaviour it names is removed.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.bayesian_optimization import bo_loop  # noqa: E402
from tools.bayesian_optimization.objective import Target  # noqa: E402

pytestmark = pytest.mark.filterwarnings("ignore::sklearn.exceptions.ConvergenceWarning")

LOWER = np.array([10.0, 0.1, 100.0])
UPPER = np.array([20.0, 0.5, 300.0])
N_CASES = 48
Q = 4
N_CAND = 64

COLLAPSED = [31, 32, 33, 34, 35]            # live_C 0; 31-32 also have a poor NPP, 33-35 a poor Fs
VALID = [c for c in range(1, N_CASES + 1) if c not in COLLAPSED]
BASELINE = [0]
KNOWN = N_CASES                             # every case but the baseline has a design row
CASES = {"valid": VALID, "collapsed": COLLAPSED, "baseline": BASELINE}
TARGETS = [Target("NPP", 389.0, 0.36), Target("plant_C", 651.7, 0.35), Target("Fs", 6.2, 0.28)]
ALL_TRUE = {"NPP": True, "plant_C": True, "Fs": True}
HEADER = ("case", "status", "NPP", "plant_C", "Fs", "live_C")


def _write_decl(d, rule=True, min_runs=3, **collapse):
    """The case's viability declaration: a rule on `live_C`, or `rule: none`."""
    import yaml
    (d / "live_C_hist.png").write_bytes(b"\x89PNG")
    col = ({"state": "live_C", "condition": "<=", "value": 0.0,
            "meaning": "live plant carbon is zero at the end of the run",
            "evidence": "live_C_hist.png", "approved": "2026-10-30", "min_collapsed_runs": min_runs}
           if rule else {"rule": "none"})
    col.update(collapse)
    (d / "viability.yaml").write_text(yaml.safe_dump(
        {"collapse": col, "physical_limits": {"NPP": {"min": 0.0}, "plant_C": {"min": 0.0}}}))


def _write_y(path, rows, header=HEADER):
    with Path(path).open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def _y_rows(U):
    def model(u):
        return [389.0 * (0.4 + 1.2 * u[0]), 651.7 * (0.5 + 0.9 * u[1] * (0.5 + u[0])),
                6.2 * (0.5 + 1.0 * u[2])]

    rows = [[0, "COMPLETED", 400.0, 600.0, 6.0, 100.0]]
    for c in range(1, N_CASES + 1):
        y = model(U[c - 1])
        if c in (31, 32):
            y[0] = 0.5
        if c in (33, 34, 35):
            y[2] = 60.0
        rows.append([c, "COMPLETED"] + list(y) + [0.0 if c in COLLAPSED else 100.0 + c])
    return rows


def _true_V(case):
    """V of a synthetic case, computed from its Y row here rather than by objective.py."""
    U = np.random.default_rng(3).uniform(size=(N_CASES, 3))
    row = {r[0]: r for r in _y_rows(U)}[case]
    return max(abs(row[2 + j] - t.observed) / (t.uncertainty * t.observed)
               for j, t in enumerate(TARGETS))


@pytest.fixture(scope="module")
def ens(tmp_path_factory):
    d = tmp_path_factory.mktemp("ensemble")
    (d / "params.csv").write_text("name,pft,lower_bound,upper_bound\n"
                                  "A,1,10,20\nB,1,0.1,0.5\nC,0,100,300\n")
    (d / "targets.yaml").write_text(
        "model: synthmodel\ntargets:\n"
        "  NPP: {observed: 389.0, uncertainty: 0.36}\n"
        "  plant_C: {observed: 651.7, uncertainty: 0.35}\n"
        "  Fs: {observed: 6.2, uncertainty: 0.28}\n")
    U = np.random.default_rng(3).uniform(size=(N_CASES, 3))
    np.savetxt(d / "X.txt", LOWER + U * (UPPER - LOWER))
    _write_y(d / "Y.csv", _y_rows(U))
    _write_decl(d)
    return d


def _argv(ens, out, *extra, dry_run=True):
    argv = ["--x-matrix", str(ens / "X.txt"), "--y-matrix", str(ens / "Y.csv"),
            "--param-list", str(ens / "params.csv"), "--targets", str(ens / "targets.yaml"),
            "--only", "NPP,plant_C,Fs", "--q", str(Q), "--n-cand", str(N_CAND),
            "--viability", str(ens / "viability.yaml"), "--out", str(out)]
    if dry_run:
        argv.append("--dry-run")
    return argv + list(extra)


def _read(out):
    out = Path(out)
    matrix = out / bo_loop.MATRIX_FILE
    return {"matrix": matrix.read_bytes() if matrix.exists() else None,
            "table": (out / bo_loop.TABLE_FILE).read_bytes(),
            "meta": json.loads((out / bo_loop.META_FILE).read_text()),
            "notes": (out / bo_loop.NOTES_FILE).read_text()}


@pytest.fixture(scope="module")
def runs(ens, tmp_path_factory):
    """Run A, A again with --force into the same folder, and C (seed 1)."""
    root = tmp_path_factory.mktemp("runs")
    got = {}
    got["A_code"] = bo_loop.main(_argv(ens, root / "A"))
    got["A"] = _read(root / "A")
    got["A2_code"] = bo_loop.main(_argv(ens, root / "A", "--force"))
    got["A2"] = _read(root / "A")
    got["C_code"] = bo_loop.main(_argv(ens, root / "C", "--seed", "1"))
    got["C"] = _read(root / "C")
    return got


# =============================================================================
# Labels
# =============================================================================

def test_labels_come_from_the_declaration_and_the_classifier_is_fitted_when_it_allows(runs):
    """Catches: the labels taken from the status column alone (the five collapsed rows, all
    COMPLETED, would be valid and train the GPs), a fit test taken for a collapse test (the poor
    NPP or Fs rows would be labelled by their outputs), and the declaration not recorded with
    the proposal."""
    meta = runs["A"]["meta"]
    assert meta["labels"]["cases"] == CASES
    assert meta["n_viable"] == len(VALID)
    assert meta["status_counts"] == {"COMPLETED": N_CASES + 1}
    v = meta["viability"]
    assert v["collapse"]["state"] == "live_C" and v["physical_limits"]["NPP"] == {"min": 0.0}
    assert v["classifier"]["policy"] == "fit" and v["classifier"]["n_collapsed"] == len(COLLAPSED)
    assert meta["inputs"]["viability"]["path"].endswith("viability.yaml")


def test_a_case_declaring_none_fits_no_classifier_and_every_finished_row_is_valid(ens, tmp_path):
    """`collapse: {rule: none}`, the common answer for an abiotic case. Catches: a classifier
    fitted anyway (the collapsed-looking rows would be taught as failures through their outputs),
    a state column read although no rule names it, and the record not saying why P(viable) is 1."""
    d = _copy_ens(ens, tmp_path)
    _write_decl(d, rule=False)
    out = tmp_path / "out"
    assert bo_loop.main(_argv(d, out)) == 8
    meta = _read(out)["meta"]
    assert meta["labels"]["cases"] == dict(CASES, valid=list(range(1, N_CASES + 1)), collapsed=[])
    assert meta["viability"]["classifier"]["policy"] == "none"
    clf = meta["surrogate"]["classifier"]
    assert clf["fitted"] is False and clf["status"] == "none" and "is 1" in clf["note"]
    assert meta["surrogate"]["n_used"] == {t.name: N_CASES for t in TARGETS}


def test_the_baseline_case_number_comes_from_the_flag(ens, runs, tmp_path):
    """The baseline renumbered from 0 to 49. Catches: --baseline-case parsed but ignored (case 0
    hard-coded, so case 49 is refused as outside the 48-row matrix), and a baseline that joins a
    design row or changes the observed positions (the proposal would then differ from run A's,
    which has the same rows with the baseline numbered 0)."""
    d = _copy_ens(ens, tmp_path)
    _mutate_y(d, lambda rows, h: ([["49"] + r[1:] if r[0] == "0" else r for r in rows], h))
    out = tmp_path / "out"
    assert bo_loop.main(_argv(d, out, "--baseline-case", "49")) == 8
    got = _read(out)
    assert got["meta"]["labels"]["cases"] == dict(CASES, baseline=[49])
    assert got["meta"]["diagnostics"]["n_observed"] == KNOWN
    assert got["matrix"] is not None and got["matrix"] == runs["A"]["matrix"]


def test_every_case_is_an_observed_position_but_only_valid_rows_train_the_gps(runs):
    """Catches: a collapsed case left out of the observed positions (it could be proposed again),
    the GPs training on a collapsed row or dropping the incumbent, and the classifier not fitted
    on the valid and collapsed rows together."""
    meta = runs["A"]["meta"]
    assert meta["diagnostics"]["n_observed"] == KNOWN
    sur = meta["surrogate"]
    assert sur["n_fit_rows"] == N_CASES
    assert sur["n_used"] == {"NPP": len(VALID), "plant_C": len(VALID), "Fs": len(VALID)}
    assert sur["incumbent_in_training"] == ALL_TRUE
    assert sur["classifier"]["fitted"] is True and sur["classifier"]["status"] == "fitted"
    assert "uncalibrated" in sur["classifier"]["p_viable_is"]

    V = {c: _true_V(c) for c in VALID}
    best = min(V, key=V.get)
    assert meta["V_star"]["case"] == best
    assert meta["V_star"]["value"] == pytest.approx(V[best], rel=1e-12)


def test_a_capped_gp_keeps_the_best_rows_and_the_subsample_seed_reaches_the_draw(ens, tmp_path):
    """With --max-points below the valid count every GP subsamples. Catches: the fit called
    without priority=V, or with keep_best forced to 0 (a random draw drops the incumbent and
    propose_batch refuses the batch); and --subsample-seed not reaching the learner (both seeds
    would then train on the same rows and write the same table)."""
    got = {}
    for s in (0, 1):
        out = tmp_path / f"subsample{s}"
        with pytest.warns(RuntimeWarning, match=rf"subsampled {len(VALID)} -> 10 points, keeping "
                                                r"the 5 lowest-priority rows"):
            code = bo_loop.main(_argv(ens, out, "--max-points", "10", "--keep-best", "5",
                                      "--subsample-seed", str(s)))
        assert code == 8, s
        got[s] = _read(out)
    for s, g in got.items():
        meta = g["meta"]
        sur = meta["surrogate"]
        assert sur["n_used"] == {"NPP": 10, "plant_C": 10, "Fs": 10}, s
        assert sur["incumbent_in_training"] == ALL_TRUE, s
        lrn = sur["learner"]
        assert (lrn["max_points_requested"], lrn["max_points"], lrn["keep_best"],
                lrn["subsample_seed"], lrn["priority"]) == (10, 10, 5, s, "V"), s
        assert meta["seeds"]["subsample_seed"] == s
        best = min(VALID, key=_true_V)
        assert meta["V_star"]["case"] == best, s
    assert got[0]["table"] != got[1]["table"]


# =============================================================================
# The matrix, the table and determinism
# =============================================================================

def test_the_matrix_loads_at_q_by_p_inside_the_bounds_and_matches_the_table(runs):
    """Catches: unit-cube coordinates written instead of native values, a column order that is
    not the parameter list's, a table that disagrees with the matrix, and per-pick columns
    written under the wrong header (the predicted values then fall outside the synthetic
    outputs' range and no longer reproduce V_mean and the binding target; alpha no longer equals
    p_viable times ei)."""
    assert runs["A"]["matrix"] is not None
    path = Path(runs["A"]["meta"]["materialisation_recipe"]["matrix"])
    M = np.loadtxt(path, ndmin=2)
    assert M.shape == (Q, 3)
    assert np.all((M >= LOWER) & (M <= UPPER))
    assert not np.all((M >= 0) & (M <= 1)), "these are unit-cube values, not native ones"

    table = list(csv.DictReader(runs["A"]["table"].decode().splitlines()))
    assert len(table) == Q
    T = np.array([[float(r[c]) for c in ("A_1", "B_1", "C")] for r in table])
    assert np.array_equal(T, M)
    obs = np.array([t.observed for t in TARGETS])
    unc = np.array([t.uncertainty for t in TARGETS])
    # the ranges the synthetic valid rows span, with room for the GP mean between them
    ranges = {"NPP": (150.0, 700.0), "plant_C": (300.0, 1300.0), "Fs": (2.0, 12.0)}
    for r in table:
        assert r["pick_source"] in ("argmax", "maximin", "local_penalisation")
        assert float(r["V_star_used"]) == runs["A"]["meta"]["V_star"]["value"]
        pred = np.array([float(r[f"predicted_{t.name}"]) for t in TARGETS])
        for t, v in zip(TARGETS, pred):
            assert ranges[t.name][0] < v < ranges[t.name][1], (t.name, v)
        v = np.abs(pred - obs) / (unc * obs)
        assert float(r["V_mean"]) == pytest.approx(v.max(), rel=1e-9)
        assert r["binding"] == TARGETS[int(np.argmax(v))].name
        assert 0.0 <= float(r["p_viable"]) <= 1.0
        assert float(r["alpha"]) == pytest.approx(float(r["p_viable"]) * float(r["ei"]),
                                                  rel=1e-9)
        assert all(0.0 < float(r[f"sd_ratio_{t.name}"]) < 5.0 for t in TARGETS)
        assert r["in_hull"] == "True"
    assert runs["A"]["meta"]["n_proposed"] == Q


def test_the_plausibility_figures_sit_beside_a_chance_baseline_drawn_from_the_scan(ens, runs):
    """Each printed figure must be set beside the same figure for random q-point draws from the
    Sobol' scan the proposals were chosen from. Catches: a chance baseline drawn from the
    proposals themselves (the chance value then equals the proposals' own), a draw size other
    than q, a figure missing, a V_mean range that is not the table's, a minimum pairwise
    distance that is not the minimum, and a near-bound fraction measured at a margin other than 1%
    of the range. Every scan-based figure, for the proposals and for chance, is recomputed here
    from scipy's Sobol' generator and brute-force distances."""
    from scipy.stats import qmc

    meta = runs["A"]["meta"]
    pl = meta["plausibility"]
    for key in ("fraction_inside_bounds", "min_pairwise_linf", "nearest_observed_linf_min",
                "nearest_observed_linf_median", "fraction_coords_within_1pct_of_bound",
                "V_mean_min", "V_mean_max"):
        assert set(pl[key]) == {"proposals", "chance_median", "chance_p05", "chance_p95"}, key
    assert (pl["n_proposals"], pl["chance_draws"], pl["chance_draw_size"]) == (Q, 200, Q)
    assert pl["chance_source"] == "sobol_scan"
    assert pl["V_star"] == meta["V_star"]["value"]

    M = np.loadtxt(Path(meta["materialisation_recipe"]["matrix"]), ndmin=2)
    U_prop = (M - LOWER) / (UPPER - LOWER)
    U_obs = (np.loadtxt(ens / "X.txt") - LOWER) / (UPPER - LOWER)

    def nearest(A):
        return np.abs(A[:, None, :] - U_obs[None, :, :]).max(axis=2).min(axis=1)

    def min_pairwise(A):
        return min(float(np.max(np.abs(A[i] - A[j])))
                   for i in range(len(A)) for j in range(i + 1, len(A)))

    def near_bound(A):
        return float(np.mean((A < 0.01) | (A > 0.99)))

    brute = {"nearest_observed_linf_median": lambda A: float(np.median(nearest(A))),
             "nearest_observed_linf_min": lambda A: float(nearest(A).min()),
             "min_pairwise_linf": min_pairwise,
             "fraction_coords_within_1pct_of_bound": near_bound}
    scan = qmc.Sobol(d=3, scramble=True, seed=0).random(N_CAND)
    rng = np.random.default_rng(0)
    draws = [scan[rng.choice(N_CAND, Q, replace=False)] for _ in range(200)]
    assert pl["fraction_inside_bounds"]["proposals"] == 1.0
    for key, fn in brute.items():
        chance = [fn(D) for D in draws]
        want = {"proposals": fn(U_prop), "chance_median": float(np.median(chance)),
                "chance_p05": float(np.quantile(chance, 0.05)),
                "chance_p95": float(np.quantile(chance, 0.95))}
        for k, v in want.items():
            assert pl[key][k] == pytest.approx(v, rel=1e-12, abs=1e-15), (key, k)
    assert pl["nearest_observed_linf_median"]["chance_median"] != pytest.approx(
        pl["nearest_observed_linf_median"]["proposals"], rel=1e-6)
    # the near-bound figure is not zero at every chance quantile, so its margin is exercised
    assert pl["fraction_coords_within_1pct_of_bound"]["chance_p95"] > 0

    Vm = [float(r["V_mean"]) for r in csv.DictReader(runs["A"]["table"].decode().splitlines())]
    assert (pl["V_mean_min"]["proposals"], pl["V_mean_max"]["proposals"]) == (min(Vm), max(Vm))


def test_sd_ratio_and_the_hull_record_match_an_independent_refit(ens, runs):
    """The surrogate is refitted here from the ensemble files and run A's labels, without
    bo_loop. Catches: sd_ratio columns that do not carry posterior sd / target sd (a constant
    written in every cell passes a range check), and a hull record whose scan-distance quantiles
    or threshold are not the fitted gate's (every quantile set to the median, say)."""
    from scipy.stats import qmc

    from models.surrogate.learners import GPLearner
    from models.surrogate.spec import SurrogateSpec, TargetSpec
    from models.surrogate.tiers import S1Surrogate

    meta = runs["A"]["meta"]
    cases = meta["labels"]["cases"]
    fit_cases = sorted(cases["valid"] + cases["collapsed"])
    X = np.loadtxt(ens / "X.txt")[np.array(fit_cases) - 1]
    rows = {int(r[0]): r for r in csv.reader((ens / "Y.csv").read_text().splitlines()[1:])}
    Y = np.array([[float(v) for v in rows[c][2:5]] if c in cases["valid"]
                  else [np.nan] * 3 for c in fit_cases])
    viable = np.isin(fit_cases, cases["valid"])
    spec = SurrogateSpec(name="refit", use_mode="offline_search", tier="S1",
                         input_names=("A_1", "B_1", "C"), input_lower=tuple(LOWER),
                         input_upper=tuple(UPPER),
                         targets=tuple(TargetSpec(t.name, lower=t.lo, upper=t.hi)
                                       for t in TARGETS))
    model = S1Surrogate(spec, learner=GPLearner(n_restarts=0, max_points=len(fit_cases),
                                                random_state=0),
                        classifier="rf", calibration_fraction=0, random_state=0)
    model.fit(X, Y, viable)

    table = list(csv.DictReader(runs["A"]["table"].decode().splitlines()))
    assert table[0]["pick_source"] == "argmax"     # scored by the fitted posterior, not a believer
    x1 = np.array([[float(table[0][c]) for c in ("A_1", "B_1", "C")]])
    _, sd = model.posterior(x1)
    want = sd[0] / model.target_sd_
    got = np.array([float(table[0][f"sd_ratio_{t.name}"]) for t in TARGETS])
    # A posterior sd this far below the target sd carries cancellation from the GP variance, and
    # the batch it is computed in differs; a wrong column is off by orders of magnitude.
    np.testing.assert_allclose(got, want, rtol=1e-3)
    cells = {table[i][f"sd_ratio_{t.name}"] for i in range(Q) for t in TARGETS}
    assert len(cells) == Q * len(TARGETS)

    hull = meta["hull"]
    scan = qmc.Sobol(d=3, scramble=True, seed=0).random(N_CAND)
    dist, inside = model.hull(LOWER + scan * (UPPER - LOWER))
    quant = hull["sobol_scan_distance_quantiles"]
    assert list(quant) == ["q00", "q05", "q25", "q50", "q75", "q95", "q100"]
    for key, q in zip(quant, (0.0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0)):
        assert quant[key] == pytest.approx(float(np.quantile(dist, q)), rel=1e-9), key
    assert list(quant.values()) == sorted(quant.values()) and quant["q00"] < quant["q100"]
    assert hull["threshold"] == pytest.approx(model._gate.threshold, rel=1e-12)
    assert hull["sobol_scan_fraction_inside"] == pytest.approx(float(np.mean(inside)), rel=1e-12)


def test_the_seed_reaches_the_classifier_and_n_restarts_reaches_the_gps(ens, runs, tmp_path):
    """Catches: --seed not passed to the surrogate (its RF keeps random_state 0; the different-
    seed test cannot see it, since the Sobol' seed alone changes the matrix), and --n-restarts
    not reaching the GP learners. Both are read from the fitted estimators, not from argv."""
    for key, seed in (("A", 0), ("C", 1)):
        settings = runs[key]["meta"]["surrogate"]["classifier"]["settings"]
        assert settings["random_state"] == seed, key
    zero = {t.name: 0 for t in TARGETS}
    assert runs["A"]["meta"]["surrogate"]["learner"]["n_restarts"] == zero
    out = tmp_path / "out"
    assert bo_loop.main(_argv(ens, out, "--n-restarts", "1")) == 8
    assert _read(out)["meta"]["surrogate"]["learner"]["n_restarts"] == {t.name: 1
                                                                        for t in TARGETS}


def test_the_same_seed_reproduces_matrix_table_and_meta_and_another_seed_does_not(runs):
    """Catches: anything run-dependent (a clock, a path that changes) recorded outside "run",
    and a seed that does not reach the candidate scan and the classifier."""
    a, a2, c = runs["A"], runs["A2"], runs["C"]
    assert a["matrix"] == a2["matrix"]
    assert a["table"] == a2["table"]
    strip = lambda m: {k: v for k, v in m.items() if k != "run"}  # noqa: E731
    assert strip(a["meta"]) == strip(a2["meta"])
    assert a2["meta"]["run"]["argv"][-1] == "--force"
    assert c["matrix"] is not None and c["matrix"] != a["matrix"]
    assert c["meta"]["seeds"]["seed"] == 1


# =============================================================================
# Outcomes and exit codes
# =============================================================================

def test_a_full_batch_without_provenance_exits_8_and_says_so(runs):
    """Catches: an exit code that ignores missing provenance, the most likely way a proposal
    gets detached from the binary that produced its training data."""
    assert runs["A_code"] == 8
    meta = runs["A"]["meta"]
    assert meta["outcome"] == "provenance_incomplete" and meta["exit_code"] == 8
    assert meta["provenance"]["status"] == "provenance_incomplete"
    assert meta["provenance"]["missing"] == ["round_config", "training_binary"]
    assert meta["shortfall"] == 0
    assert meta["hull"]["applied"] is True
    # Without the round config the run root has no prefix, so no command is offered.
    recipe = meta["materialisation_recipe"]
    assert recipe["matrix"] is not None and recipe["command"] is None
    assert "--round-config" in recipe["command_note"]


@pytest.mark.parametrize("given", ["round_config", "training_binary"])
def test_one_provenance_record_without_the_other_is_still_incomplete_exit_8(ens, tmp_path, given):
    """Catches: provenance counted complete when only one of --round-config and
    --training-binary is given."""
    extra = []
    if given == "round_config":
        cfg = tmp_path / "round.sh"
        cfg.write_text('export A2MC_CASE_NAME_PATTERN="Synth_case{N}"\n')
        extra = ["--round-config", str(cfg)]
    else:
        manifest = tmp_path / "manifest.json"
        manifest.write_text(json.dumps({"archives": [
            {"label": "synth_bin", "sha256": "ab" * 32, "binary": "model.x"}]}))
        extra = ["--training-binary", "synth_bin", "--binary-manifest", str(manifest)]
    out = tmp_path / "out"
    code = bo_loop.main(_argv(ens, out, *extra))
    assert code == 8
    prov = _read(out)["meta"]["provenance"]
    assert prov["status"] == "provenance_incomplete"
    assert prov["missing"] == [k for k in ("round_config", "training_binary") if k != given]
    assert prov[given] is not None


def test_a_full_batch_with_provenance_exits_0_and_records_a_safe_recipe(ens, tmp_path, capsys):
    """Catches: provenance never counted complete, the round config's values kept with their
    quotes and comments (the recipe would carry a broken case pattern), the round config being
    EXECUTED rather than read (its last line would create a file), a recipe that does not stop
    on an unset or existing run root, and a printed plausibility summary without its chance
    baselines."""
    marker = tmp_path / "SHOULD_NOT_EXIST"
    cfg = tmp_path / "round.sh"
    cfg.write_text(
        "#!/bin/bash\n"
        'export A2MC_ENSEMBLE_NAME="Synth_R1"\n'
        'export A2MC_CASE_NAME_PATTERN="Synth_case{N}"   # one directory per case\n'
        'export A2MC_OUTPUT_DIR="${A2MC_OUTPUT_ROOT}/${A2MC_ENSEMBLE_NAME}"\n'
        f"touch {marker}\n")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"_archive_root": "/archive", "archives": [
        {"label": "other_bin", "sha256": "cd" * 32, "binary": "model.x", "source": ""},
        {"label": "synth_bin_abc1234", "model": "synthmodel", "binary": "model.x",
         "sha256": "ab" * 32, "source": "branch exp/x @ abc1234"}]}))
    from phases.phase0_design.create_parameter_sample import write_problem_text
    salib = tmp_path / "salib.txt"
    write_problem_text(salib, "sobol", {"seed": 1}, ["A_1", "B_1", "C"], LOWER, UPPER)

    out = tmp_path / "out"
    code = bo_loop.main(_argv(ens, out, "--round-config", str(cfg),
                              "--training-binary", "synth_bin_abc1234",
                              "--binary-manifest", str(manifest), "--salib-problem", str(salib)))
    assert code == 0
    printed = capsys.readouterr().out
    assert not marker.exists(), "the round config was executed"
    got = _read(out)
    meta = got["meta"]
    assert meta["outcome"] == "full_batch" and meta["provenance"]["status"] == "complete"
    rc = meta["provenance"]["round_config"]
    assert rc["sha256"] == hashlib.sha256(cfg.read_bytes()).hexdigest()
    assert rc["exports"]["A2MC_CASE_NAME_PATTERN"] == "Synth_case{N}"
    assert len(rc["export_lines"]) == 3
    tb = meta["provenance"]["training_binary"]
    assert (tb["sha256"], tb["commit"], tb["binary"]) == ("ab" * 32, "abc1234", "model.x")
    assert meta["surrogate"]["spec_provenance"]["model_commit"] == "abc1234"
    assert meta["surrogate"]["spec_provenance"]["training_ensemble_id"] == "Synth_R1"

    recipe = meta["materialisation_recipe"]
    assert recipe["case_name_pattern"] == "Synth_case{N}"
    assert recipe["run_root_must_not_exist"] is True
    assert recipe["run_root"] != "${A2MC_OUTPUT_ROOT}/${A2MC_ENSEMBLE_NAME}"
    assert recipe["binary"]["path"] == "/archive/synth_bin_abc1234/model.x"
    cmd = recipe["command"]
    assert "Synth_case{N}" in cmd and recipe["command_note"] is None
    guards = ("source ", 'test -n "${A2MC_OUTPUT_DIR}" && ',
              f'test ! -e "{recipe["run_root"]}" && ', "scripts/materialize_adapter_ensemble.py")
    assert all(g in cmd for g in guards), cmd
    assert [cmd.index(g) for g in guards] == sorted(cmd.index(g) for g in guards), cmd
    assert "overwrites" in recipe["warning"]
    assert "--dry-run" in got["notes"] and "bo_loop.py" in got["notes"]

    assert "chance median [5%, 95%] over 200 draws of 4 Sobol' scan points" in printed
    num = r"-?(?:\d[\d.e+-]*|nan|inf)"
    for key in ("fraction_inside_bounds", "min_pairwise_linf", "nearest_observed_linf_min",
                "nearest_observed_linf_median", "fraction_coords_within_1pct_of_bound",
                "V_mean_min", "V_mean_max"):
        assert re.search(rf"^\s+{key}\s+{num} \| {num} \[{num}, {num}\]$", printed, re.M), key
    assert "(V* = " in printed


@pytest.mark.parametrize("pattern", ["${A2MC_ENSEMBLE_PREFIX}_case{N}", "Synth_TR{N}MG{M}"])
def test_a_case_pattern_the_materializer_cannot_take_verbatim_is_not_passed_to_it(ens, tmp_path,
                                                                                 pattern):
    """The materializer replaces only {N} in a case pattern, and a single-quoted argument never
    expands a shell variable. Catches: a pattern with a shell variable passed as a quoted
    --case-pattern (every case directory would be named with the literal `${...}`), and a
    command offered for a pattern with another placeholder (every name would keep `{M}`)."""
    cfg = tmp_path / "round.sh"
    cfg.write_text('export A2MC_OUTPUT_DIR="/runs/Synth_R1"\n'
                   f'export A2MC_CASE_NAME_PATTERN="{pattern}"\n')
    out = tmp_path / "out"
    assert bo_loop.main(_argv(ens, out, "--round-config", str(cfg))) == 8
    recipe = _read(out)["meta"]["materialisation_recipe"]
    assert recipe["case_name_pattern"] == pattern
    if "$" in pattern:
        assert recipe["command"] is not None
        assert "scripts/materialize_adapter_ensemble.py" in recipe["command"]
        assert "--case-pattern" not in recipe["command"]
        assert "A2MC_CASE_NAME_PATTERN" in recipe["command_note"]
    else:
        assert recipe["command"] is None
        assert "['{M}']" in recipe["command_note"]


def _collapse_all_but(d, keep):
    """Set live_C to 0, the declared collapse, on every case but `keep` and the baseline."""
    def fn(rows, header):
        for r in rows:
            if r[0] != "0" and int(r[0]) not in keep:
                r[5] = "0.0"
        return rows, header
    _mutate_y(d, fn)


def test_too_few_valid_rows_is_a_cold_start_exit_3_with_no_surrogate_fitted(ens, tmp_path):
    """Every case collapsed. Catches: a cold start reported as a normal batch, and a surrogate
    fitted on no valid row."""
    d = _copy_ens(ens, tmp_path)
    _collapse_all_but(d, ())
    out = tmp_path / "out"
    code = bo_loop.main(_argv(d, out))
    assert code == 3
    meta = _read(out)["meta"]
    assert meta["outcome"] == "cold_start" and meta["proposal_status"] == "cold_start"
    assert meta["surrogate"] is None and meta["n_viable"] == 0
    assert meta["n_proposed"] == Q


def test_a_cold_start_classifier_is_fitted_only_when_the_declaration_fits_one(ens, tmp_path):
    """One valid case, 47, and every other case collapsed. With 47 collapsed runs and a declared
    minimum of 3, propose_batch fits its own classifier on the valid and collapsed rows. With a
    minimum of 100 the viability is unknown: no classifier may be fitted, so every row is given as
    viable and the picks are a greedy Euclidean maximin over the Sobol' scan against all 48 known
    rows, computed here by brute force. Catches: the collapsed rows passed as not viable under an
    unknown policy (a classifier would be fitted on too few collapses), the collapsed rows left out
    of the maximin anchors, V* mapped to the wrong case, and the classifier recorded without the
    label that says its P(viable) is an uncalibrated vote fraction."""
    from scipy.stats import qmc

    d = _copy_ens(ens, tmp_path)
    _collapse_all_but(d, (47,))
    out = tmp_path / "fit"
    assert bo_loop.main(_argv(d, out)) == 3
    meta = _read(out)["meta"]
    assert meta["n_viable"] == 1 and meta["surrogate"] is None
    assert meta["labels"]["cases"]["valid"] == [47]
    assert meta["viability"]["classifier"]["policy"] == "fit"
    clf = meta["cold_start_classifier"]
    assert clf["registry_name"] == "rf" and "uncalibrated" in clf["p_viable_is"]
    assert meta["batching"] == "cold_start:feasibility_maximin(acquisition_classifier)"
    assert meta["diagnostics"]["n_observed"] == KNOWN
    assert meta["V_star"]["case"] == 47
    assert meta["V_star"]["value"] == pytest.approx(_true_V(47), rel=1e-12)
    assert meta["hull"] is None

    _write_decl(d, min_runs=100)
    out = tmp_path / "unknown"
    assert bo_loop.main(_argv(d, out)) == 3
    meta = _read(out)["meta"]
    assert meta["viability"]["classifier"]["policy"] == "unknown"
    assert meta["cold_start_classifier"] is None
    assert meta["batching"] == "cold_start:maximin"
    assert meta["diagnostics"]["n_observed"] == KNOWN
    assert meta["V_star"]["case"] == 47
    scan = qmc.Sobol(d=3, scramble=True, seed=0).random(N_CAND)
    anchors = list((np.loadtxt(d / "X.txt") - LOWER) / (UPPER - LOWER))
    picks = []
    for _ in range(Q):
        dist = [min(float(np.sqrt(np.sum((c - a) ** 2))) for a in anchors) for c in scan]
        j = int(np.argmax(dist))
        picks.append(j)
        anchors.append(scan[j])
    M = np.loadtxt(out / bo_loop.MATRIX_FILE, ndmin=2)
    np.testing.assert_allclose(M, LOWER + scan[picks] * (UPPER - LOWER), rtol=1e-12, atol=0)


def test_a_cold_start_with_a_surrogate_says_its_hull_gate_was_not_applied(ens, tmp_path, capsys):
    """With 2-3 valid rows the surrogate is fitted, but its picks are maximin weighted by its
    P(viable), with no hull gate and no posterior scoring. Catches: the record presenting the hull
    threshold as if it had gated the batch, and a V-of-mean range of nan for the proposals set
    beside finite chance values. With the viability unknown, the weights are not used at all:
    a NaN P(viable) would otherwise weight every candidate to nothing."""
    d = _copy_ens(ens, tmp_path)
    _collapse_all_but(d, (6, 8, 29))
    out = tmp_path / "out"
    code = bo_loop.main(_argv(d, out))
    assert code == 3
    printed = capsys.readouterr().out
    meta = _read(out)["meta"]
    assert meta["labels"]["cases"]["valid"] == [6, 8, 29] and meta["surrogate"] is not None
    assert meta["batching"].startswith("cold_start:feasibility_maximin(surrogate_viability)")
    assert meta["hull"]["applied"] is False and "NOT APPLIED" in meta["hull"]["note"]
    pl = meta["plausibility"]
    assert pl["n_proposals"] == Q
    assert "V_mean_min" not in pl and "V_mean_max" not in pl and "V_star" not in pl
    assert "not computed" in pl["V_mean_note"]
    assert "V_mean_min" not in printed and "recorded but not applied (cold start)" in printed

    _write_decl(d, min_runs=100)
    out = tmp_path / "unknown"
    assert bo_loop.main(_argv(d, out)) == 3
    meta = _read(out)["meta"]
    assert meta["surrogate"]["classifier"]["status"] == "unknown"
    assert "unknown (NaN)" in meta["surrogate"]["classifier"]["note"]
    assert meta["batching"] == "cold_start:maximin(viability_unknown)"
    assert meta["n_proposed"] == Q


def test_more_picks_than_candidates_is_a_shortfall_exit_7(ens, tmp_path):
    """Catches: a short batch reported as complete."""
    out = tmp_path / "out"
    code = bo_loop.main(_argv(ens, out, "--q", "256"))
    assert code == 7
    meta = _read(out)["meta"]
    assert meta["outcome"] == "shortfall"
    assert 0 < meta["n_proposed"] < 256 and meta["shortfall"] == 256 - meta["n_proposed"]
    assert np.loadtxt(out / bo_loop.MATRIX_FILE, ndmin=2).shape == (meta["n_proposed"], 3)


def test_no_matrix_is_written_when_nothing_is_proposed_even_over_an_old_one(tmp_path):
    """Every viable row sits at one point, so the hull gate admits no candidate. Catches: an
    empty matrix written anyway (np.loadtxt reads it as shape (0,) and the materializer reports
    a column mismatch), and a matrix left by an earlier run surviving --force beside a record
    that says nothing was proposed."""
    d = tmp_path
    (d / "params.csv").write_text("name,pft,lower_bound,upper_bound\n"
                                  "A,1,10,20\nB,1,0.1,0.5\nC,0,100,300\n")
    (d / "targets.yaml").write_text(
        "targets:\n  NPP: {observed: 389.0, uncertainty: 0.36}\n"
        "  plant_C: {observed: 651.7, uncertainty: 0.35}\n"
        "  Fs: {observed: 6.2, uncertainty: 0.28}\n")
    U = np.random.default_rng(5).uniform(size=(12, 3))
    U[:6] = 0.5
    np.savetxt(d / "X.txt", LOWER + U * (UPPER - LOWER))
    _write_y(d / "Y.csv", [[c, "COMPLETED", 389 * (1 + 0.01 * c), 651.7, 6.2 * (1 + 0.02 * c), 50.0]
                           if c <= 6 else [c, "COMPLETED", 0.2, 1.0, 1.0, 0.0]
                           for c in range(1, 13)])
    _write_decl(d)
    out = d / "out"
    out.mkdir()
    (out / bo_loop.MATRIX_FILE).write_text("1 2 3\n")
    code = bo_loop.main(["--x-matrix", str(d / "X.txt"), "--y-matrix", str(d / "Y.csv"),
                         "--param-list", str(d / "params.csv"),
                         "--targets", str(d / "targets.yaml"), "--only", "NPP,plant_C,Fs",
                         "--viability", str(d / "viability.yaml"), "--q", str(Q),
                         "--n-cand", str(N_CAND),
                         "--out", str(out), "--dry-run", "--force"])
    assert code == 6
    assert not (out / bo_loop.MATRIX_FILE).exists()
    meta = _read(out)["meta"]
    assert meta["outcome"] == "all_out_of_hull" and meta["n_proposed"] == 0
    assert meta["outputs"]["proposal_matrix"] is None
    assert meta["materialisation_recipe"]["matrix"] is None
    assert len(list(csv.reader(_read(out)["table"].decode().splitlines()))) == 1


def test_a_refusal_exits_1_and_a_usage_error_exits_2(ens, tmp_path):
    """At the process level, since that is what a caller sees. Catches: a refusal that exits 0
    or loses its message, and an argument that is not type-checked by argparse."""
    proc = subprocess.run([sys.executable, str(REPO / "tools/bayesian_optimization/bo_loop.py"),
                           *_argv(ens, tmp_path / "o1", dry_run=False)],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 1
    assert "REFUSING: --dry-run is required" in proc.stderr
    assert not (tmp_path / "o1").exists()

    with pytest.raises(SystemExit) as exc:
        bo_loop.main(_argv(ens, tmp_path / "o2", "--q", "eight"))
    assert exc.value.code == 2


def test_unresolved_runs_are_refused_with_each_class_and_its_route(ens, tmp_path):
    """The PI's rule: a run that did not finish, crashed, failed to score or produced an impossible
    value is fixed and rerun, and trains nothing. Catches: any of those kinds taught to the
    classifier as not viable (the old status rule), a time-out counted as a crash, an output
    below its physical limit taken for a collapse, and a refusal that does not say how each run is
    resolved. Nothing may be written into --out."""
    d = _copy_ens(ens, tmp_path)
    kinds = {36: ("FAILED", None), 37: ("COMPLETED", ("Fs", "nan")), 38: ("RUNNING", None),
             39: ("SCORE_ERROR:TypeError", None), 40: ("PENDING", None), 41: ("TIMEOUT", None),
             42: ("COMPLETED", ("NPP", "-5.0"))}

    def fn(rows, header):
        for r in rows:
            c = int(r[0])
            if c in kinds:
                st, change = kinds[c]
                r[1] = st
                if change:
                    r[header.index(change[0])] = change[1]
        return rows, header
    _mutate_y(d, fn)
    out = tmp_path / "out"
    with pytest.raises(SystemExit) as exc:
        bo_loop.main(_argv(d, out))
    msg = exc.value.code
    assert msg.startswith("REFUSING: 7 run(s) are unresolved"), msg
    for want in ("1 crash (cases 36)", "model-evolution", "literature-review",
                 "3 incomplete (cases 38, 40, 41)", "restart-adapter-ensemble",
                 "1 scoring (cases 39)", "2 outside_limits (cases 37, 42)"):
        assert want in msg, (want, msg)
    assert not (out / bo_loop.META_FILE).exists()


# =============================================================================
# Refusals
# =============================================================================

def _copy_ens(ens, tmp_path):
    d = tmp_path / "ens"
    shutil.copytree(ens, d)
    return d


def _mutate_x(d, fn):
    X = np.loadtxt(d / "X.txt")
    np.savetxt(d / "X.txt", fn(X))


def _mutate_y(d, fn, header=HEADER):
    rows = list(csv.reader((d / "Y.csv").read_text().splitlines()))[1:]
    rows, header = fn(rows, list(header))
    _write_y(d / "Y.csv", rows, header=header)


def _set_status(rows, header, case, status):
    for r in rows:
        if int(r[0]) == case:
            r[1] = status
    return rows, header


def _setup_no_dry_run(d, out):
    return _argv(d, out, dry_run=False)


def _setup_column_mismatch(d, out):
    _mutate_x(d, lambda X: np.hstack([X, np.full((len(X), 1), 0.5)]))
    return _argv(d, out)


def _setup_nonempty_out(d, out):
    out.mkdir()
    (out / "keep.txt").write_text("an earlier result\n")
    return _argv(d, out)


def _setup_no_declaration(d, out):
    """The case's own declaration place, config/viability.yaml, with no file in it."""
    (d / "viability.yaml").unlink()
    (d / "config").mkdir()
    argv = _argv(d, out)
    argv[argv.index("--viability") + 1] = str(d / "config" / "viability.yaml")
    return argv


def _setup_misspelled_declaration(d, out):
    """A --viability path that names no file and no case's own place: refused, not read as the
    default, which would run a case that declares a collapse rule with none."""
    argv = _argv(d, out)
    argv[argv.index("--viability") + 1] = str(d / "viabilty.yaml")
    return argv


def _setup_rule_on_a_scored_target(d, out):
    _write_decl(d, state="NPP")
    return _argv(d, out)


def _setup_rule_on_the_observations(d, out):
    _write_decl(d, meaning="NPP below a tenth of the observed")
    return _argv(d, out)


def _setup_rule_without_a_minimum(d, out):
    _write_decl(d, min_runs=None)
    return _argv(d, out)


def _setup_missing_state_column(d, out):
    _mutate_y(d, lambda rows, h: ([r[:5] for r in rows], h[:5]))
    return _argv(d, out)


def _setup_baseline_case_not_in_the_y_matrix(d, out):
    return _argv(d, out, "--baseline-case", "5")


def _setup_missing_status_column(d, out):
    _mutate_y(d, lambda rows, h: ([[r[0]] + r[2:] for r in rows], [h[0]] + h[2:]))
    return _argv(d, out)


def _setup_unknown_status(d, out):
    _mutate_y(d, lambda rows, h: _set_status(rows, h, 10, "DONE"))
    return _argv(d, out)


def _setup_case_out_of_range(d, out):
    _mutate_y(d, lambda rows, h: (rows + [["99", "COMPLETED", "389", "651.7", "6.2", "5"]], h))
    return _argv(d, out)


def _setup_x_outside_bounds(d, out):
    def fn(X):
        X[4, 0] = 25.0
        return X
    _mutate_x(d, fn)
    return _argv(d, out)


def _setup_unknown_binary_label(d, out):
    (d / "manifest.json").write_text(json.dumps({"archives": [
        {"label": "real_bin", "sha256": "ab" * 32, "binary": "model.x"}]}))
    return _argv(d, out, "--training-binary", "no_such_bin",
                 "--binary-manifest", str(d / "manifest.json"))


def _setup_salib_bounds_mismatch(d, out):
    from phases.phase0_design.create_parameter_sample import write_problem_text
    upper = UPPER.copy()
    upper[1] = 0.6
    write_problem_text(d / "salib.txt", "sobol", {"seed": 1}, ["A_1", "B_1", "C"], LOWER, upper)
    return _argv(d, out, "--salib-problem", str(d / "salib.txt"))


def _setup_salib_names_mismatch(d, out):
    from phases.phase0_design.create_parameter_sample import write_problem_text
    write_problem_text(d / "salib.txt", "sobol", {"seed": 1}, ["A_1", "C", "B_1"], LOWER, UPPER)
    return _argv(d, out, "--salib-problem", str(d / "salib.txt"))


REFUSALS = {
    # name: (setup, message the refusal must carry)
    "no_dry_run": (_setup_no_dry_run, r"--dry-run is required"),
    "column_mismatch": (_setup_column_mismatch, r"has 4 columns but the parameter list has 3"),
    "nonempty_out": (_setup_nonempty_out, r"is not empty"),
    "rule_on_a_scored_target": (_setup_rule_on_a_scored_target,
                                r"the collapse state `NPP` is a scored target"),
    "rule_on_the_observations": (_setup_rule_on_the_observations,
                                 r"the collapse rule refers to the observations"),
    "rule_without_a_minimum": (_setup_rule_without_a_minimum,
                               r"the collapse rule has no `min_collapsed_runs`"),
    "missing_state_column": (_setup_missing_state_column, r"has no `live_C` column"),
    "misspelled_declaration": (_setup_misspelled_declaration, r"viabilty\.yaml does not exist"),
    "baseline_case_not_in_the_y_matrix": (
        _setup_baseline_case_not_in_the_y_matrix,
        r"outside the 48-row design matrix under the 1-based convention \(first few: \[0\]\)\. "
        r".*the baseline case is not 5\."),
    "missing_status_column": (_setup_missing_status_column, r"has no `status` column"),
    "unknown_status": (_setup_unknown_status, r"\(case, status\): \[\(10, 'DONE'\)\]"),
    "case_out_of_range": (_setup_case_out_of_range, r"outside the 48-row design matrix"),
    "x_outside_bounds": (_setup_x_outside_bounds, r"lie outside the parameter-list bounds \(first "
                                                  r"design rows \[5\]"),
    "unknown_binary_label": (_setup_unknown_binary_label, r"'no_such_bin' is not in"),
    "salib_bounds_mismatch": (_setup_salib_bounds_mismatch, r"B_1 upper bound 0\.6 differs"),
    "salib_names_mismatch": (_setup_salib_names_mismatch,
                             r"declares parameters \['A_1', 'C', 'B_1'\]"),
}


def test_a_missing_declaration_runs_the_dry_run_with_no_classifier(ens, tmp_path):
    """A case with no declaration is read as `collapse: {rule: none}` (viability.py), so the dry run
    proceeds and writes its outputs. Against the previous code it was refused."""
    d = _copy_ens(ens, tmp_path)
    out = tmp_path / "out"
    argv = _setup_no_declaration(d, out)
    bo_loop.main(argv)
    assert (out / bo_loop.META_FILE).exists()


@pytest.mark.parametrize("name", sorted(REFUSALS))
def test_refusals_carry_their_reason_and_write_nothing(ens, tmp_path, name):
    """One refusal per check, each with the message that names it. Catches the removal of any
    one check: the run then either proceeds or fails somewhere else, with another message.
    Nothing may be written into --out by a refused run."""
    setup, message = REFUSALS[name]
    d = _copy_ens(ens, tmp_path)
    out = tmp_path / "out"
    argv = setup(d, out)
    with pytest.raises(SystemExit) as exc:
        bo_loop.main(argv)
    assert isinstance(exc.value.code, str) and exc.value.code.startswith("REFUSING: ")
    assert re.search(message, exc.value.code), exc.value.code
    assert not (out / bo_loop.META_FILE).exists()
    assert not (out / bo_loop.MATRIX_FILE).exists()


# =============================================================================
# Sampling scale
# =============================================================================

def test_a_log10_column_is_searched_in_log10_and_written_as_a_parameter_value(ens, tmp_path):
    """A `scale: log10` row was SAMPLED uniformly in log10, so the search must run there too.

    Catches: proposals drawn on a linear axis for a log-sampled parameter (they then crowd the
    upper end, where the ensemble has fewest points), and proposals written in log10 rather than
    as parameter values. Measured on EcoSIM_Lusignan R2c, whose ARSRA_1 is sampled in log10 over
    [1, 200]: before this, bo_loop read only the bounds and searched that column linearly.
    """
    d = _copy_ens(ens, tmp_path)
    (d / "params.csv").write_text("name,pft,lower_bound,upper_bound,scale\n"
                                  "A,1,10,20,\nB,1,0.1,0.5,log10\nC,0,100,300,linear\n")
    U = np.random.default_rng(3).uniform(size=(N_CASES, 3))
    lo_b, hi_b = np.log10(LOWER[1]), np.log10(UPPER[1])
    X = LOWER + U * (UPPER - LOWER)
    X[:, 1] = 10 ** (lo_b + U[:, 1] * (hi_b - lo_b))          # as the sampler writes it
    np.savetxt(d / "X.txt", X)
    out = tmp_path / "out"
    bo_loop.main(_argv(d, out))
    meta = json.loads((out / bo_loop.META_FILE).read_text())
    assert meta["search_space"]["log10"] == ["B_1"]
    assert [p["scale"] for p in meta["parameters"]] == ["linear", "log10", "linear"]
    assert [p["lower"] for p in meta["parameters"]] == pytest.approx(list(LOWER))
    unit = np.array(meta["search_space"]["unit"], dtype=float)
    M = np.loadtxt(out / bo_loop.MATRIX_FILE, ndmin=2)
    assert M.shape == unit.shape and len(M) > 0
    assert np.all((M >= LOWER - 1e-12) & (M <= UPPER + 1e-12))
    expect = LOWER + unit * (UPPER - LOWER)
    expect[:, 1] = 10 ** (lo_b + unit[:, 1] * (hi_b - lo_b))
    assert np.allclose(M, expect, rtol=1e-9), "the log10 column was not mapped through log10"
