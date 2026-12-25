from hand import *
items=['糖浆瓶','铝箔盒','棉花糖']
def cases():
 return list(dict.fromkeys(parse(r['raw']) for r in inputs() if r['level']!=4))
def trial(m,c,key,xyz,observe=None,offset=0):
 d=init(m);b=m.body(names[c]+'_main').id
 obj=d.joint(m.body_jntadr[b])
 obj.qpos[:3]=[0,0,[.101945,.02797,.01566][c]+.0003]
 obj.qpos[3:]=[.70710678,0,0,.70710678] if True else [1,0,0,0]
 # palm faces downward on horizontal objects; +Y for bottle
 d.mocap_quat[0]=[0,1,0,0] if c else [.70710678,-.70710678,0,0]
 wrist=np.array(xyz,dtype=float)*.001
 wrist[0]+=offset*.001
 def contacts():
  fingers=set();desk=False
  for pair in d.contact:
   if pair.efc_address<0:continue
   g,h=pair.geom
   a1,a2=m.geom_bodyid[[g,h]]
   if m.body_rootid[a2]==b:a1,a2=a2,a1
   if m.body_rootid[a1]==b:
    if a2 and m.body(a2).name.startswith('r_'):fingers.add(m.body(a2).name.split('_')[1])
   elif not a1 or not a2:desk=True
  return sorted(fingers),desk
 def smooth(x):return x*x*(3-2*x)
 def pose(h,v,n):
  d.mocap_pos[0]=wrist+[0,0,h]
  step(m,d,v,n)
 zero=np.zeros(20);pose(.12,zero,100)
 z0=float(d.xpos[b,2]);start=d.xpos[b].copy()
 peak=0;table=0;holds=[];zs=[];history=[]
 for t in range(0,1701,5):
  h=.12*(1-smooth(min(1,t/400)))+.1*smooth(max(0,min(1,(t-1000)/500)))
  cmd=close(key,max(0,(t-400)/500))
  pose(h,cmd,5)
  fingers,desk=contacts();table+=int(desk)
  z=float(d.xpos[b,2]-z0)*1000;peak=max(z,peak)
  if t==1000:grip=fingers
  if t>=1500:holds.append(len(fingers)>=2);zs.append(z)
  if t%100==0:
   record=dict(t=t,xyz=(d.xpos[b]*1000).round(2).tolist(),z=round(z,2),fingers=fingers,desk=desk)
   if observe:observe(m,d,b,record)
   history.append(record)
 return dict(c=c,key=key,wrist=xyz,offset=offset,initial=(start*1000).round(2).tolist(),grip=grip,hold=sum(holds),min_mm=round(min(zs),2),max_mm=round(max(zs),2),peak=round(peak,2),desk=table,ok=min(zs)>=90 and max(zs)<=110 and sum(holds)>=39 and not table,history=history)
baseline=[[-150,-100,110],[-150,-15,96],[-150,-22,95]]

if __name__=='__main__':
 m=build(0)
 with (out/'yaw.jsonl').open('w') as f:
  for i,key in [(1,cases()[1]),(8,(30,45,45,45,45,40,'同步')),(9,(30,40,40,40,40,28,'同步'))]:
   for x in [-135,-150]:
    for y in [-75,-90,-105]:
     for h in [80,120]:
      a=trial(m,0,key,[x,y,h]);a['pose']=i
      print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
      print(i,x,y,h,a['grip'],a['min_mm'],a['desk'],flush=True)
