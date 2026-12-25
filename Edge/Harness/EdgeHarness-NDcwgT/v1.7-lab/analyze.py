"""Build portable reports from saved records. Python 3.9+, no dependencies."""
from pathlib import Path
import json,csv,statistics,math,sys
root=Path(__file__).resolve().parent
out=Path(sys.argv[1]) if len(sys.argv)>1 else root
out.mkdir(parents=True,exist_ok=True)
trials=[]
def csvread(d,name):
 with (d/name).open(encoding='utf-8') as f:return list(csv.DictReader(f))
def p99(xs):return sorted(xs)[math.ceil(.99*len(xs))-1]
series={}
for summary in sorted((root/'runs').glob('*/summary.json')):
 d=summary.parent
 records=json.loads(summary.read_text('utf8'))
 modes={r['mode'] for r in records}
 group={frozenset('bghcr'):'stack',frozenset('rm'):'cpu'}.get(frozenset(modes))
 if modes==set('br') and records[0]['scenario'] in ('full','dual'):group=records[0]['scenario']
 if not group:continue
 for i,r in enumerate(records,1):
  m=r['mode']
  events=csvread(d,m+'_events.csv')
  v=[x for x in events if x['lane']=='V' and float(x['plan_ms'])<1000*r['wall_s']]
  q=[x for x in events if x['lane']=='Q' and float(x['plan_ms'])<1000*r['wall_s']]
  lat=[float(x['end_ms'])-float(x['plan_ms']) for x in v]
  p=csvread(d,m+'_profile.csv')
  assert r['completed']==len(v) and len(q)==r['qwen_count']==len(p)
  assert r['missed']==sum(int(float(x['skip'])) for x in v)
  assert r['late']==sum(x>33 for x in lat)
  assert abs(p99(lat)-r['vision_p99_ms'])<.011
  assert len(q)>0 and abs(statistics.mean(float(x['label_or_ttft']) for x in q)-r['ttft_ms'])<.011
  assert r['hits']==sum(float(x['frame'])==416 for x in q)
  assert not r['q_skips']
  stamp=d.name+'_'+m
  r=dict(group=group,source=d.name,order=i,**r)
  r['workers']=r.get('workers',4 if r['plan_count'] else None)
  r['effective_fps']=round((len(v)-r['late'])/r['wall_s'],3)
  r['cpu_seconds']=round(r['cpu_cores']*r['wall_s'],2)
  r['on_time']=len(v)-r['late']
  r['releases']=len(v)+r['missed']
  r['first_ms']=float(q[0]['label_or_ttft'])
  r['next_ms']=round(statistics.mean(float(x['label_or_ttft']) for x in q[1:]),2) if len(q)>1 else None
  if m in 'rcm':assert r['hits']==len(q)-1
  if m in 'hrm':assert r['small_chunks']==len(q)*16-13*r['hits']
  # Assign each scheduled camera release by planned timestamp. Include releases
  # skipped before dispatch, not just events with a completion timestamp.
  spans=[(float(x['plan_ms']),float(x['plan_ms'])+float(x['label_or_ttft'])) for x in q]
  count=[0,0];on_time=[0,0];late=[0,0];skip=[0,0]
  for x,t in zip(v,lat):
   at=float(x['plan_ms'])
   for j in range(int(float(x['skip']))+1):
    req=at-33*j
    inside=int(any(a<=req<b for a,b in spans))
    count[inside]+=1
    if j:skip[inside]+=1
    elif t<=33:on_time[inside]+=1
    else:late[inside]+=1
  assert sum(count)==r['releases'] and sum(on_time)==r['on_time']
  for i,label in enumerate(['rest','ttft']):
   r[label+'_releases']=count[i];r[label+'_late']=late[i]
   r[label+'_skips']=skip[i]
   r[label+'_pct']=round(100*on_time[i]/count[i],3) if count[i] else None
  series[stamp]={'v':[[round(float(x['plan_ms'])/1000,3),round(t,1)] for x,t in zip(v,lat)],
                 'q':[[round(float(x['plan_ms'])/1000,3),round(float(x['label_or_ttft'])/1000,3)] for x in q]}
  trials.append(r)
assert trials
with (out/'Orin-1.7.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in trials for k in r)))
 w.writeheader();w.writerows(trials)
for g in ('stack','cpu','dual','full'):
 for m in 'bghcrm':
  rows=[r for r in trials if r['group']==g and r['mode']==m]
  if not rows:continue
  print(g,m,len(rows),sum(r['success'] for r in rows),*[round(statistics.mean(r[k] or 0 for r in rows),2) for k in 'vision_p99_ms ontime_pct missed late wall_s hold_s ttft_ms first_ms next_ms plan_mean_ms control_gap_p99_ms cpu_cores gpu_pct ram_mb age_p99_ms camera_fps'.split()])
html=(root/'dashboard.tpl').read_text('utf8')
(out/'Orin-1.7.html').write_text(html.replace('@@DATA@@',json.dumps([trials,series],ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')),encoding='utf8')

