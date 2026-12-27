#!/bin/bash
set -eo pipefail
export D=$HOME/Edge/DualRuntime
cd "$D"
source robot_bus/env.sh
export H=$base R="$D/harness_trials/follow_v2"
export EDGE_BRAIN_LORA="$D/brain9/v1/brain9.gguf"
export PYTHONPATH="$R:$D:$D/brain9/desk_pose:$D/brain9/v1:$D/robot_bus/overlay:$PYTHONPATH"
cd "$H"
if [ "$1" = build ];then
    cp "$R/voice_extend.py" "$R/extend.py"
    cp "$D/harness_trials/follow_v1/follow_policy.py" "$R/"
    bash "$D/harness_trials/scheduleAB/build.sh"
    exit
fi
exec python3 -u "$R/${1:-desk}.py" "${@:2}"
