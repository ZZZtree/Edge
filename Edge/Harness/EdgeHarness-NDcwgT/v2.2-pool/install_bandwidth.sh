#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
chmod +x bandwidth.sh
appdir="$HOME/.local/share/applications"
desktop="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$appdir" "$desktop"
name=edgeharness-bandwidth.desktop
cat >"$appdir/$name" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=EdgeHarness 2.2 · Marvin 并发读取测试
Comment=Marvin 021Pro 共享帧和三路 YOLOX 读取对照
Exec="$PWD/bandwidth.sh"
Path=$PWD
Icon=$PWD/logo.svg
Terminal=false
Categories=Development;Science;
StartupWMClass=MarvinBandwidth
EOF
install -m 755 "$appdir/$name" "$desktop/$name"
gio set "$desktop/$name" metadata::trusted true || true
