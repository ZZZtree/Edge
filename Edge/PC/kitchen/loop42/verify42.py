from pathlib import Path
import sys,statistics as st,csv,json,hashlib
from collections import Counter
def get(d,f):return json.loads((d/f).read_text(encoding='utf8'))
def load(d,f='trials.jsonl'):
 return [json.loads(l) for l in (d/f).read_text(encoding='utf8').splitlines() if l]
def save(d,name,rows):
 with (d/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
def q(x,p=99):
 if not x:return None
 v=sorted(x);i=(len(v)-1)*p/100;j=int(i)
 return round(v[j]+(v[min(j+1,len(v)-1)]-v[j])*(i-j),4)
def avg(v):return round(st.mean(v),4) if v else None
def ctrl(rows):
 a=[v for r in rows for v in r['lag']];b=[v for r in rows for v in r['lag'][100:]]
 return dict(ticks=len(a),ctrl50=q(a,50),ctrl95=q(a,95),ctrl99=q(a),ctrlMax=max(a),miss=sum(v>10 for v in a),steady99=q(b),steadyMiss=sum(v>10 for v in b))
def coverage(rows):
 frames=[f for r in rows for f in r['frames']];v=[f[2] for f in frames]
 n=sum(r['skipped']+len(r['frames']) for r in rows)
 return dict(got=len(v),total=n,late=sum(t>1000/30 for t in v),on_time_pct=round(100*sum(t<=1000/30 for t in v)/n,3),age50=q(v,50),age95=q(v,95),age99=q(v),ageMax=q(v,100),deferred=sum(f[3]>0 for f in frames),delayMax=max(f[3] for f in frames))
def check(d):
 m=get(d,'manifest.json');f=get(d,'final.json')
 for name,h in m['code'].items():
  if not name.endswith('.so'):assert hashlib.sha256(((Path(__file__).parent.parent/'lane42' if m['scenario']=='capacity' else Path(__file__).parent)/name).read_bytes()).hexdigest()==h,name
 assert f['stats']['granted']==f['stats']['returned'] and f['stats']['live']==f['details']['used']==f['details']['device']==0
 assert f['details']['alloc']==f['details']['release']
 samples=[s for s in csv.DictReader((d/'resources.csv').open()) if s['run_id']!='init']
 def values(k):return [float(s[k]) for s in samples if s[k]]
 print(d,'rss CPU GPU minfree rails cpu_temp threads',*[round(x,2) for x in (max(values('rss_mib')),max(values('cpu_cores')),max(values('gpu_pct')),min(values('available_mib')),avg(values('rails_w')),max(values('cpu_c')),max(values('threads')))], f['stats'])
 events=load(d,'events.jsonl')
 table={}
 for e in events:
  if 'request_id' not in e:continue
  k=(e['run_id'],e['model'],e['request_id'])
  a=table.setdefault(k,{})
  if e['event'] in ('enqueue','commit','release_buffer'):assert e['event'] not in a
  a[e['event']]=e
  if e['model']=='yolox' and e['event']=='ready':
   assert all(v==m['labels'][e['state'][0]] for v in e['result'])
 for key,t in table.items():
  if 'enqueue' in t:assert 'release_buffer' in t
  if 'device_done' in t:
   assert not t['device_done']['error'] and t['device_done']['ts_ns']<=t['release_buffer']['ts_ns']
  if 'cancel_requested' in t:assert 'commit' not in t and 'ready' not in t
  if 'commit' in t:assert t['commit']['ts_ns']<t['commit']['deadline_ns']
 return events
def chunk(d):
 data=load(d);rows=[];stops=[r for r in data if r.get('stop')]
 assert len(data)==14 and len(stops)==4
 assert hashlib.sha256((Path(__file__).parent/'chunk.py').read_bytes()).hexdigest()==get(d,'manifest.json')['source']
 for name in ('50','150','350','600','jitter'):
  a,b=sorted([r for r in data if r.get('profile')==name],key=lambda r:r['async_mode'])
  assert a['trace']==b['trace'] and len(a['trace'])==1000
  for r in (a,b):
   assert max(r['ctrl'])<10 and r['max_dx']<1e-8 and len(r['events'])==20
   assert all(e['requested']<=e['ready']<=e['activate']<e['requested']+850000000 for e in r['events'])
   assert max(abs(x) for x in r['trace'])<.121
  rows.append(dict(profile=name,sync_ms=round(a['elapsed_ms'],2),async_ms=round(b['elapsed_ms'],2),sync_idle=a['idle'],async_idle=b['idle'],saved_pct=round(100*(1-b['idle']/a['idle']),2),sync_under=a['starved'],async_under=b['starved'],max_under=b['longest'],v_seam=b['max_dv'],ctrl99=q(b['ctrl']),ctrl_max=max(b['ctrl'])))
 save(d,'summary',rows);print('STOP',[(r['async_mode'],r['delay'],r['stop_ms']) for r in stops])
def vision(d):
 data=load(d);rows=[];assert len(data)==24;check(d)
 for k in ['single','triple','dual']:
  for mode in 'ISMF':
   rr=[r for r in data if r['kind']==k and r['mode']==mode]
   assert len(rr)==2
   calls=sum(r['calls'] for r in rr)
   copies=sum(r['logical_copies'] for r in rr)
   steps=sum(r['steps'] for r in rr)
   rows.append(dict(kind=k,mode=mode,**coverage(rr),calls=calls,copy_MiB=round(copies/2**20,3),download_bytes=calls*8,preprocess_MiB=round(calls*3*640*640*4/2**20,3),duration_ms=avg([r['wall'] for r in rr]),plan_ms=avg([r['plan'] for r in rr if r['plan']]),decode_step=round(sum(r['decode_ms'] for r in rr)/steps,3) if steps else None,**ctrl(rr)))
 save(d,'summary',rows)
def dag(d,cap=False):
 data=load(d);ev=check(d);rows=[];individual=[]
 if cap:
  pools=get(d,'pools.json')
  assert len(pools)==8 and all(p['granted']==p['returned'] and not p['live'] for p in pools)
  for p in pools:print(p['run_id'],p['granted'],p['cpu_peak'],p['gpu_peak'],p['deadline_misses'])
 else:
  assert data[0]['ok']
  z=data[1]
  for via in ['False','True']:print('via',via,st.median(z['yolo'+via]),[d[0] for d in z['speech'+via]],[d[1] for d in z['speech'+via]])
  data=data[2:]
 assert len(data)==(8 if cap else 21)
 groups={}
 for r in data:
  tag=r['run_id'];e=[u for u in ev if u['run_id']==tag and u['task_id']=='dag']
  repl=[u for u in e if u['event']=='replace'];assert len(repl)==len(r['changes'])
  commits=[u for u in e if u['event']=='commit']
  assert len(commits)==len(r['commits'])
  assert all(not repl or u['revision']==repl[-1]['revision'] for u in commits)
  if r['ok']:
   assert [x['result'] for x in commits]==['一号包裹→收纳槽','三号包裹→二号包裹顶面','一号包裹→三号包裹顶面']
   completed=[x['ts_ns'] for x in e if x['event']=='action_done']
   assert len(completed)==3 and next(x['ts_ns'] for x in e if x['event']=='enqueue' and x['parent_id']=='A,B')>completed[1]
  assert r['miss']==int(r['drift'])
  g=tag.split('w')[1][0] if cap else ('drift' if r['drift'] else ('change' if r['changes'] else 'same')+'-'+r['mode'])
  ack=[];removed=0
  for u in e:
   if u['event']=='cancel_ack':
    if u['where']=='queue':removed+=1
    else:ack.append((u['ts_ns']-next(x['ts_ns'] for x in e if x['event']=='cancel_requested' and x['request_id']==u['request_id']))/1e6)
  r['ack']=ack;r['removed']=removed
  individual.append(dict(run_id=tag,group=g,changes=len(repl),ok=r['ok'],wall=r['wall'],replan=r['replan'],removed=removed,ack=len(ack),audio_match=r['match'],**coverage([r]),**ctrl([r])))
  groups.setdefault(g,[]).append(r)
 for g,rs in groups.items():
  changes=[r['replan'] for r in rs if r['replan']!=None];ack=[t for r in rs for t in r['ack']]
  rows.append(dict(group=g,n=len(rs),ok=sum(r['ok'] for r in rs),avg_ms=avg([r['wall'] for r in rs]),p95_ms=q([r['wall'] for r in rs],95),wait_ms=avg([sum(x['wait'] for x in r['commits']) for r in rs]),replan_ms=avg(changes),replan95=q(changes,95),queue_cancel=sum(r['removed'] for r in rs),ack=len(ack),ack95=q(ack,95),audio_match=sum(r['match'] for r in rs),audio99=q([t for r in rs for t in r['audio_ms']]),**coverage(rs),**ctrl(rs)))
 save(d,'summary',rows);save(d,'per_run',individual)
def media(d):
 check(d);data=load(d);assert len(data)==6
 rows=[]
 for mode in 'ABC':
  v=[x for r in data for x in r['v'+mode]]
  a=[r['ms'] for r in data if r['audio']==mode]
  assert len(v)==72 and len(a)==2
  rows.append(dict(mode=mode,n=len(v),v50=q(v,50),v95=q(v,95),v99=q(v),vavg=avg(v),voice_avg=avg(a),audio1=a[0],audio2=a[1]))
 save(d,'summary',rows)
if __name__=='__main__':
 base=Path(__file__).resolve().parents[2]/'runs'
 for experiment in (sys.argv[1:] or ['chunk42a','vision42','dag42a','cap42','lite42']):
  d=base/('20261220-'+experiment)
  {'chunk42a':chunk,'vision42':vision,'dag42a':dag,'cap42':lambda d:dag(d,True),'lite42':media}[experiment](d)

