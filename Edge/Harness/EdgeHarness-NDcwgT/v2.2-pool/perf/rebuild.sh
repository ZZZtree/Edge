#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
for src in worker cache split; do
 dest=perf/${src}_worker
 if [[ $src == worker ]]; then dest=perf/worker; fi
 g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" "perf/$src.cpp" runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o "$dest"
done
