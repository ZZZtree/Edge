set -eo pipefail
source ~/portable/robot_bus/env.sh
export PYTHONPATH="$PWD/brain9/v1:$PWD/robot_bus/overlay:$PYTHONPATH"
d=$PWD/brain9/v1
exec 9>results/worker.lock
flock -w 90 9
python3 -u "$d/film_test.py" prep
export EDGE_BRAIN_LORA="$d/brain9.gguf"
(cd ~/EdgeHarness-NDcwgT/v2.2-pool; bash v23/env.sh "$d/film_ask.py" >"$d/film_ask.log" 2>&1)
python3 -u "$d/film_test.py" run
echo done
