#include "fast.hpp"
#include "live_pipeline.hpp"
static unique_ptr<Pipeline> p;
static unique_ptr<Pinned> pin;
static unique_ptr<Arena> arena;
static unique_ptr<FastVision> fast;
static int mode;
static edge::Stats before;
static Answer dispatch(string lane,any arg,int ms){
 edge::Options o;o.deadline=Clock::now()+Ms(ms);
 auto r=p->rt.submit_async(lane,move(arg),o).result.get();
 if(r.status!=edge::Status::Completed)throw runtime_error(r.reason);
 return any_cast<Answer>(r.value);
}
extern "C" void start_eh(const char* path){
 p=make_unique<Pipeline>(path,"",1,8192,true);
 pin=make_unique<Pinned>(2*MiB,cudaHostAllocMapped);
 arena=make_unique<Arena>(pin->ptr,2*MiB);
 fast=make_unique<FastVision>(p->vision,*arena,p->vision.stream);
 memset(fast->canvas,0,800*540*3);
 fast->run(false);fast->capture();fast->run(true);
 p->vision.custom=[](bool){return fast->run(true);};
}
extern "C" void reset_eh(int m){
 mode=m;p->reset();p->rt.configure_pool(m!=0);before=p->rt.snapshot();
}
extern "C" void stop_eh(){
 p->rt.stop();fast.reset();arena.reset();pin.reset();p.reset();
}
extern "C" int motor(void(*cb)()){
 try{if(mode)dispatch("hand",function<void()>(cb),10);else cb();return 0;}catch(...){return -1;}
}
extern "C" int frame(const unsigned char *data){
 try{
 auto t=Clock::now();
 memcpy(fast->canvas,data,800*540*3);
 if(mode)dispatch("yolox",Request{{'o'},0},40);else fast->run(true);
 p->recent.observe(diff(Clock::now(),t));return fast->label();
 }catch(...){return -999;}
}
extern "C" void stats_eh(double*out){
 auto s=p->rt.snapshot();auto a=p->rt.pool_stats();
 int i=0;for(double x:vector<double>{double(s.completed-before.completed),double(a.granted),double(a.returned),double(a.contended),double(a.peak.cpu),double(a.peak.gpu),double(s.missed-before.missed),double(a.live.cpu)})out[i++]=x;
}
extern "C" int ask_eh(const char* prefix,const char* tail,const char* grammar,char* text,double*out){
 try{
 auto& ll=*p->lm;auto vocab=llama_model_get_vocab(ll.model);
 auto tok=[&](string s){vector<int> v(1024);int n=llama_tokenize(vocab,s.data(),s.size(),v.data(),1024,true,true);
 if(n<=0)throw runtime_error("tokens");v.resize(n);return v;};
 auto head=tok(prefix),all=tok(string(prefix)+tail);
 if(all.size()>512||head.size()>=all.size()||!equal(head.begin(),head.end(),all.begin()))return -2;
 auto chain=llama_sampler_chain_init(llama_sampler_chain_default_params());
 unique_ptr<llama_sampler,decltype(&llama_sampler_free)> owner(chain,llama_sampler_free);
 auto g=llama_sampler_init_grammar(vocab,grammar,"root");if(!g)return -3;
 llama_sampler_chain_add(chain,g);llama_sampler_chain_add(chain,llama_sampler_init_greedy());
 Request q{{mode==2?'o':mode?'r':'d',mode==1?64:mode==3?512:0},0};
 q.prompt_override=all;q.prefix=head.size();q.outputs=120;
 int blocks=0,processed=0,emitted=0;
 q.sample=[&](){emitted++;return llama_sampler_sample(chain,ll.ctx,-1);};
 q.record_block=[&](int,int n,double){blocks++;processed+=n;};
 auto a=mode?dispatch("qwen",q,5000):p->generate(q);
 if(a.text.size()>=4096)return -4;
 strcpy(text,a.text.c_str());
 out[0]=a.ttft;out[1]=all.size();out[2]=a.saved;out[3]=blocks;out[4]=processed;out[5]=a.prefill_yields;out[6]=a.decode_yields;out[7]=a.wait;out[8]=emitted;out[9]=a.small;out[10]=a.large;
 return 0;
 }catch(const exception&e){cerr<<e.what()<<endl;return -1;}
}
#include <mujoco/mujoco.h>
extern "C" int integrate(mjModel* m,mjData* d){
 try{
  function<void()> fn=[=]{for(int j=0;j<5;j++)mj_step(m,d);};
  if(mode)dispatch("hand",fn,10);else fn();
  return 0;
 }catch(...){return -1;}
}
