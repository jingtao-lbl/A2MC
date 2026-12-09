"""The state checker's phase-skill warning respects the session's newest compaction, as the commit check does.

visibility: public

Fails on the old code: a skill last invoked before the newest compaction was treated as loaded, so the
warning stayed silent while `tools/check_skill_claims.py` would refuse the log's claim at the commit.

Run: ~/a2mc_env/bin/python -m pytest tests/test_phase_skill_after_compaction.py
Author: Jing Tao with Claude on Perlmutter
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import check_skill_claims as csc  # noqa: E402
import check_workflow_state_offline as cw  # noqa: E402


def state(tmp_path, phase="testing"):
    d = tmp_path / "use_cases" / "EcoSIM_Demo" / "memory"
    d.mkdir(parents=True)
    p = d / "workflow_state_offline_r01.json"
    p.write_text(json.dumps({"current_phase": phase, "calibration_round": 1, "converged": False}))
    return p


def test_a_skill_from_before_the_compaction_warns(tmp_path, monkeypatch):
    p = state(tmp_path)
    monkeypatch.setattr(csc, "invoked_skills", lambda: ({"phase5-testing": "20261128"}, {"phase5-testing": 100}, 500, 1))
    w = cw._check_phase_skill_invoked(p, json.loads(p.read_text()))
    assert len(w) == 1 and "BEFORE this session's newest compaction" in w[0]


def test_a_skill_reloaded_after_the_compaction_is_silent(tmp_path, monkeypatch):
    p = state(tmp_path)
    monkeypatch.setattr(csc, "invoked_skills", lambda: ({"phase5-testing": "20261128"}, {"phase5-testing": 900}, 500, 1))
    assert cw._check_phase_skill_invoked(p, json.loads(p.read_text())) == []


def test_no_compaction_means_any_invocation_counts(tmp_path, monkeypatch):
    p = state(tmp_path)
    monkeypatch.setattr(csc, "invoked_skills", lambda: ({"phase5-testing": "20261128"}, {"phase5-testing": 100}, -1, 1))
    assert cw._check_phase_skill_invoked(p, json.loads(p.read_text())) == []
