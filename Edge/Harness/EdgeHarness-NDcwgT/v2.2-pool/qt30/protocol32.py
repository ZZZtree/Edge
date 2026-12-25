from cleanup_view import *
from PIL import Image
import json,base64,time,urllib.request,fcntl,sys
from pathlib import Path
root=Path('/dev/shm/ehmini')

ops=['pull','A','B','D','done','stop',*'CMT']
def enum(words):return '('+' | '.join(map(json.dumps,words))+')'
grammar='root ::= ("open" | "closed") "|" ("empty" | "C" | "M" | "T") "|" ("yes" | "no") "|" '+enum(ops)
system="""桌面机器人。C红色咖啡圆罐 M橙色麦片纸盒 T绿色茶叶八角罐。左边两个收纳位从左到右A B，中间是待清理区，右侧D为抽屉。动作pull拉开空抽屉，C/M/T抓起对应物品并举高，A/B/D把当前手持物放入对应空位。先拉开抽屉，再逐个整理，顺序不限。双手共同夹一件，手里有物必须先放下。完成后done，不可行stop。仅回答当前抽屉状态open或closed|当前手持empty或C/M/T|是否全部完成yes或no|下一动作。"""
def ask(img,msg,mode):
 data=dict(messages=[dict(role='system',content=system if mode==1 else enhanced),dict(role='user',content=[dict(type='text',text=msg),dict(type='image_url',image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(img.read_bytes()).decode()))])],grammar=grammar if mode==1 else chinese,temperature=0,max_tokens=40,chat_template_kwargs=dict(enable_thinking=False))
 if mode==2:data['messages'][1]['content']=msg
 req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=90) as f:raw=json.load(f)
  return raw['choices'][0]['message']['content'].strip(),round(1000*(time.monotonic()-t)),raw['timings']

labels=dict(zip(ops,['打开抽屉','放到左槽A','放到右槽B','放进抽屉D','完成','停止','抓咖啡','抓麦片','抓茶叶']))
rev={v:k for k,v in labels.items()}
chinese=grammar.split(' "|" (')[0]+' "|" ("empty" | "C" | "M" | "T") "|" ("yes" | "no") "|" ('+' | '.join(json.dumps(x,ensure_ascii=False) for x in rev)+')'
enhanced=system+"""动作字段改用中文动作全名。抽屉开度大于450mm表示open，已打开严禁重复打开。contacts中l和r同时存在表示正拿着该物，立刻按用户指定目的地放置。空手时只抓仍在数字位置的物品。全部在目标位置且空手才算完成。"""