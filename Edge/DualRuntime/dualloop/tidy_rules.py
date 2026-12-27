"""Unordered inventory -> goal sides -> route graph for the fixed tabletop fixtures."""
from .brain import Brain
from .tidy_run import run,DATA
import os,json,sys,time,random
def main():
    root=DATA/sys.argv[1];root.mkdir()
    os.environ.update(DUAL_STD_LOG=str(root/'brain.log'),DUAL_REQ_LOG=str(root/'requests.jsonl'))
    b=Brain()
    try:
        for seed in [42,87,204]:
            items={'p00':'左边蓝色短柱甲','p01':'右边绿色短柱甲','p10':'左边蓝色短柱乙','p11':'右边绿色短柱乙','t0':'右边橙色长杆','t1':'左边橙色长杆'}
            keys=list(items);random.Random(seed).shuffle(keys)
            text='把蓝色短柱放到左侧区，绿色短柱放到右侧区，两根橙色长杆各自交换到对面。物品顺序为：'+'，'.join(items[k] for k in keys)
            t=time.monotonic()
            mapping={}
            for k in keys:
                kind=items[k][2:6]
                if kind not in mapping:
                    mapping[kind]=b(dict(system="抽取指令中指定类别的收纳规则。目标是左侧区输出左，目标是右侧区输出右，交换到对面输出换。只输出一个字。",
                        text=text.split('物品顺序')[0]+"只查询这一类："+kind+"。该类别对应哪条规则？",
                        grammar='root ::= "左" | "右" | "换"')).strip()
            code=''.join(('右' if items[k][0]=='左' else '左') if mapping[items[k][2:6]]=='换' else mapping[items[k][2:6]] for k in keys)
            actions={}
            for k,d in zip(keys,code):
                src=items[k][0]
                actions[k]=src if src==d else src+'交'+d
            valid=actions==dict(p00='左',p01='右',p10='左',p11='右',t0='右交左',t1='左交右')
            row=dict(mapping=mapping,seed=seed,text=text,code=code,actions=actions,valid=valid,elapsed=time.monotonic()-t)
            print(row,flush=True)
            with (root/'plan.jsonl').open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
    finally:b.close()
    for row in map(json.loads,(root/'plan.jsonl').open()):
        if row['valid']:
            run(root,row['seed'],2,False,1,0)
            break
if __name__=='__main__':main()
