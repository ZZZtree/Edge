#!/bin/bash
# Optional EMC telemetry. Only the time-limited tegrastats process needs sudo.
set -euo pipefail
cd "$(dirname "$0")"
tag=${1:?provide a unique batch name}
shift
[[ "$tag" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
out="runs/bw-$tag"
mkdir -p runs
mkdir "$out"
sudo -v
trap 'touch "$out/finished"' EXIT
sudo -n /usr/bin/timeout 180 /usr/bin/tegrastats --interval 100 | python3 -u -c '
import time,sys,os
for line in sys.stdin:
    print(time.monotonic(),line.strip())
    if os.path.exists(sys.argv[1]):break
' "$out/finished" >"$out/emc.log" &
mon=$!
export EDGE_RUN_LOG="$PWD/$out/dir"
bash bandwidth.sh --suite "$@" >"$out/log" 2>&1
touch "$out/finished"
wait "$mon" || true
grep -q 'EMC_FREQ' "$out/emc.log" || { echo "missing EMC telemetry" >&2; exit 1; }
cat "$out/dir"
