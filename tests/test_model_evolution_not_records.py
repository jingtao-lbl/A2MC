"""The model-evolution checker does not treat a folder's README or its generated MODEL_BUILDS.md page as a record.

visibility: public

Fails on the old code: a folder holding only MODEL_BUILDS.md was checked as a record and exited 2, and the ledger
check asked a ledger row for the page (a G3 warning).

Run: ~/a2mc_env/bin/python -m pytest tests/test_model_evolution_not_records.py
Author: Jing Tao with Claude on Perlmutter
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import check_model_evolution_conformance as mec  # noqa: E402
import check_model_change_ledger as mcl  # noqa: E402


def test_a_folder_of_only_non_records_has_nothing_to_check(tmp_path, monkeypatch, capsys):
    d = tmp_path / "use_cases" / "EcoSIM_template" / "memory" / "model_evolution"
    d.mkdir(parents=True)
    (d / "README.md").write_text("# folder readme\n")
    (d / "MODEL_BUILDS.md").write_text("# EcoSIM builds\n\nGenerated.\n")
    monkeypatch.setattr(sys, "argv", ["check_model_evolution_conformance.py", str(d)])
    assert mec.main() == 0
    assert "no model-evolution records to check" in capsys.readouterr().out


def test_a_real_record_beside_the_page_is_still_checked(tmp_path, monkeypatch):
    d = tmp_path / "use_cases" / "EcoSIM_Demo" / "memory" / "model_evolution"
    d.mkdir(parents=True)
    (d / "MODEL_BUILDS.md").write_text("# generated\n")
    (d / "20261128a_not_a_valid_stem.md").write_text("# a record with a bad stem\n")
    monkeypatch.setattr(sys, "argv", ["check_model_evolution_conformance.py", str(d)])
    assert mec.main() == 2


def test_the_ledger_check_does_not_ask_a_ledger_row_for_the_page(tmp_path):
    case = tmp_path / "EcoSIM_template"
    (case / "config").mkdir(parents=True)
    (case / "config" / "calibration_rounds.yaml").write_text("model_change_ledger:\n  changes: []\n")
    (case / "memory" / "model_evolution").mkdir(parents=True)
    (case / "memory" / "model_evolution" / "MODEL_BUILDS.md").write_text("# generated\n")
    (case / "memory" / "model_evolution" / "20261128a_model_evolution_r01_a_real_record.md").write_text("# r\n")
    g3 = [f.msg for f in mcl.check_case(case, tmp_path) if f.code == "G3"]
    assert len(g3) == 1 and "a_real_record" in g3[0]
