"""Deadline audit of two 30 Hz cameras and three readers per frame, same H backend."""
from micro import *
import bench
orders=[(16,)]*6
indices=[0,1,2,3,7,9]
def vision(r,log,t,n,mode,cams,count):
 # Same exposure rate, different source timestamps; strictly compare each view to its own release.
 frames=[];r.v.x.records.clear();l=r.x.lib;skipped=0
 assert cams==2 and mode=='M' and count==3
 for i in range(n):
  for cam in range(cams):
   due=t+(2*i+cam)*1_000_000_000//60;wait(due)
   if ns()-due>=33_333_333:
    skipped+=1;continue
   phase=l.phase_eh();h=r.v.issue(i,due,(cam,mode,count));values=r.v.result(h);done=ns()
   assert len(values)==count and all(value==r.labels[cam] for value in values)
   frames.append([i,cam,(done-due)/1e6,0,phase])
 records=list(r.v.x.records);calls=sum(not z[-1] for _,_,rs in records for z in rs)
 assert calls==len(frames) and calls+skipped==2*n
 return dict(frames=frames,skipped=skipped,calls=calls,records=records,logical_copies=calls*1296000,download=calls*8,format_bytes=calls*3*640*640*4)
def trial(r,log,p,ix,cap,group):
 tag=f'{group}_{ix}_{cap}'
 log.tag='warm'
 assert r.x.lib.workers42(4)==0
 r.a.change('new');r.v.change('new')
 w=ask(r.s,0,jobs[0].goal);assert w.done.wait(8) and w.result==jobs[0].output
 r.events.clear();setmask(r.x.lib,1+(cap<<8))
 log.tag=tag;t=ns()+100000000
 ctrl=p.submit(control,t,416)
 v=p.submit(vision if group=='offset' else bench.vision,r,log,t,125,'M',2,3);speech=p.submit(voice,r,t)
 row=plan(r,t,'D',times[ix]) if cap else dict(ok=True,wall=None,replan=None)
 lag=ctrl.result();data=v.result();sound=speech.result();end=ns()
 log.tag='write';stats=r.x.stats()
 assert stats['live']==0 and stats['granted']==stats['returned']
 frames=data['frames'];blocks=[b for e in r.events if e['event']=='device_done' and e['task_id']=='dag' for b in e['blocks']]
 assert len(frames)+data['skipped']==250
 assert (not blocks if not cap else max(blocks)==cap),(tag,blocks)
 log.tag=tag
 log.flush(r,op=counters(r.x.lib),cap=cap,group=group,index=ix,changes=times[ix] if cap else [],t0=t,finish=end,lag=lag,stats=stats,blocks=blocks,**row,**data,**sound)
 log.tag='gap'
 print('RESULT',tag,row['ok'],sound['match'],data['skipped'],sum(x[2]>1000/30 for x in frames),round(np.percentile([x[2] for x in frames],99),1),sum(l>10 for l in lag),flush=True)
def main():
 out=Path(sys.argv[1]);src=Path(sys.argv[2]);os.environ.pop('EH43_DIRECT',None)
 frames=np.load(src);frames.flags.writeable=False;adapter.images=lambda:frames
 log=Record(out);r=None
 try:
  r=Rig();r.warm();log.manifest(r,scenario='phase-shifted replay at 30 Hz per camera',times=times,jobs=[asdict(j) for j in jobs],orders=orders,indices=indices,hz=30,readers=3,mask=1)
  with ThreadPoolExecutor(3) as pool:
   for j,i in enumerate(indices):
    for group in (('sync','offset') if j%2==0 else ('offset','sync')):trial(r,log,pool,i,16,group)
  release(r,log)
 finally:
  if r:r.close()
  log.close()
if __name__=='__main__':main()

