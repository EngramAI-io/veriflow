#!/bin/bash
# First contact with both models: 20 requests each, in two orders. Its answers are not part of the pilot.
#SBATCH --job-name=veriflow-smoke
#SBATCH --partition=ghx4
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=90G
#SBATCH --gpus-per-node=1
#SBATCH --time=01:00:00
#SBATCH --no-requeue
#SBATCH --signal=B:TERM@60
set -euo pipefail
HOURS=1
source "${VERIFLOW_REPO:-$(dirname "$0")/..}/deltaai/common.sh"
begin "$HOURS"
cd "$REPO"
for model in smaller larger; do
  work "$PYTHON" -m vfstudy.smoke --config "$CONFIG" --model "$model" --weights "$MODELS" --out "$RUNS/smoke/$SLURM_JOB_ID/$model"
done
