#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
for f in perf/worker perf/cache_worker sensors/joint sensors/aligned; do
 test -x "$f" || { echo "Missing $f" >&2; exit 1; }
done
d=$(mktemp -d sensors/mixed-XXXXXXXX)
echo "$d"
for mode in solo copy share pin cache aligned paced; do
 echo "$mode"
 python3 sensors/jmonitor.py "${d#sensors/}/$mode" "$mode"
done
python3 sensors/profile_joint.py "$d"
python3 sensors/report_joint.py "$d"
