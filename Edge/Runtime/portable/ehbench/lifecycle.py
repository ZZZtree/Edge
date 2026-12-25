"""Adapters for context, model and workspace lifecycle; standard library only."""
from threading import RLock
from collections import OrderedDict
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,os,tempfile

class ModelSlot:
 def __init__(self,version,fn):
  self.lock=RLock()
  self.current=(version,fn)
  self.previous=None
  self.generation=0
 def invoke(self,x):
  with self.lock:
   ident,fn=self.current
   gen=self.generation
  return gen,ident,fn(x)
 def swap(self,version,load,warm,accept):
  with self.lock:expected=self.generation
  candidate=load()
  if not accept(candidate(warm)):return False
  with self.lock:
   if expected!=self.generation:return False
   self.previous,self.current=self.current,(version,candidate)
   self.generation+=1
   return True
 def report(self,generation,ok):
  with self.lock:
   if ok or generation!=self.generation or self.previous is None:return False
   self.current,self.previous=self.previous,None
   self.generation+=1
   return True

class Cache:
 def __init__(self,folder,capacity):
  self.path=Path(folder);self.path.mkdir(exist_ok=True,parents=True)
  self.budget=capacity;self.hot=OrderedDict();self.pins={}
  self.lock=RLock();self.io=ThreadPoolExecutor(1)
 def filename(self,key):
  return self.path/hashlib.sha256(key.encode()).hexdigest()
 def put(self,key,blob):
  # Immutable versioned keys prevent stale asynchronous completions.
  with self.lock:
   dest=self.filename(key)
   if dest.exists():raise KeyError(key)
   with tempfile.NamedTemporaryFile(dir=self.path,delete=False) as tmp:tmp.write(blob)
   os.replace(tmp.name,dest)
 def trim(self,budget):
  with self.lock:
   if sum(len(self.hot[k]) for k,v in self.pins.items() if v)>budget:return False
   while sum(map(len,self.hot.values()))>budget:
    del self.hot[next(k for k in self.hot if not self.pins.get(k))]
   return True
 def resize(self,budget):
  with self.lock:
   if not self.trim(budget):return False
   self.budget=budget;return True
 def fetch(self,key):
  with self.lock:
   if key in self.hot:self.hot.move_to_end(key);return True
  data=self.filename(key).read_bytes()
  with self.lock:
   if key in self.hot:return True
   if not self.trim(self.budget-len(data)):return False
   self.hot[key]=data;return True
 def prefetch(self,key):return self.io.submit(self.fetch,key)
 @contextmanager
 def lease(self,key):
  with self.lock:
   if not self.fetch(key):raise MemoryError(key)
   self.pins[key]=self.pins.get(key,0)+1
  try:yield self.hot[key]
  finally:
   with self.lock:self.pins[key]-=1
 def close(self):self.io.shutdown()

class Plan:
 """A serial execution lane with profile estimates and half-open lifetimes."""
 def __init__(self):
  self.dep={};self.t={};self.block={};self.cost={};self.invalid=set()
 def add(self,k,deps,estimate,size):
  if k in self.dep or not set(deps)<=self.dep.keys() or min(size,estimate)<0:raise ValueError(k)
  self.dep[k]=set(deps);self.cost[k]=(estimate,size)
 def compile(self):
  self.t.clear();self.block.clear()
  for k,deps in self.dep.items():
   start=max((self.t[p][1] for p in deps),default=0)
   cost,size=self.cost[k]
   self.t[k]=(start,start+cost)
   base=0
   for lo,hi in sorted(self.block[p] for p in self.block if self.t[p][1]>start and self.t[p][0]<start+cost):
    if base+size<=lo:break
    base=max(base,hi)
   self.block[k]=base,base+size
  return max((hi for lo,hi in self.block.values()),default=0)
 def feedback(self,k,actual):
  t,size=self.cost[k];self.cost[k]=(.75*t+.25*actual,size)
 def cancel(self,k):
  if k not in self.dep:raise KeyError(k)
  self.invalid.add(k)
  for n,deps in self.dep.items():
   if self.invalid&deps:self.invalid.add(n)
  return self.invalid.copy()

