"""A model case is made only where A2MC_OUTPUT_DIR says: every adapter backend refuses without it.

visibility: public

Each test fails if its rule is removed. Without A2MC_OUTPUT_DIR, the ATS, EcoSIM and PFLOTRAN
backends' create_case stops before creating anything, and its message tells the agent to ask the
user where the model output goes and set A2MC_OUTPUT_ROOT; it never offers a phase_results stem
folder as the output location, since a stem folder holds a run's scripts and monitoring records,
not its model output (models.base.case_output_dir).
EcoSIM's local-mode submit with no cases writes no dispatcher files. Every test runs with the
working directory set to its own empty temporary folder, so a backend that still fell back to a
folder of its own would write there and fail the test, never touching the repository.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_adapter_case_output_dir_required.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

from pathlib import Path

import pytest

from models.ats.backend import ATSBackend
from models.base import case_output_dir
from models.ecosim.backend import EcoSIMBackend
from models.pflotran.backend import PFLOTRANBackend

REPO = Path(__file__).resolve().parent.parent
ATS_DECK = REPO / "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml"

# Each backend with the config keys it checks before the output location, so the refusal tested
# is the output location's and not an earlier one.
BACKENDS = {
    "ats": (ATSBackend, {"A2MC_MODEL_BINARY": "/archive/ats"}),
    "ecosim": (EcoSIMBackend, {"A2MC_MODEL_BINARY": "/archive/ecosim.f90.x",
                               "A2MC_EXEC_MODE": "hpc"}),
    "pflotran": (PFLOTRANBackend, {}),
}


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    """An empty working directory; whatever a fallback would write lands here."""
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


def _param_file(tmp_path, model):
    """A real parameter file outside the working directory, so a backend could copy it."""
    if model == "ats":
        return ATS_DECK
    inputs = tmp_path / "inputs"
    inputs.mkdir(exist_ok=True)
    p = inputs / ("pflotran.in" if model == "pflotran" else "pft_params.nc")
    p.write_text("placeholder\n")
    return p


@pytest.mark.parametrize("model", sorted(BACKENDS))
def test_without_a2mc_output_dir_create_case_refuses_and_makes_nothing(model, tmp_path, workdir):
    backend_cls, cfg = BACKENDS[model]
    param = _param_file(tmp_path, model)
    cfg = dict(cfg)
    if model == "pflotran":
        cfg["A2MC_BASE_PARAM_FILE"] = str(param)
    with pytest.raises(KeyError, match="A2MC_OUTPUT_DIR is not set"):
        backend_cls().create_case("c1", param, cfg)
    assert list(workdir.iterdir()) == []


def test_the_refusal_says_to_ask_the_user_for_the_output_root():
    with pytest.raises(KeyError) as err:
        case_output_dir({}, "c1")
    msg = str(err.value)
    assert "Ask the user" in msg and "A2MC_OUTPUT_ROOT" in msg


def test_the_refusal_never_offers_a_stem_folder_as_the_output_location():
    """A stem folder holds a run's scripts and monitoring records; model output goes under
    A2MC_OUTPUT_ROOT (PI, 2026-11-10)."""
    with pytest.raises(KeyError) as err:
        case_output_dir({}, "c1")
    msg = str(err.value)
    assert "A2MC_OUTPUT_DIR to" not in msg, "the message must not point A2MC_OUTPUT_DIR at a folder"
    assert "its model output does not" in msg


def test_an_empty_a2mc_output_dir_is_refused_like_a_missing_one():
    with pytest.raises(KeyError, match="A2MC_OUTPUT_DIR is not set"):
        case_output_dir({"A2MC_OUTPUT_DIR": ""}, "c1")


def test_with_a2mc_output_dir_the_case_is_its_subfolder_and_nothing_is_created(tmp_path):
    assert case_output_dir({"A2MC_OUTPUT_DIR": str(tmp_path / "runs")}, "c1") == tmp_path / "runs" / "c1"
    assert not (tmp_path / "runs").exists()


def test_ecosim_local_submit_of_no_cases_writes_nothing(workdir, monkeypatch):
    # Local mode runs only on a machine with no scheduler, such as a Mac; this test stands in
    # for one, since on an HPC machine local is refused before any of this is reached.
    import models.base as mb
    monkeypatch.setattr(mb, "scheduler_on_this_machine", lambda: None)
    ids = EcoSIMBackend().submit_ensemble([], {"A2MC_EXEC_MODE": "local"})
    assert ids == []
    assert list(workdir.iterdir()) == []
