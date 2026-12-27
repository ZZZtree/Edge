from .bimanual import *
def bench(name):
    base=DATA/name
    base.mkdir()
    b=Brain()
    try:
        for n in [43,47,*range(100,108)]:
            prompt={43:'先拿起罐子然后提起盒子',47:'只抓绿罐'}.get(n,['请把盒子和罐子一起拿起来','绿罐和蓝盒同步抬起'][n%2])
            r=run(b,'pair',n,prompt,base,span=30 if n<100 else 80)
            print(n,r['obs'],r['shift'],r['raw'],r.get('error','OK'),flush=True)
            with (base/'records.jsonl').open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
        for obs in ['左蓝盒右绿罐','左绿罐右蓝盒']:
            for prompt in ['拿起绿罐','把盒子提起来','请把蓝盒和绿罐一起拿起来','先抓罐子再提盒子','先提蓝盒再拿起罐子','拿起红球']:
                for free in [True,False]:
                    code,sec=ask(b,obs,prompt,free)
                    row=dict(obs=obs,prompt=prompt,free=free,code=code,sec=sec)
                    print(row,flush=True)
                    with (base/'planner.jsonl').open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
    finally:b.close()
if __name__=='__main__':bench(sys.argv[1])
