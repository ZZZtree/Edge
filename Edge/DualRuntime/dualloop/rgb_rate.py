"""Held-out, paired layout benchmark: same Qt function, serial real model, parallel independent worlds."""
import os,sys,json,time,multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from .brain import Brain
from .tidy_gui import PROMPT,execute
from .dual_offset import DATA
def play(base,seed,span,requests):
    import cv2
    cv2.setNumThreads(1)
    it=iter(requests)
    def answer(req):
        expected,code=next(it)
        assert expected==req
        return code
    try:
        r=execute(answer,PROMPT,seed,span,base,lambda x:None,True)
        return dict(seed=seed,span=span,run=r['run'],ok=r['ok'],error=r.get('error'),scores=r.get('scores'))
    except Exception as e:return dict(seed=seed,span=span,error=repr(e),ok=False)
def main():
    base=DATA/sys.argv[1];base.mkdir()
    specs=[(n,s) for n in range(8201,8207) for s in [15,25]]
    (base/'specs.json').write_text(json.dumps(specs))
    os.environ.update(DUAL_STD_LOG=str(base/'brain.log'),DUAL_REQ_LOG=str(base/'requests.jsonl'))
    b=Brain()
    try:
        with ProcessPoolExecutor(4,mp_context=mp.get_context('spawn')) as pool:
            futures=[]
            for seed,span in specs:
                queries=[]
                for kind in ('蓝色短柱','绿色短柱','橙色长杆'):
                    req=dict(system='抽取指令中指定类别的收纳规则。目标是左侧区输出左，目标是右侧区输出右，交换到对面输出换。只输出一个字。',text=PROMPT+'只查询这一类：'+kind+'。该类别对应哪条规则？',grammar='root ::= "左" | "右" | "换"')
                    queries.append((req,b(req)))
                futures.append(pool.submit(play,base,seed,span,queries))
                print('queued',seed,span,[v for _,v in queries],flush=True)
            for f in as_completed(futures):
                result=f.result()
                with (base/'rows.jsonl').open('a') as out:print(json.dumps(result),file=out)
                print('result',result['seed'],result['span'],result['ok'],result['error'],flush=True)
    finally:b.close()
if __name__=='__main__':main()
