#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
if [ "$#" -ne 7 ]; then echo 'bash run.sh GGUF NEW_DIRECTORY MODES ROUNDS GAP_MS CACHE_MIB BUDGET_MIB' >&2; exit 2; fi
[[ "$3" =~ ^[bcdfaglkxt]+$ && "$4" =~ ^[1-9][0-9]*$ && "$5" =~ ^[1-9][0-9]*$ ]] || exit 2
gguf=$1
out=$2
modes=$3
rounds=$4
gap=$5
mkdir "$out"
export LD_LIBRARY_PATH="$PWD/private:${LLAMA:-$HOME/llama.cpp}/build/bin:/usr/local/cuda/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
printf '%s\n' "$modes $rounds $gap" > "$out/load.txt"
printf 'cache_mib=%s\nbudget_mib=%s\nprefixes=%s\n' "$6" "$7" "${PREFIXES:-1}" > "$out/config.txt"
sha256sum frame.bin command.pcm policy.plan vision.plan build/edge_bench > "$out/inputs.sha"
if [ -n "${OBSERVATION:-}" ]; then sha256sum "$OBSERVATION" >> "$out/inputs.sha"; fi
limit=$(( 180 + ${#modes} * rounds * (gap / 1000 + 4) ))
sample() {
  if sudo -n -v 2>/dev/null; then
    sudo -n /usr/bin/timeout "$limit" /usr/bin/tegrastats --interval 100
  else
    timeout "$limit" /usr/bin/tegrastats --interval 100
  fi
}
sample | python3 monitor.py "$out" &
sampler=$!
trap 'touch "$out/finished"; wait "$sampler" || true' EXIT
./build/edge_bench "$gguf" "$out" "$modes" "$rounds" "$gap" "$6" "$7" >"$out/runtime.log" 2>&1
