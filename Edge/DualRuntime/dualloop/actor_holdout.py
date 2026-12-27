"""Fixed paired baselines plus disjoint per-hand elite updates. Training labels only."""
from .actor_sim import *
FIXED=[Action(1,0,-5,-5,0,0,.08,.09),Action(1,0,0,-4,0,0,.10,.12),Action(0,0,0,-4,0,0,.10,.12)]
def memory():
    return [json.loads(p.read_text()) for p in sorted((DATA/'actor_pilot').glob('*.json'))]
def feat(o):return np.array([o['diameter']/4,o['length']/35,o['x']/75,o['y']/45])
def prior(o,pinch):
    pool=[]
    for h in memory():
        d=np.linalg.norm(feat(h['obs'])-feat(o))
        if d<.00001:continue
        for a in h['results']:
            if a['ok'] and a['a']['pinch']==pinch:pool.append((d,a))
    pool.sort(key=lambda t:t[0])
    if not pool:return vector(FIXED[0 if pinch else 2])
    return np.average([vector(Action(**a['a'])) for d,a in pool[:6]],axis=0,weights=[1/(d+.1) for d,a in pool[:6]])
def search(args):
    base,r=args
    cool();s=r['seed'];dest=base/f'{s}.json'
    if dest.exists():return
    w,o=make(s);assert abs(o.x-r['obs']['x'])<.01
    results=[]
    rng=np.random.default_rng(s+1459)
    def test(a,stage):
        init=w.d.qpos.copy()
        b=trial(w,o,a);b['stage']=stage;results.append(b)
        assert np.array_equal(w.d.qpos,init)
        return b
    fixed=json.loads((DATA/'actor_v1'/f'{s}.json').read_text())['results'][:3]
    if s>=13140:
        for p in (1,0):
            mu=prior(vars(o),p)
            std=np.array([3.,5.,1.35,2.,5.,.03,.04])
            elite=[b for b in fixed if b['a']['pinch']==p]
            for i in range(2):
                probes=[test(bounded(p,rng.normal(mu,std)),'cem'+str(i)) for _ in range(2)]
                elite=sorted(elite+probes,key=lambda b:-b['reward'])[:2]
                x=np.stack([vector(Action(**b['a'])) for b in elite])
                mu=x.mean(0);std=np.maximum(std*.55,x.std(0))
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(seed=s,obs=vars(o),results=results)))
    tmp.rename(dest)
    print(s,''.join(str(b['ok']) for b in results),flush=True)
if __name__=='__main__':
    base=DATA/sys.argv[1];base.mkdir(exist_ok=True)
    rows=list(scenes())
    assert len(rows)==64
    with ProcessPoolExecutor(10) as pool:list(pool.map(search,[(base,r) for r in rows if r["seed"]>=13140]))
