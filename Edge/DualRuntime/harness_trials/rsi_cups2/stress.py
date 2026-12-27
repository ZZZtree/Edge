from cups import *
def game(m,r,n,kind,g,j,steps,moves):
 rng=np.random.default_rng(3940711+g*100+j)
 start=j%n;xy=slots(n);d=mj.MjData(m)
 im=draw(m,d,r,xy+[0,.13],xy[start]);a=centers(im)
 u=np.where((im[:,:,0]>140)&(im[:,:,1]<90)&(im[:,:,2]<90))[1].mean()
 assert len(a)==n and np.isfinite(u)
 seen=int(np.argmin(abs(np.sort(a[:,0])-u)))
 track=None;lost=False;prev=np.arange(n);events=[];truth=[];peak=0
 def frame(pos,black=False):
  nonlocal track,lost,peak
  im=draw(m,d,r,pos,pos[start])
  if black:im[:]=0
  z=centers(im)
  if len(z)!=n:lost=True;return
  if track is None:track=z[z[:,0].argsort()]
  else:
   dist=np.linalg.norm(track[:,None,:]-z[None,:,:],axis=2)
   l,h=linear_sum_assignment(dist);peak=max(peak,dist[l,h].max());track=z[h]
 frame(xy)
 for k in range(moves):
  i,h=sorted(rng.choice(n,2,replace=False));p,q=xy[:,0].argsort()[[i,h]]
  truth.append([int(i+1),int(h+1)])
  end=xy.copy();end[[p,q]]=xy[[q,p]]
  for t in range(1,steps+1):
   v=t/steps;z=xy+(end-xy)*(.5-.5*np.cos(np.pi*v));z[[p,q],1]=[.143*np.sin(np.pi*v),-.143*np.sin(np.pi*v)]
   frame(z,g==4 and k==1 and t<steps)
  xy=end
  order=track[:,0].argsort();events.append((np.flatnonzero(prev!=order)+1).tolist());prev=order
 return dict(group=['4cup','5box','4box','fast','hidden'][g],j=j,n=n,kind=kind,start=start+1,seen=seen+1,order=(order+1).tolist(),events=events,truth=truth,correct=int(np.argsort(xy[:,0]).tolist().index(start)+1),lost=lost,peak=round(float(peak),2),pixels=np.sort(track[:,0]).tolist())
from relation_rsi import Memory
m=model(4,'cup')
with mj.Renderer(m,width=384,height=256) as r,open(C/'stress.jsonl','w') as f:
 for j in range(12):
  x=game(m,r,4,'cup',3,200+j,2,10+j%7)
  x['tracked']=x['order'].index(x['seen'])+1
  x['safe']=Memory().lookup('locate_hidden',x['order'],[(1,'ball','inside',x['seen'])],'ball',not x['lost'] and x['peak']<35)
  print(json.dumps(x),file=f);print(j,x['tracked'],x['correct'],x['peak'],x['safe'])
