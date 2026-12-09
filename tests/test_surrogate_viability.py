"""models/surrogate/viability.py: which runs train a surrogate, and when a classifier is fitted.

visibility: public

The PI's rule: a run that did not finish, crashed, or produced an impossible value is
fixed and rerun and trains nothing. Every other finished run trains the predictors, and the
classifier is off by default: a case with no declaration is read as `collapse: {rule: none}`. A
case that declares a collapse rule gets the two-stage split, where a collapsed run trains the
classifier only. Each test pairs what must pass with what must be refused.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from models.surrogate import viability as vb  # noqa: E402
from models.surrogate.spec import Provenance, SurrogateSpec, TargetSpec  # noqa: E402
from models.surrogate.tiers import S1Surrogate  # noqa: E402

NONE = {"collapse": {"rule": "none"}}
RULE = {"collapse": {"state": "plant_C_end", "condition": "<=", "value": 0.0,
                     "meaning": "live plant carbon is zero at the end of the run",
                     "evidence": "hist.png", "approved": "2026-10-30", "min_collapsed_runs": 3},
        "physical_limits": {"GPP": {"min": 0.0}}}


def _spec():
    return SurrogateSpec(name="v", tier="S1", use_mode="offline_search", input_names=["a", "b"],
                         input_lower=(0.0, 0.0), input_upper=(1.0, 1.0),
                         targets=[TargetSpec("GPP", observed=1.0)], provenance=Provenance(model="test"))


def test_a_missing_declaration_is_rule_none_so_no_classifier_and_every_finished_run_trains(tmp_path):
    """The default (memory/dev_logs_adapterkit/20261103g_*). Against the previous code this raises
    DeclarationError("no viability declaration"), which refused every case without the file."""
    decl = vb.load_declaration(tmp_path / "config" / "viability.yaml")
    assert decl["collapse"] == {"rule": "none"} and decl["_default"] is True
    vb.require_declaration(decl, ["GPP"], tmp_path)                 # the default passes the rule
    lab = vb.label_runs(["COMPLETED"] * 3 + ["FAILED"], {"GPP": np.array([2.0, 0.0, 0.5, np.nan])}, decl)
    assert lab["labels"].tolist() == ["valid", "valid", "valid", "unresolved"]
    assert lab["classifier"]["policy"] == "none"
    assert vb.load_declaration(tmp_path)["_default"] is True         # the case folder form too


def test_a_declaration_file_that_exists_is_read_and_not_marked_default(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "viability.yaml").write_text("collapse: {rule: none}\nphysical_limits: {GPP: {min: 0.0}}\n")
    decl = vb.load_declaration(tmp_path)
    assert "_default" not in decl and decl["physical_limits"] == {"GPP": {"min": 0.0}}


def test_a_given_declaration_path_that_does_not_exist_is_refused_not_read_as_the_default(tmp_path):
    """A misspelled --viability would otherwise run a case that declares a collapse rule with none,
    because a missing file reads as the default. Against the previous code the path came back as
    given and `load_declaration` returned the default for it."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "viability.yaml").write_text(
        "collapse:\n  state: plant_C_end\n  condition: '<='\n  value: 0.0\n")      # the case declares a rule
    for typo in (tmp_path / "config" / "viabilty.yaml", tmp_path / "Case_Typo" / "config" / "viability.yaml",
                 tmp_path / "no_such_folder"):
        with pytest.raises(vb.DeclarationError, match="does not exist"):
            vb.default_declaration(typo)


def test_a_given_path_that_exists_or_names_a_case_own_place_is_accepted(tmp_path):
    """The controls: an existing file, a case folder, and the case's own place with no file in it,
    which is how a case declares no collapse (the tools that store the default place pass it on)."""
    (tmp_path / "config").mkdir()
    own = tmp_path / "config" / "viability.yaml"
    assert vb.default_declaration(own) == own
    assert vb.load_declaration(vb.default_declaration(own))["_default"] is True
    assert vb.default_declaration(tmp_path) == tmp_path
    own.write_text("collapse: {rule: none}\n")
    assert vb.default_declaration(own) == own and "_default" not in vb.load_declaration(own)


def test_without_a_given_path_the_case_own_declaration_is_found_as_before(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_USE_CASE_DIR", str(tmp_path))
    assert vb.default_declaration() == tmp_path / "config" / "viability.yaml"
    monkeypatch.delenv("A2MC_USE_CASE_DIR")
    (tmp_path / "validation").mkdir()
    assert vb.default_declaration(None, tmp_path / "validation" / "targets.yaml") == \
        tmp_path.resolve() / "config" / "viability.yaml"


def test_the_four_kinds_of_run_get_their_labels_and_the_unresolved_their_routes():
    status = ["COMPLETED", "COMPLETED", "FAILED", "TIMEOUT"]
    lab = vb.label_runs(status, {"GPP": np.array([2.0, 0.1, np.nan, np.nan])}, RULE,
                        {"plant_C_end": np.array([50.0, 0.0, np.nan, np.nan])})
    assert lab["labels"].tolist() == ["valid", "collapsed", "unresolved", "unresolved"]
    assert lab["class"].tolist() == ["", "", "crash", "incomplete"]
    rep = vb.unresolved_report(lab, [11, 12, 13, 14])
    assert "1 crash (cases 13)" in rep and "model-evolution" in rep and "literature-review" in rep
    assert "1 incomplete (cases 14)" in rep and "restart-adapter-ensemble" in rep


def test_a_finished_run_outside_its_physical_limits_is_a_bug_never_a_collapse():
    lab = vb.label_runs(["COMPLETED", "COMPLETED"], {"GPP": np.array([-0.5, 1.0])}, RULE,
                        {"plant_C_end": np.array([0.0, 10.0])})
    assert lab["labels"].tolist() == ["unresolved", "valid"] and lab["class"][0] == "outside_limits"


def test_an_unrecognised_status_is_refused_not_guessed():
    with pytest.raises(vb.DeclarationError, match="does not know"):
        vb.label_runs(["DONE"], {"GPP": np.array([1.0])}, NONE)


def test_a_rule_on_a_scored_target_or_on_the_observations_is_refused():
    on_target = {"collapse": dict(RULE["collapse"], state="GPP")}
    assert any("scored target" in p for p in vb.check_declaration(on_target, ["GPP"]))
    on_obs = {"collapse": dict(RULE["collapse"], meaning="GPP below 10% of the observed")}
    assert any("observations" in p for p in vb.check_declaration(on_obs, ["GPP"]))
    assert vb.check_declaration(RULE, ["GPP"]) == []                                  # control


def test_a_rule_must_state_its_evidence_approval_and_minimum_count():
    bare = {"collapse": {"state": "plant_C_end", "condition": "<=", "value": 0.0}}
    probs = " ".join(vb.check_declaration(bare))
    for k in ("meaning", "evidence", "approved", "min_collapsed_runs"):
        assert f"`{k}`" in probs
    assert vb.check_declaration(NONE) == []                                          # control


def test_the_classifier_policy_none_unknown_and_fit():
    assert vb.classifier_policy(0, NONE)["policy"] == "none"
    assert vb.classifier_policy(2, RULE)["policy"] == "unknown"
    assert vb.classifier_policy(3, RULE)["policy"] == "fit"


def _data(n=60, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.uniform(0, 1, (n, 2))
    collapsed = X[:, 0] > 0.8
    Y = (1.0 + X[:, :1] + 0.1 * X[:, 1:2])
    Y[collapsed] = np.nan                                       # a collapsed run's output need not exist
    return X, Y, ~collapsed


def test_the_classifier_trains_on_valid_and_collapsed_rows_and_the_regressor_on_valid_only():
    X, Y, valid = _data()
    m = S1Surrogate(_spec(), learner="rf").fit(X, Y, viable=valid)
    assert m.viability_status_ == "fitted" and m.n_viable_train == int(valid.sum())
    p = m.viability(np.array([[0.1, 0.5], [0.95, 0.5]]))
    assert p[0] > p[1]


def test_a_case_declaring_none_fits_no_classifier():
    X, Y, valid = _data()
    m = S1Surrogate(_spec(), learner="rf").fit(X[valid], Y[valid])
    assert m.viability_status_ == "none" and np.all(m.viability(X[:3]) == 1.0)


def test_too_few_collapsed_runs_report_the_viability_as_unknown_not_as_one():
    X, Y, valid = _data()
    m = S1Surrogate(_spec(), learner="rf").fit(X, Y, viable=valid, viability_unknown=True)
    assert m.viability_status_ == "unknown" and np.isnan(m.viability(X[:3])).all()


def test_unlabelled_rows_with_a_non_finite_target_are_refused_not_taught_as_failures():
    """The old fallback labelled them not viable and taught the classifier a crash."""
    X, Y, valid = _data()
    with pytest.raises(ValueError, match="UNRESOLVED.*with no labels"):
        S1Surrogate(_spec(), learner="rf").fit(X, Y)


def test_a_row_labelled_valid_with_no_finite_target_is_refused():
    X, Y, valid = _data()
    with pytest.raises(ValueError, match="UNRESOLVED.*labelled valid and have no finite target"):
        S1Surrogate(_spec(), learner="rf").fit(X, Y, viable=np.ones(len(X), bool))


def test_the_acquisition_ranks_on_improvement_alone_when_the_viability_is_unknown():
    from tools.bayesian_optimization.acquisition import score_candidates
    from tools.bayesian_optimization.objective import Target

    class Fake:
        spec = _spec()
        target_sd_ = None

        def __init__(self, status):
            self.viability_status_ = status

        def posterior(self, X):
            return np.log(1.0 + X[:, :1]), np.full((len(X), 1), 0.3)

        def viability(self, X):
            return np.full(len(X), np.nan)

        def hull(self, X):
            return np.zeros(len(X)), np.ones(len(X), bool)

    U = np.random.default_rng(1).uniform(0, 1, (16, 2))
    ts = [Target("GPP", 1.0, 0.2)]
    sc = score_candidates(Fake("unknown"), ts, U, [0, 0], [1, 1], 2.0)
    assert np.array_equal(sc["alpha"], sc["ei"]) and np.isnan(sc["p_viable"]).all()
    assert np.isfinite(sc["p_feasible"]).all()
    with pytest.raises(RuntimeError, match="non-finite"):         # a NaN from a FITTED classifier is a bug
        score_candidates(Fake("fitted"), ts, U, [0, 0], [1, 1], 2.0)
