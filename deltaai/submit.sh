#!/bin/bash
# The only script that submits anything, and it spends allocation. Use it only once the pilot is authorized.
#   submit.sh smoke | larger | smaller
#   submit.sh smoke MODEL      only one of the two
# The interactive partition takes one job per user at a time, queued or running. Submit the next one when the last has ended.
#   submit.sh larger NAME      a new attempt in runs/pilot/larger-NAME that uses the answers of runs/pilot/larger
set -euo pipefail
source "$(dirname "$0")/common.sh"
case "${1:-}" in
  smoke) hours=0.5; rate=2; units=1; script=(smoke.sbatch "${@:2}") ;;
  larger|smaller) hours=1; rate=2; units=2; script=(pilot.sbatch "$@") ;;
  *) echo "usage: submit.sh smoke | larger | smaller" >&2; exit 2 ;;
esac
cd "$REPO"
mkdir -p "$RUNS/logs"
rc=0
"$PYTHON" -m vfstudy.accounting --jobs "$JOBS" --request "$units" --limit "$LIMIT" || rc=$?
case $rc in
  0) ;;
  3) echo "not submitted: this would exceed $LIMIT service units" >&2; exit 3 ;;
  *) echo "not submitted: the budget could not be checked" >&2; exit "$rc" ;;
esac
export VERIFLOW_SITE VERIFLOW_REPO="$REPO"
# "singleton": two jobs of one name never run at once, so they cannot write to the same directory.
job=$(sbatch --parsable --job-name="veriflow-$1" --dependency=singleton --account="$VERIFLOW_ACCOUNT" --output="$RUNS/logs/%x-%j.out" --export=ALL "$REPO/deltaai/${script[0]}" "${script[@]:1}")
job=${job%%;*}
# A job in the queue already counts with all the time it asks for. Its own start and end replace this later.
printf 'start\t%s\t%s\t%s\t%s\n' "$job" "$(date +%s)" "$rate" "$hours" >> "$JOBS"
echo "submitted job $job"
