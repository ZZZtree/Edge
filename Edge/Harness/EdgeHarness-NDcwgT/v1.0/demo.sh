#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
model=${MODEL:-"$HOME/models/qwen3.5-9b-q4_k_m.gguf"}
out="run-$(date +%Y%m%d-%H%M%S)-$$"
bash run.sh "$model" "$out" "${MODES:-f}" "${ROUNDS:-3}" "${GAP:-3000}" "${CACHE_MIB:-256}" "${BUDGET_MIB:-8192}"
cat "$out/demo.txt"
python3 analysis.py "$out"
echo "Data saved in $out"
