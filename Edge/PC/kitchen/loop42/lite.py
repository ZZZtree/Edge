"""Interleaved baseline, full logging lane, immutable-snapshot shallow logging lane."""
from bench import *
class Compact(Lane):
 def log(self,h,event,ts=None,**extra):
  self.events.append(dict(**vars(h.r),request_id=h.id,stage='candidate' if h.r.priority==0 else 'required',event=event,ts_ns=ts or ns(),cancel_reason=h.cancelled,result=h.result,**extra))
def main():
 log=Record(Path(sys.argv[1]));r=None;alt=[]
 try:
  r=Rig();r.warm();log.manifest(r,scenario='media_interleaved',order='ABCCBA')
  v=Compact(r.v.x,r.events);a=Compact(r.a.x,r.events);alt=[v,a]
  v.ids=itertools.count(100000);a.ids=itertools.count(100000)
  for i in range(6):
   log.tag='media-'+str(i)
   data={}
   for cell in 'ABCCBA':
    lane={'B':r.v,'C':v}.get(cell)
    for ix in range(6):
     cam=ix%2;t=ns()
     output=lane.result(lane.issue(ix,t,(cam,'I',1))) if lane else v.x.view(cam,ix,0,'I',1)
     data.setdefault('v'+cell,[]).append((ns()-t)/1e6)
     assert output[0]==r.labels[cam]
   cell='ABCCBA'[i];lane={'B':r.a,'C':a}.get(cell);side=a.x;side.reset_voice();t=ns()
   transcript=[lane.result(lane.issue(k,ns(),())) if lane else side.read_voice(k) for k in range(len(side.packets))]
   elapsed=(ns()-t)/1e6
   assert [v1 for v1 in transcript if v1]==[v1 for v1 in r.text if v1]
   log.flush(r,**data,audio=cell,ms=elapsed,text=transcript)
   print('MEDIA',cell,elapsed,[st.median(v1) for v1 in data.values()],flush=True)
  release(r,log)
 finally:
  for lane in alt:lane.close()
  if r:r.close()
  log.close()
if __name__=='__main__':main()

