#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
chmod +x run.sh
appdir="$HOME/.local/share/applications"
desktop="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$appdir" "$desktop"
name=edgeharness-marvin21.desktop
cat >"$appdir/$name" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=EdgeHarness 2.1 · Marvin 泛化实验台
Comment=Marvin 021Pro 桌面仿真与 Harness 对照
Exec="$PWD/run.sh"
Path=$PWD
Icon=$PWD/logo.svg
Terminal=false
Categories=Development;Science;
StartupWMClass=MarvinLab21
EOF
install -m 755 "$appdir/$name" "$desktop/$name"
gio set "$desktop/$name" metadata::trusted true || true

