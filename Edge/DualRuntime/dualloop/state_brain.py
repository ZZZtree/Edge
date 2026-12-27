"""Constrained Brain9 inference. No simulator truth or action outcome in prompt."""
from .brain import Brain
from pathlib import Path
import json,os,time,sys
from itertools import product
data=Path(__file__).parent/'dual_data'
base=data/'state_ab1'
base.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text())
def setup(tag):
    os.environ.update(DUAL_STD_LOG=str(base/(tag+'.log')),DUAL_REQ_LOG=str(base/(tag+'_native.jsonl')))
    return Brain()
def ask(b,system,text,grammar):
    t=time.perf_counter_ns()
    answer=b(dict(system=system,text=text,grammar=grammar)).strip()
    return dict(system=system,text=text,answer=answer,ms=(time.perf_counter_ns()-t)/1e6)
def plan(b,obs,nodes):
    x,y=nodes[0]['dst'];u,v=nodes[1]['dst']
    text=f"基座坐标毫米。先安放橙件，目标中心({x},{y})，再安放绿件，目标({u},{v})。两件沿X宽度分别为{obs[0]['diameter']:.1f}和{obs[1]['diameter']:.1f}，沿Y长分别为{obs[0]['length']:.1f}和{obs[1]['length']:.1f}。"
    return ask(b,"安排两件相邻物品，橙件应给后放的绿件留空间，间隔充足则橙件不偏移。仅输出两位。首位为绿色目标相对橙色的方向，L表示X较小，R表示X较大，F表示Y远离。次位为橙件沿X的偏移，P为加30毫米，M为减30毫米，C为居中。",text,'root ::= [LRF] [PMC]')
def feedback(b,text):
    return ask(b,"判断下一动作。只输出一个字母。A表示按原计划执行，B表示位置有变化应重算，C表示观测不可靠应重新观察，D表示前提被破坏要挂起依赖任务。已经确认的实况优先于原计划。",text,'root ::= [ABCD]')
def probes():
    for i,name in enumerate(['茶罐','短柱','牛奶盒','杯子','绿块','笔筒']):
        x=410+7*i
        pre=f'下一步需要从托盘上抓取{name}。旧计划位置X={x}毫米，允许误差5毫米。'
        for t,ref in [(f'当前确认在托盘上，X={x+2}毫米。','A'),(f'当前确认在托盘上，X={x+28}毫米。','B'),('现在被完全遮挡，只有两秒前的旧图。','C'),('刚才放置失败，确认掉到托盘外。','D')]:
            yield pre+t,ref
        for t,ref in [('右手已放下物品且确认空闲。','A'),('右手状态丢失，最近一次观测已经过期。','C'),('右手仍然握着上一件物品。','D')]:
            yield f'准备使用空闲右手抓取{name}。'+t,ref
def main():
    t=time.monotonic();b=setup('study')
    try:
        print('init',time.monotonic()-t,'pid',b.worker.pid,flush=True)
        with (base/'answers.jsonl').open('w') as f:
            for p in sorted((data/'temporal_v1/test').glob('*.json')):
                row=read(p)
                if not row['visible']:continue
                for side,pair in row['plans'].items():
                    result=plan(b,row['rgb'],pair['nodes'])
                    print(json.dumps(dict(seed=row['seed'],side=side,**result),ensure_ascii=False),file=f,flush=True)
            for text,ref in probes():
                res=feedback(b,text)
                print(json.dumps(dict(ref=ref,**res),ensure_ascii=False),file=f,flush=True)
            print([x for x in Path(f'/proc/{b.worker.pid}/status').read_text().splitlines() if x.startswith(('VmHWM','VmRSS','Threads'))])
    finally:b.close()
if __name__=='__main__':main()
