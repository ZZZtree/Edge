#!/bin/bash
set -eu
D=$HOME/Edge/DualRuntime
cd "$D"
export L=$(mktemp -d /dev/shm/learn6.XXXXXX)
export N=$L
echo "$L"
cp "$D"/harness_trials/learn6/{*.py,*.pkl} "$L/"
H=$HOME/EdgeHarness-NDcwgT/v2.2-pool
export MUJOCO_GL=egl CROWD_HEAD=forward45 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$L:$D/brain9/desk_pose:$D/brain9/v1:$D/robot_bus/overlay:$D:$H:$H/perf:$H/sensors:$H/deps:${PYTHONPATH:-}"
for i in 0 1 2;do python3 -u "$L/chain.py" $i >"$L/chain$i" 2>&1 & done
for i in 0 1 2;do (python3 "$L/general.py" $i >"$L/gen$i" && python3 "$L/fixed.py" $i >"$L/fix$i") & done
wait
python3 "$L/bench6.py" >"$L/bench"
python3 "$L/report6.py"
python3 "$L/check6.py"
