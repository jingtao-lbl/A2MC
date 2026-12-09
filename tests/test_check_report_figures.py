"""A report's figure names the script that produced it in its caption, and the report copies no script.

visibility: public

WHAT IS UNDER TEST: tools/check_report_figures.py, rewritten as the report-figure provenance check
(Decision 2 of the checker-wiring plan). Each test builds a throwaway git repository with a phase
folder (a figure, its caption, its script) and a report folder (the embedded copy, its
`figure_sources.tsv`, the report), points the tool's ROOT at it, and runs the real code:

  F1  an unmapped figure is check 20's error, skipped and counted here
  F2  the producing script resolves: from the source's stamp, else its caption; a report-native
      figure's script lives in the report folder
  F3  the **Figure N.** caption paragraph names that script, and only that paragraph counts
  F4  the report folder holds no copy of a mapped figure's script, by name or by bytes, except
      beside a graduated figure (its document is NOTES.md)

A report folder dated before the tool's `RULE_FROM` is exempt; alt text is check 16's (R7), not this tool's.

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_report_figures.py -p no:cacheprovider --basetemp=tmp/pytest_report_figures
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
STEM = "use_cases/Case/memory/phase_results/20261028a_phase6_refinement_r01_c01_x"
REPORT = "use_cases/Case/reports/20261029a_R1_Report"
PLOT = "#!/usr/bin/env python\nprint('plot')\n"


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("_crf", REPO / "tools/check_report_figures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def png(path: Path, stamp_script: str | None = None):
    from PIL import Image
    from PIL.PngImagePlugin import PngInfo
    info = PngInfo()
    if stamp_script:
        info.add_text("A2MC-Provenance", json.dumps({"script": stamp_script}))
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (4, 4)).save(path, pnginfo=info)


def write(root: Path, rel: str, text: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def repo(tmp_path, report_md: str, *, report_dir=REPORT, stamped=True, source_caption="",
         extra: dict | None = None, manifest_extra: str = "") -> Path:
    root = tmp_path / "repo"
    png(root / STEM / "fig_a.png", f"{STEM}/plot_a.py" if stamped else None)
    write(root, f"{STEM}/plot_a.py", PLOT)
    write(root, f"{STEM}/fig_a.caption.md", source_caption or "**What it shows.** x\n")
    png(root / report_dir / "fig1.png")
    write(root, f"{report_dir}/figure_sources.tsv", f"fig1.png\t{STEM}/fig_a.png\n{manifest_extra}")
    write(root, f"{report_dir}/report.md", report_md)
    for rel, text in (extra or {}).items():
        write(root, rel, text)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


def check(tool, monkeypatch, root, *args):
    monkeypatch.setattr(tool, "ROOT", root)
    monkeypatch.chdir(root)
    return tool.main(list(args) or [f"{REPORT}/report.md"])


GOOD = "# R1\n\n![](fig1.png)\n\n**Figure 1.** The fit. Produced by `plot_a.py` in the phase folder.\n"


def test_a_figure_whose_caption_cites_its_stamped_script_passes(tool, monkeypatch, tmp_path, capsys):
    assert check(tool, monkeypatch, repo(tmp_path, GOOD)) == 0, capsys.readouterr().out


def test_F3_a_caption_that_names_no_script_fails(tool, monkeypatch, tmp_path, capsys):
    md = "# R1\n\n![](fig1.png)\n\n**Figure 1.** The fit.\n"
    assert check(tool, monkeypatch, repo(tmp_path, md)) == 2
    assert "F3" in capsys.readouterr().out


def test_F3_a_caption_that_names_another_script_fails(tool, monkeypatch, tmp_path, capsys):
    md = "# R1\n\n![](fig1.png)\n\n**Figure 1.** The fit. Produced by `plot_other.py`.\n"
    assert check(tool, monkeypatch, repo(tmp_path, md)) == 2
    assert "names plot_other.py, but the figure was produced by" in capsys.readouterr().out


def test_F3_a_citation_outside_the_caption_paragraph_does_not_count(tool, monkeypatch, tmp_path, capsys):
    md = "# R1\n\nThe script `plot_a.py` draws Figure 1.\n\n![](fig1.png)\n\n**Figure 1.** The fit.\n"
    assert check(tool, monkeypatch, repo(tmp_path, md)) == 2
    assert "F3" in capsys.readouterr().out


def test_F2_the_script_resolves_from_the_source_caption_without_a_stamp(tool, monkeypatch, tmp_path):
    root = repo(tmp_path, GOOD, stamped=False, source_caption="Drawn by `plot_a.py`.\n")
    assert check(tool, monkeypatch, root) == 0


def test_F2_an_unstamped_source_whose_caption_names_no_script_fails(tool, monkeypatch, tmp_path, capsys):
    assert check(tool, monkeypatch, repo(tmp_path, GOOD, stamped=False)) == 2
    assert "F2" in capsys.readouterr().out


def test_F4_a_copy_of_the_script_in_the_report_folder_fails_by_name_or_by_bytes(tool, monkeypatch, tmp_path, capsys):
    root = repo(tmp_path, GOOD, extra={f"{REPORT}/plot_a.py": "# edited copy\n"})
    assert check(tool, monkeypatch, root) == 2 and "F4" in capsys.readouterr().out
    root = repo(tmp_path / "b", GOOD, extra={f"{REPORT}/renamed.py": PLOT})
    assert check(tool, monkeypatch, root) == 2 and "copy of its script, renamed.py" in capsys.readouterr().out


def test_a_graduated_figure_may_carry_its_script_but_its_caption_still_cites_it(tool, monkeypatch, tmp_path, capsys):
    """write-report allows one copy: the producing script beside a graduated figure (document NOTES.md)."""
    root = repo(tmp_path, "", extra={f"{REPORT}/NOTES.md": GOOD, f"{REPORT}/plot_a.py": PLOT})
    (root / REPORT / "report.md").unlink()
    assert check(tool, monkeypatch, root, f"{REPORT}/NOTES.md") == 0, capsys.readouterr().out
    bad = GOOD.replace("Produced by `plot_a.py` in the phase folder.", "x")
    root = repo(tmp_path / "b", "", extra={f"{REPORT}/NOTES.md": bad, f"{REPORT}/plot_a.py": PLOT})
    assert check(tool, monkeypatch, root, f"{REPORT}/NOTES.md") == 2 and "F3" in capsys.readouterr().out


def test_a_report_native_figure_cites_its_own_script_in_the_report_folder(tool, monkeypatch, tmp_path, capsys):
    md = GOOD + "\n![](fig2.png)\n\n**Figure 2.** A synthesis. Produced by `make_fig2.py` in this folder.\n"
    extra = {f"{REPORT}/make_fig2.py": "print(2)\n"}
    root = repo(tmp_path, md, extra=extra, manifest_extra="# report-native fig2.png\n")
    png(root / REPORT / "fig2.png")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    assert check(tool, monkeypatch, root) == 0, capsys.readouterr().out
    bad = md.replace("Produced by `make_fig2.py` in this folder.", "A synthesis.")
    root = repo(tmp_path / "b", bad, extra=extra, manifest_extra="# report-native fig2.png\n")
    png(root / REPORT / "fig2.png")
    assert check(tool, monkeypatch, root) == 2 and "F2" in capsys.readouterr().out


def test_an_unmapped_figure_is_left_to_check_20(tool, monkeypatch, tmp_path, capsys):
    md = GOOD + "\n![](fig9.png)\n\n**Figure 9.** No source declared.\n"
    assert check(tool, monkeypatch, repo(tmp_path, md)) == 0
    assert "1 unmapped figure(s) left to check 20" in capsys.readouterr().out


def test_a_report_dated_before_the_rule_is_exempt_and_counted(tool, monkeypatch, tmp_path, capsys):
    old = "use_cases/Case/reports/20261020a_Old_Report"
    md = "# R1\n\n![](fig1.png)\n\n**Figure 1.** No script named.\n"
    root = repo(tmp_path, md, report_dir=old)
    assert check(tool, monkeypatch, root, f"{old}/report.md") == 0
    assert "1 report folder(s) dated before 20261027 exempt" in capsys.readouterr().out


def test_alt_text_is_not_this_tools_rule(tool, monkeypatch, tmp_path):
    """Non-empty alt text is check 16's R7; this tool judges provenance only."""
    assert check(tool, monkeypatch, repo(tmp_path, GOOD.replace("![](", "![Figure 1](")) ) == 0


def test_an_explicit_target_with_no_report_is_not_a_pass(tool, monkeypatch, tmp_path):
    assert check(tool, monkeypatch, repo(tmp_path, GOOD), "README.md") == 2


def test_staged_mode_reads_the_report_from_the_index(tool, monkeypatch, tmp_path, capsys):
    root = repo(tmp_path, GOOD)
    (root / REPORT / "report.md").write_text(GOOD.replace("Produced by `plot_a.py` in the phase folder.", "x"))
    assert check(tool, monkeypatch, root, "--staged") == 0        # the staged copy cites it; the disk one does not
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    assert check(tool, monkeypatch, root, "--staged") == 2
