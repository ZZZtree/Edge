#!/bin/bash
set -eu
D=$HOME/Edge/DualRuntime
cd "$D"
export G=$(mktemp -d /dev/shm/flow2.XXXXXX)
echo "$G"
cp "$D"/harness_trials/flow2/*.py "$G/"
export L=$D/harness_trials/learn6 F=$D/harness_trials/flow1
export N=$L
H=$HOME/EdgeHarness-NDcwgT/v2.2-pool
export MUJOCO_GL=egl CROWD_HEAD=forward45 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$G:$F:$L:$D/brain9/desk_pose:$D/brain9/v1:$D/robot_bus/overlay:$D:$H:$H/perf:$H/sensors:$H/deps:${PYTHONPATH:-}"
python3 "$G/preview.py" auto 8203 8600 8601 8602 8700 8701 &
pid=$!
python3 "$G/clean.py" old 8600 8601 8602 8700 8701
wait "$pid"
python3 "$G/sum8.py"
python3 "$G/report8.py"
for seed in 8602 8800 8801;do python3 "$G/shape8.py" shape $seed;done
python3 "$G/clean.py" old 8800 8801
python3 "$G/sum8.py"
