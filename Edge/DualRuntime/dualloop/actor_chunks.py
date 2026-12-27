"""Replay verified actor parameters using normal and double-buffered chunk production."""
from .actor_shapes import world
from .actor_sim import DATA,trial,np,json,Action
from .actor_checks import accepted
import sys
base=DATA/'actor_net'
seed=int(sys.argv[1])
r=json.loads((base/f'eval_{seed}.json').read_text())
assert r['status']=='done'
w,o=world(seed)
a=Action(**r['actual']['a'])
runs=[]
for flag in [False,True]:
    b,q=trial(w,o,a,save=True,double=flag)
    assert accepted(b)
    ref=np.load(base/f'{seed}.npz')['q']
    np.testing.assert_allclose(q,ref,atol=1e-7,rtol=0)
    runs.append({k:b[k] for k in ('chunks','wait_ms','ms','err')})
print(seed,runs)
(base/'chunks.json').write_text(json.dumps(dict(seed=seed,runs=runs)))
