#!/bin/bash
set -eu
D=$HOME/Edge/DualRuntime
cd "$D"
export F=$(mktemp -d /dev/shm/flow1.XXXXXX)
echo "$F"
cp "$D"/harness_trials/flow1/*.py "$F/"
export L=$D/harness_trials/learn6
export N=$L
H=$HOME/EdgeHarness-NDcwgT/v2.2-pool
export MUJOCO_GL=egl CROWD_HEAD=forward45 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$F:$L:$D/brain9/desk_pose:$D/brain9/v1:$D/robot_bus/overlay:$D:$H:$H/perf:$H/sensors:$H/deps:${PYTHONPATH:-}"
for i in 0 1 2;do python3 "$F/env7.py" $i >"$F/d$i" & done
wait
python3 "$F/train7.py" >"$F/train.log"
python3 "$F/general7.py" >"$F/general.log"
python3 "$F/eval7.py" >"$F/heldout"
python3 "$F/short7.py" >"$F/short"
for k in base fm ppo;do python3 "$F/test7.py" $k >"$F/$k.log" 2>&1 & done
wait
for i in 0 1;do python3 "$F/fixed7.py" fixed32 $i >"$F/fixed$i.log" 2>&1 & done
wait
python3 "$F/bench7.py" >"$F/bench.log"
python3 "$F/stats7.py"
python3 "$F/check7.py"
