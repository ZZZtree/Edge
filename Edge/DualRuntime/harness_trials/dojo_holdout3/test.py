from pathlib import Path
import os,sys,json,re,hashlib
C=Path(__file__).resolve().parent
sys.path.insert(0,str(C.parents[1]))
from dualloop.brain import Brain
assert hashlib.sha256((C/'frozen.json').read_bytes()).hexdigest()=='a7ffa6666e5824646e52e941db38a0f1d71d23df272c02331feee75059ac7a6f'
bank=json.loads((C/'frozen.json').read_text())
system=(C/'sys.txt').read_text()
grammar='root ::= step (" " step){0,23}\nstep ::= [左右] [抓提放插松转按接倾正挂] [甲乙丙丁戊己]'
rules=dict(turn='turn',relay='hand it over',attach='hang',tip='pour',pin='insert|plug|pegs',pile='stack',load='press.*lever',store='arrange|sort|basket|place|swap')
mode=sys.argv[1]
fix=json.loads((C/'guide.json').read_text()) if mode=='guided' else {}
b=Brain()
try:
 with open(C/(mode+'.jsonl'),'x') as f:
  for x in json.loads((C/'cases.json').read_text()):
   q=x['q'];i=x['i'];tags=[k for k,v in rules.items() if re.search(v,q.lower())][:2]
   hint=''.join('旧例('+k+') '+bank[k]+'。仅借鉴方式，代号不通用。' for k in tags) if mode!='base' else ''
   note=fix.get(str(i),'')
   text=hint+x['scene']+'。Task: '+q+('。复盘建议：'+note if note else '')
   ans=b(dict(system=system,text=text,grammar=grammar)).strip()
   print(i,ans,flush=True);print(json.dumps(dict(i=i,plan=ans,tags=tags,hint=note),ensure_ascii=False),file=f,flush=True)
finally:b.close()
