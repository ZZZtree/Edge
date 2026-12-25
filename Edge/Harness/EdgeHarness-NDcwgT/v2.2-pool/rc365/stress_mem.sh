set -eu
while test -e /proc/119975 && ! grep -q '^State:.*Z' /proc/119975/status;do sleep 1;done
cd ..
export LD_LIBRARY_PATH="$PWD/deps/mujoco:$PWD/vosk:/usr/local/cuda/lib64:$HOME/llama.cpp/build/bin:${LD_LIBRARY_PATH:-}"
mkdir -p rc365/stress_alloc
runs/ablate_memory rc365/stress_alloc
bash v23/env.sh rc365/pressure_mem.py >rc365/memory_live.log 2>&1
