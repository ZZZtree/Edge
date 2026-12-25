set -eu
cd "$HOME/portable/mrbench"
exec 9>../results/worker.lock
flock 9
for pair in "1 direct basic full" "2 basic full direct" "3 full direct basic";do
 set -- $pair
 n=$1
 shift
 for mode in "$@"; do
  echo "$n $mode"
  bash ~/EdgeHarness-NDcwgT/v2.2-pool/v23/env.sh "$PWD/mr_perf.py" "$mode" >"results/test_${mode}_${n}.json"
 done
done
echo DONE
