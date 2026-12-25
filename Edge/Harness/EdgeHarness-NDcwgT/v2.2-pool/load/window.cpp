#include "fast.hpp"
#include "window_prompt.hpp"
#include <filesystem>
#include <map>
#include <mutex>
#include "window.hpp"

int main(int argc,char**argv){
  check(argc==5,"model, dir, repetitions, policy letters");
  string dir=argv[2], policies=argv[4];
  int repeats=stoi(argv[3]);
  Pipeline p(argv[1],"",1,8192,true);
  p.rt.configure_pool(true);
  WindowPrompt prompt(p);
  Pinned src(800*540*3,cudaHostAllocMapped);
  Arena pool(src.ptr,800*540*3);
  FastVision fast(p.vision,pool,p.vision.stream);
  fast.coalesced=true;
  ifstream frame(dir+"/overview.rgb",ios::binary);
  check(bool(frame.read((char*)fast.canvas,800*540*3)),"image");
  fast.run(false); fast.capture();fast.run(true);
  int expected=fast.label();
  ofstream v(dir+"/vision.csv"),l(dir+"/requests.csv"),b(dir+"/chunks.csv");
  v<<"trial,index,due,start,end,label,score\n"<<fixed<<setprecision(5);
  l<<"trial,mode,scene,rep,pstart,pend,ask,first,finish,choice,margin,saved,tokens\n"<<fixed<<setprecision(5);
  b<<"trial,phase,pos,n,start,wall,slack,pred,planned_wait\n"<<fixed<<setprecision(5);
  for(int n:{32,64,96,128,192,256,416}){
    p.reset();
    auto r=prompt.get(true);
    r.choose_block=[=](int,int){return n;};
    p.generate(r);r=prompt.get(false);r.outputs=2;
    r.choose_block=[=](int,int){return n;};
    p.generate(r);
  }
  cout<<"warm"<<endl;
  int trial=0;
  for(int rep=0;rep<repeats;rep++)for(int half=0;half<2;half++){
    int scene=half^(rep%2);
    for(int j=0;j<int(policies.size());j++){
      char mode=policies[(rep+(half?int(policies.size())-1-j:j))%policies.size()];
      ++trial;p.reset();p.rt.configure_pool(true);
      vector<int> frames;
      for(int i=0;i<60;i++) frames.push_back(!scene||i>=40?i*40:i<16?i*25:1000+(i-16)*25);
      auto base=Clock::now()+Ms(50);
      Window w(mode,base,frames);
      p.vision.custom=[&](bool){
        double score=fast.run(true);
        check(fast.label()==expected && isfinite(score),"detection");
        w.completed++;return score;
      };
      auto prefix=prompt.get(true),q=prompt.get(false);
      auto attach=[&](Request& r,bool prime){
        r.choose_block=[&,prime](int pos,int end){return w.choose(pos,end,prime);};
        r.record_block=[&,prime](int pos,int n,double dt){
          double now=diff(Clock::now(),base);
          b<<trial<<','<<prime<<','<<pos<<','<<n<<','<<now-dt<<','<<dt<<','<<w.slack<<','<<w.pred<<','<<w.pause<<'\n';
          w.learn(n,dt);
        };
      };
      attach(prefix,true);attach(q,false);
      double first=-1,margin=0;char choice='?';
      q.decision=[&](int tok,double m){first=diff(Clock::now(),base);margin=m;choice=tok==prompt.choices[0]?'A':'B';};
      edge::Options op;
      op.release=base+Ms(80);op.deadline=base+Ms(1600);
      auto pre=p.rt.submit_async("qwen",prefix,op);
      op.release=base+Ms(1600);op.deadline=base+Ms(3500);
      auto ans=p.rt.submit_async("qwen",q,op);
      vector<edge::Ticket> vs;
      for(int ms:frames){
        op.release=base+Ms(ms);op.deadline=op.release+Ms(40);
        this_thread::sleep_until(op.release);
        vs.push_back(p.rt.submit_async("yolox",Request{{'o'},0},op));
      }
      auto ok=[](edge::Ticket& t){auto x=t.result.get();check(x.status==edge::Status::Completed,"failed inference");return x;};
      double worst=0;int late=0;
      for(int i=0;i<int(frames.size());i++){
        auto x=ok(vs[i]);double latency=diff(x.ended,base)-frames[i];
        worst=max(worst,latency);late+=latency>40;
        v<<trial<<','<<i<<','<<frames[i]<<','<<diff(x.started,base)<<','<<diff(x.ended,base)<<','<<expected<<','<<any_cast<Answer>(x.value).check_sum<<'\n';
      }
      auto x=ok(pre),y=ok(ans);
      auto a=any_cast<Answer>(y.value);auto stats=p.rt.pool_stats();
      check(stats.granted==62 && stats.returned==62 && w.completed==60 && a.saved==416,"work mismatch");
      l<<trial<<','<<mode<<','<<scene<<','<<rep<<','<<diff(x.started,base)<<','<<diff(x.ended,base)<<",1600,"<<first<<','<<diff(y.ended,base)<<','<<choice<<','<<margin<<','<<a.saved<<','<<a.text<<endl;
      v.flush();b.flush();
      cout<<trial<<" "<<mode<<" s="<<scene<<" prefix="<<int(diff(x.ended,base))<<" ttft="<<int(first-1600)<<" max="<<worst<<" late="<<late<<" "<<choice<<endl;
      p.vision.custom={};
    }
  }
}
