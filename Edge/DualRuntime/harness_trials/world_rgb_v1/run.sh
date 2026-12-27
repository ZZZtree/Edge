#!/bin/bash
set -eo pipefail
src=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
cd ~/Edge/DualRuntime
source <(tail -n+2 robot_bus/env.sh)
export CROWD_HEAD=forward45 PYTHONDONTWRITEBYTECODE=1
export W=$(mktemp -d /dev/shm/world.XXXXXX)
echo "$W"
cp "$src"/*.py "$src/emb.pt" "$W/"
export PYTHONPATH="$W:$W/tv:$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH" YOLO_CONFIG_DIR="$W/config"
mkdir -p "$W/config"
python3 -m pip install --no-deps --target "$W/tv" torchvision==0.26.0
if [ -r "$src/yolov8s-worldv2.pt" ];then cp "$src/yolov8s-worldv2.pt" "$W/";else
curl -fLsS --retry 3 -o "$W/yolov8s-worldv2.pt" https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8s-worldv2.pt
fi
echo "9b2c17ab6124a913e9b3a5c170617920d91b0f01111a8479da69f00e2cf27792  $W/yolov8s-worldv2.pt"|sha256sum -c -
for f in newviews hold extra;do python3 "$W/$f.py";done
cd "$W"
python3 finaltest.py
python3 score.py val_ | tee validation.log
