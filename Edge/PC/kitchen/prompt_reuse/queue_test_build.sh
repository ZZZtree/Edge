set -eu
cd "$(dirname "$0")/.."
python3 - <<'PY'
from pathlib import Path
d=Path('rc365')
s=(d/'managed.cpp').read_text()
patch="""
static Arena::Lease batch_area;
static int variant=0;
static vector<int> shared_tokens;
extern "C" void batch_end(){
 batch_area.reset();shared_tokens.clear();variant=0;
}
extern "C" int batch_begin(int v,int n,const char** prompts){
 batch_end();
 variant=v;
 if(v<2)return 0;
 batch_area=p->io.take(4096);
 if(!batch_area)return -1;
 if(v==2)return 0;
 auto vocab=llama_model_get_vocab(p->lm->model);
 auto buf=reinterpret_cast<int*>(batch_area->data);
 for(int a=0;a<n;a++){
  int len=llama_tokenize(vocab,prompts[a],strlen(prompts[a]),buf,1024,true,true);
  if(len<2){batch_end();return -2;}
  int l=min(len-1,kv_limit);
  if(!a)shared_tokens.assign(buf,buf+l);
  else{
   int j=0;
   while(j<l&&j<int(shared_tokens.size())&&buf[j]==shared_tokens[j])j++;
   shared_tokens.resize(j);
  }
 }
 return shared_tokens.size();
}
"""
s=s.replace('extern "C" int ask_eh',patch+'extern "C" int ask_eh')
s=s.replace('auto scratch=p->io.take(4096);','auto scratch=batch_area?batch_area:p->io.take(4096);')
s=s.replace(' int blocks=0,processed=0,emitted=0;',"""
 if(variant==0)q.flags.uncached_block=32;
 if(variant==3 && !shared_tokens.empty() && shared_tokens.size()<all.size() &&
     int(shared_tokens.size())<=kv_limit && equal(shared_tokens.begin(),shared_tokens.end(),all.begin())){
   q.prefix=shared_tokens.size();
 }
 int blocks=0,processed=0,emitted=0;""")
(d/'queue_test.cpp').write_text(s)
(d/'queue_manager.py').write_text((d/'managed.py').read_text().replace('libeh_managed.so','libqueue_test.so'))
PY
ll="$HOME/llama.cpp"
nv=/usr/local/cuda
g++ -std=c++17 -fPIC -shared -pthread -O3 -Iload -Ideps/mujoco/include -I"$nv/include" -I"$ll/include" -I"$ll/ggml/include" rc365/queue_test.cpp rc365/live_pixels.o -L"$nv/lib64" -L"$ll/build/bin" -Lvosk -lvosk -lllama -lnvinfer -lcudart -ldl -o rc365/libqueue_test.tmp deps/mujoco/libmujoco.so.3.3.7
mv rc365/libqueue_test.tmp rc365/libqueue_test.so
