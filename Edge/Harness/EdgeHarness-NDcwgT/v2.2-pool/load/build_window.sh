#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../runs
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
"$nv/bin/nvcc" -std=c++17 -arch=sm_87 -O3 -c pixels.cu -o ../runs/window.o
g++ -std=c++17 -pthread -O3 -I. -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" window.cpp ../runs/window.o -L"$nv/lib64" -L"$ll/build/bin" -L../vosk -lvosk -lllama -lnvinfer -lcudart -ldl -o ../runs/window
