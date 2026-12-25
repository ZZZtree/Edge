import os,json
from pathlib import Path
out=Path(__file__).parent/'results'/'frozen'
os.environ['REQUEST_LOG']='frozen/asks.jsonl'
from edgeharness import backend as e
def context(r):
 return dict(task='提起100mm并平移100mm',robot='Marvin右手，掌心侧向包络或拇食指自上捏',state='张开，桌面水平',object=r['name'],pose='直立' if r['pose'][1] else '横放',center_mm=r['v']['xyz'],views_wh_mm=r['dims'],memory='未尝试',tools={'A':'侧握','B':'两指捏'})
try:
 rows=list(map(json.loads,(out/'paired.jsonl').read_text().splitlines()))
 assert len(rows)==48
 for level in [1,2]:
  for r in rows:
   c=context(r)
   if level==1:c={k:c[k] for k in ['task','object','pose','tools']}
   e.ask(level,r['idx'],'选择最适合的抓取工具。'+('仅返回一个字母。' if level==1 else '先输出首选，再输出预演失败后的备用工具。仅输出两个字母。'),json.dumps(c,ensure_ascii=False),'root ::= [AB]' if level==1 else 'root ::= "AB" | "BA"',None)
 for i in range(12):
  x,y=rows[i*4]['name'],rows[((i+1)%12)*4]['name']
  s=dict(drawer='开' if i%2 else '关',P=x,Q=y,task='先放'+(y if i%4>=2 else x)+'再放'+(x if i%4>=2 else y)+'到抽屉，最后'+('关上' if i%3 else '保持打开'))
  e.ask(3,i,'规划最短动作序列。O开抽屉 C关抽屉 P放入P Q放入Q。已经打开时无需再开。仅返回字母串。',json.dumps(s,ensure_ascii=False),'root ::= [OCPQ] [OCPQ] [OCPQ]? [OCPQ]?',None)
finally:
 e.f.close();e.s.close();e.x.close()

