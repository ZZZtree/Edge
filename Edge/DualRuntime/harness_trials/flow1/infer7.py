import numpy as np,os
from functools import lru_cache
@lru_cache(None)
def weights(name):
 with np.load(os.environ['F']+'/'+name+'.npz') as r:return [r[str(i)] for i in range(6)]
def forward(name,x):
 a,b,c,d,e,f=weights(name)
 return e@np.tanh(c@np.tanh(a@x+b)+d)+f
def flow(x,y,n):
 c=(np.array([x,y])-[435,100])/10
 z=np.random.default_rng(79).normal(size=10)
 for i in range(12):z+=forward('flow',np.r_[c,z,i/12])/12
 return np.rint(np.clip(np.interp(np.linspace(0,1,n),np.linspace(0,1,10),50+20*z),28,88)).astype(int)
def choose(x,y,n,mode):
 if mode=='base':return np.full(n,36)
 a=flow(x,y,n)
 if mode=='fm':return a
 b=forward('actor',np.array([(x-435)/10,(y-100)/10,(a.mean()-50)/20]))
 return np.clip(a+[-12,-6,0,8,16][b.argmax()],28,88)
