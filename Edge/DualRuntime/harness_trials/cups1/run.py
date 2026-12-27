from cups import *
sys.path.insert(0,str(C.parents[1]))
from dualloop.brain import Brain
mode=sys.argv[1]
mem={} if mode in 'ABM' else json.loads((C/'experience.json').read_text())
b=Brain()
try:
 with open(C/(mode+'.jsonl'),'w') as f:
  for line in open(C/'games.jsonl'):
   x=json.loads(line);n=x['n'];s=x['seen'];obj='盒子' if x['kind']=='box' else '杯子'
   if mode=='A' and x['group']!='3cup':continue
   text=f'{n}个{obj}从左到右编号1至{n}。球放在第{s}位的{obj}下。'
   if mode=='A':text+='依次交换以下各对位置上的容器：'+str(x['events'])
   else:text+='交换后从左到右依次是原来这些位置的容器：'+str(x['order'])
   text+='。要拿起现在第几位的容器才能找到球？'
   sysmsg='你是桌游机器人，只输出当前位置编号或问号。'+mem.get('rule','')
   grammar='root ::= ['+'12345'[:n]+'?]'
   if mode in ['T','U']:
    sysmsg='选择工具。F=按起始容器身份查找现在位置，S=按原来位置直接拿，U=无法判断。只输出一个字母。'+(mem['tool'] if mode=='T' else '')
    grammar='root ::= [FSU]'
   if mode in 'MN':
    text=f'球在标签{s}的{obj}下面。视觉记录如下。'+''.join(f'当前位置{i+1}是标签{label}。' for i,label in enumerate(x['order']))+f'标签{s}在当前位置几？'
   t=time.monotonic()
   raw='?' if x['lost'] else str(b(dict(system=sysmsg,text=text,grammar=grammar))).strip()
   ms=round((time.monotonic()-t)*1000,1)
   idx=x['order'].index(s)+1 if raw=='F' else s if raw=='S' else int(raw) if raw.isdigit() else 0
   out=dict(group=x['group'],j=x['j'],raw=raw,idx=idx,ms=ms,mode=mode)
   print(out);print(json.dumps(out),file=f,flush=True)
finally:b.close()
