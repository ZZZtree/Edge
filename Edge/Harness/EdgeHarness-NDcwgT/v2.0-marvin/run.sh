#!/bin/bash
set -eu
cd "$(dirname "$0")"
export QT_IM_MODULE=ibus GTK_IM_MODULE=ibus XMODIFIERS=@im=ibus
export MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$PWD/deps"
if [[ ${1:-} == --verify ]]; then exec /usr/bin/python3 -u verify.py; fi
if [[ ${1:-} == --integration ]]; then export QT_QPA_PLATFORM=offscreen; exec /usr/bin/python3 -u integration.py; fi
exec /usr/bin/python3 -u app.py "$@"
