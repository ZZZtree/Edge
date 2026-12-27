from env7 import *
import torch as T
from torch import nn
T.set_num_threads(1);T.manual_seed(79)
def mlp(n,m):
 return nn.Sequential(nn.Linear(n,48),nn.Tanh(),nn.Linear(48,48),nn.Tanh(),nn.Linear(48,m))
def norm(c):
 return (np.array(c)-[435,100])/10
def arr(x):return T.tensor(np.array(x),dtype=T.float32)
def save(net,name):
 np.savez(F/name,**{str(i):v.detach().numpy() for i,v in enumerate(net.parameters())})
data=sum([list(map(json.loads,open(F/f'd{i}'))) for i in range(3)],[])
assert len(data)==54
ds=[(norm(c),np.interp(np.linspace(0,1,10),np.linspace(0,1,len(d)),d)) for i,c,d,e,_ in data if e<15]
print('accepted',len(ds))
cond,x1=[arr(a) for a in zip(*ds)]
x1=(x1-50)/20
v=mlp(13,10);opt=T.optim.AdamW(v.parameters(),lr=.003)
for step in range(1400):
 t=T.rand(len(ds),1);x0=T.randn_like(x1)
 pred=v(T.cat([cond,(1-t)*x0+t*x1,t],1))
 loss=(pred-x1+x0).square().mean()
 opt.zero_grad();loss.backward();opt.step()
 if step%350==0:print('fm',step,loss.item())
save(v,'flow.npz')
from infer7 import flow
w=setup(8300,2,span=10,rgb=True)
tr=[dict(np.load(F/f's{i}.npz')) for i in range(8300,8318)]
curves=[flow(*d['cond'],len(d['q'])-1) for d in tr]
states=arr([[*norm(d['cond']),(a.mean()-50)/20] for d,a in zip(tr,curves)])
pi=mlp(3,5);vf=mlp(3,1)
o=T.optim.Adam(pi.parameters(),lr=.002);vo=T.optim.Adam(vf.parameters(),lr=.005)
for epoch in range(10):
 with T.no_grad():
  old=T.distributions.Categorical(logits=pi(states));a=old.sample();lp=old.log_prob(a)
 rewards=[]
 for j,(d,curve,act) in enumerate(zip(tr,curves,a.tolist())):
  times=np.clip(curve+[-12,-6,0,8,16][act],28,88)
  e,_=sim(w,d,times)
  rew=1-min(e,60)/15-.0007*times.sum()-.8*(e>20)
  rewards.append(rew)
  with open(F/'rollouts.jsonl','a') as f:print(json.dumps([epoch,8300+j,act,e,rew]),file=f)
 r=arr(rewards);adv=r-vf(states).flatten().detach();adv=(adv-adv.mean())/(adv.std()+1e-6)
 for _ in range(4):
  new=T.distributions.Categorical(logits=pi(states));ratio=(new.log_prob(a)-lp).exp()
  pl=-T.minimum(ratio*adv,ratio.clamp(.8,1.2)*adv).mean()-.01*new.entropy().mean()
  vl=(vf(states).flatten()-r).square().mean()
  o.zero_grad();pl.backward();nn.utils.clip_grad_norm_(pi.parameters(),.5);o.step()
  vo.zero_grad();vl.backward();vo.step()
 print(epoch,float(r.mean()),pi(states).argmax(1).tolist())
save(pi,'actor.npz');save(vf,'critic.npz')
