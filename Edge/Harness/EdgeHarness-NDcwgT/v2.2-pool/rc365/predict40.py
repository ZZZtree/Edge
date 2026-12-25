from actions import *
import time,threading,psutil,urllib.request,fcntl,statistics
from concurrent.futures import ThreadPoolExecutor
now=time.perf_counter
folder=Path('/dev/shm/ehmini')
def ask(name,index):
 msg=f'流水号{index}。执行工单：{name}。从以下技能清单选出与本条指令相同的技能，只写名称。'
 names='合拢 双手夹持 抬升 横移 旋转 下降 松开 撤手 打开冰箱 取物 搬运 关闭冰箱 红槽 蓝槽 绿槽'.split()
 payload=dict(messages=[dict(role='system',content='你负责仿真动作调度，按工单选择技能。可用：'+'、'.join(names)),dict(role='user',content=msg)],grammar='root ::= '+' | '.join(json.dumps(x,ensure_ascii=False) for x in names),max_tokens=20,temperature=0,chat_template_kwargs={'enable_thinking':False})
 req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(folder/'key').read_text().strip()})
 t=now()
 with (folder/'studio31.infer.lock').open('a') as f:
  fcntl.flock(f,fcntl.LOCK_EX)
  with urllib.request.urlopen(req,timeout=40) as r:x=json.load(r)
 return dict(expected=name,raw=x['choices'][0]['message']['content'].strip(),ms=1000*(now()-t),timings=x['timings'])
class Meter:
 def __init__(self):
  self.p=psutil.Process();self.rss=[];self.stop=threading.Event()
  self.t=threading.Thread(target=self.go);self.t.start()
 def go(self):
  while not self.stop.is_set():
   self.rss.append(self.p.memory_info().rss/1048576);self.stop.wait(.025)
 def end(self):
  self.stop.set();self.t.join();return max(self.rss)
def save(x):
 print({k:v for k,v in x.items() if k!='rows'},flush=True)
 with open(__import__('os').environ['EH40_OUT']+'/predict4.jsonl','a') as f:print(json.dumps(x,ensure_ascii=False),file=f)
def close(k):
 touches=0
 for i in range(1350):
  yaw=np.interp(i,[0,260,340,950,1110,1349],[.625,.625,.625,0,0,0])
  back=np.interp(i,[0,180,1120,1349],[.11,0,0,.11])
  j=np.interp(i,[0,180,335,960,1120],[0,0,20,20,0])
  k.target[k.arms]=k.path[round(j)]
  k.step([-.680*np.sin(yaw)+.82*(1-np.cos(yaw))-back*np.cos(yaw),.680*(1-np.cos(yaw))+.82*np.sin(yaw)+back*np.sin(yaw),0,yaw])
  touches+=any(fridge in pair for pair in k.touch())
 return touches
def run(scene,ahead,box,door,pool):
 box.reset();door.reset()
 if scene=='kitchen':jobs=['打开冰箱','取物','搬运','关闭冰箱']
 else:jobs='合拢 合拢 双手夹持 抬升 抬升 抬升 旋转 旋转 横移 横移 横移 横移 横移 下降 下降 下降 松开 松开 撤手 撤手'.split()
 meter=Meter();rows=[];t=now();f=None
 if scene=='short':it=segments(box)
 for i,name in enumerate(jobs):
  s=now();r=ask(name,i) if f is None else f.result()
  r['gap']=now()-s;r['correct']=r['raw']==name
  if ahead and i+1<len(jobs):f=pool.submit(ask,jobs[i+1],i+1)
  tick=now()
  if scene=='short':r.update(next(it))
  else:
   k=door if i in [0,3] else box
   if i==3:r['contact']=close(k)
   else:r['contact']=action(k,log=lambda _:None,part=['full','pick','place'][i])[0]
   r['pose']=measure(k).tolist()
  r['motion']=now()-tick;rows.append(r)
  print(scene,ahead,i,name,r['raw'],r['pose'],flush=True)
 wall=now()-t
 save(dict(scene=scene,ahead=ahead,wall=wall,rss=meter.end(),wait=sum(r['gap'] for r in rows),correct=sum(r['correct'] for r in rows),rows=rows))
def segments(k):
 targets=[(0,0,0,0),(135,10,0,0),(270,20,0,0),(355,20,0,0),(430,26,0,.03),(505,36,0,.09),(580,42,0,.12),(670,42,0,.12),(760,42,0,.12),(830,42,.035,.12),(900,42,.115,.12),(970,42,.215,.12),(1040,42,.295,.12),(1110,42,.33,.12),(1190,36,.33,.09),(1270,26,.33,.03),(1360,20,.33,0),(1460,10,.33,0),(1570,0,.33,0),(1680,0,.33,.11),(1800,0,.33,.22)]
 for a,b in zip(targets,targets[1:]):
  hit=0
  for i in range(a[0]+1,b[0]+1):
   p=(i-a[0])/(b[0]-a[0]);j,s,z=np.array(a[1:])*(1-p)+np.array(b[1:])*p
   lo=min(41,int(j));k.target[k.arms]=k.path[lo]+(j-lo)*(k.path[lo+1]-k.path[lo])
   yaw=.12*np.sin(np.pi*(i-580)/180)**2 if 580<i<760 else 0
   k.step([.594*(1-np.cos(yaw)),s+.594*np.sin(yaw),z,yaw])
   hit+=any('parcel' in pair for pair in k.touch())
  yield dict(pose=measure(k).tolist(),contact=hit,quat=k.d.body('parcel').xquat.tolist())
if __name__=='__main__':
 box=Kitchen('box');door=Kitchen('fridge')
 ask('合拢',0)
 with ThreadPoolExecutor(1) as pool:
  for scene in sys.argv[1:]:
   for ahead in ([0,1] if scene=='short' else [1,0]):run(scene,ahead,box,door,pool)
