extern "C" void* vosk_recognizer_new_grm(void*,float,const char*);
#include "managed_fast.hpp"
#include "managed_pipe.hpp"
#include "history.hpp"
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
static int mode;static bool plain_reuse=false;
extern "C" void direct43(int reuse){mode=0;plain_reuse=reuse;p->reset();}
static edge::Stats before;
static Answer dispatch(string lane,any arg,int ms){
 edge::Options o;o.deadline=Clock::now()+Ms(ms);
 auto r=p->rt.submit_async(lane,move(arg),o).result.get();
 if(r.status!=edge::Status::Completed)throw runtime_error(r.reason);
 return any_cast<Answer>(r.value);
}
extern "C" void start_eh(const char* path){
 model_path=path;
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
extern "C" int budget_eh(int tokens){
 kv_limit=tokens;
 if(!p->lm)return 0;
 if(!p->lm->ctx||llama_n_ctx(p->lm->ctx)!=(tokens?1024u:512u)){
  p->resident_key.clear();p->cache.clear();
  if(!p->lm->shrink_or_expand(tokens>0)){p->lm.reset();return -1;}
 }
 return 0;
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
 out[9]=bool(p->lm);out[10]=bool(p->vision);out[11]=p->lm?llama_n_ctx(p->lm->ctx):0;
}
extern "C" int sample_eh(int64_t ns,double* out){
 array<double,6> sample{};int64_t actual=0;
 auto result=hist->previous(ns,50000000,Clock::now(),sample,actual);
 if(result!=Samples::Status::matched)return -1;
 copy(sample.begin(),sample.end(),out);return 0;
}
extern "C" void reset_eh(int m){
 mode=m;p->reset();p->rt.configure_pool(m!=0);before=p->rt.snapshot();
}
extern "C" void stop_eh(){
 p->rt.stop();unload_eh(0,1);unload_eh(1,1);
 p.reset();for(auto&v:views)v.reset();for(auto&v:slot)v.reset();
 images.reset();storage.reset();hist.reset();
}
extern "C" int motor(void(*cb)()){
 try{if(mode)dispatch("hand",function<void()>(cb),10);else cb();return 0;}catch(...){return -1;}
}
extern "C" int frame(int idx){
 try{
 auto t=Clock::now();
 if(idx<0||idx>=count_slots||!graphs[idx])return -999;fast=graphs[idx].get();
 if(mode)dispatch("yolox",Request{{'o'},0},40);else fast->run(true);
 p->recent.observe(diff(Clock::now(),t));return fast->label();
 }catch(...){return -999;}
}
extern "C" void stats_eh(double*out){
 auto s=p->rt.snapshot();auto a=p->rt.pool_stats();
 int i=0;for(double x:vector<double>{double(s.completed-before.completed),double(a.granted),double(a.returned),double(a.contended),double(a.peak.cpu),double(a.peak.gpu),double(s.missed-before.missed),double(a.live.cpu)})out[i++]=x;
}
using Flag=std::atomic<bool>;
extern "C" Flag* create41(){return new Flag(false);}
extern "C" void cancel41(Flag* f){f->store(true);}
extern "C" void destroy41(Flag* f){delete f;}
static int64_t tick41(){return chrono::duration_cast<chrono::nanoseconds>(Clock::now().time_since_epoch()).count();}
#include "greedy44.hpp"
extern "C" int ask41(Flag* stop,int64_t* trace,const char* prefix,const char* tail,const char* grammar,char* text,double*out){
 try{
 auto& ll=*p->lm;auto vocab=llama_model_get_vocab(ll.model);
 auto scratch=mode?p->io.take(4096):Arena::Lease{};
 if(mode&&!scratch)return -5;int temporary[1024];
 auto tok=[&](string s){
  auto* v=mode?reinterpret_cast<int*>(scratch->data):temporary;
  int n=llama_tokenize(vocab,s.data(),s.size(),v,1024,true,true);
  if(n<=0)throw runtime_error("tokens");return vector<int>(v,v+n);};
 auto head=tok(prefix),all=tok(string(prefix)+tail);
 if(all.size()+120>llama_n_ctx(ll.ctx)||all.size()>512||head.size()>=all.size()||!equal(head.begin(),head.end(),all.begin()))return -2;
 auto chain=llama_sampler_chain_init(llama_sampler_chain_default_params());
 unique_ptr<llama_sampler,decltype(&llama_sampler_free)> owner(chain,llama_sampler_free);
 auto g=llama_sampler_init_grammar(vocab,grammar,"root");if(!g)return -3;
 llama_sampler_chain_add(chain,g);llama_sampler_chain_add(chain,llama_sampler_init_greedy());
 Request q{{(mode==2||plain_reuse)?'o':mode?'r':'d',mode==1?64:mode==3?512:0},0};
 if(mode==2&&int(head.size())>kv_limit)q.flags.uncached_block=64; q.prompt_override=all;q.prefix=head.size();q.outputs=120;
 int blocks=0,processed=0,emitted=0;
 const int mask=variant44.load();
 q.state_only=(mask&2)!=0;
 int chunk=mask>>8;
 if(chunk>0)q.choose_block=[chunk](int,int){return chunk;};
 counters44[6]=ll.vocab;
 q.halt=[&](int phase,int saved){
   trace[5]=saved;
   if(!stop||!stop->load())return false;
   trace[0]=tick41();trace[1]=phase;return true;
 };
 q.sample=[&](){emitted++;auto token=sample44(ll,chain,g,mask);
 if(!trace[2])trace[2]=tick41();return token;};
 q.record_block=[&](int,int n,double dt){counters44[7]++;counters44[8]+=int64_t(dt*1e6);trace[8+blocks]=n;blocks++;processed+=n;};
 auto a=mode?dispatch("qwen",q,5000):p->generate(q);
 trace[3]=tick41();trace[4]=blocks;trace[6]=emitted;trace[7]=all.size();if(trace[0])return 41;
 if(a.text.size()>=4096)return -4;
 strcpy(text,a.text.c_str());
 out[0]=a.ttft;out[1]=all.size();out[2]=a.saved;out[3]=blocks;out[4]=processed;out[5]=a.prefill_yields;out[6]=a.decode_yields;out[7]=a.wait;out[8]=emitted;out[9]=a.small;out[10]=a.large;
 return 0;
 }catch(const exception&e){cerr<<e.what()<<endl;return -1;}
}
#include <mujoco/mujoco.h>
extern "C" int integrate(mjModel* m,mjData* d){
 try{
  function<void()> fn=[=]{for(int j=0;j<5;j++){
   mj_step(m,d);
   const int64_t ns=chrono::duration_cast<chrono::nanoseconds>(Clock::now().time_since_epoch()).count();
   if(hist->push(ns,{d->time,double(d->ncon),d->qpos[0],d->qvel[0],d->qacc[0],d->ctrl[0]})){last_ns=ns;pushes++;}
  }};
  if(mode)dispatch("hand",fn,10);else fn();
  return 0;
 }catch(...){return -1;}
}

extern "C" int phase_eh(){return phase42.load();}
extern "C" long long steps_eh(){return step42.load();}
extern "C" long long duration_eh(){return duration42.load();}
extern "C" unsigned long long key_eh(){return *fast->host;}
static unique_ptr<Speech> speech;
static VoskRecognizer* rec=nullptr;
extern "C" int init_speech(int on){
 try{
  if(rec){vosk_recognizer_free(rec);rec=nullptr;}
  if(!on){speech.reset();return 0;}
  if(!speech)speech=make_unique<Speech>("vosk-model-small-cn-0.22","command.pcm");
  const char* g=getenv("FOLLOW_WORDS");
  rec=g?static_cast<VoskRecognizer*>(vosk_recognizer_new_grm(speech->model,16000,g)):vosk_recognizer_new(speech->model,16000);return rec?0:-1;
 }catch(...){return -1;}
}
extern "C" const char* vosk_recognizer_result(VoskRecognizer*);
extern "C" int audio_eh(const char* data,int bytes,char* result){
 try{
  if(!rec||bytes<0||bytes%2)return -1;
  function<string()> fn=[=]()->string{
   if(!bytes)return vosk_recognizer_final_result(rec);
   int rc=vosk_recognizer_accept_waveform(rec,data,bytes);
   if(rc<0)return "";
   return rc?vosk_recognizer_result(rec):"{}";
  };
  auto s=mode?dispatch("vosk",fn,2000).text:fn();
  if(s.empty()||s.size()>8191)return -2;
  strcpy(result,s.c_str());return 0;
 }catch(...){return -3;}
}

extern "C" int workers42(int count){
 try{
  if(count!=3 && count!=4)return -1;
  edge::Capacity cap;cap.cpu=count;
  p->rt.configure_pool(true,cap);
  before=p->rt.snapshot();return 0;
 }catch(...){return -2;}
}

extern "C" int submit_world(int seg,int (*cb)()){
 try{dispatch(seg?"segment":"world",cb,80);return 0;}
 catch(const exception& e){cerr<<e.what()<<endl;return -1;}
}

extern "C" void duplex_config(int order,int yield){
 p->rt.set_order(order==0?edge::Order::FIFO:order==1?edge::Order::Priority:edge::Order::EDF);
 coop.store(yield);
}
