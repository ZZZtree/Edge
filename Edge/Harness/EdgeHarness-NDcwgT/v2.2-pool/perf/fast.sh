set -eu
while test -d /proc/50824; do sleep 1; done
sed 's/if(mode==.J. && query>=0)/if((mode==\x27J\x27 || mode==\x27G\x27) \&\& query>=0)/' perf/cache.cpp >perf/batch.cpp
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" perf/batch.cpp runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o perf/batch_worker
BATCH96=1 python3 perf/monitor.py batch
