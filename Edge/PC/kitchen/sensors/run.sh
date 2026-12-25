#!/bin/bash
set -eu
cd "$(dirname "$0")"
d=$(mktemp -d run-XXXXXXXX)
echo "$d"
i=0
for order in "copy single share" "single share copy" "share copy single"; do
 i=$((i+1))
 for mode in $order; do
   rc=0
   ./bench "$mode" 4 4 60 44 >"$d/$i-$mode.csv" || rc=$?
   echo "$i $mode $rc" >>"$d/checks"
 done
done
