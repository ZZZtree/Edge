import sys,csv,json,numpy as np,re
from pathlib import Path
base=Path(__file__).parent
def read(p):return list(csv.DictReader(p.open(encoding='utf8')))
def calc(d):
 steps=json.loads((d/'steps.json').read_text(encoding='utf8'))
 raw=[json.loads(x) for x in d.with_suffix('.jsonl').read_text().splitlines()]
 for s in steps:
  t=s['trial']
  def batch(k):return [r for r in read(d/(k+'.csv')) if r['trial']==t]
  f,l,v,u=batch('frames'),batch('language'),batch('voice'),batch('runtime')
  assert len(f)==300 and len(l)==len(v)==3 and len(u)==1
  assert u[0]['granted']==u[0]['returned']=='307'
  if d.name in ('cycle3','copy3','cycle2','paced1','warm1','copy1','cycle1') and t in ('0-G','1-G') and s['command']=='从下到上茶叶、咖啡、麦片':
   assert np.array_equal(np.load(d/(t+'.npy')),np.load(base/'paced1'/(t+'.npy')))
  def span(rows,b,a):return np.array([1000*(float(r[b])-float(r[a])) for r in rows])
  seq=np.loadtxt(d/(t+'.timing'))*1000
  latency=span(f,'end','due')
  samples=[x for x in raw if 0<=x['time']-s['start']<12 and 'sim' in x and 'worker' in x]
  pct=lambda a:np.percentile(a,99)
  vals=dict(run=d.name,trial=t,ok=s['ok'],item=s['item'],src=s['src'],dst=s['dst'],height_mm=s['layer_mm'],offset_mm=s['error_mm'],drift_mm=s['drift_mm'],stable=s['stable_ticks'],planning_ms=s['plan_ms'],ctrl99=pct(np.diff(seq)),max_gap=max(np.diff(seq)),max_at=np.argmax(np.diff(seq))+1,late99=pct(seq-np.arange(2400)*5),late5=sum(seq-np.arange(2400)*5>5),first_frame=latency[0],first_render=span(f,'ready','captured')[0],vision99=pct(latency),miss40=sum(latency>40),decision_ms=np.mean(span(l,'first','sent')),voice_ms=np.mean(span(v,'end','sent')),gpu_pct=np.mean([int(re.search(r'GR3D_FREQ (\d+)',x['soc'])[1]) for x in samples]),ram_max=max(int(re.search(r'RAM (\d+)',x['soc'])[1]) for x in samples))
  p=d/(t+'.load')
  if p.exists():
   system,sync,sensor,*cams=csv.reader(p.open())
   assert int(sync[2])+int(sync[3])==2880 and abs(int(sync[1])/1e9-s['start'])<1e-6
   assert len(cams)==4 and int(sensor[2])==1584000 and all(int(r[2])==2160 for r in cams)
   vals.update(cores=float(system[3]),unmatched=int(sync[3]),sensor99=float(sensor[9]),sensor_max=float(sensor[11]),missing=sum(int(r[2])-int(r[1]) for r in [sensor]+cams),invalid=sum(sum(map(int,r[3:6])) for r in [sensor]+cams),copy_MB_s=sum(int(r[7]) for r in cams)/12e6)
  yield {k:round(float(x),4) if isinstance(x,(float,np.floating)) else x for k,x in vals.items()}
if __name__=='__main__':
    runs=sys.argv[1:] or ['paced1','copy1','cycle1','warm1','cycle2']
    rows=[r for n in runs if (base/n/'steps.json').is_file() for r in calc(base/n)]
    with (base/'profile.csv').open('w',newline='') as f:
     w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
    for r in rows: print(*[r[k] for k in 'run trial ok offset_mm drift_mm max_gap late99 first_render vision99 miss40'.split()])
