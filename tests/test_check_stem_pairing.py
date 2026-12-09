"""`tools/check_stem_pairing.py` and the pre-commit checks 38 and 39 that wire Wave 3's gates.

visibility: public

WHAT IS UNDER TEST (checker-wiring WAVE 3, memory/dev_logs_adapterkit/20261027g_*):

  classify   which `phase_results/<stem>/` folders are HELD to the stem invariant: a phase folder of
             any age, or any dated folder from PAIR_ALL_DATED_FROM on; an older non-phase folder is
             legacy and only warns (PI, 2026-10-27)
  --staged   what pre-commit check 38 runs. It reads the git INDEX of the repository it is run in:
             files staged under a held folder with no tracked or staged record is an ERROR, and so is
             removing a held folder's record while the folder stays; a held orphan the commit does
             not touch, in a case it touches, is a WARNING
  disk mode  `--all` / `--site`, unchanged for phase folders, widened for the rest
  checks 38 and 39, cut from the hook and run as written: 38 refuses, 39 prints and proceeds

Each test builds its own git repository under tmp_path and runs the REAL checker inside it, so the
index the checker reads is the one the test staged. Every rule has a case that must FAIL beside the
one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_stem_pairing.py -p no:cacheprovider --basetemp=tmp/pytest_stem
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools" / "check_stem_pairing.py"
HOOK = REPO / ".githooks" / "pre-commit"
sys.path.insert(0, str(REPO / "tools"))
import check_stem_pairing as SP  # noqa: E402

CASE = "use_cases/C/memory"
PHASE = "20260901a_phase3_diagnosis_r01_c00_x"       # a phase folder, older than the rule
NEW = "20261027b_topic_after_the_rule"                # a non-phase folder from the rule's date on
OLD = "20261020a_topic_before_the_rule"               # a non-phase folder from before it


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    git(r, "config", "user.email", "t@example.org")
    git(r, "config", "user.name", "t")
    (r / "README.md").write_text("x\n")
    git(r, "add", "README.md")
    git(r, "commit", "-qm", "init")
    return r


def put(root, rel, text="x\n"):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return rel


def stage(root, *rels):
    git(root, "add", *rels)


def commit(root, *rels):
    stage(root, *rels)
    git(root, "commit", "-qm", "c")


def staged(root):
    r = subprocess.run([sys.executable, str(TOOL), "--staged"], cwd=root, capture_output=True, text=True)
    return r.returncode, r.stdout


# ------------------------------------------------------------------------------------ classify

@pytest.mark.parametrize("name,kind", [
    (PHASE, "phase"), ("20200101a_phase0_design_r01_x", "phase"),
    (NEW, "new"), (SP.PAIR_ALL_DATED_FROM + "a_x", "new"),
    (OLD, "legacy"), ("not_dated", None), ("README.md", None),
])
def test_classify(name, kind):
    assert SP.classify(name) == kind


# ------------------------------------------------------------------------------------ --staged

def test_a_staged_phase_folder_with_no_log_is_refused(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"))
    rc, out = staged(repo)
    assert rc == 2 and "ERROR" in out and PHASE in out, out


def test_the_log_staged_in_the_same_commit_satisfies_it(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"), put(repo, f"{CASE}/logs/{PHASE}.md"))
    assert staged(repo)[0] == 0


def test_a_log_already_tracked_satisfies_it_but_warns_that_it_did_not_change(repo):
    """The pairing holds (no error), and the stale-record rule warns: the folder moved, its log did not."""
    commit(repo, put(repo, f"{CASE}/logs/{PHASE}.md"))
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"))
    rc, out = staged(repo)
    assert rc == 1 and "ERROR" not in out, out
    assert "the folder changed and its record did not" in out and "fig.png" in out and PHASE in out, out


def test_a_folder_change_staged_with_its_log_does_not_warn(repo):
    commit(repo, put(repo, f"{CASE}/logs/{PHASE}.md"), put(repo, f"{CASE}/phase_results/{PHASE}/a.csv"))
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/a.csv", "y\n"), put(repo, f"{CASE}/logs/{PHASE}.md", "y\n"))
    rc, out = staged(repo)
    assert rc == 0 and "record did not" not in out, out


def test_a_tracked_model_evolution_record_counts_as_the_record_for_the_stale_rule(repo):
    commit(repo, put(repo, f"{CASE}/model_evolution/{NEW}.md"))
    stage(repo, put(repo, f"{CASE}/phase_results/{NEW}/fig.png"), put(repo, f"{CASE}/model_evolution/{NEW}.md", "y\n"))
    rc, out = staged(repo)
    assert rc == 0 and "record did not" not in out, out


def test_the_stale_record_warning_names_at_most_three_files(repo):
    commit(repo, put(repo, f"{CASE}/logs/{PHASE}.md"))
    stage(repo, *[put(repo, f"{CASE}/phase_results/{PHASE}/f{i}.csv") for i in range(5)])
    rc, out = staged(repo)
    assert rc == 1 and "5 file(s) staged" in out and ", ..." in out, out


def test_check_38_prints_the_stale_record_warning_and_proceeds(repo):
    commit(repo, put(repo, f"{CASE}/logs/{PHASE}.md"))
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/run_tracking/SUBMISSIONS.md"))
    r = _run_block(38, repo)
    assert "__END__" in r.stdout and "record did not" in r.stderr and "SUBMISSIONS.md" in r.stderr, r.stderr


def test_a_model_evolution_record_satisfies_it(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{NEW}/fig.png"),
          put(repo, f"{CASE}/model_evolution/{NEW}.md"))
    assert staged(repo)[0] == 0


def test_a_log_on_disk_but_not_in_the_index_does_not_count(repo):
    """The gate measures the branch, not the disk: an unstaged log is not committed."""
    put(repo, f"{CASE}/logs/{PHASE}.md")
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"))
    assert staged(repo)[0] == 2


def test_a_new_non_phase_folder_with_no_log_is_refused(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{NEW}/fig.png"))
    assert staged(repo)[0] == 2


def test_a_legacy_folder_with_no_log_only_warns(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{OLD}/fig.png"))
    rc, out = staged(repo)
    assert rc == 1 and "WARN" in out and "ERROR" not in out, out


@pytest.mark.parametrize("how", ["delete", "rename"])
def test_removing_the_record_while_the_folder_stays_is_refused(repo, how):
    commit(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"), put(repo, f"{CASE}/logs/{PHASE}.md"))
    if how == "delete":
        git(repo, "rm", "-q", f"{CASE}/logs/{PHASE}.md")
    else:
        git(repo, "mv", f"{CASE}/logs/{PHASE}.md", f"{CASE}/logs/20260901a_phase3_diagnosis_r01_c00_renamed.md")
    rc, out = staged(repo)
    assert rc == 2 and "folder stays" in out, out


def test_removing_the_folder_and_its_record_together_is_fine(repo):
    commit(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"), put(repo, f"{CASE}/logs/{PHASE}.md"))
    git(repo, "rm", "-q", "-r", f"{CASE}/phase_results/{PHASE}", f"{CASE}/logs/{PHASE}.md")
    assert staged(repo)[0] == 0


def test_an_untouched_orphan_warns_only_in_a_case_the_commit_touches(repo):
    commit(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"))      # an orphan already in history
    stage(repo, put(repo, f"{CASE}/logs/20261027c_other.md"))              # touches the same case
    rc, out = staged(repo)
    assert rc == 1 and "does not touch" in out and PHASE in out, out
    git(repo, "reset", "-q")
    stage(repo, put(repo, "use_cases/Other/memory/logs/20261027d_x.md"))   # touches another case only
    rc, out = staged(repo)
    assert rc == 0 and PHASE not in out, out


def test_outside_a_git_repository_it_refuses_rather_than_reporting_clean(tmp_path):
    r = subprocess.run([sys.executable, str(TOOL), "--staged"], cwd=tmp_path.anchor or "/",
                       capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "GIT_CEILING_DIRECTORIES": "/"})
    assert r.returncode == 2 and "not inside a git repository" in r.stdout, r.stdout


# ------------------------------------------------------------------------------------ disk mode

def test_disk_mode_widens_with_the_same_three_kinds(tmp_path):
    site = tmp_path / "use_cases" / "C"
    for stem in (PHASE, NEW, OLD, "20261027e_paired"):
        (site / "memory" / "phase_results" / stem).mkdir(parents=True)
    (site / "memory" / "model_evolution").mkdir(parents=True)
    (site / "memory" / "model_evolution" / "20261027e_paired.md").write_text("#\n")
    errors, warns = SP.check_site(site)
    assert sum(PHASE in e for e in errors) == 1 and sum(NEW in e for e in errors) == 1
    assert len(errors) == 2, errors
    assert len(warns) == 1 and OLD in warns[0] and "LEGACY" in warns[0], warns


def test_disk_mode_names_the_near_miss_for_a_drifted_descriptor(tmp_path):
    site = tmp_path / "use_cases" / "C"
    (site / "memory" / "phase_results" / OLD).mkdir(parents=True)
    (site / "memory" / "logs").mkdir(parents=True)
    (site / "memory" / "logs" / "20261020a_the_same_work_retitled.md").write_text("#\n")
    _, warns = SP.check_site(site)
    assert "20261020a_the_same_work_retitled" in warns[0], warns


# ------------------------------------------------------------------------------------ the hook blocks

def _block(number):
    lines = HOOK.read_text().splitlines()
    heads = [(i, int(m.group(1))) for i, l in enumerate(lines) for m in [re.match(r"^# \((\d+)\)", l)]
             if m and not (i and lines[i - 1].startswith("#") and lines[i - 1].strip() != "#")]
    start = [i for i, n in heads if n == number]
    assert len(start) == 1, f"the hook has {len(start)} headers for check ({number})"
    nxt = [i for i, _ in heads if i > start[0]]
    end = nxt[0] if nxt else next(i for i in range(start[0], len(lines)) if lines[i] == "exit 0")
    return "\n".join(lines[start[0]:end])


def _run_block(number, cwd, extra=""):
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(REPO))}",
        f"pick_py() {{ echo {shlex.quote(sys.executable)}; }}",
        'run_tool() { local py="$1" tool="$2"; shift 2; "$py" "$tool" "$@" ' + extra + "; }",
    ])
    return subprocess.run(["bash", "-c", prelude + "\n" + _block(number) + "\necho __END__"],
                          cwd=cwd, capture_output=True, text=True)


def test_check_38_refuses_a_commit_that_leaves_a_held_folder_without_its_log(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"))
    r = _run_block(38, repo)
    assert r.returncode == 1 and "__END__" not in r.stdout, r.stderr
    assert "no matching log" in r.stderr and PHASE in r.stderr, r.stderr


def test_check_38_prints_a_legacy_warning_and_proceeds(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{OLD}/fig.png"))
    r = _run_block(38, repo)
    assert "__END__" in r.stdout and "WARN" in r.stderr, r.stderr


def test_check_38_is_silent_on_a_paired_commit(repo):
    stage(repo, put(repo, f"{CASE}/phase_results/{PHASE}/fig.png"), put(repo, f"{CASE}/logs/{PHASE}.md"))
    r = _run_block(38, repo)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr


def test_check_39_prints_a_retired_claim_and_proceeds(repo):
    """`source-both-configs` is the registry's first claim; the emphasis inside the phrase is the
    shape a bare grep misses."""
    stage(repo, put(repo, "docs/guide.md", "Source **both** before every run.\n"))
    r = _run_block(39, repo, extra=f"--root {shlex.quote(str(repo))}")
    assert "__END__" in r.stdout, r.stderr
    assert "ADVISORY" in r.stderr and "source-both-configs" in r.stderr, r.stderr


def test_check_39_is_silent_on_a_clean_doc(repo):
    stage(repo, put(repo, "docs/guide.md", "Source the site config; it loads the machine config.\n"))
    r = _run_block(39, repo, extra=f"--root {shlex.quote(str(repo))}")
    assert "__END__" in r.stdout and r.stderr == "", r.stderr
