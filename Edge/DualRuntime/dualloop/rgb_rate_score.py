"""Post-hoc verification only. Official all-pass flag is unchanged."""
import csv,json,sys
from .tidy import setup,DATA,np,mj
root=DATA/sys.argv[1]
def score(row):
    if 'run' not in row:return row
    r=json.loads((root/row['run']/'result.json').read_text())
    w=setup(r['seed'],2,span=r['span'],rgb=True)
    q=np.load(root/row['run']/'replay.npz')['q']
    ev={e['label']:e for e in r['events']}
    def load(i):
        w.d.qpos[:]=q[i]
        mj.mj_forward(w.m,w.d)
    def touching(k):
        name='object' if k=='t0' else k
        return [b if a==name else a for i,j in w.d.contact.geom for a,b in [(w.geoms[i],w.geoms[j])] if name in (a,b)]
    out={k:row.get(k) for k in ('seed','span','run','ok','error')}
    out['labels']=len(ev)
    for k in ('t0','t1'):
        src,dst=('r','l') if k=='t0' else ('l','r')
        expected={'lift':src,'back':'lr','alone':dst,'carry':dst}
        out[k+'_started']=int(k+'_table' in ev)
        out[k+'_release']=int(k+'_alone' in ev)
        states=[]
        for label in expected:
            if k+'_'+label not in ev:break
            load(max(0,round(ev[k+'_'+label]['tick']/40)-1))
            contacts=touching(k)
            states.append(''.join(s for s in 'lr' if any(a.startswith(s+'_') for a in contacts))+('T' if 'table' in contacts else ''))
        out[k+'_states']='/'.join(states)
        out[k+'_verified']=int(states==list(expected.values()))
    load(-1)
    for k,goal in w.goals.items():
        contacts=touching(k);pos=np.array(w.pos(k))
        dist=np.linalg.norm(pos[:2]-goal)
        done=k+'_done' in ev if k.startswith('t') else ('p'+k[1]+'0_done') in ev
        if r.get('scores'):
            out[k]=int(r['scores'][k][1])
        else:
            load(max(0,len(q)-10))
            stable=np.linalg.norm(np.subtract(w.pos(k),pos))<3
            load(-1)
            out[k]=int(done and dist<=45 and 'table' in contacts and not any(a.startswith(('l_','r_')) for a in contacts) and stable)
    return out
rows=[]
for row in map(json.loads,(root/'rows.jsonl').open()):
    f=root/(str(row['seed'])+'-'+str(row['span'])+'.audit.json')
    if not f.exists():f.write_text(json.dumps(score(row)))
    rows.append(json.loads(f.read_text()))
if rows:
    with (root/'audit.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
for r in sorted(rows,key=lambda a:(a['seed'],a['span'])):
    print(r['seed'],r['span'],r['ok'],r['error'],[r[k] for k in ('p00','p01','p10','p11','t0','t1')],r['t0_states'],r['t1_states'])
for subset in [15,25,None]:
    s=[r for r in rows if not subset or r['span']==subset]
    print(subset,len(s),{k:sum(r[k] for r in s) for k in ['ok','p00','p01','p10','p11','t0','t1','t0_started','t1_started','t0_release','t1_release','t0_verified','t1_verified']})
