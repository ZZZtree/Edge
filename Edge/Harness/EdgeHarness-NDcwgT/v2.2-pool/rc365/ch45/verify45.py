from pathlib import Path
import csv,statistics as st,json,sys,math
def avg(x):return round(st.mean(x),3)
def save(n,rows):
 with (d/n).open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def load(p):return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]
def q95(v):
 a=sorted(v);x=(len(v)-1)*.95;i=int(x)
 return round(a[i]+(a[min(i+1,len(v)-1)]-a[i])*(x-i),3)
d=Path(sys.argv[1]);source=Path(sys.argv[2])
data=load(source);assert len(data)==20
measure=[]
for k in 'AB':
 rows=[r for r in data if r['mode']==k];assert len(rows)==10 and all(r['ok'] for r in rows)
 times=[(x['end']-x['start'])/1e6 for r in rows for x in r['requests']]
 for budget in (300,500,600,700,750,1000):
  def lag(t):return max(t-budget,0)
  measure.append(dict(mode=k,window_ms=budget,n=len(times),ready=sum(t<=budget for t in times),mean=avg(times),p95=q95(times),hidden=avg(min(t,budget) for t in times),excess=avg(lag(t) for t in times),excess_p95=q95([lag(t) for t in times]),grid10_excess=avg(10*math.ceil(lag(t)/10) for t in times)))
save('windows.csv',measure)
if '--only-windows' in sys.argv:sys.exit()
a=load(d/'qwen/trials.jsonl')
events=load(d/'qwen/events.jsonl')
tr=[r for r in a if r['phase']=='measure'];c=[r for r in a if r['phase']=='cancel'];re=[r for r in a if r['phase']=='recover']
assert len(tr)==64 and len(c)==20 and len(re)==4
assert all(r['status']=='cancelled' and r['ack']>=0 and not r['output'] for r in c)
assert all(r['output']=='一号包裹→三号包裹顶面' for r in re)
assert all(r['saved']==60 and sum(r['chunks'])==r['tokens']-60 and max(r['chunks'])<=r['cap'] for r in tr)
assert sum(e['event']=='release_buffer' for e in events)==len(a)
assert sum(e['event']=='cancel_ack' for e in events)==len(c)
for i in range(6):
 s={r['output'] for r in tr if r['i']==i}
 print('output',i,s)
 assert len(s)==1
summary=[];cancel=[]
for cap in (16,32,64,512):
 z=[r for r in c if r['cap']==cap]
 cancel.append(dict(cap=cap,ack_mean=avg(r['ack'] for r in z),ack_max=round(max(r['ack'] for r in z),3),**{'ms_'+str(r['delay']):round(r['ack'],3) for r in z}))
 for name in ('short','extended'):
  for mask in ([0,1,3] if name=='short' else [1,3]):
   z=[r for r in tr if r['cap']==cap and r['mask']==mask and (r['i']<4)==(name=='short')]
   summary.append(dict(cap=cap,scope=name,mask=mask,n=len(z),tail_tokens=avg(r['tokens']-r['saved'] for r in z),chunks=avg(r['blocks'] for r in z),prefill_ms=avg(r['prefill_ns']/1e6 for r in z),sampler_ms=avg(r['sampler_ns']/1e6 for r in z),ttft_ms=avg(r['ttft'] for r in z),plan_ms=avg(r['ms'] for r in z),within500=sum(r['ms']<=500 for r in z)))
save('timing.csv',summary);save('cancel.csv',cancel)

