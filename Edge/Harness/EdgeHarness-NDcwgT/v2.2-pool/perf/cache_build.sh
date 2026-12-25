set -eu
sed -e 's/void reset() {/void reset(bool keep_prefix=false) {/' -e '129,131s/resident_key.clear();/if (!keep_prefix) resident_key.clear();/' -e '/a.cache_ms = diff(Clock::now(),t_lookup);/a\    if (req.prime \&\& pos == fork_at) return a;' load/pipeline.hpp >perf/cache_pipeline.hpp
sed -e 's/"pipeline.hpp"/"cache_pipeline.hpp"/' -e 's/^  p.reset();$/  p.reset(true);/' -e 's/p.reset();p.rt.configure_pool/p.reset(mode==\x27G\x27);p.rt.configure_pool/' perf/worker.cpp >perf/cache.cpp
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -pthread -O3 -Iload -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" perf/cache.cpp runs/multi.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o perf/cache_worker
