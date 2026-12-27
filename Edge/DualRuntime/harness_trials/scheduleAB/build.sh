set -e
cd "$H"
cp rc365/brain9_v1/{*.hpp,managed.cpp} "$R"/
sed -i "s|../../sensors/history.hpp|history.hpp|" "$R"/managed.cpp
python3 "$R/extend.py"
ll=$HOME/llama.cpp;nv=/usr/local/cuda
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Isensors -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" "$R/managed.cpp" rc365/ch45/pixels.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o "$R/libtest.so" deps/mujoco/libmujoco.so.3.3.7
