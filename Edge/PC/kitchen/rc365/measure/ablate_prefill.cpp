#include "fast.hpp"
#include "pipeline.hpp"

// Fixed camera replay. The producer never skips a release, even under backlog.
constexpr int ticks=150, period=33, q_at=150;
constexpr int frame_size=640*640;
double seconds(Time t){return chrono::duration<double>(t.time_since_epoch()).count();}

struct Traffic {
  static constexpr size_t bytes=32*MiB;
  unsigned char *a,*b;
  cudaStream_t s;
  Traffic(){
    cu(cudaStreamCreateWithFlags(&s,cudaStreamNonBlocking));
    cu(cudaMalloc(&a,bytes)); cu(cudaMalloc(&b,bytes));
    vector<unsigned char> data(bytes);
    unsigned x=41;
    for(auto& v:data){ x=x*1664525u+1013904223u; v=x>>24; }
    cu(cudaMemcpy(a,data.data(),bytes,cudaMemcpyHostToDevice));
    cu(cudaMemset(b,0,bytes));cu(cudaDeviceSynchronize());
  }
  void run(Time zero){
    for(int i=0;i<990;i++){
      this_thread::sleep_until(zero+Ms(i*5));
      cu(cudaMemcpyAsync(b,a,bytes,cudaMemcpyDeviceToDevice,s));
      cu(cudaStreamSynchronize(s));
    }
  }
  ~Traffic(){cu(cudaFree(a));cu(cudaFree(b));cu(cudaStreamDestroy(s));}
};

int main(int argc,char**argv){
  check(argc==3,"MODEL OUTDIR");
  string dir=argv[2];
  ofstream f(dir+"/prefill.csv"),v(dir+"/visual.csv");
  f<<"trial,rep,pressure,block,start,end,ttft,done,small,large,pf_yields,decode_yields,wait_ms,copies_ms,tokens\n";
  v<<"trial,index,at,wait_ms,service_ms,latency_ms,label\n";
  f<<fixed<<setprecision(6); v<<fixed<<setprecision(5);
  Pipeline p(argv[1],"",1,8192,true);
  Pinned src(3*frame_size,cudaHostAllocMapped);
  Arena pool(src.ptr,3*frame_size);
  FastVision fast(p.vision,pool);
  vector<float> in(3*frame_size);
  cu(cudaMemcpy(in.data(),p.vision.input,in.size()*4,cudaMemcpyDeviceToHost));
  for(int i=0;i<frame_size;i++)for(int c=0;c<3;c++)
    fast.canvas[3*i+c]=static_cast<unsigned char>(in[i+c*frame_size]);
  fast.run(false);fast.capture(); fast.run(true);
  int expected=fast.label();
  Traffic mem;
  p.rt.configure_pool(true);
  for(int n:{512,32,64}){p.reset();p.generate({{'o',n},0});}
  // Balanced order across four repeats with two mixed pressure conditions.
  const int plan[4][4]={{512,32,-1,64},{32,64,512,-1},{64,-1,32,512},{-1,512,64,32}};
  int trial=0;
  for(int rep=0;rep<4;rep++)for(int j=0;j<4;j++)for(int half=0;half<2;half++){
    int block=plan[rep][j], stress=half^((rep+j)&1);
    ++trial;
    p.reset();
    int idx=0;
    auto start=Clock::now()+Ms(60);
    p.vision.custom=[&](bool){
      double score=fast.run(true);
      check(fast.label()==expected,"vision disagreement");
      p.recent.observe(diff(Clock::now(),start)-period*idx++);
      return score;
    };
    double copies=0;
    thread traffic([&]{
      if(stress){mem.run(start); copies=diff(Clock::now(),start);}
    });
    edge::Options o;
    o.release=start+Ms(q_at); o.deadline=start+Ms(ticks*period);
    auto q=p.rt.submit_async("qwen",Request{{'o',block},0},o);
    vector<edge::Ticket> tickets;
    for(int i=0;i<ticks;i++){
      o.release=start+Ms(i*period);
      o.deadline=o.release+Ms(period);
      this_thread::sleep_until(o.release);
      tickets.push_back(p.rt.submit_async("yolox",Request{{'o'},0},o));
    }
    for(int i=0;i<ticks;i++){
      auto x=tickets[i].result.get();
      check(x.status==edge::Status::Completed,"vision");
      auto at=start+Ms(i*period);
      v<<trial<<','<<i<<','<<i*period<<','<<diff(x.started,at)<<','<<diff(x.ended,x.started)
       <<','<<diff(x.ended,at)<<','<<expected<<'\n';
    }
    traffic.join();
    auto x=q.result.get();
    check(x.status==edge::Status::Completed,"qwen");
    auto ans=any_cast<Answer>(x.value);
    auto stats=p.rt.pool_stats();
    check(stats.granted==stats.returned && idx==ticks && !ans.saved,"missing samples");
    check((block==512 && !ans.small && !ans.large) ||
          (block!=512 && ans.small*32+ans.large*64==512),"prefill sizes");
    f<<trial<<','<<rep<<','<<stress<<','<<block<<','<<seconds(start)<<','<<seconds(Clock::now())<<','
     <<diff(x.started,start+Ms(q_at))+ans.ttft<<','<<diff(x.ended,start+Ms(q_at))<<','
     <<ans.small<<','<<ans.large<<','<<ans.prefill_yields<<','<<ans.decode_yields<<','
     <<ans.wait<<','<<copies<<','<<ans.text<<endl;
    v.flush();
    cout<<trial<<" / 32  block="<<block<<" traffic="<<stress<<" ttft="<<ans.ttft<<endl;
    p.vision.custom={};
  }
}
