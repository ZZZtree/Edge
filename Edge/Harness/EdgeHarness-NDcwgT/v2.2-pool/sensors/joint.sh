#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
d=$(mktemp -d sensors/mixed-XXXXXXXX)
echo "$d"
for mode in "$@"; do
 echo "$mode"
 python3 sensors/jmonitor.py "${d#sensors/}/$mode" "$mode"
done
