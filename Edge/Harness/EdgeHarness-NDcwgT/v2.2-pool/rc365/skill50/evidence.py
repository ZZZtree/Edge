from tri import *
wrists=[[-160,-110,110],[-160,-22,155],[-140,-22,102]]
keys=[original,(30,40,40,40,40,45,'同步')]
def opposed(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
def bench(c,m,cam,dx,policy,choose):
 w=wrists[c];a=Station(m,c,w,(dx,0));d=a.d
 frames=[];choices=[];status='running'
 def observe(stage):
  tag=f'{policy}{c}_{dx}_{stage}'
  q=cam.read(a,tag)
  z,h=a.trace[-1] if a.trace else (0,[])
  gap=mj.mj_geomDistance(m,d,tip(m,d,0),tip(m,d,1),1,None)*1000
  zref=frames[0]['z'] if frames else q['z']
  q.update(tag=tag,stage=stage,gap=round(gap,1),contacts=h,opposed=opposed(h),true_z=z,sim_ms=len(a.trace)*5,delta=round(q['z']-zref,2) if q['z']!=None and zref!=None else None)
  frames.append(q)
  return q
 def decide(kind,obs,rule):
  action=choose(kind,obs,rule)
  choices.append(dict(phase=kind,obs=obs,rule=rule,selected=action))
  return action
 def end(reason):
  r=a.summary()
  r['ok']=r['ok'] and reason=='finished'
  return dict(c=c,dx=dx,policy=policy,reason=reason,frames=frames,choices=choices,**r)
 start=observe('start')
 if start['x']==None:return end('occluded')
 x=round(start['x'])
 offset=x if abs(x)>3 else 0
 if policy!='fixed':
  act=decide('定位',f'目标相对抓取中心的横向偏移为{x}毫米，允许误差3毫米。','对齐' if offset else '接近')
  if act=='对齐' and offset:a.move(220,[np.clip(x,-20,20),0,0]);observe('align')
  elif act not in ('接近','对齐'):return end('abstain')
 a.move(400,[0,0,-120])
 q=observe('near')
 if a.desk or a.pen>=4:return end('unsafe approach')
 idx=1
 if policy!='fixed':
  text=f"右手已就位，拇食指间隙{q['gap']}毫米，接触数{len(q['contacts'])}，需要握住。"
  act=decide('合指',text,'深合')
  if act=='浅合':idx=0
  elif act!='深合':return end('abstain')
 a.move(500,cmd=vec(keys[idx]));a.move(100)
 q=observe('close')
 if a.desk or a.pen>=4:return end('invalid geometry')
 if policy!='fixed':
  for n in range(2):
   rule='抬起' if q['opposed'] else ('加深' if idx==0 else '松开')
   count=sum(opposed(f) for _,f in a.trace[-20:])
   q['contact_count']=count
   desc='已夹紧，连续100毫秒拇指与其他手指均接触物体，尚未离开桌面' if count==20 else ('手已闭合，检查发现没有形成连续双侧接触' if not q['opposed'] else '刚闭合，接触不稳定')
   act=decide('验抓',desc,rule)
   if act=='加深' and idx==0:
    idx=1;a.move(180,cmd=vec(keys[1]));a.move(80);q=observe('adjust')
    if a.desk or a.pen>=4:return end('invalid geometry')
   elif act=='抬起' and q['opposed']:break
   else:
    a.move(200,cmd=np.zeros(20));observe('open')
    return end('blocked' if act=='抬起' else 'release')
  else:return end('retry limit')
 # Keep a continuous 500 ms wrist profile, observe at 50 mm and 100 mm.
 def monitor():
  v=observe('half')
  if policy=='fixed':return True
  good=v['opposed'] and v['delta']!=None and v['delta']>20
  desc=f"手腕已抬高50毫米，侧视物体高度变化{v['delta']}毫米，双侧指组接触{'存在' if v['opposed'] else '丢失'}。"
  act=decide('跟踪',desc,'继续' if good else '停止')
  return good and act=='继续'
 a.mid=monitor
 if a.move(500,[0,0,100])==False:return end('slip or stop')
 q=observe('up')
 if q['opposed'] and q['delta']!=None and 75<=q['delta']<98 and not a.desk and a.pen<4:
  a.move(180,[0,0,min(12,100-q['delta'])]);observe('correct')
 a.move(205);observe('hold')
 return end('finished')
def runset(policy,choose,cs=[2,0,1],offsets=[0,-12,12]):
 with (out/(policy+'.jsonl')).open('w') as f:
  for c in cs:
   m=build(c);cam=Tri(m,c)
   try:
    for dx in offsets:
     r=bench(c,m,cam,dx,policy,choose)
     print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
     print('RESULT',policy,c,dx,r['reason'],r['minz'],r['ok'],[a['selected'] for a in r['choices']],flush=True)
   finally:cam.close()
if __name__=='__main__':
 runset('servo',lambda k,o,r:r)

