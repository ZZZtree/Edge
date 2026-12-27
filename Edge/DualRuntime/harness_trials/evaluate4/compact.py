from dualloop.brain import Brain
from pathlib import Path
import os,json
C=Path(os.environ['C'])
b=Brain()
try:
 with open(C/'compact.jsonl','w') as f:
  for r in map(json.loads,open(C/'diagnosis.jsonl')):
   if not r['context']:continue
   a=json.loads(r['input'])
   label={'lift':'试提','carry':'搬运','done':'放置',None:'无'}
   text='。'.join(label[v['phase']]+'预期'+v['expected']+'，实测'+v['observed'] for v in a['steps'])+'。首次偏差发生在'+label[a['first_deviation']]+'。'
   raw=b(dict(system='判断短柱搬运结果。A=试提未抓起，B=试提正常但搬运中脱落，C=正常到达目标区，D=无法判断。只报字母。',text=text,grammar='root ::= [ABCD]')).strip()
   print(r['seed'],r['truth'],raw,flush=True);print(json.dumps(dict(seed=r['seed'],truth=r['truth'],input=text,response=raw),ensure_ascii=False),file=f,flush=True)
finally:b.close()
