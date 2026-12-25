set -eu
cd "$(dirname "$0")/../.."
dst=rc365/lane42
mkdir -p "$dst"
cp rc365/loop42/{loop.py,scene.py,managed.py,live.py,managed.cpp,managed_fast.hpp,managed_language.hpp,managed_net.hpp,managed_pipe.hpp,live_runtime.hpp,adapter.py,bench.py,dag.py,capacity.py} "$dst/"
python3 - <<'PY'
from pathlib import Path
d=Path("rc365/lane42")
h=d/'live_runtime.hpp'
s=h.read_text()
assert s.count('pool.workers()==3')==1
h.write_text(s.replace('pool.workers()==3','pool.workers()>=3'))
with (d/'managed.cpp').open('a') as f:
 f.write('''
extern "C" int workers42(int count){
 try{
  if(count!=3 && count!=4)return -1;
  edge::Capacity cap;cap.cpu=count;
  p->rt.configure_pool(true,cap);
  before=p->rt.snapshot();return 0;
 }catch(...){return -2;}
}
''')
PY
ll="$HOME/llama.cpp"; nv=/usr/local/cuda
"$nv/bin/nvcc" -std=c++17 -arch=sm_87 -O3 -Xcompiler -fPIC -c load/pixels.cu -o "$dst/pixels.o"
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" "$dst/managed.cpp" "$dst/pixels.o" -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o "$dst/libeh42.tmp" deps/mujoco/libmujoco.so.3.3.7
mv "$dst/libeh42.tmp" "$dst/libeh42.so"
