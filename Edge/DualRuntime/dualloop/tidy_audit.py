"""Post-hoc physics audit, nearest recorded frame (40 ms) only."""
from .tidy import *
import csv
def audit(path):
    r=json.loads((path/'result.json').read_text())
    w=setup(r['seed'],r['cols'],r.get('mixed',False),r.get('span'))
    frames=np.load(path/'replay.npz')['q']
    v={}
    for event in r['trace']:
        name=event['label']
        if not name.startswith('t'):continue
        key,stage=name.split('_')
        if stage not in ('lift','back','alone','carry','done'):continue
        i=max(0,min(len(frames)-1,round(event['tick']/40)-1))
        w.d.qpos[:]=frames[i];mj.mj_forward(w.m,w.d)
        obj='object' if key=='t0' else key
        other=[]
        for a,b in w.d.contact.geom:
            pair=[w.geoms[a],w.geoms[b]]
            if obj in pair:other.append(pair[1-pair.index(obj)])
        state=''.join(s for s in 'lr' if any(k.startswith(s+'_') for k in other))
        if 'table' in other:state+='T'
        v[name]=state
    target={}
    for k in range(r['cols']):
        src,dst=('r','l') if k==0 else ('l','r')
        for stage,state in zip(['lift','back','alone','carry','done'],[src,'lr',dst,dst,'T']):
            target['t%d_%s'%(k,stage)]=state
    dist=[x['dist'] for x in r['verdict'].values()]
    row=dict(run=str(path.relative_to(DATA)),wall=r['wall'],sim=r['sim'],max_mm=max(dist),within30=sum(x<=30 for x in dist),n=len(dist),complete45=r['ok'],complete30=r['ok'] and max(dist)<=30,contacts=v,verified=v==target,error=r.get('error'))
    print(row,flush=True)
    return row
if __name__=='__main__':
    for group in sys.argv[1:]:
        rows=[audit(p.parent) for p in sorted((DATA/group).glob('*/result.json'))]
        if rows:
            with (DATA/group/'audit.csv').open('w') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
