from learn import *
from contracts import summarize
from dualloop.brain import Brain
b=Brain()
try:
 with open(C/'diagnosis.jsonl','w') as f:
  for seed in (301,302,303,304):
   for mode in ('drop','clean','miss'):
    ref,ims,label=sample(seed,mode)
    a=summarize([(i,s,features(v,ref,435)) for i,(s,v) in enumerate(zip(('lift','carry','done'),ims))],2)
    for ctx in [False,True]:
     text=json.dumps(a if ctx else a['steps'][-1],ensure_ascii=False)
     raw=b(dict(system='判断短柱搬运结果。A=试提未抓起，B=试提正常但搬运中脱落，C=正常到达目标区，D=无法判断。只报字母。',text=text,grammar='root ::= [ABCD]')).strip()
     r=dict(seed=seed,context=ctx,truth=label,response=raw,ok=raw=={'miss':'A','drop':'B','placed':'C'}[label],input=text)
     print(seed,ctx,label,raw,flush=True);print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
finally:b.close()
