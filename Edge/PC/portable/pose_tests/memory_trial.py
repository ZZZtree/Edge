from crowded import *
def test(n):
    objects,bins,i,a=sample(n)
    r=dict(n=n,i=i,a=a)
    for mode in ['memory','fusion']:
        b=World(objects,bins,i)
        try:
            b.vision='raw';b.remember=True
            if mode=='fusion':
                # Replay neural estimate only for the identical initial RGB-D simulation.
                v=next(x for x in map(json.loads,Path(__file__).with_name('pose_eval.jsonl').open()) if x['n']==n)
                if 'xyz' in v:b.refine=lambda frames,o:dict(o,xyz=v['xyz'])
            t=run_one(b,a,'new')
            r[mode]=[t['ok'],t['stage'],t['sec'],[x['reason'] for x in t['trace']]]
        finally:b.close()
    return r
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        for r in pool.map(test,range(270,282)):print(json.dumps(r,ensure_ascii=False,default=float),flush=True)
