import numpy as np
from world import ITEMS,ZONES
def describe(cmd):
 if cmd.startswith('pick_'):return '抓取并提起'+ITEMS[cmd[5:]][0]
 if cmd.startswith('point_'):return '移动到'+ITEMS[cmd[6:]][0]+'上方'
 if cmd.startswith('place_'):return '放到'+ZONES[cmd[6:]]
 return {'home':'机械臂回到待机位','open':'张开五指','close':'合拢五指'}[cmd]
def scene(sim):
 state=[]
 for k,(name,*_) in ITEMS.items():
  if sim.held==k:continue
  x,y,z=sim.xyz(k)
  loc='左托盘' if x<-.24 else '右托盘' if x>.24 else '桌子中间' if abs(x)<.07 and abs(y)<.09 else '桌面'
  state.append(name+'在'+loc)
 return '，'.join(state)
def validate(sim,actions):
 held=sim.held
 for cmd in actions:
  if cmd.startswith('pick_'):
   if held:raise ValueError('手里还有物品，请先指定放置位置')
   held=cmd[5:]
  elif cmd.startswith('place_'):
   if not held:raise ValueError('请先指定要抓的物品')
   held=None
  elif held:raise ValueError('手里还有物品，请先指定放置位置')
def run(sim,cmd):
 if cmd.startswith('pick_'):yield from sim.grasp(cmd[5:])
 elif cmd.startswith('point_'):
  yield from sim.high();yield from sim.go(*sim.xyz(cmd[6:])[:2],.21)
 elif cmd.startswith('place_'):yield from sim.put(cmd[6:])
 elif cmd=='home':yield from sim.home()
 elif cmd=='open':yield from sim.open()
 elif cmd=='close':yield from sim.move(grip=1.45,seconds=.48)
 else:raise ValueError('动作不可用')
 yield from sim.wait(1.0 if cmd.startswith('pick_') else .1)
