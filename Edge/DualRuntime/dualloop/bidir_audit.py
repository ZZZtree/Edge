"""Paired checks and cohort analysis of a completed simulation run."""
from .bidir_report import *
from hashlib import sha256
def audit():
    report()
    cells={}
    for s in range(16100,16120):
        cells[s]=[get(f'{s}_A{k}') for k in range(4)]
        for d in cells[s]:
            assert all(t['status'] in ('preview','done','blocked','vision') for t in d['steps'])
            assert d['complete']==(all(t['status']=='done' for t in d['steps']) and max(d['final'])<=45)
            for i,t in enumerate(d['steps']):
                assert len(t['labels'])<=2
                if t.get('aim') and i<2 and t['aim']!=[420+120*i,300]:
                    assert d['mode'] in (2,3)
                    assert t['checks'][-1]['reachable'] and not t['checks'][0]['reachable']
        if s<16112:
            original=get(f'../actor_chain/{s}_actor_rgb')
            assert all(abs(a-b)<1e-4 for a,b in zip(original['final'],cells[s][0]['final']))
    for i,j in [(0,1),(0,2),(0,3),(1,3)]:
        outcome=Counter();movements=Counter()
        for s,group in cells.items():
            a,b=group[i],group[j]
            outcome[int(b['complete'])-int(a['complete'])]+=1
            for x,y in zip(a['steps'],b['steps']):
                movements[int(y['status']=='done')-int(x['status']=='done')]+=1
        print(i,j,'paired chain',dict(outcome),'node',dict(movements))
    for m in [0,1,2,3]:
        counts=Counter()
        for s,group in cells.items():
            for t in group[m]['steps'][2:]:
                counts[t['status'] if t['status']!='preview' else '|'.join(t['labels'])]+=1
        print(m,dict(counts))
    paths=[base.parent/'actor_net'/'actor.onnx']+list(base.parent.parent.glob('bidir*.py'))+[base.parent.parent/'actor_chain_motion.py']
    (base/'hashes.json').write_text(json.dumps({p.name:sha256(p.read_bytes()).hexdigest() for p in paths},indent=2))
if __name__=='__main__':audit()
