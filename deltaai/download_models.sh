#!/bin/bash
# Fetches the pinned checkpoints (369 GB together, 294 of them for the two main models) and checks every file. No model is loaded.
set -euo pipefail
source "$(dirname "$0")/common.sh"
export HF_HUB_OFFLINE=0                          # this script is the one exception
cd "$REPO"
"$PYTHON" - "$REPO/deltaai/checkpoints.json" <<'PY' | while read -r id revision; do
import json, sys
for name in json.load(open(sys.argv[1])):
    print(*name.split("@"))
PY
  "$VERIFLOW_ROOT/env/bin/hf" download "$id" --revision "$revision" --local-dir "$MODELS/${id//\//--}@$revision" < /dev/null
done
for model in larger smaller deepseek qwen; do
  settings "$model" pilot
  "$PYTHON" -m vfstudy.preflight --config "$CONFIG" --model "$model" --weights "$MODELS" --files deltaai/checkpoints.json
done
