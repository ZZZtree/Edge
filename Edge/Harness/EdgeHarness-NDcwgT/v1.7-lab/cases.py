import control,sys,time
from spatial import Free
from lid import Lid
STACK=[('pick','red'),('on','green'),('side_pick','green')]
UNDER=[('under','bottle')]
def run(s,cmds):
 for cmd in control.expand(s,cmds):
  print(cmd,flush=True)
  for _ in control.run(s,cmd):pass
 print('time',s.d.time,'steps',len(s.pred),'winners',[r['winner'] for r in s.pred])
 if isinstance(s,Lid):print(s.checked,s.pos(),s.xyz('lid'))
 else:print(s.lifted,s.drift,s.upper_hits,s.xyz('red'),s.xyz('green'))
if __name__=='__main__':
 for s,cmds in [(Free(),STACK+[('place','left')]),(Lid(),UNDER)]:
  try:run(s,cmds)
  except Exception as e:
   print(e,s.phase,s.pred[-1:] if s.pred else '',getattr(s,'drift',0),getattr(s,'gaps',0),getattr(s,'upper_hits',0))
   import traceback;traceback.print_exc()
