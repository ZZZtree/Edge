from crowded import *
for j,(name,w,h,color) in list(CAT.items()):
    CAT[j]=(name,round(.80*w),round(.87*h),color)
    sizes[j]=CAT[j][1:3]
def heldout():
    seen=set()
    for n in range(540,567):
        i=sample(n)[2]
        if i not in seen:
            seen.add(i);yield n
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
        for r in pool.map(test,heldout()):print(json.dumps(r,ensure_ascii=False,default=float),flush=True)
