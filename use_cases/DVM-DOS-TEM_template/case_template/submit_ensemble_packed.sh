#!/bin/bash
# Run many DVM-DOS-TEM cases at once inside ONE node-exclusive allocation, each worker taking the next case of a worklist and running that case's own submit.sh.
# =============================================================================
# DVM-DOS-TEM ensemble: NODE-PACKED runner (many cases per allocation)
# =============================================================================
# Template: the model's node-packed launcher. Set the lines marked <<< SET in the case's copy.
#
# WHEN TO USE IT. A DVM-DOS-TEM case is one serial process. One `sbatch` per case
# goes to the shared partition; when that partition is contended, measure before
# choosing (`tools/check_partition_health.sh --capacity <partition> <n cases>`).
# A node-exclusive allocation runs as many cases at once as the node has cores.
#
# WHAT A WORKER RUNS. The case's OWN `submit.sh`, as the backend rendered it and
# the validator checked it: it names the archived binary, the run arguments and
# the community type, writes the A2MC_STARTED / A2MC_COMPLETED / A2MC_FAILED
# markers and checks that the model wrote `output/run_status.nc`. Nothing about
# the run is restated here, so this script cannot disagree with a case.
#
# THE MODEL DELETES `output/` AT THE START OF A RUN, so a case run twice loses its
# first result. A case is therefore claimed before it is run (an atomic `mkdir`
# under <run root>/.claims) and a claim is never reclaimed. To rerun what did not
# finish, build a new worklist from the model's own verdicts with
# scripts/dvmdostem_worklist.py and move the old claims folder aside by hand.
#
# GATE IT FIRST. A case is slower when a whole node's worth of them run and write
# output at once. Run one node on a short worklist before the round, compare the
# per-case times printed below with a case run alone, and set the cap from that.
#
# USAGE (source the site config first, in the same command):
#   source use_cases/DVM-DOS-TEM_<Case>/config/dvmdostem_<case>_config.sh
#   python scripts/dvmdostem_worklist.py --run-root "$A2MC_OUTPUT_DIR" --prefix <case prefix> \
#          --tape <tape> --years <steps> --out "$A2MC_OUTPUT_DIR/worklist_todo.txt"
#   mkdir -p "$A2MC_OUTPUT_DIR/logs"
#   sbatch --array=0-0 --output="$A2MC_OUTPUT_DIR/logs/packed_%A_%a.out" \
#          --error="$A2MC_OUTPUT_DIR/logs/packed_%A_%a.err" \
#          use_cases/DVM-DOS-TEM_<Case>/case_template/submit_ensemble_packed.sh
# The allocation's own log goes under the run root, passed at submission; the directives below
# are relative, so a submission without them writes the log where sbatch ran, never discards it.
# Every array task pulls from the same worklist, so the array size is only the
# number of nodes asked for.
#
# Settings read from the environment at submission (`sbatch` exports it):
#   A2MC_OUTPUT_DIR              the run root (from the site config)
#   A2MC_PACKED_WORKLIST         the worklist (default <run root>/worklist_todo.txt)
#   A2MC_PACKED_WORKERS          cases at once on a node (default 128)
#   A2MC_PACKED_CASE_TIMEOUT_S   cap on one case (default 5400)
#   A2MC_PACKED_RESERVE_S        stop claiming with less than this left (default 5500)
# =============================================================================
#SBATCH --job-name=DVMDOSTEM_packed        # <<< SET: case + round
#SBATCH --account=<HPC_ACCOUNT>            # <<< SET: your allocation, the site config's A2MC_HPC_ACCOUNT
#SBATCH --qos=regular                      # node-exclusive
#SBATCH --constraint=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=128                       # <<< SET: the cores of one node
#SBATCH --cpus-per-task=1
#SBATCH --time=04:00:00                    # <<< SET: several times one packed case
#SBATCH --output=packed_%A_%a.out          # RELATIVE on purpose: pass --output at submission (USAGE above)
#SBATCH --error=packed_%A_%a.err

set -uo pipefail

WORKERS_PER_NODE="${A2MC_PACKED_WORKERS:-128}"
# The cap on one case: set it from the gate run's slowest packed case, with room to spare.
CASE_TIMEOUT_S="${A2MC_PACKED_CASE_TIMEOUT_S:-5400}"
# Stop claiming when a case could no longer finish inside the allocation: a case killed
# by the wall clock leaves no run_status.nc and looks like a model failure.
RESERVE_S="${A2MC_PACKED_RESERVE_S:-5500}"

export OMP_NUM_THREADS=1

RUNROOT="${A2MC_OUTPUT_DIR:?source the site config first}"
WORKLIST="${A2MC_PACKED_WORKLIST:-$RUNROOT/worklist_todo.txt}"
CLAIMS="$RUNROOT/.claims"

[ -f "$WORKLIST" ] || { echo "ERROR: no worklist at $WORKLIST (scripts/dvmdostem_worklist.py writes one)" >&2; exit 2; }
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

echo "[node $TASK] START $(date)  workers=$WORKERS_PER_NODE  case cap=${CASE_TIMEOUT_S}s  reserve=${RESERVE_S}s"
echo "[node $TASK] worklist=$WORKLIST  ($(wc -l < "$WORKLIST") cases)"
echo "[node $TASK] deadline=$(date -d @$END_EPOCH || echo $END_EPOCH)"
first_case="$(head -n 1 "$WORKLIST")"
first_case="$(basename "$first_case")"
# The binary each case is bound to is in its own submit.sh; print one, and its hash, as this run's record.
if [ -n "$first_case" ] && [ -f "$RUNROOT/$first_case/submit.sh" ]; then
  exe="$(sed -n 's/^EXE=\([^ ]*\).*/\1/p' "$RUNROOT/$first_case/submit.sh" | head -n 1)"
  echo "[node $TASK] binary named by $first_case/submit.sh: $exe"
  [ -f "$exe" ] && echo "[node $TASK] binary sha256: $(sha256sum "$exe" | cut -d' ' -f1)"
fi

run_one_case() {
  local slot="$1" case_name="$2"
  local dir="$RUNROOT/$case_name"
  local log="$dir/packed_${JOB}_${TASK}_s${slot}.log"
  if [ ! -f "$dir/submit.sh" ]; then
    echo "[node $TASK slot $slot] SKIP $case_name: no submit.sh in $dir" >&2
    return 0
  fi
  local t0 rc dt
  t0=$(date +%s)
  echo "[node $TASK slot $slot] RUN $case_name $(date)"
  # --exact confines the step to one core, or the first step takes the whole allocation and
  # the workers run one after another. The worker reads the worklist on its own descriptor
  # (worker() below), so nothing here can consume it.
  timeout -s TERM "$CASE_TIMEOUT_S" \
    srun --exact --nodes=1 --ntasks=1 --cpus-per-task=1 --cpu-bind=cores \
         bash "$dir/submit.sh" > "$log" 2>&1
  rc=$?
  dt=$(( $(date +%s) - t0 ))
  # The scheduler's or the process's success is not the model's: the case's own markers
  # and the model's run_status.nc are read here, and again by the worklist afterwards.
  if [ "$rc" -eq 124 ]; then
    echo "[node $TASK slot $slot] TIMEOUT $case_name after ${dt}s (cap ${CASE_TIMEOUT_S}s)" >&2
  elif [ "$rc" -ne 0 ] || [ -e "$dir/A2MC_FAILED" ]; then
    echo "[node $TASK slot $slot] FAILED $case_name rc=$rc after ${dt}s" >&2
  elif [ ! -e "$dir/A2MC_COMPLETED" ] || [ ! -f "$dir/output/run_status.nc" ]; then
    echo "[node $TASK slot $slot] FAILED $case_name: rc=0 but no completion marker or run_status.nc after ${dt}s" >&2
  else
    echo "[node $TASK slot $slot] DONE $case_name in ${dt}s"
  fi
  return 0
}

worker() {
  local slot="$1" case_name now err
  # READ ON FD 3, NOT STDIN. A command inside a `while read` loop inherits the loop's stdin and
  # consumes it, so `srun` would swallow the rest of the worklist and each worker run one case.
  # A dedicated descriptor protects every command in the loop, not only the one a redirect is on.
  while IFS= read -r -u 3 case_name; do
    case_name="$(basename "$case_name")"          # the worklist may hold full paths
    [ -z "$case_name" ] && continue
    [ -e "$CLAIMS/$case_name" ] && continue       # a lookup, not a failed mkdir, to pass a claimed line
    now=$(date +%s)
    if [ $(( END_EPOCH - now )) -lt "$RESERVE_S" ]; then
      echo "[node $TASK slot $slot] STOP claiming: under ${RESERVE_S}s of wall clock left"
      return 0
    fi
    # Atomic claim: one worker over all nodes wins. A failed mkdir with the claim present is a lost
    # race, which is expected; with the claim absent the claims folder refused it, which is reported.
    if err=$(mkdir "$CLAIMS/$case_name" 2>&1); then
      echo "$JOB:$TASK:$slot" > "$CLAIMS/$case_name/owner"
      run_one_case "$slot" "$case_name"
    elif [ ! -e "$CLAIMS/$case_name" ]; then
      echo "[node $TASK slot $slot] CLAIM FAILED $case_name: $err" >&2
    fi
  done 3< "$WORKLIST"
  echo "[node $TASK slot $slot] worklist exhausted"
}

for s in $(seq 1 "$WORKERS_PER_NODE"); do
  worker "$s" &
done
wait

echo "[node $TASK] END $(date)  elapsed=$(( $(date +%s) - START_EPOCH ))s"
