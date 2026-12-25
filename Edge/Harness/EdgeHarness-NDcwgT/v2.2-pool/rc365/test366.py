from actions import *
from PIL import Image
k=Kitchen(sys.argv[1])
out=Path('/dev/shm')/('vid'+k.task);out.mkdir(exist_ok=True)
with mj.Renderer(k.m,432,640) as renderer:
 idx=0
 def draw():
  global idx
  Image.fromarray(k.render(renderer)).save(out/f'{idx:04}.jpg',quality=92);idx+=1
 draw()
 for part in (['pick','place'] if k.task=='box' else ['full']):
  action(k,draw=draw,part=part)
  print('final',part,measure(k),k.touch())
