#!/bin/bash
set -eu
export EH40_OUT="$2"
case "$1" in
 short|kitchen) bash v23/env.sh rc365/predict40.py "$1" ;;
 belt|interrupt) bash v23/env.sh rc365/belt40.py "$1" ;;
 cuda) rc365/release40/pre4 >"$2/pre4.csv" ;;
 space) for n in resident swap; do echo "$n"; bash v23/env.sh rc365/space4.py "$n" >"$2/$n.4log"; done ;;
 *) exit 1;;
esac
