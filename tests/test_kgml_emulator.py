"""KGMLEmulator: (theta, drivers) -> trajectories, with branch wiring and a mass-balance hinge.

The capability being tested is the one a ROM cannot have: the emulator is conditioned on the DAILY
DRIVERS, so it can be asked about weather it never trained on. Everything else here guards a way
that conditioning could be faked or a physics term could be imposed without justification.
"""
from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch", reason="KGMLEmulator needs torch")

from models.surrogate.sequence import KGMLEmulator, load_kgml       # noqa: E402
from models.surrogate.spec import Provenance, SurrogateSpec, TargetSpec  # noqa: E402


def _case(n=60, d=120, seed=0):
    """Fluxes driven BOTH by theta and by the daily drivers, with NEE = GPP - Reco exactly.

    Built so a theta-only model cannot succeed: the driver term carries real variance.
    """
    rng = np.random.default_rng(seed)
    X = rng.uniform(0.0, 1.0, size=(n, 3))
    t = np.arange(d)
    temp = 15.0 + 10.0 * np.sin(2 * np.pi * t / 60.0) + rng.normal(0, 0.5, d)
    rad = 150.0 + 80.0 * np.sin(2 * np.pi * t / 60.0) + rng.normal(0, 5.0, d)
    M = np.column_stack([rad, temp]).astype("f4")
    years = np.repeat([2001, 2002], d // 2)

    GPP = np.empty((n, d)); RA = np.empty((n, d)); RH = np.empty((n, d))
    for i in range(n):
        a, b, c = X[i]
        GPP[i] = (0.5 + 2.0 * a) * (rad / 150.0) + 0.02 * rng.normal(size=d)
        RA[i] = (0.2 + 1.0 * b) * np.exp(0.05 * (temp - 15.0)) + 0.01 * rng.normal(size=d)
        RH[i] = (0.2 + 0.8 * c) * np.exp(0.06 * (temp - 15.0)) + 0.01 * rng.normal(size=d)
    NEE = GPP - (RA + RH)
    traj = np.stack([GPP, RA, RH, NEE], axis=1)
    names = ["GPP", "RA", "RH", "NEE"]
    spec = SurrogateSpec(
        name="syn", tier="S3", use_mode="online_inference",
        input_names=["a", "b", "c"], input_lower=(0.0,) * 3, input_upper=(1.0,) * 3,
        targets=[TargetSpec(k, observed=1.0) for k in names],
        provenance=Provenance(model="test"))
    return X, traj, M, years, spec, names


def _fit(X, traj, M, years, spec, **kw):
    kw.setdefault("mass_balance", {"GPP": 1.0, "RA": -1.0, "RH": -1.0, "NEE": -1.0})
    # the respiration terms are the denominator, as in KGML: they are bounded away from zero
    # all year while GPP is not
    kw.setdefault("mass_balance_scale", ["RA", "RH"])
    kw.setdefault("mass_balance_tol", 0.02)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     hidden=24, layers=1, dropout=0.0, epochs=12, batch_size=16,
                     chunk_days=60, random_state=0, **kw)
    return m.fit(X, None, trajectories=traj, drivers=M, verbose=False)


def test_a_declared_mass_balance_without_a_tolerance_is_REFUSED():
    """THE guard. KGML's tol_MB = 0.01 belongs to ecosys; a tolerance is a claim about how
    tightly a particular process model closes its own budget, and porting one unchecked is how a
    physics term ends up fighting the data."""
    _, _, _, years, spec, _ = _case()
    with pytest.raises(ValueError, match="without `mass_balance_tol`"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     mass_balance={"GPP": 1.0, "RA": -1.0}, mass_balance_scale=["RA"])


def test_it_predicts_a_trajectory_of_the_right_shape():
    X, traj, M, years, spec, names = _case()
    m = _fit(X, traj, M, years, spec)
    P = m.predict_trajectories(X[:5], M)
    assert P.shape == (5, len(names), M.shape[0])
    assert np.isfinite(P).all()


def test_it_RESPONDS_to_drivers_it_was_not_given_before():
    """The capability a theta-only ROM cannot have. Change the weather, the prediction must move.

    A model that ignored its driver channel would return the same series for any weather, which is
    exactly what a ROM conditioned only on theta does.
    """
    X, traj, M, years, spec, _ = _case()
    m = _fit(X, traj, M, years, spec)
    warm = M.copy(); warm[:, 1] += 6.0          # a warmer year the model never saw
    base = m.predict_trajectories(X[:8], M)
    alt = m.predict_trajectories(X[:8], warm)
    rel = np.abs(alt - base).mean() / np.abs(base).mean()
    assert rel > 0.02, (
        f"changing the drivers moved the prediction by only {rel:.4%}; the emulator is "
        f"effectively ignoring its driver channel")


def test_it_RESPONDS_to_theta():
    """The other half: two parameter vectors must not give the same answer."""
    X, traj, M, years, spec, _ = _case()
    m = _fit(X, traj, M, years, spec)
    P = m.predict_trajectories(X[:16], M)
    spread = P.std(axis=0).mean()
    assert spread > 1e-3, f"predictions barely vary across theta (spread {spread:.2e})"


def test_the_branch_wiring_changes_the_computation():
    """`branch_of` must actually route parents into the child's input, not be decorative."""
    X, traj, M, years, spec, names = _case()
    plain = _fit(X, traj, M, years, spec)
    wired = _fit(X, traj, M, years, spec, branch_of={"NEE": ["GPP", "RA", "RH"]})
    j = names.index("NEE")
    a = plain.predict_trajectories(X[:8], M)[:, j]
    b = wired.predict_trajectories(X[:8], M)[:, j]
    assert not np.allclose(a, b), "wiring NEE to its parents changed nothing"
    # and the wired net must have a wider input on that branch
    assert (wired._net.branch["NEE"].input_size
            == plain._net.branch["NEE"].input_size + 3)


def test_refusals_on_malformed_structure():
    _, _, _, years, spec, _ = _case()
    kw = dict(driver_names=["rad", "temp"], time_index=years,
              mass_balance={"GPP": 1.0}, mass_balance_scale=["GPP"], mass_balance_tol=0.01)
    with pytest.raises(ValueError, match="not a target"):
        KGMLEmulator(spec, branch_of={"Nope": ["GPP"]}, **kw)
    with pytest.raises(ValueError, match="chained branches"):
        KGMLEmulator(spec, branch_of={"NEE": ["RA"], "RA": ["GPP"]}, **kw)
    with pytest.raises(ValueError, match="not a target"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     mass_balance={"Nope": 1.0}, mass_balance_scale=["GPP"],
                     mass_balance_tol=0.01)


def test_fit_without_drivers_is_refused():
    X, traj, M, years, spec, _ = _case()
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     mass_balance={"GPP": 1.0}, mass_balance_scale=["GPP"],
                     mass_balance_tol=0.01)
    with pytest.raises(ValueError, match="needs both"):
        m.fit(X, None, trajectories=traj)


def test_round_trips_through_save_and_load(tmp_path):
    X, traj, M, years, spec, _ = _case()
    m = _fit(X, traj, M, years, spec, branch_of={"NEE": ["GPP", "RA", "RH"]})
    before = m.predict_trajectories(X[:4], M)
    m.save(tmp_path)
    again = load_kgml(tmp_path, spec)
    assert np.allclose(again.predict_trajectories(X[:4], M), before, atol=1e-5), (
        "a reloaded emulator predicts differently than the one that was saved")
    assert again.branch_of == {"NEE": ["GPP", "RA", "RH"]}


def test_it_round_trips_through_the_GENERIC_loader_with_its_provenance_checked(tmp_path):
    """`tiers.load` is the loader every consumer calls. It must reach this class by the name in
    `tier.json` rather than by the tier, because the spec declares S3 and the S3 branch expects a
    different file. Through it the artifact's own spec is read and a stated provenance is compared,
    neither of which `load_kgml` does when called directly.
    """
    from models.surrogate.tiers import load
    X, traj, M, years, spec, _ = _case()
    m = _fit(X, traj, M, years, spec)
    m.save(tmp_path / "art")
    back = load(tmp_path / "art", strict=False)
    assert isinstance(back, KGMLEmulator)
    assert np.array_equal(m.predict_trajectories(X[:4], M), back.predict_trajectories(X[:4], M))
    assert np.array_equal(m.predict_batch(X[:4], M).values, back.predict_batch(X[:4], M).values)
    with pytest.raises(ValueError, match="provenance mismatch"):
        load(tmp_path / "art", expect=Provenance(model="another_model"))


def test_a_mass_balance_without_a_SCALE_is_refused():
    """The denominator of a relative hinge must be a declared choice.

    Measured on EcoSIM_Lusignan R1b: using |GPP| as the scale gives a p99 relative residual of
    74748 against 0.91 for |RA + RH|, because GPP reaches exactly zero in winter while respiration
    floors at 0.0015. KGML divides by the respiration terms for that reason, and the reason is
    stated nowhere in the paper or the library.
    """
    _, _, _, years, spec, _ = _case()
    with pytest.raises(ValueError, match="without `mass_balance_scale`"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     mass_balance={"GPP": 1.0, "RA": -1.0}, mass_balance_tol=0.01)


# ---------------------------------------------------------------------------
# The loss terms that target WITHIN-CASE structure.
#
# The data loss is MSE on Y standardised per target over cases AND time, so its denominator is
# dominated by between-case spread: a prediction at roughly each case's own level already scores
# well while its shape in time is free. `anomaly_weight` removes each window's own mean before the
# MSE, and `diff_weight` scores the step-to-step change. Both default to 0.0, so an existing fit is
# unchanged.
# ---------------------------------------------------------------------------

def test_the_new_terms_default_OFF_and_leave_the_fit_bit_identical():
    """The switch-off case must reproduce the old behaviour exactly, or nothing below is comparable."""
    X, traj, M, years, spec, _ = _case()
    a = _fit(X, traj, M, years, spec)
    b = _fit(X, traj, M, years, spec, anomaly_weight=0.0, diff_weight=0.0)
    pa = a.predict_trajectories(X[:4], M)
    pb = b.predict_trajectories(X[:4], M)
    assert np.array_equal(pa, pb)


@pytest.mark.parametrize("kw", [{"anomaly_weight": 1.0}, {"diff_weight": 1.0}])
def test_each_term_actually_changes_the_fit(kw):
    """A weight that is stored but never reaches the objective is a setting that does nothing."""
    X, traj, M, years, spec, _ = _case()
    base = _fit(X, traj, M, years, spec)
    tuned = _fit(X, traj, M, years, spec, **kw)
    assert not np.allclose(base.predict_trajectories(X[:4], M),
                           tuned.predict_trajectories(X[:4], M))


def test_the_anomaly_term_is_BLIND_to_a_per_case_level_shift():
    """The property that makes it the right term, asserted on the arithmetic rather than a fit.

    Shifting a whole window by a constant leaves its shape untouched. Plain MSE sees the shift;
    the mean-removed term does not. That difference is the entire point.
    """
    from torch import nn
    yb = torch.tensor([[[0.0], [1.0], [2.0], [1.0]]])          # (B=1, T=4, L=1)
    shifted = yb + 7.0
    mse = nn.MSELoss()
    assert float(mse(shifted, yb)) == pytest.approx(49.0)
    anom = mse(shifted - shifted.mean(dim=1, keepdim=True), yb - yb.mean(dim=1, keepdim=True))
    assert float(anom) == pytest.approx(0.0, abs=1e-12)


def test_the_diff_term_PUNISHES_a_flat_prediction_at_the_right_mean():
    """The failure mode both emulators showed: right level, wrong dynamics.

    A flat line at the window mean is what a level-dominated objective is happy with. The
    difference term is not: the truth moves at every step and the prediction moves at none.
    """
    from torch import nn
    yb = torch.tensor([[[0.0], [2.0], [0.0], [2.0]]])
    flat = torch.full_like(yb, float(yb.mean()))
    mse = nn.MSELoss()
    d_true, d_pred = yb[:, 1:] - yb[:, :-1], flat[:, 1:] - flat[:, :-1]
    assert float(mse(d_pred, d_true)) == pytest.approx(4.0)     # every step missed
    assert float(mse(flat - flat.mean(dim=1, keepdim=True),
                     yb - yb.mean(dim=1, keepdim=True))) == pytest.approx(1.0)


def test_the_VALIDATION_loss_carries_the_same_terms_as_the_training_loss():
    """The checkpoint must be chosen on the objective the fit is minimising, not on part of it.

    `_nn.fit_torch` states this in its docstring and enforces it structurally by passing ONE
    `batch_loss` to both sides. `KGMLEmulator` runs its own loop, so until 2026-09-22 its
    validation loss was a bare MSE while its training loss carried the anomaly, difference and
    mass-balance terms: every fit chose its weights on level-only error whatever objective it was
    trained against, the 20260916a ablation included.

    `val` is the objective, `val_data` the plain MSE kept beside it. With a non-zero anomaly weight
    the two must differ, and `val` must be the larger, because the extra term is non-negative.
    """
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    m = _fit(X, traj, M, years, spec, **_nomb(anomaly_weight=1.0))
    assert m.history, "no epochs recorded"
    for h in m.history:
        assert "val" in h and "val_data" in h
        assert h["val"] >= h["val_data"] - 1e-9, h
    assert any(h["val"] > h["val_data"] + 1e-9 for h in m.history), \
        "the anomaly term never reached the validation loss"


def test_with_NO_extra_terms_the_two_validation_numbers_AGREE():
    """The other half: a plain fit must not have its recorded loss shifted by this change.

    Without it the fix could have been written to add a term unconditionally, which would make
    every historical `val` incomparable with a new one rather than only the ones that asked for a
    shaped objective.
    """
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    m = _fit(X, traj, M, years, spec, **_nomb())
    for h in m.history:
        assert h["val"] == pytest.approx(h["val_data"], rel=1e-9, abs=1e-12), h


def test_the_weights_round_trip_through_save_and_load(tmp_path):
    """A reloaded artifact must record the objective it was trained against."""
    X, traj, M, years, spec, _ = _case()
    m = _fit(X, traj, M, years, spec, anomaly_weight=0.5, diff_weight=0.25)
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.anomaly_weight == 0.5 and back.diff_weight == 0.25
    assert np.array_equal(m.predict_trajectories(X[:4], M),
                          back.predict_trajectories(X[:4], M))


def test_an_artifact_saved_BEFORE_these_terms_existed_still_loads(tmp_path):
    """Old bundles carry no such keys; they must default rather than refuse."""
    X, traj, M, years, spec, _ = _case()
    m = _fit(X, traj, M, years, spec)
    m.save(tmp_path / "art")
    blob = torch.load(tmp_path / "art" / "kgml.pt", weights_only=False, map_location="cpu")
    blob["cfg"].pop("anomaly_weight"); blob["cfg"].pop("diff_weight")
    torch.save(blob, tmp_path / "art" / "kgml.pt")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.anomaly_weight == 0.0 and back.diff_weight == 0.0


# ---------------------------------------------------------------------------
# The transformer encoder.
#
# Selected by cell="transformer", with the same trunk-plus-branches shape as the recurrent cells.
# The one property that is not shared: a recurrent cell is causal by construction, and an attention
# encoder is not unless it is masked.
# ---------------------------------------------------------------------------

def test_a_transformer_fit_runs_and_predicts_the_right_shape():
    X, traj, M, years, spec, names = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="transformer")
    assert m.predict_trajectories(X[:3], M).shape == (3, len(names), 60)


def test_the_ATTENTION_IS_CAUSAL_so_a_step_cannot_see_its_future():
    """THE property that decides whether the artifact is an emulator or a smoother.

    Two driver records identical up to step k and different after it must produce identical
    predictions at every step up to k. An unmasked encoder fails this, and the failure is invisible
    in any accuracy metric computed on a whole window -- it simply scores better.
    """
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="transformer")
    k = 30
    M2 = M.copy()
    M2[k:] = M2[k:] * 3.0 + 50.0                      # a large, obvious change, future-only
    a = m.predict_trajectories(X[:2], M)
    b = m.predict_trajectories(X[:2], M2)
    assert np.allclose(a[:, :, :k], b[:, :, :k], atol=1e-5), "a step saw its own future"
    assert not np.allclose(a[:, :, k:], b[:, :, k:]), "the change had no effect at all; test is inert"


def test_an_unmasked_encoder_WOULD_fail_that_test():
    """The negative control: without the mask, information flows backwards in time.

    Asserted on the encoder in isolation, so the guarantee is pinned to the mask rather than to
    whatever the fitted weights happen to do.
    """
    from torch import nn
    T, D = 12, 4
    enc = nn.TransformerEncoder(
        nn.TransformerEncoderLayer(D, 2, dim_feedforward=8, dropout=0.0,
                                   batch_first=True, norm_first=True),
        1, enable_nested_tensor=False).eval()
    x = torch.randn(1, T, D)
    # A perturbation that varies ACROSS FEATURES. A uniform shift is removed by the first
    # LayerNorm, which makes the control inert while still looking like a large change.
    x2 = x.clone(); x2[:, T // 2:] = x2[:, T // 2:] * 3.0 + torch.tensor([5.0, -3.0, 2.0, -4.0])
    causal = torch.triu(torch.ones(T, T, dtype=torch.bool), diagonal=1)
    with torch.no_grad():
        free_a, free_b = enc(x), enc(x2)
        mask_a, mask_b = enc(x, mask=causal), enc(x2, mask=causal)
    assert not torch.allclose(free_a[:, :T // 2], free_b[:, :T // 2], atol=1e-6)
    assert torch.allclose(mask_a[:, :T // 2], mask_b[:, :T // 2], atol=1e-6)


def test_a_hidden_size_not_divisible_by_nhead_is_REFUSED_at_construction():
    """Caught when the object is built, not with a torch shape error part-way through a fit."""
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    with pytest.raises(ValueError, match="divisible by nhead"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     cell="transformer", hidden=30, nhead=4)


def test_the_nhead_refusal_covers_the_GRAPH_layer_too_not_only_the_transformer():
    """`nhead` has two consumers and the guard covered one of them until 2026-09-22.

    A recurrent cell plus a spatial_graph reaches `nn.MultiheadAttention(hidden, nhead)` just as a
    transformer does, so an indivisible pair used to construct cleanly and die part-way through the
    first fit on torch's own bare `AssertionError: embed_dim must be divisible by num_heads`.
    """
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    with pytest.raises(ValueError, match="divisible by nhead"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     cell="gru", hidden=30, nhead=4, spatial_graph=[("GPP", "RA")])


def test_a_recurrent_cell_with_NO_graph_ignores_nhead_entirely():
    """The other half of the contract: nothing consumes nhead, so no pair is refused.

    Without this, the fix above could have been written as an unconditional divisibility rule,
    which would refuse a perfectly good plain GRU for a parameter it never reads.
    """
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     cell="gru", hidden=30, nhead=4)
    assert m.hidden == 30 and m.nhead == 4 and not m.spatial_graph


def test_an_unknown_cell_is_REFUSED_and_the_message_names_the_cells():
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    with pytest.raises(ValueError, match="transformer' or 'tcn'"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, cell="mamba")


def test_the_transformer_round_trips_through_save_and_load(tmp_path):
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="transformer")
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.cell == "transformer" and back.nhead == m.nhead
    assert np.array_equal(m.predict_trajectories(X[:3], M),
                          back.predict_trajectories(X[:3], M))


# ---------------------------------------------------------------------------
# Temporal convolutions. Causal by LEFT padding; a convolution padded on both sides reads the steps
# after the one it predicts, which is the same leak an unmasked attention encoder has.
# ---------------------------------------------------------------------------

def test_a_tcn_fit_runs_and_predicts_the_right_shape():
    X, traj, M, years, spec, names = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="tcn")
    assert m.predict_trajectories(X[:3], M).shape == (3, len(names), 60)


def test_the_TCN_IS_CAUSAL_so_a_step_cannot_see_its_future():
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="tcn")
    k = 30
    M2 = M.copy()
    M2[k:] = M2[k:] * 3.0 + 50.0
    a = m.predict_trajectories(X[:2], M)
    b = m.predict_trajectories(X[:2], M2)
    assert np.array_equal(a[:, :, :k], b[:, :, :k]), "a step saw its own future"
    assert not np.allclose(a[:, :, k:], b[:, :, k:]), "the change had no effect at all; test is inert"


def test_a_convolution_padded_on_BOTH_sides_WOULD_fail_that_test():
    """The negative control: centred padding lets step t read t+1."""
    conv = torch.nn.Conv1d(2, 2, 3, padding=1)
    x = torch.randn(1, 2, 20)
    y = x.clone()
    y[:, :, 10:] = y[:, :, 10:] * 3.0 + 5.0
    with torch.no_grad():
        assert not torch.allclose(conv(x)[:, :, :10], conv(y)[:, :, :10], atol=1e-6)


def test_the_TCN_memory_ends_at_its_RECEPTIVE_FIELD():
    """Unlike a recurrent cell, nothing older than the receptive field can reach a prediction."""
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="tcn")
    rf = m._net.trunk.receptive_field + m._net.branch["GPP"].receptive_field - 1
    early = M.copy()
    early[0] = early[0] * 3.0 + 50.0
    a = m.predict_trajectories(X[:2], M)
    b = m.predict_trajectories(X[:2], early)
    assert not np.allclose(a[:, :, 0], b[:, :, 0]), "the change had no effect at all; test is inert"
    assert np.array_equal(a[:, :, rf:], b[:, :, rf:]), "a step saw further back than the receptive field"


def test_a_tcn_kernel_below_two_is_REFUSED():
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    with pytest.raises(ValueError, match="tcn_kernel"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, cell="tcn", tcn_kernel=1)


def test_the_tcn_round_trips_through_save_and_load(tmp_path):
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, cell="tcn", tcn_kernel=4)
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.cell == "tcn" and back.tcn_kernel == 4
    assert np.array_equal(m.predict_trajectories(X[:3], M),
                          back.predict_trajectories(X[:3], M))


# ---------------------------------------------------------------------------
# Graph attention over the target axis.
#
# For a case whose targets are the same quantity at several locations, the declared graph says
# which locations may inform which. Off unless a graph is given.
# ---------------------------------------------------------------------------

def _nomb(**kw):
    """The fixture wires a mass balance by default; a spatial case here declares none."""
    kw.update(mass_balance=None, mass_balance_scale=None, mass_balance_tol=None)
    return kw


def test_no_graph_declared_leaves_the_network_unchanged():
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    a = _fit(X, traj, M, years, spec)
    assert a._net.graph is None
    b = _fit(X, traj, M, years, spec, spatial_graph=[])
    assert np.array_equal(a.predict_trajectories(X[:3], M), b.predict_trajectories(X[:3], M))


def test_the_ADJACENCY_IS_RESPECTED_so_an_unconnected_target_cannot_inform_another():
    """THE property of a declared graph: a target draws on its neighbours and on nothing else.

    Asserted on the layer, driven with a perturbation in one target's row, because at inference
    every target sees the same theta and drivers -- there is no per-target input to vary.
    """
    X, traj, M, years, spec, names = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, **_nomb(spatial_graph=[("GPP", "RA")]))
    layer = m._net.graph.eval()
    dev = next(layer.parameters()).device          # the fit may have run on a GPU
    L, H = len(names), m.hidden
    base = torch.zeros(1, 1, L, H, device=dev)
    bumped = base.clone()
    bumped[0, 0, names.index("GPP")] = 1.0                 # perturb GPP's representation only
    with torch.no_grad():
        a, b = layer(base), layer(bumped)
    moved = {n: not torch.allclose(a[0, 0, i], b[0, 0, i], atol=1e-6) for i, n in enumerate(names)}
    assert moved["RA"], "RA is connected to GPP and did not see it"
    assert not moved["RH"] and not moved["NEE"], "an unconnected target saw GPP"


def test_an_edge_naming_an_unknown_target_is_REFUSED():
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    with pytest.raises(ValueError, match="do not exist"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     spatial_graph=[("GPP", "Nope")])


def test_a_graph_COMBINED_with_hierarchical_branches_is_REFUSED():
    """Not silently one-or-the-other: a wired branch consumes parent PREDICTIONS, produced after
    the graph layer would have mixed the representations they come from."""
    X, traj, M, years, spec, _ = _case(n=10, d=30)
    with pytest.raises(ValueError, match="cannot be combined"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     spatial_graph=[("GPP", "RA")], branch_of={"NEE": ["GPP"]})


def test_the_graph_round_trips_through_save_and_load(tmp_path):
    X, traj, M, years, spec, _ = _case(n=20, d=60)
    m = _fit(X, traj, M, years, spec, **_nomb(spatial_graph=[("GPP", "RA")]))
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.spatial_graph == [("GPP", "RA")]
    assert np.array_equal(m.predict_trajectories(X[:3], M),
                          back.predict_trajectories(X[:3], M))


# -----------------------------------------------------------------------------
# A fit that was STOPPED is not a fit that converged
# -----------------------------------------------------------------------------

def test_a_fit_whose_BEST_EPOCH_IS_THE_LAST_says_so():
    """The budget, not the data, ended it -- and until 2026-09-22 nothing said so.

    Measured across every fit this class had produced: the miniLEO baseline's best epoch was 29 of
    29, the Lusignan KGML fit's 39 of 39, both loss-ablation arms' 28 of 29. On that evidence
    `20260916g` recorded "both had converged ... so it was not capacity and not under-training" and
    moved the investigation to the objective. A validation curve that never turns up has not
    converged; it was cut off. `_nn.fit_torch` warns for exactly this and this class's own loop did
    not.
    """
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    with pytest.warns(RuntimeWarning, match="budget ended this fit"):
        m = _fit(X, traj, M, years, spec, **_nomb())
    assert m.fit_info_["best_epoch"] == m.epochs - 1
    assert m.fit_info_["stopped_by_patience"] is False
    assert m.fit_info_["epochs_run"] == m.epochs


def test_PATIENCE_stops_the_fit_and_the_record_says_which_rule_ended_it():
    """The other half: with patience set, a fit that stops early must not read as a budget cut.

    A diverging learning rate makes validation worsen immediately, so patience is what ends this
    fit. Without the distinction, "best epoch is not the last" would be the only signal and it
    cannot tell a converged fit from one killed by patience.
    """
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years,
                     hidden=8, layers=1, dropout=0.0, epochs=30, batch_size=16,
                     chunk_days=30, random_state=0, lr=5.0, patience=1,
                     mass_balance=None, mass_balance_scale=None, mass_balance_tol=None)
    m.fit(X, None, trajectories=traj, drivers=M, verbose=False)
    assert m.fit_info_["stopped_by_patience"] is True
    assert m.fit_info_["epochs_run"] < 30, m.fit_info_
    assert m.fit_info_["best_epoch"] < m.fit_info_["epochs_run"] - 1 or m.fit_info_["epochs_run"] == 2


def test_the_stopping_rule_ROUND_TRIPS_so_a_reload_reproduces_the_fit(tmp_path):
    """`patience` changes which weights an artifact holds, so it belongs in the saved config."""
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    with pytest.warns(RuntimeWarning):
        m = _fit(X, traj, M, years, spec, **_nomb(patience=50))
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False, check_env=False)
    assert back.patience == 50


# ---------------------------------------------------------------------------
# Windows, condition hold-out, and the stopping record on disk.
#
# The record is cut into `chunk_days` windows and the network steps once per window. A short final
# window used to get a whole optimiser step and an equal share of the checkpoint criterion; the
# checkpoint could only be selected on held-out CASES over the training steps; and the stopping
# record was lost on reload. Account: memory/dev_logs_adapterkit/20261027f_*.md, findings C1, C2, C4.
# ---------------------------------------------------------------------------

def _bare(spec, **kw):
    kw.setdefault("chunk_days", 365)
    return KGMLEmulator(spec, driver_names=["rad", "temp"], hidden=8, layers=1, dropout=0.0,
                        epochs=2, batch_size=16, random_state=0, **_nomb(**kw))


def test_a_short_remainder_is_MERGED_into_the_window_before_it():
    _, _, _, _, spec, _ = _case(n=4, d=30)
    m = _bare(spec)
    w = m._chunks(4018)                       # 11 years of daily steps, 3 left over
    assert len(w) == 11 and w[-1] == (3650, 4018)
    assert all(b - a >= 365 for a, b in w)


def test_the_LEGACY_rule_keeps_the_old_windows_for_old_artifacts():
    _, _, _, _, spec, _ = _case(n=4, d=30)
    w = _bare(spec, chunk_rule="legacy")._chunks(4018)
    assert len(w) == 12 and w[-1] == (4015, 4018)


def test_a_long_remainder_stays_its_own_window():
    _, _, _, _, spec, _ = _case(n=4, d=30)
    w = _bare(spec)._chunks(365 + 200)
    assert w == [(0, 365), (365, 565)]


def test_held_out_steps_split_the_windows_and_none_STRADDLES_a_gap():
    _, _, _, _, spec, _ = _case(n=4, d=30)
    m = _bare(spec, chunk_days=100)
    val = np.zeros(1000, bool)
    val[400:600] = True
    tr, va = m._split_windows(1000, val)
    covered_tr = np.zeros(1000, bool)
    for a, b in tr:
        covered_tr[a:b] = True
    covered_va = np.zeros(1000, bool)
    for a, b in va:
        covered_va[a:b] = True
    assert np.array_equal(covered_tr, ~val), "training windows cover exactly the kept steps"
    assert np.array_equal(covered_va, val), "validation windows cover exactly the held-out steps"
    assert not any(a < 400 < b or a < 600 < b for a, b in tr + va)


def test_val_steps_must_be_a_mask_that_holds_out_some_and_keeps_some():
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    m = _bare(spec, chunk_days=10)
    for bad in (np.ones(30, bool), np.zeros(30, bool), np.ones(29, bool), np.arange(30)):
        with pytest.raises(ValueError, match="val_steps"):
            m.fit(X, None, trajectories=traj, drivers=M, verbose=False, val_steps=bad)


def test_a_condition_holdout_fit_records_what_it_selected_on_and_it_survives_reload(tmp_path):
    X, traj, M, years, spec, _ = _case(n=12, d=60)
    val = np.zeros(60, bool)
    val[40:] = True
    m = _bare(spec, chunk_days=20)
    m.fit(X, None, trajectories=traj, drivers=M, verbose=False, val_steps=val, val_fraction=0.0)
    fi = m.fit_info_
    assert fi["selected_on"] == "held-out steps"
    assert fi["n_val_steps"] == 20 and fi["n_train_steps"] == 40 and fi["n_val_cases"] == 12
    m.save(tmp_path / "art")
    assert (tmp_path / "art" / "fit_info.json").is_file()
    back = load_kgml(tmp_path / "art", spec, strict=False, check_env=False)
    assert back.fit_info_["selected_on"] == "held-out steps"
    assert back.chunk_rule == "merge_short_remainder"
    assert np.array_equal(m.predict_trajectories(X[:3], M), back.predict_trajectories(X[:3], M))


def test_the_default_still_selects_on_held_out_CASES():
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    m = _bare(spec, chunk_days=10)
    m.fit(X, None, trajectories=traj, drivers=M, verbose=False)
    assert m.fit_info_["selected_on"] == "held-out cases over the training steps"


def test_an_artifact_saved_BEFORE_the_rule_reloads_with_the_LEGACY_windows(tmp_path):
    X, traj, M, years, spec, _ = _case(n=12, d=30)
    m = _bare(spec, chunk_days=10)
    m.fit(X, None, trajectories=traj, drivers=M, verbose=False)
    m.save(tmp_path / "art")
    blob = torch.load(tmp_path / "art" / "kgml.pt", weights_only=False, map_location="cpu")
    blob["cfg"].pop("chunk_rule")
    blob.pop("fit_info")
    torch.save(blob, tmp_path / "art" / "kgml.pt")
    back = load_kgml(tmp_path / "art", spec, strict=False, check_env=False)
    assert back.chunk_rule == "legacy" and back.fit_info_ == {}


# ---------------------------------------------------------------------------
# A carried state: a stock that builds or drains over the whole record, which a window that
# restarts from a fresh hidden state cannot see unless an input carries it.
# ---------------------------------------------------------------------------

def _drift_case(n=48, d=480, seed=1):
    """A stock S that drains at a theta-dependent rate over the WHOLE record, and a flux R = S * f(T).

    The weather repeats every 60 days, the window length used below, so a window's position in the
    record cannot be read from its drivers: only the stock tells the network how far the drain has
    gone. That is the shape of the level drift a soil carbon stock produced on a real ensemble.
    """
    rng = np.random.default_rng(seed)
    X = rng.uniform(0.0, 1.0, size=(n, 3))
    t = np.arange(d)
    temp = 15.0 + 8.0 * np.sin(2 * np.pi * t / 60.0)
    rad = 150.0 + 60.0 * np.sin(2 * np.pi * t / 60.0)
    M = np.column_stack([rad, temp]).astype("f4")
    years = np.repeat(np.arange(2001, 2001 + d // 60), 60)
    S = np.stack([(1.0 + a) * np.exp(-(0.5 + 1.5 * b) * t / d) for a, b, _ in X])
    R = S * np.exp(0.05 * (temp - 15.0)) + 0.005 * rng.normal(size=(n, d))
    traj = np.stack([R, S], axis=1)
    names = ["R", "SOC"]
    spec = SurrogateSpec(
        name="drift", tier="S3", use_mode="online_inference",
        input_names=["a", "b", "c"], input_lower=(0.0,) * 3, input_upper=(1.0,) * 3,
        targets=[TargetSpec(k, observed=1.0) for k in names],
        provenance=Provenance(model="test"))
    return X, traj, M, years, spec


def _fit_drift(X, traj, M, years, spec, **kw):
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=24, layers=1,
                     dropout=0.0, epochs=40, batch_size=16, chunk_days=60, random_state=0, **kw)
    return m.fit(X, None, trajectories=traj, drivers=M, verbose=False)


def _rmse_R(P, traj):
    return float(np.sqrt(np.mean((P[:, 0] - traj[:, 0]) ** 2)))


def test_a_CARRIED_STATE_lets_a_resetting_window_see_a_drift_it_otherwise_cannot():
    """The mechanism, with its negative control. Without the carried stock the network cannot know
    how far the drain has gone in a window; with it, it can, both when the stock is supplied from the
    truth (the diagnostic) and when the emulator carries its own prediction forward (the product)."""
    X, traj, M, years, spec = _drift_case()
    plain = _fit_drift(X, traj, M, years, spec)
    carry = _fit_drift(X, traj, M, years, spec, carry_states=["SOC"])
    e_plain = _rmse_R(plain.predict_trajectories(X, M), traj)
    e_truth = _rmse_R(carry.predict_trajectories(X, M, carry_truth=traj[:, [1]]), traj)
    e_roll = _rmse_R(carry.predict_trajectories(X, M, carry_init=traj[:, [1], 0]), traj)
    assert e_truth < 0.5 * e_plain, (e_truth, e_plain)
    assert e_roll < 0.7 * e_plain, (
        f"carrying its own predicted stock forward did not help: rollout {e_roll:.4f} against "
        f"{e_plain:.4f} with no carried state (and {e_truth:.4f} with the true stock)")


def test_the_rollout_actually_USES_its_starting_state():
    """A carried input the network ignored would pass the test above only by luck. Start the
    rollout from a wrong stock and the prediction must move."""
    X, traj, M, years, spec = _drift_case()
    m = _fit_drift(X, traj, M, years, spec, carry_states=["SOC"])
    right = m.predict_trajectories(X[:8], M, carry_init=traj[:8, [1], 0])
    wrong = m.predict_trajectories(X[:8], M, carry_init=0.5 * traj[:8, [1], 0])
    assert np.abs(right - wrong).mean() > 0.05 * np.abs(right).mean()


def test_a_carried_state_needs_EXACTLY_ONE_source_and_must_be_a_target():
    X, traj, M, years, spec = _drift_case(n=8, d=120)
    with pytest.raises(ValueError, match="not a target"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, carry_states=["LAI"])
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=8, layers=1,
                     epochs=1, batch_size=8, chunk_days=60, carry_states=["SOC"])
    m.fit(X, None, trajectories=traj, drivers=M, verbose=False)
    with pytest.raises(ValueError, match="exactly one"):
        m.predict_trajectories(X, M)                                      # neither
    with pytest.raises(ValueError, match="exactly one"):
        m.predict_trajectories(X, M, carry_init=traj[:, [1], 0], carry_truth=traj[:, [1]])
    plain = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=8, layers=1,
                         epochs=1, batch_size=8, chunk_days=60)
    plain.fit(X, None, trajectories=traj, drivers=M, verbose=False)
    with pytest.raises(ValueError, match="carries no state"):
        plain.predict_trajectories(X, M, carry_init=traj[:, [1], 0])


def test_a_carried_state_round_trips_through_save_and_load(tmp_path):
    X, traj, M, years, spec = _drift_case(n=8, d=120)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=8, layers=1,
                     epochs=2, batch_size=8, chunk_days=60, carry_states=["SOC"])
    m.fit(X, None, trajectories=traj, drivers=M, verbose=False)
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.carry_states == ["SOC"] and m.fit_info_["carry_states"] == ["SOC"]
    c0 = traj[:4, [1], 0]
    assert np.allclose(back.predict_trajectories(X[:4], M, carry_init=c0),
                       m.predict_trajectories(X[:4], M, carry_init=c0), atol=1e-5)


# ---------------------------------------------------------------------------
# Interior test periods: steps excluded from the fit entirely.
# ---------------------------------------------------------------------------

def _excl_fit(X, traj, M, years, spec, excl, val):
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=12, layers=1,
                     dropout=0.0, epochs=3, batch_size=16, chunk_days=30, random_state=0)
    return m.fit(X, None, trajectories=traj, drivers=M, val_steps=val, val_fraction=0.0,
                 exclude_steps=excl, verbose=False)


def test_EXCLUDED_steps_never_reach_the_fit():
    """The negative control that matters: replace the excluded steps' targets with values a fit
    would chase, and the fitted model must not change at all. If excluded steps reached a loss, a
    scaler or a window, the two fits would differ."""
    X, traj, M, years, spec, _ = _case(n=24, d=120)
    excl = np.zeros(120, bool); excl[40:60] = True             # an interior test period
    val = np.zeros(120, bool); val[90:110] = True               # selection elsewhere
    garbage = traj.copy(); garbage[:, :, excl] = 1.0e3
    a = _excl_fit(X, traj, M, years, spec, excl, val).predict_trajectories(X[:4], M)
    b = _excl_fit(X, garbage, M, years, spec, excl, val).predict_trajectories(X[:4], M)
    assert np.array_equal(a, b), "changing only the excluded steps' targets changed the fit"
    # and the control: changing a TRAINING step's targets must change it, or the test proves nothing
    moved = traj.copy(); moved[:, :, 10:20] += 5.0
    c = _excl_fit(X, moved, M, years, spec, excl, val).predict_trajectories(X[:4], M)
    assert not np.array_equal(a, c)


def test_no_window_spans_an_excluded_step_and_the_record_says_so():
    X, traj, M, years, spec, _ = _case(n=12, d=120)
    excl = np.zeros(120, bool); excl[40:60] = True
    val = np.zeros(120, bool); val[90:110] = True
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, chunk_days=30)
    tr, va = m._split_windows(120, val, excl)
    for s, e in tr + va:
        assert not excl[s:e].any(), f"window {s}-{e} spans excluded steps"
    assert all(val[s:e].all() for s, e in va) and not any(val[s:e].any() for s, e in tr)
    fit = _excl_fit(X, traj, M, years, spec, excl, val)
    assert fit.fit_info_["n_excluded_steps"] == 20 and fit.fit_info_["n_val_steps"] == 20
    assert fit.fit_info_["n_train_steps"] == 80


def test_a_step_cannot_be_both_selected_on_and_excluded():
    X, traj, M, years, spec, _ = _case(n=8, d=120)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, chunk_days=30, epochs=1)
    both = np.zeros(120, bool); both[40:60] = True
    with pytest.raises(ValueError, match="both held out"):
        m.fit(X, None, trajectories=traj, drivers=M, val_steps=both, val_fraction=0.0,
              exclude_steps=both, verbose=False)
    with pytest.raises(ValueError, match="no step is left"):
        m.fit(X, None, trajectories=traj, drivers=M, exclude_steps=np.ones(120, bool), verbose=False)


# ---------------------------------------------------------------------------
# Several driver records, one per forcing an ensemble ran under (`driver_index`). The same
# parameters run under a repeated dry year and under the observed record are two cases with two
# driver series; one shared record would hand every case the wrong weather but one.
# ---------------------------------------------------------------------------

def _two_record_case(n=48, d=120, seed=3):
    """Half the cases ran under the base record, half under a record 6 degrees warmer; each case's
    targets come from the record it ran under."""
    X, _, M, years, spec, names = _case(n=n, d=d, seed=seed)
    warm = M.copy(); warm[:, 1] += 6.0
    recs = np.stack([M, warm])
    g = np.arange(n) % 2
    rng = np.random.default_rng(seed + 1)
    traj = np.empty((n, 4, d))
    for i in range(n):
        a, b, c = X[i]
        rad, temp = recs[g[i], :, 0], recs[g[i], :, 1]
        gpp = (0.5 + 2.0 * a) * (rad / 150.0) + 0.02 * rng.normal(size=d)
        ra = (0.2 + 1.0 * b) * np.exp(0.05 * (temp - 15.0)) + 0.01 * rng.normal(size=d)
        rh = (0.2 + 0.8 * c) * np.exp(0.06 * (temp - 15.0)) + 0.01 * rng.normal(size=d)
        traj[i] = np.stack([gpp, ra, rh, gpp - ra - rh])
    return X, traj, recs, g, years, spec


def _rec_fit(X, traj, drivers, years, spec, driver_index=None):
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=24, layers=1,
                     dropout=0.0, epochs=30, batch_size=16, chunk_days=60, random_state=0)
    return m.fit(X, None, trajectories=traj, drivers=drivers, driver_index=driver_index,
                 verbose=False)


def test_one_record_given_as_a_STACK_OF_ONE_reproduces_the_shared_fit_bit_for_bit():
    """The default path must be untouched: a single record, passed either way, is the same fit."""
    X, traj, M, years, spec, _ = _case()
    a = _fit(X, traj, M, years, spec)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=24, layers=1,
                     dropout=0.0, epochs=12, batch_size=16, chunk_days=60, random_state=0,
                     mass_balance={"GPP": 1.0, "RA": -1.0, "RH": -1.0, "NEE": -1.0},
                     mass_balance_scale=["RA", "RH"], mass_balance_tol=0.02)
    b = m.fit(X, None, trajectories=traj, drivers=M[None], driver_index=np.zeros(len(X), int),
              verbose=False)
    pa = a.predict_trajectories(X[:6], M)
    pb = b.predict_trajectories(X[:6], M[None], driver_index=np.zeros(6, int))
    assert np.array_equal(pa, pb)
    assert np.array_equal(pa, b.predict_trajectories(X[:6], M))


def test_each_case_is_given_ITS_OWN_record_and_the_fit_uses_it():
    """With each case's own weather the warm cases are learnable; handed the base record for every
    case (the shared-record behaviour) they are not, because nothing else says they ran warm."""
    X, traj, recs, g, years, spec = _two_record_case()
    own = _rec_fit(X, traj, recs, years, spec, driver_index=g)
    shared = _rec_fit(X, traj, recs[0], years, spec)
    warm = g == 1
    e_own = np.mean((own.predict_trajectories(X[warm], recs, driver_index=g[warm]) - traj[warm]) ** 2)
    e_shared = np.mean((shared.predict_trajectories(X[warm], recs[0]) - traj[warm]) ** 2)
    # half the shared-record error: a margin the under-trained difference cannot reach by chance
    assert e_own < 0.5 * e_shared, (e_own, e_shared)
    # and the prediction follows the record it is given, case by case
    p0 = own.predict_trajectories(X[:4], recs, driver_index=np.zeros(4, int))
    p1 = own.predict_trajectories(X[:4], recs, driver_index=np.ones(4, int))
    assert not np.allclose(p0, p1)


def test_a_record_no_case_ran_under_does_not_reach_the_scaler():
    """The driver scaler is fitted on the records the training cases ran under; an unused record,
    however extreme, changes nothing."""
    X, traj, recs, g, years, spec = _two_record_case(n=24)
    a = _rec_fit(X, traj, recs, years, spec, driver_index=g)
    extra = np.concatenate([recs, (recs[:1] * 0 + 1e4)])
    b = _rec_fit(X, traj, extra, years, spec, driver_index=g)
    assert np.array_equal(a._mmu, b._mmu) and np.array_equal(a._msd, b._msd)
    assert np.array_equal(a.predict_trajectories(X[:4], recs, driver_index=g[:4]),
                          b.predict_trajectories(X[:4], extra, driver_index=g[:4]))


def test_malformed_driver_records_are_REFUSED():
    X, traj, recs, g, years, spec = _two_record_case(n=8)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, epochs=1)
    with pytest.raises(ValueError, match="pass driver_index"):
        m.fit(X, None, trajectories=traj, drivers=recs, verbose=False)
    with pytest.raises(ValueError, match="one shared record"):
        m.fit(X, None, trajectories=traj, drivers=recs[0], driver_index=g, verbose=False)
    with pytest.raises(ValueError, match="must lie in"):
        m.fit(X, None, trajectories=traj, drivers=recs, driver_index=g + 1, verbose=False)
    with pytest.raises(ValueError, match="integers"):
        m.fit(X, None, trajectories=traj, drivers=recs, driver_index=g[:4], verbose=False)


# ---------------------------------------------------------------------------
# Input history: each window first reads the inputs that precede it.
# ---------------------------------------------------------------------------

def _lag_case(n=48, d=300, lag=15, seed=5):
    """A flux that is a theta-scaled mean of the last `lag` days of a random driver. The driver has
    no season, so a window that starts from a fresh state cannot tell what the days before it held."""
    rng = np.random.default_rng(seed)
    X = rng.uniform(0.0, 1.0, size=(n, 3))
    u = rng.normal(size=d)
    M = np.column_stack([u, rng.normal(size=d)]).astype("f4")
    ma = np.array([u[max(0, t - lag + 1):t + 1].mean() for t in range(d)])
    R = np.stack([(0.5 + a) * ma + 0.3 * b for a, b, _ in X])
    traj = np.stack([R, 0.5 * R], axis=1)
    years = np.repeat(np.arange(2001, 2001 + d // 30), 30)
    spec = SurrogateSpec(
        name="lag", tier="S3", use_mode="online_inference",
        input_names=["a", "b", "c"], input_lower=(0.0,) * 3, input_upper=(1.0,) * 3,
        targets=[TargetSpec(k, observed=1.0) for k in ("R", "S")],
        provenance=Provenance(model="test"))
    return X, traj, M, years, spec


def _lag_fit(X, traj, M, years, spec, epochs=40, **kw):
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=24, layers=1,
                     dropout=0.0, epochs=epochs, batch_size=16, chunk_days=30, random_state=0, **kw)
    return m.fit(X, None, trajectories=traj, drivers=M, verbose=False)



def test_an_INPUT_HISTORY_lets_a_window_see_the_days_before_it():
    """The mechanism, with its control. Without a history the first days of every window are
    guesses; with one, they are as predictable as the rest of the window."""
    X, traj, M, years, spec = _lag_case()
    plain = _lag_fit(X, traj, M, years, spec)
    warm = _lag_fit(X, traj, M, years, spec, warmup_days=30)
    first = np.zeros(M.shape[0], bool)
    for s in range(30, M.shape[0], 30):                  # every window but the record's first
        first[s:s + 10] = True
    e_plain = np.mean((plain.predict_trajectories(X, M)[:, 0, first] - traj[:, 0, first]) ** 2)
    e_warm = np.mean((warm.predict_trajectories(X, M)[:, 0, first] - traj[:, 0, first]) ** 2)
    assert e_warm < 0.5 * e_plain, (e_warm, e_plain)
    assert warm.fit_info_["warmup_days"] == 30 and plain.fit_info_["warmup_days"] == 0


def test_a_prediction_READS_its_history_and_returns_only_the_window():
    """Change only the inputs just before a window: with a history the window's prediction moves,
    without one it cannot."""
    X, traj, M, years, spec = _lag_case(n=16, d=120)
    warm = _lag_fit(X, traj, M, years, spec, epochs=3, warmup_days=30)
    plain = _lag_fit(X, traj, M, years, spec, epochs=3)
    M2 = M.copy(); M2[55:60] += 5.0                      # the five days before the window at 60
    for m, moves in ((warm, True), (plain, False)):
        a, b = m.predict_trajectories(X[:4], M), m.predict_trajectories(X[:4], M2)
        assert a.shape == (4, 2, 120)
        assert (not np.array_equal(a[:, :, 60:90], b[:, :, 60:90])) is moves
        assert np.array_equal(a[:, :, :55], b[:, :, :55])


def test_the_history_stops_at_a_step_it_may_not_read():
    _, _, _, years, spec = _lag_case(n=4, d=60)
    m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, chunk_days=30,
                     warmup_days=30)
    ok = np.ones(200, bool); ok[40:50] = False
    assert m._history_start(100, ok) == 70               # a full history
    assert m._history_start(60, ok) == 50                # stops after the unreadable steps
    assert m._history_start(50, ok) == 50                # none: the step before is unreadable
    assert m._history_start(10, ok) == 0                 # the record's start


def test_an_EXCLUDED_steps_inputs_never_reach_the_fit_even_as_history():
    """The excluded period is where a final test lives. Its drivers, made absurd, must change
    nothing, though every window after it would read them if the history were not stopped."""
    X, traj, M, years, spec = _lag_case(n=24, d=120)
    excl = np.zeros(120, bool); excl[40:60] = True
    val = np.zeros(120, bool); val[90:110] = True

    def fit(drivers):
        m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=12, layers=1,
                         dropout=0.0, epochs=3, batch_size=16, chunk_days=30, random_state=0,
                         warmup_days=30)
        return m.fit(X, None, trajectories=traj, drivers=drivers, val_steps=val, val_fraction=0.0,
                     exclude_steps=excl, verbose=False)
    garbage = M.copy(); garbage[excl] = 1.0e3
    a, b = fit(M), fit(garbage)
    assert a.history == b.history
    assert np.array_equal(a.predict_trajectories(X[:4], M), b.predict_trajectories(X[:4], M))
    moved = M.copy(); moved[20:30] += 5.0                # the control: a training step's drivers
    assert fit(moved).history != a.history


def test_the_TRAINING_loss_never_reads_a_selection_steps_inputs():
    """Selection windows may read history, as a prediction does; training windows may not. The
    training losses do not depend on the selection steps at all, so they must be unchanged."""
    X, traj, M, years, spec = _lag_case(n=24, d=120)
    val = np.zeros(120, bool); val[60:90] = True

    def fit(drivers):
        m = KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, hidden=12, layers=1,
                         dropout=0.0, epochs=3, batch_size=16, chunk_days=30, random_state=0,
                         warmup_days=30)
        return m.fit(X, None, trajectories=traj, drivers=drivers, val_steps=val, val_fraction=0.0,
                     verbose=False)
    garbage = M.copy(); garbage[val] += 5.0
    a, b = fit(M), fit(garbage)
    assert [h["train"] for h in a.history] == [h["train"] for h in b.history]
    assert [h["val"] for h in a.history] != [h["val"] for h in b.history]


def test_a_bad_history_length_and_a_history_with_a_carried_state_are_REFUSED():
    X, traj, M, years, spec = _drift_case(n=8, d=120)
    for bad in (-1, 2.5, True):
        with pytest.raises(ValueError, match="non-negative integer"):
            KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, warmup_days=bad)
    with pytest.raises(ValueError, match="one or the other"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, warmup_days=30,
                     carry_states=["SOC"])


def test_an_input_history_round_trips_through_save_and_load(tmp_path):
    X, traj, M, years, spec = _lag_case(n=8, d=120)
    m = _lag_fit(X, traj, M, years, spec, epochs=2, warmup_days=30)
    m.save(tmp_path / "art")
    back = load_kgml(tmp_path / "art", spec, strict=False)
    assert back.warmup_days == 30 and back.fit_info_["warmup_days"] == 30
    assert np.allclose(back.predict_trajectories(X[:4], M), m.predict_trajectories(X[:4], M),
                       atol=1e-5)


def test_a_NONFINITE_training_step_is_skipped_when_asked_and_fatal_otherwise(monkeypatch):
    """One infinite loss at the third training step. Without the option it reaches Adam and every
    weight becomes NaN, so the fit stops on its validation loss; with it the step is skipped,
    counted, and the fitted model predicts finite values."""
    X, traj, M, years, spec = _lag_case(n=16, d=120)
    build = KGMLEmulator._build

    def poisoned(self, n_in):
        net = build(self, n_in)
        forward, calls = net.forward, {"n": 0}

        def poisoned_forward(x):
            out = forward(x)
            if net.training:
                calls["n"] += 1
                if calls["n"] == 3:
                    return out * float("inf")
            return out
        net.forward = poisoned_forward
        return net
    monkeypatch.setattr(KGMLEmulator, "_build", poisoned)
    with pytest.raises(FloatingPointError, match="skip_nonfinite_steps"):
        _lag_fit(X, traj, M, years, spec, epochs=2)
    m = _lag_fit(X, traj, M, years, spec, epochs=2, skip_nonfinite_steps=True)
    assert m.fit_info_["nonfinite_steps_skipped"] == 1 and m.fit_info_["skip_nonfinite_steps"]
    assert np.isfinite(m.predict_trajectories(X[:4], M)).all()
    assert all(np.isfinite(h["train"]) for h in m.history)


def test_skipping_nonfinite_steps_changes_nothing_when_every_step_is_finite():
    X, traj, M, years, spec = _lag_case(n=16, d=120)
    a = _lag_fit(X, traj, M, years, spec, epochs=2)
    b = _lag_fit(X, traj, M, years, spec, epochs=2, skip_nonfinite_steps=True)
    assert a.history == b.history and b.fit_info_["nonfinite_steps_skipped"] == 0
    assert np.array_equal(a.predict_trajectories(X[:4], M), b.predict_trajectories(X[:4], M))


_ORIGINAL_BUILD = KGMLEmulator._build      # captured at import, so repeated wrapping never nests


def _count_or_poison(monkeypatch, after=None):
    """Wrap the network so training forward passes are counted, and, with `after`, every one past
    that count returns an infinite loss. Each call wraps the ORIGINAL builder with a fresh count."""
    build, seen = _ORIGINAL_BUILD, {"n": 0}

    def wrapped(self, n_in):
        net = build(self, n_in)
        forward = net.forward

        def fwd(x):
            out = forward(x)
            if net.training:
                seen["n"] += 1
                if after is not None and seen["n"] > after:
                    return out * float("inf")
            return out
        net.forward = fwd
        return net
    monkeypatch.setattr(KGMLEmulator, "_build", wrapped)
    return seen


def test_a_checkpoint_kept_from_before_skipped_steps_is_a_RECOVERED_fit(monkeypatch):
    X, traj, M, years, spec = _lag_case(n=16, d=120)
    seen = _count_or_poison(monkeypatch)
    clean = _lag_fit(X, traj, M, years, spec, epochs=1, skip_nonfinite_steps=True)
    per_epoch = seen["n"]
    assert clean.fit_info_["recovered_fit"] is False                       # control: nothing skipped
    _count_or_poison(monkeypatch, after=per_epoch)                          # epoch 0 clean, then all poisoned
    m = _lag_fit(X, traj, M, years, spec, epochs=3, skip_nonfinite_steps=True)
    assert m.fit_info_["nonfinite_steps_skipped_by_epoch"] == [0, per_epoch, per_epoch]
    assert m.fit_info_["best_epoch"] == 0 and m.fit_info_["recovered_fit"] is True


def test_too_many_skipped_steps_STOP_the_fit(monkeypatch):
    X, traj, M, years, spec = _lag_case(n=16, d=120)
    seen = _count_or_poison(monkeypatch)
    _lag_fit(X, traj, M, years, spec, epochs=1, skip_nonfinite_steps=True)
    per_epoch = seen["n"]
    _count_or_poison(monkeypatch, after=per_epoch)
    with pytest.raises(FloatingPointError, match="max_nonfinite_fraction"):
        _lag_fit(X, traj, M, years, spec, epochs=3, skip_nonfinite_steps=True, max_nonfinite_fraction=0.4)
    _count_or_poison(monkeypatch, after=per_epoch)                          # a fresh count for this fit
    m = _lag_fit(X, traj, M, years, spec, epochs=3, skip_nonfinite_steps=True, max_nonfinite_fraction=0.9)
    assert m.fit_info_["max_nonfinite_fraction"] == 0.9                     # control: under the limit it runs


def test_max_nonfinite_fraction_needs_skipping_and_a_fraction_strictly_between_0_and_1():
    X, traj, M, years, spec = _lag_case(n=8, d=120)
    with pytest.raises(ValueError, match="needs skip_nonfinite_steps"):
        KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, max_nonfinite_fraction=0.5)
    for bad in (0.0, 1.0, 1.5):
        with pytest.raises(ValueError, match=r"\(0, 1\)"):
            KGMLEmulator(spec, driver_names=["rad", "temp"], time_index=years, skip_nonfinite_steps=True,
                         max_nonfinite_fraction=bad)


def test_the_saved_artifact_DECLARES_its_blind_windows(tmp_path):
    import json
    from models.surrogate.sequence import cut_windows
    X, traj, M, years, spec = _lag_case(n=8, d=120)
    m = _lag_fit(X, traj, M, years, spec, epochs=1, warmup_days=30)
    m.save(tmp_path / "art")
    tier = json.loads((tmp_path / "art" / "tier.json").read_text())
    assert tier["class"] == "KGMLEmulator" and tier["starts_windows_blind"] is True
    lay = tier["window_layout"]
    assert lay["warmup_days"] == 30 and lay["chunk_days"] == m.chunk_days and lay["chunk_rule"] == m.chunk_rule
    assert cut_windows(0, 120, lay["chunk_days"], lay["chunk_rule"]) == m._chunks(120)   # one derivation
