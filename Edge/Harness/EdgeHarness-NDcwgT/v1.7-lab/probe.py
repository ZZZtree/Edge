from cases import *
from brain import Brain
b=Brain()
try:
 b.start()
 for s,phrases in [(Free(),['把红色方块放在绿色块上，再从侧面夹起绿色块','把红色方块放到绿色方块上面','从侧边夹取绿色方块','把红块放到绿块上，从侧边夹起绿块，一起放到左托盘']), (Lid(),['把瓶盖放到瓶子下面','抬起瓶身，把瓶盖垫在瓶底，再放下瓶身','拧开瓶盖，把盖子放到右托盘'])]:
  for t in phrases:
   try:print(t,control.expand(s,b.plan(t,None,control.scene(s))))
   except Exception as e:print(t,e,b.last)
finally:b.stop()
