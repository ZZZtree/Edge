set -eu
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" rc365/speechbench.cpp rc365/live_pixels.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o rc365/libspeechbench.tmp deps/mujoco/libmujoco.so.3.3.7
mv rc365/libspeechbench.tmp rc365/libspeechbench.so
