#!/bin/bash
set -eu
src=$(dirname "$(realpath "$0")")
mkdir -p /dev/shm/rc365
cd /dev/shm/rc365
if [[ $src != "$PWD" ]]; then cp "$src"/*.py "$src"/env .; fi
. ./env
fetch(){
 if ! unzip -tq "$1.zip" >/dev/null 2>&1; then curl -fsSL --retry 2 "$2" -o "$1.zip"; fi
}
for spec in robocasa/robocasa:8471065f52d088a0070d310c0d6ed599d099089e:main ARISE-Initiative/robosuite:5ce6643f3092639d08f7b0f90ed1c6a84f50552c:master; do
 IFS=: read -r repo sha branch <<<"$spec"
 n=${repo#*/}
 if [[ ! -d "$n-$branch" ]]; then
  fetch "$n" "https://codeload.github.com/$repo/zip/$sha"
  unzip -oq "$n.zip"
  mv "$n-$sha" "$n-$branch"
 fi
done
base=https://huggingface.co/datasets
a=robocasa-main/robocasa/models/assets
for n in textures fixtures; do
 fetch "$n" "$base/robocasa/robocasa-assets/resolve/main/$n.zip"
 unzip -oq "$n.zip" -d "$a"
done
for n in fixtures lightwheel; do
 fetch "new$n" "$base/twilighted/Robocasa365-Assets/resolve/main/$n.zip"
done
sha256sum -c <<'SUM'
62c1c87776edda9b7c42dda7b00781a1e5a7f90acc3e49d06c39c9545cbd6c3e  newfixtures.zip
a1db739b0e80fc4d56d4be27d89dba3aa60000e9648c5607874700e0f14b7955  newlightwheel.zip
SUM
unzip -oq newfixtures.zip -d "$a"
unzip -oq newlightwheel.zip -d "$a/objects"
python3 -m pip install -t lib --only-binary=:all: --no-deps numpy==2.2.5 numba==0.61.2 llvmlite==0.44.0 scipy==1.15.3 mujoco==3.3.1 pygame pillow opencv-python-headless tqdm termcolor imageio h5py lxml gymnasium trimesh absl-py etils pyopengl glfw mink qpsolvers cloudpickle typing_extensions pynput
