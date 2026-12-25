#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p deps meshes
# Jetson reference wheel: Linux aarch64, CPython 3.10.
if ! test -e deps/mujoco/libmujoco.so.3.3.7; then
  python3 -m pip download --no-deps --no-cache-dir --only-binary=:all: -d deps mujoco==3.3.7
  wheel=deps/mujoco-3.3.7-cp310-cp310-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl
  echo "205b6915d30c7d1927e942d8940678e86e564838bc26b921920a023c8f428e2b  $wheel" | sha256sum -c -
  unzip -nq "$wheel" 'mujoco/include/*' 'mujoco/libmujoco.so*' -d deps
fi
base=https://raw.githubusercontent.com/unitreerobotics/unitree_mujoco/1eb6642e3f3fdfb7fb13a9794fd6a2dd93ea0e7d/unitree_robots/g1
fetch(){
  local url=$1 path=$2 sum=$3
  if ! test -s "$path"; then
    curl -fLsS --retry 3 --connect-timeout 10 "$url" -o "$path.part"
    echo "$sum  $path.part" | sha256sum -c -
    mv "$path.part" "$path"
  fi
  echo "$sum  $path" | sha256sum -c -
}
fetch "$base/g1_29dof.xml" g1.xml 423e28bd718b19f7a65cda539b6f794ddbb268b4b9bdbd85f4bd982b30729617
fetch "$base/scene_29dof.xml" scene0.xml e254f11acce2ec6f6efa5bf9b15e288bbd0ca29aeeabb1e1d0fea92f65436bbf
fetch https://raw.githubusercontent.com/unitreerobotics/unitree_rl_lab/4960b84732b0c2ec593dccbfe963fda1bcd7b1e3/deploy/robots/g1_29dof/config/policy/velocity/v0/params/deploy.yaml deploy.yaml 64b04c0596a7010f39f8ac6e9ec46dc750141063cdcf2d42c83ecc444e57bc63
while read -r sum path; do fetch "$base/$path" "$path" "$sum"; done < meshes.sha
python3 scene.py
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
cd ..
export LD_LIBRARY_PATH="$HOME/llama.cpp/build/bin:/usr/local/cuda/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
./closed_loop/build/sanity
