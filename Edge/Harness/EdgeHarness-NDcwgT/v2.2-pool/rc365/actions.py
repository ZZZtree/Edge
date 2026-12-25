from rig import *
def measure(k):
 d=k.d
 if k.task=='box':return d.body('parcel').xpos.copy()
 if k.task=='fridge':return np.degrees(d.joint(fridge+'_joint').qpos.copy())
 return np.array([k.opening()*100])
def action(k,log=print,draw=lambda:None,stop=lambda:False,part='full'):
 task=k.task
 name=dict(box='parcel',fridge=fridge,drawer=drawer,push=drawer)[task]
 seq=[(0,0,0,0,0)]
 if task=='push':
  seq.extend([(570,0,.358,0,0),(630,0,.358,0,0),(960,0,0,0,0)])
 else:
  seq.extend([(270,20,0,0,0),(355,20,0,0,0)])
  if task=='box':
   seq.extend([(580,42,0,0,.12),(930,42,0,.33,.12),(1180,20,0,.33,0),(1390,0,0,.33,0),(1620,0,0,.33,.22),(1760,0,0,.33,.22)])
  else:
   v=-.314 if task=='drawer' else .625
   seq.extend([(920,20,v,0,0),(1010,20,v,0,0),(1220,0,v,0,0),(1320,0,v,0,0)])
 if part=='pick':seq=seq[:4]
 if part=='place':seq=seq[3:]
 if task=='fridge':seq.append((1450,0,v,0,0))
 both=0;peak=0
 for pre,nxt in zip(seq,seq[1:]):
  for i in range(pre[0]+1,nxt[0]+1):
   if stop():raise InterruptedError()
   p=(i-pre[0])/(nxt[0]-pre[0]);p=p*p*(3-2*p)
   j,u,s,z=np.array(pre[1:])*(1-p)+np.array(nxt[1:])*p
   lo=min(int(j),41)
   k.target[k.arms]=k.path[lo]+(j-lo)*(k.path[lo+1]-k.path[lo])
   yaw=0
   if task=='fridge':
    yaw=u;s=.680*(1-np.cos(yaw))+.82*np.sin(yaw);u=-.680*np.sin(yaw)+.82*(1-np.cos(yaw))
   if task=='fridge' and i>1220:
    back=min(.11,(i-1220)*.00065);u-=back*np.cos(yaw);s+=back*np.sin(yaw)
   k.step([u,s,z,yaw])
   hit={b[0] for pair in k.touch() if name in pair for b in pair if b.startswith(('l_','r_'))}
   both+=len(hit)==2
   if task=='box':peak=max(peak,float(measure(k)[2]-.985))
   if i%20==0:draw()
   if i%150==0 or i==nxt[0]:log(f'{i} {measure(k).round(3)} {sorted(hit)}')
 log(f'双手同时接触 {both} 次，最大抬升 {peak:.3f} m')
 draw();return both,peak
if __name__=='__main__':
 k=Kitchen(sys.argv[1]);action(k)
