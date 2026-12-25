#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
exec python3 v23/monitor.py "$1" "$2" "$(printf '\u6309\u5f62\u72b6\u5206\u7c7b')"
