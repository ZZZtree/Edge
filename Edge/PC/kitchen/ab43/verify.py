"""Offline audit. Run using python -X utf8 verify.py PATH_TO_RUN."""
from pathlib import Path
import statistics as st
import math,sys,csv,hashlib,json,random
def pct(v,q):
 if not v:return None
 a=sorted(v);z=(len(v)-1)*q/100;i=int(z)
 return round(a[i]+(a[min(i+1,len(a)-1)]-a[i])*(z-i),4)
def avg(x):return round(st.mean(x),4) if x else None
def tab(v,key):
 return {key+'_avg':avg(v),**{key+str(k):pct(v,k) for k in (50,95,99,100)}}
def load(d,f):return [json.loads(l) for l in (d/f).read_text(encoding='utf-8').splitlines() if l]
def get(d,f):return json.loads((d/f).read_text(encoding='utf-8'))
def save(d,name,records):
 with (d/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,list(records[0]));w.writeheader();w.writerows(records)
def metrics(rows):
 values=lambda k:[r[k] for r in rows if r[k] is not None]
 flat=lambda k:[x for r in rows for x in r[k]]
 lag=flat('lag');steady=[x for r in rows for x in r['lag'][100:]]
 age=[f[2] for f in flat('frames')];expected=250*len(rows)
 late=sum(x>1000/30 for x in age)
 data=dict(n=len(rows),passed=sum(values('ok')),speech_ok=sum(values('match')),changed=len(values('replan')),calls=sum(values('calls')),copy_MiB=round(sum(values('logical_copies'))/2**20,2),frames=len(age),target=expected,skips=sum(values('skipped')),late=late,coverage=round(len(age)*100/expected,3),ontime=round((len(age)-late)*100/expected,3),ticks=len(lag),miss=sum(x>10 for x in lag),steady_miss=sum(x>10 for x in steady),inferences=sum(values('inferences')),native_calls=sum(r['stats']['completed'] for r in rows),throughput=round(1000*sum(values('ok'))/sum(values('wall')),4))
 for k in ('wall','wait','replan','all_ms','first_from_release','gate_wait','energy_proxy'):
  data.update(tab(values(k),k))
 for k,v in [('age',age),('ctrl',lag),('steady',steady),('voice',flat('audio_ms')),('ttft',flat('ttft')),('qwen',flat('qwen'))]:
  data.update(tab(v,k))
 for k in ('cpu_cores','threads','gpu_pct','rss_mib','available_mib','rails_w','cpu_c','gpu_mhz'):
  samples=[float(m[k]) for r in rows for m in r['samples'] if m[k]]
  data[k+'_peak']=round(max(samples),3);data[k+'_avg']=avg(samples)
 data['free_min']=round(min(float(m['available_mib']) for r in rows for m in r['samples']),3)
 return data
def audit(d,partial=False):
 data=[];config=None;log=[]
 for name in ('plain1','harness','plain2'):
  p=d/name
  if partial and not (p/'manifest.json').is_file():continue
  m=get(p,'manifest.json')
  binding={k:m[k] for k in ['model','vision','voice','images','labels','jobs','times','mujoco','power','governor']}
  if config is None:config=binding
  else:assert config==binding,[(key,config[key],binding[key]) for key in config if config[key]!=binding[key]]
  for file,h in m['code'].items():
   if file.endswith('.so'):continue
   assert hashlib.sha256((Path(__file__).resolve().parent/file).read_bytes()).hexdigest()==h,file
  if not partial:
   f=get(p,'final.json')
   if m['direct']:assert not any(f.values())
   else:assert f['stats']['live']==f['details']['device']==f['details']['used']==0 and f['stats']['granted']==f['stats']['returned']
  resources=list(csv.DictReader((p/'resources.csv').open(encoding='utf8')))
  events=load(p,'events.jsonl')
  local=load(p,'trials.jsonl')
  for r in local:
   key=r['run_id'];arm=r['mode'];q=r['requests'];i=r['index']
   assert key==arm+str(i) and r['changes']==m['times'][i]
   assert (arm!='H')==m['direct']
   e=[x for x in events if x['run_id']==key]
   revs=[x['ts_ns'] for x in e if x['event']=='replace']
   assert len(revs)==len(r['changes'])
   if r['ok']:
    assert [x['output'] for x in r['commits']]==[x['output'] for x in q]==['一号包裹→收纳槽','三号包裹→二号包裹顶面','一号包裹→三号包裹顶面']
    assert all(x['saved']==(0 if arm=='A' else 60) and sum(x['blocks'])+x['saved']==x['tokens'] for x in q)
   assert len(r['frames'])+r['skipped']==250 and len(r['lag'])==416
   assert len({(x[0],x[1]) for x in r['frames']})==len(r['frames'])
   assert r['calls']==len(r['frames'])*(3 if arm=='A' else 1)
   assert len(r['audio_ms'])==105 and [s for s in r['audio'] if s]==[s for s in m['voice_text'] if s]
   if arm=='H':
    he=[x for x in e if x['task_id']=='dag']
    commits=[x for x in he if x['event']=='commit']
    assert len(commits)==len(r['commits']) and all(x['ts_ns']<x['deadline_ns'] for x in commits)
    assert all(not revs or x['revision']==[y['revision'] for y in he if y['event']=='replace'][-1] for x in commits)
    assert not {x['request_id'] for x in he if x['event']=='cancel_requested'}.intersection(x['request_id'] for x in commits)
    r['inferences']=sum(x['event']=='start' for x in he)
    for x in e:
     if x.get('model')=='yolox' and x['event']=='ready':assert all(v==m['labels'][x['state'][0]] for v in x['result'])
    assert r['stats']['completed']>0 and r['stats']['live']==0 and r['stats']['granted']==r['stats']['returned']
   else:
    r['inferences']=len(q)
    assert not any(r['stats'].values())
   r['all_ms']=(r['finish']-r['t0'])/1e6
   r['wait']=sum(x['wait'] for x in r['commits'])
   r['ttft']=[(x['first']-x['start'])/1e6 for x in q]
   r['qwen']=[(x['end']-x['start'])/1e6 for x in q]
   r['first_from_release']=(q[0]['first']-r['t0'])/1e6 if q else None
   r['gate_wait']=r['commits'][0]['wait'] if r['commits'] else None
   stream=[s for s in resources if s['run_id']==key and r['t0']<=int(s['ts_ns'])<r['finish']]
   r['samples']=[s for s in stream if int(s['ts_ns'])<r['t0']+4160000000]
   assert len(r['samples'])>=25,(key,len(r['samples']))
   r['energy_proxy']=st.mean(float(z['rails_w']) for z in stream if z['rails_w'])*r['all_ms']/1000
   data.append(r)
 if not partial:assert sorted(r['run_id'] for r in data)==sorted(k+str(i) for k in 'ABH' for i in range(10))
 for k in 'ABH':
  rs=[r for r in data if r['mode']==k]
  if not rs:continue
  for group,x in [('all',rs),('same',[r for r in rs if not r['changes']]),('change',[r for r in rs if r['changes']])]:
   if x:log.append(dict(mode=k,group=group,**metrics(x)))
  print(k,len(rs),[(r['index'],round(r['wall']),r['skipped']) for r in rs])
 if partial:return
 save(d,'summary.csv',log)
 save(d,'per_run.csv',[dict(run_id=r['run_id'],changes=len(r['changes']),**metrics([r])) for r in data])
 rows={r['run_id']:r for r in data};pairs=[]
 for i in range(10):
  a,b,h=[rows[k+str(i)] for k in 'ABH']
  assert all([v['goal'] for v in r['requests']]==[v['goal'] for v in a['requests']] for r in (b,h))
  assert all([t for t in r['audio'] if t]==[t for t in a['audio'] if t] for r in (b,h))
  pairs.append(dict(index=i,changes=len(a['changes']),A=a['wall'],B=b['wall'],H=h['wall'],A_minus_H=a['wall']-h['wall'],B_minus_H=b['wall']-h['wall'],A_skip=a['skipped'],B_skip=b['skipped'],H_skip=h['skipped']))
 save(d,'pairs.csv',pairs)
 rng=random.Random(142);out=[]
 for k in ['A_minus_H','B_minus_H']:
  v=[p[k] for p in pairs];boot=[st.mean(rng.choices(v,k=10)) for _ in range(10000)]
  out.append(dict(pair=k,wins=sum(x>0 for x in v),mean_ms=avg(v),smallest_ms=min(v),largest_ms=max(v),lo=pct(boot,2.5),hi=pct(boot,97.5)))
 print(out);save(d,'differences.csv',out)
if __name__=='__main__':audit(Path(sys.argv[1]),'--partial' in sys.argv)

