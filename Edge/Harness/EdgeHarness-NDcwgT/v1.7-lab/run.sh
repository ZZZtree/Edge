#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export QT_QPA_PLATFORM=offscreen MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
ulimit -c 0
if [ "${1:-}" = verify ]; then
  mkdir -p verify && touch verify/pixels
  EDGE_VERIFY=1 ./load/worker ~/models/qwen3.5-9b-q4_k_m.gguf verify
else
  /usr/bin/python3 -u compare.py "$@"
fi
