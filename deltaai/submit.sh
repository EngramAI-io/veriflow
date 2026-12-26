#!/bin/bash
# The only script that submits anything, and it spends allocation. Use it only once the pilot is authorized.
#   submit.sh smoke | larger | smaller
set -euo pipefail
LIMIT=5
source "$(dirname "$0")/common.sh"
case "${1:-}" in
  smoke) hours=1; script=(smoke.sbatch) ;;
  larger|smaller) hours=2; script=(pilot.sbatch "$1") ;;
  *) echo "usage: submit.sh smoke | larger | smaller" >&2; exit 2 ;;
esac
cd "$REPO"
mkdir -p "$RUNS/logs"
"$PYTHON" -m vfstudy.accounting --jobs "$JOBS" --request "$hours" --limit "$LIMIT" ||
  { echo "not submitted: this would exceed $LIMIT service units" >&2; exit 3; }
export VERIFLOW_SITE VERIFLOW_REPO="$REPO"
job=$(sbatch --parsable --account="$VERIFLOW_ACCOUNT" --output="$RUNS/logs/%x-%j.out" --export=ALL "$REPO/deltaai/${script[0]}" "${script[@]:1}")
job=${job%%;*}
# A job in the queue already counts with all the time it asks for. Its own start and end replace this later.
printf 'start\t%s\t%s\t1\t%s\n' "$job" "$(date +%s)" "$hours" >> "$JOBS"
echo "submitted job $job"
