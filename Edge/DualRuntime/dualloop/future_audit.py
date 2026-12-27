"""Paired strategy replay on identical simulator branches. No next result in selection."""
from pathlib import Path
from collections import Counter
import json,csv
base=Path(__file__).parent/'dual_data'
def read(name):
    return [json.loads(p.read_text()) for p in sorted((base/name).glob('17*.json'))]
def save(name,rows):
    if not rows:return
    with (base/name/'paired.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def report():
    Z=read('future_zone_v1');G=read('future_grip_v1')
    print('seeds',len(Z),len(G))
    rows=[]
    for d in Z:
        for side in [-1,1,0]:
            if not d['visible']:
                for m in ['center','fixed_plus','fixed_minus','back','wrong','plain_safe','back_safe','wrong_safe']:
                    rows.append(dict(seed=d['seed'],side=side,policy=m,offset=None,first=0,second=0,success=0,reason='vision',attempts=0))
                continue
            plan=d['plans'][str(side)];other=d['plans'][str(-side)]
            assert plan['nodes'][0]==other['nodes'][0]
            candidates={e['k']:e for e in d['episodes'] if e['side']==side}
            assert len(candidates)==3
            def record(m,k,attempts):
                e=candidates[k]
                rows.append(dict(seed=d['seed'],side=side,policy=m,offset=k*30,first=int(e['first']),second=int(e['second']),success=int(e['complete']),reason=e['reason'],attempts=attempts))
            for e in d['episodes']:
                if e['side']==side:record(e['mode'],e['k'],len(d['first'][str(e['k'])]['labels']))
            for m,order in [('plain_safe',[0,-1,1]),('back_safe',plan['order']),('wrong_safe',other['order'])]:
                n=0
                for k in order:
                    b=d['first'][str(k)];n+=len(b['labels'])
                    if b['ok']:break
                record(m,k,n)
    save('future_zone_v1',rows)
    for mode in ['center','fixed_minus','fixed_plus','back','wrong','plain_safe','back_safe','wrong_safe']:
        subset=[e for e in rows if e['policy']==mode and e['side']]
        print(mode,'first/second/done/attempts',*[sum(e[k] for e in subset) for k in ['first','second','success','attempts']], 'left/right/far',*[sum(e['success'] for e in rows if e['policy']==mode and e['side']==j) for j in [-1,1,0]])
    for a,b in [('center','back'),('plain_safe','back_safe'),('wrong_safe','back_safe')]:
        u,v=[[e for e in rows if e['policy']==m and e['side']] for m in (a,b)]
        print(a,b,'diff',Counter(y['success']-x['success'] for x,y in zip(u,v)), 'wins',[(y['seed'],y['side']) for x,y in zip(u,v) if y['success']>x['success']])
    g=[]
    for d in G:
        for y in [-15,15]:
            for m in ['forward','back']:
                c=next((c for c in d['cases'] if c['yaw']==y and c['mode']==m),dict(reason='vision',k=None,labels=[]))
                g.append(dict(seed=d['seed'],yaw=y,policy=m,offset=c['k']*30 if c['k'] is not None else None,reason=c['reason'],labels='|'.join(c['labels'])))
    save('future_grip_v1',g)
    for m in ['forward','back']:
        print(m,Counter(e['reason'] for e in g if e['policy']==m),*[sum(e['reason']=='ok' for e in g if e['policy']==m and e['yaw']==j) for j in [-15,15]])
    print('grip changed',sum(a['offset']!=b['offset'] for a,b in zip(g[::2],g[1::2])))
if __name__=='__main__':report()
