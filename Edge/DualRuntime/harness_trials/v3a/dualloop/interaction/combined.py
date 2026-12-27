"""Continuous, independent planning load on the Orin while the fixture runs.
The planning request is NOT the actuator command. Simulation has one writer.
"""
import csv,sys,time
from concurrent.futures import ThreadPoolExecutor
from ..brain import Brain
from ..skills import registry
from ..tierplan import PlanRoute
from ..tiers import Epoch,clock
from .scene import Scene
from .runtime3d import Interaction3D

def main(out):
    brain=Brain()
    s=Scene()
    try:
        reg=registry()
        brain(reg.prompt('请观察',20))
        adapters=[Interaction3D(fast_rgb=f) for f in (False,True)]
        for obj in adapters:
            s.reset(45)
            obj.simulate_pull(s)
        routes=[PlanRoute(brain,reg,'v1') for _ in range(4)]
        with ThreadPoolExecutor(1) as worker,open(out,'x',newline='') as f:
            w=csv.writer(f)
            w.writerow(['batch','mode','wall_ms','sim_ms','plan_ms','codes','routes','states'])
            for batch in range(12):
                order=[0,1,3,2]
                order=order[batch%4:]+order[:batch%4]
                if (batch//4)%2:order.reverse()
                for k in order:
                    def plan():
                        t=clock()
                        def check():
                            if clock()-t>20_000_000_000:raise TimeoutError
                        codes=[]
                        paths=[]
                        for i,(text,width,goal) in enumerate([('把黄色细柱抬升10厘米并保持',18,'持'),('拿起绿色饮料罐放到托盘上',55,'盘')]):
                            ctx=Epoch('queue','pending',str(i),batch//3,1,(('object',batch//3),))
                            route,code,key=routes[k].propose(ctx,text,width,check,'reuse' if k&2 else 'model')
                            routes[k].confirm(key,code,goal,check)
                            codes.append(code)
                            paths.append(route)
                        return (clock()-t)/1e6,codes,paths
                    start=clock()
                    pending=worker.submit(plan)
                    begin=clock()
                    states=[]
                    for j in range(9):
                        s.reset(115000+9*batch+j,stress='combined' if j%2 else False)
                        states.append((adapters[k%2].simulate_pull(s)['status'],s.d.qpos.tolist()))
                    duration=(clock()-begin)/1e6
                    cost,codes,paths=pending.result()
                    w.writerow([batch,k,(clock()-start)/1e6,duration,cost,codes,paths,states])
                    f.flush()
    finally:
        s.r.close()
        brain.close()
if __name__=='__main__':main(sys.argv[1])
