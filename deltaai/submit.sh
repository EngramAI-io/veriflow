#!/bin/bash
# The only script that submits anything, and it spends allocation. Use it only for authorized runs.
#   submit.sh smoke            both models of the first pilot
#   submit.sh smoke MODEL      one model: larger, smaller, deepseek or qwen
#   submit.sh MODEL            the pilot of that model
#   submit.sh MODEL NAME       a new attempt in runs/pilot/MODEL-NAME that uses the answers of runs/pilot/MODEL
#   submit.sh fever-smoke MODEL, submit.sh fever MODEL      the FEVER pilot (external/fever)
# VERIFLOW_PARTITION=ghx4 submits to the normal partition, at half the price. To move a waiting job without losing its place:
#   scontrol update JobId=N Partition=ghx4-interactive
# The interactive partition takes one job per user at a time, queued or running. Submit the next one when the last has ended.
set -euo pipefail
source "$(dirname "$0")/common.sh"
case "${1:-}" in
  "") echo "usage: submit.sh smoke [MODEL] | fever-smoke MODEL | fever MODEL | MODEL [NAME]" >&2; exit 2 ;;
  smoke) settings "${2:-smaller}" smoke; name="smoke${2:+-$2}"; script=(smoke.sbatch "${@:2:1}") ;;
  fever|fever-smoke) settings "${2:?which model}" "$1"; name="$1-$2"; script=(fever.sbatch "$1" "$2") ;;
  *) settings "$1" pilot; name="$1"; script=(pilot.sbatch "$@") ;;
esac
cd "$REPO"
mkdir -p "$RUNS/logs"
rc=0
"$PYTHON" -m vfstudy.accounting --jobs "$JOBS" --request "$UNITS" --limit "$LIMIT" || rc=$?
case $rc in
  0) ;;
  3) echo "not submitted: this would exceed $LIMIT service units" >&2; exit 3 ;;
  *) echo "not submitted: the budget could not be checked" >&2; exit "$rc" ;;
esac
export VERIFLOW_SITE VERIFLOW_REPO="$REPO"
# "singleton": two jobs of one name never run at once, so they cannot write to the same directory.
job=$(sbatch --parsable --job-name="veriflow-$name" --partition="$PARTITION" --dependency=singleton --account="$VERIFLOW_ACCOUNT" --output="$RUNS/logs/%x-%j.out" --export=ALL \
  --time="$MINUTES" --gpus-per-node="$GPUS" --cpus-per-task="$((16 * GPUS))" --mem="$((90 * GPUS))G" "$REPO/deltaai/${script[0]}" "${script[@]:1}")
job=${job%%;*}
# A job in the queue already counts with all the time it asks for. Its own start and end replace this later.
printf 'start\t%s\t%s\t%s\t%s\n' "$job" "$(date +%s)" "$RATE" "$HOURS" >> "$JOBS"
echo "submitted job $job"
