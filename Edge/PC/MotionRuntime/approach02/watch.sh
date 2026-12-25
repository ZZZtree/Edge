set -eu
project="$HOME/MotionRuntime/approach02"
cd "$HOME/EdgeHarness-NDcwgT/v2.2-pool"
exec 9>"$project/results/worker.lock"
flock -n 9 || exit 2
tegrastats --interval 500 >"$project/results/$1.stats" &
mon=$!
trap 'kill "$mon" 2>/dev/null || true' EXIT
bash v23/env.sh "$project/$1.py"
echo DONE
