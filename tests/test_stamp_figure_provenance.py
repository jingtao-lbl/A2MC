# visibility: public
"""tools/stamp_figure_provenance.py: a reworded comment keeps a figure current, a changed computation
makes it stale. Dev log 20261009zh_Check_Spinup_Equilibrium_And_Figure_Provenance.
"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "stamp_figure_provenance.py"


def run(*args):
    r = subprocess.run([sys.executable, str(TOOL)] + [str(a) for a in args], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True)
    return r.returncode, r.stdout


def _folder(tmp_path):
    d = tmp_path / "20261009a_phase3_x"
    d.mkdir()
    (d / "plot_gpp.py").write_text("import numpy as np\n# scale\nx = np.arange(3) * 2\n")
    (d / "gpp.png").write_bytes(b"png")
    (d / "gpp.md").write_text("# GPP\n\nWhat it shows.\n")
    return d


def test_stamp_then_a_comment_change_is_current_and_a_code_change_is_stale(tmp_path):
    d = _folder(tmp_path)
    rc, out = run("stamp", d / "gpp.png")
    assert rc == 0 and "**Script version:** plot_gpp.py code" in (d / "gpp.md").read_text(), out
    assert run("check", d)[0] == 0
    (d / "plot_gpp.py").write_text("import numpy as np\n# multiply by two, the unit change\nx = np.arange(3) * 2\n")
    assert run("check", d)[0] == 0                                     # comment only
    (d / "plot_gpp.py").write_text("import numpy as np\nx = np.arange(3) * 3\n")
    rc, out = run("check", d)
    assert rc == 1 and "STALE" in out and "plot_gpp.py now computes something else" in out, out


SYSTEM_PYTHON = Path("/usr/bin/python3")


@pytest.mark.skipif(not SYSTEM_PYTHON.is_file(), reason="no system python3 to compare with")
def test_the_fingerprint_is_the_same_under_the_system_python(tmp_path):
    """A stamp written under one interpreter is checked under another: the hooks run the system
    python3, a plotting script a2mc_env's. Token type numbers differ between versions; names do not."""
    for name, src in (("plot_x.py", "import numpy as np\n# note\nx = np.arange(3) * 2  # scale\nprint(f'{x}')\n"),
                      # the walrus operator: 3.6 tokenizes it as ':' then '=', 3.8 and later as one ':='
                      ("plot_w.py", "import re\nnames = [m.group(1) for l in ['a 1'] if (m := re.match(r'(\\w+)', l))]\n")):
        script = tmp_path / name
        script.write_text(src)
        code = ("import sys; sys.path.insert(0, %r); from stamp_figure_provenance import code_fingerprint; "
                "print(code_fingerprint(open(%r).read()))" % (str(REPO / "tools"), str(script)))
        prints = [subprocess.run([py, "-c", code], stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
                  for py in (sys.executable, str(SYSTEM_PYTHON))]
        assert prints[0] and prints[0] == prints[1], (name, prints)


def test_the_walrus_merge_leaves_other_colons_alone():
    """Only a ':' directly followed by '=' is joined: a slice, a dict, an annotation keep their tokens,
    so a script without the walrus operator hashes as it did before the merge existed."""
    sys.path.insert(0, str(REPO / "tools"))
    from stamp_figure_provenance import code_fingerprint
    assert code_fingerprint("a = b[1:2]\nd = {1: 2}\nx: int = 3\n") != code_fingerprint("a = b[1:=2]\n")
    assert code_fingerprint("x: int = 3\n") != code_fingerprint("x := 3\n")


def test_restamping_replaces_the_line(tmp_path):
    d = _folder(tmp_path)
    run("stamp", d / "gpp.png")
    run("stamp", d / "gpp.png")
    assert (d / "gpp.md").read_text().count("**Script version:**") == 1


def test_a_missing_script_and_an_ambiguous_folder(tmp_path):
    d = _folder(tmp_path)
    run("stamp", d / "gpp.png")
    (d / "plot_gpp.py").unlink()
    rc, out = run("check", d / "gpp.png")
    assert rc == 1 and "is gone" in out, out
    (d / "a.py").write_text("x = 1\n")
    (d / "b.py").write_text("x = 2\n")
    rc, out = run("stamp", d / "gpp.png")
    assert rc == 1 and "several .py files" in out, out
    assert run("stamp", d / "gpp.png", "--script", "a.py")[0] == 0


def _repo(tmp_path):
    """A folder git sees as a repository, a shared script under tools/ and a stem folder with a figure."""
    root = tmp_path / "repo"
    stem = root / "use_cases" / "X_Case" / "memory" / "phase_results" / "20261204a_phase2_x"
    stem.mkdir(parents=True)
    (root / "tools").mkdir()
    (root / "tools" / "plot_shared.py").write_text("x = 2 * 3\n")
    (stem / "fig.png").write_bytes(b"png")
    (stem / "fig.md").write_text("# fig\n\nWhat it shows.\n")
    return root, stem


def test_a_shared_script_is_stamped_by_its_repository_path_and_checked(tmp_path):
    root, stem = _repo(tmp_path)
    (root / ".git").mkdir()
    rc, out = run("stamp", stem / "fig.png", "--script", root / "tools" / "plot_shared.py")
    assert rc == 0 and "**Script version:** tools/plot_shared.py code" in (stem / "fig.md").read_text(), out
    assert run("check", stem)[0] == 0, "a stamp naming a script outside the folder resolves from the root"
    (root / "tools" / "plot_shared.py").write_text("x = 2 * 4\n")
    rc, out = run("check", stem)
    assert rc == 1 and "STALE" in out, out


def _git(root, *args):
    import os
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.org",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.org")
    subprocess.run(["git", "-C", str(root)] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                   check=True, env=env)


def test_repair_names_the_file_whose_committed_version_drew_the_figure(tmp_path):
    sys.path.insert(0, str(REPO / "tools"))
    from stamp_figure_provenance import code_fingerprint
    root, stem = _repo(tmp_path)
    _git(root, "init", "-q")
    _git(root, "add", "tools/plot_shared.py")
    _git(root, "commit", "-q", "-m", "first")
    drawn = code_fingerprint("x = 2 * 3\n")
    (root / "tools" / "plot_shared.py").write_text("x = 2 * 5\n")   # the computation changed after drawing
    _git(root, "commit", "-q", "-am", "second")
    bare = "# fig\n\nWhat it shows.\n\n**Script version:** plot_shared.py code %s (2026-12-01)\n" % drawn
    (stem / "fig.md").write_text(bare)
    rc, out = run("check", stem)
    assert rc == 1 and "is gone" in out, out
    rc, out = run("repair", stem)
    assert rc == 0 and "would fix" in out and (stem / "fig.md").read_text() == bare, out
    rc, out = run("repair", stem, "--write")
    text = (stem / "fig.md").read_text()
    assert rc == 0 and "**Script version:** tools/plot_shared.py code %s (2026-12-01)" % drawn in text, out
    rc, out = run("check", stem)
    assert rc == 1 and "STALE" in out, "the repaired stamp now says the figure predates the script: %s" % out


def test_repair_leaves_a_stamp_no_file_matches(tmp_path):
    root, stem = _repo(tmp_path)
    _git(root, "init", "-q")
    _git(root, "add", "tools/plot_shared.py")
    _git(root, "commit", "-q", "-m", "first")
    bare = "# fig\n\n**Script version:** plot_shared.py code 000000000000 (2026-12-01)\n"
    (stem / "fig.md").write_text(bare)
    rc, out = run("repair", stem, "--write")
    assert rc == 1 and "no tracked file" in out and (stem / "fig.md").read_text() == bare, out


def test_repair_prefers_the_copy_in_the_captions_own_case(tmp_path):
    sys.path.insert(0, str(REPO / "tools"))
    from stamp_figure_provenance import code_fingerprint
    root, stem = _repo(tmp_path)
    for case in ("X_Case", "Y_Case"):
        (root / "use_cases" / case / "scripts").mkdir(parents=True)
        (root / "use_cases" / case / "scripts" / "plot_shared.py").write_text("x = 2 * 3\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "copies")
    (stem / "fig.md").write_text("**Script version:** plot_shared.py code %s (2026-12-01)\n"
                                 % code_fingerprint("x = 2 * 3\n"))
    rc, out = run("repair", stem, "--write")
    assert rc == 0 and "use_cases/X_Case/scripts/plot_shared.py code" in (stem / "fig.md").read_text(), out
