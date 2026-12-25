#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export MUJOCO_GL=egl PYTHONPATH="$PWD/deps"
export LD_LIBRARY_PATH="/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
g++ -std=c++17 -pthread -O2 load/test_pool.cpp -o load/test_pool
timeout 10 load/test_pool
g++ -std=c++17 -O2 -I/usr/local/cuda/include load/test_pixels.cpp load/pixels.o -L/usr/local/cuda/lib64 -lcudart -o load/test_pixels
python3 test_frames.py
