from reviewer import *
from dualloop.brain import Brain
C=Path(os.environ['C'])
b=Brain()
try:
 for name in ['drop-306','miss-306']:
  x=json.loads((C/name/'result.json').read_text())
  for e in x['evaluations']:
   if e['node']=='p00' and e['status'] in ('SUCCESS','FAILED'):
    print(name,e['stage'],e['difference']['first_deviation'],diagnose(b,e),flush=True)
finally:b.close()
