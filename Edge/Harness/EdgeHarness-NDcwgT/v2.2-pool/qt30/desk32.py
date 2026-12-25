from cleanup_view import *
from PIL import Image
import json,base64,time,urllib.request,fcntl,sys
from pathlib import Path
root=Path('/dev/shm/ehmini')
out=root/sys.argv[1]
out.mkdir(exist_ok=True)
ops=['pull','A','B','D','done','stop',*'CMT']
def enum(words):return '('+' | '.join(map(json.dumps,words))+')'
grammar='root ::= ("open" | "closed") "|" ("empty" | "C" | "M" | "T") "|" ("yes" | "no") "|" '+enum(ops)
system="""桌面机器人。C红色咖啡圆罐 M橙色麦片纸盒 T绿色茶叶八角罐。左边两个收纳位从左到右A B，中间是待清理区，右侧D为抽屉。动作pull拉开空抽屉，C/M/T抓起对应物品并举高，A/B/D把当前手持物放入对应空位。先拉开抽屉，再逐个整理，顺序不限。双手共同夹一件，手里有物必须先放下。完成后done，不可行stop。仅回答当前抽屉状态open或closed|当前手持empty或C/M/T|是否全部完成yes或no|下一动作。"""
def ask(img,msg):
 data=dict(messages=[dict(role='system',content=system),dict(role='user',content=[dict(type='text',text=msg),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(img.read_bytes()).decode()))])],grammar=grammar,temperature=0,max_tokens=40,chat_template_kwargs=dict(enable_thinking=False))
 if sys.argv[2]=='text':data['messages'][1]['content']=msg
 req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=90) as f:raw=json.load(f)
  return raw['choices'][0]['message']['content'].strip(),round(1000*(time.monotonic()-t)),raw['timings']
def run(seed,mode):
 cfg=spec(seed)
 r=Room(cfg);v=View(r)
 try:
  dest=['ABD'[(i+seed)%3] for i in range(3)]
  task='清理桌面，'+ '，'.join(NAMES[i]+'放入'+dest[i] for i in range(3))
  carry=None;hist=[]
  for k in range(8):
   name=f'{seed}-{k}'
   img=out/(name+'.jpg')
   Image.fromarray(v.render(0)).resize((448,302)).save(img,quality=92)
   opened=abs(r.opening-PULL)<.017
   held=[i for i in range(3) if len(r.touch(i))==2 and r.xyz(i)[2]>.06]
   assert len(held)==int(carry is not None)
   hand='CMT'[held[0]] if held else 'empty'
   loc=['H' if i in held else 'ABD123'[station(r.xyz(i)[1])] for i in range(3)]
   pending=[x for i,x in enumerate('CMT') if loc[i]!=dest[i]]
   correct=['pull'] if not opened else [dest[held[0]]] if held else pending or ['done']
   state=['open' if opened else 'closed',hand,'yes' if not pending and opened else 'no']
   obs,_=v.observe()
   sensors=dict(drawer_mm=round(r.opening*1000),contacts={x:sorted(r.touch(i)) for i,x in enumerate('CMT')},camera={x:'ABD123'[station(obs[i][1])] for i,x in enumerate('CMT') if i in obs and not r.touch(i)})
   msg=task+'。已执行成功 '+str(hist)
   if mode!='rgb':msg+='。传感器(1/2/3为待整理区) '+json.dumps(sensors)
   ans,ms,tim=ask(img,msg)
   got=ans.split('|')
   op=got[-1]
   row=dict(seed=seed,k=k,cfg=cfg,msg=msg,truth=state,location=loc,valid=correct,raw=ans,state=got[:-1]==state,action=op in correct,ms=ms,tim=tim)
   print(name,state,correct,ans,ms)
   if op not in correct and mode=='live':
    row['blocked']=True
   elif correct!=['done']:
    act=op if op in correct else correct[0]
    row['executed']=act
    if act=='pull':a=Pull(r)
    elif not held:
     i='CMT'.index(act)
     carry=a=Carry(r,i,obs[i][1],0)
    else:
     a=carry;carry=None
     a.to=destination(r,'ABD'.index(act));a.dst='ABD'.index(act);a.level=LEVEL if act=='D' else 0
     for j in range(6,len(a.phases)):
      end,l,y,z,p=a.phases[j];a.phases[j]=(end,l,a.to,a.level if j in (7,8) else z,p)
    for _ in range((1080 if carry else 2400)-a.i):a.tick()
    row['physical']=a.result() if not carry else dict(ok=bool(a.both and a.min_z>.215),height=float(a.min_z))
    hist.append(act)
   (out/(name+'.json')).write_text(json.dumps(row,ensure_ascii=False))
   if row.get('blocked') or not row.get('physical',{'ok':True})['ok']:break
 finally:v.close()
for s in map(int,sys.argv[3:]):run(s,sys.argv[2])


