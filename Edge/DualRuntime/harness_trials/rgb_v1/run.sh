#!/bin/bash
set -eo pipefail
src=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
cd "$HOME/Edge/DualRuntime"
source <(tail -n+2 robot_bus/env.sh)
export PYTHONDONTWRITEBYTECODE=1 CROWD_HEAD=forward45 PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
dir=$(mktemp -d /dev/shm/edge_rgb.XXXXXX)
echo "$dir"
cp "$src"/*.py "$dir/"
for name in capture newviews hold bench static validate live audit summarize;do
 python3 -u "$dir/$name.py" 2>&1 | tee "$dir/$name.log"
done
