#!/bin/bash
source ~/portable/robot_bus/env.sh
export PYTHONPATH="$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export QT_FONT_DPI=96
if xrandr --current | head -1 | grep -q "current 3840 x 2160"; then export QT_SCALE_FACTOR=2; fi
exec python3 -u brain9/desk_pose/StorageDesk.py "$@"
