#!/bin/bash
set -euo pipefail
cd ~/EdgeHarness-NDcwgT/v2.2-pool
dst=rc365/brain9_v1
mkdir -p "$dst"
cp rc365/ch45/{managed.cpp,*.hpp,managed.py,loop.py,live.py} "$dst/"
python3 - <<'PY'
from pathlib import Path
p=Path('rc365/brain9_v1/managed_language.hpp')
x=p.read_text()
x=x.replace('  llama_context* ctx;', '''  llama_context* ctx;
  llama_adapter_lora* adapter = nullptr;
  bool bind_adapter() {
    if (!ctx) return false;
    if (!adapter) return true;
    float scale = 1.f;
    if (llama_set_adapters_lora(ctx, &adapter, 1, &scale) == 0) return true;
    llama_free(ctx);
    ctx = nullptr;
    return false;
  }''')
x=x.replace('    check(ctx, "llama context");','''    const char* file = std::getenv("EDGE_BRAIN_LORA");
    if (file && *file && ctx) adapter = llama_adapter_lora_init(model, file);
    if ((file && *file && !adapter) || !bind_adapter()) {
      if (ctx) llama_free(ctx);
      llama_model_free(model);
      llama_backend_free();
      throw std::runtime_error("Brain context/adapter initialization failed");
    }
    if (adapter) fprintf(stderr,"Brain LoRA active: %s\\n",file);''')
x=x.replace('    return ctx!=nullptr;','    return bind_adapter();')
assert x.count('bind_adapter()')==3
p.write_text('#include <cstdlib>\n'+x)
PY
ll="$HOME/llama.cpp"; nv=/usr/local/cuda
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" "$dst/managed.cpp" rc365/ch45/pixels.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o "$dst/libeh45.tmp" deps/mujoco/libmujoco.so.3.3.7
mv "$dst/libeh45.tmp" "$dst/libeh45.so"
echo built
