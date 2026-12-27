import os,glob,json,numpy as np,csv
os.chdir(os.environ['L'])
files=sorted(glob.glob('82*/result.json'))
assert len(files)==12
with open('audit.csv','w') as f:
 w=csv.writer(f);w.writerow(['run','full','wall_s','terminal_within45','t0_xy_mm','reason'])
 for path in files:
  d=json.load(open(path));p=d['events'][-1]['truth']
  e={k:np.linalg.norm(np.subtract(v[:2],[435+140*int(k[1]),(100 if k.startswith('t') else 545)*(1-2*int(k[-1]))])) for k,v in p.items()}
  rec=[path.split('/')[0],int(sum(s[1] for s in d.get('scores',{}).values())==6),d['wall'],sum(v<=45 for v in e.values()),round(e['t0'],1),d.get('error','')]
  w.writerow(rec);print(*rec)
