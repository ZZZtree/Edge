#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=profiling/${1:?supply a fresh run name}
modes=${2:-bcfkttkfcb}
rounds=${3:-3}
[[ "$1" =~ ^[a-zA-Z0-9_-]+$ && "$modes" =~ ^[bcdfaglkxt]+$ && "$rounds" =~ ^[1-9][0-9]?$ ]] || exit 2
model=${MODEL:-$HOME/models/qwen3.5-9b-q4_k_m.gguf}
export LD_LIBRARY_PATH="$PWD/private:${LLAMA:-$HOME/llama.cpp}/build/bin:/usr/local/cuda/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PREFIXES=1
mkdir "$out"
printf '%s %s 3000\n' "$modes" "$rounds" > "$out/load.txt"
printf 'cache_mib=256\nbudget_mib=8192\nprefixes=1\n' > "$out/config.txt"
sha256sum frame.bin command.pcm policy.plan vision.plan profiling/build/edge_profile >"$out/inputs.sha"
limit=$((180+${#modes}*rounds*7))
prefix=()
if sudo -n -v 2>/dev/null; then prefix=(sudo -n); fi
./profiling/build/edge_profile "$model" "$out" "$modes" "$rounds" 3000 256 8192 >"$out/runtime.log" 2>&1 &
pid=$!
"${prefix[@]}" /usr/bin/timeout "$limit" /usr/bin/tegrastats --interval 100 | python3 profiling/collect.py "$out" "$pid" &
sampler=$!
trap 'touch "$out/finished"; wait "$sampler" || true' EXIT
wait "$pid"
touch "$out/finished"
wait "$sampler" || true
trap - EXIT
python3 analysis.py "$out"
if test -f profiling/report.py; then python3 profiling/report.py "$out"; fi
