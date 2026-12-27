from .bimanual import *
base=DATA/sys.argv[1]
base.mkdir()
b=Brain()
try:
    for seed in [107,43,47, *range(210,218)]:
        prompt={43:'先拿起罐子然后提起盒子',47:'只抓绿罐'}.get(seed,['同时提起蓝盒和绿罐','绿罐和蓝盒同步抬起'][seed%2])
        r=run(b,'pair',seed,prompt,base,span=30 if seed<100 else 80,free=True)
        print(seed,r['obs'],r['shift'],r['raw'],r.get('error','OK'),flush=True)
        with (base/'records.jsonl').open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
    for obs in ['左蓝盒右绿罐','左绿罐右蓝盒']:
        for prompt in ['拿起绿罐','把盒子提起来','请把蓝盒和绿罐一起拿起来','先抓罐子再提盒子','先提蓝盒再拿起罐子','拿起红球']:
            code,sec=ask(b,obs,prompt,True)
            row=dict(obs=obs,prompt=prompt,code=code,sec=sec)
            print(row,flush=True)
            with (base/'planner.jsonl').open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
finally:b.close()
