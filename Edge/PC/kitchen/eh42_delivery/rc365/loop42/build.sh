set -eu
cd "$(dirname "$0")/../.."
dst=rc365/loop42
python3 "$dst/generate.py"
ll="$HOME/llama.cpp"; nv=/usr/local/cuda
"$nv/bin/nvcc" -std=c++17 -arch=sm_87 -O3 -Xcompiler -fPIC -c load/pixels.cu -o "$dst/pixels.o"
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" "$dst/managed.cpp" "$dst/pixels.o" -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o "$dst/libeh42.tmp" deps/mujoco/libmujoco.so.3.3.7
mv "$dst/libeh42.tmp" "$dst/libeh42.so"
