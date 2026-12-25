set -eu
cd "$HOME/portable/ehbench"
exec 9>../results/worker.lock
flock -n 9
/usr/local/cuda/bin/nvcc -O3 -arch=sm_87 -Xcompiler -fPIC -shared load.cu -o load.so
for round in 0 1 2;do
 for hz in 30 90;do
  for j in 0 1 2;do
   mode=$(((j+round)%3))
   echo "$round $hz $mode"
   python3 bench.py "$mode" "$hz" 5 >"run_${round}_${hz}_${mode}.json"
  done
 done
done
echo DONE
