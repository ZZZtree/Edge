#!/bin/bash
set -eo pipefail
cd "$HOME/Edge/DualRuntime"
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export QT_FONT_DPI=96
exec python3 -Bu -m dualloop.dual_ui "$@"
