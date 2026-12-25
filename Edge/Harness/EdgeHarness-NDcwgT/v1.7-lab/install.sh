#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
here="$PWD"
chmod +x "$here/start.sh"
desktop="$(xdg-user-dir DESKTOP)"
apps="$HOME/.local/share/applications"
mkdir -p "$apps"
name=edgeharness-runtime17.desktop
cat > "$here/$name" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=EdgeHarness 预测实验台 1.7
Comment=Qwen 3.5 9B · MuJoCo 桌面机械臂仿真
Exec="$here/start.sh"
Path=$here
Icon=$here/logo.svg
Terminal=false
StartupWMClass=EdgeLab
Categories=Science;Robotics;
EOF
install -m 755 "$here/$name" "$apps/$name"
if [ -d "$desktop" ] && [ "$desktop" != "$HOME" ]; then
 install -m 755 "$here/$name" "$desktop/$name"
 gio set "$desktop/$name" metadata::trusted true || true
fi
