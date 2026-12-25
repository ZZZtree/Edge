from scene04 import *
import copy
def rows(k):return list(map(json.loads,(root/(k+'.jsonl')).read_text().splitlines()))
with (root/'features.jsonl').open('w') as f:
 for row in rows('axis'):
  c=row['c'];m=build(c);a=spawn(m,c,starts[c]);cam=Camera(m)
  try:
   for p in row['path']:
    if 'move' in p:a.move(210,p['move']);a.move(60)
   a.move(220,next(r['delta'] for r in rows('trim') if r['c']==c));a.move(60)
   for dz in [0,10]:
    b=copy.copy(a);b.d=copy.copy(a.d);b.trace=[];b.cross=0;b.peak=[0.,0.,0.]
    b.move(400,[0,0,102+max(0,width[c]-31.3)*.8-155-width[c]/2+dz])
    assert not b.desk and b.peak[2]<4
    xyz,bb,ms=cam.read(b,f'pre{c}_{dz}')
    fingers=[np.rint(b.d.geom_xpos[tip(m,b.d,j)]*1000-xyz).astype(int).tolist() for j in range(5)]
    for i,key in enumerate([[30,50,0,0,0,45],[30,50,50,0,0,45],[30,40,40,40,40,45]]):
     t=time.perf_counter()
     h=copy.copy(b);h.d=copy.copy(b.d);h.trace=[];h.peak=b.peak.copy();h.preview=True
     h.move(500,cmd=vec(key))
     elapsed=round((time.perf_counter()-t)*1000,2)
     assert len(h.trace)==70
     touch='拇指和其他手指' if 'tf' in h.trace[-1][1] and len(h.trace[-1][1])>1 else ('单侧' if h.trace[-1][1] else '无')
     dist=round(float(np.linalg.norm(h.d.xpos[h.b,:2]-b.d.xpos[b.b,:2])*1000),1)
     grip=['拇食二指','拇食中三指','五指'][i]
     text=f'横放{items[c]}，宽{width[c]}长{length[c]}，计划{grip}闭合。物体中心离桌{xyz[2]:.1f}。张开时从拇指起参与的各指尖相对物体中心坐标{fingers[:len([k for k in key[:5] if k])]}。'
     future=f'副本闭指350毫秒时接触{touch}，物品横移{dist}，物品压桌峰值{h.peak[2]:.2f}，手碰桌{"是" if h.desk else "否"}。'
     rec=dict(c=c,dz=dz,i=i,item=items[c],grip=grip,static=text,preview=future,ms=elapsed,vision_ms=ms,peak=h.peak[2],desk=h.desk,dist=dist)
     print(json.dumps(rec,ensure_ascii=False),file=f,flush=True);print(c,dz,i,future,flush=True)
  finally:cam.close()
