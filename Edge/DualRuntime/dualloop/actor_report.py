from .actor_checks import accepted,held,two
from pathlib import Path
import json,csv
import numpy as np
from collections import Counter
root=Path(__file__).parent/'dual_data'
net=root/'actor_net'
def load(p):return json.loads(p.read_text())
def groups():
    for folder in ['actor_v1','actor_shapes']:
        for f in sorted((root/folder).glob('*.json')):
            r=load(f);s=r['seed']
            kind='rod' if s<14000 else 'box' if s<14100 else 'rotated'
            split=('train' if s<13140 else 'val' if s<13160 else 'test') if s<14000 else ('train' if s<14016 else 'val' if s<14020 else 'test')
            yield s,kind,split,r
def summarize():
    rows=[];teacher=[]
    for seed,kind,split,r in groups():
        acts=r['results'];fixed=acts[:3]
        x=dict(seed=seed,kind=kind,split=split,rgb=int(bool(acts)))
        for i in range(3):x[f'fixed{i}']=int(i<len(fixed) and accepted(fixed[i]))
        x['fixed_pair']=int(any(accepted(b) for b in fixed[:2]))
        x['fixed_any']=int(any(accepted(b) for b in fixed))
        x['old_metric']=int(any(b['ok'] for b in fixed))
        x['pinch']=int(any(two(b) and b['a']['pinch'] for b in fixed))
        x['all_trials']=int(any(accepted(b) for b in acts))
        if kind=='rod':
            h=root/'actor_holdout'/f'{seed}.json'
            if h.exists() or split=='train':
                c=load(h)['results'] if h.exists() else acts[3:]
                assert len(c)==8
                x['cem_only']=int(any(accepted(b) for b in c))
                x['combined']=max(x['fixed_any'],x['cem_only'])
        if split=='train' and kind=='rod':
            teacher.extend([b for b in acts if b.get('stage','').startswith('cem')])
        f=net/f'eval_{seed}.json'
        if f.exists():
            a=load(f);b=a['results']
            assert a['status'] in ('done','unverified','RGB unavailable','execution failed'),a['status']
            if a['actual']:assert accepted(b[a['selected']])
            x.update(first=int(bool(b) and accepted(b[0])),second=int(bool(b) and accepted(b[1])),
                     actor_any=int(any(accepted(c) for c in b)),live=int(a['status']=='done'),calls=a.get('calls',0),
                     pinch_first=int(bool(b) and b[0]['a']['pinch']),status=a['status'],
                     pinch_success=int(any(c['a']['pinch'] and accepted(c) for c in b)),
                     side_success=int(any(not c['a']['pinch'] and accepted(c) for c in b)))
        rows.append(x)
    for kind,split in [('rod',None),('rod','train'),('rod','val'),('rod','test'),('box','train'),('box','test'),('rotated','test')]:
        part=[r for r in rows if r['kind']==kind and (not split or r['split']==split)]
        if not part:continue
        print(kind,split,len(part),{k:sum(r[k] for r in part) for k in part[0] if k!='seed' and type(part[0][k])==int and all(k in r for r in part)})
    print('cem labels',Counter(b['label'] for b in teacher))
    if net.exists():
        with (net/'scenes.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            w.writeheader();w.writerows(rows)
if __name__=='__main__':summarize()
