from crowded import *
def check(n):
    objects,bins,i,a=sample(n)
    r=dict(n=n,i=i,a=a)
    for mode in (['marked','raw'] if n%2 else ['raw','marked']):
        b=World(objects,bins,i)
        try:
            b.vision=mode
            t=run_one(b,a,'new')
            r[mode]=[t['ok'],t['stage'],t['sec'],[x['reason'] for x in t['trace']]]
        finally:b.close()
    return r
if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool:
        for r in pool.map(check,range(270,282)):print(json.dumps(r,ensure_ascii=False,default=float),flush=True)
