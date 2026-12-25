from pathlib import Path
import statistics as stat, csv,json,math
root=Path(__file__).parent
read=lambda p:json.loads((root/p).read_text())
mean=stat.mean
def pct(a,q=.99):return sorted(a)[math.ceil(len(a)*q)-1]
def energy(power,lo,hi):
 # midpoint quadrature with endpoints extended to sample window
 p=[a for a in power if lo<=a[0]<hi]
 if not p:return None
 bounds=[lo]+[(x[0]+y[0])/2 for x,y in zip(p,p[1:])]+[hi]
 return [sum((y-x)*a[k] for x,y,a in zip(bounds,bounds[1:],p)) for k in range(1,5)]
def metrics(d):
 power=d['power'];elapsed=power[-1][0]
 # benchmark exports elapsed rounded in ms
 secs=d['elapsed']/1000
 eg,ec,es,util=energy(power,0,secs)
 e=eg+ec+es
 ages=[];stream=d['vout'];idx=-1
 for t in range(4000):
  while idx+1<len(stream) and stream[idx+1][1]<=t:idx+=1
  if idx>=0:ages.append(t-stream[idx][0])
 gaps=[y[1]-x[1] for x,y in zip(stream,stream[1:])]
 def count(kind=None):return sum(z[1] for z in d['parts'] if not kind or z[0]==kind)
 def gpu(kind=None):return sum(z[2] for z in d['parts'] if not kind or z[0]==kind)
 timely=sum(x<=1000/d['hz'] for x in d['ages'])
 assert len(d['changes'])==4 and d['bg']==720 and d['processed']+d['discard']==d['frames']
 assert count('vision')==len(stream)*(9 if d['mode']=='merge' else 3)
 return dict(hz=d['hz'],off=d['mode'],seconds=secs,samples=len(power),rail_W=e/secs,gpu_soc_W=eg/secs,cpu_cv_W=ec/secs,sys5_W=es/secs,peak_W=max(sum(x[1:4]) for x in power),J=e,J_chain=e/4,mJ_timely=e*1000/timely,gr3d=util/secs,temp_max=max(x[5] for x in power),gpu_ms=gpu(),vision_ms=gpu('vision'),old_ms=gpu('old'),bg_ms=gpu('bg'),kernels=count(),old_blocks=count('old'),vision_blocks=count('vision'),issued_MiB=count()*5,rate_MiBs=count()*5/secs,work_buffers_MiB=4+d['peak_cache']+9*3*691200/2**20,rss=d['rss']/1024,cache=d['peak_cache'],evictions=d['evictions'],cpu_s=d['main'][2],switches=sum(d['main'][:2]),involuntary=d['main'][1],tick_switch=sum(d['tickstats'][:2]),tick_moves=d['migrations'],threads=max(x[6] for x in power),on_time=100*timely/d['frames'],drop=d['discard'],aoi=mean(ages),aoi99=pct(ages),gap=max(gaps),fps=len(stream)/secs,jitter99=d['jitter99'],miss=d['miss'],chain=stat.median(d['chains']),change=stat.median(d['changes']),invalid=d['stale'],canceled=d['cancel'])
def write(name,rows):
 with (root/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def run(n=3):
 raw=[];agg=[]
 for hz in (90,180,360):
  for name in ('full ahead bg merge prefix cancel budget pin latest'.split() if hz==90 else ['full','latest']):
   g=[metrics(read(f'raw/{hz}_{r}_{name}.json')) for r in range(n)]
   raw.extend([dict(round=i,**x) for i,x in enumerate(g)])
   avg={k:round(mean(x[k] for x in g),3) for k in list(g[0])[2:]}
   agg.append(dict(hz=hz,off=name,**avg))
   print(hz,name,*[avg[k] for k in 'rail_W J gpu_ms kernels cache rss tick_moves miss on_time aoi99 chain'.split()])
 write('per_run.csv',raw);write('means.csv',agg)
 (root/'metrics.json').write_text(json.dumps(agg))
if __name__=='__main__':run()

