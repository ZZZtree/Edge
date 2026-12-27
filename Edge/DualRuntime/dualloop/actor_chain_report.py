from pathlib import Path
import json,csv,statistics
from collections import Counter
base=Path(__file__).parent/'dual_data'/'actor_chain'
def report():
    rows=[];runs={}
    for f in sorted(base.glob('161*.json')):
        d=json.loads(f.read_text());s=d['seed'];mode=d['mode']
        runs.setdefault(mode,{})[s]=d
        for r in d['steps']:
            i=r['i'];j=i%2
            assert r['status']=='blocked' if i>=2 and d['steps'][j]['status']!='done' else r['status']!='blocked'
            rows.append(dict(seed=s,policy=mode,node=i,depends=i-2 if i>=2 else '',item=r['item'],shape='rod' if (s+j)%2 else 'box',status=r['status'],preview='|'.join(r['labels']),error_mm=r.get('err',''),chain_ok=int(d['complete']),wall_sec=round(d['seconds'],3)))
    for m,group in runs.items():
        data=[x for x in rows if x['policy']==m]
        print(m,len(group),'complete',[s for s,d in group.items() if d['complete']],'median',round(statistics.median(d['seconds'] for d in group.values()),2))
        for a in [data,[x for x in data if x['node']<2],[x for x in data if x['node']>=2]]:
            print(Counter(x['status'] for x in a),'first',sum(x['preview'].startswith('ok') for x in a),'calls',sum(len(x['preview'].split('|')) for x in a if x['preview']))
        print('failure',Counter(x['preview'] for x in data if x['status']=='preview'))
        print('by shape',Counter(x['shape'] for x in data if x['status']=='done'))
        print('independent continued',sum(d['steps'][0]['status']!='done' and d['steps'][1]['status']=='done' for d in group.values()))
    for s in runs.get('actor',{}):
        if s in runs.get('fixed',{}):
            assert runs['actor'][s]['specs']==runs['fixed'][s]['specs']
    with (base/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
if __name__=='__main__':report()
