import numpy as np,os,json,csv
from infer7 import forward
os.chdir(os.environ['F'])
def lines(p):return list(map(json.loads,open(p)))
assert len(lines('rollouts.jsonl'))==180
cases=list(csv.DictReader(open('chains.csv')))
data=lines('heldout')+lines('short')
assert len(data)==72 and len({(a,b) for a,b,*_ in data})==72
with open('transfer.csv','w') as f:
 w=csv.writer(f);w.writerow(['scene','policy','drift_mm','under_15mm','motion_ms'])
 for i,k,e,d,_ in data:w.writerow([i,k,e,int(e<15),sum(d)])
a=[]
for i,k,e,d,_ in data:
 if k=='fm':
  x,y=np.load(f's{i}.npz')['cond']
  a.append(int(forward('actor',np.array([(x-435)/10,(y-100)/10,(np.mean(d)-50)/20])).argmax()))
print('actor categories',a)
for mode in ['base','fm','ppo','fixed32']:
 sub=[r for r in cases if r['run'].endswith(mode)]
 print(mode,len(sub),sum(int(r['complete']) for r in sub),sum(int(r['items_within_45']) for r in sub))
assert len(cases)==16
