#!/bin/bash
# Run many ecosys cases at once inside ONE node-exclusive allocation, each worker taking the next case directory of a worklist and running that case's own submit.sh.
# =============================================================================
# ecosys ensemble: NODE-PACKED runner (many cases per allocation)
# =============================================================================
# Template: the model's node-packed launcher. Copy it into the case's case_template/, set the
# lines marked <<< SET there, and archive the copy in the Phase-0 stem's run_tracking/submit_scripts/
# before submitting it.
#
# WHEN TO USE IT. An ecosys case is one serial process, whatever its number of grid cells, with a
# peak memory of a few hundred MB. One `sbatch` per case goes to the shared partition; when that
# partition is contended, measure before choosing
# (`tools/check_partition_health.sh --capacity <partition> <n cases>`). A node-exclusive allocation
# runs as many cases at once as it has workers.
#
# WHAT A WORKER RUNS. The case's OWN `submit.sh`, as the backend rendered it from
# models/ecosys/runtemplates/hpc_standalone.sh.tmpl and scripts/validate_ecosys_ensemble.py checked
# it: it names the archived binary and the runscript, raises the stack limit, writes the
# A2MC_STARTED / A2MC_COMPLETED / A2MC_FAILED markers and checks that the last scene's output file
# exists. Nothing about the run is restated here, so this script cannot disagree with a case.
#
# THE WORKLIST holds case directories, one per line: absolute paths (what scripts/ecosys_worklist.py
# writes), or names under the run root. Case names must be unique within one worklist, since a
# case is claimed by its directory's name. A worklist may mix run roots, such as a round's cases
# and its two corner cases.
#
# A CASE IS CLAIMED BEFORE IT IS RUN (an atomic `mkdir` under <run root>/.claims, one winner over
# every node) and a claim is never reclaimed. To rerun what did not finish, build a new worklist
# from the model's own verdicts with scripts/ecosys_worklist.py, which reads each case's output
# rather than the claims, and move the old claims folder aside by hand.
#
# THE VERDICT printed here reads the case's markers. The model's verdict (the last scene's
# first-cell file holding a full year of rows and no NaN) is scripts/ecosys_worklist.py's, and a
# multi-cell deck's other cells are checked by hand (`ecosys-run-workflow` Step 6).
#
# GATE IT FIRST. A case runs slower when a node's worth of them run at once: they share the node's
# memory bandwidth. Run one node on a worklist that includes the baseline, read each case's progress
# (`NOW EXECUTING DAY 1 OF YEAR <y>` in its ecosys.log) against a case run alone, and set the
# number of workers, the cap on one case and the allocation's time from that.
#
# WHICH RUNS THIS REGISTERS. A full config-generated Phase-0 ensemble is not recorded in the run
# ledger (its record is the round's Phase-0 stem's run_tracking/), so its `sbatch` carries
# `A2MC_UNTRACKED_JOB="<why>"`. A gate, a probe or a rerun of a subset is submitted through
# `tools/submit_run.py --run-root ...`, which registers it as one ledger row.
#
# USAGE (source the site config first, in the same command):
#   source use_cases/Ecosys_<Case>/config/ecosys_<case>_config.sh
#   python scripts/ecosys_worklist.py --run-root "$A2MC_OUTPUT_DIR" --out "$A2MC_OUTPUT_DIR/worklist_todo.txt"
#   mkdir -p "$A2MC_OUTPUT_DIR/logs"
#   A2MC_UNTRACKED_JOB="full Phase-0 ensemble; its record is the phase-0 stem's run_tracking/" \
#     sbatch --array=0-<nodes-1> --output="$A2MC_OUTPUT_DIR/logs/packed_%A_%a.out" \
#            --error="$A2MC_OUTPUT_DIR/logs/packed_%A_%a.err" use_cases/Ecosys_<Case>/case_template/submit_ensemble_packed.sh
# The allocation's own log goes under the run root, passed at submission; the directives below are
# relative, so a submission without them writes the log where sbatch ran, never discards it. Every
# array task pulls from the same worklist, so the array size is only the number of nodes asked for.
#
# Settings read from the environment at submission (`sbatch` exports it):
#   A2MC_OUTPUT_DIR              the run root (from the site config)
#   A2MC_PACKED_WORKLIST         the worklist (default <run root>/worklist_todo.txt)
#   A2MC_PACKED_WORKERS          cases at once on a node (default 128)
#   A2MC_PACKED_CASE_TIMEOUT_S   cap on one case (default: the allocation's own time limit less 600 s)
#   A2MC_PACKED_RESERVE_S        stop claiming with less than this left (default: the cap on one case)
# With both defaults a node runs one wave: every worker claims a case at the start and none after.
# For more cases than workers, set the cap from the gate's slowest packed case and the reserve to it.
# =============================================================================
#SBATCH --job-name=ECOSYS_packed           # <<< SET: case + round
#SBATCH --account=<HPC_ACCOUNT>            # <<< SET: your allocation, the site config's A2MC_HPC_ACCOUNT
#SBATCH --qos=regular                      # node-exclusive
#SBATCH --constraint=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=128                       # <<< SET: the cores of one node
#SBATCH --cpus-per-task=1
#SBATCH --time=48:00:00                    # <<< SET: from the gate, several hours past the slowest packed case
#SBATCH --output=packed_%A_%a.out          # RELATIVE on purpose: pass --output at submission (USAGE above)
#SBATCH --error=packed_%A_%a.err

set -uo pipefail

WORKERS_PER_NODE="${A2MC_PACKED_WORKERS:-128}"

export OMP_NUM_THREADS=1

RUNROOT="${A2MC_OUTPUT_DIR:?source the site config first}"
WORKLIST="${A2MC_PACKED_WORKLIST:-$RUNROOT/worklist_todo.txt}"
CLAIMS="$RUNROOT/.claims"

[ -f "$WORKLIST" ] || { echo "ERROR: no worklist at $WORKLIST (scripts/ecosys_worklist.py writes one)" >&2; exit 2; }
mkdir -p "$CLAIMS"

TASK="${SLURM_ARRAY_TASK_ID:-0}"
JOB="${SLURM_ARRAY_JOB_ID:-${SLURM_JOB_ID:-0}}"
START_EPOCH=$(date +%s)
# The deadline comes from the allocation itself, not from a copy of the #SBATCH value.
limit_seconds() {      # a scheduler time limit, [D-]HH:MM:SS or MM:SS, in seconds; 14400 if unreadable
  awk -v t="$1" 'BEGIN { d=0; if (index(t,"-")) { split(t,a,"-"); d=a[1]; t=a[2] }
    n=split(t,b,":"); s=0; for (i=1;i<=n;i++) s=s*60+b[i]; s+=d*86400; print (s>0 ? s : 14400) }'
}
# A scheduler error goes to the allocation's .err log; the fallback above still sets a deadline.
END_EPOCH=$(( START_EPOCH + $(limit_seconds "$(squeue -h -j "${SLURM_JOB_ID:-0}" -o '%l' | head -n 1)") ))
ALLOC_S=$(( END_EPOCH - START_EPOCH ))

# The cap on one case: by default the allocation less 600 s, so no default can exceed the allocation;
# set it from the gate's slowest packed case, with room to spare, when a node runs more than one wave.
CASE_TIMEOUT_S="${A2MC_PACKED_CASE_TIMEOUT_S:-$(( ALLOC_S > 1200 ? ALLOC_S - 600 : ALLOC_S ))}"
# Stop claiming when a case could no longer finish inside the allocation: a case killed by the
# wall clock writes no last output file and looks like a model failure.
RESERVE_S="${A2MC_PACKED_RESERVE_S:-$CASE_TIMEOUT_S}"
if [ "$RESERVE_S" -gt "$ALLOC_S" ]; then
  echo "[node ${SLURM_ARRAY_TASK_ID:-0}] WARNING: reserve ${RESERVE_S}s exceeds the allocation's ${ALLOC_S}s: no case will be claimed" >&2
fi

case_dir_of() {        # a worklist entry -> the case directory: an absolute path as it is, a name under the run root
  case "$1" in
    /*) printf '%s\n' "$1" ;;
    *)  printf '%s\n' "$RUNROOT/$1" ;;
  esac
}

echo "[node $TASK] START $(date)  host=$(hostname)  workers=$WORKERS_PER_NODE  case cap=${CASE_TIMEOUT_S}s  reserve=${RESERVE_S}s"
echo "[node $TASK] worklist=$WORKLIST  ($(wc -l < "$WORKLIST") cases)"
echo "[node $TASK] deadline=$(date -d @$END_EPOCH || echo $END_EPOCH)"
first_entry="$(head -n 1 "$WORKLIST")"
first_dir="$(case_dir_of "$first_entry")"
# The binary each case is bound to is in its own submit.sh; print one, and its hash, as this run's record.
if [ -n "$first_entry" ] && [ -f "$first_dir/submit.sh" ]; then
  exe="$(sed -n 's/^EXE=\([^ ]*\).*/\1/p' "$first_dir/submit.sh" | head -n 1)"
  echo "[node $TASK] binary named by $(basename "$first_dir")/submit.sh: $exe"
  [ -f "$exe" ] && echo "[node $TASK] binary sha256: $(sha256sum "$exe" | cut -d' ' -f1)"
fi

run_one_case() {
  local slot="$1" dir="$2"
  local name log t0 rc dt
  name="$(basename "$dir")"
  log="$dir/packed_${JOB}_${TASK}_s${slot}.log"
  if [ ! -f "$dir/submit.sh" ]; then
    echo "[node $TASK slot $slot] SKIP $name: no submit.sh in $dir" >&2
    return 0
  fi
  t0=$(date +%s)
  echo "[node $TASK slot $slot] RUN $name $(date)"
  # --exact confines the step to one core, or the first step takes the whole allocation and the
  # workers run one after another. The worker reads the worklist on its own descriptor (worker()
  # below), so nothing here can consume it.
  timeout -s TERM "$CASE_TIMEOUT_S" \
    srun --exact --nodes=1 --ntasks=1 --cpus-per-task=1 --cpu-bind=cores \
         bash "$dir/submit.sh" > "$log" 2>&1
  rc=$?
  dt=$(( $(date +%s) - t0 ))
  # The process's success is not the model's: the case's own markers are read here, and the
  # model's verdict by scripts/ecosys_worklist.py afterwards.
  if [ "$rc" -eq 124 ]; then
    echo "[node $TASK slot $slot] TIMEOUT $name after ${dt}s (cap ${CASE_TIMEOUT_S}s)" >&2
  elif [ "$rc" -ne 0 ] || [ -e "$dir/A2MC_FAILED" ]; then
    echo "[node $TASK slot $slot] FAILED $name rc=$rc after ${dt}s" >&2
  elif [ ! -e "$dir/A2MC_COMPLETED" ]; then
    echo "[node $TASK slot $slot] FAILED $name: rc=0 but no A2MC_COMPLETED marker after ${dt}s" >&2
  else
    echo "[node $TASK slot $slot] DONE $name in ${dt}s"
  fi
  return 0
}

worker() {
  local slot="$1" entry dir name now err
  # READ ON FD 3, NOT STDIN. A command inside a `while read` loop inherits the loop's stdin and
  # consumes it, so `srun` would swallow the rest of the worklist and each worker run one case.
  while IFS= read -r -u 3 entry; do
    [ -z "$entry" ] && continue
    dir="$(case_dir_of "$entry")"
    name="$(basename "$dir")"
    [ -e "$CLAIMS/$name" ] && continue            # a lookup, not a failed mkdir, to pass a claimed line
    now=$(date +%s)
    if [ $(( END_EPOCH - now )) -lt "$RESERVE_S" ]; then
      echo "[node $TASK slot $slot] STOP claiming: under ${RESERVE_S}s of wall clock left"
      return 0
    fi
    # Atomic claim: one worker over all nodes wins. A failed mkdir with the claim present is a lost
    # race, which is expected; with the claim absent the claims folder refused it, which is reported.
    if err=$(mkdir "$CLAIMS/$name" 2>&1); then
      echo "$JOB:$TASK:$slot $dir" > "$CLAIMS/$name/owner"
      run_one_case "$slot" "$dir"
    elif [ ! -e "$CLAIMS/$name" ]; then
      echo "[node $TASK slot $slot] CLAIM FAILED $name: $err" >&2
    fi
  done 3< "$WORKLIST"
  echo "[node $TASK slot $slot] worklist exhausted"
}

for s in $(seq 1 "$WORKERS_PER_NODE"); do
  worker "$s" &
done
wait

echo "[node $TASK] END $(date)  elapsed=$(( $(date +%s) - START_EPOCH ))s"
