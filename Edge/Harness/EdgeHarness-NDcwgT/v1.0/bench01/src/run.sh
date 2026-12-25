#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
gguf=$1
out=$2
modes=$3
rounds=$4
gap=$5
mkdir "$out"
export LD_LIBRARY_PATH="$PWD/private:$HOME/llama.cpp/build/bin:/usr/local/cuda/lib64:${LD_LIBRARY_PATH:-}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
printf '%s\n' "$modes $rounds $gap" > "$out/load.txt"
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
