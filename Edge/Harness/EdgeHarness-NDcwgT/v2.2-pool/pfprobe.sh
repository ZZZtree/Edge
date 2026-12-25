#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
export LD_LIBRARY_PATH="$nv/lib64:$ll/build/bin:${LD_LIBRARY_PATH:-}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
ulimit -c 0
out="$1"
mkdir -p "$out"
g++ -O3 -std=c++17 -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" load/pfprobe.cpp -L"$nv/lib64" -L"$ll/build/bin" -lllama -lcudart -ldl -o "$out/pfprobe"
args=("$out/pfprobe" "$HOME/models/qwen3.5-9b-q4_k_m.gguf")
if [[ "$2" == profile || "$2" == lean ]]; then
  nsys profile --trace=cuda,nvtx --sample=none --cpuctxsw=none --cuda-graph-trace=node --capture-range=cudaProfilerApi --capture-range-end=stop --export=sqlite -o "$out/$2" "${args[@]}" "$2" >"$out/$2.log" 2>"$out/$2.err"
else
  "${args[@]}" "$2" >"$out/$2.csv" 2>"$out/$2.err"
fi
