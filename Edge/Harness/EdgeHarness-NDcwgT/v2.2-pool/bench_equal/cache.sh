set -eu
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
export LD_LIBRARY_PATH="$nv/lib64:$ll/build/bin:$PWD/vosk"
g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" bench_equal/cache.cpp runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o bench_equal/cache
exec bench_equal/cache "$HOME/models/qwen3.5-9b-q4_k_m.gguf"
