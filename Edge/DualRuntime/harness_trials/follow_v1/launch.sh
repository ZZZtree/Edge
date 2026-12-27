#!/bin/bash
set -e
cd "$HOME/Edge/DualRuntime"
source robot_bus/env.sh
cd "$HOME/Edge/DualRuntime"
export PYTHONPATH="$PWD:$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
exec python3 harness_trials/follow_v1/follow_ui.py "$@"
