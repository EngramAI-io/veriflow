#!/bin/bash
# Collects the answers of one model for a pilot. Submit with submit.sh, never directly: it checks the budget and sets GPUs, memory and time.
# A job that stops early continues where it stopped when it is submitted again.
#SBATCH --job-name=veriflow-pilot
#SBATCH --partition=ghx4-interactive
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=90G
#SBATCH --gpus-per-node=1
#SBATCH --time=01:00:00
#SBATCH --no-requeue
#SBATCH --signal=B:TERM@60
set -euo pipefail
MODEL="${1:?which model}"
ATTEMPT="${2:-}"
source "${VERIFLOW_REPO:-$(dirname "$0")/..}/deltaai/common.sh"
settings "$MODEL" pilot
begin "$HOURS" "$RATE"
cd "$REPO"
OUT="$RUNS/pilot/$MODEL${ATTEMPT:+-$ATTEMPT}"
REUSE=()
if [ -n "$ATTEMPT" ]; then REUSE=(--reuse "$RUNS/pilot/$MODEL"); fi
work "$PYTHON" -m vfstudy.run --config "$CONFIG" --model "$MODEL" --weights "$MODELS" --out "$OUT" "${REUSE[@]}"
"$PYTHON" -m vfstudy.accounting "$OUT"
