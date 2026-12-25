set -eu
cd "$(dirname "$0")/.."
python3 - <<'PY'
from pathlib import Path
d=Path('rc365')
p=(d/'managed_pipe.hpp').read_text().replace('    rt.start();','''    rt.register_model({"vosk","voice",256*MiB,32*MiB},[](const any& fn){
      Answer a;a.text=any_cast<const function<string()>&>(fn)();return a;
    });
    rt.start();''')
(d/'pressure_runtime.hpp').write_text((d/'live_runtime.hpp').read_text().replace('pool.workers()==3','pool.workers()>=3'))
(d/'pressure_pipe.hpp').write_text(p.replace('live_runtime.hpp','pressure_runtime.hpp'))
s=(d/'managed.cpp').read_text().replace('"managed_pipe.hpp"','"pressure_pipe.hpp"')
s=s.replace('p->rt.configure_pool(m!=0);','edge::Capacity cap; if(!getenv("EH_LEGACY3")){cap.cpu=4;cap.reserve_cpu=2;} p->rt.configure_pool(m!=0,cap);')
s+="""
static unique_ptr<Speech> speech;
extern "C" void speech_init(int on){
 if(on)speech=make_unique<Speech>("vosk-model-small-cn-0.22","command.pcm");else speech.reset();
}
extern "C" int voice_eh(char *buf){
 try{
  function<string()> call=[](){return speech->run();};
  string result=mode?dispatch("vosk",call,2000).text:call();
  if(result.empty()||result.size()>2047)return -1;
  strcpy(buf,result.c_str());return 0;
 }catch(...){return -1;}
}
"""
(d/'pressure.cpp').write_text(s)
(d/'pressure_manager.py').write_text((d/'managed.py').read_text().replace('libeh_managed.so','libpressure.so'))
PY
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" rc365/pressure.cpp rc365/live_pixels.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o rc365/libpressure.tmp deps/mujoco/libmujoco.so.3.3.7
mv rc365/libpressure.tmp rc365/libpressure.so
