#!/bin/bash
# Collects the answers of one model on FEVER. Submit with submit.sh, never directly. Submitted again, it continues where it stopped.
#SBATCH --job-name=veriflow-fever
#SBATCH --partition=ghx4-interactive
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=32
#SBATCH --mem=180G
#SBATCH --gpus-per-node=2
#SBATCH --time=01:00:00
#SBATCH --no-requeue
#SBATCH --signal=B:TERM@60
set -euo pipefail
KIND="${1:?fever or fever-smoke}" MODEL="${2:?which model}"
source "${VERIFLOW_REPO:-$(dirname "$0")/..}/deltaai/common.sh"
settings "$MODEL" "$KIND"
begin "$HOURS" "$RATE"
cd "$REPO"
OUT="$RUNS/$KIND/$MODEL" MORE=()
if [ "$KIND" = fever-smoke ]; then OUT="$RUNS/$KIND/$SLURM_JOB_ID/$MODEL" MORE=(--smoke); fi
mkdir -p "$RUNS/$KIND"
nvidia-smi --query-gpu=timestamp,index,memory.used,memory.total,utilization.gpu,power.draw --format=csv -l 5 > "$RUNS/$KIND/gpu-$SLURM_JOB_ID.csv" & sampler=$!
work "$PYTHON" external/fever/fever.py run --derived "$VERIFLOW_ROOT/external/fever/derived" --weights "$MODELS" --model "$MODEL" --out "$OUT" "${MORE[@]}"
kill "$sampler" 2>/dev/null || true
