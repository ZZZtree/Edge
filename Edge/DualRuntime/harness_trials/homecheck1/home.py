from pathlib import Path
import ast,json
from dualloop.brain import Brain
p=Path.home()/'portable/brain9/desk_pose/sort_ask.py'
prompt=next(n.value.value for n in ast.walk(ast.parse(p.read_text())) if isinstance(n,ast.Assign) and getattr(n.targets[0],'id',None)=='prompt')
b=Brain()
try:
 for names,qs in [('带把手的杯子',['把横放的杯子立起来放到托盘上','把杯子竖直放在蓝色托盘上','把横着的水杯扶正再放上托盘','把水杯放到托盘上','将水杯挂到挂钩上','把杯中的水倒进碗里']),('上衣、衣架',['把衣服挂到衣架上','把衣架上的上衣挂到晾衣杆上','把上衣叠好收进抽屉']),('绿色饮料罐、黄色细柱',['把绿色粗罐放到蓝色托盘上','把黄色细柱放进红色收纳盒','把饮料放到托盘，其他物品放入收纳盒'])]:
  for q in qs:
   print(q,b(dict(system=prompt,text='物品列表：'+names+'。用户：'+q,grammar='root ::= '+' '.join(['[盘盒立留拒]']*len(names.split('、'))))),flush=True)
finally:b.close()
