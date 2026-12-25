set -eu
cd "$HOME/portable/ehbench"
exec 9>../results/worker.lock
flock -n 9
for r in 0 1 2; do
 for i in 0 1; do
  j=$(((i+r)%2))
  LEAD=$( [ "$j" -eq 0 ] && echo 0 || echo .00015 ) python3 wake.py 2 90 5 >wake_${r}_${j}.json
 done
done
echo DONE
