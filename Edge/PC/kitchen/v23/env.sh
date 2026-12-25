#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export QT_IM_MODULE=ibus GTK_IM_MODULE=ibus XMODIFIERS=@im=ibus
export PYTHONPATH="$PWD:$PWD/perf:$PWD/sensors:$PWD/deps" MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/deps/mujoco:$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
exec /usr/bin/python3 -u "$@"
