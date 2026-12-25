#include "fast.hpp"
#include "pipeline.hpp"
#include "window.hpp"
#include "unified.hpp"
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
#include <mutex>

// One shared ring. No frame may be overwritten until YOLOX has finished.
constexpr int bytes=800*540*3, slots=16;
double now(){return chrono::duration<double>(Clock::now().time_since_epoch()).count();}
double at(Time t){return chrono::duration<double>(t.time_since_epoch()).count();}
struct Frame {int seq; double due,captured,ready;};
int main(int argc,char**argv){
  check(argc==4,"model, frame ring, out");
  int fd=open(argv[2],O_RDWR);
  check(fd>=0 && lseek(fd,0,SEEK_END)==bytes*slots,"frame ring");
  auto base=(unsigned char*)mmap(nullptr,bytes*slots,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
  check(base!=MAP_FAILED,"ring mmap");
  Pipeline p(argv[1],"",1,9216,true);
  Pinned src(bytes,cudaHostAllocMapped);
  Arena pool(src.ptr,bytes);
  FastVision fast(p.vision,pool,p.vision.stream);
  fast.coalesced=true;
  memset(fast.canvas,0,bytes);
  fast.run(false);fast.capture();fast.run(true);
  auto& ll=*p.lm;
  auto encode=[&](const string& s){
    vector<int> ids(4096);
    int n=llama_tokenize(llama_model_get_vocab(ll.model),s.data(),s.size(),ids.data(),ids.size(),false,true);
    check(n>0,"tokenize");ids.resize(n);return ids;
  };
  auto A=encode("A"), B=encode("B");
  check(A.size()==1 && B.size()==1,"options");
  vector<vector<int>> prompts;
  auto prompt=[&](const string& text){
    auto tail=encode("<|im_start|>user\n按指令选动作。A 左侧或放下，B 右侧或保持。只先输出一个字母，再说明理由。指令："+text+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n");
    check(tail.size()<=96,"instruction length");
    auto v=ll.prompt;
    copy(tail.begin(),tail.end(),v.end()-tail.size());
    return v;
  };
  for(string text:{"从左侧开始检查。","更改最终放置点，改放到右侧。","物块已到达放置区，请放下并松开。"}){
    prompts.push_back(prompt(text));
  }
  // Warm every execution shape outside measurement.
  for(int n:{512,64,0}){
    p.reset();ll.prompt=prompts[0];
    Request req{{n==512?'g':'o',n},0};req.outputs=2;
    p.generate(req);if(n==0)p.generate(req);
  }
  p.reset();
  ofstream v(string(argv[3])+"/frames.csv"),q(string(argv[3])+"/language.csv"),u(string(argv[3])+"/voice.csv");
  v<<"trial,seq,due,captured,ready,start,end,label,score\n"<<fixed<<setprecision(7);
  q<<"trial,index,sent,start,first,end,choice,margin,saved,small,large,pf_yield,decode_yield,wait_ms,tokens\n"<<fixed<<setprecision(7);
  u<<"trial,index,sent,start,end,text\n"<<fixed<<setprecision(7);
  char mode='-';string cmd,trial;
  vector<edge::Ticket> vs,qs,us;edge::Ticket prime;
  ofstream leads(string(argv[3])+"/prime.csv");leads<<"trial,start,end,small,large\n"<<fixed<<setprecision(7);
  vector<Frame> meta;
  array<int,300> labels{};
  array<double,3> sent{},first{},margin{};
  array<char,3> choices{};
  atomic<int> done{0};
  vector<int> calendar;
  unique_ptr<Window> window;
  ofstream log;
  ofstream profile;
  using SelectHead=unsigned(*)(int);
  auto select_head=reinterpret_cast<SelectHead>(dlsym(RTLD_DEFAULT,"edge_ab_select"));
  TrialPolicy policy{'-'};
  unique_ptr<MappedRing> mapped;
  mutex output;
  int copies=0;
  ofstream audit(string(argv[3])+"/runtime.csv");
  audit<<"trial,granted,returned,contended,cpu,gpu,scratch,copied_bytes,direct_frames,adaptive\n";
  auto reduced=[&]{return policy.pair_head();};
  auto stop_early=[&]{return policy.early();};
  auto optimized=[&]{return policy.suite()||mode=='I'||mode=='J'||reduced()||stop_early();};
  unsigned initial_calls=0;
  ofstream head_log(string(argv[3])+"/heads.csv");
  head_log<<"trial,projected_pairs,decision_only\n";
  auto instrument=[&](Request& r,int query){
    if(mode!='E' && !optimized())return;
    r.state_only=optimized();
    if(!profile.is_open()){
      profile.open(string(argv[3])+"/prefill_steps.csv");
      profile<<"trial,query,pos,n,ms,state_only\n"<<fixed<<setprecision(6);
    }
    if(mode=='J' && query>=0)r.choose_block=[](int,int){return 96;};
    if(policy.suite() && !r.choose_block)r.choose_block=[](int,int){return 32;};
    auto previous=r.record_block;
    r.record_block=[&,query,previous](int pos,int n,double dt){
      if(previous) previous(pos,n,dt);
      profile<<trial<<','<<query<<','<<pos<<','<<n<<','<<dt<<','<<(optimized()&&(query<0||pos+n<512))<<'\n';
    };
  };
  auto special=[&]{return policy.calendar();};
  p.vision.custom=[&](bool){
    int seq=done.load();
    int slot=seq%(policy.suite()?MappedRing::count:slots);
    auto& view=policy.integrated()?*mapped->views.at(slot):fast;
    if(!policy.integrated()){
      memcpy(view.canvas,base+slot*bytes*(policy.suite()?2:1),bytes);
      ++copies;
    }
    auto score=view.run(true);labels.at(seq)=view.label();
    if(policy.suite()){
      lock_guard<mutex> guard(output);
      cout<<"ack "<<seq<<endl;
    }
    if(window)window->completed++;
    done++;return score;
  };
  cout<<"READY"<<endl;
  while(cin>>cmd){
    if(cmd=="probe"){
      // Standalone intent check. Never enqueue camera, motion or voice work.
      check(mode=='-' && !mapped && select_head && A[0]==32 && B[0]==33 && ll.vocab==248320,"probe prerequisites");
      string text;
      int pair;
      cin>>pair>>text;
      check(pair==0 || pair==1,"probe mode");
      unsigned before=select_head(pair);
      Request req{{'o'},0};
      req.prompt_override=prompt(text);
      req.choices={A[0],B[0]};
      req.decision_only=true;
      req.state_only=true;
      req.choose_block=[](int,int){return 32;};
      int selected=-1;
      double score=0;
      req.decision=[&](int token,double m){selected=token;score=m;};
      auto result=p.generate(req);
      check(selected>=0 && select_head(-1)-before==unsigned(pair),"probe graph");
      cout<<"probe "<<char(selected==A[0]?'A':'B')<<" "<<score<<" "<<result.saved<<endl;
    }else if(cmd=="map"){
      check(!mapped && vs.empty(),"mapping order");
      mapped=make_unique<MappedRing>(p.vision,base,2*bytes);
      cout<<"mapped "<<mapped->count<<endl;
    }else if(cmd=="prompt"){
      int i;string text;cin>>i>>text;
      prompts.at(i)=prompt(text);
    }else if(cmd=="begin"){
      cin>>trial>>mode;done=0;copies=0;policy={mode};
      check(!policy.suite()||mapped,"no shared ring");
      p.reset();p.rt.configure_pool(policy.pooled());
      vs.clear();qs.clear();us.clear();meta.clear();
      window.reset();
      // All language jobs have drained at a trial boundary. The first
      // prefix batches are state-only in the integrated profiles.
      if(reduced())check(select_head && A[0]==32 && B[0]==33 && ll.vocab==248320,"unsupported action head");
      if(select_head)initial_calls=select_head(int(reduced()));
    }else if(cmd=="calendar"){
      check(special() && vs.empty(),"calendar order");
      double t;cin>>t;
      calendar.resize(300);
      for(auto& ms:calendar)cin>>ms;
      check(is_sorted(calendar.begin(),calendar.end()),"calendar");
      auto origin=Time(chrono::duration_cast<Clock::duration>(chrono::duration<double>(t)));
      window=make_unique<Window>(mode=='K'?'A':mode=='L'?'D':policy.integrated()?'W':mode,origin,calendar);
      if(!log.is_open()){
        log.open(string(argv[3])+"/chunks.csv");
        log<<"trial,pos,n,start,wall,slack,pred,planned_wait\n"<<fixed<<setprecision(5);
      }
    }else if(cmd=="frame"){
      Frame f;cin>>f.seq>>f.due>>f.captured>>f.ready;
      check(f.seq==int(vs.size()) && f.seq-done<slots,"ring overrun");
      meta.push_back(f);
      edge::Options o;
      o.deadline=Time(chrono::duration_cast<Clock::duration>(chrono::duration<double>(f.due+.040)));
      vs.push_back(p.rt.submit_async("yolox",Request{{'o'},f.seq},o));
    }else if(cmd=="prime"){
      check((mode=='E'||optimized()||window) && qs.empty(),"prefetch order");
      Request req{{'o'},0};req.prime=true;
      req.prompt_override=prompts[0];
      fill(req.prompt_override.begin()+416,req.prompt_override.end(),0);
      if(window){
        req.choose_block=[&](int pos,int end){return getenv("FIX32")?min(32,end-pos):window->choose(pos,end,true);};
        req.record_block=[&](int pos,int n,double dt){
          auto& w=*window;
          log<<trial<<','<<pos<<','<<n<<','<<w.elapsed()-dt<<','<<dt<<','<<w.slack<<','<<w.pred<<','<<w.pause<<'\n';
          w.learn(n,dt);
        };
      }
      instrument(req,-1);
      prime=p.rt.submit_async("qwen",req);
    }else if(cmd=="ask"){
      int i;double t;cin>>i>>t;
      check(i==int(qs.size()) && i<3,"order");

      sent[i]=t;
      Request req{{mode=='A'?'g':'o',mode=='A'?512:mode=='B'?32:0},0};
      req.choices={A[0],B[0]};req.outputs=32;req.prompt_override=prompts[i];
      req.decision=[&,i](int token,double m){
        choices[i]=token==A[0]?'A':'B';margin[i]=m;first[i]=now();
        lock_guard<mutex> guard(output);
        cout<<"choice "<<i<<" "<<choices[i]<<endl;
      };
      req.decision_only=stop_early();
      instrument(req,i);
      qs.push_back(p.rt.submit_async("qwen",req));
      us.push_back(p.rt.submit_async("vosk"));
    }else if(cmd=="end"){
      check(vs.size()==300 && qs.size()==3,"workload");
      auto ok=[](auto& ticket){
        auto x=ticket.result.get();
        if(x.status!=edge::Status::Completed)cerr<<x.reason<<endl;check(x.status==edge::Status::Completed,"inference failed");
        return x;
      };
      for(int i=0;i<300;i++){
        auto x=ok(vs[i]);auto f=meta[i];
        v<<trial<<','<<i<<','<<f.due<<','<<f.captured<<','<<f.ready<<','<<at(x.started)<<','<<at(x.ended)<<','<<labels[i]<<','<<any_cast<Answer>(x.value).check_sum<<'\n';
      }
      for(int i=0;i<3;i++){
        auto x=ok(qs[i]);auto a=any_cast<Answer>(x.value);
        q<<trial<<','<<i<<','<<sent[i]<<','<<at(x.started)<<','<<first[i]<<','<<at(x.ended)<<','<<choices[i]<<','<<margin[i]<<','<<a.saved<<','<<a.small<<','<<a.large<<','<<a.prefill_yields<<','<<a.decode_yields<<','<<a.wait<<','<<a.text<<'\n';
        x=ok(us[i]);auto text=any_cast<Answer>(x.value).text;
        check(!text.empty(),"speech output");
        u<<trial<<','<<i<<','<<sent[i]<<','<<at(x.started)<<','<<at(x.ended)<<','<<text<<'\n';
      }
      if(mode=='E'||optimized()||window){
        auto x=ok(prime);auto a=any_cast<Answer>(x.value);
        leads<<trial<<','<<at(x.started)<<','<<at(x.ended)<<','<<a.small<<','<<a.large<<endl;
      }
      auto stats=p.rt.pool_stats();
      size_t freeB,totalB;cu(cudaMemGetInfo(&freeB,&totalB));cerr<<"CUDA_BYTES "<<trial<<" "<<freeB<<" "<<totalB<<endl;
      check(stats.granted==stats.returned && stats.granted==(!policy.pooled()?0:306+(mode=='E'||optimized()||window)) && done==300,"leases");
      audit<<trial<<','<<stats.granted<<','<<stats.returned<<','<<stats.contended<<','
           <<stats.peak.cpu<<','<<stats.peak.gpu<<','<<stats.peak.bytes<<','
           <<copies*1LL*bytes<<','<<done-copies<<','<<bool(window)<<endl;
      unsigned calls=select_head?select_head(-1)-initial_calls:0;
      check(calls==(reduced()?3u:0u),"wrong graph for action head");
      head_log<<trial<<','<<calls<<','<<int(stop_early())<<endl;
      if(window)log.flush();
      if(profile.is_open())profile.flush();
      q.flush();v.flush();u.flush();
      cout<<"end "<<stats.granted<<endl;
    }else check(false,"bad command");
  }
  p.vision.custom={};mapped.reset();munmap(base,bytes*slots);close(fd);
}
