"""Strict mode. Occluded and estimated points are for planning only."""
from robust import Robust
import time,json,sys
from pathlib import Path
def gate(g):
 ids=set()
 for n in g['nodes']:
  if n.get('source')=='estimate':
   n['last_m']=n['base_m'];n['base_m']=None;ids.add(n['id'])
   n['require_recheck']=True
 g['edges']=[e for e in g['edges'] if e[0] not in ids and e[2] not in ids]
 return g
class Conservative(Robust):
 def step(self,*a,**kw):
  t=time.perf_counter()
  g=gate(super().step(*a,**kw));g['ms'][-1]=(time.perf_counter()-t)*1000
  return g
if __name__=='__main__':
 for f in Path(__file__).parent.glob('*[0-9]_memory.json'):
  rows=json.loads(f.read_text())
  out=[gate(g) for g in rows]
  f.with_name(f.name.replace('memory','safe')).write_text(json.dumps(out))
