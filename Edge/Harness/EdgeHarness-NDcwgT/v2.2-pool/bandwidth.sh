#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export EDGE_READERS=${EDGE_READERS:-3}
[[ "$EDGE_READERS" =~ ^[1-8]$ ]] || { echo "EDGE_READERS must be 1..8" >&2; exit 2; }
if [[ ! -x load/stress_worker || ! -f load/marker.so ]]; then bash load/build_stress.sh; fi
exec bash stress.sh --bandwidth "$@"
