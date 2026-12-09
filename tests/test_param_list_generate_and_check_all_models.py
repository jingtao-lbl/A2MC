"""The bounds generator and the list checker, run on every registered adapter model.

visibility: public

Both scripts claim to serve any onboarded model, and each reaches a model's files only through the
backend contract. A claim of that kind holds only for the models it has been run on, so every test
here that can be is parametrized over the models `models/registry.py` lists, each with a tracked
base file. A model registered later with no entry in `BASE_FILES` fails
`test_every_registered_model_has_a_base_file`, which is the prompt to add one.

The checker's rules are each proven with a list that must fail: a row that resolves to nothing
(P1), a baseline that differs from the base file (P2), a baseline outside the bounds (P3), a
bound that is not a number (P5), an empty list (P6).
"""
from __future__ import annotations

import csv
import importlib
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

pytest.importorskip("yaml")

import yaml  # noqa: E402

from models import registry  # noqa: E402
from scripts import model_generate_bounds as gen  # noqa: E402
from tools import check_param_list_against_base as chk  # noqa: E402

_KB = "docs/ecosim-knowledge-base/param_surfaces_cb243228"
#: A tracked base file per surface for each adapter model, and the groups to keep.
BASE_FILES = {
    "ats": ({"primary": "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml"}, None),
    "pflotran": ({"primary": "use_cases/PFLOTRAN_template/case_template/pflotran.in"}, None),
    "ecosim": ({"primary": f"{_KB}/ecosim_pftpar_20260915.nc",
                "tertiary": f"{_KB}/MicrobePars.20260211.nc",
                "quaternary": f"{_KB}/biocrust_hillslope_grid_20261001.nc"}, ["1"]),
}
MODELS = sorted(BASE_FILES)


def _backend(model):
    importlib.import_module(f"models.{model}")
    return registry.get_model(model)


def _files(model):
    paths, groups = BASE_FILES[model]
    files = {s: REPO / p for s, p in paths.items()}
    if model == "ecosim":
        pytest.importorskip("netCDF4")
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        pytest.skip(f"base file(s) not in this copy: {missing}")
    return files, groups


def _generate(model, tmp_path):
    files, groups = _files(model)
    backend = _backend(model)
    seed = yaml.safe_load(open(REPO / "models" / model / "curated_seed.yaml"))["parameters"]
    rows, omitted, no_range = gen.build_rows(backend, seed, files, groups, 0.5)
    out = tmp_path / f"{model}.csv"
    gen.write_list(out, backend.spec.display_name, model, files, rows, omitted, no_range)
    return backend, files, out, rows, seed, omitted, no_range


def _rewrite(path, edit):
    """Rewrite a generated list's data rows through `edit(rows) -> rows`, keeping its header."""
    lines = path.read_text().splitlines()
    head = [l for l in lines if l.startswith("#")]
    body = list(csv.DictReader([l for l in lines if not l.startswith("#")]))
    cols = list(body[0].keys())
    body = edit(body)
    with path.open("w", newline="") as f:
        f.write("\n".join(head) + "\n")
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(body)


def test_every_registered_model_has_a_base_file():
    for m in ("ats", "ecosim", "pflotran"):
        importlib.import_module(f"models.{m}")
    registered = set(registry.list_models())
    assert registered, "no model registered: the model packages did not import"
    assert registered <= set(BASE_FILES), (
        f"registered model(s) with no base file in this test: {sorted(registered - set(BASE_FILES))}")


@pytest.mark.parametrize("model", MODELS)
def test_generator_writes_rows_with_real_defaults_for_every_model(model, tmp_path):
    backend, files, out, rows, seed, omitted, no_range = _generate(model, tmp_path)
    assert rows, f"{model}: the generator wrote no row"
    # Every written row has a real default and a non-empty range: no placeholder.
    for r in rows:
        assert float(r["lower_bound"]) < float(r["upper_bound"]), r
        assert r["bound_source"].startswith("provisional:"), r
        assert "PLACEHOLDER" not in r["bound_source"]
    # Every seed parameter is accounted for: it has a row, a stated reason for none, or its
    # rows were all left out for anchoring no range.
    assert len(omitted) < len(seed), f"{model}: every seed parameter was omitted"
    assert all(why for _, why in omitted) and all(why for _, why in no_range)


@pytest.mark.parametrize("model", MODELS)
def test_generated_list_is_read_by_the_sampler_and_passes_both_checkers(model, tmp_path):
    backend, files, out, rows, *_ = _generate(model, tmp_path)
    assert gen.read_back(out, rows) == ""
    errors, warnings, n = chk.check(out, backend, files, scratch=tmp_path)
    assert n == len(rows)
    assert errors == [], errors[:5]
    assert warnings == [], warnings[:5]
    from tools.check_bound_source import check as check_bound_source
    result = check_bound_source(out, out.parent)
    assert not result[0], result[0][:3]          # no bound_source error


@pytest.mark.parametrize("model", MODELS)
def test_a_row_that_resolves_to_nothing_fails_p1(model, tmp_path):
    backend, files, out, rows, *_ = _generate(model, tmp_path)

    def edit(body):
        ghost = dict(body[0])
        ghost["name"], ghost["pft"] = (("RATE_CONSTANT", "No_Such_Mineral") if model == "pflotran"
                                       else ("no_such_parameter_anywhere", ""))
        return body + [ghost]

    _rewrite(out, edit)
    errors, _, _ = chk.check(out, backend, files, scratch=tmp_path)
    assert any(e.startswith("P1") for e in errors), errors


@pytest.mark.parametrize("model", MODELS)
def test_a_baseline_that_differs_from_the_base_file_fails_p2(model, tmp_path):
    backend, files, out, rows, *_ = _generate(model, tmp_path)
    target = next(r for r in rows if r["mode"] == "absolute")

    def edit(body):
        for r in body:
            if (r["name"], r["pft"]) == (target["name"], target["pft"]):
                r["baseline"] = repr(float(r["baseline"]) * 1.01)
        return body

    _rewrite(out, edit)
    errors, _, _ = chk.check(out, backend, files, scratch=tmp_path)
    assert sum(e.startswith("P2 ") for e in errors) == 1, errors


@pytest.mark.parametrize("model", MODELS)
def test_a_blank_baseline_fails_p2_when_the_list_has_the_column(model, tmp_path):
    backend, files, out, rows, *_ = _generate(model, tmp_path)
    target = next(r for r in rows if r["mode"] == "absolute")

    def edit(body):
        for r in body:
            if (r["name"], r["pft"]) == (target["name"], target["pft"]):
                r["baseline"] = ""
        return body

    _rewrite(out, edit)
    errors, _, _ = chk.check(out, backend, files, scratch=tmp_path)
    assert sum(e.startswith("P2 ") and "no baseline" in e for e in errors) == 1, errors


@pytest.mark.parametrize("model", MODELS)
def test_the_model_default_is_never_checked(model, tmp_path):
    """`default` is the model's own value: it may differ from the baseline and lie outside the bounds."""
    backend, files, out, rows, *_ = _generate(model, tmp_path)

    def edit(body):
        for r in body:
            r["default"] = "123456.789"
        return body

    _rewrite(out, edit)
    assert chk.check(out, backend, files, scratch=tmp_path)[:2] == ([], [])


@pytest.mark.parametrize("model", MODELS)
def test_a_baseline_outside_the_bounds_fails_p3(model, tmp_path):
    backend, files, out, rows, *_ = _generate(model, tmp_path)
    target = next(r for r in rows if r["mode"] == "absolute")

    def edit(body):
        for r in body:
            if (r["name"], r["pft"]) == (target["name"], target["pft"]):
                d = float(r["baseline"])
                r["lower_bound"], r["upper_bound"] = repr(d + abs(d)), repr(d + 2 * abs(d))
        return body

    _rewrite(out, edit)
    errors, warnings, _ = chk.check(out, backend, files, scratch=tmp_path)
    assert sum(e.startswith("P3") for e in errors) == 1 and warnings == [], (errors, warnings)


@pytest.mark.parametrize("model", MODELS)
def test_a_list_without_a_baseline_column_warns_when_the_base_file_is_outside(model, tmp_path):
    """An older list has no `baseline` column; the base file's value outside the bounds is a warning."""
    backend, files, out, rows, *_ = _generate(model, tmp_path)
    target = next(r for r in rows if r["mode"] == "absolute")

    def edit(body):
        for r in body:
            if (r["name"], r["pft"]) == (target["name"], target["pft"]):
                d = float(r["baseline"])
                r["lower_bound"], r["upper_bound"] = repr(d + abs(d)), repr(d + 2 * abs(d))
            del r["baseline"]
        return body

    lines = out.read_text().splitlines()
    body = list(csv.DictReader([l for l in lines if not l.startswith("#")]))
    cols = [c for c in body[0] if c != "baseline"]
    body = edit(body)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(body)
    errors, warnings, _ = chk.check(out, backend, files, scratch=tmp_path)
    assert errors == [] and sum(w.startswith("P3") for w in warnings) == 1, (errors, warnings)


def test_the_default_column_is_filled_only_from_the_models_default_file(tmp_path):
    files, groups = _files("pflotran")
    backend = _backend("pflotran")
    seed = yaml.safe_load(open(REPO / "models" / "pflotran" / "curated_seed.yaml"))["parameters"]
    rows, _, _ = gen.build_rows(backend, seed, files, groups, 0.5)
    assert all(r["default"] == "" and r["baseline"] != "" for r in rows)
    rows, _, _ = gen.build_rows(backend, seed, files, groups, 0.5, default_files=files)
    assert all(float(r["default"]) == float(r["baseline"]) for r in rows)


def test_a_bound_that_is_not_a_number_fails_p5(tmp_path):
    backend, files, out, rows, *_ = _generate("pflotran", tmp_path)

    def edit(body):
        body[0]["upper_bound"] = "tbd"
        return body

    _rewrite(out, edit)
    errors, _, n = chk.check(out, backend, files, scratch=tmp_path)
    assert n == len(rows)
    assert any(e.startswith("P5") and "drops a row" in e for e in errors), errors


def test_an_empty_list_fails_p6(tmp_path):
    backend, files, *_ = _generate("pflotran", tmp_path)
    empty = tmp_path / "empty.csv"
    empty.write_text("# nothing\nname,pft,lower_bound,upper_bound\n")
    errors, _, n = chk.check(empty, backend, files, scratch=tmp_path)
    assert n == 0 and errors and errors[0].startswith("P6")


def test_write_back_catches_a_writer_that_writes_another_value(tmp_path, monkeypatch):
    backend, files, out, rows, *_ = _generate("pflotran", tmp_path)
    real = type(backend).write_parameter_file

    def shifted(self, base, mods, output, surface="primary"):
        return real(self, base, {k: v * 1.5 for k, v in mods.items()}, output, surface=surface)

    monkeypatch.setattr(type(backend), "write_parameter_file", shifted)
    errors, _, _ = chk.check(out, backend, files, scratch=tmp_path)
    assert sum(e.startswith("P4") for e in errors) == len(rows), errors[:3]


def test_the_ats_seed_roles_decide_which_parameters_get_rows(tmp_path):
    backend, files, out, rows, seed, omitted, _ = _generate("ats", tmp_path)
    not_calibratable = {n for n, m in seed.items() if (m or {}).get("role") != "calibratable"}
    assert not_calibratable <= {n for n, _ in omitted}
    # every row is a deck address, with no group
    assert all("/" in r["name"] and r["pft"] == "" for r in rows)


def test_a_pflotran_name_with_no_writer_rule_is_reported_not_written(tmp_path):
    backend, files, out, rows, seed, omitted, _ = _generate("pflotran", tmp_path)
    assert {r["name"] for r in rows} <= set(backend._KNOWN_LEAF_NAMES)
    unruled = set(seed) - set(backend._KNOWN_LEAF_NAMES)
    assert unruled and unruled <= {n for n, _ in omitted}
    # a rate constant the deck stores as a logarithm gets a decade each way, not half its value
    rate = next(r for r in rows if r["name"] == "RATE_CONSTANT")
    assert float(rate["baseline"]) < 0
    assert float(rate["upper_bound"]) - float(rate["baseline"]) == pytest.approx(1.0)


def test_ecosim_rows_come_from_more_than_one_surface(tmp_path):
    backend, files, out, rows, *_ = _generate("ecosim", tmp_path)
    surfaces = {r["surface"] for r in rows}
    assert {"primary", "tertiary"} <= surfaces, surfaces
    # an array of two or more dimensions is offered as one factor on the whole array
    multipliers = [r for r in rows if r["mode"] == "multiplier"]
    assert all(r["pft"] == "" and float(r["baseline"]) == 1.0 for r in multipliers)
