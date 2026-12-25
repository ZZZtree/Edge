set -e
while test -d /proc/51664; do sleep 1; done
FAST_TOUCH=1 BATCH96=1 python3 perf/monitor.py contact1
