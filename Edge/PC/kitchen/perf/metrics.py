from pathlib import Path
import numpy as np, json,re,csv
root=Path(__file__).parent
rows=[]
for name in ['base1','fixed','lean','cache','cache2','base2','split','vector','base_touch']+sorted(x.name for x in root.glob('*-*') if x.is_dir()):
 d=root/name
 if not (d/'231-G.timing').exists():continue
 read=lambda f:list(csv.DictReader((d/(f+'.csv')).open(encoding='utf8')))
 def put(group,key,v):
  assert len(v)
  rows.append([name,group,key,len(v),*[round(x,4) for x in [np.mean(v),*np.percentile(v,[50,95,99]),max(v)]]])
 steps=json.loads((d/'23-G.json').read_text(encoding='utf8'))['steps']
 assert len(steps)==2
 for s in steps:
  tr=s['trial']
  assert np.array_equal(np.load(d/(tr+'.npy')),np.load(root/'base1'/(tr+'.npy')))
  t=np.loadtxt(d/(tr+'.timing'))*1000
  if (d/(tr+'.ticks')).exists():
   ticks=np.loadtxt(d/(tr+'.ticks'))[:,0]*1000
   put(tr,'tick_compute',ticks)
   if tr=='231-G':
    put(tr,'transfer_compute',ticks[1080:1560])
    put(tr,'late_transfer_compute',ticks[1360:1560])
    put(tr,'late_transfer_over5_pct',(ticks[1360:1560]>5)*100)
  put(tr,'control_interval',np.diff(t))
  put(tr,'late',t-np.arange(len(t))*5)
  for i,j in zip([321,871,1431],[461,1076,1661]):
   put(tr,'gate_slack_'+str(i),[t[j-1]-(float(next(a for a in read('language') if a['trial']==tr and int(a['index'])==[321,871,1431].index(i))['first'])-s['start'])*1000])
  if tr=='231-G':
   for stage,lo,hi in [('approach',0,480),('grip',480,870),('lift',870,1080),('transfer',1080,1560),('lower',1560,1790),('release',1790,2070),('withdraw',2070,2290),('check',2290,2400)]:
    put(stage,'late',t[lo:hi]-np.arange(lo,hi)*5)
 for kind,keys in [('frames','due captured ready start end'),('language','sent start first end'),('voice','sent start end'),('prime','start end')]:
  k=keys.split()
  for a,b in list(dict.fromkeys(list(zip(k,k[1:]))+[(k[0],k[-1])]))+([('sent','first')] if kind=='language' else []):
   for tr in ['all','230-G','231-G']:
    v=[1000*(float(r[b])-float(r[a])) for r in read(kind) if tr=='all' or r['trial']==tr]
    put(tr,kind+'_'+a+'_'+b,v)
    if kind=='frames' and a=='due' and b=='end':put(tr,'over40_pct',[100*(x>40) for x in v])
 for j in range(3):
  put('all','decision_'+str(j),[1000*(float(r['first'])-float(r['sent'])) for r in read('language') if int(r['index'])==j])
 samples=[json.loads(line) for line in (root/(name+'.jsonl')).read_text().splitlines()]
 for tr in ['all','230-G','231-G']:
  sub=[x for x in samples if any((s['trial']==tr or tr=='all') and 0<=x['time']-s['start']<12 for s in steps) and 'worker' in x and 'sim' in x]
  for label,rx in [('RAM',r'RAM (\d+)'),('GPU',r'GR3D_FREQ (\d+)'),('GPU_SOC_mW',r'VDD_GPU_SOC (\d+)'),('CPU_CV_mW',r'VDD_CPU_CV (\d+)')]:
   put(tr,label,[int(re.search(rx,x['soc'])[1]) for x in sub])
  for proc in ['sim','worker']:
   for k in ['VmRSS','Threads','RssShmem','VmSwap']:
    put(tr,proc+k,[x[proc][k]/(1 if k=='Threads' else 1024) for x in sub])
   cores=[];active=[];hot=[]
   for x,y in zip(sub,sub[1:]):
    dt=y['time']-x['time']
    if dt>.5:continue
    ticks=[(v-x[proc]['ticks'].get(k,v))/100/dt for k,v in y[proc]['ticks'].items()]
    cores.append(sum(ticks));active.append(sum(a>0 for a in ticks));hot.append(max(ticks))
   for key,val in zip(['Cores','Active','Hot'],[cores,active,hot]):put(tr,proc+key,val)
 print(name,[(r[2],round(float(r[4]),2),round(float(r[7]),2)) for r in rows if r[0]==name and r[1]=='all' and r[2] in ['frames_due_end','over40_pct','language_sent_first','GPU','RAM','simCores','workerCores','prime_start_end']])
with (root/'metrics.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['run','phase','metric','n','mean','p50','p95','p99','max']);w.writerows(rows)




