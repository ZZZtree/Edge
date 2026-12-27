from .actor_chain_report import report,base,Counter,csv,json
def main():
    report()
    def read(s,m):return json.loads((base/f'{s}_{m}.json').read_text())
    for mode in ('actor','fixed'):
        rescues=Counter();both=0;branches=0
        for s in range(16100,16112):
            r=read(s,mode);q=read(s,mode+'_rgb')
            assert r['specs']==q['specs']
            assert len(r['steps'])==len(q['steps'])==4
            assert r['steps'][:2]==q['steps'][:2]
            both+=all(t['status']=='done' for t in q['steps'][:2])
            for a,b in zip(r['steps'],q['steps']):
                if b.get('reacquired'):rescues[b['status']]+=1
                if b['i']>=2 and b['status']=='done':branches+=1
        print(mode,'both initial',both,'reacquired',rescues,'finished branches',branches)
    rows=json.loads((base/'ood.json').read_text())
    assert len(rows)==24
    with (base/'generalization.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['seed','shape','yaw_deg','status','fixed_previews','actor_previews'])
        import numpy as np
        for r in rows:
            rng=np.random.default_rng(r['seed'])
            rng.uniform(93,133);rng.uniform(30,42)
            angle=float(rng.choice([-1,1])*rng.uniform(12,30))
            w.writerow([r['seed'],r['kind'],round(angle,3),r.get('error','detected')]+['|'.join(r.get(m,[])) for m in ('fixed','actor')])
    for k in ['box','rod','capsule',None]:
        p=[x for x in rows if not k or k==x['kind']]
        print(k,len(p),sum('obs' in x for x in p),*[sum('ok' in x.get(m,[]) for x in p) for m in ['fixed','actor']])
if __name__=='__main__':main()
