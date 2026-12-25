from pathlib import Path
s=Path('load/pipeline.hpp').read_text()
def edit(a,b):
 global s
 assert a in s,a
 s=s.replace(a,b)
edit('struct Request {','struct Request {')
edit('int outputs = 64;', 'int outputs = 64; int prefix=0; function<int()> sample;')
edit('check(tokens.size()==512 && req.outputs>=1 && req.outputs<=64','int length=tokens.size(); check(length>1 && length<=512 && req.outputs>=1 && req.outputs<=120 && req.prefix<length && req.id==0 && prefixes==1')
s=s[:s.index('    // Every request')]+s[s.index('    auto f = req.flags;'):]
edit('constexpr int boundary = 384;', 'int boundary=req.prefix;')
edit('constexpr int fork_at = 416;', 'int fork_at=req.prefix;')
for v in ['pos < 512','pos + n < 512','pos+n<512','fork_at:512','boundary : 512']:edit(v,v.replace('512','length'))
edit('    int token = req.decision ?', '''    if(req.sample){
      vector<int> ids;
      for(int n=0;n<req.outputs;n++){
        int id=req.sample();
        if(!n)a.ttft=diff(Clock::now(),begin);
        if(llama_vocab_is_eog(llama_model_get_vocab(ll.model),id))break;
        ids.push_back(id);
        guard();
        ll.step(&id,1);
      }
      a.text=ll.decode_text(ids);
      return a;
    }
    int token = req.decision ?''')
Path('rc365/live_pipeline.hpp').write_text(s)
# Give the single-owner MuJoCo data a stable worker in the three-worker pool.
r=Path('load/runtime.hpp').read_text()
anchor='if (j->opt.release > now) {'
assert r.count(anchor)==1
r=r.replace(anchor,'''if (pooled && pool.workers()==3 && ((j->spec.lane=="motor") != (index==2))) continue;
        '''+anchor)
Path('rc365/live_runtime.hpp').write_text(r)
edit('#include "runtime.hpp"','#include "live_runtime.hpp"')
Path('rc365/live_pipeline.hpp').write_text(s)
