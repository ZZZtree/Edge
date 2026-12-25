from micro import *
import compare
# Execute the same harness routine with mask applied after warmup.
def main():
 out=Path(sys.argv[1]);src=Path(sys.argv[2]);os.environ.pop('EH43_DIRECT',None)
 frames=np.load(src);frames.flags.writeable=False;adapter.images=lambda:frames
 log=Record(out);r=None
 try:
  r=Rig();r.warm();log.manifest(r,scenario='greedy-only AB',times=times,jobs=[asdict(j) for j in jobs],masks={'A':0,'B':1})
  with ThreadPoolExecutor(3) as pool:
   for i in range(10):
    for mode in ('AB' if i%2==0 else 'BA'):
     trial(r,log,pool,i,mode)
  release(r,log)
 finally:
  if r:r.close()
  log.close()
def trial(r,log,p,i,mode):
 changes=times[i];direct=False
 log.tag='warm'
 if not direct:
  assert r.x.lib.workers42(4)==0
  r.a.change('new');r.v.change('new')
  w=ask(r.s,0,jobs[0].goal);assert w.done.wait(8) and w.result==jobs[0].output
 r.events.clear();setmask(r.x.lib,int(mode=='B'))
 log.tag=mode+str(i);t=ns()+100_000_000
 ctrl=p.submit(control,t,416)
 if not direct:
  v=p.submit(vision,r,log,t,125,'M',2,3);speech=p.submit(voice,r,t);row=plan(r,t,'D',changes)
  ev=[e for e in r.events if e['task_id']=='dag']
  def request(q):
   events={e['event']:e for e in ev if e.get('request_id')==q['id']}
   d=events['device_done']
   return dict(goal=d['goal'],output=events['ready']['result'],start=events['start']['ts_ns'],first=events['first_token']['ts_ns'],end=events['ready']['ts_ns'],saved=d['saved'],tokens=d['tokens'],blocks=d['blocks'])
  row['requests']=[request(q) for q in row['commits']]
 lag=ctrl.result();data=v.result();sound=speech.result();end=ns()
 log.tag='write';stats=r.stats() if direct else r.x.stats()
 assert stats['live']==0 and stats['granted']==stats['returned']
 assert len(data['frames'])+data['skipped']==250
 log.tag=mode+str(i)
 log.flush(r,op=counters(r.x.lib),mode=mode,index=i,changes=changes,t0=t,finish=end,lag=lag,stats=stats,**row,**data,**sound)
 log.tag='gap'
 print('RESULT',mode,i,row['ok'],sound['match'],round(row['wall']),data['skipped'],sum(l>10 for l in lag),[q['saved'] for q in row['requests']],flush=True)

if __name__=='__main__':main()

