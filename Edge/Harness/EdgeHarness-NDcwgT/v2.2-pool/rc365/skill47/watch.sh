set -eu
d=runs/20261220-skill47
exec 9>"$d/worker.lock"
flock -n 9 || exit 2
tegrastats --interval 500 >"$d/$1.stats" &
mon=$!
trap 'kill "$mon" 2>/dev/null || true' EXIT
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
bash v23/env.sh rc365/skill47/"$1".py
echo DONE
