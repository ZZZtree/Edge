#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
chmod +x stress.sh
appdir="$HOME/.local/share/applications"
desktop="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$appdir" "$desktop"
name=edgeharness-stress22.desktop
cat >"$appdir/$name" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=EdgeHarness 2.2 · Marvin 搬运压力测试
Comment=Marvin 021Pro 双臂横移与五组调度对照
Exec="$PWD/stress.sh"
Path=$PWD
Icon=$PWD/logo.svg
Terminal=false
Categories=Development;Science;
StartupWMClass=MarvinStress22
EOF
install -m 755 "$appdir/$name" "$desktop/$name"
gio set "$desktop/$name" metadata::trusted true || true
