#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=closed_loop/${1:?new run name required}
modes=${2:-bcfaafcbcabfn}
secs=${3:-6}
[[ "$1" =~ ^[a-zA-Z0-9_-]+$ && "$modes" =~ ^[bcfatnxmhpw]+$ && "$secs" =~ ^[1-9][0-9]?$ ]] || exit 2
export LD_LIBRARY_PATH="$PWD/closed_loop/deps/mujoco:$PWD/private:${LLAMA:-$HOME/llama.cpp}/build/bin:/usr/local/cuda/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
model=${MODEL:-$HOME/models/qwen3.5-9b-q4_k_m.gguf}
mkdir "$out"
sha256sum closed_loop/goal.pcm policy.plan vision.plan /usr/src/tensorrt/data/resnet50/tabby_tiger_cat.jpg closed_loop/build/loop > "$out/inputs.sha"
echo "$modes $secs" >"$out/config.txt"
python3 -c 'import time; print(time.time_ns()-time.monotonic_ns())' > "$out/epoch_ns"
prefix=()
if sudo -n -v 2>/dev/null; then prefix=(sudo -n); fi
limit=$((180+${#modes}*(secs+6)))
./closed_loop/build/loop "$model" "$out" "$modes" "$secs" > "$out/runtime.log" 2>&1 &
pid=$!
"${prefix[@]}" /usr/bin/timeout "$limit" /usr/bin/tegrastats --interval 100 | python3 profiling/collect.py "$out" "$pid" &
sampler=$!
trap 'touch "$out/finished"; wait "$sampler" || true' EXIT
wait "$pid"
touch "$out/finished"
wait "$sampler" || true
trap - EXIT
if test -e closed_loop/score.py; then python3 closed_loop/score.py "$out"; fi
