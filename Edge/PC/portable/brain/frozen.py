"""Frozen agent. All skill dispatch goes through an injected simulator interface."""
import sqlite3,json,time
from collections import deque
class Memory:
 def __init__(self,path):
  self.events=deque(maxlen=8)
  self.db=sqlite3.connect(path)
  self.db.execute("create table if not exists state(k text primary key,v text)")
 def put(self,k,v):
  self.events.append((k,v))
  with self.db:self.db.execute("replace into state values (?,?)",(k,json.dumps(v)))
 def get(self,k):
  row=self.db.execute("select v from state where k=?",(k,)).fetchone()
  return json.loads(row[0]) if row else None
 def observe(self,key,rev,xyz):
  self.put('xyz:'+key,[rev,time.time(),xyz])
 def locate(self,key,rev,ttl=2):
  r=self.get('xyz:'+key)
  if r and r[0]==rev and 0<=time.time()-r[1]<ttl:return r[2]
def graph(opened,reverse,close):
 a,b='QP' if reverse else 'PQ'
 return {**({} if opened else {'O':[]}),a:[] if opened else ['O'],b:[a],**({'C':[b]} if close else {})}
def schedule(dag,proposal,done=()):
 seq=''
 seen=set(done)
 while set(dag)-seen:
  ready=[n for n,d in dag.items() if n not in seen and set(d)<=seen]
  if not ready:raise ValueError('cycle or unknown prerequisite')
  n=next((t for t in proposal if t in ready),ready[0])
  seq+=n;seen.add(n)
 return seq
def step(mem,key,version,proposal,dag,tool):
 rec=mem.get(key)
 if rec and rec['rev']>version:raise ValueError('stale')
 done=rec['done'] if rec and rec['rev']==version else ''
 seq=schedule(dag,proposal,done)
 if not seq:return 'complete'
 if not tool(seq[0]):return 'retry'
 mem.put(key,dict(rev=version,done=done+seq[0]))
 return seq[0]
def dispatch(program,preview,execute,verify,shifts=(0,5,-5)):
 if program not in ('A','B','AB','BA'):raise ValueError(program)
 trace=[]
 for skill in program:
  for dx in shifts:
   k=skill+str(dx)
   p=preview(k)
   trace.append((k,p['status'],p['ms']))
   if p['pass0']:
    result=execute(k)
    return dict(key=k,ok=verify(result),trace=trace,result=result)
 return dict(key=None,ok=False,trace=trace,result=None)

