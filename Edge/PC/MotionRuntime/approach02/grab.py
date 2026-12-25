from scene02 import *
def grab(a,cam,r,ask):
 c=r['c']
 text=f'从上方拿起横放的{items[c]}，宽度{width[c]}毫米，长度{length[c]}毫米。'
 grip=ask(3,c,'为右手选参与拿取的手指。请根据粗细决定接触范围，较细适合较少手指，较粗需要更大包覆。',text,'root ::= "拇食二指" | "拇食中三指" | "五指"',None)
 keys={'拇食二指':[30,50,0,0,0,45],'拇食中三指':[30,50,50,0,0,45],'五指':[30,40,40,40,40,45]}
 def record(label):
  tag=f"{r['mode']}_{c}_{label}"
  try:cam.read(a,tag)
  except RuntimeError:tag=None
  return dict(stage=label,tag=tag,z=a.trace[-1][0],touch=a.trace[-1][1])
 info=dict(grip=grip,ok=False,frames=[])
 r['grasp']=info
 if grip not in keys:return
 # No horizontal reset. Descend relative to the actual wrist endpoint.
 a.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2])
 info['frames'].append(record('near'))
 if not a.desk and a.pen<4:
  a.move(500,cmd=vec(keys[grip]));a.move(100)
  info['frames'].append(record('close'))
  def opposed(h):return 'tf' in h and bool(set(h)&{'if','mf','rf','lf'})
  if opposed(a.trace[-1][1]) and not a.desk and a.pen<4:
   a.move(500,[0,0,100]);a.move(205)
   info['frames'].append(record('lift'))
   hist=a.trace[-41:];z=[p[0] for p in hist];n=sum(opposed(h) for _,h in hist)
   info.update(hold=n,minz=min(z),maxz=max(z),ok=bool(min(z)>=90 and max(z)<=110 and n>=39 and not a.desk and a.pen<4))
 info.update(desk=a.desk,pen=round(a.pen,2))

