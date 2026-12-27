#!/bin/bash
set -eo pipefail
src=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
export H=$HOME/EdgeHarness-NDcwgT/v2.2-pool D=$HOME/Edge/DualRuntime
export R=$(mktemp -d /dev/shm/ehab.XXXXXX)
echo "$R"
export W=$D/harness_trials/world_rgb_v1
cd "$D"
source <(tail -n+2 robot_bus/env.sh)
export PYTHONDONTWRITEBYTECODE=1 CROWD_HEAD=forward45 PYTHONPATH="$R/deps:$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH" YOLO_CONFIG_DIR="$R/config"
mkdir -p "$R/config"
cp "$src"/*.py "$src"/*.sh "$R/"
python3 -m pip install --no-deps --target "$R/deps" torchvision==0.26.0
python3 "$R/layouts.py"
cd "$R"
bash build.sh
bash run.sh paired 3 80 >paired.log 2>&1
bash pressure.sh >pressure.log 2>&1
python3 summary.py paired pressure
