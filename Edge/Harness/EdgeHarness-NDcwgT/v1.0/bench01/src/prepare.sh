#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Run only in a project copy on the target Jetson. Existing weights are verified.
fetch() {
  local url=$1 out=$2 hash=$3
  if [[ ! -s "$out" ]]; then
    curl --retry 3 -fSL -C - -o "$out.part" "$url"
    echo "$hash  $out.part" | sha256sum -c -
    mv "$out.part" "$out"
  fi
  echo "$hash  $out" | sha256sum -c -
}
fetch 'https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx' yolox_s.onnx c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063
fetch 'https://raw.githubusercontent.com/unitreerobotics/unitree_rl_lab/4960b84732b0c2ec593dccbfe963fda1bcd7b1e3/deploy/robots/g1_29dof/config/policy/velocity/v0/exported/policy.onnx' policy.onnx 610c27e463a8f666aa50a06346678c00b4df3859f10b54bcc1f817c28251406f
if [[ ! -s vosk/libvosk.so ]]; then
  python3 -m pip download --no-deps --no-cache-dir vosk==0.3.45 -d .
  wheel=vosk-0.3.45-py3-none-manylinux2014_aarch64.whl
  echo "54efb47dd890e544e9e20f0316413acec7f8680d04ec095c6140ab4e70262704  $wheel" | sha256sum -c -
  unzip -nq "$wheel" vosk/libvosk.so
fi
if [[ ! -s vosk-model-small-cn-0.22/am/final.mdl ]]; then
  fetch 'https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip' cn.zip 3af8b0e7e0f835ae9d414ce5df580237a3cfb08d586c9fbbb0f7ff29ad5b14ba
  unzip -nq cn.zip
fi
trt=/usr/src/tensorrt/bin/trtexec
test -s policy.plan || "$trt" --onnx=policy.onnx --saveEngine=policy.plan --skipInference
test -s vision.plan || "$trt" --onnx=yolox_s.onnx --fp16 --builderOptimizationLevel=2 --saveEngine=vision.plan --skipInference
python3 image.py
