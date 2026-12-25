#!/bin/bash
set -eo pipefail
source ~/portable/robot_bus/env.sh
export PYTHONPATH="$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
exec flock -w 900 results/worker.lock python3 -u brain9/v1/one_sim.py "$@"
