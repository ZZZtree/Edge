"""Offline group split, frozen model selection, deployment and paired replay report."""
from pathlib import Path
import numpy as np,json,sys,csv,copy,time
import torch as t
from torch import nn
from torch.nn import functional as F
from .fusion_features import geometry,features,Ranker
t.set_num_threads(1)
ROOT=Path(__file__).parent/'dual_data'
LABELS=['ok','empty','slip','place','collision','ik']
def branch(d,h):return nn.Sequential(nn.Linear(d,h),nn.SiLU(),nn.Linear(h,h),nn.SiLU())

class Fusion(nn.Module):
    def __init__(self,memory):
        super().__init__()
        self.visual=branch(4,24);self.action=branch(4,16);self.memory=branch(2,8)
        self.enable=float(memory)
        self.fuse=nn.Sequential(nn.Linear(48,48),nn.SiLU(),nn.Linear(48,24),nn.SiLU(),nn.Linear(24,7))
    def forward(self,x):
        h=t.cat([self.visual(x[:,:4]),self.action(x[:,4:8]),self.memory(x[:,8:])*self.enable],dim=-1)
        y=self.fuse(h)
        return y[:,0],y[:,1:]

def fit(x,y,c,nt,nv,mem):
    t.manual_seed(14)
    net=Fusion(mem)
    opt=t.optim.AdamW(net.parameters(),lr=.006,weight_decay=.015)
    best=float('inf')
    def loss(s):
        score,risk=net(x[s].flatten(0,1));z=score.reshape(-1,8);l=y[s]
        diff=z[:,:,None]-z[:,None,:]
        mask=l[:,:,None]*(1-l[:,None,:])
        rank=(mask*F.softplus(-diff)).sum()/mask.sum().clamp_min(1)
        return F.binary_cross_entropy_with_logits(z,l)+rank+.15*F.cross_entropy(risk,c[s].flatten())
    for epoch in range(240):
        opt.zero_grad();cost=loss(slice(nt));cost.backward();opt.step()
        with t.no_grad():vl=float(loss(slice(nt,nt+nv)))
        if vl<best-1e-5:
            best=vl;chosen=copy.deepcopy(net);step=epoch
        if epoch-step>45:break
    with t.no_grad():s,_=chosen(x.flatten(0,1))
    return chosen.eval(),s.numpy().reshape(-1,8),step

def evaluate(rows,nt,nv,dest):
    dest.mkdir(exist_ok=True)
    y=np.array([[a['ok'] for a in r['results']] for r in rows],dtype=np.float32)
    labels=np.array([[LABELS.index(a['label']) for a in r['results']] for r in rows])
    times=np.array([[a['ms'] for a in r['results']] for r in rows])
    actions=rows[0]['actions']
    bank=dict(g=np.stack([geometry(r['obs']) for r in rows[:nt]]),y=y[:nt],actions=np.array(actions))
    x=np.stack([features(r['obs'],r['actions'],bank,i if i<nt else None) for i,r in enumerate(rows)])
    ids=np.arange(nt+nv,len(rows))
    strategies={'rule':np.zeros_like(y),'frequency':np.broadcast_to(y[:nt].mean(0),y.shape),'knn':x[:,:,8]}
    epochs={}
    for name,mem in [('mlp',False),('fusion',True)]:
        net,s,step=fit(t.tensor(x),t.tensor(y),t.tensor(labels),nt,nv,mem)
        strategies[name]=s;epochs[name]=step
    print('epochs',epochs,'params',sum(p.numel() for p in net.parameters()))
    np.savez(dest/'bank.npz',**bank)
    t.save(net.state_dict(),dest/'rank.pt')
    t.onnx.export(net,t.tensor(x[0]),str(dest/'rank.onnx'),input_names=['features'],output_names=['score','risk'],opset_version=17,dynamo=False)
    backend=Ranker(dest)
    latency=[];dev=0
    for i in range(520):
        j=ids[i%len(ids)]
        start=time.perf_counter_ns()
        order,s,risk=backend.predict(rows[j]['obs'],actions)
        latency.append((time.perf_counter_ns()-start)*1e-6)
        dev=max(dev,float(np.abs(s-strategies['fusion'][j]).max()))
    assert dev<.0001
    stats={'counts':[nt,nv,len(ids)],'epochs':epochs,'onnx_max_delta':dev,'ort_ms':np.percentile(latency[20:],[50,95,99]).tolist(),'splits':{n:[r['seed'] for r in group] for n,group in [('train',rows[:nt]),('val',rows[nt:nt+nv]),('test',rows[nt+nv:])]},'results':{}}
    print('ORT',stats['ort_ms'])
    trace=[]
    for name,s in strategies.items():
        order=np.argsort(-s[ids],axis=1,kind='stable')
        labels_sorted=np.take_along_axis(y[ids],order,1)
        costs=np.take_along_axis(times[ids],order,1)
        calls=np.where(labels_sorted.any(1),labels_sorted.argmax(1)+1,8)
        ms=(costs*(np.arange(8)[None,:]<calls[:,None])).sum(1)
        stat=dict(first=int(labels_sorted[:,0].sum()),top3=int(labels_sorted[:,:3].max(1).sum()),possible=int(labels_sorted.max(1).sum()),mean_attempts=float(calls.mean()),preview_ms=float(ms.mean()))
        stats['results'][name]=stat
        print(name,stat)
        for j,o,count,cost in zip(ids,order,calls,ms):
            trace.append(dict(seed=rows[j]['seed'],method=name,order=' '.join(map(str,o)),first=int(y[j,o[0]]),calls=int(count),cost_ms=round(float(cost),2),success=int(y[j].max())))
    with (dest/'eval.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(trace[0]));w.writeheader();w.writerows(trace)
    (dest/'summary.json').write_text(json.dumps(stats,indent=2))
    return stats
if __name__=='__main__':
    source=ROOT/sys.argv[1];dest=ROOT/sys.argv[2]
    rows=[json.loads(p.read_text()) for p in sorted(source.glob('[0-9]*.json'))]
    n=len(rows)
    if '--pilot' not in sys.argv:assert n==200,n
    # Default split in seed order. Optional secondary split by observed length.
    if '--length' in sys.argv:rows.sort(key=lambda r:r['obs']['length'])
    evaluate(rows,int(.7*n),max(1,n//10),dest)
