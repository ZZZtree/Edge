"""Run under v23/env.sh, keeping ch45 intact. Set EDGE_BRAIN_LORA at process startup."""
import os,sys,json
from pathlib import Path
d=Path(__file__).resolve().parent
sys.path[:0]=[str(Path.cwd()/'rc365/brain9_v1'),str(d.parents[1])]
import loop
assert Path(loop.__file__).parent.name=='brain9_v1'
name='sft' if os.getenv('EDGE_BRAIN_LORA') else 'base'
os.environ['REQUEST_LOG']=str(d/('hybrid_'+name+'.jsonl'))
from edgeharness import backend as e
try:
 assert '/brain9_v1/' in e.x.lib._name
 req=list(map(json.loads,open(d/'hybrid_input.jsonl')))
 for j,r in enumerate([req[0]]+req):
  intent=r['mode']=='intent'
  grammar='root ::= [停观提搬拒]' if intent else 'root ::= [近降握捏升右持停观缺]{1,8}'
  e.ask(17 if intent else 16,j,r['system'],r['user'],grammar,None)
finally:
 e.f.close()
 e.s.close()
 e.x.close()

