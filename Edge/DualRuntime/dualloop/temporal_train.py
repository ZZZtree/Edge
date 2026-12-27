from .temporal_model import *
from .future_zone import Node,decide
from types import SimpleNamespace
import torch as t
from torch import nn
from torch.nn import functional as F
class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.inp=nn.Linear(8,24)
        self.role=nn.Parameter(t.randn(1,5,24)*.1)
        self.qkv=nn.Linear(24,72)
        self.norm=nn.LayerNorm(24)
        self.ff=nn.Sequential(nn.Linear(24,48),nn.GELU(),nn.Linear(48,24))
        self.actor=nn.Linear(24,3)
        self.value=nn.Linear(24,3)
    def forward(self,z):
        x=self.inp(z)+self.role
        q,k,v=self.qkv(x).reshape(-1,5,3,3,8).permute(2,0,3,1,4).unbind(0)
        p=(q@k.transpose(-2,-1)/8**.5).softmax(-1)
        h=self.norm(x+(p@v).transpose(1,2).reshape(-1,5,24))
        h=(h+self.ff(h))[:,2]
        return self.actor(h),self.value(h)
def main():
    t.set_num_threads(1);t.manual_seed(42);rng=np.random.default_rng(42)
    images=read(base/'train_obs.json')
    assert set(map(int,images))==set(range(17100,17116))
    X=[];Y=[];V=[];M=[]
    for seed,obs in images.items():
        r=read(base.parent/'future_zone_v1'/f'{seed}.json')
        for side,p in r['plans'].items():
            outcomes={e['k']:e['complete'] for e in r['episodes'] if e['side']==int(side)}
            for hist in [[]]+[[(k,r['first'][str(k)]['labels'][-1])] for k in K if not r['first'][str(k)]['ok']]:
                X.append(encode(obs,p['nodes'],hist))
                V.append([float(outcomes[k]) for k in K])
                M.append([int(k not in dict(hist)) for k in K])
                Y.append(K.index(next(k for k in p['order'] if k not in dict(hist))))
    real=len(X)
    for n in range(2400):
        obs=images[str(rng.integers(17100,17116))]
        x,y=rng.uniform([465,210],[505,270])
        u,v=rng.uniform([-95,-15],[95,15])
        if n%4==0:v+=280
        nodes=(Node(0,(x,y),()),Node(1,(x+u,y+v),(0,)))
        hist=[] if n%3 else [(int(rng.choice(K)),'place')]
        order=decide(nodes,[SimpleNamespace(**o) for o in obs])
        X.append(encode(obs,[vars(m) for m in nodes],hist))
        Y.append(K.index(next(k for k in order if k not in dict(hist))))
    x=t.tensor(np.stack(X));y=t.tensor(Y);v=t.tensor(V);m=t.tensor(M)
    net=Net();opt=t.optim.AdamW(net.parameters(),lr=.003)
    for it in range(480):
        ids=t.randint(len(x),(128,))
        a,_=net(x[ids]);_,q=net(x[:real])
        loss=F.cross_entropy(a,y[ids])+.4*(F.binary_cross_entropy_with_logits(q,v,reduction='none')*m).sum()/m.sum()
        opt.zero_grad();loss.backward();opt.step()
    net.eval()
    t.save(net.state_dict(),base/'temporal.pt')
    t.onnx.export(net,x[:1],str(base/'temporal.onnx'),input_names=['tokens'],output_names=['actor','value'],opset_version=17,dynamo=False)
    policy=Policy()
    for xx in x[:12]:
        actual=policy.net.run(None,{'tokens':xx[None].numpy()})
        for a,b in zip(net(xx[None]),actual):np.testing.assert_allclose(a.detach().numpy(),b,atol=.0001)
    samples=[]
    for i in range(550):
        t0=time.perf_counter_ns()
        policy.select(obs,p['nodes'])
        samples.append((time.perf_counter_ns()-t0)/1e6)
    meta=dict(parameters=sum(a.numel() for a in net.parameters()),contexts=real,synthetic=2400,latency=np.percentile(samples[50:],[50,95,99]).tolist())
    (base/'train.json').write_text(json.dumps(meta))
    print(meta)
if __name__=='__main__':main()
