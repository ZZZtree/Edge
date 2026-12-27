set -eu
export CROWDED=1
python3 "$N/guardfit.py"
python3 -u "$N/extra.py" >"$N/extra"
for i in 0 1 2;do python3 -u "$N/physical.py" $i >"$N/g$i" & done
wait
