# =============================================================================
# DVM-DOS-TEM SITE CONFIG TEMPLATE — copy to use_cases/DVM-DOS-TEM_<Case>/config/dvmdostem_<case>_config.sh
# =============================================================================
# MODEL-SPECIFIC, SITE-AGNOSTIC. This is DVM-DOS-TEM's template: a standalone (non-CIME) C++
# binary run serially on one pixel, in a workspace holding config/, parameters/ and a
# run mask. Do NOT use it for a CIME model (FATES), a namelist-driven one (EcoSIM) or a deck-driven
# one (PFLOTRAN, ATS): each has its own template beside this file.
#
# DVM-DOS-TEM-specific things this template carries that no other model needs:
#   A2MC_DVMDOSTEM_BINARY       the archived dvmdostem binary (read by models/dvmdostem/backend.py)
#   A2MC_DVMDOSTEM_CMT          the community type (CMT) this case calibrates; passed as --force-cmt
#   A2MC_DVMDOSTEM_RUN_ARGS     the years of the five run stages and the log level; the run length
#   A2MC_DVMDOSTEM_BASE_DIR     the BASE workspace, made once with the model's own tools
#                               (pyddt-swd, pyddt-runmask, pyddt-outspec: models/dvmdostem/BUILD.md);
#                               every case copies its config/ and run-mask.nc and perturbs its parameters/
#   A2MC_DVMDOSTEM_RUNTEMPLATE  the Slurm run template the backend renders per case
#
# Every <PLACEHOLDER> is replaced when a case is set up (the onboard-case skill).
#
# Usage (from the repository root):
#   source use_cases/DVM-DOS-TEM_<Case>/config/dvmdostem_<case>_config.sh
# It loads a2mc_noncime_config.sh itself when no machine config is loaded.
# =============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
export A2MC_USE_CASE_DIR="$(dirname "$SCRIPT_DIR")"
export A2MC_SITE_CONFIG="${SCRIPT_DIR}/$(basename "${BASH_SOURCE[0]:-$0}")"

# -----------------------------------------------------------------------------
# 0. MACHINE CONFIG: load the non-CIME one when none is loaded, or the CIME one was by mistake
# -----------------------------------------------------------------------------
# A2MC_HPC_MPI_RANKS is set by the NON-CIME machine config and not by the CIME one, so its
# absence means either nothing was sourced or the wrong file was.
if [ -z "${A2MC_HPC_MPI_RANKS:-}" ] || [ -z "${A2MC_MAX_EXPERIMENTS:-}" ]; then
    _A2MC_REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"
    if [ -f "${_A2MC_REPO_ROOT}/a2mc_noncime_config.sh" ]; then
        source "${_A2MC_REPO_ROOT}/a2mc_noncime_config.sh"
    else
        echo "[dvmdostem_template_config] WARNING: a2mc_noncime_config.sh not found at" \
             "${_A2MC_REPO_ROOT} -- the three loop limits will be UNSET." >&2
    fi
    unset _A2MC_REPO_ROOT
fi

# -----------------------------------------------------------------------------
# 1. SITE
# -----------------------------------------------------------------------------
export A2MC_SITE_NAME="<CASE>"
export A2MC_SITE_LAT="<LAT>"
export A2MC_SITE_LON="<LON>"

# -----------------------------------------------------------------------------
# 2. MODEL: checkout, binary, community type, run length
# -----------------------------------------------------------------------------
export A2MC_MODEL="dvmdostem"
unset A2MC_MODEL_BINARY A2MC_MODEL_MODULES A2MC_MODEL_RUNTEMPLATE A2MC_MODEL_PRE_RUN_HOOK A2MC_MODEL_POST_RUN_HOOK A2MC_MODEL_BINARY_SHA256 A2MC_MODEL_COMMIT
export A2MC_DVMDOSTEM_COMMIT="<MODEL_COMMIT_8>"
export A2MC_MODEL_COMMIT="${A2MC_DVMDOSTEM_COMMIT}"

# A plain export, not ${A2MC_MODEL_PATH:-...}: this case's checkout must win over one set earlier.
export A2MC_MODEL_PATH="<PATH_TO_DVM_DOS_TEM_CHECKOUT>"

# Runs are bound to an ARCHIVED binary (tools/model_archive_build.sh), never the checkout's.
export A2MC_BINARY_ARCHIVE_ROOT="<PATH_TO_BINARY_ARCHIVE_ROOT>"
export A2MC_DVMDOSTEM_BINARY="<PATH_TO_ARCHIVED_dvmdostem_BINARY>"
export A2MC_MODEL_BINARY="${A2MC_DVMDOSTEM_BINARY}"
export A2MC_DVMDOSTEM_BINARY_SHA256="<SHA256_OF_THE_ARCHIVED_BINARY>"
export A2MC_MODEL_BINARY_SHA256="${A2MC_DVMDOSTEM_BINARY_SHA256}"

export A2MC_ROOT="$(dirname "$(dirname "$A2MC_USE_CASE_DIR")")"
# The binary is linked with the path to its libraries (BUILD.md), so no environment is loaded.
export A2MC_DVMDOSTEM_MODULES="# none: the binary carries its library path"
export A2MC_MODEL_MODULES="${A2MC_DVMDOSTEM_MODULES}"
export A2MC_DVMDOSTEM_RUNTEMPLATE="${A2MC_ROOT}/models/dvmdostem/runtemplates/hpc_standalone.sh.tmpl"
export A2MC_MODEL_RUNTEMPLATE="${A2MC_DVMDOSTEM_RUNTEMPLATE}"

# The community type this case calibrates: the block of each parameters/cmt_*.txt the model reads.
export A2MC_DVMDOSTEM_CMT="<CMT_NUMBER>"
# The run length: years of pre-run, equilibrium, spin-up, transient and scenario, and the log level.
# A calibration to equilibrium is typically "-p 100 -e 1000 -s 0 -t 0 -n 0 -l fatal".
export A2MC_DVMDOSTEM_RUN_ARGS="<RUN_ARGUMENTS>"

# -----------------------------------------------------------------------------
# 3. PARAMETERS AND TARGETS
# -----------------------------------------------------------------------------
# The BASE workspace, made once for this case with the model's own tools. Its parameters/
# folder is what every ensemble member perturbs; its config/ and run-mask.nc are copied as they are.
export A2MC_DVMDOSTEM_BASE_DIR="${A2MC_DVMDOSTEM_BASE_DIR:-<PATH_TO_BASE_WORKING_DIRECTORY>}"
export A2MC_BASE_PARAM_FILE="${A2MC_BASE_PARAM_FILE:-${A2MC_DVMDOSTEM_BASE_DIR}/parameters}"

export A2MC_PARAM_LIST_FILE="${A2MC_USE_CASE_DIR}/parameters/dvmdostem_<case>_param_list.csv"
export A2MC_ENSEMBLE_MATRIX_FILE="${A2MC_USE_CASE_DIR}/parameters/dvmdostem_<case>_morris_matrix.txt"
export A2MC_SALIB_PROBLEM_FILE="${A2MC_USE_CASE_DIR}/parameters/salib_problem_dvmdostem_<case>.txt"
export A2MC_VALIDATION_TARGETS="${A2MC_USE_CASE_DIR}/validation/targets.yaml"

# -----------------------------------------------------------------------------
# 4. ENSEMBLE
# -----------------------------------------------------------------------------
# Counted from the list, so a row added cannot desynchronise the design. A missing list is said, not
# hidden: 0 with no message would read as a list with no parameters.
if [ -f "$A2MC_PARAM_LIST_FILE" ]; then
    export A2MC_N_PARAMS=$(grep -vcE '^#|^name,|^[[:space:]]*$' "$A2MC_PARAM_LIST_FILE")
else
    echo "[dvmdostem_template_config] WARNING: no parameter list at $A2MC_PARAM_LIST_FILE; A2MC_N_PARAMS=0" >&2
    export A2MC_N_PARAMS=0
fi
export A2MC_N_TRAJECTORIES=20
export A2MC_SAMPLING_SCHEME=morris
export A2MC_ENSEMBLE_PREFIX="<CASE>_DVMDOSTEM"
export A2MC_CASE_NAME_PATTERN="<CASE>_case{N}"
export A2MC_ENSEMBLE_NAME="R1_${A2MC_N_PARAMS}Para_Morris${A2MC_N_TRAJECTORIES}"

# Where this case's model output goes. Asked of the user before any case is made.
export A2MC_OUTPUT_ROOT="<PATH_TO_ENSEMBLE_OUTPUT_ROOT>"
export A2MC_OUTPUT_DIR="${A2MC_OUTPUT_ROOT}/${A2MC_ENSEMBLE_NAME}"
export A2MC_EXTRACTED_DATA="${A2MC_OUTPUT_DIR}_Extract"
# Each case directory is A2MC_OUTPUT_DIR/<case>, as for every adapter model (models/dvmdostem/backend.py).

# -----------------------------------------------------------------------------
# 5. HPC
# -----------------------------------------------------------------------------
export A2MC_HPC_ACCOUNT="${A2MC_HPC_ACCOUNT:-<HPC_ACCOUNT>}"
# One serial process on one CPU: a shared queue, not a whole node.
export A2MC_HPC_QUEUE="${A2MC_HPC_QUEUE:-shared}"
export A2MC_HPC_NODES="1"
export A2MC_HPC_CPUS_PER_TASK="1"
export A2MC_OMP_NUM_THREADS="1"
# Assigned UNCONDITIONALLY: the machine config already set a value, so a ${VAR:-N} here would never fire.
export A2MC_HPC_MPI_RANKS="1"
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
export A2MC_RAG_ACTIVE="dvmdostem-<MODEL_COMMIT_8>"

# -----------------------------------------------------------------------------
# Summary
# -----------------------------------------------------------------------------
echo "=== A2MC site config: ${A2MC_SITE_NAME} (model: ${A2MC_MODEL}) ==="
echo "  Use case dir:  ${A2MC_USE_CASE_DIR}"
echo "  Model path:    ${A2MC_MODEL_PATH}"
echo "  Base workspace: ${A2MC_DVMDOSTEM_BASE_DIR}"
echo "  Binary:        ${A2MC_DVMDOSTEM_BINARY}"
echo "  Community:     CMT ${A2MC_DVMDOSTEM_CMT}   run: ${A2MC_DVMDOSTEM_RUN_ARGS}"
echo "  Params:        ${A2MC_N_PARAMS} (grouping axis: plant type, 1 to 10)"
echo "  Ensemble:      ${A2MC_ENSEMBLE_NAME}"
echo "  RAG profile:   ${A2MC_RAG_ACTIVE}"
