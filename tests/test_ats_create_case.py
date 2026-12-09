"""Tests for ATSBackend.create_case (models/ats/backend.py): the local script and the rendered run template.

visibility: public

Each test is a way case creation must FAIL if its rule is removed: without a run template the case
gets the plain local script it always had; with one, every {{PLACEHOLDER}} of the real
`models/ats/runtemplates/hpc_standalone.sh.tmpl` is filled from the site config (Slurm header, the
build's runtime environment, srun on the staged deck); a config without an account or a wall clock,
or one still holding a template's `<PLACEHOLDER>`, is refused rather than rendered into a script
Slurm would reject.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ats_create_case.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from models.ats.backend import ATSBackend

REPO = Path(__file__).resolve().parent.parent
DECK = REPO / "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml"
TEMPLATE = REPO / "models/ats/runtemplates/hpc_standalone.sh.tmpl"


def _config(tmp_path, **kw):
    cfg = {"A2MC_OUTPUT_DIR": str(tmp_path / "runs"), "A2MC_MODEL_BINARY": "/archive/ats",
           "A2MC_MODEL_RUNTEMPLATE": str(TEMPLATE), "A2MC_HPC_ACCOUNT": "m0000",
           "A2MC_HPC_QUEUE": "regular", "A2MC_HPC_MPI_RANKS": "16", "A2MC_HPC_WALLTIME": "02:00:00",
           "A2MC_MODEL_MODULES": "source /env/perlmutter_env.sh"}
    cfg.update(kw)
    return {k: v for k, v in cfg.items() if v is not None}


def test_without_a_run_template_the_case_gets_the_local_script(tmp_path):
    cfg = _config(tmp_path, A2MC_MODEL_RUNTEMPLATE=None, A2MC_MPI_LAUNCH="mpirun -np 2")
    case = ATSBackend().create_case("c1", DECK, cfg)
    text = (case / "submit.sh").read_text()
    assert (case / "c1.xml").read_bytes() == DECK.read_bytes()
    assert "mpirun -np 2 /archive/ats c1.xml" in text and "#SBATCH" not in text


def test_the_run_template_is_rendered_from_the_site_config(tmp_path):
    case = ATSBackend().create_case("c1", DECK, _config(tmp_path))
    text = (case / "submit.sh").read_text()
    import re
    assert not re.findall(r"\{\{[A-Z_]+\}\}", text)
    for line in ("#SBATCH --account=m0000", "#SBATCH --ntasks=16", "#SBATCH --time=02:00:00",
                 "source /env/perlmutter_env.sh", "EXE=/archive/ats", f"DECK={case / 'c1.xml'}",
                 f"WORK={case}", "srun -n 16"):
        assert line in text, line
    r = subprocess.run(["bash", "-n", str(case / "submit.sh")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("missing", ["A2MC_HPC_ACCOUNT", "A2MC_HPC_WALLTIME"])
def test_a_config_without_an_account_or_wall_clock_is_refused(tmp_path, missing):
    with pytest.raises(KeyError, match="needs"):
        ATSBackend().create_case("c1", DECK, _config(tmp_path, **{missing: None}))


def test_a_template_placeholder_left_in_the_config_is_refused(tmp_path):
    with pytest.raises(ValueError, match="placeholders"):
        ATSBackend().create_case("c1", DECK, _config(tmp_path, A2MC_HPC_MPI_RANKS="<MPI_RANKS>"))


def test_the_case_is_made_under_a2mc_output_dir_as_for_every_adapter_model(tmp_path):
    """The same key EcoSIM and PFLOTRAN read; A2MC_CASE_ROOT, ATS's old one, is not read."""
    cfg = _config(tmp_path, A2MC_CASE_ROOT=str(tmp_path / "elsewhere"))
    case = ATSBackend().create_case("c1", DECK, cfg)
    assert case == tmp_path / "runs" / "c1"
    assert not (tmp_path / "elsewhere").exists()


def test_a_deck_already_at_the_staged_path_is_not_copied_onto_itself(tmp_path):
    staged = tmp_path / "runs" / "c1" / "c1.xml"
    staged.parent.mkdir(parents=True)
    staged.write_bytes(DECK.read_bytes())
    case = ATSBackend().create_case("c1", staged, _config(tmp_path))
    assert (case / "c1.xml").read_bytes() == DECK.read_bytes()


def test_the_binary_is_read_from_the_shared_name_and_the_old_name_alone_is_refused(tmp_path):
    """A2MC_MODEL_BINARY, which an ATS site config binds from A2MC_ATS_BINARY, as EcoSIM and PFLOTRAN
    bind theirs. A config still setting only the old A2MC_ATS_EXE would otherwise fall back to
    whatever `ats` is on PATH, so it is refused."""
    case = ATSBackend().create_case("c1", DECK, _config(tmp_path, A2MC_MODEL_BINARY="/archive/new/ats"))
    assert "EXE=/archive/new/ats" in (case / "submit.sh").read_text()
    with pytest.raises(KeyError, match="renamed A2MC_ATS_BINARY"):
        ATSBackend().create_case("c2", DECK, _config(tmp_path, A2MC_MODEL_BINARY=None,
                                                     A2MC_ATS_EXE="/archive/old/ats"))
    assert not (tmp_path / "runs" / "c2").exists()


def _case_with_script(tmp_path, body):
    c = tmp_path / "case1"
    c.mkdir()
    (c / "submit.sh").write_text("#!/bin/bash\n" + body)
    return c


def _recorded_scheduler(monkeypatch):
    """Replace the scheduler call with a recorder, so no test can submit a real job."""
    import models.ats.backend as ab
    calls = []

    class Done:
        stdout = "Submitted batch job 60999999\n"

    monkeypatch.setattr(ab.subprocess, "run", lambda args, **kw: calls.append(args) or Done())
    return calls


@pytest.fixture
def workstation(monkeypatch):
    """This machine has no scheduler, as a Mac does: the only place local mode may run."""
    import models.base as mb
    monkeypatch.setattr(mb, "scheduler_on_this_machine", lambda: None)


@pytest.fixture
def hpc_machine(monkeypatch):
    """This machine has a scheduler, as Perlmutter does: local mode would run on a login node."""
    import models.base as mb
    monkeypatch.setattr(mb, "scheduler_on_this_machine", lambda: "sbatch")


def _recorded_local_starts(monkeypatch):
    """Replace the local start with a recorder, so a refused submission can be shown to start nothing."""
    import models.ats.backend as ab
    started = []
    monkeypatch.setattr(ab.subprocess, "Popen", lambda args, **kw: started.append(args))
    return started


def test_local_is_refused_on_a_machine_with_a_scheduler_and_nothing_runs(
        tmp_path, monkeypatch, hpc_machine):
    """Simulations never run on a login node (PI, 2026-11-10): local is for a workstation with no
    scheduler, such as a Mac, and is refused where there is one."""
    calls, started = _recorded_scheduler(monkeypatch), _recorded_local_starts(monkeypatch)
    c = _case_with_script(tmp_path, 'touch "$(dirname "$0")/ran"\n')
    with pytest.raises(RuntimeError, match="login node") as e:
        ATSBackend().submit_ensemble([c], {"A2MC_EXEC_MODE": "local"})
    assert "A2MC_EXEC_MODE=hpc" in str(e.value), "the refusal must name the way out"
    assert calls == [] and started == []


@pytest.mark.parametrize("machine", ["workstation", "hpc_machine"])
def test_an_unset_mode_is_refused_on_any_machine_and_nothing_runs(tmp_path, monkeypatch, request,
                                                                  machine):
    """Where the cases run is the machine's fact, set in the machine config at setup. ATS used to
    run an unset mode locally, and EcoSIM to submit it; neither guesses now."""
    request.getfixturevalue(machine)
    calls, started = _recorded_scheduler(monkeypatch), _recorded_local_starts(monkeypatch)
    c = _case_with_script(tmp_path, 'touch "$(dirname "$0")/ran"\n')
    with pytest.raises(KeyError, match="A2MC_EXEC_MODE is not set"):
        ATSBackend().submit_ensemble([c], {})
    assert calls == [] and started == []


def test_hpc_mode_submits_exactly_as_the_old_submit_command_did(tmp_path, monkeypatch):
    """A rename, not a new mechanism: 'hpc' runs what A2MC_SUBMIT_CMD="sbatch" ran and returns its output."""
    calls = _recorded_scheduler(monkeypatch)
    c = _case_with_script(tmp_path, "true\n")
    assert ATSBackend().submit_ensemble([c], {"A2MC_EXEC_MODE": "hpc"}) == ["Submitted batch job 60999999"]
    assert calls == [["sbatch", str(c / "submit.sh")]]


def test_submit_runs_locally_in_local_mode_and_ignores_the_old_switch(tmp_path, monkeypatch,
                                                                     workstation):
    """'local' runs the case's script on this machine; A2MC_SUBMIT_CMD, the old name, is not read."""
    import time
    calls = _recorded_scheduler(monkeypatch)
    c = _case_with_script(tmp_path, 'touch "$(dirname "$0")/ran"\n')
    ids = ATSBackend().submit_ensemble([c], {"A2MC_EXEC_MODE": "local", "A2MC_SUBMIT_CMD": "sbatch"})
    assert calls == [] and len(ids) == 1 and ids[0].startswith("local:")
    for _ in range(100):
        if (c / "ran").exists():
            break
        time.sleep(0.1)
    assert (c / "ran").exists()


def test_an_unknown_exec_mode_is_refused(tmp_path):
    with pytest.raises(ValueError, match="A2MC_EXEC_MODE"):
        ATSBackend().submit_ensemble([_case_with_script(tmp_path, "true\n")], {"A2MC_EXEC_MODE": "slurm"})
