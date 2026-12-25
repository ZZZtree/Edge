#!/bin/bash
# Run locally on Orin. sudo is limited to the time-bounded telemetry process.
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl
export LD_LIBRARY_PATH="$PWD/deps/mujoco:$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$PWD/deps"
out="runs/ablation-$(date +%Y%m%d-%H%M%S)"
mkdir -p runs
mkdir "$out"
echo "$out"
bash load/build_prefill.sh
bash load/build_contention.sh
python3 ablate_scene.py "$out"
function run_measurement() {
  local testname=$1
  shift
  sudo -v
  sudo -n /usr/bin/timeout 320 /usr/bin/tegrastats --interval 100 | python3 -u -c '
import time,os,sys
for line in sys.stdin:
    print(time.monotonic(),line.strip())
    if os.path.exists(sys.argv[1]): break
' "$out/$testname.done" > "$out/$testname.emc" &
  local mon=$!
  local status=0
  "$@" >"$out/$testname.log" 2>"$out/$testname.err" || status=$?
  touch "$out/$testname.done"
  wait "$mon" || true
  if (( status )); then tail -20 "$out/$testname.err"; return "$status"; fi
  grep -q 'EMC_FREQ' "$out/$testname.emc"
}
function run_contention() {
  runs/ablate_cpu "$out" && runs/ablate_memory "$out"
}
run_measurement prefill runs/ablate_prefill "$HOME/models/qwen3.5-9b-q4_k_m.gguf" "$out"
run_measurement contention run_contention
run_measurement gpu runs/ablate_gpu "$out"
runs/ablate_decode "$HOME/models/qwen3.5-9b-q4_k_m.gguf" <"$out/prefill.csv" >"$out/decoded.txt" 2>"$out/tokenizer.log"
runs/ablate_actions "$HOME/models/qwen3.5-9b-q4_k_m.gguf" >"$out/actions.csv" 2>"$out/actions.log"
python3 ablate_report.py "$out"
