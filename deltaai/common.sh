# Sourced by the other scripts. Loads the site settings and switches every outside connection off.
: "${VERIFLOW_SITE:?set VERIFLOW_SITE to the path of your site.sh}"
source "$VERIFLOW_SITE"
: "${VERIFLOW_ROOT:?}" "${VERIFLOW_ACCOUNT:?}"
case $- in *u*) strict=1; set +u ;; esac         # module systems often use unset variables
for m in ${VERIFLOW_MODULES:-}; do module load "$m"; done
if [ -n "${strict:-}" ]; then set -u; fi

REPO="$VERIFLOW_ROOT/repo" MODELS="$VERIFLOW_ROOT/models" RUNS="$VERIFLOW_ROOT/runs"
PYTHON="$VERIFLOW_ROOT/env/bin/python" JOBS="$RUNS/jobs.tsv"
CONFIG="$REPO/configs/pilot.toml"
LIMIT=5                                          # service units for everything together
export HF_HOME="$VERIFLOW_ROOT/cache/huggingface" VLLM_CACHE_ROOT="$VERIFLOW_ROOT/cache/vllm"
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 VLLM_NO_USAGE_STATS=1
export VLLM_ENABLE_V1_MULTIPROCESSING=0          # deterministic scheduling
export VLLM_COMPUTE_NANS_IN_LOGITS=1             # the engine flags corrupted numbers only if told to
export PYTHONUNBUFFERED=1 PYTHONNOUSERSITE=1
# The engine compiles a few kernels when it starts. It must find our compiler and not one from the user's PATH or
# the site's older CUDA headers, and keep the results in our directory.
export PATH="$VERIFLOW_ROOT/env/bin:$PATH" CUDA_HOME="$VERIFLOW_ROOT/env/lib/python3.12/site-packages/nvidia/cu13"
export FLASHINFER_WORKSPACE_BASE="$VERIFLOW_ROOT/cache/flashinfer" TRITON_CACHE_DIR="$VERIFLOW_ROOT/cache/triton"
unset CPATH

# begin HOURS [RATE]: RATE is the number of service units per hour. Refuses to work outside a job, then records the job's start and, however it ends, its end.
begin() {
  if [ -z "${SLURM_JOB_ID:-}" ] || [ -z "${SLURMD_NODENAME:-}" ]; then
    echo "this script runs only as a SLURM job" >&2; exit 2
  fi
  mkdir -p "$RUNS"
  printf 'start\t%s\t%s\t%s\t%s\n' "$SLURM_JOB_ID" "$(date +%s)" "${2:-1}" "$1" >> "$JOBS"
  trap 'printf "end\t%s\t%s\n" "$SLURM_JOB_ID" "$(date +%s)" >> "$JOBS"' EXIT
  trap 'kill -TERM "${child:-}" 2>/dev/null || true; wait "${child:-}" || true; exit 143' TERM
  "$PYTHON" -m vfstudy.accounting --jobs "$JOBS" --limit "$LIMIT" ||
    { echo "stopped: see above. The limit is $LIMIT service units" >&2; exit 3; }
  mkdir -p "$RUNS/environment"
  { date -u; echo "$SLURMD_NODENAME"; nvidia-smi; git -C "$REPO" rev-parse HEAD; } > "$RUNS/environment/$SLURM_JOB_ID.txt" 2>&1 || true
}

# work COMMAND: runs it so that a stop signal from SLURM gets through. Finished answers are already saved.
work() { "$@" & child=$!; wait "$child"; }
