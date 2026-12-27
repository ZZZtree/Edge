"""Offline scoring only. Expected labels never enter model inputs."""
import json,csv,statistics
from pathlib import Path
p=Path(__file__).resolve().parent/'dual_data'
def load(k,file='records'):
    return [json.loads(s) for s in (p/f'cases{k}'/(file+'.jsonl')).read_text().splitlines()]
def match(x):
    l,r='左'+x['obs'][2],'右'+x['obs'][5]
    can,box=(l,r) if l.endswith('罐') else (r,l)
    return x['code'] in {'拿起绿罐':[can],'把盒子提起来':[box],
        '请把蓝盒和绿罐一起拿起来':[can+'并'+box,box+'并'+can],
        '先抓罐子再提盒子':[can+'后'+box],'先提蓝盒再拿起罐子':[box+'后'+can],
        '拿起红球':['停']}[x['prompt']]
def summarize():
    for k in [2,3,4]:
        for free in ([False,True] if k==2 else [True]):
            rows=[x for x in load(k,'planner') if x.get('free',True)==free]
            assert len(rows)==12
            print('plan',k,free,sum(map(match,rows)),len(rows),statistics.median(x['sec'] for x in rows))
    with (p/'runs.csv').open('w') as f:
        writer=csv.writer(f)
        writer.writerow(['batch','seed','scene','prompt','code','adapt','dag','ok','error','inference_s','wall_s','sim_s','run'])
        for k in range(1,6):
            rows=load(k)
            for x in rows:
                writer.writerow([k,x['seed'],x['obs'],x['text'],x['raw'],x['retarget'],bool(x.get('dag')),x['ok'],x.get('error',''),x['infer_s'],x['wall_s'],x['sim_s'],x['run']])
            for enabled in ([False,True] if k==1 else [True]):
                batch=[x for x in rows if x['retarget']==enabled and x['seed'] in [range(20,32),range(100,108),range(210,218),range(210,218),range(501,509)][k-1]]
                assert len(batch)==(12 if k==1 else 8)
                print('pair',k,enabled,'plans',sum('dag' in x for x in batch),'lift',sum(x['ok'] for x in batch),'total',len(batch))
if __name__=='__main__':summarize()
