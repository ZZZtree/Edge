#!/bin/bash
set -eo pipefail
src=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
cd ~/Edge/DualRuntime
source <(tail -n+2 robot_bus/env.sh)
export V=$(mktemp -d /dev/shm/compareRGB.XXXXXX)
echo "$V"
cp "$src"/*.py "$V/"
cp harness_trials/scene2/{detector.py,graph.py,refine.py} "$V/"
cp harness_trials/world_rgb_v1/{yolov8s-worldv2.pt,emb.pt} "$V/"
export PYTHONPATH="$V:$V/tv:$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH" CROWD_HEAD=forward45 YOLO_CONFIG_DIR="$V/config"
mkdir -p "$V/config"
python3 -m pip install --no-deps --target "$V/tv" torchvision==0.26.0
python3 "$V/layouts.py"
cd "$V"
python3 get.py
sed 's|^cd /dev/shm/visionAB|cd "$V"|' "$src/start.sh" >start.sh
bash start.sh >server.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
until curl -fs http://127.0.0.1:18391/health >/dev/null;do kill -0 "$server";sleep 1;done
python3 exp.py
python3 scoreab.py
