"""tools/check_figure_captions.py: a figure added to a phase folder carries a caption and names its script, in git.

visibility: public

Each refusal test fails if its guard is removed: a missing caption, a caption on disk but not staged,
a folder note that does not name the figure, a figure naming no script, a stamped script not in git,
and a caption still carrying the draft marker. The pass tests show each accepted form.
"""
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from tools.check_figure_captions import index_files, judge, staged  # noqa: E402
from tools.figure_provenance import save_figure  # noqa: E402

STEM = "use_cases/Model_Case/memory/phase_results/20261023a_stem"
FIG = STEM + "/sub/R_fig.png"
CAP = STEM + "/sub/R_fig.caption.md"


def _repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for k, v in (("user.email", "t@example.org"), ("user.name", "t"), ("core.hooksPath", "/dev/null")):
        subprocess.run(["git", "-C", str(tmp_path), "config", k, v], check=True)
    return tmp_path


def _write(root, rel, data=b"x"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return rel


def _add(root, *rels):
    subprocess.run(["git", "-C", str(root), "add", *rels], check=True)


def _verdict(root):
    added, modified, captions = staged(root)
    return judge(added, modified, captions, index_files(root), root)


def _script(root, name="draw.py"):
    return _add(root, _write(root, f"{STEM}/{name}", "print('draw')\n")) or f"{STEM}/{name}"


def test_added_figure_without_caption_is_refused(tmp_path):
    root = _repo(tmp_path)
    _script(root)
    _add(root, _write(root, FIG))
    errs, _ = _verdict(root)
    assert any("no caption" in e for e in errs)


def test_caption_naming_a_staged_script_passes(tmp_path):
    root = _repo(tmp_path)
    _script(root)
    _add(root, _write(root, FIG), _write(root, CAP, "Provenance: `../draw.py`\n"))
    assert _verdict(root) == ([], [])


def test_underscore_caption_form_passes(tmp_path):
    root = _repo(tmp_path)
    _script(root)
    _add(root, _write(root, FIG), _write(root, FIG.replace(".png", "_caption.md"), "by draw.py\n"))
    assert _verdict(root)[0] == []


def test_caption_on_disk_but_not_staged_is_refused(tmp_path):
    root = _repo(tmp_path)
    _script(root)
    _write(root, CAP, "by draw.py\n")                                  # written, never staged
    _add(root, _write(root, FIG))
    errs, _ = _verdict(root)
    assert any("not staged" in e for e in errs)


def test_folder_note_naming_the_figure_passes(tmp_path):
    root = _repo(tmp_path)
    _script(root)
    _add(root, _write(root, FIG), _write(root, STEM + "/sub/NOTES.md", "R_fig.png: drawn by ../draw.py\n"))
    assert _verdict(root)[0] == []


def test_folder_note_not_naming_the_figure_is_refused(tmp_path):
    """The weakness this check replaces: any .md in the folder used to count for every figure."""
    root = _repo(tmp_path)
    _script(root)
    _add(root, _write(root, FIG), _write(root, STEM + "/sub/NOTES.md", "other_fig.png by ../draw.py\n"))
    errs, _ = _verdict(root)
    assert any("no caption" in e for e in errs)


def test_figure_whose_caption_names_no_script_in_git_is_refused(tmp_path):
    root = _repo(tmp_path)
    _write(root, f"{STEM}/draw.py", "print('draw')\n")                 # on disk, never staged
    _add(root, _write(root, FIG), _write(root, CAP, "Provenance: `../draw.py`\n"))
    errs, _ = _verdict(root)
    assert any("names no script" in e for e in errs)


def test_stamped_figure_with_its_script_in_git_passes_and_a_draft_is_refused(tmp_path):
    root = _repo(tmp_path)
    script = root / STEM / "draw.py"
    script.parent.mkdir(parents=True)
    script.write_text("print('draw')\n")
    _add(root, f"{STEM}/draw.py")
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    (root / FIG).parent.mkdir(parents=True, exist_ok=True)
    png, cap = save_figure(fig, root / FIG, script=script, root=root)
    plt.close(fig)
    assert cap is not None                                            # a draft was written
    _add(root, FIG, CAP)
    errs, _ = _verdict(root)
    assert any("caption DRAFT" in e for e in errs)                    # the marker blocks the commit
    text = (root / CAP).read_text().split("\n", 1)[1]                 # a person writes it; marker gone
    _write(root, CAP, "**The finding.** What it shows.\n" + text)
    _add(root, CAP)
    assert _verdict(root)[0] == []                                    # stamp names a script in git


def test_stamped_figure_whose_script_is_not_in_git_is_refused(tmp_path):
    root = _repo(tmp_path)
    script = root / STEM / "draw.py"
    script.parent.mkdir(parents=True)
    script.write_text("print('draw')\n")                              # never staged
    fig, ax = plt.subplots()
    (root / FIG).parent.mkdir(parents=True, exist_ok=True)
    save_figure(fig, root / FIG, script=script, root=root)
    plt.close(fig)
    _write(root, CAP, "**Finding.** Shows a line.\n")
    _add(root, FIG, CAP)
    errs, _ = _verdict(root)
    assert any("not in git" in e for e in errs)


def test_save_figure_never_overwrites_an_existing_caption(tmp_path):
    root = _repo(tmp_path)
    _write(root, CAP, "hand-written\n")
    fig, ax = plt.subplots()
    _, cap = save_figure(fig, root / FIG, script=root / STEM / "x.py", root=root)
    plt.close(fig)
    assert cap is None and (root / CAP).read_text() == "hand-written\n"


def test_modified_figure_without_caption_is_reported_not_blocked(tmp_path):
    root = _repo(tmp_path)
    _add(root, _write(root, FIG))
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "old figure"], check=True)
    _add(root, _write(root, FIG, b"redrawn"))
    errs, warns = _verdict(root)
    assert errs == [] and warns


def test_figure_outside_phase_results_is_ignored(tmp_path):
    root = _repo(tmp_path)
    _add(root, _write(root, "use_cases/Model_Case/reports/20261023a_r/fig.png"))
    assert _verdict(root) == ([], [])
