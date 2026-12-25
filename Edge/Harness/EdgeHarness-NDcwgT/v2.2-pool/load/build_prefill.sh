#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ../runs
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
"$nv/bin/nvcc" -std=c++17 -arch=sm_87 -O3 -c pixels.cu -o pixels.o
g++ -std=c++17 -pthread -O3 -I. -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" ablate_prefill.cpp pixels.o -L"$nv/lib64" -L"$ll/build/bin" -L../vosk -lvosk -lllama -lnvinfer -lcudart -ldl -o ../runs/ablate_prefill
g++ -std=c++17 -O2 -I"$ll/include" -I"$ll/ggml/include" ablate_decode.cpp -L"$ll/build/bin" -lllama -o ../runs/ablate_decode
g++ -std=c++17 -O2 -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" ablate_actions.cpp -L"$ll/build/bin" -lllama -o ../runs/ablate_actions
