#!/bin/bash
set -eu
cd "$(dirname "$0")"
export QT_IM_MODULE=ibus GTK_IM_MODULE=ibus XMODIFIERS=@im=ibus
if [[ " $* " != *" --bandwidth "* ]]; then unset EDGE_READERS; fi
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/deps/mujoco:$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$PWD/deps"
if [[ ! -x load/stress_worker ]]; then bash load/build_stress.sh; fi
for arg in "$@"; do
  if [[ "$arg" == --suite || "$arg" == --test ]]; then export QT_QPA_PLATFORM=offscreen; fi
done
exec /usr/bin/python3 -u app.py --stress "$@"
