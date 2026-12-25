import control
from lid import Lid
from spatial import Free
from brain import Brain
if __name__=='__main__':
 b=Brain()
 try:
  b.start()
  for s,commands in [(Lid(),['拧开瓶盖，把盖子放到右托盘','夹住瓶盖，先不要拧开','旋开瓶盖','把紫色瓶子的盖子拧下来放到左托盘']), (Free(),['拿起红色块，逆时针旋转90度，再放到左托盘','把红色块放到绿色块上面','抓起蓝色罐子，握紧一点','拿起绿色块，顺时针转90度'])]:
   for text in commands:
    try:
     plan=b.plan(text,None,control.scene(s))
     print(text,plan,control.expand(s,plan),flush=True)
    except Exception as e:print('ERROR',text,e,b.last.get('raw'))
 finally:b.stop()
