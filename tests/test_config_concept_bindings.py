"""The shared configuration concepts: one name A2MC reads, bound in each config from the model's own.

visibility: public

Plan 20261112e, Part 4.1. A quantity every model has in its own form (its binary, its runtime
modules, its run template, its run hooks, its binary hash, its commit) has a shared name,
`A2MC_MODEL_<ROLE>`, which A2MC code reads. Each model keeps its own variable, `A2MC_<MODEL>_<ROLE>`,
which only its site configs set, and the site config sets the shared name from it on the next line.
Each model's `spec.py` declares the binding (`config_bindings`) or why there is none
(`config_not_applicable`).

What would make these FAIL:
  * a spec that leaves a role undeclared, or declares one twice;
  * a config that sets a model's own variable without binding the shared name on the next line, or
    that does not clear the shared names right after `A2MC_MODEL`, so a value from another model's
    case survives;
  * a sourced config (round wrappers included) whose shared value differs from the model's own;
  * a backend that accepts a missing or mismatched binding, another model's values, or a value for
    a concept its model does not bind;
  * A2MC code (backends, scripts, tools, case job scripts) reading a per-model name directly;
  * the config scan missing a model template's config, which every copy of the framework carries.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from models.base import CONCEPT_ROLES, ConceptBindingError, concept_name, concept_value  # noqa: E402

MODELS = ("ecosim", "pflotran", "ats")
ROLE_ALT = "|".join(sorted(CONCEPT_ROLES, key=len, reverse=True))   # BINARY_SHA256 before BINARY
OWN_ASSIGN = re.compile(rf'^(\s*)export (A2MC_(?:ECOSIM|PFLOTRAN|ATS)_({ROLE_ALT}))=')
MODEL_ASSIGN = re.compile(r'^export A2MC_MODEL="(ecosim|pflotran|ats)"\s*$')


def _spec(model):
    importlib.import_module(f"models.{model}")
    from models.registry import get_model
    return get_model(model).spec


def _git_ls(*pathspec):
    return subprocess.run(["git", "ls-files", "--", *pathspec], cwd=REPO, capture_output=True,
                          text=True, check=True).stdout.split()


def _configs():
    """Every tracked config that sets a model's own concept variable."""
    out = [p for p in _git_ls("use_cases/*/config/*.sh")
           if any(OWN_ASSIGN.match(l) for l in (REPO / p).read_text().splitlines())]
    # The scan must find every model template's config, which every copy of the framework carries.
    # A count of the development repository's cases is the wrong floor: no downstream copy has them.
    templates = [p for p in _git_ls("use_cases/*_template/config/*_config.sh",
                                    "use_cases/TEMPLATE/config/*_template_config.sh")
                 if re.match(r"use_cases/(?:(?:EcoSIM|PFLOTRAN|ATS)_template/|TEMPLATE/config/(?:ecosim|pflotran|ats)_)", p)]
    missing = sorted(set(templates) - set(out))
    assert templates and not missing, f"the scan found {len(out)} configs and missed {missing}; it went blind"
    return out


def _quotes(s):
    return len(re.findall(r'(?<!\\)"', s))


# ------------------------------------------------------------------------------------- the specs

@pytest.mark.parametrize("model", MODELS + ("_template",))
def test_every_spec_declares_every_role_once(model):
    if model == "_template":
        spec = importlib.import_module("models._template.spec").TEMPLATE_SPEC
        upper = "TEMPLATE"
    else:
        spec, upper = _spec(model), model.upper()
    bound, na = set(spec.config_bindings), set(spec.config_not_applicable)
    assert bound | na == set(CONCEPT_ROLES) and not bound & na, (bound, na)
    for role, own in spec.config_bindings.items():
        assert own == f"A2MC_{upper}_{role}", own
    assert all(r.strip() for r in spec.config_not_applicable.values())


# ----------------------------------------------------------------------------- the configs, read

@pytest.mark.parametrize("path", _configs())
def test_each_own_assignment_is_bound_on_the_next_line(path):
    lines = (REPO / path).read_text().splitlines()
    for i, line in enumerate(lines):
        m = OWN_ASSIGN.match(line)
        if not m:
            continue
        j, q = i, _quotes(line)
        while q % 2:
            j += 1
            q += _quotes(lines[j])
        indent, own, role = m.groups()
        want = f'{indent}export {concept_name(role)}="${{{own}}}"'
        assert j + 1 < len(lines) and lines[j + 1] == want, \
            f"{path}:{j + 2}: expected `{want.strip()}` after the statement setting {own}"


@pytest.mark.parametrize("path", _configs())
def test_a_model_config_clears_the_shared_names_before_binding_any(path):
    lines = (REPO / path).read_text().splitlines()
    model_at = [i for i, l in enumerate(lines) if MODEL_ASSIGN.match(l)]
    if not model_at:                       # a round wrapper: it sources a base config that does this
        assert any(re.match(r"^\s*(source|\.) ", l) for l in lines), f"{path}: sets no A2MC_MODEL and sources nothing"
        return
    unset_at = [i for i, l in enumerate(lines) if l.startswith("unset ") and "A2MC_MODEL_BINARY" in l]
    assert unset_at, f"{path}: does not clear the shared concept names"
    assert set(lines[unset_at[0]].split()[1:]) == {concept_name(r) for r in CONCEPT_ROLES}
    first_bind = min(i for i, l in enumerate(lines) if re.match(r"^\s*export A2MC_MODEL_[A-Z_]+=", l))
    assert model_at[0] < unset_at[0] < first_bind


@pytest.mark.parametrize("model", ("pflotran", "ats"))
def test_no_config_sets_a_concept_its_model_does_not_bind(model):
    na = _spec(model).config_not_applicable
    for path in _configs():
        text = (REPO / path).read_text()
        if f'export A2MC_MODEL="{model}"' not in text:
            continue
        for role in na:
            assert not re.search(rf"^\s*export {concept_name(role)}=", text, re.M), (path, role)


# --------------------------------------------------------------------------- the configs, sourced

def _sourced(*paths):
    """The environment after sourcing `paths` in order, in a clean shell."""
    script = "; ".join(f'source "{p}" >/dev/null 2>&1' for p in paths) + "; env -0"
    r = subprocess.run(["bash", "-c", script], cwd=REPO, capture_output=True, text=True,
                       env={"HOME": os.environ.get("HOME", ""), "PATH": os.environ.get("PATH", "")},
                       timeout=120)
    return dict(kv.split("=", 1) for kv in r.stdout.split("\0") if "=" in kv)


@pytest.mark.parametrize("path", _configs())
def test_a_sourced_config_binds_every_value_it_sets(path):
    env = _sourced(path)
    model = env.get("A2MC_MODEL")
    assert model in MODELS, f"{path}: A2MC_MODEL is {model!r} after sourcing"
    spec = _spec(model)
    for role in CONCEPT_ROLES:
        shared = env.get(concept_name(role), "")
        if role in spec.config_not_applicable:
            assert not shared, (path, role, shared)
        else:
            assert shared == env.get(spec.config_bindings[role], ""), (path, role)
    assert env.get("A2MC_MODEL_COMMIT"), f"{path}: no model commit"


def test_a_case_of_another_model_leaves_nothing_behind():
    """PFLOTRAN_miniLEO sets runtime modules; EcoSIM_BioCON sets none. Sourced in that order in one
    shell, the EcoSIM backend must not see PFLOTRAN's module loads."""
    first = "use_cases/PFLOTRAN_miniLEO/config/pflotran_minileo_config.sh"
    second = "use_cases/EcoSIM_BioCON/config/ecosim_biocon_config.sh"
    if not all((REPO / p).is_file() for p in (first, second)):
        pytest.skip("needs two of the development repository's cases, which a copy of the framework does not carry")
    assert _sourced(first).get("A2MC_MODEL_MODULES"), "premise: the first case sets modules"
    env = _sourced(first, second)
    assert env["A2MC_MODEL"] == "ecosim"
    assert "A2MC_MODEL_MODULES" not in env
    assert env["A2MC_MODEL_BINARY"] == env["A2MC_ECOSIM_BINARY"]
    from models.ecosim.backend import EcoSIMBackend
    assert EcoSIMBackend().concept(env, "MODULES", "default") == "default"


def test_a_round_wrapper_rebinds_what_it_overrides():
    if not (REPO / "use_cases/EcoSIM_Lusignan/config/ecosim_lusignan_config_r2.sh").is_file():
        pytest.skip("needs a development repository case, which a copy of the framework does not carry")
    base = _sourced("use_cases/EcoSIM_Lusignan/config/ecosim_lusignan_config.sh")
    r2 = _sourced("use_cases/EcoSIM_Lusignan/config/ecosim_lusignan_config_r2.sh")
    for role in ("BINARY", "BINARY_SHA256", "COMMIT"):
        assert r2[concept_name(role)] != base[concept_name(role)], f"premise: round 2 overrides {role}"
        assert r2[concept_name(role)] == r2[f"A2MC_ECOSIM_{role}"]


# --------------------------------------------------------------------------------- the lookup

def test_the_lookup_accepts_a_bound_value_and_a_code_built_config():
    spec = _spec("ecosim")
    assert concept_value({"A2MC_MODEL": "ecosim", "A2MC_ECOSIM_BINARY": "/a",
                          "A2MC_MODEL_BINARY": "/a"}, spec, "BINARY") == "/a"
    assert concept_value({"A2MC_MODEL_BINARY": "/b"}, spec, "BINARY") == "/b"
    assert concept_value({}, spec, "BINARY", "dflt") == "dflt"


@pytest.mark.parametrize("config, why", [
    ({"A2MC_ECOSIM_BINARY": "/a"}, "is not set"),
    ({"A2MC_ECOSIM_BINARY": "/new", "A2MC_MODEL_BINARY": "/old"}, "holds '/old'"),
    ({"A2MC_MODEL": "pflotran", "A2MC_MODEL_BINARY": "/p"}, "belongs to a pflotran case"),
])
def test_the_lookup_refuses_a_value_from_elsewhere(config, why):
    with pytest.raises(ConceptBindingError, match=re.escape(why)):
        concept_value(config, _spec("ecosim"), "BINARY")


def test_the_lookup_refuses_a_concept_the_model_does_not_bind():
    with pytest.raises(ConceptBindingError, match="binds no binary_sha256"):
        concept_value({"A2MC_MODEL_BINARY_SHA256": "abc"}, _spec("pflotran"), "BINARY_SHA256")
    assert concept_value({}, _spec("pflotran"), "BINARY_SHA256", "none") == "none"


@pytest.mark.parametrize("model", MODELS)
def test_each_backend_renders_from_the_shared_names(model, tmp_path):
    """The run script a backend writes carries the shared binary, not a default."""
    from models.registry import get_model
    importlib.import_module(f"models.{model}")
    backend = get_model(model)
    own = backend.spec.config_bindings["BINARY"]
    cfg = {"A2MC_MODEL": model, "A2MC_OUTPUT_DIR": str(tmp_path), "A2MC_EXEC_MODE": "hpc",
           "A2MC_HPC_ACCOUNT": "m0000", "A2MC_HPC_WALLTIME": "00:10:00",
           own: "/archive/x/bin", "A2MC_MODEL_BINARY": "/archive/x/bin"}
    with pytest.raises(ConceptBindingError):
        backend.concept({**cfg, "A2MC_MODEL_BINARY": "/stale"}, "BINARY")
    assert backend.concept(cfg, "BINARY") == "/archive/x/bin"


# ------------------------------------------------------------------- A2MC code reads shared names

PY_READ = re.compile(rf"""(?:\.get\(|environ\[|getenv\()\s*["']A2MC_(?:ECOSIM|PFLOTRAN|ATS)_(?:{ROLE_ALT})["']""")
SH_READ = re.compile(rf"\$\{{?A2MC_(?:ECOSIM|PFLOTRAN|ATS)_(?:{ROLE_ALT})\b")


def _reads(path, text):
    pat = PY_READ if path.endswith(".py") else SH_READ
    return [f"{path}:{i}" for i, l in enumerate(text.splitlines(), 1)
            if pat.search(l) and not l.lstrip().startswith("#")]


def test_the_read_patterns_fire_on_a_per_model_read():
    """POSITIVE CONTROL: the two forms the code used before the shared names."""
    assert _reads("x.py", 'b = config.get("A2MC_ECOSIM_BINARY", "ecosim.f90.x")')
    assert _reads("x.py", 'b = os.environ.get("A2MC_PFLOTRAN_BINARY", "")')
    assert _reads("x.sh", 'EXE="${A2MC_ECOSIM_BINARY:?source the site config first}"')
    assert _reads("x.sh", 'eval "$A2MC_PFLOTRAN_MODULES"')
    assert not _reads("x.sh", 'export A2MC_MODEL_BINARY="$A2MC_MODEL_BINARY"')


def test_a2mc_code_reads_no_per_model_concept_name():
    code = _git_ls("models/*.py", "models/*/*.py", "models/*/runtemplates/*", "scripts/*.py",
                   "tools/*.py", "tools/*.sh", "use_cases/*/case_template/*", "use_cases/*/scripts/*")
    assert len(code) > 100, "the code scan went blind"
    found = [hit for p in code for hit in _reads(p, (REPO / p).read_text(errors="replace"))]
    assert not found, "A2MC code reads a per-model concept name; read A2MC_MODEL_<ROLE>:\n  " + "\n  ".join(found)
