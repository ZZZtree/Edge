#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ll=${LLAMA:-"$HOME/llama.cpp"}
export LD_LIBRARY_PATH="$ll/build/bin:/usr/local/cuda/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
python3 analysis.py compare pressure ablation
g++ -std=c++17 -O2 -pthread pool_bench.cpp -o build/pool
./build/pool > orin_pool.csv
g++ -std=c++17 -O2 -I"$ll/include" -I"$ll/ggml/include" decode.cpp "$ll/build/bin/libllama.so" -o build/decode
awk -F, '$3=="qwen" {gsub(/"/,"",$11);print $11}' compare/requests.csv pressure/requests.csv ablation/requests.csv | sort -u | ./build/decode "$1" > decoded.tsv 2> build/decode.log
sha256sum *.cpp *.hpp *.py *.sh CMakeLists.txt command.pcm >source.sha
cat orin_pool.csv
cut -f2 decoded.tsv
