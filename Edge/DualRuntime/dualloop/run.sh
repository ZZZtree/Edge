#!/bin/bash
set -eo pipefail
cd "$HOME/portable"
source robot_bus/env.sh
export PYTHONPATH="$PWD/brain9/desk_pose:$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
export CROWD_HEAD="${CROWD_HEAD:-forward45}"
exec 9>dualloop/worker.lock
flock -n 9 || { echo "dualloop busy"; exit 1; }
case "${1:-check}" in
 check) python3 -m dualloop.checks && python3 -m dualloop.interrupt ;;
 bench) python3 -u -m dualloop.demo --real --pair --tag rerun 277 815 811 3 ;;
 replay) python3 -u -m dualloop.demo --tag replay 277 815 ;;
 sim) shift; python3 -u -m dualloop.demo --real "$@" ;;
 *) echo "check | bench | replay | sim SEED ..."; exit 2 ;;
esac
