import os
os.environ['REQUEST_LOG']='guided_asks.jsonl'
from pathlib import Path
import json,numpy as np
from brain.agent import Session
from edgeharness import backend as e
out=Path(__file__).parent/'results'
v=json.loads((out/'views.json').read_text())
A=np.array(v['A'])
mem=Session(out/'tools.sqlite')
sysmsg='你是机械手自主工具选择器，目标是定位物品并搬运。每次选一个工具。T看俯视，F看正面，S看侧面。至少两个有效视角才能定位。A预演侧握，B预演两指捏，E执行通过预演的手势，V验证搬运，X放弃。避免重复尝试。只回答字母。'
rows=[json.loads(l) for l in (out/'episodes.jsonl').read_text().splitlines()]
try:
 with (out/'guided.jsonl').open('w') as file:
  for r in rows:
   if r['g'] not in [2,5]:continue
   idx=r['idx'];mem.version+=1;mem.graph={};hist=[];seen=[];passed=None;executed=False;verified=False;pos=None
   obs=next(x for x in v['records'] if 6*x['i']+x['g']==idx)
   tools={('A' if s['skill']=='side_grasp' else 'B'):s['preview']['pass0'] for s in r['steps']}
   for k in range(9):
    state=f"物品{r['name']}，历史{','.join(hist)}，定位{pos is not None}，预演通过{passed}，已执行{executed}。下一工具"
    used={s[0] for s in hist}
    allowed=('V' if executed else 'E' if passed else ''.join(x for x in ('AB' if pos is not None else 'TFS') if x not in used))
    if not allowed:hist.append('X');break
    state+='，当前可选'+allowed
    t=e.ask(6,idx*10+k,sysmsg,state,'root ::= ['+allowed+']',None)
    mem.add(t,[k-1] if k else [])
    if t in 'TFS':
     j='FST'.index(t)
     if j==2 and idx%2==0:note='遮挡'
     else:
      if j not in seen:seen.append(j)
      note='有效'
      if len(seen)>=2:
       ids=[2*j+l for j in seen for l in [0,1]]
       m=A[ids];pos=np.linalg.lstsq(m[:,:3],np.ravel([obs['bb'][j] for j in seen])-m[:,3],rcond=None)[0].tolist()
    elif t in 'AB':
     if pos is None:note='尚未定位'
     elif t not in tools:note='无回放记录'
     elif tools[t]:passed=t;note='通过'
     else:note='失败'
    elif t=='E':
     executed=passed is not None and mem.valid(k)
     note='已执行' if executed else '拒绝'
    elif t=='V':
     verified=executed and r['ok'];note='完成' if verified else '未完成'
    else:hist.append(t);break
    hist.append(t+note)
    if verified:break
   print(json.dumps(dict(idx=idx,hist=hist,verified=verified,xyz=pos),ensure_ascii=False),file=file,flush=True)
finally:e.f.close();e.s.close();e.x.close()
