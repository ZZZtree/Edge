#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
unset FAST_TOUCH SPLIT64 KEEP_PREFIX FIX32
case "${1:-}" in
 base_touch) export FAST_TOUCH=1 ;;
 base|lean|fixed|cache) ;;
 split) export SPLIT64=1 ;;
 contact) export FAST_TOUCH=1 SPLIT64=1 ;;
 *) echo 'Usage: bash perf/bench.sh base|base_touch|lean|fixed|cache|split|contact'; exit 2 ;;
esac
name="$1-$(date +%Y%m%d-%H%M%S)-$$"
echo "Output: perf/$name"
python3 perf/monitor.py "$name"
tail -n1 "perf/$name.log"
