# =============================================================================
# ATS SITE CONFIG TEMPLATE — copy to use_cases/ATS_<Case>/config/ats_<case>_config.sh
# =============================================================================
# MODEL-SPECIFIC, SITE-AGNOSTIC. This is ATS's template: a standalone (non-CIME) C++ binary
# built inside Amanzi and driven by an XML ParameterList deck. Do NOT use it for a CIME model
# (FATES), a namelist-driven one (EcoSIM) or a card-deck one (PFLOTRAN): each has its own
# template beside this file.
#
# ATS-specific things this template carries that no other model needs:
#   A2MC_ATS_BINARY       the ATS binary (read by models/ats/backend.py)
#   A2MC_ATS_DECK         the XML deck that IS the parameter file
#   A2MC_ATS_RUNTEMPLATE  the Slurm run template the backend renders per case
#   A2MC_ATS_MODULES      the runtime environment, the same file the binary was built in
#
# Every variable here is one A2MC reads. Replace every <PLACEHOLDER>: a plausible-looking
# value in its place is worse than the placeholder, because it looks like a working config.
#
# Source order — the machine config loads FIRST, and this file loads it for you:
#     source a2mc_noncime_config.sh          # NON-CIME: not a2mc_config.sh
#     source use_cases/ATS_<Case>/config/ats_<case>_config.sh
#   Either order works: the machine config is AUTO-SOURCED by this file when it is not
#   already loaded, so the second line ALONE is enough. Sourcing it explicitly first is
#   still correct and still the documented order.
# =============================================================================


SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export A2MC_USE_CASE_DIR="$(dirname "$SCRIPT_DIR")"
export A2MC_SITE_CONFIG="${SCRIPT_DIR}/$(basename "${BASH_SOURCE[0]:-$0}")"
# ---- Auto-source the MACHINE config if it is not already loaded --------------
# Makes driving this case ONE command instead of two:
#     source use_cases/ATS_<Case>/config/ats_<case>_config.sh
#
# WHY. a2mc_noncime_config.sh sets the three loop limits -- A2MC_MAX_EXPERIMENTS,
# A2MC_MAX_SKIP_TESTING, A2MC_CONFIDENCE_THRESHOLD -- which orchestrator.py:3567-3571 reads as its
# argparse defaults and which NO site or round config sets. Sourcing only a site config left all
# three UNSET, silently, with nothing announcing the loss.
#
# THE GUARD has TWO clauses and needs both:
#   A2MC_HPC_MPI_RANKS   set by the NON-CIME machine config and NOT by the CIME one,
#                        so it tells the two families apart and a wrong choice gets REPAIRED, not skipped.
#   A2MC_MAX_EXPERIMENTS set by BOTH machine configs and by NO site config, so the guard still fires
#                        when a stale shell-level A2MC_HPC_MPI_RANKS export would otherwise
#                        mask a machine config that was never loaded.
# Tested HERE, before this file sets anything:
#   nothing sourced yet                       -> both unset       -> load it
#   a2mc_noncime_config.sh first              -> both set         -> skip, no double banner
#   a2mc_config.sh (wrong family)             -> family var unset -> load the right one, REPAIRING it
# Re-sourcing a machine config is idempotent (hard exports only; no accumulate patterns), so the
# skip is an ergonomic choice rather than a correctness one.
#
# ORDER IS PRESERVED: this runs at the TOP, so every site override below still wins over the
# machine defaults, and a round wrapper's overrides still win over both.
if [ -z "${A2MC_HPC_MPI_RANKS:-}" ] || [ -z "${A2MC_MAX_EXPERIMENTS:-}" ]; then
    _A2MC_REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
    if [ -f "${_A2MC_REPO_ROOT}/a2mc_noncime_config.sh" ]; then
        source "${_A2MC_REPO_ROOT}/a2mc_noncime_config.sh"
    else
        echo "[ats_template_config] WARNING: a2mc_noncime_config.sh not found at" \
             "${_A2MC_REPO_ROOT} -- the three loop limits will be UNSET." >&2
    fi
    unset _A2MC_REPO_ROOT
fi


# -----------------------------------------------------------------------------
# 1. SITE INFORMATION
# -----------------------------------------------------------------------------
export A2MC_SITE_NAME="<CASE>"
export A2MC_SITE_LAT="<LAT>"
export A2MC_SITE_LON="<LON>"

# The model this site is calibrated with, and the ATS commit its binary is built at.
export A2MC_MODEL="ats"
# The shared configuration concepts (models/base.py CONCEPT_ROLES), which A2MC code reads.
# Cleared here, so a value left in this shell by a case of another model cannot survive; each
# is set again below from this model's own variable, on the line after it.
unset A2MC_MODEL_BINARY A2MC_MODEL_MODULES A2MC_MODEL_RUNTEMPLATE A2MC_MODEL_PRE_RUN_HOOK A2MC_MODEL_POST_RUN_HOOK A2MC_MODEL_BINARY_SHA256 A2MC_MODEL_COMMIT
export A2MC_ATS_COMMIT="88356cde"
export A2MC_MODEL_COMMIT="${A2MC_ATS_COMMIT}"

# ATS has NO PFT axis. Its grouping axis is the mesh REGION, and an observation is already
# reduced over its region by the deck's `functional` before A2MC sees it, so A2MC_PFTS is
# deliberately unset, not empty by oversight (models/ats/spec.py: grouping_axis="region").

# -----------------------------------------------------------------------------
# 2. MODEL PATHS
# -----------------------------------------------------------------------------
# The ATS source checkout at the commit above: the src/physics/ats submodule of the Amanzi tree
# the binary is built in. Push model-source work to its `fork` remote only, never upstream.
# A plain export, not ${A2MC_MODEL_PATH:-...}: this case's checkout must win over one set earlier,
# by the machine config while a model is being onboarded or by another case sourced in this shell.
export A2MC_MODEL_PATH="<PATH_TO_ATS_CHECKOUT>"

# The ARCHIVED binary (tools/model_archive_build.sh), never the live build tree: a queued job
# resolves its executable when it runs, and a rebuild in between would change what runs.
# models/ats/BUILD.md has the build.
# A plain export, as for the model path: this case's binary wins over one set earlier.
# The folder holding each model's archived binaries, <root>/<Model>/build_archive, which
# tools/binary_archive_manifest.py reads; point this case's binary at an archive under it.
export A2MC_BINARY_ARCHIVE_ROOT="<PATH_TO_BINARY_ARCHIVE_ROOT>"
export A2MC_ATS_BINARY="<PATH_TO_ARCHIVED_ats_BINARY>"
export A2MC_MODEL_BINARY="${A2MC_ATS_BINARY}"

# The runtime environment: the same file the binary was built in, so a run meets the MPI and
# shared libraries it was linked against. Rendered into the run script as {{MODULES}}.
export A2MC_ROOT="$(dirname "$(dirname "$A2MC_USE_CASE_DIR")")"
export A2MC_ATS_MODULES="source ${A2MC_ROOT}/models/ats/build_scripts/perlmutter_env.sh"
export A2MC_MODEL_MODULES="${A2MC_ATS_MODULES}"
export A2MC_ATS_RUNTEMPLATE="${A2MC_ROOT}/models/ats/runtemplates/hpc_standalone.sh.tmpl"
export A2MC_MODEL_RUNTEMPLATE="${A2MC_ATS_RUNTEMPLATE}"

# The case's deck. Give it ABSOLUTE input paths (scripts/derive_ats_deck.py with
# `absolute_paths: true` in its spec), so a copy runs from any case directory. The deck's mesh,
# forcing and restart files live on project storage, not in this repository.
export A2MC_ATS_DECK="${A2MC_ATS_DECK:-<PATH_TO_CASE_DECK>.xml}"

# The BASE parameter file is the deck itself: ATS has no separate parameter file, and every
# per-case deck is written from this one. For round N>1 it is that round's corrected base.
export A2MC_BASE_PARAM_FILE="${A2MC_BASE_PARAM_FILE:-${A2MC_ATS_DECK}}"

# -----------------------------------------------------------------------------
# 3. PARAMETER + VALIDATION FILES
# -----------------------------------------------------------------------------
export A2MC_PARAM_LIST_FILE="${A2MC_USE_CASE_DIR}/parameters/ats_<case>_param_list.csv"
export A2MC_ENSEMBLE_MATRIX_FILE="${A2MC_USE_CASE_DIR}/parameters/ats_<case>_morris_matrix.txt"
export A2MC_SALIB_PROBLEM_FILE="${A2MC_USE_CASE_DIR}/parameters/salib_problem_ats_<case>.txt"
export A2MC_VALIDATION_TARGETS="${A2MC_USE_CASE_DIR}/validation/targets.yaml"

# Count sampled parameters from the list rather than hardcoding, so adding a row cannot
# silently desynchronise the Morris design.
export A2MC_N_PARAMS=$(grep -vcE '^#|^name,|^[[:space:]]*$' "$A2MC_PARAM_LIST_FILE" 2>/dev/null || echo 0)
export A2MC_N_TRAJECTORIES=20
export A2MC_SAMPLING_SCHEME=morris

# -----------------------------------------------------------------------------
# 4. ENSEMBLE NAMING / OUTPUT
# -----------------------------------------------------------------------------
export A2MC_ENSEMBLE_PREFIX="<CASE>_ATS"
export A2MC_CASE_NAME_PATTERN="<CASE>_case{N}"
export A2MC_ENSEMBLE_NAME="R1_${A2MC_N_PARAMS}Para_Morris${A2MC_N_TRAJECTORIES}"
# Project storage, never ~/ : a case directory holds ATS's checkpoint and visualization files.
# Hard-set (not :-), as every adapter config does, so the ensemble lands in its own tree even when
# a2mc_config.sh has already exported a FATES A2MC_OUTPUT_ROOT. Override by exporting AFTER sourcing.
export A2MC_OUTPUT_ROOT="<PATH_TO_ENSEMBLE_OUTPUT_ROOT>"
export A2MC_OUTPUT_DIR="${A2MC_OUTPUT_ROOT}/${A2MC_ENSEMBLE_NAME}"
export A2MC_EXTRACTED_DATA="${A2MC_OUTPUT_DIR}_Extract"
# Each case directory is A2MC_OUTPUT_DIR/<case>, as for every adapter model (models/ats/backend.py).

# -----------------------------------------------------------------------------
# 5. HPC
# -----------------------------------------------------------------------------
export A2MC_HPC_ACCOUNT="${A2MC_HPC_ACCOUNT:-<HPC_ACCOUNT>}"
export A2MC_HPC_QUEUE="${A2MC_HPC_QUEUE:-regular}"
export A2MC_HPC_NODES="1"
export A2MC_HPC_CPUS_PER_TASK="1"
export A2MC_OMP_NUM_THREADS="1"
# MPI_RANKS: THIS SITE'S CHOICE, assigned UNCONDITIONALLY (not ${A2MC_HPC_MPI_RANKS:-N}):
# a2mc_noncime_config.sh, sourced above, already sets a serial default of 1, so a ${VAR:-N}
# fallback here would never fire. ATS's parallelism is MPI; size it from the mesh and the
# first test run's cost.
export A2MC_HPC_MPI_RANKS="<MPI_RANKS>"
# From the first test run's wall clock, with headroom: a perturbed member can be slower, and a
# member killed by the wall clock looks like a model failure until its log is read.
export A2MC_HPC_WALLTIME="<HH:MM:SS>"
# Where the cases run (A2MC_EXEC_MODE, hpc or local) is a fact about the machine, set in
# a2mc_noncime_config.sh from the user's answer at setup. Export it here only to override it for
# this case.

# -----------------------------------------------------------------------------
# 6. RAG / VERSION ASSOCIATION
# -----------------------------------------------------------------------------
export A2MC_RAG_DIR="${A2MC_ROOT}/rag"
# The orchestrator's alignment hook normally SETS this by matching A2MC_MODEL_PATH against
# rag/milestones.json. Stated here for the offline agent, which does not run that hook.
export A2MC_RAG_ACTIVE="ats-88356cde"

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------
echo "=== A2MC site config: ${A2MC_SITE_NAME} (model: ${A2MC_MODEL}) ==="
echo "  Use case dir:  ${A2MC_USE_CASE_DIR}"
echo "  Model path:    ${A2MC_MODEL_PATH}"
echo "  Deck:          ${A2MC_ATS_DECK}"
echo "  Binary:        ${A2MC_ATS_BINARY}"
echo "  Params:        ${A2MC_N_PARAMS} (grouping axis: region — ATS has no PFT axis)"
echo "  Ensemble:      ${A2MC_ENSEMBLE_NAME}"
echo "  RAG profile:   ${A2MC_RAG_ACTIVE}"
