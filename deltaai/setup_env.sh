#!/bin/bash
# Builds Veriflow's own Python environment on DeltaAI. Installs nothing outside $VERIFLOW_ROOT and loads no model.
set -euo pipefail
source "$(dirname "$0")/common.sh"
if [ -e "$VERIFLOW_ROOT/env" ]; then echo "$VERIFLOW_ROOT/env exists: remove it yourself to rebuild" >&2; exit 2; fi
[ "$(uname -m)" = aarch64 ] || { echo "these versions are for the ARM nodes of DeltaAI" >&2; exit 2; }
export PIP_CACHE_DIR="$VERIFLOW_ROOT/cache/pip"
python3 -m venv "$VERIFLOW_ROOT/env"
"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install --only-binary :all: -r "$REPO/deltaai/requirements-gpu.txt"
# This one complaint is expected: NVIDIA labels the ARM file of that package "sbsa", which pip does not know.
problems=$("$PYTHON" -m pip check | grep -vE '^No broken|^nvidia-cusparselt-cu13 .* is not supported on this platform$' || true)
[ -z "$problems" ] || { echo "$problems" >&2; exit 1; }
# Ready-made kernels for the GPU of a GH200 (sm90). Without them the engine compiles for minutes or uses other kernels.
# They come after the check, because pip then misses the kernels for all other GPUs.
"$PYTHON" -m flashinfer download-kernels --sm sm90
"$PYTHON" -m pip freeze > "$VERIFLOW_ROOT/environment.lock"
"$PYTHON" -c 'import importlib.metadata as m; print({p: m.version(p) for p in ("vllm", "torch", "transformers", "numpy", "flashinfer-cubin")})'
