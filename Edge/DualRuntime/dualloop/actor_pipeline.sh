#!/usr/bin/env bash
set -eo pipefail
cd "$HOME/Edge/DualRuntime"
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
exec 9>dualloop/worker.lock
flock -w 1200 9
python3 -Bu -m dualloop.actor_search actor_v1
python3 -Bu -m dualloop.actor_shapes
python3 -Bu -m dualloop.actor_train
python3 -Bu -m dualloop.actor_eval
