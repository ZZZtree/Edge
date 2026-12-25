set -e
while test -d /proc/48700; do sleep 1; done
bash perf/cache_build.sh
for n in cache cache2 base2; do python3 perf/monitor.py "$n"; done
