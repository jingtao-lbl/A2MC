"""A2MC's configuration knowledge graph: complete, consistent with the code, and leak-free in public.

visibility: public

`tools/generate_config_graph.py` merges the hand-written data (`docs/a2mc_graph/config_data.yaml`,
and the private `docs/a2mc_graph_private/config_data_private.yaml`), each model's `spec.py`, the
retired-name table and the extractor's setters and readers. These tests hold the graph to the code.

They check the development repository. A tree a sync or a wrap has marked as a downstream copy
(tools/downstream.py) carries no sync leg, and a project repository may carry no graph, so there each
test that needs a missing input skips and names it. Unmarked, a missing input fails.

What would make these FAIL:
  * a model that neither binds a concept marked for every model nor says why not;
  * a variable set or read in code that no data file, binding or retired entry covers, beyond the
    stored baseline;
  * a model-prefixed name in code that is neither a concept binding nor a declared model-only variable
    (the rule, by meaning: such a name is a second name for a shared quantity until shown otherwise);
  * a fallback name read before its successor;
  * the public graph naming a variable whose code occurrences do not ship, a host path, or the private
    data folder appearing on a sync leg's include list;
  * a generated file out of date, or one that a moved line would make out of date;
  * the model list written by hand rather than read from the specs;
  * a missing input excused in a tree that no sync or wrap has marked as a copy.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import config_graph as cg  # noqa: E402
import downstream  # noqa: E402
import generate_config_graph as gen  # noqa: E402

MODEL_PREFIXED = re.compile(r"^A2MC_(" + "|".join(m.upper() for m in cg.MODELS) + ")_")


def require(*paths: Path) -> None:
    """Skip in a downstream copy that lacks one of `paths`; in the development repository, fail as usual.

    These tests hold the development repository's graph to its code and to the public sync leg. No sync
    leg ships, and a project repository may carry no configuration graph at all, so a copy of the
    framework cannot run them. Strict is the default (tools/downstream.py): only a tree a sync or a
    wrap has marked is excused, so a missing input in the development repository is still an error.
    """
    absent = downstream.absent_in_copy(REPO, *paths)
    if absent:
        pytest.skip(f"checks the development repository; not in this copy of the framework: {', '.join(absent)}")


def test_a_missing_input_is_excused_only_in_a_marked_copy(tmp_path, monkeypatch):
    """CONTROL: an unmarked tree missing an input is not skipped, so its test fails; a marked copy is.
    An unexpected skip is turned into a failure here, since a skip would otherwise hide it."""
    monkeypatch.setitem(require.__globals__, "REPO", tmp_path)
    absent = tmp_path / "absent.sh"

    def skipped() -> bool:
        try:
            require(absent)
        except pytest.skip.Exception:
            return True
        return False

    assert not skipped(), "unmarked tree: a missing input must fail, not skip"
    (tmp_path / downstream.MARKER).write_text("")
    assert skipped(), "marked copy: a missing input skips"
    (tmp_path / "memory" / "dev_logs_x").mkdir(parents=True)
    assert not skipped(), "marker beside dev logs: a contradiction, checked strict"
    (tmp_path / "memory" / "dev_logs_x").rmdir()
    absent.write_text("")
    assert not skipped(), "marked copy with the input present: no skip"


@pytest.fixture(scope="module")
def world():
    require(gen.LEG, gen.PUBLIC_DATA)
    data_pub = gen.load_yaml(gen.PUBLIC_DATA)
    data_priv = gen.load_yaml(gen.PRIVATE_DATA) if gen.PRIVATE_DATA.is_file() else {}
    specs, g, ship = gen.model_specs(), cg.scan_rows(cg.grep_rows()), gen.ShipRule()
    pub = gen.build(False, data_pub, data_priv, specs, g, ship)
    return {"pub": pub, "data_pub": data_pub, "data_priv": data_priv, "specs": specs, "g": g, "ship": ship}


def concepts_missing(specs, concepts):
    """(model, concept) pairs a model neither binds nor declares not applicable, for every-model concepts."""
    out = []
    for c, e in concepts.items():
        role = c[len("A2MC_MODEL_"):]
        for m, s in specs.items():
            if e.get("every_model") and role not in s.config_bindings and role not in s.config_not_applicable:
                out.append((m, c))
    return out


def test_every_model_binds_every_concept_marked_for_every_model(world):
    assert concepts_missing(world["specs"], world["data_pub"]["concepts"]) == []


def test_a_model_missing_a_concept_is_reported():
    """CONTROL: a spec with no binding and no reason is found."""
    class S:
        config_bindings, config_not_applicable = {}, {}
    assert concepts_missing({"x": S()}, {"A2MC_MODEL_BINARY": {"every_model": True}}) == [("x", "A2MC_MODEL_BINARY")]


def test_no_code_variable_is_unlisted_beyond_the_baseline(world):
    baseline = set(json.loads(gen.UNLISTED_BASELINE.read_text()))
    new = sorted(set(world["pub"]["unlisted"]) - baseline)
    assert new == [], f"set or read in code but in no data file: {new}; add each to docs/a2mc_graph/config_data.yaml"


def test_an_unlisted_variable_is_reported(world):
    """CONTROL: a name set in code and absent from every data file appears in the unlisted list."""
    g = dict(world["g"])
    g["A2MC_NOT_IN_ANY_DATA_FILE"] = {"set": [("tools/x.py", 1, "")], "read": [], "record": []}
    b = gen.build(False, world["data_pub"], world["data_priv"], world["specs"], g, world["ship"])
    assert "A2MC_NOT_IN_ANY_DATA_FILE" in b["unlisted"]


def model_prefixed_strays(g, specs, data):
    """Model-prefixed names set or read in code that are neither a binding nor a declared model-only variable."""
    bound = {own for s in specs.values() for own in s.config_bindings.values()}
    modelonly = {v for v, e in (data.get("variables") or {}).items() if e.get("category") == "modelonly"}
    import retired_names
    retired = set(retired_names.RETIRED) | set(data.get("retired") or {})   # refused or read as a fallback
    out = []
    for v, e in g.items():
        if MODEL_PREFIXED.match(v) and (e["set"] or e["read"]) and v not in bound | modelonly | retired:
            role = MODEL_PREFIXED.sub("", v)
            hint = f" -- it looks like the concept A2MC_MODEL_{role}" if f"A2MC_MODEL_{role}" in (data.get("concepts") or {}) else ""
            out.append(v + hint)
    return sorted(out)


def test_the_rule_by_meaning_every_model_prefixed_name_is_a_binding_or_model_only(world):
    assert model_prefixed_strays(world["g"], world["specs"], world["data_pub"]) == []


def test_a_stray_model_prefixed_name_is_caught_and_named():
    """CONTROL: a per-model name for a concept that is not bound draws the concept's name."""
    class S:
        config_bindings, config_not_applicable = {}, {}
    g = {"A2MC_ECOSIM_BINARY": {"set": [("c.sh", 1, "")], "read": [], "record": []}}
    out = model_prefixed_strays(g, {"ecosim": S()}, {"concepts": {"A2MC_MODEL_BINARY": {}}, "variables": {}})
    assert out == ["A2MC_ECOSIM_BINARY -- it looks like the concept A2MC_MODEL_BINARY"]


def fallback_order_violations(world):
    """Files that name a fallback before its successor (the fallback must be read only when the successor is unset)."""
    out = []
    for old, e in (world["data_pub"].get("retired") or {}).items():
        if not e["how"].startswith("read as a fallback"):
            continue
        for p, i, line in world["g"].get(old, {}).get("read", []):
            text = (REPO / p).read_text()
            if text.find(e["successor"]) == -1 or text.find(e["successor"]) > text.find(old):
                out.append(f"{p}:{i}")
    return out


def test_a_fallback_name_is_read_after_its_successor(world):
    assert world["data_pub"]["retired"]["A2MC_BASE_PARAM_FILE_2"]["how"].startswith("read as a fallback")
    assert fallback_order_violations(world) == []


def test_the_public_graph_names_only_shipped_variables_and_files(world):
    ship, g = world["ship"], world["g"]
    for n in world["pub"]["nodes"]:
        if n["kind"] != "variable":
            continue
        locs = [p for p, _, _ in g.get(n["id"], {}).get("set", []) + g.get(n["id"], {}).get("read", [])]
        assert not locs or any(ship.ships(p) for p in locs), n["id"]
        for at in n.get("set_by", []) + n.get("read_by", []):
            assert ship.ships(at), at


def test_the_ship_rule_reads_the_leg(world):
    """CONTROL: the rule ships a shipped tool and refuses a sync script and a real case."""
    ship = world["ship"]
    assert ship.ships("tools/config_graph.py")
    assert not ship.ships("scripts/sync_adapterkit_to_public.sh")
    assert not ship.ships("use_cases/EcoSIM_Lusignan/config/ecosim_lusignan_config.sh")
    assert ship.ships("use_cases/EcoSIM_template/config/ecosim_template_config.sh")


LEGS = sorted((REPO / "scripts").glob("sync_*.sh"))


def test_a_variable_used_only_by_a_sync_script_is_not_public(world):
    """The sync legs do not ship, and their variables name private destinations."""
    only_sync = sorted(v for v, e in world["g"].items() if (e["set"] or e["read"]) and
                       all(Path(p).name.startswith("sync_") and p.endswith(".sh") for p, _, _ in e["set"] + e["read"]))
    assert len(only_sync) >= 3, f"premise: the sync legs read their own variables ({only_sync})"
    names = {n["id"] for n in world["pub"]["nodes"]}
    assert not set(only_sync) & names


@pytest.mark.parametrize("name", ["config_graph.json", "A2MC_Config_Card.md", "A2MC_Config_Network.html"])
def test_no_host_path_or_private_destination_in_a_public_output(name):
    require(gen.PUBLIC_DIR / name, gen.LEG)
    text = (gen.PUBLIC_DIR / name).read_text()
    assert not gen.HOST_PATH.search(text), name
    # a leg named for its destination, sync_adapterkit_for<Destination>.sh: that name must not appear
    tokens = [leg.stem.split("_for", 1)[1] for leg in LEGS if "_for" in leg.stem]
    assert tokens, "premise: a destination-named leg exists"
    for tok in tokens:
        assert tok not in text, name


def test_the_private_folder_is_on_no_sync_leg():
    require(gen.LEG)
    assert len(LEGS) >= 2, "premise: both sync legs are here"
    for leg in LEGS:
        assert "a2mc_graph_private" not in leg.read_text(), leg.name
    assert gen.ShipRule().ships("docs/a2mc_graph_private/config_data_private.yaml") is False


def test_the_generated_files_are_current():
    require(gen.LEG, gen.PUBLIC_DATA)
    assert gen.main(["--check"]) == 0


def _shifted(g, by=1):
    return {v: {k: [(p, i + by, t) for p, i, t in rows] for k, rows in e.items()} for v, e in g.items()}


def test_a_moved_line_leaves_the_graph_unchanged(world):
    """The graph records files, not lines: a line number moves with every edit above it, and a graph
    holding lines was out of date after nearly any commit (one blank line in a backend did it)."""
    args = (world["data_pub"], world["data_priv"], world["specs"])
    for private in (False, True):
        before = gen.build(private, *args, world["g"], world["ship"])
        after = gen.build(private, *args, _shifted(world["g"]), world["ship"])
        assert json.dumps(before, sort_keys=True) == json.dumps(after, sort_keys=True)


def test_a_removed_reader_changes_the_graph(world):
    """CONTROL: what the graph does record, a file reading a variable, still makes it differ."""
    g = _shifted(world["g"], 0)
    v = "A2MC_EXEC_MODE"
    assert g[v]["read"], "premise: the variable has readers"
    gone = g[v]["read"][0][0]
    g[v]["read"] = [r for r in g[v]["read"] if r[0] != gone]
    args = (world["data_pub"], world["data_priv"], world["specs"])
    before = gen.build(True, *args, world["g"], world["ship"])
    after = gen.build(True, *args, g, world["ship"])
    assert before != after


def test_the_models_are_read_from_the_specs():
    """The model list is every spec with configuration bindings, the template excepted, so a model
    onboarded later joins the graph, the card and pre-commit check 10 without an edit. The expected
    set is listed here from the tracked model packages, not written out, so it does not go stale
    either; the surrogate module has a spec and no bindings, being no model of its own."""
    listed = subprocess.run(["git", "ls-files", "--", "models/*/spec.py"], cwd=REPO,
                            capture_output=True, text=True).stdout.split()
    packages = {p.split("/")[1] for p in listed if p.count("/") == 2}
    assert {"ats", "ecosim", "pflotran"} <= packages, f"premise: the listing finds the models ({packages})"
    assert set(cg.MODELS) == packages - {"_template", "surrogate"}
    assert "_template" not in cg.MODELS and "surrogate" not in cg.MODELS
    tables = cg.spec_tables()
    assert "_template" in tables, "premise: the template's spec declares bindings"
    for m in cg.MODELS:
        assert tables[m][0], m


@pytest.mark.parametrize("path", [gen.PUBLIC_DIR / "A2MC_Config_Network.html",
                                  gen.PRIVATE_DIR / "A2MC_Config_Network_Private.html"])
def test_the_configuration_page_is_titled_as_the_configuration_network(path):
    """The page's template was copied from the harness page's, and its browser title still read
    "A2MC Harness Network": two tabs with one name. Every title in the page names this graph."""
    if path.parent == gen.PRIVATE_DIR and not path.is_file():
        pytest.skip("the private page exists only in the development repository")
    require(path)
    text = path.read_text()
    titles = re.findall(r"<title>(.*?)</title>|&lt;title&gt;(.*?)&lt;/title&gt;|\btitle=\"([^\"]*)\"", text)
    names = [t for row in titles for t in row if t]
    assert names and all(n == "A2MC Configuration Network" for n in names), names
