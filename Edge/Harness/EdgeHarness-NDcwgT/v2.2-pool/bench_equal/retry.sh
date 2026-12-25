set -eu
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
sed -e 's/1,8192,true/1,9216,true/' -e 's/check(x.status==edge::Status::Completed,"inference failed");/if(x.status!=edge::Status::Completed)cerr<<x.reason<<endl;check(x.status==edge::Status::Completed,"inference failed");/' perf/worker.cpp >bench_equal/worker.cpp
g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" bench_equal/worker.cpp runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o bench_equal/worker
sed 's@"perf/worker"@"bench_equal/worker"@' perf/perf_process.py >bench_equal/equal_process.py
exec bash v23/env.sh bench_equal/mixed.py
