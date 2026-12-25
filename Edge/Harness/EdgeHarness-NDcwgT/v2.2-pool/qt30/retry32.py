from desk32 import *
import desk32 as d
labels=dict(zip(ops,['打开抽屉','放到左槽A','放到右槽B','放进抽屉D','完成','停止','抓咖啡','抓麦片','抓茶叶']))
rev={v:k for k,v in labels.items()}
d.grammar=grammar.split(' "|" (')[0]+' "|" ("empty" | "C" | "M" | "T") "|" ("yes" | "no") "|" ('+' | '.join(json.dumps(x,ensure_ascii=False) for x in rev)+')'
d.system=system+"""动作字段改用中文动作全名。抽屉开度大于450mm表示open，已打开严禁重复打开。contacts中l和r同时存在表示正拿着该物，立刻按用户指定目的地放置。空手时只抓仍在数字位置的物品。全部在目标位置且空手才算完成。"""
for k in range(8):
 for s in range(3):
  src=root/f'ref32{s}'/f'{s}-{k}.json'
  if not src.exists():continue
  a=json.loads(src.read_text())
  msg=a['msg']
  if sys.argv[2]=='rgb':msg=msg.split('。传感器')[0]
  ans,ms,tim=ask(src.with_suffix('.jpg'),msg)
  g=ans.split('|')
  res=dict(msg=msg,raw=ans,ms=ms,tim=tim,state=g[:-1]==a['truth'],action=rev[g[-1]] in a['valid'])
  print(src.stem,a['truth'],a['valid'],ans,res['action'])
  (out/src.name).write_text(json.dumps(res,ensure_ascii=False))
