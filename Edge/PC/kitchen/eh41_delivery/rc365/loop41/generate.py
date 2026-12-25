from pathlib import Path
d=Path(__file__).resolve().parent
b=d.parent
def patch(name,*pairs):
 s=(b/name).read_text()
 for a,c in pairs:
  assert a in s,a
  s=s.replace(a,c)
 (d/name).write_text(s)
patch('managed.py',('libeh_managed.so','libeh41.so'))
patch('managed_pipe.hpp',
 ('function<int()> sample;', 'function<int()> sample; function<bool(int,int)> halt;'),
 ('auto t_lookup = Clock::now();','auto t_lookup = Clock::now();'),
 ('    while (pos < length) {','    while (pos < length) {\n      if(req.halt && req.halt(1,a.saved))return a;'),
 ('int id=req.sample();','if(req.halt && req.halt(2,a.saved))return a;\n        int id=req.sample();'),
 ('        ll.step(&id,1);','        if(req.halt && req.halt(3,a.saved))return a;\n        ll.step(&id,1);'))
patch('managed.cpp',
 ('"../sensors/history.hpp"','"../../sensors/history.hpp"'),
 ('extern "C" int ask_eh(','''using Flag=std::atomic<bool>;
extern "C" Flag* create41(){return new Flag(false);}
extern "C" void cancel41(Flag* f){f->store(true);}
extern "C" void destroy41(Flag* f){delete f;}
static int64_t tick41(){return chrono::duration_cast<chrono::nanoseconds>(Clock::now().time_since_epoch()).count();}
extern "C" int ask41(Flag* stop,int64_t* trace,'''),
 (' q.sample=[&](){emitted++;return llama_sampler_sample(chain,ll.ctx,-1);};',''' q.halt=[&](int phase,int saved){
   trace[5]=saved;
   if(!stop->load())return false;
   trace[0]=tick41();trace[1]=phase;return true;
 };
 q.sample=[&](){emitted++;auto token=llama_sampler_sample(chain,ll.ctx,-1);
 if(!trace[2])trace[2]=tick41();return token;};'''),
 ('blocks++;processed+=n;', 'trace[8+blocks]=n;blocks++;processed+=n;'),
 (' if(a.text.size()>=4096)', ' trace[3]=tick41();trace[4]=blocks;trace[6]=emitted;trace[7]=all.size();if(trace[0])return 41;\n if(a.text.size()>=4096)'))
s=(b/'belt_local.py').read_text()
s=s[:s.index('def trial(')].replace("sys.argv[1] if len(sys.argv)>1 else '/dev/shm/ehrua'","'rc365/belt_ref'")
(d/'scene.py').write_text(s)
