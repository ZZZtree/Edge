set -eu
python3 "$N/bench.py" >"$N/bench"
for i in 0 1 2;do python3 -u "$N/fast.py" $i >"$N/f$i" & done
wait
