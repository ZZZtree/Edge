"""Recompute trial metrics and audit the outputs without a GPU."""
from pathlib import Path
import sys,csv,statistics as st,json,hashlib
def rows(path):return [json.loads(x) for x in path.read_text(encoding='utf8').splitlines()]
def save(path,rs):
 with path.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def avg(a):return round(st.mean(a),4)
def q(a,p=99):
 v=sorted(a);z=(len(a)-1)*p/100;i=int(z)
 return round(v[i]+(v[min(i+1,len(a)-1)]-v[i])*(z-i),4)
d=Path(sys.argv[1]);m=rows(d/'sampling/micro.jsonl')
assert len(m)==27 and all(x['mismatch']==0 for x in m)
assert sum(x['verified'] for x in m[1:7])==50
assert m[7]['output']==m[8]['output']=='ZZZ987654' and m[7]['fallback']>0
summary=[]
for mask in (0,1,3):
 t=[r for r in m[9:] if r['mask']==mask]
 assert len(t)==6 and all(r['output']==m[1+r['i']]['output'] and r['saved']==60 for r in t)
 summary.append(dict(mask=mask,n=len(t),samples=sum(r['samples'] for r in t),hits=sum(r['hits'] for r in t),avg_ms=avg(r['ms'] for r in t),ttft=avg(r['ttft'] for r in t),prefill_ms=avg(r['prefill_ns']/1e6 for r in t),sampler_ms=avg(r['sampler_ns']/1e6 for r in t)))
save(d/'micro.csv',summary);print(summary)
p=d/'joint';ev=rows(p/'events.jsonl');tr=rows(p/'trials.jsonl')
assert len(tr)==20
manifest=json.loads((p/'manifest.json').read_text(encoding='utf8'))
for n,h in manifest['code'].items():
 if not n.endswith('.so'):assert hashlib.sha256((Path(__file__).parent/n).read_bytes()).hexdigest()==h,n
final=json.loads((p/'final.json').read_text(encoding='utf8'))
assert final['details']['used']==final['details']['device']==final['stats']['live']==0
assert final['details']['alloc']==final['details']['release']
resources=list(csv.DictReader((p/'resources.csv').open(encoding='utf8')))
pairs=[];log=[]
for r in tr:
 assert r['match'] and r['ok'] and len(r['lag'])==416 and len(r['frames'])+r['skipped']==250
 assert r['stats']['granted']==r['stats']['returned'] and r['stats']['live']==0
 tag=r['run_id'];e=[x for x in ev if x['run_id']==tag]
 revs=[x['revision'] for x in e if x['event']=='replace']
 assert len(revs)==len(r['changes'])
 cc=[x for x in e if x['event']=='commit']
 assert len(cc)==3 and all(x['ts_ns']<x['deadline_ns'] and (not revs or x['revision']==revs[-1]) for x in cc)
 assert [x['result'] for x in cc]==['一号包裹→收纳槽','三号包裹→二号包裹顶面','一号包裹→三号包裹顶面']
 for x in e:
  if x.get('model')=='yolox' and x['event']=='ready':assert all(v==manifest['labels'][x['state'][0]] for v in x['result'])
 r['all_ms']=(r['finish']-r['t0'])/1e6
 r['wait_ms']=sum(c['wait'] for c in r['commits'])
 r['qwen_ms']=[(t['end']-t['start'])/1e6 for t in r['requests']]
 r['ttft']=[(t['first']-t['start'])/1e6 for t in r['requests']]
 r['resource']=[x for x in resources if x['run_id']==tag and r['t0']<=int(x['ts_ns'])<r['t0']+4160000000]
for mode in 'AB':
 t=[r for r in tr if r['mode']==mode]
 assert len(t)==10
 lags=[x for r in t for x in r['lag']];stable=[x for r in t for x in r['lag'][100:]]
 frames=[x[2] for r in t for x in r['frames']]
 changes=[r['replan'] for r in t if r['changes']]
 w=[r['wall'] for r in t]
 meter=lambda key:[float(x[key]) for r in t for x in r['resource']]
 log.append(dict(mode=mode,n=len(t),chain=avg(w),chain95=q(w,95),all_done=avg(r['all_ms'] for r in t),unchanged=avg(r['wall'] for r in t if not r['changes']),changed=avg(r['wall'] for r in t if r['changes']),replan95=q(changes,95),wait=avg(r['wait_ms'] for r in t),qwen=avg(x for r in t for x in r['qwen_ms']),ttft=avg(x for r in t for x in r['ttft']),samples=sum(r['op']['samples'] for r in t),fallback=sum(r['op']['fallback'] for r in t),sampler_per_chain=avg(r['op']['sampler_ns']/1e6 for r in t),frames=len(frames),ontime=round(sum(y<=1000/30 for y in frames)*100/2500,3),age99=q(frames),voice99=q([x for r in t for x in r['audio_ms']]),control99=q(lags),controlMax=max(lags),miss=sum(y>10 for y in lags),steady99=q(stable),steadyMiss=sum(y>10 for y in stable),cpu=avg(meter('cpu_cores')),rss=max(meter('rss_mib')),threads=max(meter('threads')),gpu=avg(meter('gpu_pct')),power=avg(meter('rails_w'))))
for i in range(10):
 a,b=[next(r for r in tr if r['run_id']==key+str(i)) for key in 'AB']
 assert a['changes']==b['changes']
 assert [v['output'] for v in a['requests']]==[v['output'] for v in b['requests']]
 pairs.append(dict(i=i,changes=len(a['changes']),A=a['wall'],B=b['wall'],saved=a['wall']-b['wall'],replan_A=a['replan'],replan_B=b['replan']))
print('faster',sum(r['saved']>0 for r in pairs),len(pairs))
save(d/'pairs.csv',pairs);save(d/'summary.csv',log);print(log)

