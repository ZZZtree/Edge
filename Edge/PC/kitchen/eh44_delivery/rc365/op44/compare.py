"""Same rendered frames and clock. Direct backend never starts Runtime workers."""
from dag import *
import adapter
from types import SimpleNamespace
times=[[],[280],[120,250,395],[],[190],[],[130,255,400],[370],[],[180,310,455]]
class Direct:
 def __init__(self):
  self.frames=adapter.images();self.events=[]
  self.lib=l=C.CDLL(str(Path(__file__).with_name('libeh43.so')))
  for f in ('start_eh','direct43','stats_eh','stop_eh','unload_eh','detail_eh'):getattr(l,f).restype=None
  l.pixels_eh.restype=C.c_void_p
  l.start_eh(str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf').encode())
  l.direct43(0)
  assert l.load_eh(1)==l.load_eh(0)==0
  self.buf=np.ctypeslib.as_array((C.c_uint8*(800*540*3)).from_address(l.pixels_eh(0))).reshape(540,800,3)
  self.mic=Side(self,'vosk',None)
  self.s=self.a=self.v=self
 def capabilities(self):return {'direct':True}
 def stats(self):
  v=(C.c_double*8)();self.lib.stats_eh(v);assert not any(v),list(v)
  return dict(completed=v[0],granted=v[1],returned=v[2],live=v[7])
 def close(self):
  self.lib.init_speech(0);self.lib.unload_eh(1,1);self.lib.unload_eh(0,1);self.lib.stop_eh()
 def frame(self,cam):
  np.copyto(self.buf,self.frames[cam])
  label=self.lib.frame(0);assert label!=-999
  return label,self.lib.key_eh()
 def ask(self,j):
  t=ns()
  msg,text,grammar,_=prompt(j.goal,['一号包裹','二号包裹','三号包裹'],['收纳'])
  prefix=f'<|im_start|>system\n{msg}<|im_end|>\n<|im_start|>'.encode()
  tail=f'user\n{text}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'.encode()
  v=(C.c_double*11)();answer=C.create_string_buffer(4096);trace=(C.c_int64*544)()
  code=self.lib.ask41(None,trace,prefix,tail,grammar.encode(),answer,v)
  assert code==0,code
  result=answer.value.decode().strip();end=ns()
  return dict(goal=j.goal,output=result,start=t,first=trace[2],end=end,saved=trace[5],tokens=trace[7],blocks=list(trace[8:8+trace[4]]))
 def warm(self):
  self.labels=[self.frame(i) for i in range(2)]
  self.text=[self.mic.read_voice(i) for i in range(len(self.mic.packets))]
  assert any(self.text)
  assert self.ask(jobs[0])['output']==jobs[0].output
  self.stats()
 def cameras(self,t,mode):
  frames=[];skipped=0;calls=0
  for i in range(125):
   due=t+i*1_000_000_000//30;wait(due)
   if ns()-due>=33_333_333:skipped+=2;continue
   for cam in range(2):
    outputs=[self.frame(cam) for _ in range(3)] if mode=='A' else [self.frame(cam)]*3
    calls+=3 if mode=='A' else 1
    done=ns()
    assert all(value==self.labels[cam] for value in outputs)
    frames.append([i,cam,(done-due)/1e6,0,0])
  return dict(frames=frames,skipped=skipped,calls=calls,logical_copies=calls*1296000)
 def speech(self,t):
  side=self.mic;side.reset_voice();data=[];lags=[]
  for i in range(len(side.packets)):
   due=t+min(i+1,len(side.packets)-1)*40_000_000;wait(due)
   data.append(side.read_voice(i));lags.append((ns()-due)/1e6)
  return dict(audio=data,audio_ms=lags,match=[v for v in data if v]==[v for v in self.text if v])
 def serial(self,t,changes):
  # Consume every replacement, plan only the newest goal when motion permits.
  wait(t);revtime=None;calls=[];commits=[];replan=None
  first=replace(jobs[0],dst=a+'原位') if changes else jobs[0]
  state={a:'belt',b:'belt',c:'belt','收纳槽':'empty'}
  for i,ms in enumerate(changes):
   wait(t+ms*1_000_000);revtime=ns()
   first=jobs[0] if i==len(changes)-1 else replace(jobs[0],src=c if i%2==0 else b)
   self.events.append(dict(ts_ns=revtime,event='replace',goal=first.goal))
  wait(t+500_000_000)
  for j in (first,*jobs[1:]):
   start=ns();snapshot=snap(state,j);call=self.ask(j);calls.append(call)
   if j.name=='A' and revtime:replan=(call['end']-revtime)/1e6
   if call['output']!=j.output or snapshot!=snap(state,j):break
   activated=ns()
   commits.append(dict(job=j.name,output=call['output'],at=activated,wait=(activated-start)/1e6))
   wait(activated+j.duration*1_000_000)
   if state[j.src]=='收纳槽':state['收纳槽']='empty'
   state[j.src]=j.dst
   if j.dst=='收纳槽':state[j.dst]=j.src
  return dict(ok=len(commits)==3 and state[a]==c+'顶面' and state[c]==b+'顶面',commits=commits,requests=calls,wall=(ns()-t)/1e6,replan=replan)
def arm(r,log,p,i,mode):
 changes=times[i];direct=mode!='H'
 log.tag='warm'
 if direct:
  r.lib.direct43(int(mode=='B'))
  warm=r.ask(jobs[0])
  assert warm['output']==jobs[0].output
 else:
  assert r.x.lib.workers42(4)==0
  r.a.change('new');r.v.change('new')
  w=ask(r.s,0,jobs[0].goal);assert w.done.wait(8) and w.result==jobs[0].output
 r.events.clear()
 log.tag=mode+str(i);t=ns()+100_000_000
 ctrl=p.submit(control,t,416)
 if direct:
  v=p.submit(r.cameras,t,mode);speech=p.submit(r.speech,t);row=r.serial(t,changes)
 else:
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
 log.flush(r,mode=mode,index=i,changes=changes,t0=t,finish=end,lag=lag,stats=stats,**row,**data,**sound)
 log.tag='gap'
 print('RESULT',mode,i,row['ok'],sound['match'],round(row['wall']),data['skipped'],sum(l>10 for l in lag),[q['saved'] for q in row['requests']],flush=True)
def main():
 root=Path(sys.argv[1]);armset=sys.argv[2];idx=list(map(int,sys.argv[3:]))
 direct=armset.startswith('plain')
 if direct:os.environ['EH43_DIRECT']='1'
 else:os.environ.pop('EH43_DIRECT',None)
 frames=np.load(root/'frames.npy');frames.flags.writeable=False;adapter.images=lambda:frames
 r=None;log=Record(root/armset)
 try:
  r=Direct() if direct else Rig()
  r.warm();log.manifest(r,scenario='no-Harness comparison',direct=direct,indices=idx,times=times,jobs=[asdict(j) for j in jobs])
  with ThreadPoolExecutor(3) as pool:
   for i in idx:
    for mode in (('AB' if i%2==0 else 'BA') if direct else 'H'):arm(r,log,pool,i,mode)
  if not direct:release(r,log)
  else:(log.d/'final.json').write_text(json.dumps(r.stats()))
 finally:
  if r:r.close()
  log.close()
if __name__=='__main__':main()

