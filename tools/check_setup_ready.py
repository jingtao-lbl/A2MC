#!/usr/bin/env python3
"""Goal-conditional 'is this site ready for Phase 0?' preflight for A2MC setup.

Runs the full preparation checklist AFTER the user has sourced a2mc_config.sh + the
site config. It is deliberately GOAL-AWARE, not a rigid list: checks that don't apply
to the user's goal report N/A instead of failing.

  - PFT inventory is required ONLY for PFT-level targets (a MODIS/tower GPP goal that
    calibrates ecosystem fluxes needs no per-PFT breakdown -> N/A).
  - The simulation protocol (ADSP/RGSP/TRANS spin-up) is READ from config and reported,
    not required -- a user who doesn't care about BGC may run no spin-up.
  - FATES base param file / RAG milestone apply only when FATES is enabled.

Universal checks (always required): model path + milestone, site config overrides the
machine config, targets.yaml valid AND its targets mapped to model output variables
with a cost function established, parameter list present, calibration_rounds.yaml
present + consistent with the config (via tools/check_calibration_rounds.py).

Exit 0 = no failures (N/A and INFO don't fail); exit 1 = at least one FAIL.

Usage:
    source a2mc_config.sh
    source use_cases/<Model>_<Case>/config/<case>_config.sh
    python tools/check_setup_ready.py

Companion doc for the milestone step: docs/a2mc_reference/version_association_howto.md.
Author: Jing Tao with Claude.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT_GUESS = Path(__file__).resolve().parent.parent

PASS, FAIL, NA, INFO, WARN = "PASS", "FAIL", "NA", "INFO", "WARN"
_MARK = {PASS: "✓", FAIL: "✗", NA: "–", INFO: "ℹ", WARN: "!"}


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default) or default


def _root() -> Path:
    ucd = env("A2MC_USE_CASE_DIR")
    if not ucd:
        # A fresh clone cannot follow "source the site config" -- there is no site config yet.
        # Route instead of dead-ending; check_stage_ready.py answers the earlier question and
        # needs nothing sourced. (2026-08-19)
        uc = ROOT_GUESS / "use_cases"
        real = [p.name for p in uc.iterdir()
                if p.is_dir() and p.name not in ("TEMPLATE", "__pycache__")
                and not p.name.endswith("_template")] if uc.is_dir() else []
        if not real:
            sys.exit("ERROR: no configured use case in this clone yet — this is first-run setup.\n"
                     "       Start with the `a2mc-init` skill, or run:  "
                     "python3 tools/check_stage_ready.py")
        sys.exit("ERROR: A2MC_USE_CASE_DIR unset — source a2mc_config.sh + the site config first.\n"
                 "       Cases in this clone: " + ", ".join(sorted(real)))
    return Path(ucd).resolve().parent.parent


def _run(argv: list[str]) -> tuple[int, str]:
    try:
        out = subprocess.run(argv, capture_output=True, text=True, cwd=str(_root()))
        return out.returncode, (out.stdout or "") + (out.stderr or "")
    except Exception as e:  # pragma: no cover
        return 1, str(e)


def _load_targets() -> dict:
    tf = env("A2MC_VALIDATION_TARGETS")
    if not tf or not Path(tf).exists():
        return {}
    try:
        import yaml
        with open(tf) as f:
            doc = yaml.safe_load(f) or {}
        return doc.get("targets", {}) or {}
    except Exception:
        return {}


def rounds_tools_for(model):
    """(checker, generator) for the round record, dispatched by ACTIVE MODEL.

    The FATES pair is FATES-config-coupled -- it asserts CIME spin-up phases (`protocol.suplphos`,
    `protocol.suplnitro`) that an adapter round record correctly does not have. Run against
    EcoSIM/PFLOTRAN/ATS it reports a FALSE mismatch and points at the wrong generator. Measured
    2026-08-26 on EcoSIM_BioCON R3: "2 mismatch(es)" from the FATES checker on a round the adapter
    checker passes clean. Same dispatch the targets check already does; this gate was the one place
    that had not been.
    """
    if (model or "fates").strip().lower() == "fates":
        return "tools/check_calibration_rounds.py", "tools/generate_calibration_rounds.py"
    return ("scripts/check_adapter_calibration_rounds.py",
            "scripts/generate_adapter_calibration_rounds.py")


def targets_check_verdict(model: str, rc: int):
    """(blocked, warned) for the targets check, from a validator's exit code.

    THE TWO VALIDATORS HAVE DIFFERENT EXIT-CODE CONTRACTS, and normalising them is half the fix:
      validate_targets_config.py (FATES)  : 0 = clean OR warnings, 1 = errors, 2 = no file
      validate_model_targets.py (adapter) : 0 = clean, 1 = WARNINGS ONLY, 2 = errors

    A bare `rc == 0` test fails an adapter case on warnings while passing a FATES case on warnings.
    EcoSIM_Lusignan has 0 errors and 3 warnings, so dispatching ALONE would have left it ✗ and the
    gate just as unreachable. The gate's contract is "errors block Phase 0, warnings do not".
    """
    if model == "fates":
        return rc != 0, False
    return rc >= 2, rc == 1


def _own_binary_var(root: Path, model: str):
    """The model's own binary variable (`A2MC_<MODEL>_BINARY`), from its spec's `config_bindings`,
    or None for a model that binds none. A CIME model builds per case, has no single archived
    executable and no adapter package, so the check reports N/A for it. Derived from the spec rather
    than listed here, so a model onboarded later is covered without an edit (ATS was missing from
    the hand-kept list that this replaces)."""
    import importlib
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        importlib.import_module(f"models.{model}")
        from models.registry import get_model
        return get_model(model).spec.config_bindings.get("BINARY")
    except Exception:
        return None


def _declared_switches(root: Path, model: str, binary: str):
    """(label, [(key, recommended_value)], note) for the adopted binary, from the case manifest.

    WHY THIS EXISTS. An archived binary's provenance records what is IN it -- commit, checksum,
    size. It records nothing about what must be SET to get the behaviour it was built for, and a
    compiled-in default-off switch is invisible in a run log: its absence from a namelist is
    byte-identical to a deliberate choice to leave it off. Measured 2026-09-04: EcoSIM's
    `guard_floor_dying_stand` shipped 2026-08-20, was compiled into every binary since, was
    enabled only by one round's per-cohort relaunch runbook, and reached no case template. It was
    therefore OFF for EcoSIM_TeRaCON R1, which lost 8 of its first 364 cases to an abort the
    binary already knew how to suppress. Nothing in the setup gate could have asked.
    """
    import json
    label = Path(binary).parent.name
    man = Path(env("A2MC_USE_CASE_DIR", "")) / "config" / "binary_archive_manifest.json"
    if not man.is_file():
        return label, None, f"no binary_archive_manifest.json beside this case's config"
    try:
        entries = json.loads(man.read_text())["archives"]
    except Exception as exc:                                    # pragma: no cover - malformed json
        return label, None, f"cannot read {man.name}: {exc}"
    entry = next((e for e in entries if e.get("label") == label), None)
    if entry is None:
        return label, None, (f"'{label}' is not in {man.name} -- run "
                             f"tools/binary_archive_manifest.py --generate")
    decl = (entry.get("runtime_switches") or "").strip()
    if not decl:
        return label, [], "the manifest records no runtime_switches for this binary"
    # "key=.true. RECOMMENDED ..." -- take each key=value pair, ignore the prose around it.
    import re
    pairs = re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\.\w+\.|[-\w.]+)", decl)
    return label, pairs, decl


def _namelist_sets(nml: Path, key: str):
    """The value `key` is set to in a namelist file, or None if it does not appear."""
    import re
    if not nml.is_file():
        return None
    for ln in nml.read_text(errors="replace").splitlines():
        ln = ln.split("!", 1)[0]                                # strip comments; ! is the marker
        m = re.match(r"\s*%s\s*=\s*(\S+?),?\s*$" % re.escape(key), ln, re.I)
        if m:
            return m.group(1)
    return None


def check_binary_switches(add, root: Path, model: str):
    """Does this case SET the runtime switches its adopted binary declares?"""
    grp = "Binary provenance"
    var = _own_binary_var(root, model)
    if not var:
        add(grp, NA, "adopted-binary runtime switches",
            f"{model} builds per case (CIME) — no single archived binary")
        return
    # A2MC reads the shared A2MC_MODEL_BINARY, which the site config binds from `var`; the
    # lookup refuses a binding that is missing or holds another value.
    from models.registry import concept_from_env
    try:
        binary = concept_from_env(model, "BINARY") or ""
    except ValueError as e:
        add(grp, FAIL, "the binary's shared name is bound from the case's own", str(e))
        return
    if not binary:
        add(grp, NA, "adopted-binary runtime switches", f"{var} unset")
        return
    if "/build/" in binary and "/build_archive/" not in binary:
        add(grp, FAIL, "binary is an ARCHIVE, not the live build tree",
            f"{binary} — one rebuild overwrites it in place and a queued job resolves its exe at "
            f"RUN time (feedback_bind_runs_to_archived_binaries)")
        return
    add(grp, PASS if Path(binary).exists() else FAIL, "adopted binary exists",
        binary)

    label, pairs, note = _declared_switches(root, model, binary)
    if pairs is None:
        add(grp, WARN, "binary declares its required runtime switches", note)
        return
    if not pairs:
        add(grp, INFO, "binary declares its required runtime switches", note)
        return

    # The namelist the ensemble is materialized FROM is the one that decides.
    # PER-MODEL form ONLY, verified against the shipped configs: EcoSIM exports
    # A2MC_ECOSIM_BASE_NAMELIST. A generic `A2MC_BASE_NAMELIST` fallback was written here first and
    # REMOVED -- it exists nowhere in the repo, so it would have been a second name for a quantity
    # that already has one, with zero readers to justify it.
    nml = Path(env(f"A2MC_{model.upper()}_BASE_NAMELIST"))
    if not nml.is_file():
        add(grp, WARN, f"{label} declares {len(pairs)} switch(es); cannot check the namelist",
            f"A2MC_{model.upper()}_BASE_NAMELIST is unset or does not point at a file")
        return
    for key, want in pairs:
        got = _namelist_sets(nml, key)
        if got is None:
            add(grp, WARN, f"{key} is NOT set in {nml.name}",
                f"{label} recommends {key}={want}. A namelist read does not require the key, so "
                f"its absence is SILENT and leaves the compiled-in default. Set it deliberately, "
                f"either way.")
        elif got.lower() != want.lower():
            add(grp, INFO, f"{key} = {got} in {nml.name}",
                f"deliberate: {label} recommends {want}")
        else:
            add(grp, PASS, f"{key} = {got} in {nml.name}", f"matches what {label} recommends")


#: EcoSIM's scoring-calendar checker is a script of the EcoSIM case template, not a root tool: only
#: EcoSIM cases need it. A case made from the template carries its own copy under scripts/.
CALENDAR_CHECK = "check_ecosim_validation_years.py"
CALENDAR_CHECK_TEMPLATE = "use_cases/EcoSIM_template/scripts/" + CALENDAR_CHECK


def calendar_check_path(use_case_dir: str = "") -> str:
    """The case's own copy of the calendar checker when it has one, else the EcoSIM template's."""
    own = Path(use_case_dir) / "scripts" / CALENDAR_CHECK if use_case_dir else None
    return str(own) if own is not None and own.is_file() else CALENDAR_CHECK_TEMPLATE


#: The adapter models that have a tested-parameters tool, tools/check_<model>_tested_params_in_kb.py.
KB_COVERAGE_MODELS = ("ecosim", "pflotran", "ats", "dvmdostem", "ecosys")


def check_ecosim_calendar_and_kb(add, run, py: str, model: str, param_list: str) -> None:
    """Two rows: the SCORING calendar is the run's calendar (EcoSIM), and the knowledge base covers
    every parameter this round tests (each model in KB_COVERAGE_MODELS, through its own tool).

    Both are checked before Phase 0 because it is the last moment either is free to fix: a
    calendar wrong at submission scores the whole round over the wrong years with every count
    still correct, and a parameter the knowledge base cannot connect to an output leaves diagnosis
    to reason about it blind. The calendar check's warnings do not block; its errors, and a
    calendar it cannot read at all, do. The coverage check FAILs on any failing parameter
    (Decision 5 of the checker-wiring plan) and when it could not run. `run(argv)` returns
    (exit code, stdout + stderr), so a test can feed each checker's output.
    """
    if model != "ecosim":
        add("Scoring calendar", NA, "scoring calendar vs the run's namelist", "EcoSIM only")
    else:
        rc, out = run([py, calendar_check_path(env("A2MC_USE_CASE_DIR"))])
        lines = out.splitlines()
        errs = [ln.strip()[len("ERROR"):].strip() for ln in lines if ln.startswith("ERROR")]
        nwarn = sum(1 for ln in lines if ln.startswith("WARN"))
        add("Scoring calendar", PASS if rc == 0 else WARN if rc == 1 else FAIL,
            "scoring calendar matches the run's start_date and forc_periods (check_ecosim_validation_years.py)",
            "" if rc == 0 else
            f"{nwarn} warning(s) — do not block Phase 0; run it directly to review" if rc == 1 else
            ("; ".join(errs[:2]) or "run it directly for details"))

    if model not in KB_COVERAGE_MODELS:
        add("Knowledge base", NA, "tested parameters covered by the knowledge base",
            "adapter models only: " + ", ".join(KB_COVERAGE_MODELS))
        return
    tool = f"check_{model}_tested_params_in_kb.py"
    rc, out = run([py, f"tools/{tool}", "--param-list", param_list or "<unset>"])
    bad: dict = {}
    for ln in out.splitlines():
        # "  <name> <check> <message>"; a name may hold spaces (an ATS parameter), so it runs up
        # to the first check code
        m = re.match(r"^  (.+?)\s+([SGKW]\d)\s", ln)
        if m and m.group(2) not in bad.setdefault(m.group(1), []):
            bad[m.group(1)].append(m.group(2))
    head = next((ln.strip() for ln in out.splitlines()
                 if " KB coverage of " in ln or ln.startswith("NOT CHECKED")), "")
    add("Knowledge base", PASS if rc == 0 else FAIL,
        f"every tested parameter is covered by the knowledge base ({tool})",
        head if rc == 0 else
        ("failing: " + ", ".join(f"{n} ({' '.join(c)})" for n, c in bad.items())) if bad else
        (head or f"exit {rc} — run it directly for details"))


def main() -> None:
    root = _root()
    py = sys.executable
    fates_on = "fates" in env("A2MC_ELM_OPTIONS").lower() or bool(env("A2MC_FATES_PARTEH_MODE"))
    targets = _load_targets()
    pft_targets = {k: v for k, v in targets.items()
                   if isinstance(k, str) and k[:3] == "PFT" and "_" in k and k[3].isdigit()}
    pft_level = bool(pft_targets)

    results: list[tuple[str, str, str, str]] = []  # (group, status, label, detail)

    def add(group: str, status: str, label: str, detail: str = ""):
        results.append((group, status, label, detail))

    # ---- Universal ----
    mp = env("A2MC_MODEL_PATH")
    add("Model + milestone", PASS if mp and Path(mp).exists() else FAIL,
        "A2MC_MODEL_PATH set and exists", mp or "<unset>")

    # The milestone check is DISPATCHED BY MODEL, like the targets and round-record checks below.
    # An adapter model (EcoSIM, PFLOTRAN, ATS) used to fall into the "FATES off — N/A" branch, so
    # its checkout was never matched to a knowledge profile at the gate the skills call universal
    # (audit 20260923b, F07). model_preflight's verdicts map onto the gate's statuses: match PASS,
    # DRIFT WARN (proceed, the choice is recorded in the research plan), NO MILESTONE / CANNOT
    # VERIFY FAIL. WARN does not block Phase 0.
    model_key = (env("A2MC_MODEL") or "fates").strip().lower()
    if model_key != "fates":
        if mp and Path(mp).exists():
            rc, out = _run([py, "tools/model_preflight.py", "--model", model_key, "--checkout", mp])
            verdict = next((ln.strip()[len("VERDICT:"):].strip() for ln in out.splitlines()
                            if ln.strip().startswith("VERDICT:")), "")
            status = {0: PASS, 3: WARN}.get(rc, FAIL)
            add("Model + milestone", status,
                "checkout matches a registered knowledge profile" if rc == 0 else
                "checkout vs registered knowledge profile",
                verdict or f"python tools/model_preflight.py --model {model_key} --checkout <path> (exit {rc})")
        else:
            add("Model + milestone", FAIL, "checkout vs registered knowledge profile",
                "no checkout to verify (A2MC_MODEL_PATH unset or missing)")
    elif fates_on:
        rc, out = _run([py, "scripts/rag_match.py"])
        sel = next((ln.strip() for ln in out.splitlines() if "Selection:" in ln), "")
        matched = rc == 0 and "no_match" not in out.lower()
        add("Model + milestone", PASS if matched else FAIL,
            "checkout matches a registered RAG milestone",
            sel or "see: python scripts/rag_match.py (docs/a2mc_reference/version_association_howto.md)")
    else:
        add("Model + milestone", NA, "RAG milestone match", "ELM without FATES — no RAG milestone applies")

    # site config overrides machine config
    sc = env("A2MC_SITE_CONFIG")
    site_ok = bool(sc) and Path(sc).exists() and bool(env("A2MC_ENSEMBLE_NAME")) and bool(env("A2MC_USE_CASE_DIR"))
    add("Config layering", PASS if site_ok else FAIL,
        "site config sourced + overrides a2mc_config.sh",
        f"A2MC_SITE_CONFIG={Path(sc).name if sc else '<unset>'}, ENSEMBLE_NAME={env('A2MC_ENSEMBLE_NAME') or '<unset>'}")

    # DERIVED-VARIABLE CONSISTENCY -- the RELATIONSHIPS, not the values.
    #
    # A site config computes A2MC_N_PARAMS from the param list, and ENSEMBLE_NAME / OUTPUT_DIR
    # from N_PARAMS + N_SAMPLES + OUTPUT_ROOT, all at ITS source time. A per-round wrapper that
    # overrides an INPUT afterwards -- a new param list, a version-tagged output root -- does not
    # re-run the derivation, so the outputs keep the PREVIOUS round's values. Every variable then
    # looks plausible read on its own, which is why the check above ("ENSEMBLE_NAME is set") passes
    # and this one is needed: only the relationship between them is wrong.
    #
    # Measured on EcoSIM_Lusignan R2 (2026-10-09): the round resolved to
    # ENSEMBLE_NAME=R1b_54Para_SobolSeq4096 with OUTPUT_DIR under the R1b output root, against a
    # 59-row parameter list. Submitting it would have materialized 4096 cases INTO the completed,
    # converged R1b directory while sampling 54 of 59 parameters. The site config's own comment
    # had already named this gap: "check_setup_ready.py cannot catch it: it reports ENSEMBLE_NAME,
    # which looks right, and never asserts OUTPUT_DIR contains it."
    en, od, orr = env("A2MC_ENSEMBLE_NAME"), env("A2MC_OUTPUT_DIR"), env("A2MC_OUTPUT_ROOT")
    if en and od and orr:
        under_root = od == orr or od.startswith(orr.rstrip("/") + "/")
        ends_with_name = od.rstrip("/").endswith(en)
        both = under_root and ends_with_name
        why = []
        if not under_root:
            why.append(f"OUTPUT_DIR is not under OUTPUT_ROOT ({orr})")
        if not ends_with_name:
            why.append(f"OUTPUT_DIR does not end in ENSEMBLE_NAME ({en})")
        add("Config layering", PASS if both else FAIL,
            "OUTPUT_DIR is derived from the CURRENT ENSEMBLE_NAME + OUTPUT_ROOT",
            od if both else "; ".join(why) + " — a per-round override changed an input and the "
                            "derivation downstream of it did not re-run")
    else:
        add("Config layering", NA, "OUTPUT_DIR derivation",
            "ENSEMBLE_NAME / OUTPUT_DIR / OUTPUT_ROOT not all set")

    # targets.yaml valid -- DISPATCHED BY MODEL.
    #
    # There are two target validators and they are not interchangeable.
    # `validate_targets_config.py` is FATES-shaped (rule R1 wants `PFT<id>_<var>` names, S3 wants a
    # `time_year`/`time_month` anchor); `validate_model_targets.py` is the model-generic one that
    # understands `variable`/`reduce`/`window_years`. Running the FATES one on an adapter case
    # produced exactly 2 spurious errors PER TARGET -- measured 2026-08-16: EcoSIM_BioCON 6,
    # EcoSIM_Lusignan 6, PFLOTRAN_miniLEO 22 -- so this gate could NEVER pass for two thirds of the
    # onboarded models, and never had. Audit: memory/dev_logs_adapterkit/20260816b.
    #
    # FATES keeps the previous behaviour byte-for-byte: it is the only validator that understands
    # SZPF resolution and the PFT<id>_<var> contract.
    active_model = (os.environ.get("A2MC_MODEL", "") or "fates").strip().lower()
    if active_model == "fates":
        rc, out = _run([py, "tools/validate_targets_config.py"])
        _which = "validate_targets_config.py"
    else:
        _tgt = env("A2MC_VALIDATION_TARGETS") or str(
            Path(env("A2MC_USE_CASE_DIR") or ".") / "validation" / "targets.yaml")
        # The case's base namelist activates outputs too (its hist_fincl1, which the backend keeps),
        # so the validator is given it when the model has one, under the same per-model name the
        # binary-switch check below reads.
        _nml = env(f"A2MC_{active_model.upper()}_BASE_NAMELIST")
        rc, out = _run([py, "tools/validate_model_targets.py",
                        "--model", active_model, "--targets", _tgt]
                       + (["--namelist", _nml] if _nml and Path(_nml).is_file() else []))
        _which = f"validate_model_targets.py --model {active_model}" + (" --namelist" if _nml else "")

    # THE TWO VALIDATORS HAVE DIFFERENT EXIT-CODE CONTRACTS. Normalise here, or dispatching
    # alone would leave the gate just as unreachable:
    #   validate_targets_config.py (FATES) : 0 = clean OR warnings, 1 = errors, 2 = no file
    #   validate_model_targets.py (adapter): 0 = clean, 1 = WARNINGS ONLY, 2 = errors
    # A bare `rc == 0` test therefore FAILS an adapter case on warnings while PASSING a FATES case
    # on warnings. EcoSIM_Lusignan has 0 errors and 3 warnings, so it would still have been ✗.
    # The gate's contract is "errors block Phase 0, warnings do not" -- apply it to both.
    _blocked, _warned = targets_check_verdict(active_model, rc)
    add("Targets + cost fn", FAIL if _blocked else PASS, _which,
        "run it directly for details" if _blocked
        else ("warnings only (do not block Phase 0) — run it directly to review" if _warned else ""))

    # targets mapped to model output variables + cost function established
    if not targets:
        add("Targets + cost fn", FAIL, "targets present + mapped to output variables",
            "no targets found in targets.yaml")
    else:
        missing_var = [k for k, v in targets.items()
                       if not (isinstance(v, dict) and str(v.get("variable", "")).strip()
                               and "TODO" not in str(v.get("variable", "")))]
        def _has_obs(v):
            # valid if a scalar snapshot `observed`, OR a non-empty time-series `observations:` list
            if isinstance(v.get("observed"), (int, float)):
                return True
            obs = v.get("observations")
            return isinstance(obs, list) and len(obs) > 0
        missing_obs = [k for k, v in targets.items() if not (isinstance(v, dict) and _has_obs(v))]
        add("Targets + cost fn", PASS if not missing_var else FAIL,
            "every target mapped to a model output variable",
            "" if not missing_var else f"missing/placeholder `variable`: {missing_var}")
        add("Targets + cost fn", PASS if not missing_obs else FAIL,
            "every target has an observed value + uncertainty",
            "" if not missing_obs else f"missing numeric `observed`: {missing_obs}")
        # cost function established
        try:
            import yaml
            cc = (yaml.safe_load(open(env("A2MC_VALIDATION_TARGETS"))) or {}).get("cost_config", {}) or {}
        except Exception:
            cc = {}
        cost_ok = bool(cc.get("error_method")) and bool(cc.get("aggregation_method"))
        add("Targets + cost fn", PASS if cost_ok else FAIL, "cost function established (cost_config)",
            f"error_method={cc.get('error_method')}, aggregation={cc.get('aggregation_method')}"
            if cost_ok else "cost_config missing error_method/aggregation_method (confirm with user)")

    # parameter list + salib
    pl = env("A2MC_PARAM_LIST_FILE")
    add("Parameters", PASS if pl and Path(pl).exists() else FAIL,
        "parameter list file exists", Path(pl).name if pl else "<unset>")
    # N_PARAMS must equal the list's own row count. It is DERIVED in every shipped site config
    # for exactly this reason, so a mismatch means a later override repointed the list without
    # re-deriving -- and the sample would then be built in the WRONG DIMENSION, silently: the
    # sampler takes the first N_PARAMS rows and the extra parameters never vary.
    npar = env("A2MC_N_PARAMS")
    if pl and Path(pl).exists() and npar:
        rows = sum(1 for ln in Path(pl).read_text().splitlines()
                   if ln.strip() and not ln.startswith("#") and not ln.startswith("name,"))
        match = str(rows) == str(npar).strip()
        add("Parameters", PASS if match else FAIL,
            "A2MC_N_PARAMS equals the parameter list's row count",
            f"{npar} rows" if match else
            f"A2MC_N_PARAMS={npar} but {Path(pl).name} has {rows} data rows — the sample would be "
            f"built in the wrong dimension and the surplus parameters would never vary")

    sp = env("A2MC_SALIB_PROBLEM_FILE")
    add("Parameters", PASS if sp and Path(sp).exists() else NA,
        "SALib problem file", (Path(sp).name if sp and Path(sp).exists()
                               else "not yet generated — Phase 0 create_parameter_sample.py writes it"))

    # THE ENSEMBLE MATRIX BELONGS TO THIS ROUND, checked by its SHAPE rather than its name.
    #
    # A per-round config wrapper that overrides the parameter list but inherits
    # A2MC_ENSEMBLE_MATRIX_FILE points the sampler at the PREVIOUS round's matrix, and the sampler
    # writes there by default -- destroying the record of what that round sampled. Measured on
    # EcoSIM_Lusignan R2 (2026-10-09): the wrapper resolved to R1b's `..._r1_matrix.txt`, a
    # committed 4096 x 54 file cited by the round ledger, R1b's Phase-0 notes and two sensitivity
    # artifacts, while R2 needs 61 columns.
    #
    # The shape is the right test, not the filename: a round-tagged name is a convention a case may
    # not follow, while "this matrix has a different number of PARAMETERS than the list I am about
    # to sample" is true by derivation and cannot be argued with. A matrix that does not yet exist
    # is the normal pre-sampling state and is NOT an error.
    mf = env("A2MC_ENSEMBLE_MATRIX_FILE")
    if mf and Path(mf).is_file() and npar:
        try:
            first = next((ln for ln in Path(mf).read_text().splitlines()
                          if ln.strip() and not ln.lstrip().startswith("#")), "")
            cols = len(first.split())
        except OSError:
            cols = 0
        if cols and str(cols) != str(npar).strip():
            add("Parameters", FAIL, "the ensemble matrix matches THIS round's dimension",
                f"{Path(mf).name} has {cols} columns but A2MC_N_PARAMS={npar} — this matrix "
                f"belongs to a different round, and the sampler writes to this path BY DEFAULT, "
                f"so generating a sample here would overwrite that round's record")
        elif cols:
            add("Parameters", PASS, "the ensemble matrix matches THIS round's dimension",
                f"{Path(mf).name}: {cols} columns")

    check_ecosim_calendar_and_kb(add, _run, py, active_model, env("A2MC_PARAM_LIST_FILE"))

    # calibration_rounds.yaml present + consistent
    cr = root / "use_cases" / Path(env("A2MC_USE_CASE_DIR")).name / "config" / "calibration_rounds.yaml"
    # DISPATCH BY MODEL, like the targets check above. The FATES generator/checker pair is
    # FATES-config-coupled: it asserts CIME spin-up phases (protocol.suplphos / suplnitro) that an
    # adapter round record correctly does not have, so running it against EcoSIM/PFLOTRAN/ATS
    # reported a FALSE mismatch and told the user to regenerate with the wrong generator. Measured
    # 2026-08-26 on EcoSIM_BioCON R3: the FATES checker reported "2 mismatch(es)" on a round the
    # adapter checker passes clean. `onboard-case` already warns the two are not interchangeable;
    # this gate was the one place that had not been dispatched.
    _checker, _generator = rounds_tools_for(active_model)
    if not cr.exists():
        add("Round record", FAIL, "calibration_rounds.yaml exists",
            f"missing — generate: python {_generator} --round 1 --write")
    else:
        rc, out = _run([py, _checker])
        add("Round record", PASS if rc == 0 else FAIL,
            f"calibration_rounds.yaml consistent with config ({Path(_checker).name})",
            "" if rc == 0 else f"mismatch — run {_checker} for the diff")

    # ---- Conditional ----
    if pft_level:
        pfts = env("A2MC_PFTS")
        base = env("A2MC_BASE_PARAM_FILE")
        valid_ids: set[int] = set()
        try:
            sys.path.insert(0, str(root))
            from tools.fates_utils import get_pft_names_from_file  # type: ignore
            valid_ids = set(get_pft_names_from_file(base).keys()) if base and Path(base).exists() else set()
        except Exception:
            pass
        want = {int(x) for x in pfts.split(",") if x.strip().isdigit()} if pfts else set()
        tgt_pfts = {int(v.get("pft")) for v in pft_targets.values() if isinstance(v, dict) and v.get("pft")}
        problems = []
        if not want:
            problems.append("A2MC_PFTS unset")
        if valid_ids and not want <= valid_ids:
            problems.append(f"A2MC_PFTS {sorted(want - valid_ids)} not in base file PFTs {sorted(valid_ids)}")
        if valid_ids and not tgt_pfts <= valid_ids:
            problems.append(f"target PFTs {sorted(tgt_pfts - valid_ids)} not in base file")
        add("PFT inventory (PFT-level goal)", PASS if not problems else FAIL,
            "A2MC_PFTS set + PFT ids valid in the base param file",
            f"A2MC_PFTS={pfts}" if not problems else "; ".join(problems))
    else:
        add("PFT inventory", NA, "PFT inventory / A2MC_PFTS",
            "ecosystem-level goal (no PFT-level targets) — PFT inventory not required")

    if fates_on:
        base = env("A2MC_BASE_PARAM_FILE")
        add("FATES base file", PASS if base and Path(base).exists() else FAIL,
            "FATES base parameter file exists", base or "<unset>")
    else:
        add("FATES base file", NA, "FATES base parameter file", "FATES off — N/A")

    # ---- the CONFIGURED base must be READABLE BY THE BUILT BINARY ----
    # `tools/model_check_input_compat.py` has always been able to catch an input the binary cannot
    # read, and every adapter skill names it -- but nothing RAN it against A2MC_BASE_PARAM_FILE, so
    # it stayed a manual step and got skipped. Measured 2026-10-10 on EcoSIM_Lusignan R2: the round
    # config pointed at the collaborator's latest bundle file, which is the right SCIENCE and is
    # missing seven of the 132 variables `PlantInfoMod.F90` reads in a flat unconditional block.
    # `ncd_getvar` takes no optional flag, so one missing name is an ENDRUN at plant-file read --
    # all 8192 cases would have died at startup, and no pre-submit gate would have said so.
    # This is cheap (it greps the checkout's reader and lists the file's variables) and it is the
    # difference between losing a round at submission and losing it at the first case.
    _base = env("A2MC_BASE_PARAM_FILE")
    _checkout = env("A2MC_MODEL_PATH")
    _compat = root / "tools" / "model_check_input_compat.py"
    if active_model == "fates":
        add("Base readable by binary", NA, "input file carries every variable the binary reads",
            "FATES reads its parameter file through a different path — N/A")
    elif not (_base and _checkout and _compat.exists()):
        add("Base readable by binary", FAIL,
            "input file carries every variable the binary reads",
            "cannot check: " + ", ".join(
                n for n, v in (("A2MC_BASE_PARAM_FILE", _base), ("A2MC_MODEL_PATH", _checkout),
                               (str(_compat), _compat.exists())) if not v) or "unknown")
    else:
        rc, out = _run([py, str(_compat), "--model", active_model,
                        "--checkout", _checkout, "--param-file", _base])
        missing = ""
        for line in (out or "").splitlines():
            if "missing" in line or "INCOMPATIBLE" in line:
                missing = line.strip(); break
        add("Base readable by binary", PASS if rc == 0 else FAIL,
            "input file carries every variable the binary reads",
            Path(_base).name if rc == 0 else (missing or "INCOMPATIBLE — run model_check_input_compat.py"))

    # ---- EVERY declared surface's character records must survive the binary's trim() ----
    # The compat check above is declared against the PRIMARY surface's reader, so it can only be
    # run on that one file. Padding is a property of any surface: a record padded with NULs where
    # the file's others use blanks survives `trim()` and lands inside the last field, so the read
    # fails at startup on a file every other gate calls well-formed.
    _surfaces = [(n, env(v)) for n, v in (
        ("primary", "A2MC_BASE_PARAM_FILE"), ("secondary", "A2MC_SECONDARY_PARAM_FILE"),
        ("tertiary", "A2MC_BASE_PARAM_FILE_3"), ("quaternary", "A2MC_BASE_PARAM_FILE_4"))
        if env(v)]
    if active_model == "fates":
        add("Surface records readable", NA, "character records use one pad byte per surface",
            "FATES reads its parameter file through a different path — N/A")
    elif not _surfaces:
        add("Surface records readable", FAIL, "character records use one pad byte per surface",
            "no surface declared (A2MC_BASE_PARAM_FILE unset)")
    else:
        _bad, _ok = [], []
        for _name, _path in _surfaces:
            _rc, _out = _run([py, str(_compat), "--model", active_model,
                              "--padding-only", "--param-file", _path])
            if _rc == 0:
                _ok.append(_name)
            else:
                _detail = next((l.strip() for l in (_out or "").splitlines()
                                if ":" in l and "record(s)" in l), "unreadable")
                _bad.append(f"{_name} ({Path(_path).name}): {_detail}")
        add("Surface records readable", PASS if not _bad else FAIL,
            "character records use one pad byte per surface",
            f"{len(_ok)} surface(s) clean: {', '.join(_ok)}" if not _bad else "; ".join(_bad))

    # protocol is INFORMATIONAL (read from config, not required)
    def yr(p):
        return env(f"A2MC_{p}_YEARS", "0")
    proto = "; ".join(
        f"{p}: {yr(p)}yr suplP={env(f'A2MC_{p}_SUPLPHOS','NONE')}/suplN={env(f'A2MC_{p}_SUPLNITRO','NONE')}"
        for p in ("ADSP", "RGSP", "TRANS"))
    add("Simulation protocol", INFO, "configured protocol (confirm it matches the goal)", proto)

    check_binary_switches(add, root, env("A2MC_MODEL", "fates").lower())

    # ---- report ----
    order = ["Model + milestone", "Config layering", "Targets + cost fn", "Scoring calendar",
             "Parameters", "Knowledge base", "Round record", "PFT inventory (PFT-level goal)", "PFT inventory", "FATES base file",
             "Base readable by binary",
             "Simulation protocol", "Binary provenance"]
    # Any group NOT named in `order` is appended rather than dropped. `seen_groups` used to be
    # exactly `order`-filtered, so a check whose group was not listed was COUNTED in the verdict
    # and never PRINTED -- the reader got "1 check(s) FAILED" with no failing row anywhere above
    # it. Measured 2026-10-10 when "Base readable by binary" was added. A gate nobody can read is
    # worse than no gate, because the count says something is wrong and the report says nothing is.
    seen_groups = ([g for g in order if any(r[0] == g for r in results)]
                   + [g for g in dict.fromkeys(r[0] for r in results) if g not in order])
    print(f"A2MC setup readiness — site '{Path(env('A2MC_USE_CASE_DIR')).name}' "
          f"({env('A2MC_MODEL') or ('FATES' if fates_on else 'ELM-only')}, "
          f"{'PFT-level' if pft_level else 'ecosystem-level'} targets)\n")
    for g in seen_groups:
        print(f"  {g}:")
        for grp, status, label, detail in results:
            if grp != g:
                continue
            line = f"    [{_MARK[status]}] {label}"
            if detail:
                line += f"   {detail}"
            print(line)
    n_fail = sum(1 for _, s, _, _ in results if s == FAIL)
    print()
    if n_fail:
        print(f"✗ {n_fail} check(s) FAILED — not ready for Phase 0. Resolve the ✗ items above.")
        sys.exit(1)
    print("✓ setup is ready for Phase 0 (all applicable checks pass; N/A items don't apply to this goal).")


if __name__ == "__main__":
    main()
