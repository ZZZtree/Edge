from pathlib import Path
r=Path('rc365')
def put(f,s):(r/f).write_text(s)
def read(f):return Path(f).read_text()
def span(s,a,b,v):
 i=s.index(a);return s[:i]+v+s[s.index(b,i):]
s=read('load/trt.hpp')
s=s.replace('struct Net {','struct Net {\n  vector<Arena::Lease> buffers;')
s=s.replace('Arena& pool) {','Arena& pool,Arena& device_pool) {')
s=s.replace('cu(cudaMalloc(&p, n * sizeof(float)));','''auto slab=device_pool.take(n*sizeof(float));
      check(bool(slab),"device budget");p=reinterpret_cast<float*>(slab->data);
      buffers.push_back(slab);''').replace('cudaFree(input);','').replace('cudaFree(output);','')
assert 'device_pool)' in s and 'vector<Arena::Lease>' in s
put('managed_net.hpp',s)
put('managed_fast.hpp',read('load/fast.hpp').replace('"trt.hpp"','"managed_net.hpp"'))
s=read('rc365/live_pipeline.hpp').replace('"trt.hpp"','"managed_net.hpp"')
s=span(s,'  Net vision','  unique_ptr<Language>', '  unique_ptr<Net> vision;\n')
s=span(s,'    for (int i = 0; i < 10;','    auto net =','')
s=s.replace('net(1, vision, v)','net(1, *vision, v)')
s=span(s,'    rt.register_model({"vosk"','    rt.register_model(\n        {"qwen"','')
put('managed_pipe.hpp',s)
s=read('rc365/live.cpp')
s=span(s,'#include "fast.hpp"','static int mode;', '''#include "managed_fast.hpp"
#include "managed_pipe.hpp"
#include "../sensors/history.hpp"
#include <mujoco/mujoco.h>
#include <array>
static unique_ptr<Pipeline> p;
static string model_path;
static void* device=nullptr;
static unique_ptr<Arena> device_pool;
static unique_ptr<Pinned> storage;
static unique_ptr<Arena> images;
static constexpr int count_slots=6, frame_bytes=800*540*3;
static array<Arena::Lease,count_slots> slot;
static array<unique_ptr<Arena>,count_slots> views;
static array<unique_ptr<FastVision>,count_slots> graphs;
static FastVision* fast=nullptr;
static int kv_limit=128;
using Samples=harness::History<array<double,6>,2048>;
static unique_ptr<Samples> hist;
static int64_t last_ns;
static uint64_t pushes;
''')
s=span(s,' p=make_unique<Pipeline>','extern "C" void reset_eh', ''' model_path=path;
 hist=make_unique<Samples>();pushes=0;last_ns=0;
 storage=make_unique<Pinned>(8*MiB,cudaHostAllocMapped);
 images=make_unique<Arena>(storage->ptr,8*MiB);
 for(int i=0;i<count_slots;i++){
  slot[i]=images->take(frame_bytes);
  views[i]=make_unique<Arena>(slot[i]->data,frame_bytes);
 }
 p=make_unique<Pipeline>(path,"",1,8192,false);
}
extern "C" void* pixels_eh(int idx){
 return idx>=0&&idx<count_slots?slot[idx]->data:nullptr;
}
extern "C" int load_eh(int id){
 try{
  if(id==0){
   if(!p->lm)p->lm=make_unique<Language>(model_path.c_str(),"规划",0);
  }else if(id==1&&!p->vision){
   if(!device){
    if(cudaMalloc(&device,8*MiB)!=cudaSuccess)return -1;
    device_pool=make_unique<Arena>(device,8*MiB);
   }
   p->vision=make_unique<Net>("vision.plan",p->io,*device_pool);
   for(int i=0;i<count_slots;i++){
    graphs[i]=make_unique<FastVision>(*p->vision,*views[i],p->vision->stream);
    graphs[i]->run(false);graphs[i]->capture();
   }
   p->vision->custom=[](bool){return fast->run(true);};
  }
  return 0;
 }catch(...){return -1;}
}
extern "C" void unload_eh(int id,int trim){
 if(!id){
  p->resident_key.clear();p->cache.clear();p->lm.reset();
 }else{
  fast=nullptr;
  for(auto &g:graphs)g.reset();
  p->vision.reset();
  if(trim&&device){device_pool.reset();cudaFree(device);device=nullptr;}
 }
}
extern "C" void budget_eh(int tokens){
 kv_limit=tokens;
 if(p->lm&&int(p->resident_key.size())>tokens){
  llama_memory_clear(llama_get_memory(p->lm->ctx),true);
  p->resident_key.clear();p->cache.clear();
 }
}
extern "C" int memory_eh(double* out){
 size_t free,total;if(cudaMemGetInfo(&free,&total)!=cudaSuccess)return -1;
 out[0]=double(free)/MiB;out[1]=double(total)/MiB;
 return 0;
}
extern "C" void detail_eh(double* out){
 auto a=p->io.snapshot();
 out[0]=a.used;out[1]=a.peak;out[2]=a.allocations;out[3]=a.releases;
 out[4]=device_pool?device_pool->snapshot().used:0;
 out[5]=device_pool?8*MiB:0;
 out[6]=p->resident_key.size();out[7]=pushes;out[8]=last_ns;
 out[9]=bool(p->lm);out[10]=bool(p->vision);
}
extern "C" int sample_eh(int64_t ns,double* out){
 array<double,6> sample{};int64_t actual=0;
 auto result=hist->previous(ns,50000000,Clock::now(),sample,actual);
 if(result!=Samples::Status::matched)return -1;
 copy(sample.begin(),sample.end(),out);return 0;
}
''')
s=s.replace(' p->rt.stop();fast.reset();arena.reset();pin.reset();p.reset();',''' p->rt.stop();unload_eh(0,1);unload_eh(1,1);
 p.reset();for(auto&v:views)v.reset();for(auto&v:slot)v.reset();
 images.reset();storage.reset();hist.reset();''')
s=s.replace('int frame(const unsigned char *data)','int frame(int idx)').replace(' memcpy(fast->canvas,data,800*540*3);',' if(idx<0||idx>=count_slots||!graphs[idx])return -999;fast=graphs[idx].get();')
s=span(s,' auto tok=[&]', ' auto head=tok', ''' auto scratch=p->io.take(4096);
 if(!scratch)return -5;
 auto tok=[&](string s){
  auto* v=reinterpret_cast<int*>(scratch->data);
  int n=llama_tokenize(vocab,s.data(),s.size(),v,1024,true,true);
  if(n<=0)throw runtime_error("tokens");return vector<int>(v,v+n);};
''')
s=s.replace('q.prompt_override=all;', 'if(mode==2&&int(head.size())>kv_limit)q.flags.uncached_block=64; q.prompt_override=all;')
s=s.replace('for(int j=0;j<5;j++)mj_step(m,d);','''for(int j=0;j<5;j++){
   mj_step(m,d);
   const int64_t ns=chrono::duration_cast<chrono::nanoseconds>(Clock::now().time_since_epoch()).count();
   if(hist->push(ns,{d->time,double(d->ncon),d->qpos[0],d->qvel[0],d->qacc[0],d->ctrl[0]})){last_ns=ns;pushes++;}
  }''')
put('managed.cpp',s)

# On pressure, rebuild only the llama context, preserving model weights.
h=read('load/language.hpp')
cp=h[h.index('    auto cp ='):h.index('    check(ctx,')]
h=h.replace('llama_free(ctx);','if(ctx) llama_free(ctx);')
h=h.replace('  ~Language() {','''  bool shrink_or_expand(bool full){
    if(ctx && llama_n_ctx(ctx)==(full?1024u:512u))return true;
    if(ctx)llama_free(ctx);
    ctx=nullptr;
'''+cp.replace('n_ctx = 1024','n_ctx = full?1024:512').replace('n_seq_max = 2','n_seq_max = full?2:1')+'''    return ctx!=nullptr;
  }
  ~Language() {''')
put('managed_language.hpp',h)
put('managed_pipe.hpp',read('rc365/managed_pipe.hpp').replace('"language.hpp"','"managed_language.hpp"'))
s=span(s,'extern "C" void budget_eh','extern "C" int memory_eh','''extern "C" int budget_eh(int tokens){
 kv_limit=tokens;
 if(!p->lm)return 0;
 if(!p->lm->ctx||llama_n_ctx(p->lm->ctx)!=(tokens?1024u:512u)){
  p->resident_key.clear();p->cache.clear();
  if(!p->lm->shrink_or_expand(tokens>0)){p->lm.reset();return -1;}
 }
 return 0;
}
''')
s=s.replace('if(all.size()>512','if(all.size()+120>llama_n_ctx(ll.ctx)||all.size()>512')
s=s.replace('out[10]=bool(p->vision);','out[10]=bool(p->vision);out[11]=p->lm?llama_n_ctx(p->lm->ctx):0;')
put('managed.cpp',s)

