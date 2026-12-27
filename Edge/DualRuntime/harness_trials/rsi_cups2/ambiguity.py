from cups import *
def game(m,r,n,kind,g,j,steps,moves):
 rng=np.random.default_rng(3940711+g*100+j)
 start=j%n;xy=slots(n);d=mj.MjData(m)
 im=draw(m,d,r,xy+[0,.13],xy[start]);a=centers(im)
 u=np.where((im[:,:,0]>140)&(im[:,:,1]<90)&(im[:,:,2]<90))[1].mean()
 assert len(a)==n and np.isfinite(u)
 seen=int(np.argmin(abs(np.sort(a[:,0])-u)))
 track=None;lost=False;prev=np.arange(n);events=[];truth=[];peak=0; margin=1e5
 def frame(pos,black=False):
  nonlocal track,lost,peak,margin
  im=draw(m,d,r,pos,pos[start])
  if black:im[:]=0
  z=centers(im)
  if len(z)!=n:lost=True;return
  if track is None:track=z[z[:,0].argsort()]
  else:
   dist=np.linalg.norm(track[:,None,:]-z[None,:,:],axis=2)
   l,h=linear_sum_assignment(dist)
   for ii,jj in zip(l,h):
    alt=dist.copy();alt[ii,jj]=np.inf
    margin=min(margin,float(alt[linear_sum_assignment(alt)].sum()-dist[l,h].sum()))
   peak=max(peak,dist[l,h].max());track=z[h]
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
 return dict(group=['4cup','5box','4box','fast','hidden'][g],j=j,n=n,kind=kind,start=start+1,seen=seen+1,order=(order+1).tolist(),events=events,truth=truth,correct=int(np.argsort(xy[:,0]).tolist().index(start)+1),lost=lost,margin=margin,peak=round(float(peak),2),pixels=np.sort(track[:,0]).tolist())
with mj.Renderer((m:=model(4,'cup')),width=384,height=256) as r,open(C/'ambiguity.jsonl','w') as f:
 for steps in [2,3,5]:
  for j in range(12):
   x=game(m,r,4,'cup',3,500+j,steps,10+j%7)
   x['steps']=steps;x['reject']=x['lost'] or x['margin']<3
   x['ok']=x['order'].index(x['seen'])+1==x['correct']
   print(json.dumps(x),file=f);print(steps,j,round(x['margin'],2),x['reject'],x['ok'])
