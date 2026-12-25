#!/bin/bash
set -eu -o pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl
export LD_LIBRARY_PATH="$PWD/deps/mujoco:$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$PWD/deps"
out=$1
shift
mkdir -p runs
mkdir "$out"
if [[ $# == 0 ]]; then set -- EABCD DCBAE CEDAB BADEC; fi
if [[ ! -f load/marker.so ]]; then g++ -O3 -fPIC -shared load/marker.cpp -o load/marker.so; fi
monitor=(/usr/bin/timeout 480 /usr/bin/tegrastats --interval 100)
if [[ "${EMC:-0}" == 1 ]]; then sudo -S -v; monitor=(sudo -n "${monitor[@]}"); fi
"${monitor[@]}" | python3 -u -c '
import sys,os,time
for line in sys.stdin:
    print(time.monotonic(),line.strip())
    if os.path.exists(sys.argv[1]):break
' "$out/done" >"$out/device.log" &
mon=$!
trap 'touch "$out/done"' EXIT
python3 -u multi.py "$out" "$@" >"$out/run.log" 2>"$out/errors.log"
touch "$out/done"
wait "$mon" || true
tail -4 "$out/run.log"
