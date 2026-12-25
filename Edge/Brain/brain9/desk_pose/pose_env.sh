#!/bin/bash
set -e
D="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export F2G_RADIO_REPOSITORY="$D/f2g/RADIO" F2G_RADIO_CHECKPOINT=/dev/shm/edgepose/radio-v2.5-l_half.pth.tar
export PYTHONPATH="$D/f2g/src:$D/f2g/lib:${PYTHONPATH:-}" OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
mkdir -p /dev/shm/edgepose
verify_pose_file() {
 local file="/dev/shm/edgepose/$1"
 if ! echo "$2  $file" | sha256sum --check --status; then
  curl -fsSL --retry 2 "https://huggingface.co/$3/resolve/main/$1?download=true" -o "$file.part.$$"
  echo "$2  $file.part.$$" | sha256sum --check --status
  mv "$file.part.$$" "$file"
 fi
}
verify_pose_file radio-v2.5-l_half.pth.tar 50324e8cb086885126a896ad9ecbac46355cf0e4c1d8363763b01693a4618ff1 nvidia/RADIO
verify_pose_file f2g-pose.pt bff06bd58a42fd805d8232f9ab7b4612b8eb833edf6b6cccd23e5040a8c9ca18 J3rr1/F2G-Pose
