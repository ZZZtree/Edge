#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl
export LD_LIBRARY_PATH="$PWD/deps/mujoco:$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$PWD/deps"
mkdir -p runs
mkdir "$1"
python3 - "$1" <<'PY'
from camera import Camera
from adaptive import TableRobot
import sys
cam=Camera(TableRobot())
cam.render().tofile(sys.argv[1]+"/overview.rgb")
cam.close()
PY
runs/window "$HOME/models/qwen3.5-9b-q4_k_m.gguf" "$@" >"$1/log" 2>"$1/err"
