#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
python3 v23/monitor.py "$1" "$2" "$(printf '\u4ece\u4e0b\u5230\u4e0a\u8336\u53f6\u5496\u5561\u9ea6\u7247')" "$(printf '\u5e73\u94fa')"
