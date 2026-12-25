import json,sys,numpy as np
rows=list(map(json.loads,open(sys.argv[1])))
for c in 'FABCDE':
 rr=[r for r in rows if r['code']==c]
 if not rr:continue
 def flat(k):return [x for r in rr for x in r[k]]
 f=np.array(flat('frames'));a=np.array(flat('pack'));m=np.array(flat('mon'));h=np.array(flat('ctrl'));p=flat('plans')
 def avg(k):return np.mean([v[k] for v in p])
 print(c,json.dumps({k:round(float(v),2) for k,v in dict(n=len(rr),endpoints=len(flat('final')),endpoint_ms=np.mean([v[2] for v in flat('final')]),lag99=np.percentile(a[:,1],99),backlogMax=max(a[:,0]),packetMiss=sum(a[:,1]>rr[0]['packet']),frame99=np.percentile(f,99),frameMiss=sum(f>1000/30),hand99=np.percentile(h,99),handMiss=sum(h>10),ttft=avg('ttft'),plan=avg('ms'),finish=np.mean([r['plans'][-1]['finish'] for r in rr]),cpu=np.mean([r['cpu'] for r in rr]),gpu=m[:,1].mean(),rss=max(m[:,0]),blocks=avg('blocks'),saved=avg('saved'),processed=avg('processed'),correct=sum(v['id']==['CB','AD','D3','A1'][i%4] for i,v in enumerate(p))).items()}))
