import os,glob,json,numpy as np,csv
root=os.environ['G']
with open(root+'/results.csv','w') as f:
 w=csv.writer(f);w.writerow(['case','complete','error','presentY','presentZ','landing_error','count45','sim','wall'])
 for path in sorted(glob.glob(root+'/*/result.json')+glob.glob(os.environ['F']+'/820?ppo/result.json')):
  d=json.load(open(path));p={a['label']:a['truth']['t0'] for a in d['events']}.get('t0_present',[0,0,0])
  last=d['events'][-1]['truth']
  dist={k:np.linalg.norm(np.subtract(v[:2],[435+140*int(k[1]),(100 if k.startswith('t') else 545)*(1-2*int(k[-1]))])) for k,v in last.items()}
  row=[path.split('/')[-2],int(sum(v[1] for v in d.get('scores',{}).values())==6),d.get('error','ok'),*p[1:],round(dist['t0'],1),sum(v<=45 for v in dist.values()),round(d['sim'],3),d['wall']]
  w.writerow(row);print(*row)
