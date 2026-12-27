#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/Edge/DualRuntime"
set +u
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
set -u
run(){ python3 -Bu -m "dualloop.$@"; }
# First argument is an unused experiment name to avoid overwriting earlier results.
name=${1:?supply a unique name}
data=dualloop/dual_data
test ! -e "$data/$name"
exec 9>dualloop/worker.lock
flock -w 1600 9
run fusion_sim fusion_v1 13000 13200 8
run fusion_train fusion_v1 "$name"
run fusion_train fusion_v1 "${name}_long" --length
run fusion_trt fusion_v1 "$name"
run fusion_live "$name" 10
run fusion_audit "$name"
