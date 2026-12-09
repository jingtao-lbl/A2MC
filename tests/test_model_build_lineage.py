"""Tests for tools/model_build_lineage.py: the per-model build page publishes only finished rounds, is derived from the index, and goes stale when it should.

visibility: public

Each guard has a case that must fail: a round under way publishes nothing, an edited page is reported
stale, a staged source change makes the page stale while an unstaged one does not, and a build label
never matches inside a longer label.

Run: ~/a2mc_env/bin/python -m pytest tests/test_model_build_lineage.py
Author: Jing Tao with Claude on Perlmutter
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import model_build_lineage as mbl  # noqa: E402

MANIFEST = "use_cases/EcoSIM_Demo/config/binary_archive_manifest.json"
STATE = "use_cases/EcoSIM_Demo/memory/workflow_state_offline_r%02d.json"
RECORD = "use_cases/EcoSIM_Demo/memory/model_evolution/20261016c_model_evolution_r01_layer_nk.md"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def make_repo(root, housekeeping=True):
    """A scratch repository with one EcoSIM case: its manifest, ledger, one record, and round 1's state."""
    (root / "use_cases/EcoSIM_template/memory/model_evolution").mkdir(parents=True)
    (root / "use_cases/EcoSIM_template/memory/model_evolution/README.md").write_text("# template\n")
    cfg = root / "use_cases/EcoSIM_Demo/config"
    cfg.mkdir(parents=True)
    (root / MANIFEST).write_text(json.dumps({"archives": [
        {"label": "fix-a_9136415c", "source": "commit 9136415c (local branch fix/a, not pushed)",
         "change": "count roots through layer NK. More text.", "runtime_switches": "off by default",
         "archived": "2026-10-16 18:39:13", "sha256": "119b2b85" + "0" * 56},
        {"label": "R4base_forkmain_0366560a", "source": "commit 0366560a", "archived": "2026-09-01"},
        {"label": "TeRaCONbase_forkmain_0366560a", "source": "", "archived": "Sat Oct 10"},
    ]}))
    (cfg / "calibration_rounds.yaml").write_text(
        "model_change_ledger:\n"
        "  round_binaries:\n"
        "    1:\n"
        "      commit: 0366560a\n"
        "      archived_build: build_archive/R4base_forkmain_0366560a/ecosim.f90.x\n"
        "      adoptions:\n"
        "      - from_cycle: 6\n"
        "        commit: 9136415c\n"
        "        archived_build: build_archive/fix-a_9136415c/ecosim.f90.x\n"
        "  changes:\n"
        "  - id: layer-nk\n"
        "    commit: 9136415c\n"
        "    title: Remove and count root mass through layer NK\n"
        "    rounds_after: [1]\n"
        "    adoption: {status: adopted, round: 1, from_cycle: 6}\n")
    (root / RECORD).parent.mkdir(parents=True)
    (root / RECORD).write_text("# The layer NK fix\n\nBuilt as 9136415c.\n")
    state(root, 1, housekeeping)
    git(root, "init", "-q")
    git(root, "add", "-A")


def state(root, rnd, housekeeping):
    d = {"calibration_round": rnd, "current_phase": "refinement"}
    if housekeeping:
        d["round_close"] = {"closed_at": "2026-10-21"}
        d["housekeeping"] = {"done_at": "2026-10-21"}
    (root / (STATE % rnd)).write_text(json.dumps(d))


def test_parse_archive_reads_only_what_the_entry_says():
    a = mbl.parse_archive({"label": "x_9136415c", "source": "commit 9136415c (local branch fix/a, not pushed)",
                           "archived": "2026-10-16 18:39"})
    assert (a["commit"], a["branch"], a["pushed"], a["archived"]) == ("9136415c", "fix/a", "no", "2026-10-16")
    b = mbl.parse_archive({"label": "R3_x_12a47976", "source": "branch exp/y @ 12a47976", "archived": "Sat Oct 10"})
    assert (b["commit"], b["branch"], b["pushed"], b["archived"], b["archived_raw"]) == (
        "12a47976", "exp/y", "", "", "Sat Oct 10")
    c = mbl.parse_archive({"label": "a2mcanchor_723379142b_parent_preFix", "source": ""})
    assert c["commit"] == "72337914"                        # from the label when the source is empty


def test_a_changes_first_round_is_rounds_after_else_its_adoption():
    assert mbl.first_round({"rounds_after": [3, 2]}) == 2
    assert mbl.first_round({"rounds_after": [], "adoption": {"round": 4}}) == 4
    assert mbl.first_round({"rounds_after": []}) is None


def test_a_label_never_matches_inside_a_longer_label():
    a = mbl.parse_archive({"label": "R4base_forkmain_0366560a", "source": "commit 0366560a"})
    assert not mbl.names_build("binds TeRaCONbase_forkmain_0366560a only", dict(a, commit=""))
    assert mbl.names_build("binds R4base_forkmain_0366560a", a)


def test_a_finished_round_publishes_its_build_its_change_and_its_record(tmp_path):
    make_repo(tmp_path)
    md, js = mbl.generate(tmp_path, "ecosim", "EcoSIM", [MANIFEST])
    d = json.loads(js)
    case = d["cases"][0]
    assert case["case"] == "EcoSIM_Demo" and case["round"] == 1 and case["build"] == "fix-a_9136415c"
    assert case["changes"][0]["adoption"] == "adopted" and case["changes"][0]["first_round"] == 1
    assert case["records"][0]["builds"] == ["fix-a_9136415c"]          # named by its commit
    nk = [a for a in d["archives"] if a["label"] == "fix-a_9136415c"][0]
    assert nk["ran_by"] == ["EcoSIM_Demo"]
    assert d["newest_published_build"]["label"] == "fix-a_9136415c"
    assert "| EcoSIM_Demo | 1 | 1 | `fix-a_9136415c` |" in md
    assert "`TeRaCONbase_forkmain_0366560a`" in md.split("run or named by no finished round")[1]


def test_a_round_under_way_publishes_nothing(tmp_path):
    """Fails if a round with no housekeeping and no later round reaches the page."""
    make_repo(tmp_path, housekeeping=False)
    d = json.loads(mbl.generate(tmp_path, "ecosim", "EcoSIM", [MANIFEST])[1])
    case = d["cases"][0]
    assert case["published_rounds"] == [] and case["round"] is None and case["build"] == ""
    assert case["records"] == [] and case["changes"] == []
    assert case["held"] == {"records": 1, "changes": 1}
    assert d["newest_published_build"] is None


def test_a_later_round_publishes_the_round_before_it(tmp_path):
    make_repo(tmp_path, housekeeping=False)
    state(tmp_path, 2, housekeeping=False)
    git(tmp_path, "add", "-A")
    case = json.loads(mbl.generate(tmp_path, "ecosim", "EcoSIM", [MANIFEST])[1])["cases"][0]
    assert case["published_rounds"] == [1] and case["round"] == 1 and case["newest_round"] == 2


def test_check_fails_on_an_edited_page_and_passes_once_regenerated(tmp_path):
    make_repo(tmp_path)
    args = (tmp_path, "ecosim", "EcoSIM", [MANIFEST])
    assert len(mbl.sync_model(*args, write=True)) == 2
    assert mbl.sync_model(*args, write=False) == []
    page = tmp_path / "use_cases/EcoSIM_template/memory/model_evolution/MODEL_BUILDS.md"
    page.write_text(page.read_text() + "a hand edit\n")
    assert mbl.sync_model(*args, write=False) == ["use_cases/EcoSIM_template/memory/model_evolution/MODEL_BUILDS.md"]
    mbl.sync_model(*args, write=True)
    assert mbl.sync_model(*args, write=False) == []


def test_only_a_staged_source_change_makes_the_page_stale(tmp_path):
    make_repo(tmp_path)
    args = (tmp_path, "ecosim", "EcoSIM", [MANIFEST])
    mbl.sync_model(*args, write=True)
    rec = tmp_path / RECORD
    rec.write_text("# A retitled record\n")
    assert mbl.sync_model(*args, write=False) == []                  # unstaged: another session's edit
    git(tmp_path, "add", str(rec))
    assert "use_cases/EcoSIM_template/memory/model_evolution/MODEL_BUILDS.md" in mbl.sync_model(*args, write=False)


def test_touches_names_the_models_sources_and_nothing_else(tmp_path):
    root = tmp_path
    m = [str(root / MANIFEST)]
    assert mbl.touches("use_cases/EcoSIM_Kougarok/config/calibration_rounds.yaml", "EcoSIM", m, root)
    assert mbl.touches("use_cases/EcoSIM_Lusignan/memory/model_evolution/x.md", "EcoSIM", m, root)
    assert mbl.touches("use_cases/EcoSIM_Lusignan/memory/workflow_state_offline_r02.json", "EcoSIM", m, root)
    assert mbl.touches("rag/milestones.json", "EcoSIM", m, root)
    assert not mbl.touches("use_cases/EcoSIM_Kougarok/config/ecosim_kougarok_config.sh", "EcoSIM", m, root)
    assert not mbl.touches("use_cases/EcoSIM_Lusignan/memory/logs/x.md", "EcoSIM", m, root)
    assert not mbl.touches("use_cases/EcoSIM-PFLOTRAN_LEO/config/calibration_rounds.yaml", "EcoSIM", m, root)
    assert not mbl.touches("use_cases/PFLOTRAN_miniLEO/config/calibration_rounds.yaml", "EcoSIM", m, root)
