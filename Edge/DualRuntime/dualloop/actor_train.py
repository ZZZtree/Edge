"""Train actor by successful elite imitation and critic by pairwise outcome ranking."""
from .actor_sim import DATA,Action,vector,LOW,HIGH,json,np
from .actor_policy import features,Actor
from .actor_checks import accepted
import torch as t,copy,time
from torch import nn
from torch.nn import functional as F
t.set_num_threads(1)
MODEL=DATA/'actor_net'
class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.actor=nn.Sequential(nn.Linear(4,32),nn.SiLU(),nn.Linear(32,32),nn.SiLU(),nn.Linear(32,14))
        self.critic=nn.Sequential(nn.Linear(12,48),nn.SiLU(),nn.Linear(48,32),nn.SiLU(),nn.Linear(32,1))
        self.register_buffer('center',t.tensor((HIGH+LOW)/2,dtype=t.float32))
        self.register_buffer('scale',t.tensor((HIGH-LOW)/2,dtype=t.float32))
    def score(self,x,p,a):
        return self.critic(t.cat([x,p,(a-self.center)/self.scale],dim=-1)).squeeze(-1)
    def forward(self,x):
        a=self.center+self.scale*self.actor(x).view(-1,2,7).tanh()
        p=t.stack([t.zeros_like(x[:,0]),t.ones_like(x[:,0])],dim=1)
        return a,self.score(x[:,None,:].expand(-1,2,-1),p.unsqueeze(-1),a)

def load():
    groups={'train':[],'val':[],'test':[],'yaw':[]}
    for src in ['actor_v1','actor_shapes']:
        for p in sorted((DATA/src).glob('*.json')):
            row=json.loads(p.read_text());s=row['seed']
            if s<14000:g='train' if s<13140 else 'val' if s<13160 else 'test'
            else:g='train' if s<14016 else 'val' if s<14020 else 'test' if s<14100 else 'yaw'
            groups[g].append(row)
    return groups

def data(rows):
    x=[];m=[];a=[];y=[];idx=[];labels=[]
    for r in rows:
        if not r['results']:continue
        j=len(x);x.append(features(r['obs']))
        for b in r['results']:
            idx.append(j);m.append(b['a']['pinch']);a.append(vector(Action(**b['a'])));y.append(int(accepted(b)))
        for mode in [0,1]:
            valid=[b for b in r['results'] if accepted(b) and b['a']['pinch']==mode]
            if valid:
                best=max(valid,key=lambda b:b['reward'])
                labels.append((j,mode,vector(Action(**best['a']))))
    rows,head,target=zip(*labels)
    arr=lambda a:t.tensor(np.asarray(a),dtype=t.float32)
    x=arr(x);a=arr(a);y=arr(y);m=arr(m)[:,None];idx=t.tensor(idx)
    pair=(idx[:,None]==idx[None,:]) & (y[:,None]>y[None,:])
    win,lose=pair.nonzero(as_tuple=True)
    return x,idx,m,a,y,t.tensor(rows),t.tensor(head),arr(target),win,lose

def loss(net,d):
    x,i,m,a,y,j,h,target,win,lose=d
    pred,_=net(x)
    err=((pred[j,h]-target)/net.scale).square().mean()
    scores=net.score(x[i],m,a)
    sort=F.softplus(scores[lose]-scores[win]).mean() if len(win) else 0.
    return err*3+F.binary_cross_entropy_with_logits(scores,y)+sort*.25
def main():
    t.manual_seed(19);net=Net();groups=load()
    assert [len(x) for x in groups.values()]==[61,9,22,8]
    train=data(groups['train']);val=data(groups['val'])
    opt=t.optim.AdamW(net.parameters(),lr=.004,weight_decay=.02)
    best=float('inf')
    for step in range(450):
        opt.zero_grad();cost=loss(net,train);cost.backward();opt.step()
        with t.no_grad():v=float(loss(net,val))
        if v<best-1e-5:best=v;epoch=step;chosen=copy.deepcopy(net).eval()
        if step-epoch>65:break
    MODEL.mkdir(exist_ok=True)
    t.save(chosen.state_dict(),MODEL/'actor.pt')
    t.onnx.export(chosen,train[0][:1],str(MODEL/'actor.onnx'),input_names=['obs'],output_names=['params','scores'],opset_version=17,dynamo=False)
    actor=Actor(MODEL);dur=[]
    obs=[r['obs'] for r in groups['val'] if 'obs' in r]
    for j in range(550):
        o=obs[j%len(obs)]
        start=time.perf_counter_ns();a,s=actor.generate(o);dur.append((time.perf_counter_ns()-start)*1e-6)
        if j<len(obs):
            with t.no_grad():pred,score=chosen(t.tensor(features(o))[None,:])
            np.testing.assert_allclose(s,score.numpy()[0],atol=1e-4)
            for v in a:np.testing.assert_allclose(vector(v),pred.numpy()[0,v.pinch],atol=.0006)
    meta=dict(epoch=epoch,parameters=sum(p.numel() for p in chosen.parameters()),examples=len(train[1]),
              positives=int(train[4].sum()),elite=len(train[5]),latency_ms=np.percentile(dur[50:],[50,95,99]).tolist(),
              groups={k:[r['seed'] for r in v] for k,v in groups.items()})
    (MODEL/'meta.json').write_text(json.dumps(meta,indent=2))
    print('TRAIN',meta)
if __name__=='__main__':main()
