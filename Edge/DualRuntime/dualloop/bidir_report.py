import csv,json,statistics
from pathlib import Path
from collections import Counter
base=Path(__file__).parent/'dual_data'/'bidir_v1'
def get(name):return json.loads((base/(name+'.json')).read_text())
def report():
    data=[];detail=[]
    for s in range(16100,16120):
        if not all((base/f'{s}_A{k}.json').exists() for k in range(4)):continue
        solo=get(f'{s}_solo')
        group=[get(f'{s}_A{k}') for k in range(4)]
        if s<16112:
            ref=get(f'../actor_chain/{s}_actor_rgb')
            assert [x['status'] for x in ref['steps']]==[x['status'] for x in group[0]['steps']]
        for k,d in enumerate(group):
            assert d['specs']==group[0]['specs']
            steps=d['steps'];assert len(steps)==4
            for i,r in enumerate(steps):
                assert (r['status']=='blocked')==(i>=2 and steps[i-2]['status']!='done')
                if r['status']=='done':assert r['err']<=45
                detail.append(dict(seed=s,mode='A'+str(k),node=i,depends=i-2 if i>=2 else '',solo='|'.join(solo[i]),status=r['status'],previews='|'.join(r['labels']),error_mm=r.get('err',''),yaw_deg=r.get('yaw',''),delta_mm=str(r.get('delta','')),lookahead=str(r['checks'])))
            ok=[int(r['status']=='done') for r in steps]
            data.append(dict(seed=s,mode='A'+str(k),split='old' if s<16112 else 'new',eligible=int(all('ok' in x for x in solo)),first=sum(ok[:2]),next=sum(ok[2:]),nodes=sum(ok),complete=int(d['complete']),previews=sum(len(r['labels']) for r in steps),ik_fail=sum(r['labels']==['ik','ik'] for r in steps),changed=sum('aim' in r and r['aim']!=[420+120*i,300] for i,r in enumerate(steps[:2])),checks=sum(len(r['checks']) for r in steps),sec=round(d['seconds'],3)))
    if not data:return
    for name,rows in [('chains',data),('nodes',detail)]:
        with (base/(name+'.csv')).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for m in ['A0','A1','A2','A3']:
        part=[r for r in data if r['mode']==m]
        print(m,len(part),*[sum(r[key] for r in part) for key in ['first','next','nodes','complete','previews','ik_fail','changed','checks']],round(statistics.median(r['sec'] for r in part),2),'success',[r['seed'] for r in part if r['complete']])
        for sub in ['eligible','new']:
            v=[r for r in part if (r['eligible'] if sub=='eligible' else r['split']=='new')]
            print(sub,len(v),sum(r['nodes'] for r in v),sum(r['complete'] for r in v))
if __name__=='__main__':report()
