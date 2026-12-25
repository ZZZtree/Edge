#!/bin/bash
set -eo pipefail
source ~/portable/robot_bus/env.sh
export PYTHONPATH="$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
d=$PWD/brain9/v1
exec 9>results/worker.lock
flock -w 90 9
python3 -u "$d/board_inputs.py"
cd ~/EdgeHarness-NDcwgT/v2.2-pool
unset EDGE_BRAIN_LORA
bash v23/env.sh "$d/native.py" >"$d/native_base.log" 2>&1
export EDGE_BRAIN_LORA="$d/brain9.gguf"
bash v23/env.sh "$d/native.py" >"$d/native_sft.log" 2>&1
echo native_done
