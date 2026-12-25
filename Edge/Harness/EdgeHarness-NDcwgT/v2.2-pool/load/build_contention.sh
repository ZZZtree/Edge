#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../runs
nv=/usr/local/cuda
ll="$HOME/llama.cpp"
g++ -std=c++17 -O3 -pthread -I../deps/mujoco/include ablate_cpu.cpp ../deps/mujoco/libmujoco.so.3.3.7 -o ../runs/ablate_cpu
for kind in memory gpu; do
  g++ -std=c++17 -O3 -pthread -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" "ablate_$kind.cpp" -L"$nv/lib64" -lnvinfer -lcudart -o "../runs/ablate_$kind"
done
