"""tools/setup_fingerprint.py: a case's setup inputs, hashed from its sourced config, and a check that names what changed.

visibility: public

Each test builds a throwaway ecosys case (a config, a deck folder, a binary and a run template) and runs
the tool as a subprocess. The failures come first: if a changed deck, a changed config value or a missing
fingerprint passes, every pass below is vacuous.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "setup_fingerprint.py"
sys.path.insert(0, str(ROOT / "tools"))

import setup_fingerprint as sf  # noqa: E402


def case(tmp, wt="3.00"):
    c = tmp / "use_cases" / "Ecosys_Test"
    (c / "config").mkdir(parents=True)
    rep = c / "reports" / "20261201a_Model_Setup_Of_The_Test"
    rep.mkdir(parents=True)
    deck = tmp / "deck"
    deck.mkdir(exist_ok=True)
    (deck / "runscript").write_text("1 1 5 1 1\n")
    (deck / "stkoug").write_text("62 0 2 1 %s 100.0 0.0\n" % wt)
    (tmp / "ecosys.x").write_text("binary")
    (tmp / "run.tmpl").write_text("template")
    (c / "config" / "ecosys_test_config.sh").write_text(
        'export A2MC_MODEL="ecosys"\nexport A2MC_ECOSYS_BASE_DIR="%s"\nexport A2MC_ECOSYS_RUNSCRIPT="runscript"\n'
        'export A2MC_MODEL_BINARY="%s"\nexport A2MC_MODEL_RUNTEMPLATE="%s"\nexport A2MC_MODEL_COMMIT="abc1234"\n'
        % (deck, tmp / "ecosys.x", tmp / "run.tmpl"))
    return c, rep, deck


def run(c, mode, *extra):
    r = subprocess.run([sys.executable, str(TOOL), "--case", str(c), mode] + list(extra), cwd=str(ROOT),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def test_no_fingerprint_cannot_be_checked(tmp_path):
    c, _rep, _deck = case(tmp_path)
    code, out = run(c, "--check")
    assert code == 2 and "setup_fingerprint.json" in out


def test_a_changed_deck_file_is_named(tmp_path):
    c, _rep, deck = case(tmp_path)
    assert run(c, "--write")[0] == 0
    (deck / "stkoug").write_text("62 0 2 1 0.30 100.0 0.0\n")
    code, out = run(c, "--check")
    assert code == 1 and "A2MC_ECOSYS_BASE_DIR" in out and "stkoug" in out


def test_a_changed_config_value_is_named(tmp_path):
    c, _rep, _deck = case(tmp_path)
    assert run(c, "--write")[0] == 0
    cfg = c / "config" / "ecosys_test_config.sh"
    cfg.write_text(cfg.read_text().replace('A2MC_MODEL_COMMIT="abc1234"', 'A2MC_MODEL_COMMIT="def5678"'))
    code, out = run(c, "--check")
    assert code == 1 and "A2MC_MODEL_COMMIT" in out and "def5678" in out


def test_an_unchanged_setup_passes_and_the_record_holds_every_input(tmp_path):
    c, rep, _deck = case(tmp_path)
    assert run(c, "--write")[0] == 0
    code, out = run(c, "--check")
    assert code == 0 and "unchanged" in out
    rec = json.loads((rep / "setup_fingerprint.json").read_text())
    assert set(rec["inputs"]) == {"A2MC_ECOSYS_BASE_DIR", "A2MC_ECOSYS_RUNSCRIPT", "A2MC_MODEL_BINARY",
                                  "A2MC_MODEL_RUNTEMPLATE", "A2MC_MODEL_COMMIT"}
    assert rec["inputs"]["A2MC_ECOSYS_BASE_DIR"]["kind"] == "folder"
    assert rec["inputs"]["A2MC_ECOSYS_RUNSCRIPT"]["kind"] == "value"


def test_a_part_of_a_folder_and_a_missing_path(tmp_path):
    (tmp_path / "ws" / "parameters").mkdir(parents=True)
    (tmp_path / "ws" / "parameters" / "cmt.txt").write_text("1")
    (tmp_path / "ws" / "output").mkdir()
    rec = sf.input_record("A2MC_X/parameters", str(tmp_path / "ws"))
    assert rec["kind"] == "folder" and list(rec["files"]) == ["cmt.txt"]
    assert sf.input_record("A2MC_X/nothing", str(tmp_path / "ws"))["kind"] == "missing"


def test_every_adapter_declares_its_setup_inputs():
    import importlib
    from models import registry
    for m in ("ats", "dvmdostem", "ecosim", "ecosys", "pflotran"):
        importlib.import_module("models." + m)
        assert registry.get_model(m).spec.setup_inputs, m
