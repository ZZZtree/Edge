set -e
for n in base1 fixed lean; do python3 perf/monitor.py "$n"; done
