from .temporal_model import *
from collections import Counter
import csv,sys
def report():
    policy=Policy();rows=[];checked=0
    tests=sorted((base/'test').glob('*.json'))
    for f in tests:
        d=read(f);s=d['seed'];assert 17300<=s<17312
        for side in [-1,1,0]:
            for mode in ['center','rules','actor','critic','joint','no_future','no_history']:
                history=[];sequence=[];cost=0;reason='vision';top=False;agree=False
                if d['visible']:
                    plan=d['plans'][str(side)]
                    for step in range(3):
                        if mode=='center':k=K[step]
                        elif mode=='rules':k=plan['order'][step]
                        else:k,_=policy.select(d['rgb'],plan['nodes'],history,mode)
                        assert k not in sequence
                        if step==0:agree=k==plan['order'][0]
                        sequence.append(k)
                        b=d['first'][str(k)];cost+=len(b['labels'])
                        if b['ok']:
                            e=next(x for x in d['episodes'] if x['side']==side and x['k']==k)
                            reason=e['reason'];top=step==0 and e['complete']
                            break
                        reason='first';history.append((k,b['labels'][-1]))
                live=base/f'live_{s}_{side}.json'
                if mode=='joint' and live.exists():
                    r=read(live)
                    assert [z['k'] for z in r['trace']]==sequence and r['complete']==(reason=='ok')
                    checked+=1
                rows.append(dict(seed=s,split='near' if s<17306 else 'shift',side=side,mode=mode,success=int(reason=='ok'),reason=reason,first_choice_success=int(top),rule_match=int(agree),previews=cost,attempts=len(sequence),order_mm='|'.join(str(k*30) for k in sequence)))
    print('layouts',len(tests),'verified',checked)
    if 'final' in sys.argv:assert len(tests)==12 and checked==6
    for mode in ['center','rules','actor','critic','joint','no_future','no_history']:
        v=[x for x in rows if x['mode']==mode]
        print(mode,'success first match pre attempts',*[sum(x[k] for x in v) for k in ['success','first_choice_success','rule_match','previews','attempts']], 'near shift far',*[sum(x['success'] for x in v if x['split']==sp) for sp in ('near','shift')],sum(x['success'] for x in v if not x['side']),Counter(x['reason'] for x in v))
    for m in ['rules','actor','no_history','no_future']:
        pairs=list(zip(*[[x for x in rows if x['mode']==k] for k in [m,'joint']]))
        print(m,'->joint',Counter(b['success']-a['success'] for a,b in pairs),'order changes',sum(a['order_mm']!=b['order_mm'] for a,b in pairs))
    if rows:
        with (base/'evaluation.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':report()
