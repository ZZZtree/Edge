"""Summarise paired changes, feasibility ceilings and the online checks."""
from .fusion_features import geometry
from collections import Counter
from pathlib import Path
import json,sys,csv,numpy as np
root=Path(__file__).parent/'dual_data'
def audit(path,online):
    summary=json.loads((path/'summary.json').read_text())
    split=summary['splits']
    assert sum(map(len,split.values()))==len(set(sum(split.values(),[])))==200
    scenes={s:json.loads((root/'fusion_v1'/f'{s}.json').read_text()) for s in sum(split.values(),[])}
    with np.load(path/'bank.npz') as b:
        np.testing.assert_allclose(b['g'],[geometry(scenes[s]['obs']) for s in split['train']])
        train=b['y'].sum(0)
        choice=int(train.argmax())
    audit={'train_best':choice,'train_counts':train.tolist()}
    for group,ids in split.items():
        y=np.array([[a['ok'] for a in scenes[s]['results']] for s in ids])
        assert y.shape==(len(ids),8)
        audit[group]=dict(failure_types=dict(Counter(a['label'] for s in ids for a in scenes[s]['results'])),
                          successes_per_scene=np.bincount(y.sum(1),minlength=9).tolist(),
                          best_fixed=int(y[:,choice].sum()),best_possible=int(y.max(1).sum()))
    results={}
    with (path/'eval.csv').open() as f:
        for row in csv.DictReader(f):results[int(row['seed']),row['method']]=row
    def col(m,v):return np.array([float(results[s,m][v]) for s in split['test']])
    audit['paired']={}
    for m in ['rule','frequency','knn','mlp']:
        d=col('fusion','first')-col(m,'first')
        boot=np.random.default_rng(371).choice(d,(5000,len(d))).mean(1)
        audit['paired'][m]=dict(win=int((d>0).sum()),loss=int((d<0).sum()),delta_ci=np.percentile(boot,[2.5,97.5]).tolist())
    audit['selected']=dict(Counter(results[s,'fusion']['order'].split()[0] for s in split['test']))
    if online:
        audit['online']={}
        for m in ['rule','frequency','fusion']:
            live=[]
            for seed in split['test'][:10]:
                r=json.loads((path/f'{seed}_{m}.json').read_text())
                original=scenes[seed]
                np.testing.assert_allclose(geometry(r['obs']),geometry(original['obs']),atol=1e-5)
                expected=list(map(int,results[seed,m]['order'].split()))
                assert r['status'] in ('done','no feasible plan within budget','live verification failed'),r
                for j,v in enumerate(r['previews']):
                    assert v['action']==expected[j]
                    assert v['ok']==original['results'][v['action']]['ok']
                if 'chosen' in r:assert r['previews'][-1]['ok']
                else:assert not any(x['ok'] for x in r['previews'])
                live.append(r)
            audit['online'][m]=dict(success=sum(r['ok'] for r in live),starts=sum('chosen' in r for r in live),
                                    previews=sum(len(r['previews']) for r in live))
    (path/'audit.json').write_text(json.dumps(audit,indent=2))
    print(path.name,audit['test'],audit['paired']['frequency'],audit.get('online'))
if __name__=='__main__':
    audit(root/sys.argv[1],True)
    audit(root/(sys.argv[1]+'_long'),False)
