#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl PYTHONPATH="$PWD/deps"
if [[ ! -f load/marker.so ]]; then g++ -O3 -fPIC -shared load/marker.cpp -o load/marker.so; fi
exec /usr/bin/python3 -u loop.py "$@"
