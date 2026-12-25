from pathlib import Path
d=Path(__file__).resolve().parent
src=d.parent/'ab43'
def patch(name,pairs):
 s=(src/name).read_text()
 for a,b in pairs:
  assert s.count(a)==1,a
  s=s.replace(a,b)
 (d/name).write_text(s)
patch('managed.py',[('libeh43.so','libeh44.so')])
patch('managed.cpp',[
 ('extern "C" int ask41(', '#include "greedy44.hpp"\nextern "C" int ask41('),
 ('int blocks=0,processed=0,emitted=0;', '''int blocks=0,processed=0,emitted=0;
 const int mask=variant44.load();
 q.state_only=(mask&2)!=0;
 counters44[6]=ll.vocab;'''),
 ('auto token=llama_sampler_sample(chain,ll.ctx,-1);','auto token=sample44(ll,chain,g,mask);'),
 ('q.record_block=[&](int,int n,double){trace','q.record_block=[&](int,int n,double dt){counters44[7]++;counters44[8]+=int64_t(dt*1e6);trace')
])

