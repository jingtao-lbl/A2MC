"""Tests for tools/config_graph.py -- the repo's own config graph.

Each test names a way the tool must FAIL, not a way it must pass
(auto-memory `feedback_a_check_that_cannot_fail`). The tool's job is to answer
"who SETS and who READS this variable"; the failures that matter are
misclassifying a consumer, counting a dev log as a consumer, and missing the
name-cluster that reveals two names for one quantity.

Author: Jing Tao with Claude
"""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

config_graph = pytest.importorskip("config_graph")


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    """scan() resolves paths against config_graph.REPO -- point it at a temp tree."""
    monkeypatch.setattr(config_graph, "REPO", tmp_path)
    return tmp_path


def _write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return rel


def test_shell_export_is_a_set_and_dollar_is_a_read(scratch):
    a = _write(scratch, "a2mc_config.sh", "export A2MC_THING=7\n")
    b = _write(scratch, "run.sh", 'echo "$A2MC_THING ${A2MC_THING:-9}"\n')
    g = config_graph.scan([a, b])
    assert len(g["A2MC_THING"]["set"]) == 1
    assert len(g["A2MC_THING"]["read"]) == 1


def test_shell_self_default_counts_as_set_not_read(scratch):
    """`FOO=${FOO:-x}` is BOTH textually; miscounting it as a read invents a
    phantom consumer and hides that the line is where the default is decided."""
    f = _write(scratch, "cfg.sh", "A2MC_N=${A2MC_N:-1000}\n")
    g = config_graph.scan([f])
    assert len(g["A2MC_N"]["set"]) == 1
    assert g["A2MC_N"]["read"] == [], "self-default must not also count as a read"


def test_python_environ_get_is_a_read_and_assignment_is_a_set(scratch):
    f = _write(scratch, "tools/x.py", (
        'import os\n'
        'v = os.environ.get("A2MC_PYVAR", "d")\n'
        'os.environ["A2MC_SETVAR"] = "1"\n'
        'os.environ.setdefault("A2MC_DEFVAR", "2")\n'
    ))
    g = config_graph.scan([f])
    assert len(g["A2MC_PYVAR"]["read"]) == 1
    assert g["A2MC_PYVAR"]["set"] == []
    assert len(g["A2MC_SETVAR"]["set"]) == 1
    assert len(g["A2MC_DEFVAR"]["set"]) == 1


def test_a_dev_log_mentioning_a_variable_is_not_a_consumer(scratch):
    """The failure this prevents: a grep-based answer drowning in its own history.
    A2MC_N_SAMPLES has more mentions under memory/ than in code."""
    code = _write(scratch, "a2mc_config.sh", "export A2MC_LOGGED=1\n")
    log = _write(scratch, "memory/dev_logs_adapterkit/20260822x_Note.md",
                 "We set $A2MC_LOGGED to 1 and read it everywhere.\n")
    g = config_graph.scan([code, log])
    assert len(g["A2MC_LOGGED"]["set"]) == 1
    assert g["A2MC_LOGGED"]["read"] == [], "a log mention must not become a reader"
    assert len(g["A2MC_LOGGED"]["record"]) == 1, "but it must still be RECORDED"


def test_read_but_never_set_is_detectable(scratch):
    """The class the 1000 belonged to: a default quietly in force because no
    config overrides it. If this shape is invisible, --orphans reports nothing."""
    f = _write(scratch, "tools/y.py", 'os.environ.get("A2MC_ORPHAN")\n')
    g = config_graph.scan([f])
    unset = [v for v, e in g.items() if e["read"] and not e["set"]]
    assert "A2MC_ORPHAN" in unset


def test_name_cluster_reveals_two_names_for_one_quantity(scratch):
    """The exact query that would have settled 2026-08-22 in one command."""
    a = _write(scratch, "a2mc_config.sh", "export A2MC_N_SAMPLES=1000\n")
    b = _write(scratch, "scripts/reg.py", 'os.environ.get("A2MC_SOBOL_N_SAMPLES")\n')
    g = config_graph.scan([a, b])
    cluster = sorted(v for v in g if "N_SAMPLES" in v)
    assert cluster == ["A2MC_N_SAMPLES", "A2MC_SOBOL_N_SAMPLES"]
    # the lopsided ratio IS the signature: one set-never-read, one read-never-set
    assert len(g["A2MC_SOBOL_N_SAMPLES"]["set"]) == 0
    assert len(g["A2MC_SOBOL_N_SAMPLES"]["read"]) == 1


def test_a_site_config_is_code_but_a_site_log_is_a_record(scratch):
    """use_cases/ holds BOTH. Treating the whole tree as records would drop every
    site config -- which is where a round's N actually lives."""
    cfg = _write(scratch, "use_cases/S/config/s_config.sh", "export A2MC_SITEVAR=3\n")
    log = _write(scratch, "use_cases/S/memory/logs/note.md", "A2MC_SITEVAR was 3\n")
    g = config_graph.scan([cfg, log])
    assert len(g["A2MC_SITEVAR"]["set"]) == 1, "a site CONFIG must count as code"
    assert len(g["A2MC_SITEVAR"]["record"]) == 1, "a site LOG must count as a record"


# ---------------------------------------------------------------------------------------------
# The repo's own `_env("A2MC_FOO", ...)` helper is a READ.
#
# THE UNDER-DETECTION THIS PINS (2026-08-23). READ_PY matched os.environ.get / os.environ[...] /
# getenv only, so a variable read exclusively through the `_env` wrapper reported "SET but never
# READ -- dead, or read by something outside the repo". Under-detection is the worst failure mode
# for this tool: its whole job is to answer "what consumes this", and a confident "nothing" is
# worse than no answer at all.
#
# Caught when a newly added A2MC_ROUND_CONFIG reported read:0 in the same commit that
# demonstrably read it. Measured impact was ONE variable, because the other 60 `_env` call sites
# name variables that are also read via os.environ somewhere else -- narrow, but the failure mode
# is the dangerous one, so it is pinned rather than left to luck.

def test_the_env_helper_counts_as_a_read():
    assert config_graph.READ_PY.findall('x = _env("A2MC_ROUND_CONFIG", required=False)') == ["A2MC_ROUND_CONFIG"]
    assert config_graph.READ_PY.findall('    y = _env("A2MC_USE_CASE_DIR")') == ["A2MC_USE_CASE_DIR"]


def test_the_original_read_forms_still_match():
    """Guard the other direction: widening the pattern must not drop what it already caught."""
    for src, want in (
            ('os.environ.get("A2MC_N_SAMPLES", "1000")', "A2MC_N_SAMPLES"),
            ('os.environ["A2MC_OUTPUT_DIR"]', "A2MC_OUTPUT_DIR"),
            ('getenv("A2MC_MODEL_PATH")', "A2MC_MODEL_PATH")):
        assert config_graph.READ_PY.findall(src) == [want], src


def test_a_bare_word_ending_in_env_is_not_a_read():
    """`\\b_env\\(` must not swallow e.g. `parse_env("A2MC_FOO")`, a different function."""
    assert config_graph.READ_PY.findall('parse_env("A2MC_SOMETHING")') == []


# ---------------------------------------------------------------------------------------------
# The audit's fixes (memory/dev_logs_adapterkit/20261112a, findings 1-4; plan 20261112e step 7).
# Each test below fails against the tool as it was before them.

@pytest.mark.parametrize("src, want", [
    ('mode = config.get("A2MC_EXEC_MODE")', "A2MC_EXEC_MODE"),
    ('acct = cfg.get("A2MC_HPC_ACCOUNT", "m0000")', "A2MC_HPC_ACCOUNT"),
    ('q = env.get("A2MC_HPC_QUEUE")', "A2MC_HPC_QUEUE"),
    ('pfts = env("A2MC_PFTS")', "A2MC_PFTS"),
    ('p = _env_path("A2MC_PARAM_LIST_FILE")', "A2MC_PARAM_LIST_FILE"),
    ('n = _limit_from_env("A2MC_MAX_EXPERIMENTS", 10)', "A2MC_MAX_EXPERIMENTS"),
    ('b = _bool_env_or_case("A2MC_DRY_RUN", case)', "A2MC_DRY_RUN"),
    ('n = limit_from_config("A2MC_MAX_SKIP_TESTING")', "A2MC_MAX_SKIP_TESTING"),
])
def test_the_helper_and_mapping_reads_count_as_reads(src, want):
    assert config_graph.READ_PY.findall(src) == [want], src


def test_subscript_reads_and_sets_are_told_apart():
    assert config_graph.READ_PY_SUB.findall('x = config["A2MC_OUTPUT_DIR"]') == ["A2MC_OUTPUT_DIR"]
    assert config_graph.READ_PY_SUB.findall('config["A2MC_OUTPUT_DIR"] = d') == []
    assert config_graph.SET_PY_SUB.findall('cfg["A2MC_OUTPUT_DIR"] = d') == ["A2MC_OUTPUT_DIR"]
    assert config_graph.READ_PY_SUB.findall('if env["A2MC_X"] == "1":') == ["A2MC_X"]


def test_a_concept_lookup_is_a_read_of_the_shared_name():
    roles = ("BINARY", "COMMIT")
    for line in ('x = self.concept(config, "BINARY", "dflt")',
                 'x = concept_value(cfg, spec, "BINARY")',
                 'x = concept_from_env("pflotran", "BINARY") or ""'):
        assert config_graph.classify("m.py", line, roles)[1] == {"A2MC_MODEL_BINARY"}, line
    assert config_graph.classify("m.py", 'x = self.concept(config, "NOT_A_ROLE")', roles)[1] == set()


def test_the_roles_come_from_models_base():
    assert "BINARY" in config_graph.concept_roles() and "COMMIT" in config_graph.concept_roles()


def test_a_mid_line_shell_assignment_is_a_set():
    for line in ('[ -n "$X" ] && export A2MC_FOO=1', 'if true; then A2MC_FOO=2; fi', 'case x in *) A2MC_FOO=3;; esac'):
        assert config_graph.classify("run.sh", line, ())[0] == {"A2MC_FOO"}, line
    assert config_graph.classify("run.sh", 'if [ "$A2MC_FOO" == 1 ]; then echo; fi', ())[0] == set()


def test_case_scripts_are_code_and_a_past_runs_copy_is_a_record(scratch):
    a = _write(scratch, "use_cases/M_C/case_template/submit.sh", 'EXE="${A2MC_CASEVAR:?}"\n')
    b = _write(scratch, "use_cases/M_C/scripts/plot.py", 'os.environ.get("A2MC_CASEVAR")\n')
    c = _write(scratch, "use_cases/M_C/memory/phase_results/20260101a_x/plot.py", 'os.environ.get("A2MC_CASEVAR")\n')
    g = config_graph.scan([a, b, c])
    assert len(g["A2MC_CASEVAR"]["read"]) == 2
    assert len(g["A2MC_CASEVAR"]["record"]) == 1


def test_a_comment_mentions_but_does_not_read():
    g = config_graph.scan_rows([("x.sh", 1, "# reads $A2MC_COMMENTED"), ("y.py", 1, '# config.get("A2MC_COMMENTED")')], ())
    assert g["A2MC_COMMENTED"]["read"] == [] and len(g["A2MC_COMMENTED"]["record"]) == 2


def test_the_limits_list_what_no_pattern_classifies():
    rows = [("t.py", 1, 'name = f"A2MC_{role}"'),
            ("t.py", 2, 'NAMES = ("A2MC_SECONDARY_PARAM_FILE", "A2MC_BASE_PARAM_FILE_2")'),
            ("t.py", 3, 'x = os.environ.get("A2MC_OK")')]
    out = config_graph.limits(rows, ())
    assert [r[1] for r in out["built at run time"]] == [1]
    assert [r[1] for r in out["named but not classified"]] == [2]


def test_on_the_repository_the_live_variables_have_readers():
    """The audit's headline: the tool called A2MC_EXEC_MODE and the scheduler settings dead."""
    g = config_graph.scan_rows(config_graph.grep_rows())
    for v in ("A2MC_EXEC_MODE", "A2MC_HPC_ACCOUNT", "A2MC_HPC_WALLTIME", "A2MC_MODEL_RUNTEMPLATE"):
        assert g[v]["read"], f"{v} has no reader"


# ------------------------------------------------- --staged: pre-commit check 10, a name newly written

ROLES = ("BINARY", "MODULES", "COMMIT")
TABLES = {"ecosim": ({"BINARY": "A2MC_ECOSIM_BINARY"}, {}),
          "ats": ({"BINARY": "A2MC_ATS_BINARY"}, {"COMMIT": "ATS records no commit here."}),
          "_template": ({"BINARY": "A2MC_TEMPLATE_BINARY"}, {})}
KNOWN = {"A2MC_N_SAMPLES": ("variable", {"category": "sampling", "meaning": "The ensemble size."}),
         "A2MC_OUTPUT_ROOT": ("variable", {"category": "paths", "meaning": "Where runs write."}),
         "A2MC_ATS_DECK": ("variable", {"category": "modelonly", "meaning": "The ATS input deck."}),
         "A2MC_ECOSIM_BINARY": ("binding", {"model": "ecosim", "role": "BINARY"}),
         "A2MC_ATS_BINARY": ("binding", {"model": "ats", "role": "BINARY"}),
         "A2MC_NEW_NAME": ("variable", {"category": "paths", "meaning": "The successor."}),
         "A2MC_OLD_NAME": ("retired", {"successor": "A2MC_NEW_NAME", "how": "refused at run time"})}


def _diff(path, *lines, start=1):
    body = "\n".join("+" + l for l in lines)
    return (f"diff --git a/{path} b/{path}\nindex 1111111..2222222 100644\n--- a/{path}\n+++ b/{path}\n"
            f"@@ -0,0 +{start},{len(lines)} @@\n{body}\n")


def _said(diff, head="", tables=TABLES, known=KNOWN):
    return config_graph.staged_findings(diff, lambda p: head, known, tables, ROLES)


def test_staged_a_known_name_is_silent():
    assert _said(_diff("tools/x.py", 'n = os.environ["A2MC_N_SAMPLES"]', 'b = env("A2MC_ECOSIM_BINARY")')) == []


def test_staged_an_unknown_name_is_told_to_add_it_and_shown_the_names_sharing_its_tail():
    """The duplicate this check exists for: a second name for the ensemble size."""
    out = _said(_diff("a2mc_noncime_config.sh", "export A2MC_SOBOL_N_SAMPLES=64"))
    assert [(p, v) for p, _, v, _ in out] == [("a2mc_noncime_config.sh", "A2MC_SOBOL_N_SAMPLES")]
    said = "\n".join(out[0][3])
    assert said.startswith("in no data file")
    assert "A2MC_N_SAMPLES (variable): The ensemble size." in said


def test_staged_an_unbound_concept_member_is_told_to_bind_it_in_its_spec():
    out = _said(_diff("use_cases/EcoSIM_X/config/x_config.sh", "export A2MC_ECOSIM_MODULES=gcc"))
    assert "a member of the concept A2MC_MODEL_MODULES, which models/ecosim/spec.py does not bind" in out[0][3][0]


def test_staged_a_second_name_for_a_bound_concept_names_the_binding():
    tables = dict(TABLES, ecosim=({"BINARY": "A2MC_ECOSIM_EXE"}, {}))
    known = {k: v for k, v in KNOWN.items() if k != "A2MC_ECOSIM_BINARY"}   # the spec binds another name
    out = _said(_diff("tools/x.py", 'b = env("A2MC_ECOSIM_BINARY")'), tables=tables, known=known)
    assert "already binds A2MC_MODEL_BINARY to A2MC_ECOSIM_EXE" in out[0][3][0]


def test_staged_a_name_for_a_concept_declared_not_applicable_is_a_contradiction():
    out = _said(_diff("models/ats/backend.py", 'c = config.get("A2MC_ATS_COMMIT")'))
    assert "declares A2MC_MODEL_COMMIT not applicable (ATS records no commit here). A name" in out[0][3][0]


def test_staged_a_per_model_name_for_a_shared_variable_is_told_to_use_the_shared_name():
    out = _said(_diff("models/ats/backend.py", 'r = config.get("A2MC_ATS_OUTPUT_ROOT")'))
    said = out[0][3][0]
    assert "the shared variable A2MC_OUTPUT_ROOT: Where runs write." in said and "model-only" in said


def test_staged_a_declared_model_only_name_is_silent():
    assert _said(_diff("models/ats/backend.py", 'd = config.get("A2MC_ATS_DECK")')) == []


def test_staged_a_retired_name_names_its_successor_except_in_the_retired_table():
    out = _said(_diff("models/x/backend.py", 'o = env("A2MC_OLD_NAME")'))
    assert out[0][3][0].startswith("RETIRED: replaced by A2MC_NEW_NAME")
    assert _said(_diff("tools/retired_names.py", '    "A2MC_OLD_NAME": "A2MC_NEW_NAME",')) == []


def test_staged_a_name_its_file_already_used_is_silent():
    """Not introduced by this commit: editing an existing line does not re-report it."""
    assert _said(_diff("tools/x.py", 'z = env("A2MC_SOBOL_N_SAMPLES")'), head="A2MC_SOBOL_N_SAMPLES = 1") == []
    assert _said(_diff("tools/x.py", 'z = env("A2MC_SOBOL_N_SAMPLES")'), head="A2MC_SOBOL_N_SAMPLES_X = 1") != []


def test_staged_tests_records_comments_and_prefixes_are_silent():
    for path, line in [("tests/test_x.py", 'env("A2MC_FIXTURE_ONLY")'),
                       ("docs/a2mc_reference/x.md", "Set `A2MC_SOMETHING_NEW`."),
                       ("use_cases/EcoSIM_X/memory/phase_results/s/a.py", 'env("A2MC_PAST_RUN")'),
                       ("tools/x.py", "# A2MC_ONLY_IN_A_COMMENT is mentioned here"),
                       ("tools/x.py", 'if k.startswith("A2MC_ECOSIM_"):')]:
        assert _said(_diff(path, line)) == [], path


def test_staged_run_templates_and_case_run_files_are_code_and_lines_are_counted():
    out = _said(_diff("models/ats/runtemplates/hpc.sh.tmpl", "echo hi", "srun $A2MC_ATS_NEW_FLAG", start=40)
                + _diff("use_cases/EcoSIM_X/case_template/run.nml", "  dir = '${A2MC_NML_THING}'"))
    assert [(p, n, v) for p, n, v, _ in out] == [("models/ats/runtemplates/hpc.sh.tmpl", 41, "A2MC_ATS_NEW_FLAG"),
                                                 ("use_cases/EcoSIM_X/case_template/run.nml", 1, "A2MC_NML_THING")]


def test_staged_on_the_repository_the_graph_sources_know_each_kind():
    """CONTROL on the live sources: a binding, a variable, a retired name and a non-configuration string."""
    known = config_graph.known_names()
    assert known["A2MC_ATS_BINARY"][0] == "binding"
    assert known["A2MC_N_SAMPLES"][0] == "variable"
    assert known["A2MC_PFLOTRAN_CASE_DIR"] == ("retired", {"successor": "A2MC_BASE_INPUT_DIR",
                                                           "how": "refused at run time by tools/retired_names.py"})
    assert known["A2MC_COMPLETED"][0] == "not configuration"
    said = config_graph.judge("A2MC_SOBOL_N_SAMPLES", "tools/x.py", known, config_graph.spec_tables(),
                              config_graph.concept_roles())
    assert said[0].startswith("RETIRED: replaced by A2MC_N_SAMPLES")


def test_staged_the_command_runs_on_the_index():
    import subprocess
    r = subprocess.run([sys.executable, str(REPO / "tools" / "config_graph.py"), "--staged"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
