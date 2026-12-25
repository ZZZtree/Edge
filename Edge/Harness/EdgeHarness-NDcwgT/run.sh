#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
LLAMA=${LLAMA:-"$HOME/llama.cpp"}
MODEL=${MODEL:-"$HOME/models/qwen3.5-9b-q4_k_m.gguf"}
export LD_LIBRARY_PATH="$LLAMA/build/bin:/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for f in "$MODEL" vision.plan policy.plan vosk/libvosk.so vosk-model-small-cn-0.22/am/final.mdl command.pcm; do
  test -s "$f" || { echo "Missing: $f" >&2; exit 1; }
done
test -s frame.bin || python3 image.py
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DLLAMA="$LLAMA"
cmake --build build -j2
out=$(mktemp -d run-XXXXXXXX)
echo "Data: $out"
./build/edge_bench "$MODEL" "$out/requests.csv" "${MODES:-dchchdhdc}" "${ROUNDS:-3}" "${GAP:-3000}" "${CHUNK:-64}" 2>"$out/runtime.log"
if [[ "${MODES:-dchchdhdc}" != s ]]; then
  python3 report.py "$out/requests.csv" | tee "$out/report.txt"
fi
