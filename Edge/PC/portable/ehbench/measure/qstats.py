from analyze import *
pairs,points=read('qpower.json')
calls=[json.loads(t) for t in (root/'qcalls.jsonl').read_text(encoding='utf8').splitlines()][1:]
assert len(calls)==len(pairs)*2==36
raw=[]
for i,(stage,key,c,h) in enumerate(pairs):
 a,b=calls[i*2:i*2+2]
 assert a['case']==b['case']==key and a['user']==b['user'] and a['system']==b['system']
 u=energy(points,*c[:2]);v=energy(points,*h[:2])
 raw.append(dict(stage=stage,key=key,emitted=a['tokens'],saved1=a['saved'],saved2=b['saved'],match=int(a['raw']==b['raw']),cold=a['ttft'],hot=b['ttft'],total1=a['ms'],total2=b['ms'],J1=sum(u[:3]),J2=sum(v[:3])))

for level in [0,1,2]:
 g=[x for x in raw if x['stage']==level]
 print({k:round(mean(x[k] for x in g),2) for k in g[0]})



from analyze import *
pairs,points=read('q256power.json')
calls=[json.loads(t) for t in (root/'q256calls.jsonl').read_text(encoding='utf8').splitlines()][1:]
assert len(calls)==len(pairs)*2==12

for i,(stage,key,c,h) in enumerate(pairs):
 a,b=calls[i*2:i*2+2]
 assert a['case']==b['case']==key and a['user']==b['user'] and a['system']==b['system']
 u=energy(points,*c[:2]);v=energy(points,*h[:2])
 raw.append(dict(stage=3,key=key,emitted=a['tokens'],saved1=a['saved'],saved2=b['saved'],match=int(a['raw']==b['raw']),cold=a['ttft'],hot=b['ttft'],total1=a['ms'],total2=b['ms'],J1=sum(u[:3]),J2=sum(v[:3])))

for level in [3]:
 g=[x for x in raw if x['stage']==level]
 print({k:round(mean(x[k] for x in g),2) for k in g[0]})



write('qpairs.csv',raw)

