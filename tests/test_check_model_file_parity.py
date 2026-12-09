"""Tests of tools/check_model_file_parity.py: a shape siblings share and a model lacks is listed.

visibility: public

Author: Jing Tao with Claude on Perlmutter
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import check_model_file_parity as p  # noqa: E402

MODELS = {"aaa": "AAA", "bbb": "BBB", "ccc": "CCC-X"}

FILES = [
    # every model has a spec; two have a graph page; the third does not
    "models/aaa/spec.py", "models/bbb/spec.py", "models/ccc/spec.py",
    "docs/aaa-knowledge-base/graph_html/aaa-0123abcd_knowledge_graph.html",
    "docs/bbb-knowledge-base/graph_html/bbb-89ef4567_knowledge_graph.html",
    "docs/ccc-knowledge-base/README.md",
    # a deep wiki tree counts as its folder
    "docs/aaa-knowledge-base/aaa-codebase-wiki-0123abcd/01_overview/index.md",
    "docs/aaa-knowledge-base/aaa-codebase-wiki-0123abcd/02_parameters/list.md",
    # named files under the shared roots
    "tests/test_aaa_graph.py", "tests/test_bbb_graph.py",
    "scripts/build_aaa_rag.py", "scripts/build_bbb_rag.py", "scripts/build_ccc_rag.py",
    # only one sibling has it: below the default threshold
    "use_cases/AAA_template/case_template/extra.sh",
    # the prefix inside a template path
    "use_cases/AAA_template/config/aaa_template_config.sh",
    "use_cases/BBB_template/config/bbb_template_config.sh",
    "use_cases/CCC-X_template/config/ccc_template_config.sh",
    # not a model file at all
    "tools/config.py", "scripts/unrelated_aaaa.py",
]


def test_a_path_becomes_a_model_neutral_shape():
    assert p.shape("docs/aaa-knowledge-base/graph_html/aaa-0123abcd_knowledge_graph.html", "aaa", "AAA") == \
        "docs/<m>-knowledge-base/graph_html/<m>-<commit>_knowledge_graph.html"
    assert p.shape("use_cases/CCC-X_template/config/ccc_template_config.sh", "ccc", "CCC-X") == \
        "use_cases/<M>_template/config/<m>_template_config.sh"


def test_a_deep_tree_collapses_to_its_folder():
    a = p.shape("docs/aaa-knowledge-base/aaa-codebase-wiki-0123abcd/01_overview/index.md", "aaa", "AAA")
    b = p.shape("docs/aaa-knowledge-base/aaa-codebase-wiki-0123abcd/02_parameters/list.md", "aaa", "AAA")
    assert a == b == "docs/<m>-knowledge-base/<m>-codebase-wiki-<commit>/..."


def test_own_files_takes_named_files_and_not_a_longer_name():
    mine = p.own_files("aaa", "AAA", FILES)
    assert "tests/test_aaa_graph.py" in mine
    assert "scripts/unrelated_aaaa.py" not in mine          # `aaaa` is not the key `aaa`
    assert "tools/config.py" not in mine


def test_a_shape_two_siblings_have_is_listed_for_the_model_without_it():
    """The failing case: ccc lacks the graph page and the graph test its two siblings have."""
    rows = dict(p.missing("ccc", p.model_shapes(MODELS, FILES)))
    assert rows["docs/<m>-knowledge-base/graph_html/<m>-<commit>_knowledge_graph.html"] == ["aaa", "bbb"]
    assert rows["tests/test_<m>_graph.py"] == ["aaa", "bbb"]


def test_what_the_model_has_and_what_one_sibling_has_are_not_listed():
    rows = dict(p.missing("ccc", p.model_shapes(MODELS, FILES)))
    assert "models/<m>/spec.py" not in rows
    assert "scripts/build_<m>_rag.py" not in rows
    assert "use_cases/<M>_template/config/<m>_template_config.sh" not in rows
    assert "use_cases/<M>_template/case_template/extra.sh" not in rows       # one sibling only
    one = dict(p.missing("ccc", p.model_shapes(MODELS, FILES), min_siblings=1))
    assert one["use_cases/<M>_template/case_template/extra.sh"] == ["aaa"]


def test_a_model_with_everything_gets_an_empty_list():
    assert p.missing("bbb", p.model_shapes(MODELS, FILES)) == []
