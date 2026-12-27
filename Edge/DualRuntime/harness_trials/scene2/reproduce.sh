#!/bin/bash
set -eo pipefail
src=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
cd ~/Edge/DualRuntime
source <(tail -n+2 robot_bus/env.sh)
export W=$(mktemp -d /dev/shm/scene2.XXXXXX)
echo "$W"
cp "$src"/*.py "$src"/*.sh "$W/"
cp -r "$src"/run*_0 "$W/"
cp ~/Edge/DualRuntime/harness_trials/world_rgb_v1/{emb.pt,yolov8s-worldv2.pt} "$W/"
export PYTHONDONTWRITEBYTECODE=1 CROWD_HEAD=forward45 PYTHONPATH="$W:$W/tv:$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export YOLO_CONFIG_DIR="$W/config" DUAL_STD_LOG="$W/brain.log" DUAL_REQ_LOG="$W/req.log"
mkdir -p "$W/config"
python3 -m pip install --no-deps --target "$W/tv" torchvision==0.26.0
python3 "$W/extra.py"
python3 "$W/replay.py"
python3 -u "$W/live2.py" >"$W/live.log" 2>&1
bash "$W/after.sh"
python3 -u "$W/planner.py"
python3 "$W/conservative.py"
python3 "$W/holdcheck.py"
python3 "$W/analyze.py"
