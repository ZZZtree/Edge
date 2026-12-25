import csv,json,collections,zipfile
from pathlib import Path
d=Path('results');out=Path.home()/'Downloads'
def read(k):return list(map(json.loads,(d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()))
def line(a):return '|'+ '|'.join(map(str,a))+'|'
K=['choices','hint','rule'];titles=['手势定义','增加粗细原则','粗细原则与字母选项']
L=['# MotionRuntime 12 · 只判断手势','',
'在 Orin 上使用 Qwen3.5-9B Q4_K_M，关闭思考，贪心解码。仅使用文字，默认桌面无遮挡，可从侧面接近。侧握定义为掌心贴侧面并与手指包覆，两指捏定义为拇指和食指指腹对夹。没有指定任何物品的答案，不含定位、动作编排或物理抓取。','',
'每种协议各 76 个请求。16 件物品分别只给名称、给名称形状和尺寸，再测试六种直径的等高圆柱。每个输入交换选项顺序。前两组用中文手势名，第三组改为 A/B 映射，同时缩短提示。下表两列分别为侧握在前和两指捏在前时选到的手势。顺序一致不代表判断正确。','']
with (out/'MotionRuntime-12.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['协议','条件','物品','输入描述','侧握在前','两指捏在前','是否一致'])
 for k,title in zip(K,titles):
  a=read(k);assert len(a)==76
  print(title,collections.Counter(v['answer'] for v in a))
  b=[(x,y) for x,y in zip(a[:38],a[38:])]
  assert all(x['desc']==y['desc'] for x,y in b)
  L+=['## '+title,'',f"选侧握 {sum(v['answer']=='侧握' for v in a)}/76，交换选项后一致 {sum(x['answer']==y['answer'] for x,y in b)}/38。",'','|描述|侧握在前|两指捏在前|','|---|---|---|']
  for x,y in b:
   t=[x['desc'],x['answer'],y['answer']]
   w.writerow([title,x['kind'],x['name']]+t+[t[1]==t[2]])
   L.append(line(t))
   if x['name'] in ['口红','饮料罐','铅笔'] or x['kind']=='同形':print(*t)
  L+=['']
(out/'MotionRuntime-12.md').write_text('\n'.join(L),encoding='utf8')
z=out/'MotionRuntime-12.zip'
with zipfile.ZipFile(z,'w',8) as pack:
 for k in ['*.py','*.sh','results/*.jsonl']:
  for p in Path('.').glob(k):pack.write(p)
 for suf in ['md','csv']:
  p=out/('MotionRuntime-12.'+suf);pack.write(p,p.name)
assert zipfile.ZipFile(z).testzip() is None
