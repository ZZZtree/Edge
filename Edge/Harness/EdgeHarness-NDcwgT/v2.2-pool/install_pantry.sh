#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
chmod +x pantry.sh
appdir="$HOME/.local/share/applications"
desktop="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$appdir" "$desktop"
name=edgeharness-kitchen.desktop
cat >"$appdir/$name" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=EdgeHarness · 厨房台面整理
Comment=Marvin 双手与仿真滑台，三盒食品换位与多模型调度对照
Exec="$PWD/pantry.sh"
Path=$PWD
Icon=$PWD/logo.svg
Terminal=false
Categories=Development;Science;
EOF
install -m 755 "$appdir/$name" "$desktop/$name"
gio set "$desktop/$name" metadata::trusted true || true
