from free import *
cfg=c.spec(1)
cfg['novel']=True
r=Free(cfg)
print(cfg,flush=True)
for a in [Transfer(r,2,0,(.55,.01),False)]:
 for _ in range(2400):a.tick()
 print(a.result())
