set -eu
cd "$(dirname "$0")/.."
python3 rc365/adapt.py
python3 rc365/make_managed.py
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
"$nv/bin/nvcc" -std=c++17 -arch=sm_87 -O3 -Xcompiler -fPIC -c load/pixels.cu -o rc365/live_pixels.o
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" rc365/managed.cpp rc365/live_pixels.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o rc365/libeh_managed.tmp deps/mujoco/libmujoco.so.3.3.7
mv rc365/libeh_managed.tmp rc365/libeh_managed.so
