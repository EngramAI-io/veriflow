#!/bin/bash
# First contact with both models, or with those named: 20 requests each, in two orders. Its answers are not part of the pilot.
#SBATCH --job-name=veriflow-smoke
#SBATCH --partition=ghx4-interactive
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=90G
#SBATCH --gpus-per-node=1
#SBATCH --time=00:30:00
#SBATCH --no-requeue
#SBATCH --signal=B:TERM@60
set -euo pipefail
source "${VERIFLOW_REPO:-$(dirname "$0")/..}/deltaai/common.sh"
[ $# -gt 0 ] || set -- smaller larger
settings "$1" smoke
begin "$HOURS" "$RATE"
cd "$REPO"
mkdir -p "$RUNS/smoke/$SLURM_JOB_ID"
nvidia-smi --query-gpu=timestamp,index,memory.used,memory.total,utilization.gpu,power.draw --format=csv -l 2 > "$RUNS/smoke/$SLURM_JOB_ID/gpu.csv" & sampler=$!
for model in "$@"; do
  work "$PYTHON" -m vfstudy.smoke --config "$CONFIG" --model "$model" --weights "$MODELS" --out "$RUNS/smoke/$SLURM_JOB_ID/$model" --requests "$REQUESTS"
done
kill "$sampler" 2>/dev/null || true
