import os,json,numpy as np,csv,glob
os.chdir(os.environ['F'])
def read(p):
 with open(p) as f:return json.load(f)
def lines(p):
 with open(p) as f:return list(map(json.loads,f))
with open('chains.csv','w') as f:
 w=csv.writer(f)
 w.writerow(['run','complete','outcome','wall_s','sim_s','target_progress_mm','present_error_mm','t0_terminal_xy_error_mm','items_within_45','generated_ms','cold_or_warm_ms'])
 for p in sorted(glob.glob('82*/timing.json')):
  folder=os.path.dirname(p)
  d=read(folder+'/result.json');obs={a['label']:a['truth']['t0'] for a in d['events']}
  t=read(p)[0]
  err=np.linalg.norm(np.subtract(obs['t0_present'],obs['t0_lift'])-[0,-t[1],0])
  last=d['events'][-1]['truth']
  dist={k:np.linalg.norm(np.subtract(v[:2],[435+140*int(k[1]),(100 if k.startswith('t') else 545)*(1-2*int(k[-1]))])) for k,v in last.items()}
  row=[folder,int(sum(v[1] for v in d.get('scores',{}).values())==6),d.get('error','ok'),d['wall'],round(d['sim'],3),round(-t[1],2),round(err,2),round(dist['t0'],2),sum(v<=45 for v in dist.values()),sum(t[2]),round(t[3],3)]
  print(*row);w.writerow(row)
if os.path.exists('heldout'):
 data=lines('heldout')+lines('short')
 for key in ('base','fm','ppo','fixed','fixed28','fixed32'):
  a=[(e,sum(t)) for i,k,e,t,_ in data if k==key]
  if not a:continue
  e,t=np.array(a).T
  print(key,len(a),sum(e<15),np.round([e.mean(),np.median(e),e.max(),t.mean()],2))
