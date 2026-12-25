set -eu
cd "$HOME/portable/mrbench"
exec 9>../results/worker.lock
flock 9
for pair in "1 serial_db parallel_single native_single native_db" "2 native_db native_single parallel_single serial_db" "3 parallel_single serial_db native_db native_single";do
 set -- $pair
 n=$1
 shift
 for mode in "$@"; do
  echo "$n $mode"
  bash ~/EdgeHarness-NDcwgT/v2.2-pool/v23/env.sh "$PWD/mr_perf.py" "$mode" >"results/test_${mode}_${n}.json"
 done
done
echo DONE
