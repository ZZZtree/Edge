"""Single-world sustained hold with actual physics between checks. No real hardware."""
import os,sys,time,json
from pathlib import Path
sys.path.insert(0,os.getcwd())
from dualloop import demo
from dualloop.longrun import physical
from dualloop.continuation import place
import psutil
def trial(seed,n):
    worlds=[]
    rows=[]
    step="grasp"
    def execute(c):
        if not worlds:
            b=demo.World(*demo.sample(seed)[:3])
            worlds.append(b)
            b.remember=True;b.vision='raw';b.commit_preview=True
            return demo.run_one(b,'抬升','new',c)
        b=worlds[0]
        if step=="hold":
            for _ in range(round(.1/b.m.opt.timestep)):
                c.check()
                demo.mj.mj_step(b.m,b.d)
                if b.d.warning.number.any(): raise RuntimeError("unstable")
        held,facts=physical(b,"持")
        if step=="place":
            return place(b,c,step,"盘",held,facts,demo.order(seed).width)
        return dict(ok=held,stage='held' if held else 'lost',facts=facts,sim=b.d.time)
    e=demo.Engine(demo.replay,execute,on_motion_close=lambda:worlds and worlds.pop().close())
    try:
        for step in ["grasp"]+["hold"]*n+["place"]:
            t=time.monotonic()
            answer=e.submit(demo.order(seed,"持" if step=="grasp" else "观")).result(120)
            r=answer.get("result",{})
            rows.append(dict(step=step,status=answer["status"],stage=r.get("stage"),facts=r.get("facts"),sim=r.get("sim"),ms=1000*(time.monotonic()-t),rss=psutil.Process().memory_info().rss))
            if answer["status"]!="done":break
        print(seed,n,len(rows),rows[-1],flush=True)
        return dict(seed=seed,n=n,rows=rows)
    finally:e.close()
if __name__=="__main__":
 with open(sys.argv[1],"x") as f:
    for n in (0,100):
        for seed in (277,815,1109,1223):
            print(json.dumps(trial(seed,n),ensure_ascii=False),file=f,flush=True)
