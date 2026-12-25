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
ctest --test-dir build --output-on-failure
out=$(mktemp -d run-XXXXXXXX)
echo "Data: $out"
MODES=${MODES:-dcqhchdqqdhchqcd}
ROUNDS=${ROUNDS:-2}
GAP=${GAP:-3000}
CHUNK=${CHUNK:-32}
export CAPACITY=${CAPACITY:-64} BUDGET_MIB=${BUDGET_MIB:-8192}
[[ $MODES == s || $MODES =~ ^[dcqh]+$ ]] || { echo "Use s or a combination of d,c,q,h" >&2; exit 2; }
printf '%s\n' "MODES=$MODES" "ROUNDS=$ROUNDS" "GAP=$GAP" "CHUNK=$CHUNK" "CAPACITY=$CAPACITY" "BUDGET_MIB=$BUDGET_MIB" > "$out/config.txt"
./build/edge_bench "$MODEL" "$out/requests.csv" "$MODES" "$ROUNDS" "$GAP" "$CHUNK" 2>"$out/runtime.log"
if [[ "$MODES" != s ]]; then
  python3 audit.py "$out" | tee "$out/verify.txt"
  python3 report.py "$out/requests.csv" | tee "$out/report.txt"
fi
