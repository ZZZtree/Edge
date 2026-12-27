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
            codes=[]
            for k in keys:
                codes.append(b(dict(system="根据整理指令推断当前一件物品的最终目标区域。仅输出目标区左或右。对面是当前所在侧的另一侧。",
                    text=text.split('物品顺序')[0]+"当前物品："+items[k][2:]+"。目前所在侧："+items[k][0]+"。最后放到哪侧？",
                    grammar='root ::= "左" | "右"')).strip())
            code=''.join(codes)
            actions={}
            for k,d in zip(keys,code):
                src=items[k][0]
                actions[k]=src if src==d else src+'交'+d
            valid=actions==dict(p00='左',p01='右',p10='左',p11='右',t0='右交左',t1='左交右')
            row=dict(seed=seed,text=text,code=code,actions=actions,valid=valid,elapsed=time.monotonic()-t)
            print(row,flush=True)
            with (root/'plan.jsonl').open('a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
    finally:b.close()
    for row in map(json.loads,(root/'plan.jsonl').open()):
        if row['valid']:
            run(root,row['seed'],2,False,1,0)
            break
if __name__=='__main__':main()
