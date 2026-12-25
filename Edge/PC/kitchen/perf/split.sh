set -eu
while test -d /proc/53178; do sleep 1; done
sed 's/if(mode==.J. && query>=0)/if((mode==\x27J\x27 || mode==\x27G\x27) \&\& query>=0)/' perf/cache.cpp >perf/split.cpp
sed -i "s/return 96;/return 64;/" perf/split.cpp
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" perf/split.cpp runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o perf/split_worker
SPLIT64=1 python3 perf/monitor.py split
FAST_TOUCH=1 SPLIT64=1 python3 perf/monitor.py vector
