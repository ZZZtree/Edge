from relation_rsi import *
import sys,random,time,os
sys.path.insert(0,str(ROOT.parents[1]))
from dualloop.brain import Brain
def cases():
 for x in map(json.loads,open(ROOT/'games.jsonl')):
  yield (x['group'],x['j'],'球','杯子' if x['kind']=='cup' else '盒子',x['order'],[(1,'球','covered_by',x['seen'])],not x['lost'],x['correct'])
 rng=random.Random(900129)
 for g in ['nested','transfer','handover','removed','cycle','stale']:
  for i in range(8 if g in ['nested','transfer','handover'] else 3):
   a=list(range(1,5));rng.shuffle(a)
   s=i%4+1;t=s%4+1
   obj='钥匙';holder='行李箱'
   edges=[(1,obj,'inside','小袋'),(2,'小袋','inside',s)];end=s
   if g=='transfer':edges.append((3,'小袋','inside',t));end=t
   if g=='handover':holder='机器人';edges=[(1,obj,'carried_by',s),(2,obj,'carried_by',t)];end=t
   if g=='removed':edges.append((3,obj,'removed',None))
   if g=='cycle':edges.append((3,'小袋','inside',obj))
   if g=='stale':edges.append((1,'小袋','inside',t))
   yield g,i,obj,holder,a,edges,True,a.index(end)+1 if g in ['nested','transfer','handover'] else 0
def ask(mode,obj,h,a,edges,valid):
 sysmsg='你是桌游机器人，只输出当前位置编号或问号。'
 game=edges[0][2]=='covered_by';s=edges[0][3]
 grammar='root ::= ['+'12345'[:len(a)]+'?]'
 if not valid:return '?'
 if mode=='R':
  p=mem.lookup('locate_hidden',a,edges,obj,valid)
  if p is None:return '?'
  mode,s=p
 if mode=='M':
  text=f'{obj}在标签{s}的{h}下面。' if game else f'{obj}由标签{s}的{h}携带。'
  text+='视觉记录如下。'+''.join(f'当前位置{i+1}是标签{label}。' for i,label in enumerate(a))+f'标签{s}在当前位置几？'
 else:
  if game:text=f'{len(a)}个{h}从左到右编号1至{len(a)}。球放在第{s}位的{h}下。交换后从左到右依次是原来这些位置的容器：{a}。要拿起现在第几位的容器才能找到球？'
  else:
   text='按时间顺序：'+''.join(f'{src}转入{dst}。' for _,src,_,dst in edges)+f'{h}从左到右标签为{a}。{obj}现在位于第几位？'
  if mode=='D':sysmsg+=rule
  if mode=='U':
   sysmsg='选择工具。F=按起始容器身份查找现在位置，S=按原来位置直接拿，U=无法判断。只输出一个字母。'
   grammar='root ::= [FSU]'
 return str(b(dict(system=sysmsg,text=text,grammar=grammar))).strip()
rule=json.loads((ROOT/'experience.json').read_text())['rule']
mem=Memory();b=Brain()
try:
 with open(ROOT/'answers.jsonl','w') as f:
  for g,i,obj,h,a,edges,valid,y in cases():
   modes=list('BDUR' if obj=='球' else 'BR' if y else 'R')
   random.Random(i+77).shuffle(modes)
   for mode in modes:
    t=time.monotonic();raw=ask(mode,obj,h,a,edges,valid);ms=round((time.monotonic()-t)*1000,1)
    z=a.index(edges[0][3])+1 if raw=='F' else edges[0][3] if raw=='S' else int(raw) if raw.isdigit() else 0
    print(json.dumps(dict(group=g,j=i,mode=mode,raw=raw,decision=z,expected=y if valid else 0,ms=ms,order=a,edges=edges),ensure_ascii=False),file=f,flush=True)
   print(g,i)
finally:b.close()
