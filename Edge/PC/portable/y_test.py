from oblique import *
from concurrent.futures import ProcessPoolExecutor
def test(i):
 b,o=setup(2)
 try:
  with open('results/yellow%d.jsonl'%i,'w') as f:
   for v in json.load(open('results/yellow.json'))[i::6]:
    r=attempt(b,o,v,carry=False)
    print(json.dumps([v,r['reason'],r['audit_ok'],r['delta']]),file=f,flush=True)
 finally:b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(6) as p:list(p.map(test,range(6)))

