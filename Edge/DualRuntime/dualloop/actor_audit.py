"""Audit paired holdout outcomes without training or writing to the simulation."""
import csv,json
from .actor_report import net,root,groups,load
from .actor_checks import accepted
from .actor_policy import Actor
from dataclasses import asdict

def audit():
    split=load(net/'meta.json')['groups']
    ids=sum(split.values(),[])
    assert len(ids)==len(set(ids))==100
    assert {int(f.stem) for f in (root/'actor_pilot').glob('*.json')}<=set(split['train'])
    model=Actor(net)
    rows=[]
    for s,k,g,r in groups():
        if g!='test':continue
        assert s in split['test']+split['yaw']
        z=load(net/f'eval_{s}.json')
        plans,_=model.generate(r['obs'])
        assert [asdict(a) for a in plans]==[b['a'] for b in z['results']]
        ok=[int(accepted(b)) for b in z['results']]
        fixed=[int(accepted(b)) for b in r['results'][:3]]
        actual=z['actual']
        assert z['calls']==2-ok[0]
        assert int(bool(actual and accepted(actual)))==int(z['status']=='done')==max(ok)
        if actual:assert actual['a']==asdict(plans[ok.index(1)])
        rows.append(dict(seed=s,shape=k,first_mode='pinch' if plans[0].pinch else 'side',
            fixed_same_mode=fixed[1 if plans[0].pinch else 2],fixed_two=max(fixed[1:]),
            actor_first=ok[0],actor_second=ok[1],executed=int(bool(actual)),calls=z['calls'],
            result=z['status'],final_error_mm=round(actual['err'],3) if actual else '',
            preview1=z['results'][0]['label'],alternative=z['results'][1]['label']))
    assert len(rows)==30
    with (net/'paired.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print({k:sum(x[k] for x in rows) for k in rows[0] if isinstance(rows[0][k],int) and k!='seed'})
if __name__=='__main__':audit()
