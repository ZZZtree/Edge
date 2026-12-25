import csv,json,re,sys
from pathlib import Path
import numpy as np
root=Path(sys.argv[1])
def read(f):return list(csv.DictReader(f.open(encoding='utf8')))
def pct(v):return round(float(np.percentile(v,99)),4)
def avg(v):return round(float(np.mean(v)),4)
def span(rows,a,b):return [(float(r[b])-float(r[a]))*1000 for r in rows]
rows=[]
for mode in ['solo','copy','share','pin','cache','aligned','paced','repeat']:
 d=root/mode
 if not (d/'231-G.timing').exists():continue
 steps=json.loads((d/'23-G.json').read_text(encoding='utf8'))['steps']
 assert len(steps)==2
 frames=read(d/'frames.csv');lang=read(d/'language.csv');voice=read(d/'voice.csv')
 assert (len(frames),len(lang),len(voice))==(600,6,6)
 assert all(x['granted']==x['returned'] for x in read(d/'runtime.csv'))
 assert [r['choice'] for r in lang]==[r['choice'] for r in read(root/'solo/language.csv')]
 samples=[json.loads(x) for x in (root/(mode+'.jsonl')).read_text().splitlines()]
 for step in steps:
  tr=step['trial']
  assert np.array_equal(np.load(d/(tr+'.npy')),np.load(root/'solo'/(tr+'.npy')))
  t=np.loadtxt(d/(tr+'.timing'))*1000
  assert len(t)==2400
  f,l,v,p=([x for x in z if x['trial']==tr] for z in [frames,lang,voice,read(d/'prime.csv')])
  assert len(f)==300 and len(l)==len(v)==3
  lat=span(f,'due','end')
  a=[x for x in samples if 0<=x['time']-step['start']<12 and 'worker' in x and 'sim' in x]
  s=dict(mode=mode,stage=tr,vision99=pct(lat),over40=sum(x>40 for x in lat),vision_mean=avg(lat),queue99=pct(span(f,'ready','start')),service99=pct(span(f,'start','end')),prime=avg(span(p,'start','end')),decision=avg(span(l,'sent','first')),speech=avg(span(v,'sent','end')),control99=pct(np.diff(t)),late99=pct(t-np.arange(2400)*5),late_max=round(max(t-np.arange(2400)*5),4),late5=int(sum(t-np.arange(2400)*5>5)),samples=len(a))
  for label,rx in [('ram_mb',r'RAM (\d+)'),('gpu_pct',r'GR3D_FREQ (\d+)'),('gpu_soc_mw',r'VDD_GPU_SOC (\d+)')]:
   vals=[int(re.search(rx,x['soc'])[1]) for x in a]
   s[label]=avg(vals);s[label+'_max']=max(vals)
  for proc in ('worker','sim'):
   s[proc+'_rss_mib']=round(max(x[proc]['VmRSS'] for x in a)/1024,2)
   s[proc+'_threads']=max(x[proc]['Threads'] for x in a)
   s[proc+'_cores']=avg([sum(n-x[proc]['ticks'].get(k,n) for k,n in y[proc]['ticks'].items())/100/(y['time']-x['time']) for x,y in zip(a,a[1:])])
  if mode!='solo':
   system,sync,b,*cams=list(csv.reader((d/(tr+'.load')).open()))
   assert abs(int(sync[1])/1e9-step['start'])<1e-6
   assert len(cams)==4 and int(b[2])==1584000 and all(int(c[2])==2160 for c in cams)
   s.update(stream_cores=float(system[3]),stream_rss_mib=max((x["stream_rss"] for x in a if "stream_rss" in x),default=""),switches=int(system[5])+int(system[6]),stream_threads=int(system[7]),sensor99=float(b[9]),sensor999=float(b[10]),sensor_max=float(b[11]),sensor_over1_pct=float(b[12]),camera99=max(float(c[9]) for c in cams),camera_max=max(float(c[11]) for c in cams),copy_mb_s=sum(int(c[7]) for c in cams)/12e6,missing=sum(int(r[2])-int(r[1]) for r in [b]+cams),errors=sum(sum(map(int,r[3:6])) for r in [b]+cams),peak=max(int(r[6]) for r in [b]+cams),matched=int(sync[2]),unmatched=int(sync[3]))
   assert int(sync[2])+int(sync[3])==2880
   if len(sync)>4:
    s['sync_waits']=int(sync[4]);assert int(sync[5])==0
  s['camera_labels_equal']=sum(x['label']==y['label'] for x,y in zip(f,[r for r in read(root/'solo/frames.csv') if r['trial']==tr]))
  rows.append(s)
  print(mode,tr,*[s.get(k,'-') for k in 'vision99 over40 decision late99 stream_cores sensor99 sensor_over1_pct camera99 missing unmatched'.split()])
with (root/'profile.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
