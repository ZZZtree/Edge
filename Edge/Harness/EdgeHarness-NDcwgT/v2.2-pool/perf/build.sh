set -eu
sed 's/slots=64/slots=16/;s/return window->choose(pos,end,true);/return getenv("FIX32")?min(32,end-pos):window->choose(pos,end,true);/; /auto stats=p.rt.pool_stats();/a\      size_t freeB,totalB;cu(cudaMemGetInfo(\&freeB,\&totalB));cerr<<"CUDA_BYTES "<<trial<<" "<<freeB<<" "<<totalB<<endl;
' load/multi.cpp >perf/worker.cpp
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" perf/worker.cpp runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o perf/worker
