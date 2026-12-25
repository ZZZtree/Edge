from compare import *
import loop
def setmask(lib,k):
 lib.select44.restype=lib.profile44.restype=None
 lib.select44(k)
def counters(lib):
 a=(C.c_int64*9)();lib.profile44(a)
 return dict(zip('samples hits fallback verified mismatch sampler_ns vocab blocks prefill_ns'.split(),list(a)))
def main():
 out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
 x=Backend();s=Scheduler(x,[]);s.change('new','sample44')
 l=x.lib;assert l.workers42(4)==0
 goals=[j.goal for j in jobs]+['把二号包裹放进收纳槽','把三号包裹放到一号包裹顶面','一号包裹放入收纳槽，再把三号包裹放到二号包裹顶面']
 def call(i,k):
  setmask(l,k);t=ns();h=ask(s,i,goals[i])
  assert h.done.wait(12) and h.status=='ready',(h.status,s.events[-3:])
  end=ns()
  row=dict(i=i,mask=k,output=h.result,goal=goals[i],ms=(end-t)/1e6,ttft=(h.trace[2]-t)/1e6,decode_steps=h.trace[6]-1,saved=h.trace[5],chunks=list(h.trace[8:8+h.trace[4]]),**counters(l))
  print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
  print('CASE',i,k,h.result,round(row['ms']),round(row['sampler_ns']/1e6),row['hits'],row['fallback'],row['mismatch'],flush=True)
  assert row['mismatch']==0
  return h.result
 try:
  with (out/'micro.jsonl').open('w') as f:
   call(0,0)
   refs=[call(i,5) for i in range(len(goals))]
   old=loop.prompt
   def fixture(*args):
    sysmsg,msg,g,t=old(*args)
    return sysmsg,msg,'root ::= "ZZZ987654"',t
   loop.prompt=fixture
   try:assert call(1,1)==call(1,0)=='ZZZ987654'
   finally:loop.prompt=old
   for i in range(len(goals)):
    for k in ([0,1,3] if i%2==0 else [3,1,0]):
     assert call(i,k)==refs[i]
   print('DONE',x.stats(),flush=True)
 finally:s.close();x.close()
if __name__=='__main__':main()

