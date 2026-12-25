#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export MUJOCO_GL=egl PYTHONPATH="$PWD/deps" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$PWD/deps/mujoco:/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
[[ -f load/marker.so && -f load/pixels.o ]] || bash load/build_stress.sh
bash test.sh
python3 test_bw.py
mkdir -p runs
/usr/local/cuda/bin/nvcc -std=c++17 -arch=sm_87 -O3 load/test_bandwidth.cu load/pixels.o -o runs/bench_reads
runs/bench_reads > runs/transfer.csv
