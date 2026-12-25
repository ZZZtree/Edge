#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
"$nv/bin/nvcc" -std=c++17 -arch=sm_87 -O3 -c pixels.cu -o pixels.o
g++ -std=c++17 -pthread -O3 -I. -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" -DEDGE_STRESS -I../deps/mujoco/include worker.cpp pixels.o ../deps/mujoco/libmujoco.so.3.3.7 -L"$nv/lib64" -L"$ll/build/bin" -L../vosk -lvosk -lllama -lnvinfer -lcudart -ldl -o stress_worker.next
g++ -std=c++17 -O3 -fPIC -shared marker.cpp -o marker.so.next
mv -f marker.so.next marker.so
mv -f stress_worker.next stress_worker
