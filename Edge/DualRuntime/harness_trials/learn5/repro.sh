#!/bin/bash
set -eu
D=$HOME/Edge/DualRuntime
cd "$D"
export N=$(mktemp -d /dev/shm/learn5.XXXXXX)
echo "$N"
cp "$D"/harness_trials/learn5/*.py "$D"/harness_trials/learn5/*.sh "$N"/
H=$HOME/EdgeHarness-NDcwgT/v2.2-pool
export MUJOCO_GL=egl CROWD_HEAD=forward45 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$D/brain9/desk_pose:$D/brain9/v1:$D/robot_bus/overlay:$D:$H:$H/perf:$H/sensors:$H/deps:${PYTHONPATH:-}"
unset CROWDED
python3 "$N/data.py" >"$N/data"
python3 "$N/models.py" vision
python3 "$N/guardfit.py"
for i in 0 1 2;do python3 -u "$N/train.py" $i >"$N/train$i" & done
wait
bash "$N/test.sh"
CROWDED=1 python3 "$N/crowd.py" >"$N/crowd"
bash "$N/guard.sh"
bash "$N/last.sh"
python3 "$N/statistics5.py"
