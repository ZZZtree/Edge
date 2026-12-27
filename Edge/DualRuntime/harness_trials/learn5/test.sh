set -eu
for i in 0 1 2;do
 python3 -u "$N/fault.py" $i >"$N/fault$i" &
done
wait
python3 "$N/models.py" aux
for i in 0 1 2;do
 python3 -u "$N/evalnet.py" $i >"$N/results$i" &
done
wait
wc -l "$N"/results?
