#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out="$1"
mkdir "$out"
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
export LD_LIBRARY_PATH="$PWD/runs/action_head:$nv/lib64:$ll/build/bin:${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ulimit -c 0
g++ -O3 -std=c++17 -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" load/test_action_head.cpp -L"$nv/lib64" -L"$ll/build/bin" -lllama -lcudart -ldl -o "$out/probe"
args=("$out/probe" "$HOME/models/qwen3.5-9b-q4_k_m.gguf")
"${args[@]}" measure >"$out/timing.csv" 2>"$out/measure.log"
nsys profile --trace=cuda,nvtx --sample=none --cpuctxsw=none --cuda-graph-trace=node --capture-range=cudaProfilerApi --capture-range-end=stop --export=sqlite -o "$out/head" "${args[@]}" trace >"$out/trace.log" 2>"$out/trace.err"
