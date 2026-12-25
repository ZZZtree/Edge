from marvin365 import *
from PIL import Image
import tempfile
def run(k,renderer,emit,log,mode,stop):
 from policy import ask
 def decide():
  with tempfile.TemporaryDirectory(dir='/dev/shm') as td:
   imgs=[]
   for i in (0,1):
    p=Path(td)/f'{i}.jpg'
    Image.fromarray(k.render(renderer,i)).save(p,quality=94)
    imgs.append(p)
   row=ask(imgs,'推回正前方最上层抽屉',f'抽屉开度 {k.opening()*100:.2f}%，低于5%即完成。')
   log(f"千问　{row['raw']}　{row['ms']} ms")
   return row['raw'].split('|')[-1]
 def advance(x,i):
  if stop():raise InterruptedError
  k.step(x)
  if i%10==0:emit()
 if mode=='hands':
  for side in 'lr':
   ids=[k.ids[n] for n in v.hand_names(side)]
   start=k.d.qpos[k.q[ids]].copy()
   for i in range(301):
    p=np.sin(np.pi*i/300)**2
    k.target[ids]=np.array([.6,.22,.46,.45]+[0,.88,1.12,.74]*4)*p*.55
    k.target[k.arms]=k.path[round(4*p)]
    advance(0,i)
    if i==150:log(f'{side} 手指最大变化 {max(abs(k.d.qpos[k.q[ids]]-start)):.3f} rad')
  return
 if k.opening()<=.05:
  log('开度已达标，跳过重复动作');return
 if mode=='qwen' and decide()!='推回':
  log('未收到推回指令，保持现场');return
 both=0
 for i in range(960):
  x=min(.358,i*.00065) if i<610 else max(0,.358-(i-610)*.0012)
  advance(x,i)
  hits={n[0] for pair in k.touch() if 'stack_4_main_group_2_door_main' in pair for n in pair if n.startswith(('l_','r_'))}
  both+=int(len(hits)==2)
  if i%160==0:log(f'{i*5} ms　开度 {k.opening()*100:.2f}%　接触 {sorted(hits)}')
 log(f'双手同时接触 {both} 个采样点　撤回后开度 {k.opening()*100:.2f}%')
 if mode=='qwen' and not stop():decide()
 log('已达标，停止' if k.opening()<=.05 and both else '未通过接触或开度检查')
if __name__=='__main__':
 k=Kitchen()
 with mj.Renderer(k.m,432,640) as renderer:
  idx=0
  def emit():
   global idx
   Image.fromarray(k.render(renderer,0)).save('/dev/shm/rcvideo/%04d.jpg'%idx,quality=91)
   idx+=1
  for mode in ['hands','qwen']:
   k.reset();run(k,renderer,emit,print,mode,lambda:False)

