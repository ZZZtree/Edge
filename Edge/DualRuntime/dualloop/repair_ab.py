"""Paired simulator ablation, using the exact recorded prompts and Qwen replies."""
from .rgb_rate import DATA,play,mp,ProcessPoolExecutor,as_completed,json,sys,os
def trial(mode,*args):
    os.environ['RGB_RECOVERY']=mode
    return play(*args)
def main():
    source=DATA/sys.argv[1]
    requests=[json.loads(line) for line in (source/'requests.jsonl').read_text().splitlines()]
    specs=json.loads((source/'specs.json').read_text())
    assert len(requests)==3*len(specs)
    modes=sys.argv[2:]
    for mode in modes:(DATA/(source.name+'_'+mode)).mkdir()
    with ProcessPoolExecutor(4,mp_context=mp.get_context('spawn')) as pool:
        pending={}
        for i,(seed,span) in enumerate(specs):
            q=[(dict(system=x['system'],text=x['user'],grammar=x['grammar']),x['raw']) for x in requests[3*i:3*i+3]]
            for mode in (modes if i%2 else modes[::-1]):
                dest=DATA/(source.name+'_'+mode)
                pending[pool.submit(trial,mode,dest,seed,span,q)]=dest
        for f in as_completed(pending):
            r=f.result()
            with (pending[f]/'rows.jsonl').open('a') as out:print(json.dumps(r),file=out)
            print('result',pending[f].name,r['seed'],r['span'],r['ok'],r['error'],flush=True)
if __name__=='__main__':main()
